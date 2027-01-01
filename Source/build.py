"""Build Station Support 1.1.2 from the bundled geometry inputs."""
from pathlib import Path
import sys, math, copy, json, re, zipfile, shutil
from itertools import combinations
out=Path(__file__).resolve().parent
base=out/'Geometry'
sys.path[:0]=[str(base/'Tools'),str(base/'Source')]
from low_impact import limit_worker
limit_worker(1)
from support_art import Batch,node,emit,beam,plate,bolt,tube,lathe,quad,unit,np
from native_model import load,walk
from native_derivatives import write
from config_nodes import Node,parse,dump
from square_hardware import square_hub, receiver_hardware
gd='RoosterWorksStationSupport'
old=base/'Input'
dest=out/'GameData'/gd
shutil.copytree(old,dest,dirs_exist_ok=True)
shutil.copyfile(out/'LICENSE',dest/'LICENSE')
models=dest/'Models';parts=dest/'Parts';compat=dest/'Compatibility'
shutil.copyfile(out/'TrussCategories.cfg', compat/'TrussCategories.cfg')
shutil.copyfile(out/'RadiatorCompatibility.cfg',compat/'RadiatorCompatibility.cfg')
assert (dest/'Plugins/StationSupportRadiatorCompatibility.dll').is_file(),'Compile using build-light.ps1 first.'
def read(f):
 try:return f.read_text(encoding='utf-8-sig')
 except UnicodeDecodeError:return f.read_text(encoding='cp1252')
def part(name):return parse(read(old/'Parts'/(name+'.cfg'))).children[0]
def put(p): (parts/(p.get('name')+'.cfg')).write_text(dump(p),encoding='utf8')
def fmt(x):return format(x,'.9g')
def children(p):
 yield p
 for c in p.children:yield from children(c)
def module(p,key):return next(c for c in p.children if c.get('name')==key)
def point(r,a,y):return np.array([r*math.sin(a),y,r*math.cos(a)])
def side_r(n,a):return 1.175*math.cos(math.pi/n)/math.cos((a-math.pi/2)%(math.tau/n)-math.pi/n)
def strut(b,p,q,w):beam(b['steel'],p,q,w,w*.85)
def collider(parent,p,q,w):
 t=unit(q-p);rot=np.array([t[2],0,-t[0],1+t[1]])
 o=node('RailCollider'+str(len(parent['children'])));o.update(position=tuple((p+q)/2),rotation=tuple(unit(rot)) if np.linalg.norm(rot)>1e-8 else (1,0,0,0),collider=dict(type='box',trigger=0,center=(0,0,0),size=(w,np.linalg.norm(q-p),w)));parent['children'].append(o)
def rim(b,key,r1,r2,y,z,n=64):
 lathe(b[key],[(min(y,z),r2),(max(y,z),r2),(max(y,z),r1),(min(y,z),r1),(min(y,z),r2)],segments=n)
# The square is authored corner-first. Each flat face points diagonally in X/Z.
square_normals=[unit(np.array([x,0.,z])) for x,z in [(1,1),(1,-1),(-1,-1),(-1,1)]]
square_apothem=1.175/math.sqrt(2)
square_mount_plane=square_apothem+.064

def square_side_mounts(model, batch):
 up=np.array([0.,1.,0.])
 for index,normal in enumerate(square_normals):
  across=np.cross(up,normal)
  center=normal*square_apothem
  for y in [-.13,.13]:
   anchor=center+up*y
   beam(batch['steel'],anchor-across*square_apothem,anchor+across*square_apothem,.044,.05,normal)
  # Chamfer the corners and put fasteners below the mating surface.
  outer=[(-.20,-.14),(-.14,-.20),(.14,-.20),(.20,-.14),(.20,.14),(.14,.20),(-.14,.20),(-.20,.14)]
  front=[normal*square_mount_plane+across*u+up*v for u,v in outer]
  back=[p-.049*normal for p in front]
  for i in range(8):
   j=(i+1)%8
   quad(batch['frame'],[back[i],back[j],front[j],front[i]])
  faces=[(0,k,k+1) for k in range(1,7)]
  for points,axis in [(front,normal),(back[::-1],-normal)]:
   for tri in faces:
    batch['steel'].triangle([points[i] for i in tri],[axis]*3,[outer[i] for i in tri])
  triangles=faces+[(8+a,8+c,8+b) for a,b,c in faces]
  for i in range(8):
   j=(i+1)%8
   triangles.extend([(8+i,8+j,j),(8+i,j,i)])
  pad=node('SideMountCollider'+str(index))
  pad['collider']=dict(type='mesh',trigger=0,convex=1,mesh=dict(vertices=front+back,submeshes=[triangles]))
  model.root['children'].append(pad)
  for side in (-1,1):
   bolt(batch,center+side*.23*across+up*.13+normal*.025,normal,.019)

