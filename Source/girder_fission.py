"""Optional SystemHeat fission payloads for straight station-support girders."""
from pathlib import Path
import math
import numpy as np
from config_nodes import Node, parse, dump
from native_model import load
from native_derivatives import write
from support_art import Batch, node, emit, lathe, tube, beam, plate, bolt, vessel

# Installed Near Future Electrical compact reactor sizes and game balance values.
# diameter, axial envelope, EC/s, heat kW, fuel units, burn/s, dry t, funds, loop K
TIERS=[
 (.625,1.367,60,210,10,4.35e-8,.166,85300,750),
 (1.25,2.468,200,700,30,1.30e-7,.549,164630,750),
 (1.875,3.733,625,1875,90,3.91e-7,1.678,260280,850),
 (2.5,3.456,2000,6000,280,1.22e-6,5,449200,850),
 (2.5,4.981,3000,8000,400,1.52e-6,7.143,515600,1000),
]
from reactor_skin import add_skin,write_skin
from reactor_hardware import swept_pipe,detail_reactor,receiver,exchanger,motor_detail,X,Z
UP=np.array([0.,1.,0.])
def cfg(header, **fields):
    return Node(header,[(key,str(value)) for key,value in fields.items()])

def model_asset(models, name, face, length, tier, sides, self_cooled):
    model=load(models/'RW_OctoSupport_Medium.mu')
    add_skin(model)
    model.name=name
    model.root=node(name)
    payload=node('RWSS_FissionPlant')
    model.root['children'].append(payload)
    diameter,height=tier[:2]
    r=diameter/2
    bottom=-length*.42
    def section(label,batch):
        group=node(label)
        payload['children'].append(group)
        emit(model,group,label,batch)
    reactor=Batch()
    # Shield drums, bolted flanges, and the ribbed generator housing.
    profile=[(0,.28),(.04,.76),(.13,.92),(.17,1),(.24,1),(.28,.83),
             (.62,.83),(.67,1),(.76,.97),(.81,.68),(.93,.57),(.98,.43),(1,.22)]
    lathe(reactor['grey'],[(bottom+t*height,k*r) for t,k in profile],segments=48)
    for y,k in [(bottom,.28),(bottom+height,.22)]:
        tube(reactor['steel'],UP*(y-.008*r),UP*(y+.008*r),k*r,48)
    for t,k in [(.18,1),(.25,.97),(.63,.89),(.69,1),(.84,.66),(.89,.63)]:
        y=bottom+t*height
        lathe(reactor['steel'],[(y-.014*r,k*r),(y-.009*r,(k+.04)*r),
                                (y+.016*r,(k+.04)*r),(y+.018*r,k*r)],segments=48)
    for a in np.arange(12)*math.tau/12:
        axis=np.array([math.cos(a),0,math.sin(a)])
        tube(reactor['bronze'],axis*.89*r+UP*(bottom+.25*height),
             axis*.89*r+UP*(bottom+.66*height),.023*r,12)
    detail_reactor(reactor,r,bottom,height)
    section('ReactorGenerator',reactor)
    mount=Batch()
    for sign in (-1,1):
        # Attach to the end frame's vertices, using the corner-first square layout.
        y=sign*(length/2-.055*face)
        origin=UP*(bottom+.12*height if sign<0 else length*.31)
        for i in range(sides):
            angle=math.pi/2+i*math.tau/sides
            direction=np.array([math.sin(angle),0,math.cos(angle)])
            end=direction*face/math.cos(math.pi/sides)+UP*y
            beam(mount['frame'],origin+direction*.24*face,end,.055*face)
    for sign in (-1,1):
        for z in (-.38,.38):
            beam(mount['frame'],np.array([0,.31*length,0]),np.array([sign*.51*face,.31*length,z*face]),.05*face)
    section('PlantMounts',mount)
    pumps=Batch();lines=Batch()
    tanks=Batch();exchangers=Batch()
    for sign in (-1,1):
        # Separate feed and return trains, connected from the casing to each pump,
        # reservoir and fin stack and back to the casing.
        x=sign*.51*face
        # Keep the wider banks clear of the reactor shoulder in the shortest bays.
        top=.433*length
        bank_height=min(.36*length,top-(bottom+.81*height))
        cy=top-bank_height/2
        reservoir=np.array([x,cy,-.38*face])
        block=np.array([x,cy-.025*length,.38*face])
        receiver(tanks,reservoir,1.42*face,bank_height)
        exchanger(exchangers,block,1.38*face,bank_height)
        # Keep the complete motor below the plate pack, including its nuts.
        motor_y=min(.035*length,block[1]-.505*bank_height-.20*face)
        motor=np.array([sign*.73*face,motor_y,.025*face])
        tube(pumps['grey'],motor-.12*face*UP,motor+.12*face*UP,.145*face,24)
        for t in (-.10,-.045,.01,.065,.11):
            tube(pumps['steel'],motor+t*face*UP,motor+(t+.012)*face*UP,.158*face,20)
        motor_detail(pumps,motor,face)
        def pipe(points,mat):
            swept_pipe(lines[mat],points,.032*face)
            for a,b in ((points[0],points[1]),(points[-1],points[-2])):
                delta=b-a
                tube(lines['frame'],a,a+delta*min(.18,.05*face/np.linalg.norm(delta)),.041*face,12)
        # Enter the pump from the rear. Allow room to form both bends
        # even when its inlet is level with the generator takeoff.
        inlet_y=min(bottom+.43*height,motor_y-.20*face)
        pipe([np.array([sign*.56*r,inlet_y,-.20*face]),
              np.array([motor[0],inlet_y,-.20*face]),
              np.array([motor[0],motor_y,-.20*face]),motor], 'bronze')
        pipe([motor,reservoir-UP*.5*bank_height], 'steel')
        pipe([reservoir+UP*.5*bank_height,np.array([x,.47*length,-.38*face]),
              np.array([x,.47*length,.38*face]),block+UP*.5*bank_height], 'bronze')
        pipe([block-UP*.5*bank_height,np.array([x,-.10*length,.38*face]),
              np.array([sign*.46*r,-.10*length,.28*face]),
              np.array([sign*.46*r,bottom+.48*height,0])], 'steel')
    for label,batch in [('CoolantReservoirs',tanks),('HeatExchangers',exchangers),
                        ('PumpMotors',pumps),('CoolantPlumbing',lines)]:
        section(label,batch)
    if self_cooled:
        fins=Batch()
        for sign in (-1,1):
            base=np.array([0.,.12*length,sign*.84*face])
            plate(fins,base,X,UP,.62*face,.54*length,.035*face,'black')
            for x in np.linspace(-.27,.27,11):
                mid=base+X*x*face+Z*sign*.06*face
                beam(fins['grey'],mid-UP*.25*length,mid+UP*.25*length,.018*face,.12*face,Z)
            for y in (-.24,.24):
                mid=base+UP*y*length
                swept_pipe(fins['bronze'],[mid-X*.30*face,mid+X*.30*face,
                           np.array([.51*face,mid[1],sign*.38*face])],.025*face)
        section('IntegralRadiators',fins)
    write(model,models/(name+'.mu'))

