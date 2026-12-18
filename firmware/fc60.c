/*
 * FC60 Rev B. ATmega328P / 16 MHz, 500000 8N1.
 * JP1 open holds the actual CPU R/W high. No PPU write circuit.
 * Do not hot-plug. Test with a replaceable cartridge before using originals.
 */
#include <avr/io.h>
#include <stdint.h>
#include <util/delay.h>
#include <util/crc16.h>
#define M2     _BV(PC0)
#define ROM_N  _BV(PC1)
#define RD_N   _BV(PC2)
#define BUF_N  _BV(PC3)
#define WREQ   _BV(PC4)
#define SENSE  _BV(PC5)
#define IDLE   (ROM_N | RD_N | BUF_N | WREQ)
#define LATCH  _BV(PB2)
#define MIR    _BV(PB4)
#define PAGE   512u
enum { OK=0, BAD_CRC=1, BAD_CMD=2, RANGE=3, LOCKED=4, RW_FAULT=5, CONFLICT=6 };
static uint8_t data[PAGE];

static inline void shift(uint8_t v){
    SPDR=v;
    while(!(SPSR & _BV(SPIF))){}
    (void)SPDR;
}
static inline void address(uint16_t a){
    // U1 是低字节，U2 是高字节。外部 A15 由 /ROMSEL 与 M2 共同表达。
    shift((a>>8)&0x7f);
    shift((uint8_t)a);
    PORTB |= LATCH;
    __asm__ __volatile__("nop\n\tnop");
    PORTB &= (uint8_t)~LATCH;
    _delay_us(0.5);
}
static inline void release_bus(void){
    DDRD &= 3;
    DDRB &= (uint8_t)~3;
    PORTD |= 0xfc;
    PORTB |= 3;
}
static inline uint8_t sample(void){
    return (PIND >> 2) | ((PINB & 3) << 6);
}
static void init(void){
    // 先设空闲电平，再切为输出，确保复位时禁止两个缓冲器同时驱动。
    PORTC=IDLE;
    DDRC=IDLE|M2;
    release_bus();
    DDRB=LATCH|_BV(PB3)|_BV(PB5);
    SPCR=_BV(SPE)|_BV(MSTR); // mode 0, MSB first, 4 MHz. PB4 = MISO input.
    address(0);
    UBRR0H=0; UBRR0L=1;
    UCSR0A=0;
    UCSR0B=_BV(RXEN0)|_BV(TXEN0);
    UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);
}
static uint8_t cpu_read(uint16_t a){
    address(a);
    // 上半区同时拉低 /ROMSEL 并升 M2，6000-7fff 的 /ROMSEL 保持高。
    PORTC=(a&0x8000) ? (M2|RD_N|WREQ) : (M2|ROM_N|RD_N|WREQ);
    _delay_us(1.5);
    uint8_t v=sample();
    PORTC=IDLE;
    return v;
}
static uint8_t ppu_read(uint16_t a){
    address(a);
    PORTC=ROM_N|BUF_N|WREQ;
    _delay_us(1.5);
    uint8_t v=sample();
    PORTC=IDLE;
    return v;
}
static uint8_t reg_write(uint16_t a,uint8_t d){
    if(a<0x8000)return RANGE;
    address(a);
    // 先关 U3、U4，M2 维持低，再确认跳帽接通，A5 必须跟随 A4。
    if(!(PINC&SENSE))return RW_FAULT;
    PORTC=ROM_N|RD_N|BUF_N;
    _delay_us(1);
    if(PINC&SENSE){PORTC=IDLE;return LOCKED;}
    PORTD=(PORTD&3)|(d<<2);
    PORTB=(PORTB&0xfc)|(d>>6);
    DDRD |= 0xfc;
    DDRB |= 3;
    PORTC=ROM_N|RD_N; // U3 使能，DIR = 0，数据到卡带
    _delay_us(1);
    // 整个端口一次更新，避免分步翻转 M2 和 /ROMSEL 引出额外的 RAM 周期。
    PORTC=M2|RD_N;
    _delay_us(0.75);
    PORTC=ROM_N|RD_N;
    _delay_us(0.5);
    PORTC=ROM_N|RD_N|BUF_N;
    _delay_us(0.5);
    release_bus();
    PORTC=IDLE;
    _delay_us(1);
    if(!(PINC&SENSE))return RW_FAULT;
    return OK;
}
static void tx(uint8_t b){
    while(!(UCSR0A&_BV(UDRE0))){}
    UDR0=b;
}
static uint8_t rx(void){
    while(!(UCSR0A&_BV(RXC0))){}
    return UDR0;
}
static void reply(uint8_t seq,uint8_t status,uint16_t n){
    uint8_t h[6]={'D','R',seq,status,(uint8_t)n,(uint8_t)(n>>8)};
    uint16_t crc=0xffff;
    for(uint8_t i=0;i<6;i++){crc=_crc_xmodem_update(crc,h[i]);tx(h[i]);}
    for(uint16_t i=0;i<n;i++){crc=_crc_xmodem_update(crc,data[i]);tx(data[i]);}
    tx(crc);tx(crc>>8);
}
static uint8_t command(uint8_t cmd,uint16_t a,uint8_t d,uint16_t *n){
    *n=0;
    if(!(PINC&SENSE))return RW_FAULT;
    switch(cmd){
        case 'I':
            data[0]='F'; data[1]='C';data[2]='6';data[3]='0';data[4]=1;
            *n=5;return OK;
        case 'M':
            // 依次切换 PA10、PA11，返回四个 CIRAM A10 样本，不发出读写脉冲。
            data[0]=0;
            for(uint8_t i=0;i<4;i++){
                address((uint16_t)i<<10);
                if(PINB&MIR)data[0]|=(1u<<i);
            }
            address(0);*n=1;return OK;
        case 'P': case 'G': case 'S':
            if((a & (PAGE-1)) || (cmd=='P'&&a<0x8000) ||
               (cmd=='G'&&a>=0x2000) || (cmd=='S'&&(a<0x6000||a>=0x8000)))return RANGE;
            for(uint16_t i=0;i<PAGE;i++){
                data[i]=cmd=='G'?ppu_read(a+i):cpu_read(a+i);
            }
            address(0);*n=PAGE;return OK;
        case 'B':
            // UxROM / CNROM 只在当前 ROM 字节与换页数据完全相同时写。
            if(a<0x8000||d>15)return RANGE;
            if(cpu_read(a)!=d)return CONFLICT;
            return reg_write(a,d);
        case '1':{
            if(a!=0x8000&&a!=0xa000&&a!=0xc000&&a!=0xe000)return RANGE;
            if(d>31&&!(a==0x8000&&d==0x80))return RANGE;
            for(uint8_t i=0;i<(d==0x80?1:5);i++){
                uint8_t err=reg_write(a,d==0x80?d:((d>>i)&1));
                if(err)return err;
                // MMC1 忽略连续写周期，两次位写之间插入真实的读周期。
                (void)cpu_read(0x8000);
            }
            return OK;
        }
        case '4':{
            // MMC3 只选 PRG R6 或 CHR R2，保持 PRG mode 0 / CHR inversion 0。
            if(a!=2&&a!=6)return RANGE;
            if(a==6&&d>=64)return RANGE;
            uint8_t err=reg_write(0x8000,(uint8_t)a);
            if(err)return err;
            return reg_write(0x8001,d);
        }
        default:return BAD_CMD;
    }
}
int main(void){
    init();
    uint8_t b[9],i=0;
    for(;;){
        uint8_t v=rx();
        if(i==0 && v!='F')continue;
        if(i==1 && v!='C'){i=v=='F'?1:0;continue;}
        b[i++]=v;
        if(i!=sizeof b)continue;
        i=0;
        uint16_t crc=0xffff,n=0;
        for(uint8_t j=0;j<7;j++)crc=_crc_xmodem_update(crc,b[j]);
        uint8_t status=BAD_CRC;
        if(b[7]==(uint8_t)crc&&b[8]==(uint8_t)(crc>>8)){
            status=command(b[2],b[4]|((uint16_t)b[5]<<8),b[6],&n);
        }
        PORTC=IDLE;
        reply(b[3],status,n);
    }
}