def square_attachment_nodes(p):
 for idx,normal in enumerate(square_normals):
  xyz=[fmt(x) for x in normal*square_mount_plane]
  direction=[fmt(x) for x in normal]
  definition=', '.join(xyz+direction+['1'])
  p.set('node_stack_side'+str(idx+1),definition)
  if idx==0:p.set('node_attach',definition)

def make_cage(name,ns,ds,half,bays,donor=None,round_top=False):
 m=load(old/'Models'/((donor or 'RW_OctoSupport_Medium')+'.mu'));m.name=name;m.root=node(name) if not donor else m.root
 if donor:
  # Keep the independent storage assemblies, including their colliders. Their
  # original feet land on a set of octagonal inner mounting rails below.
  m.root['children']=[c for c in m.root['children'] if c['name'].startswith('RWSS_') and not c['name'].startswith('RWSS_Frame')]
  for c in m.root['children']:
   if c['name']!='RWSS_ServiceCore':
    c['scale']=(.76,1,.76)
    # The octagonal donor ends its payload leads at the discarded outside ring.
    c['children']=[child for child in c['children'] if not any('_'+color+'_' in child['name'] for color in ('blue','yellow'))]
    leads=Batch()
    for angle in (0,math.pi):
     for color,radius,y in [('blue',1.006,-.06),('yellow',1.045,.06)]:
      tube(leads[color],point(.30/.76,angle,y),point(radius/.76,angle,y),.008/.76)
    emit(m,c,'SquarePayloadFeed',leads)
 b=Batch();armor=[Batch(),Batch()];panels=[]
 inset=.038 if ns==(4,4) and not donor else .035
 ys=np.linspace(-half+inset*ds[0],half-inset*ds[1],bays+1)
 angles=sorted(set(round(math.pi/2+math.tau*j/n,9) for n in ns for j in range(n)))
 rings=[]
 for i,y in enumerate(ys):
  t=i/bays
  ring=[point((1-t)*ds[0]*side_r(ns[0],a)+t*ds[1]*side_r(ns[1],a),a,y) for a in angles];rings.append(ring)
  for p,q in zip(ring,ring[1:]+ring[:1]):
   strut(b,p,q,.075*min(ds));collider(m.root,p,q,.07*min(ds))
  if donor:
   for j in range(8):
    a=math.pi/2+j*math.pi/4;c=a+math.pi/4
    inner=min(.76*1.175,side_r(4,a)-.04);adjacent=min(.76*1.175,side_r(4,c)-.04)
    strut(b,point(inner,a,y),point(adjacent,c,y),.042)
    strut(b,point(inner,a,y),point(side_r(4,a),a,y),.042)
 for bay,(r,s) in enumerate(zip(rings,rings[1:])):
  for j,p in enumerate(r):
   k=(j+1)%len(r);q=r[k];u=s[j];v=s[k];w=.07*min(ds)
   strut(b,p,u,w);collider(m.root,p,u,w);strut(b,p,v,w*.49);strut(b,q,u,w*.49)
   cen=(p+q+u+v)/4;normal=unit(np.cross(q-p,u-p))
   if np.dot(normal,cen)<0:normal=-normal
   face=[cen+(x-cen)*.94+normal*.012*min(ds) for x in (p,q,v,u)]
   if np.dot(np.cross(face[1]-face[0],face[2]-face[0]),normal)<0:face.reverse()
   back=[x-normal*.025*min(ds) for x in face]
   for batch,mat in zip(armor,['white','grey']):
    quad(batch[mat],face);quad(batch[mat],back[::-1])
    if donor and (bay+j)%2==0:
     plate(batch,cen+.018*normal,np.cross(np.array([0,1,0]),normal),(0,1,0),.32,.20,.015,'frame',3)
    for h in range(4):
     k2=(h+1)%4;quad(batch['frame'],[face[h],back[h],back[k2],face[k2]])
     bolt(batch,cen+.86*(face[h]-cen)+normal*.004*min(ds),normal,.018*min(ds))
   tri=[(0,1,2),(0,2,3),(4,6,5),(4,7,6)]+[t for a in range(4) for k2 in [(a+1)%4] for t in [(a,a+4,k2+4),(a,k2+4,k2)]]
   co=node('PanelCollider'+str(len(panels)));co['collider']=dict(type='mesh',trigger=0,convex=1,mesh=dict(vertices=face+back,submeshes=[tri]));panels.append(co)
 for batch,label in zip(armor,['ArmorPanels','ArmorPanelsGrey']):
  group=node(label);m.root['children'].append(group);emit(m,group,label,batch);group['children'].extend(copy.deepcopy(panels))
 if ns==(4,4) and not donor:
  # Match the square girder's four internal cable pairs at both scales.
  for j in range(4):
   angle=j*math.pi/2
   for color,radius in [('blue',1.006),('yellow',1.045)]:
    path=[point(radius*ds[0],angle,-half),point(radius*ds[0],angle,-half+.045*ds[0]),
          point(radius*ds[1],angle,half-.045*ds[1]),point(radius*ds[1],angle,half)]
    for start,stop in zip(path,path[1:]):tube(b[color],start,stop,.009*min(ds),12)
   for sign,d in zip((-1,1),ds):
    y=sign*(half-.045*d)
    beam(b['frame'],point(.98*d,angle,y),point(1.175*d,angle,y),.045*d,.028*d)
    for radius in (1.006,1.045):
     tube(b['frame'],point(radius*d,angle,sign*half),point(radius*d,angle,y),.015*d,10)
    start=point(1.175*d,angle,sign*(half-.07*d));end=point(1.175*d,angle,sign*half)
    strut(b,start,end,.074*d);collider(m.root,start,end,.07*d)
  for sign,d in zip((-1,1),ds):
   rim(b,'steel',1.145*d,1.175*d,sign*half,sign*(half-.05*d),n=4)
 elif donor or round_top:
  for sign in ((-1,) if round_top else (-1,1)):
   rim(b,'steel',1.145,1.175,sign*half,sign*(half-.05),n=4)
  if round_top:
   # Plain 64-sided metal attachment flange, with an unobstructed central opening.
   rim(b,'steel',1.085,1.25,half,half-.072)
   rim(b,'frame',1.14,1.225,half-.073,half-.112)
  # Radial cable ordering gives the same color at quarter turns and end-for-end flips.
  for j in range(4):
   angle=j*math.pi/2
   for color,radius in [('blue',1.006),('yellow',1.045)]:
    tube(b[color],point(radius,angle,-half),point(radius,angle,half),.009,12)
   for y in ys:
    beam(b['frame'],point(.986,angle,y),point(1.175,angle,y),.044,.026)
    for radius in (1.006,1.045):
     tube(b['frame'],point(radius,angle,y-.016),point(radius,angle,y+.016),.014,10)
   for sign in (-1,1):
    start=point(1.175,angle,sign*(half-.070));end=point(1.175,angle,sign*half)
    strut(b,start,end,.074);collider(m.root,start,end,.07)
 else:
  for i,(d,n) in enumerate(zip(ds,ns)):
   y=(-1 if i==0 else 1)*half;z=ys[0 if i==0 else -1]
   for key,a,c in [('steel',1.243,1.247),('blue',1.247,1.263),('frame',1.263,1.273),('yellow',1.273,1.289),('steel',1.289,1.314)]:
    rim(b,key,a*d,c*d,y,z)
   for a in angles:strut(b,point(side_r(n,a)*d,a,z),point(1.25*d,a,z),.045*d)
  for a in (math.tau/3,2*math.tau/3):
   for key,da,track,w in [('steel',0,1.30,.014),('blue',.065,1.255,.007),('yellow',.092,1.281,.007)]:
    ang=a+da;p=point(track*ds[0],ang,-half);q=point(track*ds[1],ang,half);tube(b[key],p,q,w*min(ds))
    for y in ys:
     t=(y+half)/(2*half);d=(1-t)*ds[0]+t*ds[1]
     strut(b,point(((1-t)*ds[0]*side_r(ns[0],ang)+t*ds[1]*side_r(ns[1],ang)),ang,y),point(track*d,ang,y),.021*min(ds))
 if donor:square_side_mounts(m,b)
 emit(m,m.root,'RWG_Frame',b)
 if not donor:
  core=node('RWJ_Core');m.root['children'].append(core);cb=Batch()
  # The original 1.25 m core is retained; larger openings follow station hatches.
  bore=[(.225 if d==.5 and ns!=(4,4) else .485)*d for d in ds]
  lathe(cb['insulation'],[(-half,bore[0]+.035*ds[0]),(half,bore[1]+.035*ds[1])]);lathe(cb['frame'],[(half,bore[1]),(-half,bore[0])])
  for i,d in enumerate(ds):
   sign=i*2-1;y=sign*half;z=y-sign*.045*d;rim(cb,'steel',bore[i],bore[i]+.09*d,y,z)
   for j in range(ns[i]):
    a=math.pi/2+j*math.tau/ns[i];strut(cb,point(bore[i]+.04*d,a,z),point(side_r(ns[i],a)*d,a,z),.05*d)
  if round_top or ns==(4,4):
   for j in range(4):
    for key,da,radius in [('blue',-.025,.579),('yellow',.025,.600)]:
     a=j*math.pi/2+da
     tube(cb[key],point(radius*ds[0],a,-half),point(radius*ds[1],a,half),.007*min(ds),12)
  for a in (() if round_top or ns==(4,4) else (math.tau/3,2*math.tau/3)):
   for key,da in [('blue',.065),('yellow',.18)]:
    tube(cb[key],point(bore[0]+.052*ds[0],a+da,-half),point(bore[1]+.052*ds[1],a+da,half),.008*min(ds))
  emit(m,core,'Core',cb)
 else:
  widen(m,1,4)
  core=next(c for c in m.root['children'] if c['name']=='RWSS_ServiceCore')
  core['children']=[c for c in core['children'] if not c['name'].startswith(('RWSS_ServiceCore_blue_', 'RWSS_ServiceCore_yellow_'))]
  original_half=float(part(donor).get('node_stack_top').split(',')[1])
  harness=Batch()
  for j in range(4):
   angle=j*math.pi/2
   for color,radius in [('blue',1.006),('yellow',1.045)]:
    inner=.579 if color=='blue' else .600
    offset=-.025 if color=='blue' else .025
    tube(harness[color],point(inner,angle+offset,-original_half),point(inner,angle+offset,original_half),.007)
    for sign in (-1,1):
     y=sign*(original_half-(.14 if color=='blue' else .20))
     tube(harness[color],point(inner,angle+offset,y),point(radius,angle,y),.007)
  emit(m,core,'SquareCoreHarness',harness)
  for c in m.root['children']:
   if c['name'].startswith('RWSS_'):
    x,y,z=c['scale'];c['scale']=(x,y*half/original_half,z)
 write(m,models/(name+'.mu'))
