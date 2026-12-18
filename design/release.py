"""Check the committed FC60 Gerber ZIP, or build a fresh copy with --rebuild."""
from pathlib import Path
import argparse, re, hashlib, zipfile, csv, math, collections, subprocess, tempfile
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union
from shapely import STRtree
from board import ROOT,HW,W,H,holes
FAB=ROOT/'fabrication'
NAME='FC60-RevB-JLCPCB.zip'
LAYERS=['F_Cu.gtl','B_Cu.gbl','F_Mask.gts','B_Mask.gbs','F_Silkscreen.gto',
        'B_Silkscreen.gbo','Edge_Cuts.gm1','PTH.drl','NPTH.drl']
FILES=['FC60_RevB-'+x for x in LAYERS]
pads={(p['Ref'],int(p['Pin'])):p for p in csv.DictReader((HW/'connections.csv').open(encoding='utf-8-sig'))}
def net(ref,i):return pads[(ref,i)]['Net']
def board_contract():
    # Fixed pin map, checked against the FC sources cited in docs. No external library required.
    expected = """GND A11 A10 A9 A8 A7 A6 A5 A4 A3 A2 A1 A0 CPU_RW NC
                  GND nRD MIR A6 A5 A4 A3 A2 A1 A0 P0 P1 P2 P3 VCC
                  VCC M2 A12 A13 A14 C7 C6 C5 C4 C3 C2 C1 C0 nROM NC
                  NC nWR NC nPA13 A7 A8 A9 A10 A11 A12 PA13 P7 P6 P5 P4""".split()
    assert len(expected)==60
    for k,n in enumerate(expected,1):
        assert n==net('J1',k),(k,n,net('J1',k))
    for i,n in enumerate(['GND']+['D'+str(j) for j in range(8)]+['LAT0','SER0','MIR','CLK0'],4):assert net('A1',i)==n
    for i,n in enumerate(['M2','nROM','nRD','nBUF','WREQ','CPU_RW'],19):assert net('A1',i)==n
    assert [net('A1',k) for k in (27,29)]==['USB5','GND']
    assert [net('JP1',k) for k in (1,2)]==['WREQ','CPU_RW']
    for i in range(8):
        for ref,t in [('U3','T'),('U4','P')]:
            assert net(ref,2+i)==t+str(i) and net(ref,18-i)=='D'+str(i)
        assert net('R'+str(i+1),1)=='C'+str(i) and net('R'+str(i+1),2)=='T'+str(i)
    for i in range(15):assert net('U1' if i<8 else 'U2',[15,1,2,3,4,5,6,7][i%8])=='A'+str(i)
    for ref in ('U1','U2'):assert [net(ref,k) for k in (8,10,11,12,13,16)]==['GND','VCC','CLK','LAT','GND','VCC']
    assert [net('U1',14),net('U1',9),net('U2',14)]==['SER','CHAIN','CHAIN']
    assert [net('U3',1),net('U3',19),net('U4',1),net('U4',19)]==['CPU_RW','nBUF','VCC','nRD']
    print('PASS independent FC reference (60 pins), Nano, bus buffer and shift register checks')
def drill(D,s):
    txt=(D/f'FC60_RevB-{s}.drl').read_text()
    assert 'METRIC' in txt and txt.strip().endswith('M30')
    diam={k:float(v) for k,v in re.findall(r'^T(\d+)C([\d.]+)',txt,re.M)}
    pts=[]
    for l in txt.splitlines():
        if re.fullmatch(r'T\d+',l):t=diam[l[1:]]
        if l.startswith('X'):
            a,b=map(float,l[1:].split('Y'));pts.append((a,-b,t))
    return pts
def absxy(x,y):return (round(90+float(x),6),round(60+float(y),6))
def gerber(D,suffix,mask=False):
    text=next(D.glob('*.'+suffix)).read_text()
    assert '%FSLAX46Y46*%' in text and '%MOMM*%' in text and text.rstrip().endswith('M02*')
    assert not any(t in text for t in ('%LPC','G02*','G03*'))
    aperture={k:float(d) for k,d in re.findall(r'%ADD(\d+)C,([\d.]+)\*%',text)}
    flashes={};regions=[];inside=False;prev=None;pin=None
    for l in text.splitlines():
        if l.startswith('%TO.P,'):
            _,ref,no,*_=l.split(',');pin=(ref,int(no.split('*')[0]))
        if re.fullmatch(r'D\d+\*',l):dia=aperture[l[1:-1]]
        if l=='G36*':inside=True;pts=[]
        elif l=='G37*':
            assert inside;inside=False
            regions.append(Polygon(pts).buffer(0))
        elif l.startswith('X'):
            mt=re.fullmatch(r'X(-?\d+)Y(-?\d+)D0([123])\*',l)
            assert mt,l
            x,y,op=map(int,mt.groups());xy=(x/1e6,-y/1e6)
            if inside:pts.append(xy)
            elif op==3:
                assert xy not in flashes
                flashes[xy]=dia
                if not mask:
                    if pin:
                        pp=pads[pin]
                        assert absxy(pp['X_mm'],pp['Y_mm'])==xy and float(pp['Pad_mm'])==dia
                        pin=None
                    else:assert dia==.70
                    regions.append(Point(*xy).buffer(dia/2,quad_segs=24))
            elif op==1:
                assert dia in (.2,.36,.46)
                regions.append(LineString([prev,xy]).buffer(dia/2,quad_segs=16))
            prev=xy
    assert not inside
    if mask:return flashes
    union=unary_union(regions)
    pieces=list(union.geoms)
    return flashes,pieces
