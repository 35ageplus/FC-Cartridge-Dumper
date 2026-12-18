"""Generate a self-contained KiCad PCB and project-local footprints."""
from board import *
def fmt(t): return f'{t:.5f}'.rstrip('0').rstrip('.') or '0'
def xy(x,y): return f'{fmt(x)} {fmt(y)}'
def at(x,y): return xy(90+x,60+y)
def font(sz,th=.15,rev=False):
    return f'(effects (font (size {sz} {sz}) (thickness {th}))'+(' (justify mirror)' if rev else '')+')'
def fpname(c):
    return c.fp+('_V' if c.ref.startswith('R') and c.pads[0].x==c.pads[1].x else '')
def pcb_net(a):return a.net or 'unconnected-('+a.ref+'-'+a.name.replace('/','{slash}')+'-Pad'+str(a.no)+')'
pcb_nets=dict(nets)
for a in pads:
    if not a.net: pcb_nets[pcb_net(a)]=len(pcb_nets)+1
def footprint(c,lib=False):
    p=c.pads[0]
    fp=fpname(c)
    name=fp if lib else 'FC:'+fp
    ref='REF**' if lib else c.ref
    val=fp if lib else c.value
    pos='(version 20221018) (generator pcbnew)' if lib else ''
    t=[f'(footprint "{name}" {pos} (layer "F.Cu")']
    if not lib:
        t.extend([f'(at {at(p.x,p.y)})',f'(tstamp {uid("fp-"+ref)}) (path "/{uid("symbol-"+ref)}")'])
    t.extend(['(attr through_hole)',f'(fp_text reference "{ref}" (at 0 -2) (layer "F.SilkS") hide {font(.9)})',f'(fp_text value "{val}" (at 0 2) (layer "F.Fab") hide {font(.9)})'])
    def line(x,y,X,Y,w=.16,l='F.SilkS'):
        t.append(f'(fp_line (start {xy(x,y)}) (end {xy(X,Y)}) (stroke (width {w}) (type solid)) (layer "{l}"))')
    def rect(x,y,X,Y,w=.16,l='F.SilkS'):
        for u,v in [((x,y),(X,y)),((X,y),(X,Y)),((X,Y),(x,Y)),((x,Y),(x,y))]:line(*u,*v,w,l)
    if fp.startswith("DIP"):
        xl=-(len(c.pads)//2-1)*2.54-1.15
        rect(xl,1.25,1.15,6.37)
        for l in [(1.15,2.65,-.1,3.81),(-.1,3.81,1.15,4.97),(-.7,1.75,.3,1.75)]:line(*l,.25)
        rect(xl-.15,-1.15,1.3,8.77,.1,'F.Fab')
    elif fp=='FC60':
        rect(-4.1,-8.65,77.76,3.57)
        line(-.8,1.4,.8,1.4,.32)
        rect(-4.1,-8.65,77.76,3.57,.1,'F.Fab')
    elif fp=='Nano_30':
        rect(-39.55,-1.28,3.3,16.52)
        rect(-39.55,3.6,-31.8,11.64)
        line(-39.1,7.62,-33.2,7.62,.2)
        line(-39.1,7.62,-37.25,6.1,.2)
        line(-39.1,7.62,-37.25,9.14,.2)
        rect(-39.55,-1.28,3.3,16.52,.1,'F.Fab')
    elif c.ref[0]=='R':
        if fp.endswith('_V'):rect(-1,1.18,1,6.44,.13)
        else:rect(1.18,-1,6.44,1,.13)
    elif fp=='C_2.54_R':rect(-1.10,-1.25,3.64,1.25,.13)
    elif fp.startswith('C_'):rect(-3.64,-1.25,1.10,1.25,.13)
    elif fp.startswith('CP'):
        t.append('(fp_circle (center -1.27 0) (end 1.45 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS"))')
    elif fp.startswith('PTC'):rect(-1.55,-1.8,6.63,1.8)
    elif fp.startswith('Jumper'):rect(-1.28,-1.28,3.82,1.28)
    elif fp.startswith('Test'):rect(-1.5,-1.5,6.58,1.5)
    for a in c.pads:
        extra=''
        if not lib:
            extra+=f' (net {pcb_nets[pcb_net(a)]} "{pcb_net(a)}")'
            extra+=f' (pinfunction "{a.name}") (tstamp {uid(ref+"-"+str(a.no))})'
        t.append(f'(pad "{a.no}" thru_hole circle (at {xy(a.x-p.x,a.y-p.y)}) (size {a.dia} {a.dia}) (drill {a.drill}) (layers "*.Cu" "*.Mask"){extra})')
    t.append(')')
    return '\n'.join(t)
def build():
    router_input()
    pro={'board':{'design_settings':{'rules':{'min_clearance':0.2,'min_track_width':0.2,'min_via_diameter':.6,'min_through_hole_diameter':.30,'min_hole_clearance':.28,'min_hole_to_hole':.25,'min_copper_edge_clearance':.4,'min_silk_clearance':.1,'min_text_height':.75,'min_text_thickness':.12,'min_via_annular_width':.15},'drc_exclusions':[]}},
         'meta':{'filename':'FC60_RevB.kicad_pro','version':1},'net_settings':{'classes':[{'name':'Default','clearance':.20,'track_width':.2,'via_diameter':.7,'via_drill':.30,'bus_width':12,'wire_width':6,'line_style':0,'diff_pair_gap':.25,'diff_pair_via_gap':.25,'diff_pair_width':.2,'microvia_diameter':.3,'microvia_drill':.1,'pcb_color':'rgba(0, 0, 0, 0.000)','schematic_color':'rgba(0, 0, 0, 0.000)'}],'meta':{'version':3}}}
    (HW/'FC60_RevB.kicad_pro').write_text(json.dumps(pro,indent=2))
    (HW/'FC.pretty').mkdir(exist_ok=True)
    (HW/'fp-lib-table').write_text('(fp_lib_table (lib (name "FC")(type "KiCad")(uri "\u0024{KIPRJMOD}/FC.pretty")(options "")(descr "FC60 local")))\n')
    b=['''(kicad_pcb (version 20221018) (generator pcbnew)
    (general (thickness 1.6)) (paper "A4")
    (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (32 "B.Adhes" user "B.Adhesive") (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user) (35 "F.Paste" user) (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user) (39 "F.Mask" user) (40 "Dwgs.User" user) (41 "Cmts.User" user) (44 "Edge.Cuts" user)
    (46 "B.CrtYd" user) (47 "F.CrtYd" user) (48 "B.Fab" user) (49 "F.Fab" user))
    (setup (pad_to_mask_clearance 0.05) (aux_axis_origin 90 60)) (net 0 "")''']
    b.extend(f'(net {i} "{n}")' for n,i in pcb_nets.items())
    for c in parts.values():
        (HW/'FC.pretty'/(fpname(c)+'.kicad_mod')).write_text(footprint(c,True))
        b.append(footprint(c))
    for i,(x,y) in enumerate(holes,1):
        b.append(f'''(footprint "FC:M3" (layer "F.Cu") (at {at(x,y)}) (attr exclude_from_pos_files exclude_from_bom)
        (fp_text reference "H{i}" (at 0 0) (layer "F.SilkS") hide {font(1)}) (fp_text value "M3" (at 0 0) (layer "F.Fab") hide {font(1)})
        (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask"))
        (fp_circle (center 0 0) (end 2.95 0) (stroke (width .14) (type solid)) (fill none) (layer "F.SilkS")))''')
    (HW/'FC.pretty'/'M3.kicad_mod').write_text(b[-1].replace('FC:M3','M3').replace('(layer "F.Cu") (at '+at(x,y)+')','(version 20221018) (generator pcbnew) (layer "F.Cu")').replace('"H4"','"REF**"'))
    # Mounting holes are real schematic objects so that syncing a netlist keeps them.
    for i in range(1,5):
        ref=f'H{i}'
        j=i-5
        b[j]=b[j].replace('(attr exclude_from_pos_files',f'(path "/{uid("symbol-"+ref)}") (tstamp {uid("fp-"+ref)}) (attr exclude_from_pos_files')
    def label(x,y,s,h=.92,r=0,w=.15,back=False):
        layer='B.SilkS' if back else 'F.SilkS'
        b.append(f'(gr_text "{s}" (at {at(x,y)} {r}) (layer "{layer}") {font(h,w,back)})')
    def line(x,y,X,Y,w=.18,l='F.SilkS'):
        b.append(f'(gr_line (start {at(x,y)}) (end {at(X,Y)}) (stroke (width {w}) (type solid)) (layer "{l}"))')
    b.append(f'(gr_rect (start {at(0,0)}) (end {at(W,H)}) (stroke (width 0.05) (type solid)) (fill none) (layer "Edge.Cuts"))')
    label(48.26,2.07,'FC  /  60 PIN      .      POWER OFF BEFORE INSERTING OR REMOVING',1.08,0,.18)
    label(48.26,10.16,'J1    .    FC-60    /    2.54 x 5.08    .    VERTICAL',.9)
    for x,y,s in [(11.43,5.33,'31 +5'),(85.09,5.33,'60'),(11.43,15.03,'1 GND'),(85.09,15.03,'30 +5')]:label(x,y,s,.83)
    label(59.5,18.18,'LABEL SIDE FACES NANO',1.06,0,.18)
    for x in (46.4,72.6):
        line(x,17.36,x,19.46,.25)
        line(x,19.46,x-1,18.52,.25);line(x,19.46,x+1,18.52,.25)
    for i in range(1,5):
        c=parts['U'+str(i)];p=c.pads[0];label((p.x+c.pads[len(c.pads)//2].x)/2-.5,p.y+3.81,c.ref+'  '+c.value,1,0,.16)
    for i in range(1,23):
        c=parts['R'+str(i)];p,q=c.pads
        label((p.x+q.x)/2,(p.y+q.y)/2,c.ref,.81,90 if p.x==q.x else 0,.13)
    for i,x,y in [(1,60.7,35.56),(2,15.24,35.56),(3,40.64,43.18),(4,87.5,35.56),(5,83.5,44.45),(6,14.95,20.32),(7,80.2,20.32)]:label(x,y,'C'+str(i),.86)
    label(92.78,44.45,'+',1.2)
    label(25.4,65.2,'A1   /   NANO   5V',1.36,0,.23)
    label(25.4,69.4,'328P    .    16 MHz',1.05)
    label(5,64.64,'USB',.85)
    label(40.64,61.98,'TX',.86);label(40.64,72.6,'VIN',.86)
    label(33.6,17.95,'R1 - R8    330R',.89)
    label(31.2,53.4,'68R',.85);label(10.6,37.68,'10k',.82)
    label(53.34,45.6,'10k',.9);label(71.1,39.77,'1k',.9)
    label(52.07,68.8,'F1  0.30A',1.03)
    label(67.31,57.65,'JP1  BANK',1.04)
    label(67.31,64.38,'OPEN = RO',.92)
    label(85.09,57.65,'TP1',1.04);label(82.55,64.38,'+5',.94);label(87.63,64.38,'GND',.94)
    label(76.2,72.12,'FC / 60',2.68,0,.46)
    label(76.2,76.96,'USB READER     REV B',1.05,0,.18)
    line(62.2,68,89.1,68,.32);line(62.2,79.2,89.1,79.2,.2)
    label(48.26,82.55,'5 V ONLY     /     UNPLUG USB BEFORE CHANGING CART OR JP1',1.08,0,.18)
    label(49,2.1,'FC60    REV B    /    5 V ONLY    /    NO HOT PLUG',1.15,0,.19,True)
    for x,y,s in [(11.43,5,'31  +5V'),(85.09,5,'60  PD4'),(11.43,15.25,'1  GND'),(85.09,15.25,'30  +5V'),(49.53,75.85,'USB5'),(54.61,75.85,'VCC')]: label(x,y,s,.86,back=True)
    for i,ln in enumerate((TMP/'routes.txt').read_text().splitlines()):
        n,*a=ln.split();x,y,z,X,Y,Z=map(int,a)
        if z!=Z:
            b.append(f'(via (at {at(x*g,y*g)}) (size 0.7) (drill 0.3) (layers "F.Cu" "B.Cu") (net {nets[n]}))')
        else:
            layer='B.Cu' if z else 'F.Cu'
            b.append(f'(segment (start {at(x*g,y*g)}) (end {at(X*g,Y*g)}) (width {width(n)}) (layer "{layer}") (net {nets[n]}))')
    for layer in ['F.Cu','B.Cu']:
        b.append(f'''(zone (net {nets[G]}) (net_name "GND") (layer "{layer}") (hatch edge 0.5)
        (connect_pads yes (clearance 0.28)) (min_thickness 0.25) (fill yes (thermal_gap 0.3) (thermal_bridge_width 0.4))
        (polygon (pts (xy {at(.55,.55)}) (xy {at(W-.55,.55)}) (xy {at(W-.55,H-.55)}) (xy {at(.55,H-.55)}))))''')
    b.append(')')
    (HW/'FC60_RevB.kicad_pcb').write_text('\n'.join(b),encoding='utf8')
if __name__=='__main__':build()