def widen(m,s,sides=8):
 core=next(c for c in m.root['children'] if c['name']=='RWSS_ServiceCore')
 for co in list(core['children']):
  if 'collider' not in co:continue
  half=co['collider']['size'][1]/2;core['children'].remove(co)
  for j in range(16):
   a=j*math.tau/16; wall=node('ServiceWall'+str(j));wall.update(position=tuple(point(.532*s,a,0)),rotation=(0,math.sin(a/2),0,math.cos(a/2)),collider=dict(type='box',trigger=0,size=(.21*s,half*2,.075*s),center=(0,0,0)));core['children'].append(wall)
 for _,c in walk(core):
  if 'mesh' not in c:continue
  mesh=c['mesh'];v=np.array(mesh['vertices']);r=np.linalg.norm(v[:,[0,2]],axis=1)/s
  # Affine on each concentric component; leave the exterior harness and feet fixed.
  rr=np.interp(r,[0,.225,.308,.86,1.4],[0,.485,.625,.86,1.4])
  if sides==4:
   for i in np.where((r>1.13)&(r<1.2))[0]:rr[i]=side_r(4,math.atan2(v[i,0],v[i,2]))
  v[:,[0,2]]*=(rr/np.maximum(r,1e-9))[:,None];mesh['vertices']=v
