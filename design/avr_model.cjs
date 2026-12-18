/* Run actual AVR code, with idealized HC595/HCT245 and synthetic test cartridges.
   This tests digital logic only. No ROM image or physical serial device is used. */
const readline=require('readline'), assert=require('assert/strict');
const {CPU,avrInstruction,AVRIOPort,portBConfig,portCConfig,portDConfig,AVRUSART,usart0Config,AVRSPI,spiConfig}=require(process.env.FC60_AVR8JS || 'avr8js');
const raw=Buffer.from(process.argv[6], 'hex');
const prog=new Uint16Array(16384);
for(let j=0;j<raw.length;j+=2)prog[j>>1]=raw.readUInt16LE(j);
const cpu=new CPU(prog);
const B=new AVRIOPort(cpu,portBConfig),C=new AVRIOPort(cpu,portCConfig),D=new AVRIOPort(cpu,portDConfig);
const uart=new AVRUSART(cpu,usart0Config,16000000),spi=new AVRSPI(cpu,spiConfig,16000000);
let [mapper,pk,gk,jumper]=process.argv.slice(2,6).map(Number);
let addr=0,shift=0,rx=[],r6=0,r2=0,select=0,pbank=0,gbank=0,sr=0x10,control=0x0c,priorWrite=false;
let counts={prg:0,chr:0,ram:0,writes:0};
function rom(i,seed){return ((i*37)^(i>>8)^((i>>10)*77)^((i>>13)*21)^seed)&255;}
function prg(a){
  let k=(a-0x8000)%(pk*1024);
  if(mapper===1||mapper===2)k=(a&16383)+16384*(a<0xc000?pbank:pk/16-1);
  if(mapper===4)k=(a&8191)+8192*(a<0xa000?r6:pk/8-1);
  return rom(k,71);
}
function chr(a){
  let k=a;
  if(mapper===1)k=gbank*4096+(a&4095);
  if(mapper===3)k=gbank*8192+a;
  if(mapper===4)k=r2*1024+(a&1023);
  return rom(k,202);
}
function write(a,d){
  counts.writes++;assert.ok(a>=0x8000);
  if(mapper===2||mapper===3){
    assert.equal(prg(a),d,'bus conflict');
    if(mapper===2)pbank=d;else gbank=d;
  }else if(mapper===1){
    assert.ok(!priorWrite,'MMC1 consecutive writes');
    if(d&128){sr=0x10;control|=0xc;}
    else{
      const done=sr&1;sr=(sr>>1)|((d&1)<<4);
      if(done){
        switch(a&0xe000){
          case 0x8000:control=sr;break;
          case 0xa000:gbank=sr;break;
          case 0xe000:pbank=sr&15;break;
        }
        sr=0x10;
      }
    }
  }else if(mapper===4){
    if(a===0x8000)select=d;
    else {assert.equal(a,0x8001);if(select===6)r6=d;else {assert.equal(select,2);r2=d;}}
  }else throw Error('write on NROM');
  priorWrite=true;
}
function deliver(b){
  assert.equal(cpu.data[portDConfig.DDR]&252,0);
  assert.equal(cpu.data[portBConfig.DDR]&3,0);
  for(let i=0;i<6;i++)D.setPin(i+2,!!(b&(1<<i)));
  for(let i=0;i<2;i++)B.setPin(i,!!(b&(64<<i)));
}
spi.onTransfer=b=>{shift=((shift<<8)|b)&65535;return 0;};
B.addListener((v,old)=>{
  if((v&4)&&!(old&4)){
    addr=shift&32767;
    B.setPin(4,!!(addr&1024));
  }
});
C.setPin(5,true);
C.addListener((v,old)=>{
  const read=!!(v&16)||!jumper;
  C.setPin(5,read);
  if(!(cpu.data[portCConfig.DDR]&1))return;
  assert.ok((v&8)||(v&4),'U3 and U4 enabled simultaneously');
  if(!(v&4)){
    assert.ok((v&2)&&!(v&1)&&read);
    counts.chr++;deliver(chr(addr&8191));
  }
  if(!(v&1)||(old&1))return;
  assert.equal(v&8,0,'U3 disabled');
  if(v&2){
    assert.ok(read,'unsafe SRAM write');
    assert.ok(addr>=0x6000);counts.ram++;deliver(rom(addr-0x6000,13));return;
  }
  const a=addr|0x8000;
  if(read){counts.prg++;priorWrite=false;deliver(prg(a));}
  else{
    assert.equal(cpu.data[portDConfig.DDR]&252,252);assert.equal(cpu.data[portBConfig.DDR]&3,3);
    const d=(cpu.data[portDConfig.PORT]>>2)|((cpu.data[portBConfig.PORT]&3)<<6);
    write(a,d);
  }
});
uart.onByteTransmit=b=>rx.push(b);
function step(){avrInstruction(cpu);cpu.tick();}
function advance(n){const stop=cpu.cycles+n;while(cpu.cycles<stop)step();}
advance(15000);
assert.equal(uart.baudRate,500000);
assert.equal(spi.spiFrequency,4000000);
assert.equal(spi.spiMode,0);
const rl=readline.createInterface({input:process.stdin});
rl.on('line',line=>{
  if(line==='stats'){console.log(JSON.stringify(counts));return;}
  rx=[];
  for(const b of Buffer.from(line,'hex')){assert.ok(uart.writeByte(b));advance(355);}
  const end=cpu.cycles+900000;
  while(cpu.cycles<end&&(rx.length<6||rx.length<8+rx[4]+256*rx[5]))step();
  if(cpu.cycles>=end)throw Error('no AVR response, PC '+cpu.pc);
  advance(400);
  assert.equal(cpu.data[portCConfig.PORT]&31,30,'not idle');
  console.log(Buffer.from(rx).toString('hex'));
});
