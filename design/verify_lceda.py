"""Validate the saved LCEDA Pro V4.1.128 project against the specific FC60 Rev B release.
Read-only. This understands the round holes, unrotated THT footprints, straight
tracks and solid fill polygons used here. Unsupported geometry should fail.
"""
import csv
import hashlib
import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from board import HW, holes, parts, W, H

project = HW / 'FC60_RevB.epro2'
source = HW / 'FC60_RevB.kicad_pcb'
mil = 0.0254
layers = {'F.Cu': 1, 'B.Cu': 2}


def documents():
    with zipfile.ZipFile(project) as archive:
        assert archive.testzip() is None
        raw = archive.read('FC60_RevB.epru').decode('utf8')
    docs = {}
    for line in raw.splitlines():
        if not line or line.endswith('|||'):  # Removed NC net and selector records
            continue
        head, obj = map(json.loads, line.rstrip('|').split('||', 1))
        if head['type'] == 'DOCHEAD':
            d = docs[obj['uuid']] = defaultdict(list)
            d['kind'] = obj['docType']
        else:
            d[head['type']].append((head.get('id'), obj))
    return docs


def attributes(doc):
    result = defaultdict(dict)
    for _, a in doc['ATTR']:
        result[a['parentId']][a['key']] = a['value']
    return result


def mm(v):
    return round(v * mil, 5)


def point(x, y):
    return mm(x), mm(-y)


def pos(x, y):
    return round(90 + float(x), 5), round(60 + float(y), 5)


def verify_parts(docs, pcb):
    page, = (d for d in docs.values() if d['kind'] == 'SCH_PAGE')
    sch = {a['Designator']:a for a in attributes(page).values() if a.get('Designator')}
    attr = attributes(pcb)
    comp = {attr[i]['Designator']:(i, obj) for i, obj in pcb['COMPONENT']}
    names = {k:v.value for k,v in parts.items()}
    names.update({f'H{i}':'M3' for i in range(1, 5)})
    assert set(sch) == set(comp) == set(names) and len(comp) == 42
    net = {tuple(json.loads(k)[1:]):v['padNet'] for k,v in pcb['PAD_NET']}
    with (HW / 'connections.csv').open(encoding='utf-8-sig') as stream:
        pads = {(r['Ref'], r['Pin']):r for r in csv.DictReader(stream)}
    found = set()
    npth = set()
    for ref, (idx, obj) in comp.items():
        assert obj['layerId'] == 1 and obj['angle'] == 0
        dev = docs[attr[idx]['Device']]['META'][0][1]['attributes']
        actual = obj['attrs'].get('Value', dev.get('Value'))
        assert sch[ref]['Value'] == actual == names[ref], (ref, actual, sch[ref]['Value'], names[ref])
        assert obj['attrs']['Unique ID'] == sch[ref]['Unique ID']
        fp = docs[attr[idx]['Footprint']]
        for pid,p in fp['PAD']:
            assert p['hole']['holeType'] == 'ROUND' and p['hole']['width'] == p['hole']['height']
            assert not p['padOffsetX'] and not p['padOffsetY']
            num = p['num']
            xy = point(obj['x']+p['centerX'], obj['y']+p['centerY'])
            drill = mm(p['hole']['width'])
            name = net.pop((idx, num, pid))
            if not p['plated']:
                assert ref.startswith('H') and drill == 3.2 and not name and not num
                npth.add(xy)
                continue
            pad = pads[(ref,num)]
            assert (ref,num) not in found
            found.add((ref,num))
            assert xy == pos(pad['X_mm'], pad['Y_mm']), (ref, num, xy)
            assert drill == float(pad['Drill_mm'])
            assert p['defaultPad']['padType'] == 'ELLIPSE'
            assert mm(p['defaultPad']['width']) == mm(p['defaultPad']['height']) == float(pad['Pad_mm'])
            assert name == ('' if pad['Net']=='NC' else pad['Net']), (ref, num, name, pad['Net'])
    assert len(pads) == len(found) == 226 and not net
    assert npth == {pos(x,y) for x,y in holes} and len(npth)==4
    print('PASS 42 matched PCB/schematic objects and values, including R14-R16 1k and R20-R22 68R')
    print('PASS 226 plated pads: locations, diameters, drills and nets including 15 isolated NC pads')
    print('PASS H1-H4: four 3.20 mm non-plated holes at the original locations')
    outline, = (obj for _,obj in pcb['POLY'] if obj['layerId']==11)
    assert outline['polyType']=='BOARD_OUTLINE'
    v=outline['path'].copy()
    v.remove('L')
    assert [point(x,y) for x,y in zip(v[::2],v[1::2])] == [pos(x,y) for x,y in [(0,0),(W,0),(W,H),(0,H),(0,0)]]
    print('PASS closed board outline 96.52 x 86.36 mm')