for stem in ['RW_OctoSupport_'+l+h for l in ['Medium','XL'] for h in ['','_Hollow']]:
 m=load(old/'Models'/(stem+'.mu'));widen(m,1);write(m,models/(stem+'.mu'))
for l in ['Medium','Long']:
 stem='RW_HexSupport_'+l;m=load(old/'Models'/(stem+'.mu'));widen(m,.5);write(m,models/(stem+'_Wide.mu'))
for l,h,bays in [('Medium',1.325,2),('XL',2.375,4)]:make_cage('RWR_Square_'+l,(4,4),(1,1),h,bays,'RW_OctoSupport_'+l)
make_cage('RWR_SquareRound',(4,16),(1,1),.405,1,round_top=True)
# The square frame supplies the inboard bus for the optional life support carrier.
for payload in ('RWSS_KLS_OctoSupport_Medium','RWSS_KLS_XL'):
 m=load(old/'Models'/(payload+'.mu'))
 carrier=next(c for _,c in walk(m.root) if c['name']=='KLS_Carrier')
 carrier['children']=[c for c in carrier['children'] if c['name'] not in ('KLS_Carrier_blue_0','KLS_Carrier_yellow_0')]
 write(m,models/(payload+'_Square.mu'))
# Physical spans at 5 m are 2.65, 5.30, 7.40 and 9.50 metres.
square_extra=[('Short',.6625,1,'Medium',1.325),('Long',1.85,3,'XL',2.375)]
for length,half,bays,source_length,source_half in square_extra:
 make_cage('RWR_Square_'+length,(4,4),(1,1),half,bays,'RW_OctoSupport_'+source_length)
kls=parse(read(compat/'KerbalismLifeSupport.cfg'));extra=[];new=[];kr=[]
def clone(src,name,title,size,ref,model=None,packing=1,length_scale=1):
 p=part(src);ratio=size/ref;vol=ratio**3*packing
 p.set('name',name);p.set('title','RoosterWorks '+title);p.set('bulkheadProfiles','size'+str(size))
 p.set('rescaleFactor',fmt(float(p.get('rescaleFactor','1'))*ratio));p.set('tags','roosterworks '+title.lower()+' station structural')
 for key,value in list(p.values):
  if key.startswith('node_stack_'):p.set(key,value.rsplit(',',1)[0]+', '+str(size))
 if model:next(c for c in p.children if c.header=='MODEL').set('model',gd+'/Models/'+model)
 for c in children(p):
  for key,v in list(c.values):
   if key in ('mass','addedMass','tankMass','baseVolume'):c.set(key,fmt(float(v)*vol))
   elif key in ('cost','entryCost','addedCost'):c.set(key,round(float(v)*vol))
   elif key=='title' and v.startswith('Battery Only'):c.set(key,'Battery Only')
 if any(c.get('moduleID') in ('HubStorage','SupportStorage') for c in p.children):kr.append(name)
 if any(c.get('moduleID')=='SupportStorage' for c in p.children):
  patch=copy.deepcopy(next(n for n in kls.children if n.header.startswith('@PART['+src+']')))
  patch.header=patch.header.replace(src,name).replace('#baseVolume[1]','#baseVolume['+fmt(vol)+']')
  for c in children(patch):
   for key in ('addedMass','addedCost'):
    if c.get(key):c.set(key,fmt(float(c.get(key))*vol))
   if c.header=='MODEL' and packing!=1:
    c.set('scale',f'0.76, {fmt(length_scale)}, 0.76');c.set('model',c.get('model')+'_Square')
  extra.append(dump(patch))
 put(p);new.append(name);return p
