"""Generate embedded KiCad symbols, placed schematic, and a local symbol library."""
from pcb import *
S=1.27
def group(c):
    r=c.ref
    if r[0]=='R':return 'Resistor'
    if r[0]=='C':return 'Electrolytic' if r=='C5' else 'Capacitor'
    if r[0]=='U':return c.value
    return {'J1':'FC60','A1':'Nano328','JP1':'WriteLink','TP1':'Probe','F1':'PTC'}[r]
def typ(c,p):
    if not p.net or p.net in (V,G):return 'passive'
    if c.ref=='A1':
        if p.name in ('D12','A5'):return 'input'
        if p.name=='5V':return 'power_out'
        return 'bidirectional' if p.net in ['D'+str(i) for i in range(8)] else 'output'
    if c.ref=='J1':
        if p.no==18 or p.no in [26,27,28,29,57,58,59,60]:return 'output'
        if 36<=p.no<=43:return 'bidirectional'
        return 'input'
    if c.ref in ['U1','U2']:return 'output' if p.no<=7 or p.no in (9,15) else 'input'
    if c.ref in ['U3','U4']:
        if p.no in (1,19):return 'input'
        if c.ref=='U4':return 'input' if p.no<10 else 'tri_state'
        return 'bidirectional'
    return 'passive'
def dims(c):
    count=len(c.pads)//2
    wide=14 if count==30 else (10 if count>1 else 2)
    return wide, (count-1)*1.5+(2 if count>1 else 1)
def coords(c):
    m=len(c.pads)//2
    w,h=dims(c)
    for i,p in enumerate(c.pads):
        j=i%m if c.ref=='J1' or i<m else m-1-(i%m)
        yield p,(-1 if i<m else 1)*(w+3),1.5*(m-1)-3*j
def pos(x,y):return xy(S*x,S*y)
def eff(z=1.16,hide=False,just=''):
    return f'(effects (font (size {z} {z}))'+(f' (justify {just})' if just else '')+(' hide' if hide else '')+')'
def prop(i,value,x=0,y=0):
    typ=['Reference','Value','Footprint','Datasheet'][i]
    return f'(property "{typ}" "{value}" (id {i}) (at {pos(x,y)} 0) {eff(1.40 if not i else 1.22,i>=2)})'
def symbol(c,local):
    name=group(c); ref=c.ref.rstrip('0123456789')
    width,height=dims(c)
    pre='FC:' if local else ''
    pinhide='(pin_numbers hide) (pin_names hide)' if len(c.pads)==2 else '(pin_names (offset 1.0))'
    a=[f'(symbol "{pre}{name}" {pinhide} (in_bom yes) (on_board yes)',prop(0,ref,0,height+4),prop(1,name,0,height+2),prop(2,''),prop(3,''),f'(symbol "{name}_0_1"']
    def seg(x,y,X,Y):
        a.append(f'(polyline (pts (xy {pos(x,y)}) (xy {pos(X,Y)})) (stroke (width 0.25) (type default)) (fill (type none)))')
    if ref=='C':
        for side in [-1,1]:
            seg(side*2,0,side*.4,0);seg(side*.4,-1.4,side*.4,1.4)
        if name=='Electrolytic':seg(-1.7,1,-.85,1);seg(-1.28,.6,-1.28,1.4)
    else:
        a.append(f'(rectangle (start {pos(-width,height)}) (end {pos(width,-height)}) (stroke (width 0.254) (type default)) (fill (type background)))')
        if ref=='F':seg(-2,0,2,0)
        if ref in ('TP','JP'):
            for side in (-1,1):
                a.append(f'(circle (center {pos(side,0)}) (radius 0.6) (stroke (width 0.18) (type default)) (fill (type none)))')
    a+=[')',f'(symbol "{name}_1_1"']
    for p,x,y in coords(c):
        pname=p.name if len(c.pads)>2 else '~'
        a.append(f'(pin {typ(c,p)} line (at {pos(x,y)} {0 if x<0 else 180}) (length 3.81) (name "{pname}" {eff()}) (number "{p.no}" {eff(1.05)}))')
    return '\n'.join(a+['))'])
def mounting_symbol(local):
    prefix = "FC:" if local else ""
    return f'''(symbol "{prefix}MountingHole_M3" (pin_numbers hide) (pin_names hide) (in_bom no) (on_board yes)
    {prop(0,'H',0,4)} {prop(1,'M3',0,-4)} {prop(2,'FC:M3')} {prop(3,'')}
    (symbol "MountingHole_M3_0_1"
     (circle (center 0 0) (radius 2.54) (stroke (width 0.2) (type default)) (fill (type none)))
     (circle (center 0 0) (radius 1.6) (stroke (width 0.2) (type default)) (fill (type none)))))'''
