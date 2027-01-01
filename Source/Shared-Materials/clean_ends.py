"""Clean the shared cap in each native part's local coordinate system."""
from pathlib import Path
import sys,zipfile,tempfile,json,math
here=Path(__file__).resolve().parent
repo=here.parent
sdk=repo/'Geometry'
sys.path[:0]=[str(sdk/'Tools'),str(sdk/'Source'),str(here/'Shared-Materials'),str(here)]
from low_impact import limit_worker
limit_worker(2)
from hardware import Batch,unit,tube,load,write,np
from support_art import node
from native_model import walk

def rails(batch,o,n,u,s,h):
    t=np.cross(n,u)
    for sign in (-1,1):
        def point(a,y):
            return o+sign*.86*s*(u*math.cos(a)+t*math.sin(a))+n*y*h
        path=[]
        for side in (-1,1):
            foot=point(side*.50,0)
            tube(batch['graphite'],foot-.005*h*n,foot+.009*h*n,.042*s,16)
            tube(batch['bronze'],foot+.008*h*n,foot+.017*h*n,.029*s,16)
            turn=[point(side*(.50-.034*(1-math.cos(a))),.012+.029*math.sin(a)) for a in np.linspace(0,math.pi/2,9)]
            if side<0:path+=turn
            else:path.extend(reversed(turn))
            if side<0:path.extend(point(a,.041) for a in np.linspace(-.466,.466,31)[1:-1])
        mesh=batch['rail']
        for i,p in enumerate(path):
            axis=unit(path[min(i+1,len(path)-1)]-path[max(0,i-1)])
            b=unit(np.cross(axis,p-o-n*((p-o)@n)))
            a=np.cross(b,axis)
            normals=[a*math.cos(q)+b*math.sin(q) for q in np.arange(12)*math.tau/12]
            ring=[p+.014*min(s,h)*d for d in normals]
            if i:
                for j in range(12):
                    k=(j+1)%12
                    mesh.quad([last[j],last[k],ring[k],ring[j]],[old[j],old[k],normals[k],normals[j]],[(j/12,(i-1)/46),((j+1)/12,(i-1)/46),((j+1)/12,i/46),(j/12,i/46)])
            last,old=ring,normals