for length in ('Medium','XL'):
 clone('RW_OctoSupport_'+length,'RWR_Octo125_'+length,'1.25 m Octo '+length+' Girder',1,2)
for length in ('Medium','Long'):
 p=part('RW_HexSupport_'+length)
 p.set('title','RoosterWorks 1.25 m Hex '+length+' Girder')
 put(p)
for size in [2,3,4]:
 d=size*1.25;tag=str(int(d*100))
 for l in ['Medium','Long']:
  clone('RW_HexSupport_'+l,'RWR_Hex'+tag+'_'+l,f'{d:g} m Hex {l} Girder',size,1,'RW_HexSupport_'+l+'_Wide')
 clone('RW_Hex125_Adapter','RWR_HexRound_'+tag,f'{d:g} m Hex to Round Adapter',size,1)
for size in (1,2,3,4):
 d=size*1.25;tag=str(125*size)
 for l in ['Medium','XL']:
  p=clone('RW_OctoSupport_'+l,'RWR_Square'+tag+'_'+l,f'{d:g} m Square {l} Girder',size,2,'RWR_Square_'+l,.76**2)
  square_attachment_nodes(p);put(p)
for size in (1,2,3,4):
 diameter=size*1.25;scale=size/2
 name=f'RWR_SquareRound_{125*size}'
 p=part('RWG_Reducer_250_375')
 p.set('name',name);p.set('title',f'RoosterWorks {diameter:g} m Square-to-Round Girder Adapter')
 p.set('description','Join the square girder at the four-corner foot and a round module at the circular flange. Select open framing or armor, with an optional central service passage.')
 p.set('tags','roosterworks square round transition girder adapter truss')
 p.set('rescaleFactor',fmt(scale));p.set('bulkheadProfiles',f'size{size}')
 for label,sign in [('top',1),('bottom',-1)]:
  p.set('node_stack_'+label,f'0, {sign*.405:g}, 0, 0, {sign}, 0, {size}')
 for c in children(p):
  for field in ('mass','addedMass','cost','entryCost','addedCost'):
   if c.get(field):c.set(field,fmt(float(c.get(field))*.55*scale**3))
 next(c for c in p.children if c.header=='MODEL').set('model',gd+'/Models/RWR_SquareRound')
 put(p);new.append(name)
for length,half,bays,source_length,source_half in square_extra:
 ratio=half/source_half
 p=clone('RW_OctoSupport_'+source_length,'RWR_Square500_'+length,'5 m Square '+length+' Girder',4,2,'RWR_Square_'+length,.76**2*ratio,ratio)
 for label,sign in [('top',1),('bottom',-1)]:
  p.set('node_stack_'+label,f'0, {sign*half:g}, 0, 0, {sign}, 0, 4')
 square_attachment_nodes(p);put(p)
for l in ['Medium','XL']:
 clone('RW_Octo375Support_'+l,'RWR_Octo500_'+l,'5 m Octo '+l+' Girder',4,3)
clone('RW_Octo375_Adapter','RWR_OctoRound_500','5 m Octo to Round Adapter',4,3)
clone('RWG_Hub_375','RWR_Hub_500','5 m Six-Way Girder Hub',4,3)
p=clone('RWG_Docking_375','RWR_Docking_500','5 m Girder Docking Coupler',4,3)
module(p,'ModuleDockingNode').set('nodeType','size4')
res=next(c for c in p.children if c.header=='RESOURCE');res.set('amount',200);res.set('maxAmount',200)
p.set('description','5 m docking coupler with a size4 latch, approach light and 200 EC battery.');put(p)
for small,large in combinations(range(1,5),2):
 shapes=['Hex','Octo'] if large==4 else ['Hex']
 if (small,large) in ((1,2),(2,3)):shapes.append('Square')
 for shape in shapes:
  name=f'RWR_{shape}Reducer_{125*small}_{125*large}'
  # Native geometry in metres, independent of the donor reducer scale.
  ds=(large/2,small/2);ns=(6,6) if shape=='Hex' else (8,6 if small==1 else 8)
  if shape=="Square":ns=(4,4)
  half=.28*(ds[0]+ds[1])+.27*abs(ds[0]-ds[1])
  make_cage(name,ns,ds,half,1)
  p=part('RWG_Reducer_250_375');p.set('name',name)
  p.set('title',f'RoosterWorks {small*1.25:g}–{large*1.25:g} m {shape} Girder Adapter')
  p.set('bulkheadProfiles',f'size{small}, size{large}')
  p.set('node_stack_bottom',f'0, {-half:g}, 0, 0, -1, 0, {large}');p.set('node_stack_top',f'0, {half:g}, 0, 0, 1, 0, {small}')
  if shape=='Square':
   p.set('title',f'RoosterWorks {large*1.25:g} m to {small*1.25:g} m Square Girder Adapter')
   p.set('description','Join two sizes of square truss with a tapered frame and internal corner wiring. Choose open or armored sides and an optional service passage.')
   p.set('tags','roosterworks square girder truss reducer adapter transition structural')
  factor=half/.825*sum(ds)/2.5
  for c in children(p):
   for k in ['mass','addedMass','cost','entryCost','addedCost']:
    if c.get(k):c.set(k,fmt(float(c.get(k))*factor))
  next(c for c in p.children if c.header=='MODEL').set('model',gd+'/Models/'+name)
  put(p);new.append(name)
