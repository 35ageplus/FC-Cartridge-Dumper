"""Exercise Python host, packet CRC and complete compiled AVR firmware together."""
from pathlib import Path
import json,os,subprocess,sys,contextlib,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from fc60 import *
class Sim:
    def __init__(self,m,p,c,j,image):
        env=os.environ.copy()
        if (TOOLS/'package/package.json').is_file() and not (ROOT/'design/node_modules/avr8js').exists():
            env['FC60_AVR8JS']=str(TOOLS/'package')
        self.p=subprocess.Popen(['node',str(ROOT/'design/avr_model.cjs'),str(m),str(p),str(c),str(j),image.hex()],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def line(self,b):
        self.p.stdin.write(b+'\n');self.p.stdin.flush()
        r=self.p.stdout.readline().strip()
        assert r,'simulator stopped'
        return r
    def write(self,b):self.buf=bytes.fromhex(self.line(b.hex()))
    def read(self,n):r,self.buf=self.buf[:n],self.buf[n:];return r
    def stats(self):return json.loads(self.line('stats'))
    def close(self):
        self.p.stdin.close()
        assert self.p.wait(timeout=10)==0
def expect(err,fn):
    try:fn()
    except ReaderError as e:
        assert err in str(e),str(e)
        return
    raise AssertionError(err+' not detected')
def pattern(n,seed):
    return bytes(((i*37)^(i>>8)^((i>>10)*77)^((i>>13)*21)^seed)&255 for i in range(n*1024))
def verify_hex():
    # This AVR image has contiguous type 00 records followed by a single EOF.
    b=bytearray()
    done=False
    for ln in (ROOT/'firmware/fc60.hex').read_text().splitlines():
        assert ln.startswith(':') and not done
        r=bytes.fromhex(ln[1:])
        assert len(r)==r[0]+5 and sum(r)%256==0
        if r[3]==0:
            i=int.from_bytes(r[1:3],'big')
            assert i==len(b)
            b.extend(r[4:-1])
        else:
            assert r==bytes.fromhex('00000001ff')
            done=True
    assert done and b and len(b)%2==0 and len(b)<=32768
    print('Simulating checked firmware/fc60.hex, bytes',len(b))
    return b
def main():
    if not __debug__: raise RuntimeError('Run this test without -O')
    image=verify_hex()
    for m,p,c in [(0,16,8),(0,32,0),(1,64,16),(2,64,0),(3,32,32),(4,64,16)]:
        with contextlib.closing(Sim(m,p,c,int(m!=0),image)) as s:
            b=Link(s);b.hello();assert b.mirror()=='v'
            prof=Profile(m,p,c)
            blob,meta=backup(b,prof,m!=0,lambda x:None)
            assert blob[:7]==b'NES\x1a'+bytes([p//16,c//8,m*16+int(m not in [1,4])])
            assert blob[16:]==pattern(p,71)+pattern(c,202)
            if m==0 and c:
                assert get_raw(b,'save')[0]==pattern(8,13)
                assert get_raw(b,'window')[0]==pattern(16,71)*2
                assert get_raw(b,'pattern')[0]==pattern(8,202)
                expect('JP1',lambda:b.cmd('4',6,1))
                expect('范围',lambda:b.cmd('P',0x6000))
                expect('范围',lambda:b.cmd('S',0x8000))
                expect('范围',lambda:b.cmd('1',0x6000,0))
                expect('范围',lambda:b.cmd('G',0x2000))
                expect('不一致',lambda:b.cmd('B',0x8000,2))
                expect('不支持',lambda:b.cmd('Z'))
                s.write(b'FC4\x21\x06\x00\x01\x00\x00')
                assert s.buf[3]==1
                b.hello()
                assert s.stats()['writes']==0
                print('PASS lock, invalid ranges, bad opcode, conflict, CRC, raw PRG/CHR/RAM, 0 writes')
            if m: assert s.stats()['writes']>0
            print(f'PASS M{m} {p}+{c} KiB / two full reads + iNES + expected payload /',s.stats(),flush=True)
    expect('显式',lambda:Profile(4,128,128).validate(False))
    expect('各页',lambda:validate_data(Profile(2,64,0),pattern(16,71)*4,b''))
    expect('同一个值',lambda:validate_data(Profile(0,16,8),bytes(16384),bytes(8192)))
    expect('安全',lambda:conflict_addr(b'\xff'*100,0x8000,2))
    class Bad:
        def __init__(self):self.n=0
        def block(self,*args):
            self.n+=1
            return pattern(32,self.n)
        def mirror(self):return 'v'
    expect('不一致',lambda:backup(Bad(),Profile(0,32,0),log=lambda _:None))
    with tempfile.TemporaryDirectory() as temp:
        f=Path(temp)/'test.nes'
        export(f,blob,meta)
        expect('已存在',lambda:export(f,blob,meta))
        assert json.loads(paths(f)[1].read_text(encoding='utf8'))['file']==hashes(f.read_bytes())
    print('PASS host safeguards: explicit bank consent, stuck data, duplicates, conflict refusal, mismatch, no overwrite')
if __name__=='__main__':main()
