"""Electrical netlist, THT placement and manufacturing footprint dimensions (millimetres)."""
from dataclasses import dataclass
from pathlib import Path
import csv, json, math, subprocess, sys, uuid
ROOT=Path(__file__).resolve().parents[1]
HW=ROOT/'hardware'
TMP=ROOT/'check'
W,H=96.52,86.36
g=.3175
def uid(name): return str(uuid.uuid5(uuid.NAMESPACE_URL,'fc-reader-a/'+name))
G,V='GND','VCC'
parts={}
@dataclass
class Pad:
    ref:str
    no:int
    name:str
    net:str
    x:float
    y:float
    dia:float
    drill:float

class Part:
    def __init__(self,ref,value,fp,pins,points,dia=1.62,drill=.9):
        self.ref,self.value,self.fp=ref,value,fp
        self.pads=[]
        parts[ref]=self
        assert len(points)==len(pins)
        for i,((x,y),p) in enumerate(zip(points,pins),1):
            name,net=p if isinstance(p,tuple) else (str(i),p)
            assert abs(round(x/g)-x/g)<1e-6 and abs(round(y/g)-y/g)<1e-6
            self.pads.append(Pad(ref,i,name,net,round(x,5),round(y,5),dia,drill))
def row(x,y,n,dx=2.54):
    return [(x+i*dx,y) for i in range(n)]
# Physical slot, viewed from above, board text upright. Pin 1 nearest the operator on the left.
fc=[G]+['A'+str(i) for i in range(11,-1,-1)]+['CPU_RW',None,G,'nRD','MIR']+['A'+str(i) for i in range(6,-1,-1)]+['P'+str(i) for i in range(4)]+[V,V,'M2','A12','A13','A14']+['C'+str(i) for i in range(7,-1,-1)]+['nROM',None,None,'nWR',None,'nPA13']+['A'+str(i) for i in range(7,13)]+['PA13','P7','P6','P5','P4']
fc_names='GND CA11 CA10 CA9 CA8 CA7 CA6 CA5 CA4 CA3 CA2 CA1 CA0 R/W /IRQ GND /RD CIRAM_A10 PA6 PA5 PA4 PA3 PA2 PA1 PA0 PD0 PD1 PD2 PD3 +5V +5V M2 CA12 CA13 CA14 CD7 CD6 CD5 CD4 CD3 CD2 CD1 CD0 /ROMSEL AUDIO_IN AUDIO_OUT /WR /CIRAM_CE /PA13 PA7 PA8 PA9 PA10 PA11 PA12 PA13 PD7 PD6 PD5 PD4'.split()
assert len(fc)==len(fc_names)==60
Part('J1','FC-60 2.54 x 5.08','FC60',list(zip(fc_names,fc)),row(11.43,12.7,30)+row(11.43,7.62,30),1.8,1.05)
nano_names='TX RX RST GND D2 D3 D4 D5 D6 D7 D8 D9 D10 D11 D12 D13 3V3 AREF A0 A1 A2 A3 A4 A5 A6 A7 5V RST GND VIN'.split()
nano=[None,None,None,G]+['D'+str(i) for i in range(8)]+['LAT0','SER0','MIR','CLK0',None,None,'M2','nROM','nRD','nBUF','WREQ','CPU_RW',None,None,'USB5',None,G,None]
Part('A1','Nano ATmega328P 5V','Nano_30',list(zip(nano_names,nano)),row(40.64,59.69,15,-2.54)+row(5.08,74.93,15),1.72,1.02)
def dip(ref,value,ns,pins,x,y):
    n=len(ns)//2
    assert len(ns)==len(pins)
    Part(ref,value,'DIP'+str(2*n),list(zip(ns,pins)),row(x,y,n,-2.54)+row(x-2.54*(n-1),y+7.62,n))
for i,x in enumerate([66.04,20.32]):
    bits=['A'+str(k) if k<15 else None for k in range(8*i,8*i+8)]
    dip('U'+str(i+1),'74HC595','QB QC QD QE QF QG QH GND QHOUT /CLR SRCLK RCLK /OE SER QA VCC'.split(),
        bits[1:]+[G,'CHAIN' if not i else None,V,'CLK','LAT',G,'SER' if not i else 'CHAIN',bits[0],V],x,24.13)