(compat/'RoadmapKerbalism.cfg').write_text('\n'.join(extra),encoding='utf8')

# Bring existing reducer and hub core mouths to the same bore as the wider straight cores.
for f in list(models.glob('RWG_Reducer*.mu'))+[models/'RWG_Hub_250.mu',models/'RWG_Hub_375.mu']:
 m=load(old/'Models'/f.name);core=next(c for c in m.root['children'] if c['name']=='RWJ_Core')
 for _,c in walk(core):
  if 'mesh' not in c:continue
  mesh=c['mesh'];v=np.array(mesh['vertices']);axis=1
  if 'Hub' in f.name:
   # Each arm is authored in world axes; infer its axis from the center of its sleeve.
   if 'Arm' not in c['name']:
    mesh['vertices']=v*1.56;continue
   index=re.search(r'Arm(\d+)',c['name'])[1]
   sleeve=next(o for _,o in walk(core) if o['name']=='RWJ_CoreArm'+index+'_insulation_0')
   axis=int(np.argmax(abs(np.mean(sleeve['mesh']['vertices'],axis=0))));d=np.ones(len(v));blend=np.ones(len(v))
  else:
   small,large=[int(i)/250 for i in f.stem.split('_')[-2:]]
   half=float(part(f.stem).get('node_stack_top').split(',')[1])
   t=np.clip((v[:,1]+half)/(2*half),0,1);d=(1-t)*large+t*small;blend=1-t if small==.5 else np.ones(len(v))
  axes=[i for i in range(3) if i!=axis];r=np.linalg.norm(v[:,axes],axis=1)/d
  rr=np.interp(r,[0,.22,.30,.86,2],[0,.485,.615,.86,2]);v[:,axes]*=(1+(rr/np.maximum(r,1e-9)-1)*blend)[:,None];mesh['vertices']=v
 write(m,f)
for f in list(parts.glob('RWG_Docking_*.cfg'))+[parts/'RWR_Docking_500.cfg']:
 p=parse(read(f)).children[0];module(p,'ModuleLight').set('canBlink','false');p.children.append(Node('MODULE',[('name','ModuleRWApproachBlink')]));put(p)
hub=load(models/'RWG_Hub_250.mu')
square_hub(hub,collider)
write(hub,models/(hub.name+'.mu'))
for size,donor in [(1,'RWG_Hub_125'),(2,'RWG_Hub_250'),(3,'RWG_Hub_375'),(4,'RWR_Hub_500')]:
 p=parse(read(parts/(donor+'.cfg'))).children[0]
 name='RWR_SquareHub_'+str(size*125)
 p.set('name',name);p.set('title',f'RoosterWorks {1.25*size:g} m Square Six-Way Girder Hub')
 p.set('description','Six square truss connections with internal blue and yellow wiring, switchable armor, and a choice of storage or central service core.')
 p.set('tags','roosterworks square girder truss six way hub station junction storage')
 next(c for c in p.children if c.header=='MODEL').set('model',gd+'/Models/'+hub.name)
 put(p);new.append(name);kr.append(name)
