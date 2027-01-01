"""Offline checks for the actual staged RCS assets and optional patch gates."""
from pathlib import Path
import os,re,subprocess,tempfile,itertools
from collections import Counter
import numpy as np
from native_model import load,walk
from config_nodes import parse

def children(n,kind):
    return [x for x in n.children if x.header==kind]

def one(seq):
    seq=list(seq)
    assert len(seq)==1,seq
    return seq[0]

def controller_test(src):
    csc=Path(os.environ['windir'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'RcsTest.exe'
        subprocess.run([str(csc),'/nologo','/out:'+str(exe),str(src/'ModuleRWPortRCS.cs'),str(src/'Test.cs')],check=True)
        subprocess.run([str(exe)],check=True)

def check_ports(gd,parts,patches):
    src=gd.parents[1]/'PortRCS'
    for rel in ('Models/RWPortJetsRound.mu','Models/RWPortJetsSquare.mu','Plugins/RWPortRCS.dll','Compatibility/PortRCS.cfg'):
        f=gd/rel
        assert f.stat().st_size and f.read_bytes()==(src/'GameData'/gd.name/rel).read_bytes(),rel
    expected={k for k in parts if 'Docking_' in k}
    assert len(patches)==len(expected)==8
    for patch in patches:
        k=patch.header.split('[')[1].split(']')[0]
        expected.remove(k)
        assert patch.header==f'@PART[{k}]:HAS[!MODULE[ModuleRCS*]]:AFTER[RoosterWorksStationSupport]'
        p=parts[k]
        size=int(k.split('_')[-1])
        square=k.startswith('RWSD_')
        fuel,power={125:(5,.15),250:(10,.30),375:(20,.4875),500:(30,.75)}[size]
        modules=children(p,'MODULE')
        assert not any(m.get('name').startswith('ModuleRCS') or m.get('name')=='ModuleRWPortRCS' for m in modules)
        assert one(m for m in modules if m.get('name')=='ModuleDockingNode').get('referenceAttachNode')=='top'
        assert Counter(m.get('name') for m in children(patch,'MODULE'))==Counter(ModuleRCSFX=1,ModuleRWPortRCS=1)
        rcs=one(m for m in patch.children if m.get('name')=='ModuleRCSFX')
        res=one(children(patch,'RESOURCE'))
        assert res.get('name')==rcs.get('resourceName')=='MonoPropellant'
        assert not any(r.get('name')=='MonoPropellant' for r in children(p,'RESOURCE'))
        assert float(res.get('amount'))==float(res.get('maxAmount'))==fuel
        assert float(rcs.get('thrusterPower'))==power and rcs.get('resourceFlowMode')=='STAGE_PRIORITY_FLOW'
        fx=one(children(one(children(one(children(patch,'EFFECTS')),rcs.get('runningEffectName'))),'MODEL_MULTI_PARTICLE'))
        assert fx.get('transformName')==rcs.get('thrusterTransformName')=='RWPortJet'
        assert fx.get('modelName')=='Squad/FX/Monoprop_small'
        model=one(children(patch,'MODEL'))
        stem='RWPortJets'+('Square' if square else 'Round')
        assert model.get('model')==gd.name+'/Models/'+stem
        scale=np.fromstring(model.get('scale'),sep=',')
        assert len(scale)==3 and np.allclose(scale,1 if square else min(1.5,size/250))
        lo,hi=[float(p.get('node_stack_'+n).split(',')[1]) for n in ('bottom','top')]
        axes=[]; tips=[]
        for _,c in walk(load(gd/'Models'/(stem+'.mu')).root):
            if 'mesh' in c:
                y=np.asarray(c['mesh']['vertices'])[:,1]*scale[1]
                assert lo<y.min() and y.max()<hi,k
            if c['name']!='RWPortJet':continue
            q=np.array(c['rotation']);up=np.array([0.,1.,0.])
            assert np.isclose(np.linalg.norm(q),1)
            axis=up+2*np.cross(q[:3],np.cross(q[:3],up)+q[3]*up)
            tip=np.array(c['position'])
            assert axis@tip>.12 and lo<tip[1]*scale[1]<hi
            tips.append(tip)
            axes.append(np.r_[axis,np.cross(tip,axis)])
        assert len(axes)==20 and np.linalg.matrix_rank(axes,tol=.001)==6 and np.allclose(np.sum(axes,0),0,atol=1e-5),k
        # Pure translation in the port mounting frame. Only jets facing the
        # requested direction contribute, with no torque about the port center.
        vectors=np.array(axes)
        lateral=np.array([1.,0.,1.])/np.sqrt(2) if square else np.array([1.,0.,0.])
        for direction in (up,lateral,np.cross(up,lateral)):
            for sign in (-1,1):
                request=sign*direction
                duty=np.clip(vectors[:,:3]@request,0,1)
                duty[duty<1e-5]=0
                active=4 if abs(request[1])>.99 else 3
                assert np.count_nonzero(duty)==active,k
                assert np.allclose(duty@vectors,np.r_[active*request,0,0,0],atol=1e-5),k
        if square:
            tips=np.array(tips)
            for name,g in parts.items():
                if not name.startswith('RWR_Square'+str(size)+'_'):continue
                for i in range(1,5):
                    normal=np.fromstring(g.get('node_stack_side'+str(i)),sep=',')[3:6]
                    pod=tips[tips@normal>.95]
                    assert len(pod)==5 and np.linalg.norm(np.cross(pod.mean(0),normal))<1e-6,name
    assert not expected
    controller_test(src)
    print('RCS passed on 8 ports, 160 jet transforms, face clearance, thrust and torque balance, square mount alignment')

def check(gd,parts):
    files={f.stem:parse(f.read_text(encoding='utf-8-sig')).children for f in (gd/'Compatibility').glob('*.cfg')}
    assert all(files.values()) and 'GirderFissionNearFuture' not in files
    check_ports(gd,parts,files['PortRCS'])
    core={'RoosterWorksStationSupport','B9PartSwitch'}
    heat={'CommunityResourcePack','SystemHeat'}
    life={'CommunityResourcePack','Kerbalism','ProfileDefault'}
    optional=heat|life|{'VABOrganizer','KRnD','RWSSKerbalismRadiatorCompanion','RoosterWorksStationModules'}
    stock={'ElectricCharge','LiquidFuel','Oxidizer','MonoPropellant','XenonGas'}
    def flatten(n):
        yield n
        for c in n.children:yield from flatten(c)
    def needs(n):
        return {v for clause in re.findall(r':NEEDS\[([^\]]+)\]',n.header) for v in clause.split(',')}
    base_tanks={c.get('tankType') for p in parts.values() for c in flatten(p) if c.get('tankType')}
    rows=[]
    for file,nodes in files.items():
        for n in nodes:
            gate=needs(n)
            assert gate<=core|optional,(file,gate)
            if file.startswith('Kerbalism') or file=='RoadmapKerbalism':assert gate-core==life and 'B9PartSwitch' in gate
            if file=='GirderFission':assert gate-core==heat and 'B9PartSwitch' in gate
            if file=='TrussCategories':assert gate=={'VABOrganizer'}
            if 'KRnD' in file:assert gate=={'KRnD'}
            if file=='RadiatorCompatibility':assert gate=={'RWSSKerbalismRadiatorCompanion'}
            if file=='RemoveExtraExteriorFinish':assert ':AFTER[RoosterWorksStationModules]' in n.header
            for c in flatten(n):
                if c.header=='MODEL':
                    assert c.get('model').startswith(gd.name+'/Models/') and (gd.parent/(c.get('model')+'.mu')).is_file()
                if c.header=='RESOURCE' and c.get('name') not in stock:assert 'CommunityResourcePack' in gate
                if c.header.startswith('MODULE') and (c.get('name')=='SystemHeatRadiatorKerbalism' or any(i.get('name')=='SystemHeatRadiatorKerbalism' for i in children(c,'IDENTIFIER'))):assert needs(c)=={'RWSSKerbalismRadiatorCompanion'}
            rows.append((gate,n.header.startswith('B9_TANK_TYPE') and n.get('name'),
                         [c.get('tankType') for c in flatten(n) if c.get('tankType')],
                         [c.get('name') for c in flatten(n) if c.header=='SUBTYPE']))
    for flags in itertools.product((False,True),repeat=4):
        enabled=core|{m for m,b in zip(sorted(life|heat),flags) if b}
        tanks=set();used=base_tanks.copy();subs=Counter()
        for gate,tank,refs,names in rows:
            if not gate<=enabled:continue
            if tank:
                assert tank not in tanks,tank
                tanks.add(tank)
            used.update(refs);subs.update(names)
        assert not used-tanks,(enabled,used-tanks)
        assert subs['RWSS_Fission']==(25 if heat<=enabled else 0)
        assert subs['RWSS_ProcessGases']==(34 if life<=enabled else 0)
        assert subs['RWSS_KerbalismLifeSupport']==(26 if life<=enabled else 0)
    print('Optional dependency gates and tank references passed for 16 resource, reactor and life support combinations')

