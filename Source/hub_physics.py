"""Share identical armor physics and convert only exact rectangular hulls."""
from itertools import product
import numpy as np
from native_model import load
from native_derivatives import write
from config_nodes import parse,dump

GROUP='RWSS_ArmorCollision'
def corners(c):
    x,y,z,w=c['rotation']
    skew=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    R=np.eye(3)+2*(w*skew+skew@skew)
    return c['position']+(np.array(list(product((-0.5,0.5),repeat=3)))*c['collider']['size'])@R.T

def matches(a,b):
    dist=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2)
    return max(dist.min(0).max(),dist.min(1).max())<1e-6

def simplify(c):
    v=np.array(c['collider']['mesh']['vertices'])
    if len(v)!=8:return
    edges=v[[1,3,4]]-v[0]
    lengths=np.linalg.norm(edges,axis=1)
    R=(edges/lengths[:,None]).T
    if not np.allclose(R.T@R,np.eye(3),atol=1e-6):return
    if np.linalg.det(R)<0:R[:,2]*=-1
    # Symmetric quaternion matrix, stable even for half-turns.
    a,b,d=R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1]
    K=np.zeros((4,4))
    K[:3,:3]=R+R.T-np.trace(R)*np.eye(3)
    K[3,:]=[a,b,d,np.trace(R)]
    q=np.linalg.eigh(K)[1][:,-1]
    box=dict(position=tuple(v.mean(0)),rotation=tuple(q),
             collider=dict(type='box',size=tuple(lengths),center=(0,0,0),trigger=0))
    if matches(corners(box),v):c.update(box)

def apply(models,parts):
    files=sorted(models.glob('RWG_Hub_*.mu'))
    assert len(files)==3
    for f in files:
        m=load(f)
        root=m.root['children']
        groups=[g for g in root if g['name'] in ('ArmorPanels','ArmorPanelsGrey')]
        assert len(groups)==2 and not any(g['name']==GROUP for g in root)
        a,b=groups
        assert all(a[k]==b[k] for k in ('position','rotation','scale','layer','tag'))
        panels=[[c for c in g['children'] if 'collider' in c] for g in groups]
        assert panels[0]==panels[1] and len(panels[0]) in (80,104)
        for g in groups:g['children']=[c for c in g['children'] if 'collider' not in c]
        root.append(dict(a,name=GROUP,children=panels[0]))
        for c in panels[0]:
            assert c['position']==(0,0,0) and c['rotation']==(0,0,0,1) and c['scale']==(1,1,1)
            assert not c['collider']['trigger'] and c['collider']['convex']
            simplify(c)
        tmp=f.with_suffix('.tmp')
        write(m,tmp)
        check=load(tmp)
        rebuilt=check.root['children'][-1]['children']
        assert len(rebuilt)==len(panels[1])
        boxes=0
        for c,original in zip(rebuilt,panels[1]):
            if c['collider']['type']=='box':
                assert matches(corners(c),np.array(original['collider']['mesh']['vertices']))
                boxes+=1
            else:assert c==original
        assert boxes==(0 if '125' in f.name else 48),boxes
        print(f.name,len(rebuilt),'shared panels,',boxes,'exact boxes')
        tmp.replace(f)
    for f in [*parts.glob('RWG_Hub_*.cfg'),parts/'RWR_Hub_500.cfg']:
        p=parse(f.read_text(encoding='utf8')).children[0]
        states=[]
        for mod in p.children:
            for var in mod.children:
                for g in var.children:
                    if g.header=='GAMEOBJECTS' and g.get('ArmorPanels') is not None:
                        active='true' in (g.get('ArmorPanels'),g.get('ArmorPanelsGrey'))
                        g.set(GROUP,str(active).lower())
                        states.append(active)
        assert states==[False,True,True]
        f.write_text(dump(p),encoding='utf8')