(compat/'RoadmapKRnD.cfg').write_text('\n'.join('@PART['+n+']:NEEDS[KRnD]:AFTER[KRnD]\n{\n    !MODULE[KRnDModule],* {}\n}\n' for n in kr),encoding='utf8')
# Square receiver with the same capture plane and control axes as the round port.
def make_square_receiver():
 model=load(old/'Models/RWG_Docking_250.mu')
 model.name='RWSD_SquareReceiver'
 model.root['name']=model.name
 model.root['children']=[c for c in model.root['children'] if c['name'] in
     ('DockFace','DockControl','RW_DockingDiffuser','RW_DockingApproachLight','DockLighting_frame_0')]
 frame=Batch()
 for lower,upper in [(-.19,-.136),(.095,.151)]:
  rim(frame,'steel',1.105,1.175,lower,upper,n=4)
 rim(frame,'frame',.739,.810,-.137,.145)
 rim(frame,'steel',.757,.825,.144,.19)
 rim(frame,'black',.825,.842,.148,.181)
 finishes=[Batch(),Batch()]
 for i in range(4):
  a=i*math.pi/2;b=a+math.pi/2
  for radius,color in [(1.006,'blue'),(1.045,'yellow')]:
   tube(frame[color],point(radius,a,-.19),point(radius,a,.064),.009,12)
   tube(frame[color],point(radius,a,.064),point(.801,a,.077),.009,12)
  strut(frame,point(1.144,a,-.147),point(1.144,a,.12),.069)
  strut(frame,point(1.144,a,-.147),point(1.144,b,.12),.034)
  strut(frame,point(.79,a,.11),point(1.145,a,.11),.067)
  p=point(1.14,a,0);q=point(1.14,b,0)
  collider(model.root,p,q,.105)
  normal=unit(p+q)
  for batch,color in zip(finishes,('white','grey')):
   corners=[point(1.15,a,-.135),point(1.15,b,-.135),point(1.15,b,.101),point(1.15,a,.101)]
   center=np.mean(corners,axis=0)
   outer=[center+.94*(v-center)+normal*.018 for v in corners]
   if np.dot(np.cross(outer[1]-outer[0],outer[2]-outer[0]),normal)<0:outer.reverse()
   inner=[v-normal*.018 for v in outer]
   quad(batch[color],outer);quad(batch['frame'],inner[::-1])
   for j in range(4):
    k=(j+1)%4;quad(batch['frame'],[outer[j],inner[j],inner[k],outer[k]])
    bolt(batch,center+.82*(outer[j]-center)+normal*.013,normal,.014)
  bolt(frame,point(.906,a,.133),(0,1,0),.025)
 receiver_hardware(frame)
 emit(model,model.root,'SquareDockFrame',frame)
 for label,batch in zip(('ArmorPanels','ArmorPanelsGrey'),finishes):
  group=node(label);model.root['children'].append(group);emit(model,group,label,batch)
 write(model,models/(model.name+'.mu'))
 return model.name

receiver=make_square_receiver()
for size in (1,2,3,4):
 diameter=1.25*size;tag=str(125*size)
 baseline=('RWR' if size==4 else 'RWG')+'_Docking_'+tag
 p=parse(read(parts/(baseline+'.cfg'))).children[0]
 name='RWSD_Docking_'+tag
 dock=module(p,'ModuleDockingNode')
 dock.set('captureRange',fmt(.06+.015*size))
 dock.set('captureMinFwdDot','0.99')
 p.set('name',name);p.set('title',f'RoosterWorks {diameter:g} m Square Docking Port')
 p.set('description',f'Square girder receiver with four internal cable connections, a lighted capture ring and a size{size} docking interface.')
 p.set('tags','roosterworks square girder docking port coupler light battery')
 p.set('rescaleFactor',fmt(size/2))
 for label,sign in [('bottom',-1),('top',1)]:
  p.set('node_stack_'+label,f'0, {sign*.19:g}, 0, 0, {sign}, 0, {size}')
 next(c for c in p.children if c.header=='MODEL').set('model',gd+'/Models/'+receiver)
 put(p);new.append(name)
# An LFO-only payload model keeps the original single-fluid tank and mounts
# independently selectable, including on older craft using the same main model.
def make_medium_lfo(donor, asset):
 m=load(models/(donor+'.mu'))
 pack=next(c for c in m.root['children'] if c['name']=='RWSS_TankPack')
 shell=next(c for c in pack['children'] if c['name']=='RWSS_TankPack_tank_0')
 shell_half=max(v[1] for v in shell['mesh']['vertices'])
 radius=max(v[0] for v in shell['mesh']['vertices'])
 cfg=parse(read(parts/({'Hex':'RW_HexSupport_Medium','Octo':'RW_OctoSupport_Medium','Square':'RWR_Square250_Medium'}[asset]+'.cfg'))).children[0]
 half=float(cfg.get('node_stack_top').split(',')[1])
 m.name='RWSS_MediumLFO_'+asset;m.root=node(m.name)
 pair=node('RWSS_MediumTwinTanks');m.root['children'].append(pair)
 for label,fraction,center in [('Oxidizer',.55,-.45*half),('LiquidFuel',.45,.55*half)]:
  chamber=copy.deepcopy(pack);chamber['name']=label+'Vessel'
  chamber['scale']=(pack['scale'][0],fraction,pack['scale'][2])
  chamber['position']=(0,center,0)
  for child in chamber['children']:child['name']=label+'_'+child['name']
  pair['children'].append(chamber)
 y1=-.45*half+.55*shell_half
 y2=.55*half-.45*shell_half
 assert y2>y1
 feed=Batch()
 tube(feed['steel'],(0,y1-.008,0),(0,y2+.008,0),radius*.10,24)
 for y in (y1+.18*(y2-y1),y2-.18*(y2-y1)):
  tube(feed['bronze'],(0,y-.009,0),(0,y+.009,0),radius*.14,16)
 emit(m,pair,'IntertankUnion',feed);write(m,models/(m.name+'.mu'))
 return m.name

