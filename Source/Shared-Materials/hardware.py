"""RoosterWorks hardware in metres. Local axes are tangent, axial and outward."""
import math
import numpy as np
from support_art import Batch, beam, bolt, tube, unit, emit
from native_model import load
from native_derivatives import write

X,Y,Z=np.eye(3)

def sweep(mesh, points, radius, sides=10):
    """Round each turn with tangent arcs and transport the section along the path."""
    path=[(points[0],unit(points[1]-points[0]))]
    for a,b,c in zip(points,points[1:],points[2:]):
        u,v=unit(b-a),unit(c-b)
        assert abs(u@v)<1e-6
        r=min(radius*2.8,np.linalg.norm(b-a)*.46,np.linalg.norm(c-b)*.46)
        for t in np.linspace(0,math.pi/2,7):
            center=b-r*u+r*v
            path.append((center+r*(math.sin(t)*u-math.cos(t)*v),math.cos(t)*u+math.sin(t)*v))
    path.append((points[-1],unit(points[-1]-points[-2])))
    axis=unit(np.cross(points[1]-points[0],points[2]-points[1]))
    last=None
    length=0
    for p,t in path:
        axis=unit(axis-t*(axis@t))
        cross=np.cross(t,axis)
        normals=[axis*math.cos(a)+cross*math.sin(a) for a in np.arange(sides)*math.tau/sides]
        ring=[p+radius*n for n in normals]
        if last is not None:
            end=length+np.linalg.norm(p-prev)*2
            for j in range(sides):
                k=(j+1)%sides
                mesh.quad([last[j],last[k],ring[k],ring[j]],[old[j],old[k],normals[k],normals[j]],
                          [(j/sides,length),((j+1)/sides,length),((j+1)/sides,end),(j/sides,end)])
            length=end
        last,old,prev=ring,normals,p

def grab(batch,center,span):
    for side in (-1,1):
        p=center+side*span*Y
        beam(batch['frame'],p-.058*Y,p+.058*Y,.102,.04,Z)
        for x in (-.033,.033):
            bolt(batch,p+x*X+.019*Z,Z,.016)
        tube(batch['bronze'],p+.016*Z,p+.049*Z,.028,10)
    sweep(batch['steel'],[center-span*Y+.034*Z,center-span*Y+.119*Z,
                          center+span*Y+.119*Z,center+span*Y+.034*Z],.018,12)
    for side in (-1,1):
        p=center+side*(span-.085)*Y+.119*Z
        tube(batch['frame'],p-.013*Y,p+.013*Y,.0205,12)

def manifold(batch,p):
    # Captive bypass line, hex union nuts, stem and butterfly handle.
    beam(batch['frame'],p-.18*Y,p+.18*Y,.105,.048,Z)
    sweep(batch['bronze'],[p-.136*Y,p-.136*Y+.104*Z,p+.136*Y+.104*Z,p+.136*Y],.015)
    for sign in (-1,1):
        q=p+.136*sign*Y
        tube(batch['steel'],q+.018*Z,q+.056*Z,.031,6)
        q=p+.104*Z+.051*sign*Y
        tube(batch['steel'],q-.015*Y,q+.015*Y,.028,6)
    q=p+.104*Z
    tube(batch['frame'],q-.038*Y,q+.038*Y,.035,12)
    tube(batch['steel'],q,q+.053*Z,.014,10)
    beam(batch['bronze'],q-.059*X+.055*Z,q+.059*X+.055*Z,.025,.016,Z)
    bolt(batch,q+.063*Z,Z,.014)