for i,(x,y) in enumerate([(45.72,31.75),(92.71,24.13)]):
    dip('U'+str(i+3),'74HCT245','DIR A0 A1 A2 A3 A4 A5 A6 A7 GND B7 B6 B5 B4 B3 B2 B1 B0 /OE VCC'.split(),
        [V if i else 'CPU_RW']+[('P' if i else 'T')+str(k) for k in range(8)]+[G]+['D'+str(k) for k in range(7,-1,-1)]+['nRD' if i else 'nBUF',V],x,y)
def pair(ref,value,fp,a,b,x,y,dx,dy=0,dia=1.62,drill=.85):
    Part(ref,value,fp,[a,b],[(x,y),(x+dx,y+dy)],dia,drill)
for i in range(8):
    pair('R'+str(1+i),'330R','R_7.62','C'+str(i),'T'+str(i),43.18-i*2.54,20.32,0,7.62)
for i,(x,y,net,rail) in enumerate([(49.53,48.26,'nROM',V),(49.53,52.07,'nRD',V),(49.53,55.88,'M2',G),(49.53,59.69,'nBUF',V),(49.53,63.50,'CPU_RW',V),(67.31,42.545,'nWR',V),(67.31,46.355,'PA13',G),(67.31,50.165,'nPA13',V),(7.62,40.64,'CLK',G),(7.62,44.45,'LAT',G),(7.62,48.26,'SER',G)]):
    pair('R'+str(9+i),'10k' if i<5 or i>=8 else '1k','R_7.62',net,rail,x,y,7.62)
for i,(x,net) in enumerate([(6.35,'CLK'),(10.16,'LAT'),(13.97,'SER')]):
    pair('R'+str(20+i),'68R','R_7.62',net,net+'0',x,50.8,0,7.62)
# Split the 68R group away from the Nano header.
for i in range(20,23):
    for p in parts['R'+str(i)].pads:
        p.y=round(p.y-1.27,5)
        p.x=round(p.x+12.7,5)
for i,(x,y) in enumerate([(66.04,35.56),(20.32,35.56),(45.72,43.18),(92.71,35.56)]):
    pair('C'+str(i+1),'100n','C_2.54',V,G,x,y,-2.54)
pair('C5','4.7u 16V','CP_2.54',V,G,90.17,44.45,-2.54,dia=1.75)
pair('C6','100n','C_2.54',V,G,11.43,20.32,-2.54)
pair('F1','PTC 0.30A','PTC_5.08','USB5',V,49.53,72.39,5.08,dia=1.9,drill=1)
pair('JP1','BANK','Jumper_2.54','WREQ','CPU_RW',66.04,60.96,2.54,dia=1.8,drill=1.02)
pair('TP1','TEST','Test_5.08',V,G,82.55,60.96,5.08,dia=2.1,drill=1)
pair('C7','100n','C_2.54_R',V,G,83.82,20.32,2.54)
# Keep both upper corners clear of the full slot body and lower left clear of USB.
holes=[(3.81,19.05),(92.71,19.05),(3.81,82.55),(92.71,82.55)]
pads=[p for comp in parts.values() for p in comp.pads]
nets=sorted(set(p.net for p in pads if p.net))
nets={n:i+1 for i,n in enumerate(nets)}
def width(n):
    return 0.46 if n in (V,'USB5') else 0.36 if n==G else 0.20
def router_input():
    with (TMP/'router.in').open('w',encoding='ascii') as f:
        print(int(round(W/g))+1,int(round(H/g))+1,len(nets),len(pads)+len(holes),file=f)
        for n,k in nets.items():
            print(k,n,width(n),file=f)
        for p in pads:
            print(nets.get(p.net,0),round(p.x/g),round(p.y/g),p.dia/2,file=f)
        for x,y in holes:
            print(0,round(x/g),round(y/g),3.0,file=f)
    with (HW/'connections.csv').open('w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f)
        out.writerow(['Ref','Pin','Function','Net','X_mm','Y_mm','Pad_mm','Drill_mm'])
        for p in pads: out.writerow([p.ref,p.no,p.name,p.net or 'NC',p.x,p.y,p.dia,p.drill])
if __name__=='__main__':
    for i,p in enumerate(pads):
        for q in pads[:i]:
            d=math.hypot(p.x-q.x,p.y-q.y)-(p.dia+q.dia)/2
            if d<.5: print('pad space',p,q,d)
        for x,y in holes:
            d=math.hypot(p.x-x,p.y-y)-p.dia/2
            if d<3.1: print('hole space',p,d)
    print(len(pads),'pads',len(nets),'nets')
    router_input()