def verify(D):
    board_contract()
    edge=next(D.glob('*.gm1')).read_text()
    outline=[(int(x)/1e6,-int(y)/1e6) for x,y in re.findall(r'X(-?\d+)Y(-?\d+)D0[12]',edge)]
    assert outline==[absxy(x,y) for x,y in [(0,0),(W,0),(W,H),(0,H),(0,0)]]
    print('PASS closed outline',W,'x',H,'mm')
    f,a=gerber(D,'gtl');b,c=gerber(D,'gbl')
    assert f==b
    mask=gerber(D,'gts',True);assert mask==gerber(D,'gbs',True)
    coords={absxy(p['X_mm'],p['Y_mm']):p for p in pads.values()}
    assert set(coords)<=set(f)
    assert all(abs(mask[k]-f[k]-.10)<.0001 for k in coords)
    assert len(mask)==len(pads)+4 and not any(k in mask for k in f if f[k]==.7)
    print('PASS matching outer pads and masks, tented vias')
    np=drill(D,'NPTH');pl=drill(D,'PTH')
    exp={absxy(*h):3.2 for h in holes}
    assert len(np)==len(exp) and all(exp[(x,y)]==d for x,y,d in np)
    assert len(pl)==len(f)
    left=set(f)
    for x,y,d in pl:
        k=min(left,key=lambda v:math.dist((x,y),v));left.remove(k)
        assert math.dist((x,y),k)<.0008 and d==(float(coords[k]['Drill_mm']) if k in coords else .30)
    print('PASS drill registration:',len(pl),'plated =',len(pads),'component +',len(f)-len(pads),'via,',len(np),'NPTH')
    # Reconstruct connected copper polygons, with no reference to Gerber net labels.
    # Merge components at each plated hole. Compare resulting islands to design terminal sets.
    ta,tc=STRtree(a),STRtree(c)
    parent=list(range(len(a)+len(c)))
    def root(i):
        while parent[i]!=i:i=parent[i]
        return i
    terminal={}
    for xy in f:
        p=Point(xy)
        i,=ta.query(p,predicate='intersects')
        j,=tc.query(p,predicate='intersects')
        parent[root(i)]=root(j+len(a))
        terminal[xy]=i
    actual=collections.defaultdict(set);expected=collections.defaultdict(set)
    for k,p in coords.items():
        key=p['Ref']+'.'+p['Pin']
        n=p['Net']
        expected[n if n!='NC' else 'NC-'+key].add(key)
        actual[root(terminal[k])].add(key)
    assert set(map(frozenset,actual.values()))==set(map(frozenset,expected.values()))
    print('PASS physical Gerber connectivity:',len(actual),'terminal groups (including NC pads), no opens/shorts')
    assert all((D/name).is_file() for name in FILES)
    for ft in ['gtl','gbl','gts','gbs','gto','gbo','gm1']:
        assert next(D.glob('*.'+ft)).read_bytes().strip().endswith(b'M02*')

def replot(cli, folder):
    pcb=HW/'FC60_RevB.kicad_pcb'
    for tool, action, path, flags in [
        ('sch','erc',pcb.with_suffix('.kicad_sch'),[]),
        ('pcb','drc',pcb,['--schematic-parity','--all-track-errors'])
    ]:
        subprocess.run([cli,tool,action,'--severity-all','--exit-code-violations',
                        *flags,'-o',folder/(action+'.txt'),path],check=True)
    layers='F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts'
    for action,flags in [('gerbers',['-l',layers]),('drill',['--excellon-separate-th'])]:
        subprocess.run([cli,'pcb','export',action,*flags,'-o',folder,pcb],check=True)

def main():
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rebuild',action='store_true',help='Run KiCad checks and export a new ZIP under build/')
    parser.add_argument('--cli',default='kicad-cli',help='Location of KiCad 9 CLI')
    args=parser.parse_args()
    pack=(ROOT/'build' if args.rebuild else FAB)/NAME
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        if args.rebuild:
            replot(args.cli,folder)
        else:
            with zipfile.ZipFile(pack) as archive:
                assert sorted(archive.namelist())==sorted(FILES) and archive.testzip() is None
                for name in FILES:
                    (folder/name).write_bytes(archive.read(name))
        verify(folder)
        if args.rebuild:
            pack.parent.mkdir(exist_ok=True)
            with zipfile.ZipFile(pack,'w',zipfile.ZIP_DEFLATED) as archive:
                for name in FILES:
                    archive.write(folder/name,name)
        with zipfile.ZipFile(pack) as archive:
            assert archive.testzip() is None and all(archive.read(n)==(folder/n).read_bytes() for n in FILES)
    print('PASS ZIP integrity and content:',pack.name)
    print('SHA256',hashlib.sha256(pack.read_bytes()).hexdigest())
if __name__=='__main__':main()