def clean(m):
    count=0
    mats=[a['name'].lower().split('_')[-1] for a in m.materials]
    for _,parent in list(walk(m.root)):
        blankets=[c for c in parent['children'] if 'mesh' in c and 'hubblanket' in c['name'].lower()]
        if not blankets:continue
        batch=Batch()
        objects=[]
        for c in parent['children']:
            if c['name'].startswith(('RW_04','RW_05','RW_Mechanical','RW_Ground_','GND_RW_GroundHardware','RW_HullMount')):continue
            for obj in [c]+[a for a in c['children'] if 'Seated03' in a['name']]:
                if 'mesh' not in obj:continue
                k=mats[obj['materials'][0]]
                if k in ('steel','rail','detail','graphite','bronze'):
                    v=np.asarray(obj['mesh']['vertices'])
                    objects.append((obj,k,v,np.zeros(len(v),bool)))
        for cap in blankets:
            mesh=cap['mesh']
            size=6912 if cap['name'].startswith('GND_') else 4608
            verts=np.asarray(mesh['vertices'])
            normals=np.asarray(mesh['normals'])
            uv=np.asarray(mesh['uvs'])
            for start in range(0,len(verts),size):
                sl=slice(start,start+size)
                a=verts[sl];o=a.mean(0);i=np.ptp(a,0).argmin()
                n=np.eye(3)[i]*np.sign(normals[sl,i].mean())
                s=np.linalg.norm(np.delete(a-o,i,axis=1),axis=1).max()/1.13
                h=np.ptp(a[:,i])/.0119655
                assert .8<h<2.1 and .8<s<2.1,(o,s,h)
                # Keep a shallow crown and use continuous planar foil coordinates.
                r=np.linalg.norm(np.delete(a-o,i,axis=1),axis=1)/s
                a[:,i]=o[i]+n[i]*h*(.001-.002*((r-.86)/.27)**2)
                normals[sl]=n
                uv[sl]=.5+np.delete(a-o,i,axis=1)/(2.3*s)
                direction=None
                for obj,k,v,cut in objects:
                    y=(v[:,i]-o[i])*n[i]/h
                    ids=np.flatnonzero((y>-.019)&(y<.0665))
                    if not len(ids):continue
                    r=np.linalg.norm(np.delete(v[ids]-o,i,axis=1),axis=1)/s
                    z=y[ids]
                    if k=='rail':mask=(r>.815)&(r<.91)
                    elif k=='detail':mask=(r>.82)&(r<1.08)&(abs(z-.025)<.003)
                    elif k=='steel':
                        handle=(r>.29)&(r<.37)&(z>.025)
                        if handle.any():
                            d=(v[ids[handle]]-o).mean(0)
                            direction=unit(d-n*(n@d))
                        mask=handle|((r>.82)&(r<.90))|((r>1.02)&(r<1.08)&(z<.04))
                        if 'Seated03' in obj['name']:mask|=(abs(r-1.125)<.008)
                    else:
                        mask=((r>.69)&(r<.79))|((r>.82)&(r<1.08)&(z<.031))
                        if 'Seated03' in obj['name']:mask|=((r>.62)&(r<1.11))
                    cut[ids[mask]]=True
                if direction is None:direction=np.eye(3)[(i+1)%3]
                if 'GND' in m.root['name'] and i!=1:direction=np.cross(n,np.eye(3)[1])
                rails(batch,o,n,direction,s,h)
                t=np.cross(n,direction)
                p=o+.31*s*direction+.053*h*n
                for side in (-1,1):
                    foot=p+side*.118*s*t
                    tube(batch['graphite'],foot-.019*h*n,foot+.002*h*n,.019*s,12)
                tube(batch['steel'],p-.13*s*t,p+.13*s*t,.009*min(h,s),12)
                count+=1
            mesh.update(vertices=verts.tolist(),normals=normals.tolist(),uvs=uv.tolist())
            mesh.pop('tangents',None)
        for obj,k,v,cut in objects:
            if not cut.any():continue
            mesh=obj['mesh']
            tris=np.asarray(mesh['submeshes'][0])
            assert len(mesh['submeshes'])==1
            keep=tris[~cut[tris].all(axis=1)]
            if not len(keep):
                for key in ('mesh','materials','shadows'):obj.pop(key,None)
                continue
            ids,rev=np.unique(keep.ravel(),return_inverse=True)
            for key in mesh:
                if key!='submeshes':mesh[key]=[mesh[key][j] for j in ids]
            mesh['submeshes']=[rev.reshape(-1,3).tolist()]
        for k,b in batch.meshes.items():
            obj=node('RW_EndTrim_'+k)
            assert len(b.vertices)<65535
            obj.update(materials=[mats.index(k)],shadows=(1,1),mesh=dict(vertices=b.vertices,normals=b.normals,uvs=b.uvs,submeshes=[b.triangles]))
            parent['children'].append(obj)
    return count

def snapshot(m):
    return [(p,c['position'],c['rotation'],c['scale'],c.get('collider'),c.get('light')) for p,c in walk(m.root) if not c['name'].startswith('RW_EndTrim_')]

def build(src):
    source=Path(src)
    station='Station' in source.name
    target=source.with_name(source.name.replace('test.3','test.4') if station else source.name.replace('test.1','test.2'))
    assert target!=source
    total=0
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(source) as z,zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as out:
        for name in z.namelist():
            b=z.read(name)
            if name.endswith('.version'):
                meta=json.loads(b);meta['VERSION']['BUILD']=4 if station else 2
                b=(json.dumps(meta,indent=2)+'\n').encode()
            if name.endswith('.mu') and b'hubblanket' in b.lower():
                path=Path(z.extract(name,tmp))
                m=load(path)
                before=snapshot(m)
                count=clean(m)
                if count:
                    total+=count
                    write(m,path)
                    check=load(path)
                    assert snapshot(check)==before and check.materials==m.materials and check.textures==m.textures,name
                    b=path.read_bytes()
                    print(path.name,count,flush=True)
            out.writestr(name,b)
    with zipfile.ZipFile(target) as z:assert z.testzip() is None
    print(target,total,flush=True)
if __name__=='__main__':
    for src in sys.argv[1:]:build(src)

