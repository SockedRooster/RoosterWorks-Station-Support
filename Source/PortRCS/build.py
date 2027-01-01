from pathlib import Path
from types import SimpleNamespace
import sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'Shared-Materials'))
from clean_ends import Batch, load, node, np, tube, unit, walk, write
from hardware import beam
out = here / 'GameData/RoosterWorksStationSupport'
for folder in ('Models','Compatibility'):
    (out/folder).mkdir(exist_ok=True, parents=True)

up = np.array([0.,1.,0.])
def build(style, foot):
    name = 'RWPortJets'+style
    root = node(name)
    model = SimpleNamespace(root=root,name=name,textures=[],materials=[])
    batch = Batch()
    black,steel,gold = [batch['rwss_'+key] for key in ('black','steel','bronze')]
    for radial in np.array([[1.,0,0],[0.,0,1],[-1.,0,0],[0.,0,-1]]):
        if style == 'Square':
            radial = unit(radial + np.cross(up,radial))
        side = np.cross(up,radial)
        center = radial*(.989 if style == "Square" else 1.365)
        if style == "Square":
            beam(black,foot*radial,.895*radial,.232,.196,up)
            beam(steel,.887*radial,.912*radial,.205,.172,up)
            beam(black,.908*radial,.93*radial,.17,.15,up)
        else:
            beam(black,foot*radial,center,.216,.19,up)
        beam(steel,center-.085*radial,center+.08*radial,.181,.158,up)
        for axis,length in ((radial,.08),(side,.091),(-side,.091),(up,.079),(-up,.079)):
            base = center + axis*length
            tube(black,base-.008*axis,base+.019*axis,.056,16)
            tube(gold,base+.018*axis,base+.03*axis,.044,16)
            tube(steel,base+.029*axis,base+.059*axis,.052,16)
            tip = base+.061*axis
            tube(black,tip-.003*axis,tip,.043,16)
            marker = node('RWPortJet')
            q = np.r_[np.cross(up,axis),1+up@axis]
            marker.update(position=tuple(tip),rotation=tuple(unit(q)) if q.any() else (1,0,0,0))
            root['children'].append(marker)
    for idx,(key,g) in enumerate(batch.meshes.items()):
        model.textures.append(dict(name=key,type=0))
        model.materials.append(dict(name='RWJet_'+key,shader='KSP/Diffuse',properties={'_Color':(1.,1.,1.,1.),'_MainTex':dict(index=idx,scale=(1.,1.),offset=(0.,0.))}))
        child=node('RWJets_'+key)
        child.update(materials=[idx],shadows=(1,1),mesh=dict(vertices=g.vertices,normals=g.normals,uvs=g.uvs,submeshes=[g.triangles]))
        root['children'].append(child)
    file = out/'Models'/(name+'.mu')
    write(model,file)
    axes=[]
    for _,c in walk(load(file).root):
        if 'mesh' in c:
            assert abs(np.array(c['mesh']['vertices'])[:,1]).max()<.19
        if c['name']=='RWPortJet':
            q=np.array(c['rotation'])
            axis=up+2*np.cross(q[:3],np.cross(q[:3],up)+q[3]*up)
            assert axis@c['position']>.12
            axes.append(np.r_[axis,np.cross(c['position'],axis)])
    assert len(axes)==20 and np.linalg.matrix_rank(axes,tol=.001)==6 and np.allclose(np.sum(axes,0),0,atol=1e-5)
    if style=='Square':
        import re
        points=np.array([c['position'] for c in model.root['children'] if c['name']=='RWPortJet'])
        for f in (here.parent/'GameData/RoosterWorksStationSupport/Parts').glob('RWR_Square*_*.cfg'):
            if not re.match(r'RWR_Square[0-9]+_', f.name): continue
            mounts=re.findall(r'node_stack_side[1-4] = (.*)',f.read_text())
            assert len(mounts)==4
            for line in mounts:
                nodepos=np.array([float(x) for x in line.split(',')[:3]])
                center=points[points@unit(nodepos)>.95].mean(axis=0)
                assert np.linalg.norm(np.cross(center,nodepos))<1e-6
                assert abs(np.linalg.norm(nodepos)-.895)<.001
    print(style,'20 balanced jets, 6 axes, face clearance OK')

build('Round',1.09)
build('Square',.795)
patches=[]
for size,fuel,power in [(125,5,.15),(250,10,.30),(375,20,.4875),(500,30,.75)]:
    for style in ('Round','Square'):
        prefix = 'RWSD' if style=='Square' else ('RWR' if size==500 else 'RWG')
        scale = 1 if style=='Square' else min(size/250,1.5)
        patches.append(f"""@PART[{prefix}_Docking_{size}]:HAS[!MODULE[ModuleRCS*]]:AFTER[RoosterWorksStationSupport]
{{
    MODEL
    {{
        model = RoosterWorksStationSupport/Models/RWPortJets{style}
        scale = {scale}, {scale}, {scale}
    }}
    RESOURCE
    {{
        name = MonoPropellant
        amount = {fuel}
        maxAmount = {fuel}
    }}
    EFFECTS
    {{
        rwPortFiring
        {{
            MODEL_MULTI_PARTICLE
            {{
                modelName = Squad/FX/Monoprop_small
                transformName = RWPortJet
                emission = 0 0
                emission = 1 1
                speed = 0 0.8
                speed = 1 1
                localRotation = -90, 0, 0
            }}
        }}
    }}
    MODULE
    {{
        name = ModuleRCSFX
        stagingEnabled = False
        thrusterTransformName = RWPortJet
        thrusterPower = {power}
        resourceName = MonoPropellant
        resourceFlowMode = STAGE_PRIORITY_FLOW
        runningEffectName = rwPortFiring
        atmosphereCurve
        {{
            key = 0 240
            key = 1 100
            key = 4 0.001
        }}
    }}
    MODULE
    {{
        name = ModuleRWPortRCS
    }}
}}
""")
(out/'Compatibility/PortRCS.cfg').write_text('\n'.join(patches))

