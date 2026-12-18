"""Host utility for the FC60 Rev B. Python 3.10+ / pyserial 3.5."""
import argparse
import binascii
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import time
from dataclasses import dataclass, asdict
ROOT=Path(__file__).resolve().parents[1]
# A normal checkout uses installed packages. Keep portable tools outside Git.
TOOLS = Path(os.environ.get('FC60_TOOLS') or ROOT.parent / 'FC-Cartridge-Dumper.local' / 'tools').resolve()
if importlib.util.find_spec('serial') is None and (TOOLS/'pylib/serial').is_dir():
    sys.path.append(str(TOOLS/'pylib'))
PAGE=512
K=1024
class ReaderError(Exception): pass
def check(ok,msg):
    if not ok: raise ReaderError(msg)
def crc16(b):return struct.pack('<H',binascii.crc_hqx(b,0xffff))
def hashes(b):
    return dict(bytes=len(b),crc32=f'{binascii.crc32(b):08X}',sha256=hashlib.sha256(b).hexdigest())
ERRORS={1:'请求 CRC 错误',2:'固件不支持该命令',3:'请求超出允许范围',
        4:'JP1 未接通。仅在确认卡带类型并断电后才可装上换页跳帽。',
        5:'R/W 无法返回高电平，立即断电检查 R13、JP1 与卡带。',
        6:'当前 ROM 字节和换页数据不一致，已取消写周期。'}
class Link:
    def __init__(self,ser):
        self.ser=ser
        self.seq=0
    def read(self,n):
        r=self.ser.read(n)
        check(len(r)==n,'串口超时或丢字节，请检查端口、Nano 固件和 USB 数据线。')
        return r
    def cmd(self,op,a=0,d=0):
        self.seq=(self.seq+1)&255
        frame=struct.pack('<2scBHB',b'FC',op.encode('ascii'),self.seq,a,d)
        self.ser.write(frame+crc16(frame))
        h=self.read(6)
        magic,seq,status,n=struct.unpack('<2sBBH',h)
        check(magic==b'DR' and seq==self.seq and n<=PAGE,'串口帧头或序号错误，停止读取。')
        body=self.read(n)
        check(self.read(2)==crc16(h+body),'响应 CRC16 错误，停止读取。')
        check(status==0,ERRORS.get(status,f'设备错误 {status}'))
        check(n=={'I':5,'M':1,'G':PAGE,'P':PAGE,'S':PAGE}.get(op,0),'响应长度错误。')
        return body
    def hello(self):
        check(self.cmd('I')==b'FC60\x01','固件或协议版本不匹配。')
    def mirror(self):
        modes=[self.cmd('M')[0] for _ in range(3)]
        return {0xA:'v',0xC:'h'}.get(modes[0],'unknown') if len(set(modes))==1 else 'unknown'
    def block(self,op,start,size):
        assert size%PAGE==0
        return b''.join(self.cmd(op,start+i) for i in range(0,size,PAGE))