medium_payloads={family:make_medium_lfo(donor,family) for family,donor in
                 [('Hex','RW_HexSupport_Medium'),('Octo','RW_OctoSupport_Medium'),('Square','RWR_Square_Medium')]}
for path in parts.glob('*Medium.cfg'):
 p=parse(read(path)).children[0]
 storage=next((c for c in p.children if c.get('moduleID')=='SupportStorage'),None)
 if storage is None:continue
 family=next(f for f in medium_payloads if f in p.get('name'))
 p.children.append(Node('MODEL',[('model',gd+'/Models/'+medium_payloads[family])]))
 next(c for c in storage.children if c.get('name')=='LFO').set('transform','RWSS_MediumTwinTanks')
 put(p)
# Preserve serialized part IDs for craft that already use these retired fittings.
for name in ('RW_Hex125_Adapter','RW_Octo25_Adapter','RW_Octo375_Adapter',
             'RWR_HexRound_250','RWR_HexRound_375','RWR_HexRound_500','RWR_OctoRound_500'):
 retired=parse(read(parts/(name+'.cfg'))).children[0]
 retired.set('category','none')
 retired.set('TechHidden','True')
 put(retired)
from girder_balance import rebalance, balance_hardware
rebalance(parts,compat,read)
balance_hardware(parts,compat,read)
for f in parts.glob('*Hub_*.cfg'):
 p=parse(read(f)).children[0]
 p.set('stackSymmetry','3')
 put(p)
from service_payloads import service_ports,gas_storage
service_ports(models,parts)
gas_storage(parts,compat)
from girder_fission import build_reactors
build_reactors(parts,models,compat)
shared=out/'Shared-Materials'
if not shared.is_dir():shared=out/'Shared-Materials'
sys.path.insert(0,str(shared))
import hardware
hardware.apply(models)
import hub_physics
hub_physics.apply(models,parts)
from optimize_meshes import consolidate
consolidate(models)
for texture in (out.parent/'GameData'/gd/'Models').glob('*.png'):
 if texture.name not in ('rwss_reactor_atlas.png',) and (texture.name in ['rwss_steel.png', 'rwss_white.png', 'rwss_frame.png', 'rwss_bronze.png', 'rwss_tank.png', 'rwss_black.png', 'rwss_blue.png', 'rwss_yellow.png', 'rwss_grey.png', 'rwss_insulation.png'] or not (models/texture.name).exists()):
  shutil.copyfile(texture,models/texture.name)
# Ship only the four generated jet assets from the tested port overlay.
for rel in ('Models/RWPortJetsRound.mu','Models/RWPortJetsSquare.mu','Plugins/RWPortRCS.dll','Compatibility/PortRCS.cfg'):
 shutil.copyfile(out/'PortRCS'/'GameData'/gd/rel,dest/rel)
plugin=dest/'Plugins/StationSupportLights.dll'
assert plugin.is_file(),'Compile the blink helper with build-light.ps1 first.'
vf=next(dest.glob('*.version'));meta=json.loads(read(vf));meta['VERSION']=dict(MAJOR=1,MINOR=1,PATCH=2,BUILD=0);vf.write_text(json.dumps(meta,indent=2)+'\n')
# Validate the actual emitted part/model relationships, including the optional payloads.
allparts={};names={}
def objects(stem):
 if stem not in names:
  m=load(models/(stem+'.mu'));names[stem]={c['name'] for _,c in walk(m.root)}
  for tex in m.textures:assert any((models/(tex['name']+ext)).is_file() for ext in ['.png','.dds']),tex
 return names[stem]
for f in parts.glob('*.cfg'):
 p=parse(read(f)).children[0];name=p.get('name');assert name not in allparts;allparts[name]=p
 objs=set().union(*(objects(c.get('model').split('/')[-1]) for c in p.children if c.header=='MODEL'))
 for c in children(p):
  if c.header=='SUBTYPE':assert all(v in objs for k,v in c.values if k=='transform'),(name,c.values)
  if c.header=='GAMEOBJECTS':assert all(k in objs for k,v in c.values),(name,c.values)
for block in extra:
 patch=parse(block).children[0];assert 'RWSS_KLS_Payload' in objects(patch.children[0].get('model').split('/')[-1])
assert len(new)==49 and len(set(new))==len(new)
shutil.copyfile(out.parent/'GameData'/gd/'INSTALL.txt',dest/'INSTALL.txt')
zpath=out/'RoosterWorks-Station-Support-v1.1.2.zip'
with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
 for f in sorted(dest.rglob('*')):
  if f.is_file():z.write(f,f.relative_to(out))
with zipfile.ZipFile(zpath) as z:assert z.testzip() is None
print(len(allparts),'parts;',len(new),'new;',len(extra),'new optional Kerbalism payloads;',len(kr),'additional KRnD exclusions.',flush=True)