def sch():
    libs={group(c):c for c in parts.values()}
    (HW/'FC.kicad_sym').write_text('(kicad_symbol_lib (version 20211014) (generator kicad_symbol_editor)\n'+mounting_symbol(False)+'\n'+'\n'.join(symbol(c,False) for c in libs.values())+'\n)\n',encoding='utf8')
    (HW/'sym-lib-table').write_text('(sym_lib_table (lib (name "FC")(type "KiCad")(uri "\u0024{KIPRJMOD}/FC.kicad_sym")(options "")(descr "FC60 local")))\n')
    a=['(kicad_sch (version 20211123) (generator eeschema)',f'(uuid {uid("root")}) (paper "A3")','(title_block (title "FC60  /  Cartridge reader") (rev "B") (company "5 V   |   USB   |   60 contacts"))','(lib_symbols']
    a.append(mounting_symbol(True))
    a.extend(symbol(c,True) for c in libs.values());a+=[')']
    inst=[]
    def text(x,y,t,sz=1.4):
        a.append(f'(text "{t}" (at {pos(x,y)} 0) {eff(sz,False,"left")} (uuid {uid("note"+t)}))')
    def line(x,y,X,Y):
        a.append(f'(polyline (pts (xy {pos(x,y)}) (xy {pos(X,Y)})) (stroke (width .24) (type solid)) (fill (type none)) (uuid {uid("line"+str(x)+str(y))}))')
    def place(ref,X,Y):
        c=parts[ref];symid=uid("symbol-"+ref);fp='FC:'+fpname(c)
        w,h=dims(c)
        name='FC:'+group(c)
        a.append(f'(symbol (lib_id "{name}") (at {pos(X,Y)} 0) (unit 1) (in_bom yes) (on_board yes) (uuid {symid})')
        if len(c.pads)==2:
            a.extend([prop(0,ref,X-3,Y-2.6),prop(1,c.value,X+3.3,Y-2.6)])
        else:a.extend([prop(0,ref,X,Y-h-4),prop(1,c.value,X,Y-h-2)])
        a.extend([prop(2,fp,X,Y),prop(3,'',X,Y)])
        for p in c.pads:a.append(f'(pin "{p.no}" (uuid {uid("pin"+ref+"-"+str(p.no))}))')
        a.append(')')
        inst.append(f'(path "/{symid}" (reference "{ref}") (unit 1) (value "{c.value}") (footprint "{fp}"))')
        for p,x,y in coords(c):
            key=ref+'-'+str(p.no)
            start=pos(X+x,Y-y);end=pos(X+x+(2 if x>0 else -2),Y-y)
            if p.net is None:
                a.append(f'(no_connect (at {start}) (uuid {uid("nc"+key)}))')
                continue
            a.append(f'(wire (pts (xy {start}) (xy {end})) (stroke (width 0) (type default)) (uuid {uid("wire"+key)}))')
            a.append(f'(global_label "{p.net}" (shape bidirectional) (at {end} {0 if x>0 else 180}) {eff(1.05,False,"left" if x>0 else "right")} (uuid {uid("net"+key)}))')
    text(15,16,'FC60     /     USB CARTRIDGE READER                                             REV B     .     ATmega328P     /     16 MHz',2.55)
    line(15,21,315,21)
    for x,s in [(15,'01    Cartridge'),(85,'02    USB controller'),(153,'03    Address and data paths'),(271,'04    CPU series')]:text(x,27,s,1.82)
    place('J1',44,83.5);place('A1',111,61)
    place('U1',174,47.5);place('U2',234,47.5)
    place('U3',174,96.5);place('U4',234,96.5)
    for i in range(8):place('R'+str(i+1),291,40+10*i)
    text(85,91,'D12 / MISO samples CIRAM A10.')
    text(85,96,'A5 monitors the actual CPU R/W level.')
    text(85,101,'A4 drives R/W only through JP1.')
    text(85,110,'Remove JP1 for physical read lock.',1.55)
    place('JP1',111,120)
    text(153,69,'SPI mode 0   /   U1 receives the low byte. U2 receives the high byte.')
    text(153,119,'U3 and U4 share D0..D7. Enable only one at a time.')
    text(153,124,'A0..A12 are shared by CPU and PPU. PPU writes are disabled.')
    text(271,119,'330 ohms per line.')
    text(271,124,'Match ROM data on conflict boards.')
    line(15,134,315,134)
    for x,s in [(15,'05    USB supply'),(85,'06    Idle levels'),(152,'07    Pattern table'),(218,'08    SPI damping'),(271,'09    Bypass')]:text(x,141,s,1.72)
    place('F1',43,154);place('TP1',43,165);place('C5',43,176)
    text(15,186,'TP1 pin 1 = VCC. Pin 2 = GND.')
    text(15,191,'Check 4.75 to 5.25 V at the slot under load.')
    for i in range(5):place('R'+str(9+i),111,154+10*i)
    for i in range(3):
        place('R'+str(14+i),175,154+10*i)
        place('R'+str(17+i),175,185+10*i)
        place('R'+str(20+i),237,154+10*i)
    for i,k in enumerate([1,2,3,4,6,7]):place('C'+str(k),291,154+8*i)
    text(15,204,'J1 front row 1..30 faces the Nano. Disconnect USB before inserting a cartridge.',1.43)
    text(15,211,'n = active low. VCC is the fused USB rail. Never inject power at TP1.',1.43)
    text(218,183,'10    M3 mounting / NPTH 3.2 mm',1.60)
    for i in range(1,5):
        ref='H'+str(i)
        symid=uid('symbol-'+ref)
        X,Y=221+11*(i-1),193
        a.append(f'''(symbol (lib_id "FC:MountingHole_M3") (at {pos(X,Y)} 0) (unit 1)
            (in_bom no) (on_board yes) (uuid {symid})
            {prop(0,ref,X,Y-4)} {prop(1,'M3',X,Y+4)} {prop(2,'FC:M3',X,Y)} {prop(3,'',X,Y)})''')
        inst.append(f'(path "/{symid}" (reference "{ref}") (unit 1) (value "M3") (footprint "FC:M3"))')
    a+=['(sheet_instances (path "/" (page "1")))','(symbol_instances',*inst,'))']
    (HW/'FC60_RevB.kicad_sch').write_text('\n'.join(a),encoding='utf-8')
if __name__=='__main__':sch()