@dataclass(frozen=True)
class Profile:
    mapper:int
    prg:int
    chr:int
    mirror:str='auto'
    battery:bool=False
    def validate(self,allow):
        valid={
           0:((16,32),(0,8)),
           1:((32,64,128,256),(0,8,16,32,64,128)),
           2:((64,128,256),(0,)),
           3:((16,32),(16,32)),
           4:((32,64,128,256,512),(0,8,16,32,64,128,256))
        }
        check(self.mapper in valid,'仅支持 Mapper 0/1/2/3/4 的指定子集。')
        p,c=valid[self.mapper]
        check(self.prg in p and self.chr in c,f'Mapper {self.mapper} 支持 PRG {p}、CHR {c} KiB。')
        check(self.mirror in ('auto','h','v','four'),'镜像选项无效。')
        check(self.mirror!='four' or self.mapper==4,'仅支持 MMC3 的 four 选项。')
        check(not self.mapper or allow,'该类型需要切换寄存器。请先确认芯片与容量，并显式授权换页。')
    def header(self,resolved):
        check(resolved in ('h','v','four'),'镜像无法确定，请确认卡带电路后指定 h 或 v。')
        flags=(self.mapper<<4) | (2 if self.battery else 0) | {'h':0,'v':1,'four':8}[resolved]
        return b'NES\x1a'+bytes([self.prg//16,self.chr//8,flags])+bytes(9)
def conflict_addr(rom,base,bank):
    offset=rom.find(bytes([bank]))
    check(offset>=0,f'ROM 找不到与 bank {bank} 同值的字节，无法安全换页。')
    return base+offset
def capture(link,p,log):
    m=p.mapper
    size=p.prg*K
    gsize=p.chr*K
    def read_prg(addr,length):
        return link.block('P',addr,length)
    def read_chr(addr,length):
        return link.block('G',addr,length)
    prg=bytearray();chrdata=bytearray()
    if m in (0,3):
        log('读取固定 PRG 窗口')
        prg=read_prg(0x8000,32*K)
        if size==16*K:
            check(prg[:16*K]==prg[16*K:],'PRG 两半不同，无法按 16 KiB 镜像卡导出。')
            prg=prg[:16*K]
        if m==0:
            if gsize:chrdata=read_chr(0,gsize)
        else:
            for bank in range(gsize//8192):
                log(f'CNROM 图形页 {bank}')
                a=conflict_addr(prg,0x8000,bank)
                link.cmd('B',a,bank)
                chrdata+=read_chr(0,8192)
    if m==2:
        fixed=read_prg(0xc000,16384)
        for bank in range(size//16384):
            log(f'UxROM 程序页 {bank}')
            a=conflict_addr(fixed,0xc000,bank)
            link.cmd('B',a,bank)
            prg+=read_prg(0x8000,16384)
        check(prg[-16384:]==fixed,'最后一页和固定页不匹配，请核对 Mapper、容量和换页线路。')
    if m==1:
        link.cmd('1',0x8000,0x80)
        link.cmd('1',0x8000,0x1c)
        link.cmd('1',0xa000,0)
        link.cmd('1',0xc000,0)
        for bank in range(size//16384):
            log(f'MMC1 程序页 {bank}')
            link.cmd('1',0xe000,bank)
            prg+=read_prg(0x8000,16384)
        check(prg[-16384:]==read_prg(0xc000,16384),'MMC1 固定页校验失败。')
        for bank in range(gsize//4096):
            log(f'MMC1 图形页 {bank}')
            link.cmd('1',0xa000,bank)
            chrdata+=read_chr(0,4096)
    if m==4:
        for bank in range(size//8192):
            log(f'MMC3 程序页 {bank}')
            link.cmd('4',6,bank)
            prg+=read_prg(0x8000,8192)
        check(prg[-8192:]==read_prg(0xe000,8192),'MMC3 末页校验失败。')
        for bank in range(gsize//1024):
            if not bank%8:log(f'MMC3 图形页 {bank}')
            link.cmd('4',2,bank)
            chrdata+=read_chr(0x1000,1024)
    check(len(prg)==size and len(chrdata)==gsize,'返回的 PRG 或 CHR 长度不符。')
    return bytes(prg),bytes(chrdata)
def validate_data(p,prg,chrdata):
    notes=[]
    for name,b,bank in [('PRG',prg,{0:16384,1:16384,2:16384,3:16384,4:8192}[p.mapper]),
                        ('CHR',chrdata,{0:8192,1:4096,2:8192,3:8192,4:1024}[p.mapper])]:
        if not b:continue
        check(len(set(b))>1,f'{name} 全部是同一个值，可能空槽、接触不良、容量错误或为 RAM。')
        pages=[b[i:i+bank] for i in range(0,len(b),bank)]
        if len(pages)>1 and len(set(pages))==1:
            raise ReaderError(f'{name} 各页完全相同，请检查容量、地址线或换页是否生效。')
        if len(pages)>2 and pages[:len(pages)//2]==pages[len(pages)//2:]:
            raise ReaderError(f'{name} 前后半段完全重复，疑似容量填大，已停止。')
        if len(set(pages))!=len(pages):notes.append(name+' 含重复页，需要结合已知校验值复核。')
    if int.from_bytes(prg[-4:-2],'little')<0x8000:notes.append('复位向量较低，建议复核 Mapper 和 PRG 顺序。')
    return notes
def backup(link,p,allow=False,log=print):
    p.validate(allow)
    mode=p.mirror
    # MMC1 / MMC3 由寄存器控制常规镜像，iNES bit 0 写 0，不猜四屏。
    if mode=='auto':
        mode='h' if p.mapper in (1,4) else link.mirror()
    hdr=p.header(mode)
    log('第 1 遍')
    a=capture(link,p,log)
    log('第 2 遍')
    b=capture(link,p,log)
    check(a==b,'两次完整读取不一致。请断电清洁触点并检查供电，未生成文件。')
    if p.mirror=='auto' and p.mapper not in (1,4):
        check(link.mirror()==mode,'两次镜像结果不一致。')
    prg,chrdata=a
    notes=validate_data(p,prg,chrdata)
    blob=hdr+prg+chrdata
    return blob,dict(profile=asdict(p),header_mirror_bits=mode,passes=2,prg=hashes(prg),chr=hashes(chrdata),
                     headerless=hashes(prg+chrdata),file=hashes(blob),warnings=notes)
def get_raw(link,op):
    cmd,base,n={'window':('P',0x8000,32768),'pattern':('G',0,8192),'save':('S',0x6000,8192)}[op]
    a=link.block(cmd,base,n);b=link.block(cmd,base,n)
    check(a==b,'该窗口两次读取不一致，未生成文件。')
    warnings=['原始窗口的内容不能证明 Mapper、容量、RAM 类型或存档是否有效。']
    if len(set(a))<2:warnings.append('整段为同一个值，可能为空槽、空白或未开启的 RAM。')
    return a,dict(window=op,base=hex(base),passes=2,file=hashes(a),warnings=warnings)
def paths(out):
    p=Path(out)
    return p,p.with_name(p.name+'.json')
def check_target(out):
    p,q=paths(out)
    check(p.parent.is_dir(),'输出目录不存在。')
    check(not p.exists() and not q.exists(),'目标文件或校验报告已存在，请换文件名。')
def export(out,b,meta):
    p,q=paths(out)
    check_target(out)
    with p.open('xb') as f:f.write(b)
    with q.open('x',encoding='utf-8') as f:json.dump(meta,f,ensure_ascii=False,indent=2)
def run(port,action,out=None,profile=None,allow=False,log=print):
    import serial
    if action=='dump':
        profile.validate(allow)
        check(Path(out).suffix.lower()=='.nes','完整导出请选择 .nes 文件名。')
    elif out:check(Path(out).suffix.lower()!='.nes','原始窗口不能命名为 .nes。')
    if out:check_target(out)
    with serial.Serial(port,500000,timeout=3,write_timeout=2) as ser:
        time.sleep(2.4);ser.reset_input_buffer()
        link=Link(ser);link.hello()
        if action=='ping':log('FC60 固件 v1 通信正常。此项不测试卡带。');return
        if action=='probe':
            log('只读探测，不进行换页。')
            mode=link.mirror()
            a,meta=get_raw(link,'window')
            log(f'镜像线采样 {mode}，PRG 前后半段'+('相同' if a[:16384]==a[16384:] else '不同'))
            log(f'当前 32 KiB CRC32 {meta["file"]["crc32"]}，复位向量 0x{int.from_bytes(a[-4:-2],"little"):04X}')
            if len(set(a))<2:log('警告：全部为同一值，不能视作成功。')
            log('探测结果无法确定 Mapper 或实际容量。');return
        if action=='dump':b,meta=backup(link,profile,allow,log)
        else:b,meta=get_raw(link,action)
    export(out,b,meta)
    for note in meta['warnings']:log('注意  '+note)
    log('两遍一致，文件已保存到 '+str(Path(out).resolve()))
    log('SHA-256  '+meta['file']['sha256'])
def main():
    root=argparse.ArgumentParser(description='FC60 Rev B USB 读卡器')
    subs=root.add_subparsers(dest='op',required=True)
    subs.add_parser('ports',help='列出串口')
    for op in ('ping','probe','window','pattern','save','dump'):
        sub=subs.add_parser(op)
        sub.add_argument('port',help='如 COM5')
        if op not in ('ping','probe'):sub.add_argument('out')
        if op=='dump':
            for s in ('mapper','prg','chr'):sub.add_argument('--'+s,type=int,required=True)
            sub.add_argument('--mirror',choices=['auto','h','v','four'],default='auto')
            sub.add_argument('--battery',action='store_true')
            sub.add_argument('--allow-bank',action='store_true')
    a=root.parse_args()
    if a.op=='ports':
        from serial.tools.list_ports import comports
        for p in comports():print(p.device,p.description)
        return
    p=Profile(a.mapper,a.prg,a.chr,a.mirror,a.battery) if a.op=='dump' else None
    run(a.port,a.op,getattr(a,'out',None),p,getattr(a,'allow_bank',False))
if __name__=='__main__':
    try:main()
    except (ReaderError,OSError,ImportError) as e:
        print('失败  '+str(e),file=sys.stderr);sys.exit(1)