def inline_junction(model,half,scale,square):
    # Read both cable centerlines directly from the long straight spans.
    centers=[]
    for color in ('blue','yellow'):
        name=('RWG_Frame_' if square else 'RWSS_Frame_')+color+'_0'
        v=np.array(next(c['mesh']['vertices'] for c in model.root['children'] if c['name']==name))
        end=half if square else half-.062*scale
        tips=v[np.isclose(v[:,1],end)&(v[:,0]>.8*scale)]
        if not square:
            tips=tips[abs(np.linalg.norm(tips[:,[0,2]],axis=1)-1.272*scale)<.011*scale]
        centers.append((tips.min(0)+tips.max(0))*.5-end*Y)
    blue,gold=centers
    x=unit(gold-blue)
    z=np.cross(x,Y)
    assert square or z@blue>0
    armor=next(c for c in model.root['children'] if c['name']=='ArmorPanels')
    panels=next(c['mesh'] for c in armor['children'] if '_white_' in c['name'])
    rows=np.asarray(panels['vertices']).reshape(-1,8 if square else 80,3).mean(1)[:,1]
    y=min(rows)
    if square and half<.7:y=-.31
    center=(blue+gold)*.5+y*Y
    local=Batch()
    beam(local['frame'],-.112*Y,.112*Y,.110,.055,Z)
    beam(local['steel'],-.101*Y+.030*Z,.101*Y+.030*Z,.100,.016,Z)
    beam(local['black'],-.060*Y+.039*Z,.054*Y+.039*Z,.076,.007,Z)
    for dy in np.linspace(-.047,.043,6):
        q=dy*Y+.045*Z
        beam(local['frame'],q-.031*X,q+.031*X,.008,.009,Z)
    for side in (-1,1):
        for end in (-1,1):bolt(local,.037*side*X+.086*end*Y+.038*Z,Z,.011)
    for pos,color in zip(centers,('blue','yellow')):
        q=X*((pos-center)@x/scale)
        tube(local[color],q+.072*Y+.037*Z,q+.072*Y+.044*Z,.008,10)
        for side in (-1,1):
            for key,a,b,r in [('black',.107,.148,.013),('steel',.110,.128,.016),('frame',.146,.159,.011)]:
                tube(local[key],q+side*a*Y,q+side*b*Y,r,8)
    # The square bus is radial. Keep the cover facing sideways, inside the post.
    if square:
        beam(local['frame'],.048*X,.147*X,.061,.036,Z)
    fitted=Batch()
    place(fitted,local,(x,Y,z),scale)
    for mesh in fitted.meshes.values():
        mesh.vertices=list(np.array(mesh.vertices)+center)
        assert abs(np.array(mesh.vertices)[:,1]).max()<half-.09*scale
    emit(model,model.root,'RW_Inline',fitted)

def latch(batch,p):
    # Local Y runs along the collar, Z points out through the mating face.
    beam(batch['frame'],p-.096*Y,p+.096*Y,.085,.024,Z)
    for side in (-1,1):
        q=p+side*.079*Y
        bolt(batch,q+.012*Z,Z,.017)
    q=p+.018*Z
    tube(batch['steel'],q-.066*Y,q+.066*Y,.012,10)
    tube(batch['bronze'],q-.064*Y,q+.008*Y,.019,12)
    for y in (-.063,.051):
        beam(batch['frame'],q+y*Y,q+(y+.014)*Y,.061,.033,Z)

def place(out,local,axes,scale):
    rotation=np.array(axes).T
    assert np.linalg.det(rotation)>.999
    for key,mesh in local.meshes.items():
        dst=out[key]
        start=len(dst.vertices)
        dst.vertices.extend(np.asarray(mesh.vertices)@rotation.T*scale)
        dst.normals.extend(np.asarray(mesh.normals)@rotation.T)
        dst.uvs.extend(mesh.uvs)
        dst.triangles.extend(np.asarray(mesh.triangles)+start)

def girder(batch,half,scale,square):
    for sign in (-1,1):
        local=Batch()
        grab(local,1.202*Z+half*.51*Y,min(.34,half*.29))
        if sign==-1: manifold(local,1.204*Z-half*.49*Y)
        place(batch,local,(-sign*Z,Y,sign*X),scale)

