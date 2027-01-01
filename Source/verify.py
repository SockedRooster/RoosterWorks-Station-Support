"""Independent fit and compatibility checks on the install ZIP."""
from pathlib import Path
from collections import Counter
from fnmatch import fnmatchcase
import sys,zipfile,tempfile,re,math
out=Path(__file__).resolve().parent
base=out/'Geometry'
sys.path[:0]=[str(base/'Tools'),str(base/'Source')]
from low_impact import limit_worker
limit_worker(1)
import numpy as np
from native_model import load,walk
from config_nodes import parse
def cfg(f):
 b=f.read_bytes()
 try:s=b.decode('utf8')
 except UnicodeDecodeError:s=b.decode('cp1252')
 return parse(s).children[0]
def nodes(p):return {k:v for k,v in p.values if k.startswith('node_')}
with zipfile.ZipFile(next(out.glob('RoosterWorks-Station-Support-v1.1.2.zip'))) as z:
 assert all(n.startswith('GameData/RoosterWorksStationSupport/') for n in z.namelist())
 assert all(z.read(n)==(out/n).read_bytes() for n in z.namelist())
 gd=out/'GameData/RoosterWorksStationSupport'
 ps={p.get('name'):p for f in (gd/'Parts').glob('*.cfg') for p in [cfg(f)]}
 tanks={}
 for f in (gd/'Compatibility').glob('*.cfg'):
  for t in parse(f.read_text(encoding='utf-8-sig')).children:
   if t.header.startswith('B9_TANK_TYPE'):
    tanks[t.get('name')]=t
 check_count=0
 for key,p in ps.items():
  if p.get('category')!='Structural':continue
  frame=float(p.get('mass'))
  assert int(p.get('cost'))==round(frame*800/.45),key
  if 'SquareRound_' in key or 'Hub_' in key:
   scale=int(key.split('_')[-1])/250
   reference=.374 if 'SquareRound_' in key else 1.3
   assert math.isclose(frame,reference*scale**(3 if scale<1 else 2)),key
  sw=next(m for m in p.children if m.get('name')=='ModuleB9PartSwitch')
  for sub in sw.children:
   if sub.header!='SUBTYPE':continue
   assert float(sub.get('addedCost'))>=0,key
   if sub.get('name') not in ('Battery','Standard'):continue
   tank=tanks[sub.get('tankType')]
   amounts={r.get('name'):float(sw.get('baseVolume'))*float(r.get('unitsPerVolume')) for r in tank.children}
   mass=float(sub.get('addedMass'))+float(tank.get('tankMass',0))*float(sw.get('baseVolume'))
   assert math.isclose(mass,amounts['ElectricCharge']/20000+amounts.get('MonoPropellant',0)/3750,rel_tol=1e-8),key
   check_count+=1
 assert check_count==68
 print('Verified battery and mixed hardware:',check_count)
 fission=parse((gd/'Compatibility/GirderFission.cfg').read_text(encoding='utf8'))
 eligible={k for k,p in ps.items() if k.endswith(('_Medium','_Long','_XL')) and any(m.get('moduleID')=='SupportStorage' for m in p.children)}
 plants={};gates=set();heat_loads={};passive=set()
 for patch in fission.children:
  assert ':NEEDS[CommunityResourcePack,SystemHeat,B9PartSwitch]' in patch.header
  if not patch.header.startswith('@PART['):continue
  partname=patch.header.split('[')[1].split(']')[0]
  small=ps[partname].get('bulkheadProfiles')=='size1'
  if patch.header.endswith(':FINAL'):
   mods=patch.children[-1].children[0]
   assert '~name[RWSS_Fission]' in mods.header and len(mods.children)==2+3*small and all(m.get('moduleActive')=='false' for m in mods.children)
   if small:
    sink,rad,wrapper,readout,editor=patch.children
    assert readout.get("name")=="RWSSIntegralRadiatorReadout"
    assert sink.get("ignoreTemperature")=="true" and sink.get("moduleID")=="rwssFinBank"
    for group in editor.children:
     ids=[m.children[0].get("moduleID") for m in group.children if m.children[0].get("name")=="ModuleSystemHeat"]
     assert "rwssFinBank" in ids and None not in ids
    assert wrapper.header.endswith(":NEEDS[RWSSKerbalismRadiatorCompanion]") and wrapper.get("radiatorModuleID")==rad.get("moduleID")
    assert rad.get('systemHeatModuleID')==sink.get('moduleID') and rad.get('IsCooling')=='true'
    curve=[tuple(map(float,v.split())) for _,v in rad.children[0].values]
    assert curve==[(0,0),(600,0),(650,10),heat_loads[partname],(800,189)]
    assert wrapper.children[0].values==rad.children[0].values
    assert editor.children[1].children[0].get('moduleActive')=='true'
    passive.add(partname)
   gates.add(partname);continue
  modelref,loop,reactor,switch=patch.children[:4]
  assert len(patch.children)==4 and modelref.get('model').startswith('RoosterWorksStationSupport/Models/')
  plants[partname]=int(reactor.children[1].values[-1][1].split()[1])
  heat_loads[partname]=(float(reactor.get('NominalTemperature')),float(reactor.children[0].values[-1][1].split()[1]))
  p=ps[partname];scale=float(p.get('rescaleFactor'))
  assert np.allclose(np.fromstring(modelref.get('scale'),sep=',')*scale,1)
  mu=load(gd/(modelref.get('model').split('/',1)[1]+'.mu'))
  assert all(tex['name'].startswith('rwss_') and any((gd/'Models'/(tex['name']+ext)).is_file() for ext in ('.png','.dds')) for tex in mu.textures)
  assert {'rwss_reactor_skin','rwss_reactor_skin_NRM'} <= {t['name'] for t in mu.textures}
  sub=switch.children[0]
  payload=mu.root['children'][0]
  assert [v for k,v in sub.values if k=='transform']==[payload['name']]
  assert {c['name'] for c in payload['children']}=={'PlantMounts','ReactorGenerator','HeatExchangers','CoolantReservoirs','PumpMotors','CoolantPlumbing'}|({'IntegralRadiators'} if small else set())
  half=float(p.get('node_stack_top').split(',')[1])*scale
  for _,c in walk(payload):
   if 'mesh' in c:
    verts=np.asarray(c['mesh']['vertices'])
    assert np.isfinite(verts).all() and np.max(abs(verts[:,1]))<half,(partname,c['name'])
  def section_vertices(group):
   return np.concatenate([np.asarray(c['mesh']['vertices']) for _,c in walk(group) if 'mesh' in c])
  groups={group['name']:group for group in payload['children']}
  clearance=section_vertices(groups['HeatExchangers'])[:,1].min()-section_vertices(groups['PumpMotors'])[:,1].max()
  assert clearance>0.01,(partname,clearance)
  for _,pipe in walk(groups['CoolantPlumbing']):
   if 'mesh' not in pipe:continue
   mesh=pipe['mesh'];indices=np.asarray(mesh['submeshes'][0])
   a,b,c=np.asarray(mesh['vertices'])[indices].transpose(1,0,2)
   normals=np.asarray(mesh['normals'])[indices].mean(axis=1)
   assert np.all((np.cross(b-a,c-a)*normals).sum(axis=1)>=-1e-8),(partname,pipe['name'])
  assert reactor.get('systemHeatModuleID')==loop.get('moduleID')
  assert len(sub.children)==2 and all(m.get('moduleActive')=='true' for m in sub.children)
  streams={r.get('ResourceName'):r for r in reactor.children if r.get('ResourceName')}
  assert streams['EnrichedUranium'].get('Ratio')==streams['DepletedFuel'].get('Ratio') and all(r.get('FlowMode')=='NO_FLOW' for r in streams.values())
  tank=tanks[sub.get('tankType')]
  res={r.get('name'):r for r in tank.children}
  assert set(res)=={'EnrichedUranium','DepletedFuel','ElectricCharge'}
  assert res['DepletedFuel'].get('percentFilled')=='0' and res['EnrichedUranium'].get('percentFilled')=='100'
 assert passive=={'RW_HexSupport_Medium','RW_HexSupport_Long','RWR_Octo125_Medium','RWR_Octo125_XL','RWR_Square125_Medium','RWR_Square125_XL'}
 assert heat_loads['RWR_Hex375_Long']==(850,1406.25)
 assert (gd/'Plugins/StationSupportRadiatorCompatibility.dll').is_file()
 assert (gd/'Compatibility/RadiatorCompatibility.cfg').read_bytes()==(out/'RadiatorCompatibility.cfg').read_bytes()
 assert set(plants)==eligible==gates and plants['RWR_Square500_XL']==3000
 assert len(z.namelist())==len(set(z.namelist()))
 assert set(z.namelist())=={f.relative_to(out).as_posix() for f in gd.rglob('*') if f.is_file()}
 from verify_integrations import check as check_integrations
 check_integrations(gd,ps)
 assert (gd/'LICENSE').read_bytes()==(out/'LICENSE').read_bytes()
 print('Verified fission payloads:',len(plants),'rated outputs:',sorted(set(plants.values())))
 for key,p in ps.items():
  storage=next((m for m in p.children if m.get('moduleID')=='SupportStorage'),None)
  if not storage:continue
  subs={s.get('name'):s for s in storage.children}
  frame=float(p.get('mass'))
  basevol=float(storage.get('baseVolume'))
  tank=tanks[subs['LFO'].get('tankType')]
  contents={r.get('name'):basevol*float(r.get('unitsPerVolume')) for r in tank.children}
  total=sum(contents.values())
  assert abs(contents['LiquidFuel']/total-.45)<1e-7
  assert math.isclose(basevol*float(tank.get('tankMass')),total*.000625,rel_tol=1e-7)
  for kind in ('LF','Ox','LFO','Mono','Xenon','Battery','Standard','Empty','ServiceCore'):
   sub=subs[kind]
   dry=frame+float(sub.get('addedMass',0))
   if sub.get('tankType'):
    dry+=basevol*float(tanks[sub.get('tankType')].get('tankMass',0))
   assert (dry==frame if kind=='Empty' else dry>frame),(key,kind,dry)
  if key.endswith('_Medium'):
   payload=next(c.get('model') for c in p.children if c.header=='MODEL' and 'MediumLFO' in c.get('model'))
   pair=load(gd/(payload.split('/',1)[1]+'.mu')).root['children'][0]
   assert [s.get('name') for s in storage.children if s.get('transform')==pair['name']]==['LFO']
   bounds=[]
   for chamber in pair['children'][:2]:
    assert any(c['name'].startswith('RW_Saddle_') for c in chamber['children'])
    shell=next(c for c in chamber['children'] if c['name'].endswith('_TankPack_tank_0'))
    a=np.array(shell['mesh']['vertices'])[:,1]*chamber['scale'][1]+chamber['position'][1]
    bounds.append((a.min(),a.max()))
   joint=next(c for c in pair['children'] if c['name']=='IntertankUnion_steel_0')
   yy=np.array(joint['mesh']['vertices'])[:,1]
   assert yy.min()<bounds[0][1]<bounds[1][0]<yy.max()
  if key in ('RW_OctoSupport_XL','RWR_Hex250_Long','RWR_Hex375_Long'):
   print(key,'empty tonnes',round(frame,4),'LF/Ox',*[round(v,1) for v in contents.values()])
  if key=='RW_OctoSupport_XL':
   assert math.isclose(frame,.285) and math.isclose(total,3800)
 organizer=parse((gd/'Compatibility/TrussCategories.cfg').read_text(encoding='utf8'))
 labels={n.get('name'):n.get('Label') for n in organizer.children if n.header.startswith('ORGANIZERSUBCATEGORY')}
 assert labels=={'rwssHexagonalTrusses':'Hexagonal Trusses','rwssOctagonalTrusses':'Octagonal Trusses','rwssSquareTrusses':'Square Trusses','rwssTrussHubs':'Truss Hubs','rwssTrussAdapters':'Truss Adapters'}
 retired={'RW_Hex125_Adapter','RW_Octo25_Adapter','RW_Octo375_Adapter','RWR_OctoRound_500',
          'RWR_HexRound_250','RWR_HexRound_375','RWR_HexRound_500'}
 assert all(ps[k].get('category')=='none' and ps[k].get('TechHidden')=='True' for k in retired)
 for key in passive:
  assert ps[key].get('category')=='Structural' and '1.25 m' in ps[key].get('title')
 categories=Counter()
 for key,p in ps.items():
  hits=[]
  for rule in organizer.children:
   if not rule.header.startswith('@PART['):continue
   patterns=rule.header.split('[')[1].split(']')[0].split('|')
   if not any(fnmatchcase(key,pattern) for pattern in patterns):continue
   if '#category[Structural]' in rule.header and p.get('category')!='Structural':continue
   if '@MODULE[ModuleDockingNode]' in rule.header and not any(c.get('name')=='ModuleDockingNode' for c in p.children):continue
   hits.append(rule.children[0].get('%organizerSubcategory'))
  if p.get('category')=='none':
   assert not hits,(key,hits)
   categories['hidden compatibility parts']+=1
   continue
  if p.get('category')=='Coupling':expected='dockingPorts'
  elif 'Hub' in key:expected='rwssTrussHubs'
  elif 'Reducer' in key or 'Round' in key or 'Adapter' in key:expected='rwssTrussAdapters'
  elif 'Hex' in key:expected='rwssHexagonalTrusses'
  elif 'Square' in key:expected='rwssSquareTrusses'
  else:expected='rwssOctagonalTrusses'
  assert hits==[expected],(key,hits,expected)
  categories[labels.get(expected,'Docking Ports')]+=1
 print('VAB classification:',dict(categories))
 for f in (base/'Input/Parts').glob('*.cfg'):
  p=cfg(f);q=ps[p.get('name')]
  assert nodes(p)==nodes(q) and p.get('rescaleFactor')==q.get('rescaleFactor')
  assert all([(c.get('moduleID'),[v.get('name') for v in c.children]) for c in p.children if c.get('moduleID')]==[(c.get('moduleID'),[v.get('name') for v in c.children]) for c in q.children if c.get('moduleID')] for _ in [0])
 def model(p):return load(gd/(next(c.get('model') for c in p.children if c.header=='MODEL').split('/',1)[1]+'.mu'))
 counts=Counter();cache={}
 for key,p in ps.items():
  if 'Docking_' in key or re.fullmatch(r'.*Support_(Medium|Long|XL)|RWR_(Square|Hex|Octo)\d+_(Short|Medium|Long|XL)',key):
   mesh_model=model(p)
   fittings=[c for c in mesh_model.root['children'] if c['name'].startswith('RW_Hardware_')]
   assert fittings and len({c['name'] for c in fittings})==len(fittings),key
   limit=float(p.get('node_stack_top').split(',')[1])
   for c in fittings:
    v=np.asarray(c['mesh']['vertices'])
    assert np.isfinite(v).all() and abs(v[:,1]).max()<limit and 'collider' not in c,key
   if 'Docking' not in key:
    components={c['name']:c for c in mesh_model.root['children']}
    ports=np.array(components['RW_Inline_black_0']['mesh']['vertices'])[-320:].reshape(2,2,80,3).mean(2)
    square='Square' in key
    for color,pair in zip(('blue','yellow'),ports):
     line=components[('RWG_Frame_' if square else 'RWSS_Frame_')+color+'_0']['mesh']
     v=np.array(line['vertices'])
     # Each straight cable has 12 side quads. Derive its axis independently
     # from the long triangle edges and compare to both rubber sleeve centers.
     edges=np.array(line['submeshes'][0])[:,[0,1,2,0]]
     spans=v[np.unique(edges[abs(np.diff(v[edges,1],axis=1)).max(1)>1.5*limit])]
     tips=spans[spans[:,0]>.8*spans[:,0].max()]
     assert len(tips)>0,key
     for sign in (-1,1):
      end=tips[tips[:,1]*sign>0][:,[0,2]]
      axis=(end.max(0)+end.min(0))*.5
      assert np.max(abs(pair[:,[0,2]]-axis))<1e-5,(key,color,axis,pair)
     assert pair[0,1]<pair[1,1] and abs(pair[:,1]).max()<limit
     counts['inline cable entries']+=2
    for group in mesh_model.root['children']:
     if group['name'] not in ('ArmorPanels','ArmorPanelsGrey'):continue
     atlas=next(c['mesh'] for c in group['children'] if '_atlas_' in c['name'])
     shell=next(c['mesh'] for c in group['children'] if '_white_' in c['name'] or '_grey_' in c['name'])
     assert len(atlas['vertices'])*2//4==len(shell['vertices'])//(8 if 'Square' in key else 80),key
     counts['alternating finishes']+=1
   counts['hardware fits']+=1
 assert counts['hardware fits']==34 and counts['inline cable entries']==104,counts
 for key,p in ps.items():
  if 'Hub' not in key and not re.fullmatch(r'.*Support_(Medium|Long|XL)|RWR_(Square|Hex|Octo)\d+_(Short|Medium|Long|XL)',key):continue
  m=model(p)
  if 'Hub' in key:
   if 'Square' not in key:
    groups={g['name']:g for g in m.root['children']}
    panels=groups['RWSS_ArmorCollision']['children']
    assert len(panels)==(104 if key.endswith('_125') else 80)
    assert Counter(c['collider']['type'] for c in panels)==(Counter(mesh=104) if key.endswith('_125') else Counter(mesh=32,box=48))
    for color in ('ArmorPanels','ArmorPanelsGrey'):
     assert not any('collider' in c for c in groups[color]['children'])
    states={v.get('name'):g.get('RWSS_ArmorCollision') for mod in p.children for v in mod.children for g in v.children if g.header=='GAMEOBJECTS'}
    assert states==dict(Open='false',Armored='true',ArmoredGrey='true'),states
    counts['shared hub collider sets']+=1
   assert p.get('stackSymmetry')=='3',key
   side=[np.fromstring(nodes(p)['node_stack_'+face],sep=',') for face in ('right','front','left','back')]
   for a,b in zip(side,side[1:]+side[:1]):
    x,y,z,u,v,w,size=a
    assert x*x+z*z>0 and np.allclose([u,v,w],np.array([x,0,z])/math.hypot(x,z)),key
    assert np.allclose(b,[-z,y,x,-w,v,u,size]),key
   clamps=[c for c in m.root['children'] if c['name'].startswith('RW_Hardware_')]
   assert clamps and all(np.abs(c['mesh']['vertices']).max()<1.42 for c in clamps)
   counts['hub faces']+=6
  for group in m.root['children']:
   fittings=[c for c in group['children'] if c['name'].startswith('RW_Saddle_')]
   if group['name'] in ('RWSS_Standard','RWSS_TankPack','RWSS_XenonPack','RWG_Tank','RWG_Xenon','RWJ_Mixed'):
    assert fittings,key
    for c in fittings:
     v=np.array(c['mesh']['vertices'])*group['scale']
     assert np.isfinite(v).all() and 'collider' not in c
     assert abs(v[:,1]).max()<float(p.get('node_stack_top').split(',')[1])
    counts['tank variants']+=1
   else:assert not fittings
 assert counts['hub faces']==48 and counts['tank variants']==102,counts
 for key,p in ps.items():
  if not key.startswith('RWR_') and key not in ('RW_OctoSupport_Medium','RW_Octo375Support_Medium'):continue
  scale=float(p.get('rescaleFactor'));path=next(c.get('model') for c in p.children if c.header=='MODEL')
  if path not in cache:cache[path]=model(p)
  m=cache[path];objs=list(walk(m.root))
  if any(c.get('moduleID')=='SupportStorage' for c in p.children):
   steel=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='RWSS_ServiceCore_steel_0'))
   for lab in ['top','bottom']:
    y=float(p.get('node_stack_'+lab).split(',')[1]);core_scale=next(c['scale'][1] for _,c in objs if c['name']=='RWSS_ServiceCore');face=steel[np.abs(steel[:,1]*core_scale-y)<.0001]
    r=np.linalg.norm(face[:,[0,2]],axis=1)*scale
    target=.485*int(p.get('bulkheadProfiles')[-1])/2
    assert len(r)>=48 and abs(r.min()-target)<.0001,(key,lab,r.min(),target)
    counts['girder bore fits']+=1
  if 'Square' in key and 'SquareHub' not in key:
   half=float(p.get('node_stack_top').split(',')[1])
   scales=[float(p.get('node_stack_'+side).split(',')[-1])/2 for side in ('bottom','top')] if 'SquareReducer' in key else [1,1]
   for group in m.root['children']:
    for _,item in walk(group):
     if 'mesh' in item and any('_'+color+'_' in item['name'] for color in ('blue','yellow')):
      vertices=np.asarray(item['mesh']['vertices'])*group['scale']
      assert np.all(np.abs(vertices[:,[0,2]]).sum(axis=1)<1.13*np.interp(vertices[:,1],[-half,half],scales)),(key,item['name'])
   for color,radius in [('blue',1.006),('yellow',1.045)]:
    v=np.array(next(c for path,c in objs if c['name']=='RWG_Frame_'+color+'_0')['mesh']['vertices'])
    for sign in [-1,1]:
     ends=v[abs(v[:,1]-sign*half)<1e-5][:,[0,2]]
     targets=np.array([[radius,0],[0,radius],[-radius,0],[0,-radius]])*scales[int(sign>0)]
     distances=np.linalg.norm(ends[:,None]-targets,axis=2)
     assert distances.min(axis=1).max()<.010 and distances.min(axis=0).max()<1e-5,(key,color)
     counts['square wire interfaces']+=1
  if re.fullmatch(r'RWR_Square\d+_(Medium|Short|Long|XL)',key):
   mounts=[c for c in m.root['children'] if c['name'].startswith('SideMountCollider')]
   assert len(mounts)==4 and p.get('node_attach')==p.get('node_stack_side1')
   for i,coll in enumerate(mounts,1):
    vals=np.array(list(map(float,p.get('node_stack_side'+str(i)).split(','))))
    normal=vals[3:6]
    points=np.asarray(coll['collider']['mesh']['vertices'])*scale
    target=vals[:3]*scale
    assert np.allclose(points[:8].mean(axis=0),target)
    assert np.allclose((points[:8]-target)@normal,0)
    assert np.all((points[8:]-target)@normal < 0)
    assert np.isclose(np.linalg.norm(normal),1) and np.dot(normal,target)>0
    counts['square side mounts']+=1
  if key.startswith('RWR_SquareHub_'):
   stacks=[np.array(list(map(float,v.split(',')[:3]))) for k,v in nodes(p).items() if k.startswith('node_stack')]
   assert len(stacks)==6
   for color,radius in [('blue',1.006),('yellow',1.045)]:
    verts=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='SquareHubFrame_'+color+'_0'))
    for center in stacks:
     axis=np.argmax(abs(center))
     ends=verts[abs(verts[:,axis]-center[axis])<1e-5]
     for x in (-1,1):
      for y in (-1,1):
       offset=np.roll(np.array([0.,x,y]),axis)/np.sqrt(2)
       target=center+radius*offset
       assert np.linalg.norm(ends-target,axis=1).min()<1e-5,(key,color,target)
       if color=='blue':
        steel=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='SquareHubFrame_steel_0'))
        lip=steel[abs(steel[:,axis]-center[axis])<1e-5]
        assert np.max(abs(lip-center))<.89 and np.linalg.norm(lip-center-1.175*offset,axis=1).min()<.05,(key,center)
        counts['square hub corners']+=1
     counts['square hub cable interfaces']+=1
  if key.startswith('RWR_SquareRound_'):
   native=np.array(next(c['mesh']['vertices'] for _,c in objs if c['name']=='RWG_Frame_steel_0'))
   diameter=int(key.rsplit('_',1)[-1])/100
   for sign in [-1,1]:
    cap=native[abs(native[:,1]-sign*.405)<1e-5][:,[0,2]]*scale
    target=(diameter/2 if sign==1 else 1.175*scale)
    radii=np.linalg.norm(cap,axis=1)
    points=np.unique(np.round(cap[abs(radii-target)<1e-5],5),axis=0)
    assert len(points)==(64 if sign==1 else 4),(key,sign,len(points))
   assert {c.get('name') for c in p.children if c.header=='MODULE'}>={'ModulePartVariants','ModuleB9PartSwitch'}
   counts['round adapter fits']+=1
  if 'Reducer' in key:
   for _,c in objs:
    if 'mesh' not in c:continue
    mesh=c['mesh'];v=np.asarray(mesh['vertices']);tri=np.asarray(mesh['submeshes'][0]);assert np.isfinite(v).all() and tri.min()>=0 and tri.max()<len(v)<65535
    assert np.linalg.norm(np.cross(v[tri[:,1]]-v[tri[:,0]],v[tri[:,2]]-v[tri[:,0]]),axis=1).min()>1e-12,(key,c['name'])
   for side in ['top','bottom']:
    n=list(map(float,p.get('node_stack_'+side).split(',')));y=n[1];d=n[-1]/2
    if key.startswith('RWR_SquareReducer_'):
     steel=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='RWG_Frame_steel_0'))
     assert abs(np.max(abs(steel[:,1]))-abs(y))<1e-5
     core=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='Core_steel_0'))
     assert abs(np.linalg.norm(core[abs(core[:,1]-y)<1e-5][:,[0,2]],axis=1).min()-.485*d)<1e-5
     for col,track in [('blue',1.006),('yellow',1.045)]:
      v=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='RWG_Frame_'+col+'_0'))
      for x,z in [(1,0),(-1,0),(0,1),(0,-1)]:
       assert np.linalg.norm(v-[x*track*d,y,z*track*d],axis=1).min()<1e-5,(key,side,col)
       counts['square reducer terminals']+=1
     continue
    for col,track in [('blue',1.255),('yellow',1.281)]:
     v=np.asarray(next(c['mesh']['vertices'] for _,c in objs if c['name']=='RWG_Frame_'+col+'_0'));end=v[np.abs(v[:,1]-y)<1e-5];rad=np.linalg.norm(end[:,[0,2]],axis=1)
     assert np.sum(abs(rad-track*d)<.009*d)>60,(key,side,col)
    counts['reducer interfaces']+=1
 for p in ps.values():
  if p.get('name').startswith('RWSD_Docking_'):
   dock=next(c for c in p.children if c.get('name')=='ModuleDockingNode')
   size=int(p.get('name').split('_')[-1])//125
   assert math.isclose(float(dock.get('captureRange')),.06+.015*size) and float(dock.get('captureMinFwdDot'))==.99
   receiver=model(p)
   frame=[c for _,c in walk(receiver.root) if c['name'].startswith('SquareDockFrame_')]
   assert frame and max(np.max(np.array(c['mesh']['vertices'])[:,1]) for c in frame)<=.19001
   donor=ps[p.get('name').replace('RWSD_', 'RWR_' if p.get('name').endswith('500') else 'RWG_')]
   original=model(donor)
   for name in ('DockFace','DockControl'):
    a=next(c for _,c in walk(receiver.root) if c['name']==name)
    b=next(c for _,c in walk(original.root) if c['name']==name)
    assert np.allclose(np.array(a['position'])*float(p.get('rescaleFactor')),np.array(b['position'])*float(donor.get('rescaleFactor'))) and a['rotation']==b['rotation']
   counts['square docking face clearance']+=1
  if 'Docking_' in p.get('name'):
   assert sum(c.get('name')=='ModuleRWApproachBlink' for c in p.children)==1
   passage=next(c for c in p.children if c.get('name')=='ModuleRWServicePassage')
   assert (passage.get('dampSquareCapture')=='true') == p.get('name').startswith('RWSD_Docking_')
   avionics={m.get('name'):m for m in p.children if m.header=='MODULE'}
   assert p.get('CrewCapacity')=='0' and avionics['ModuleRWPortCommand'].get('minimumCrew')=='0'
   assert avionics['ModuleSAS'].get('SASServiceLevel')=='3' and avionics['ModuleDataTransmitter'].get('antennaType')=='INTERNAL'
   assert float(avionics['ModuleReactionWheel'].get('RollTorque'))>0
   counts['blink-equipped ports']+=1
 gas=parse((gd/'Compatibility/KerbalismProcessGases.cfg').read_text())
 mixes={};gas_parts=set()
 expected={k for k,part in ps.items() if any(m.get('moduleID') in ('SupportStorage','HubStorage') for m in part.children)}
 for n in gas.children:
  assert n.header.endswith(':NEEDS[Kerbalism,ProfileDefault,CommunityResourcePack,B9PartSwitch]')
  if n.header.startswith('B9_TANK_TYPE'):
   mixes[n.get('name')]=n
   continue
  key=n.header.split('[')[1].split(']')[0]
  assert key not in gas_parts and len(n.children)==len(n.children[0].children)==1
  gas_parts.add(key)
  subtype=n.children[0].children[0]
  switch=next(m for m in ps[key].children if m.get('moduleID') in ('SupportStorage','HubStorage'))
  xenon=next(c for c in switch.children if c.get('name')=='Xenon')
  assert subtype.get('name')=='RWSS_ProcessGases' and subtype.get('transform')==xenon.get('transform')
  tank=mixes[subtype.get('tankType')]
  rates={'CarbonDioxide':60,'Ammonia':35,'Hydrogen':700,'Nitrogen':180}
  assert len(tank.children)==4 and {r.get('name') for r in tank.children}==set(rates)
  xe=float(tanks[xenon.get('tankType')].children[0].get('unitsPerVolume'))
  for r in tank.children:
   assert r.get('percentFilled')=='100' and math.isclose(float(r.get('unitsPerVolume')),xe*rates[r.get('name')]/20)
 assert gas_parts==expected
 sleeve=load(gd/'Models/RWSS_PortSleeve.mu').root['children'][0]
 assert sleeve['name']=='RWSS_DockedPassage'
 verts=np.concatenate([np.asarray(c['mesh']['vertices']) for _,c in walk(sleeve) if 'mesh' in c])
 assert np.isclose(np.linalg.norm(verts[:,[0,2]],axis=1).min(),.485)
 for port in (p for p in ps.values() if 'Docking_' in p.get('name')):
  assert sum(c.get('name')=='ModuleRWServicePassage' for c in port.children)==1
  sleeve_model=next(c for c in port.children if c.header=='MODEL' and c.get('model').endswith('RWSS_PortSleeve'))
  factor=float(sleeve_model.get('scale').split(',')[1])
  for face,y in [('top',verts[:,1].max()),('bottom',verts[:,1].min())]:
   assert math.isclose(y*factor,float(port.get('node_stack_'+face).split(',')[1]),abs_tol=1e-6)
 print('Verified combined four-gas variants:',len(gas_parts),'and docking sleeves:',counts['blink-equipped ports'])
 assert counts['square hub cable interfaces']==48 and counts['round adapter fits']==4
 for stem,faces in [('RWR_SquareHub_',6),('RWR_SquareRound_',2)]:
  small=ps[stem+'125']
  assert small.get('bulkheadProfiles')=='size1' and float(small.get('rescaleFactor'))==.5
  stack=[v for k,v in nodes(small).items() if k.startswith('node_stack_')]
  assert len(stack)==faces and all(int(v.split(',')[-1])==1 for v in stack)
  assert float(small.get('mass'))==float(ps[stem+'250'].get('mass'))/8
 assert all(p.get('vesselType')=='Probe' and p.get('CrewCapacity')=='0'
            for p in ps.values() if any(m.get('name')=='ModuleRWPortCommand' for m in p.children))
 small_port=ps['RWSD_Docking_125']
 assert small_port.get('category')=='Coupling'
 assert next(m for m in small_port.children if m.get('name')=='ModuleDockingNode').get('nodeType')=='size1'
 charge=next(m for m in small_port.children if m.get('name')=='ElectricCharge')
 assert float(charge.get('amount'))==float(charge.get('maxAmount'))==25
 assert counts['square reducer terminals']==32
 assert counts['square docking face clearance']==4 and counts['blink-equipped ports']==8
 print('PASS: all legacy part IDs, attach nodes and B9 subtype names retained;',dict(counts))