def modifier(name,enabled,module_id=None):
    mod=cfg('MODULE',moduleActive=str(enabled).lower())
    mod.children.append(cfg('IDENTIFIER',name=name))
    if module_id: mod.children[0].set('moduleID',module_id)
    return mod

def build_reactors(parts,models,compat):
    write_skin(models)
    required=':NEEDS[CommunityResourcePack,SystemHeat,B9PartSwitch]'
    tankdefs=[];patches=[];gates=[]
    for path in sorted(parts.glob('*.cfg')):
        if not path.stem.endswith(('_Medium','_Long','_XL')):continue
        part=parse(path.read_text(encoding='utf-8-sig')).children[0]
        storage=next((c for c in part.children if c.get('moduleID')=='SupportStorage'),None)
        if storage is None:continue
        key=part.get('name')
        size=int(part.get('bulkheadProfiles')[-1])*1.25
        scale=float(part.get('rescaleFactor'))
        length=2*float(part.get('node_stack_top').split(',')[1])*scale
        sides=4 if 'Square' in key else 6 if 'Hex' in key else 8
        face=size*.47*math.cos(math.pi/sides)
        tiers=TIERS
        if key in ("RWR_Octo125_Medium","RWR_Square125_Medium"):
            compact=TIERS[0]
            tiers=[(compact[0],min(compact[1],.84*length),*compact[2:])]
        tier=max((t for t in tiers if t[0]<=1.54*face and t[1]<=.84*length),key=lambda t:t[2])
        diameter,height,ec,heat,fuel,burn,mass,cost,temp=tier
        asset='RWSS_Plant_'+key
        self_cooled=size==1.25
        heat*=.75
        model_asset(models,asset,face,length,tier,sides,self_cooled)
        volume=float(storage.get('baseVolume'))
        tankname='RWSS_Fission_'+key
        tank=cfg('B9_TANK_TYPE'+required,name=tankname,tankMass=0,tankCost=0)
        for resource,amount,filled in [('ElectricCharge',ec,100),('EnrichedUranium',fuel,100),('DepletedFuel',fuel,0)]:
            tank.children.append(cfg('RESOURCE',name=resource,unitsPerVolume=format(amount/volume,'.12g'),percentFilled=filled))
        tankdefs.append(tank)
        patch=cfg('@PART['+key+']'+required)
        patch.children.append(cfg('MODEL',model='RoosterWorksStationSupport/Models/'+asset,scale=', '.join([format(1/scale,'.12g')]*3)))
        loop=cfg('MODULE',name='ModuleSystemHeat',moduleID='rwssReactor',volume=format(max(.1,mass),'.6g'),iconName='Icon_Nuclear')
        reactor=cfg('MODULE',name='ModuleSystemHeatFissionReactor',moduleID='rwssReactor',systemHeatModuleID='rwssReactor',
                    FuelName='EnrichedUranium',NominalTemperature=temp,CriticalTemperature=1300,CoreDamageRate=.008,
                    RepairAmountPerKit=25,CurrentPowerPercent=100,MinimumThrottle=10,ThrottleIncreaseRate=5)
        for label,value in [('HeatGeneration',heat),('ElectricalGeneration',ec)]:
            reactor.children.append(Node(label,[('key','0 0'),('key',f'100 {value}')]))
        for kind,res in [('INPUT_RESOURCE','EnrichedUranium'),('OUTPUT_RESOURCE','DepletedFuel')]:
            stream=cfg(kind,ResourceName=res,Ratio=burn,FlowMode='NO_FLOW')
            if kind=='OUTPUT_RESOURCE':stream.set('DumpExcess','false')
            reactor.children.append(stream)
        patch.children.extend([loop,reactor])
        target='@MODULE[ModuleB9PartSwitch]:HAS[#moduleID[SupportStorage]]'
        switch=cfg(target)
        subtype=cfg('SUBTYPE',name='RWSS_Fission',title=f'Fission Power ({ec} EC/s)',transform='RWSS_FissionPlant',
                    tankType=tankname,addedMass=round(mass*1.20,5),addedCost=cost,primaryColor='#706956',secondaryColor='#B58955',
                    descriptionDetail=f'Heat rejection at rated output: {heat} kW. Connect radiators to the reactor heat loop.')
        if self_cooled:subtype.set('descriptionDetail',f'Integral passive radiators reject {heat*1.2:g} kW at {temp+50} K. Full reactor heat load: {heat:g} kW.')
        for module in (loop,reactor):
            subtype.children.append(modifier(module.get('name'),True,'rwssReactor' if self_cooled and module is loop else None))
        switch.children.append(subtype);patch.children.append(switch);patches.append(patch)
        # Run after optional payloads (including Kerbalism) have been added.
        final=cfg('@PART['+key+']'+required+':FINAL')
        others=cfg('@SUBTYPE:HAS[~name[RWSS_Fission]],*')
        for module in (loop,reactor):
            others.children.append(modifier(module.get('name'),False,'rwssReactor' if self_cooled and module is loop else None))
        edit=cfg(target);edit.children.append(others)
        if self_cooled:
            # Add in the last pass so older radiator bridge patches cannot replace
            # this integral, fuel-variant-only sink with a standalone controller.
            sink=cfg('MODULE',name='ModuleSystemHeat',moduleID='rwssFinBank',iconName='Icon_Radiator',volume=0.25,ignoreTemperature='true')
            final.children.append(sink)
            radiator=cfg('MODULE',name='ModuleSystemHeatRadiator',moduleID='rwssIntegralRadiator',
                         systemHeatModuleID='rwssFinBank',IsCooling='true',affectedByAtmosphere='false',affectedByAcceleration='false',
                         maxEnergyTransfer=heat*1.2,convectiveArea=0)
            radiator.children.append(Node('temperatureCurve',[('key', value) for value in ('0 0', '600 0', '650 10', f'{temp} {heat:g}', f'{temp+50} {heat*1.2:g}')]))
            final.children.append(radiator)
            others.children.append(modifier('ModuleSystemHeatRadiator',False))
            on=cfg('@SUBTYPE[RWSS_Fission]')
            on.children.append(modifier('ModuleSystemHeatRadiator',True))
            # The delegating Kerbalism implementation uses this companion for
            # packed-vessel accounting. The older implementation is itself a radiator.
            bridge='SystemHeatRadiatorKerbalism'
            condition=':NEEDS[RWSSKerbalismRadiatorCompanion]'
            wrapper=cfg('MODULE'+condition,name=bridge,radiatorModuleName='ModuleSystemHeatRadiator',
                        radiatorModuleID='rwssIntegralRadiator',systemHeatRadiatorModuleID='rwssIntegralRadiator')
            from copy import deepcopy
            wrapper.children.append(deepcopy(radiator.children[0]))
            final.children.append(wrapper)
            final.children.append(cfg('MODULE',name='RWSSIntegralRadiatorReadout'))
            on.children.append(modifier('ModuleSystemHeat',True,'rwssFinBank'))
            others.children.append(modifier('ModuleSystemHeat',False,'rwssFinBank'))
            for group,enabled in [(others,False),(on,True)]:
                toggle=modifier(bridge,enabled)
                toggle.header+=condition
                group.children.append(toggle)
            edit.children.append(on)
        final.children.append(edit);gates.append(final)
    (compat/'GirderFission.cfg').write_text('\n'.join(dump(n) for n in tankdefs+patches+gates),encoding='utf8')
    # Remove obsolete test.11 override from reused build directories.
    (compat/'GirderFissionNearFuture.cfg').unlink(missing_ok=True)