def collar(batch,square,scale):
    for i in range(8):
        angle=(i//2)*math.pi/2+(-.235 if i%2==0 else .235) if square else (i+.5)*math.pi/4
        radial=math.sin(angle)*X+math.cos(angle)*Z
        tangent=np.cross(Y,radial)
        local=Batch()
        if square:
            # Radial ribs connect each hydraulic lock to the recessed ring.
            beam(local['frame'],.801*X+.116*Z,.906*X+.116*Z,.125,.04,Z)
            center=.866*X+.144*Z
        else:
            center=.895*X+.150*Z
        latch(local,center)
        place(batch,local,(radial,tangent,Y),scale)
    # Recessed gasket on the inner wall, behind the face and ahead of the bore.
    from support_art import lathe
    r=.757 if square else .760
    lathe(batch['black'],[(y*scale,x*scale) for y,x in
        [(.172,r+.003),(.176,r-.006),(.185,r-.006),(.187,r+.003)]],segments=64)


def tank_details(model,group,scale):
    from support_art import lathe
    name=group['name']
    group['children']=[c for c in group['children'] if not c['name'].startswith('RW_Saddle_')]
    shells=[np.asarray(c['mesh']['vertices']) for c in group['children'] if c['name'].endswith('_tank_0')]
    batch=Batch()
    for v in shells:
        # Read the cylindrical belt edges from the actual shell before variant scaling.
        gas='Xenon' in name
        offset=(.39 if name=='RWG_Xenon' else .51*scale) if gas else 0
        origin=np.zeros(3) if gas else (v.max(0)+v.min(0))*.5
        origin[1]=0
        r=v[:,0].max()-origin[0]-offset
        edges=np.unique(v[np.isclose(v[:,0],v[:,0].max()),1])
        assert len(edges) in (2,4)
        for i in range(4 if gas else 1):
            angle=i*math.pi/2
            out=math.sin(angle)*X+math.cos(angle)*Z
            center=origin+offset*out
            for lo,hi in edges.reshape(-1,2):
                size=min(scale,r/.65)
                for y,sign in ((lo,1),(hi,-1)):
                    seam=y+sign*.127*size
                    lathe(batch['steel'],[(seam+dy*size,r+dr*size) for dy,dr in
                          [(-.012,-.002),(0,.006),(.012,-.002)]],center,48)
                    for n in ([out] if gas else [X,-X,Z,-Z]):
                        t=np.cross(Y,n)
                        p=center+y*Y+r*n
                        # Broad foot behind the donor brace with exposed shoulder bolts.
                        beam(batch['frame'],p-.094*size*Y,p+.094*size*Y,.32*size,.048*size,n)
                        for side in (-1,1):
                            q=p+side*.122*size*t+.024*size*n
                            beam(batch['steel'],q-.063*size*Y,q+.063*size*Y,.052*size,.018*size,n)
                            for dy in (-.039,.039):
                                bolt(batch,q+size*(dy*Y+.009*n),n,.023*size)
                # Recessed cover in a raised lip, between the mounting rails.
                for turn in ([angle+.55] if gas else [math.pi/8,math.pi*9/8]):
                    n=math.sin(turn)*X+math.cos(turn)*Z
                    t=np.cross(Y,n)
                    p=center+(lo+hi)*.5*Y+r*n
                    for mat,w,h,z,d in [('frame',.262,.198,.008,.045),('steel',.236,.174,.035,.015),('black',.178,.122,.043,.005),('grey',.156,.100,.046,.004)]:
                        q=p+size*z*n
                        beam(batch[mat],q-h*.5*size*Y,q+h*.5*size*Y,w*size,d*size,n)
                    for sign in (-1,1):
                        bolt(batch,p+size*(.102*sign*t+.043*n),n,.018*size)
    assert shells,name
    emit(model,group,'RW_Saddle',batch)

def alternate(model):
    # Each original panel has two edge rails and a separate access plate.
    for group in model.root['children']:
        if group['name'] not in ('ArmorPanels','ArmorPanelsGrey'):continue
        meshes={c['name'].split('_')[-2]:c['mesh'] for c in group['children'] if 'mesh' in c}
        if 'atlas' not in meshes:continue
        centers=np.array(meshes['atlas']['vertices']).reshape(-1,4,3).mean(1)
        bays=len(np.unique(centers[:,1].round(5)))
        keep=[(i//bays+i%bays)%2==0 for i in range(len(centers))]
        assert sum(keep)*2==len(keep)
        for key,stride in [('frame',240),('atlas',4)]:
            mesh=meshes[key]
            assert len(mesh['vertices'])==stride*len(keep)
            indices=[i for i in range(len(mesh['vertices'])) if keep[i//stride] or (key=='frame' and i%stride<160)]
            remap={old:j for j,old in enumerate(indices)}
            for field in mesh:
                if field!='submeshes':mesh[field]=[mesh[field][i] for i in indices]
            mesh['submeshes']=[[(remap[a],remap[b],remap[c]) for a,b,c in sub if a in remap] for sub in mesh['submeshes']]

def terminals(model,batch,half,scale,square,hub=False):
    from support_art import lathe
    # The exposed edge of each collector carries both tracks around the full
    # circumference. A boot covers the cable dogleg entering the back of the ring.
    for axis in ((X,-X,Y,-Y,Z,-Z) if hub else (Y,-Y)):
        if not square:
            local=Batch()
            for key,depth in [('blue',.031),('yellow',.013)]:
                y=half/scale-depth
                lathe(local[key],[(y-.006,1.312),(y-.005,1.318),(y+.005,1.318),(y+.006,1.312)],segments=96)
            u=Z if abs(axis@Z)<.5 else X
            place(batch,local,(u,axis,np.cross(u,axis)),scale)
        for key in ('blue','yellow'):
            name=('SquareHubFrame' if square and hub else 'RWG_Frame' if hub or square else 'RWSS_Frame')+'_'+key+'_0'
            v=np.asarray(next(c['mesh']['vertices'] for c in model.root['children'] if c['name']==name))
            ends=v[np.isclose(v@axis,half-(0 if square else .062*scale))]
            pts=ends-np.outer(ends@axis,axis)
            radius=({'blue':1.006,'yellow':1.045}[key] if square else 1.272)*scale
            pts=pts[abs(np.linalg.norm(pts,axis=1)-radius)<.011*scale]
            count=0
            while len(pts):
                mask=np.linalg.norm(pts-pts[0],axis=1)<.025*scale
                tip=(pts[mask].min(0)+pts[mask].max(0))*.5
                pts=pts[~mask];count+=1
                q=tip+axis*half
                end=.001 if square else .036
                tube(batch['frame'],q-.087*scale*axis,q-end*scale*axis,.016*scale,10)
                tube(batch['steel'],q-.083*scale*axis,q-.069*scale*axis,.0168*scale,6)
                if square:
                    tube(batch[key],q-.041*axis,q-.028*axis,.017,10)
                else:
                    n=unit(tip)
                    r=1.255 if key=='blue' else 1.281
                    tube(batch['frame'],q-.062*scale*axis,r*scale*n+(half-.033*scale)*axis,.014*scale,10)
            assert count==(4 if square else 2),(model.name,key,count)

def hub_details(model,square):
    batch=Batch()
    # Sample each harness at its straight section so reversed mouths keep handedness.
    wires={}
    for color in ('blue','yellow'):
        mesh=next(c['mesh'] for c in model.root['children'] if c['name']==('SquareHubFrame_' if square else 'RWG_Frame_')+color+'_0')
        wires[color]=np.asarray(mesh['vertices'])
    for axis in (X,-X,Y,-Y,Z,-Z):
        def sockets(v):
            end=v[np.isclose(v@axis,1.42 if square else 1.358)]
            pts=end-(end@axis)[:,None]*axis
            centers=[]
            while len(pts):
                mask=np.linalg.norm(pts-pts[0],axis=1)<.025
                centers.append((pts[mask].min(0)+pts[mask].max(0))*.5)
                pts=pts[~mask]
            assert len(centers)==(4 if square else 2),centers
            return centers
        yellow=sockets(wires['yellow'])
        for blue in sockets(wires['blue']):
            gold=min(yellow,key=lambda q:np.linalg.norm(q-blue))
            mid=(blue+gold)*.5
            radial=unit(mid)
            tangent=np.cross(axis,radial)
            p=mid+1.293*axis
            beam(batch['frame'],1.293*axis+radial*(1.176 if square else 1.046),p+radial*(-.035 if square else .028),.112,.066,axis)
            face=p+radial*(-.039 if square else .033)
            beam(batch['steel'],face-.034*axis,face+.034*axis,.104,.015,radial)
            for side in (-1,1):
                bolt(batch,face+.037*side*tangent+(-1 if square else 1)*.008*radial,(-1 if square else 1)*radial,.016)
            for line in (blue,gold):
                q=line+1.293*axis
                tube(batch['black'],q-.049*axis,q+.049*axis,.015,8)
                tube(batch['steel'],q+.035*axis,q+.047*axis,.017,6)
    return batch

def apply(models):
    targets={'RW_HexSupport_'+length+suffix:(half,.5) for length,half in [('Medium',.875),('Long',1.575)] for suffix in ('','_Wide')}
    targets.update({'RW_OctoSupport_Medium':(1.325,1),'RW_OctoSupport_XL':(2.375,1)})
    targets.update({'RWR_Square_'+length:(half,1) for length,half in [('Short',.6625),('Medium',1.325),('Long',1.85),('XL',2.375)]})
    targets.update({'RWG_Docking_'+str(i*125):(0,i/2) for i in (1,2,3)})
    targets['RWSD_SquareReceiver']=(0,1)
    for stem in ['RWG_Hub_125','RWG_Hub_250','RWG_Hub_375','RWR_SquareHub']:
        targets[stem]=(1.42,1)
    for family in ('Hex','Octo','Square'):
        path=models/('RWSS_MediumLFO_'+family+'.mu')
        model=load(path)
        for chamber in model.root['children'][0]['children'][:2]:
            tank_details(model,chamber,.5 if family=='Hex' else 1)
        write(model,path)
    for stem,(half,scale) in targets.items():
        path=models/(stem+'.mu')
        model=load(path)
        model.root['children']=[c for c in model.root['children'] if not c['name'].startswith('RW_Hardware_')]
        batch=Batch()
        for group in model.root['children']:
            if group['name'] in ('RWSS_Standard','RWSS_TankPack','RWSS_XenonPack','RWG_Tank','RWG_Xenon','RWJ_Mixed'):
                tank_details(model,group,scale)
        if 'Hub' in stem:batch=hub_details(model,'Square' in stem)
        elif half:
            square=stem.startswith('RWR_Square_')
            girder(batch,half/scale,scale,square)
            inline_junction(model,half,scale,square)
        else:collar(batch,stem.startswith('RWSD'),scale)
        if half:
            if 'Support' in stem:alternate(model)
            terminals(model,batch,half,scale,'Square' in stem,'Hub' in stem)
        for mesh in batch.meshes.values():
            v=np.asarray(mesh.vertices)
            assert np.isfinite(v).all() and abs(v[:,1]).max()<(half or .19*scale),stem
            a,b,c=v[np.asarray(mesh.triangles)].transpose(1,0,2)
            assert np.linalg.norm(np.cross(b-a,c-a),axis=1).min()>1e-10
        emit(model,model.root,'RW_Hardware',batch)
        write(model,path)
