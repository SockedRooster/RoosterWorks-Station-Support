"""Batch only inert siblings. Preserve every switch, light and physics transform."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent/'Shared-Materials'))
from clean_ends import load,walk,write

def census(model):
    totals=collections.Counter()
    for path,c in walk(model.root):
        if 'mesh' not in c:
            totals[path]+=1
            continue
        totals[tuple(c['materials'])]+=sum(map(len,c['mesh']['submeshes']))
    return totals

def consolidate(models):
    for f in sorted(models.glob('*.mu')):
        if b'RW_Hardware_' not in f.read_bytes():continue
        m=load(f)
        before=census(m)
        children=m.root['children']
        batches={}
        removed=0
        for c in sorted(children,key=lambda c:c['name'].startswith(('RW_Inline_','DockLighting_','RW_Hardware_frame'))):
            name=c['name']
            if name.startswith(('RW_Inline_','RW_Hardware_')):tier='fine'
            elif name.startswith('RWJ_Port'):tier='ports'
            elif name in ('DockLighting_frame_0','SquareDockFrame_frame_0','Coupling_frame_0'):tier='housing'
            else:continue
            if name=='RW_Hardware_frame_0' and any(x['name']=='DockLighting_frame_0' for x in children):tier='housing'
            if set(c)-{'name','position','rotation','scale','tag','layer','shadows','materials','mesh','children'} or c.get('children'):continue
            src=c.get('mesh')
            if not src or len(src['submeshes'])!=1:continue
            key=(tier,tuple(c['materials']),c['position'],c['rotation'],c['scale'],c['shadows'],c['layer'],c['tag'])
            dst=batches.setdefault(key,c)
            if dst is c:continue
            a=dst['mesh']
            n=len(a['vertices'])
            if n+len(src['vertices'])>65000 or a.keys()!=src.keys():continue
            if any(bool(a[k])!=bool(src[k]) for k in a):continue
            for k in a:
                if k!='submeshes':a[k].extend(src[k])
            a['submeshes'][0].extend(tuple(n+i for i in tri) for tri in src['submeshes'][0])
            if name=='RW_Inline_black_0':dst['name']=name
            children.remove(c)
            removed+=1
        if removed:
            write(m,f)
            assert before==census(load(f)),f
            print(f.name,removed,flush=True)

if __name__=='__main__':consolidate(Path('GameData/RoosterWorksStationSupport/Models'))