def verify_copper(pcb,kicad):
    nets = dict(re.findall(r'\(net (\d+) "([^"]*)"\)',kicad))
    line_re = (r'\(segment\s+\(start ([\d.]+) ([\d.]+)\)\s+\(end ([\d.]+) ([\d.]+)\)'
               r'\s+\(width ([\d.]+)\)\s+\(layer "(.*?)"\)\s+\(net (\d+)\)')
    tracks = Counter((nets[n], layers[layer], float(w), tuple(sorted([(float(x),float(y)),(float(u),float(v))])))
                     for x,y,u,v,w,layer,n in re.findall(line_re,kicad))
    imported = Counter((r['netName'], r['layerId'], mm(r['width']), tuple(sorted([point(r['startX'],r['startY']),
                         point(r['endX'],r['endY'])]))) for _,r in pcb['LINE'])
    assert sum(tracks.values()) == 642 and tracks == imported, (list((tracks-imported).items())[:2],list((imported-tracks).items())[:2])
    print('PASS 642 tracks: copper layer, width, both endpoints and net')
    via_re = (r'\(via\s+\(at ([\d.]+) ([\d.]+)\)\s+\(size ([\d.]+)\)\s+\(drill ([\d.]+)\)'
              r'\s+\(layers "F.Cu" "B.Cu"\)\s+\(net (\d+)\)')
    vias=Counter((nets[n],float(x),float(y),float(d),float(h)) for x,y,d,h,n in re.findall(via_re,kicad))
    actual=Counter((r['netName'], *point(r['centerX'],r['centerY']),mm(r['viaDiameter']),mm(r['holeDiameter']))
                   for _,r in pcb['VIA'] if r['viaType']=='NORMAL')
    assert len(pcb['VIA']) == sum(vias.values()) == 109 and vias==actual
    print('PASS 109 through vias: positions, nets, 0.70 mm outside diameter and 0.30 mm drill')
    rules={json.loads(k)[1]:v['ruleContext'] for k,v in pcb['RULE']}
    vr=rules['RADIUS']
    for key,d in zip(('minRadius','defRadius','maxRadius','minInner','defInner','maxInner'),(.6,.7,6.3,.3,.3,3.2)):
        assert abs(vr[key]*mil*2-d)<0.00001
    assert rules['SAFE']['safeSpacing'][0]['content'][7]==[10]*8
    print('PASS saved via rule and 10 mil (0.254 mm) copper clearance rule')

    zones={idx:r['layerId'] for idx,r in pcb['POUR'] if r['netName']=='GND'}
    assert sorted(zones.values())==[1,2]
    before=defaultdict(list)
    for layer,pts in re.findall(r'\(filled_polygon\s+\(layer "([^"]+)"\)\s+\(pts(.*?)\n\t\t\t\)',kicad,re.S):
        before[layers[layer]].append([(float(x),float(y)) for x,y in re.findall(r'\(xy ([\d.]+) ([\d.]+)\)',pts)])
    after=defaultdict(list)
    for idx,r in pcb['POURED']:
        layer=zones[json.loads(idx)[1]]
        for fill in r['pourFill']:
            assert fill['fill'] and not fill['strokeWidth']
            path,=fill['path']
            xy=path.copy()
            xy.remove('L')
            assert len(xy)%2==0
            # The saved pour cache is in 10 mil units, with positive Y up.
            after[layer].append([(x*.254,-y*.254) for x,y in zip(xy[::2],xy[1::2])])
    assert set(before)==set(after)=={1,2}
    for layer in (1,2):
        assert len(before[layer])==len(after[layer])
        err=0
        total=0
        for a,b in zip(before[layer],after[layer]):
            if len(b)==len(a)+1 and b[-1]==b[0]: b=b[:-1]
            assert len(a)==len(b), (layer,len(a),len(b),a[:2],b[:2])
            total+=len(a)
            err=max(err,max(math.dist(p,q) for p,q in zip(a,b)))
        assert err<0.00001,err
        print(f'PASS layer {layer}: {len(before[layer])} GND fills, {total} vertices, maximum change {err:.8f} mm')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Verification requires Python assertions')
    ki=source.read_text(encoding='utf-8')
    for f in (source,project):
        print(f.name,'SHA256',hashlib.sha256(f.read_bytes()).hexdigest())
    parsed=documents()
    layout,=(d for d in parsed.values() if d['kind']=='PCB')
    verify_parts(parsed,layout)
    verify_copper(layout,ki)
