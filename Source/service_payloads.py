"""Visual docking sleeves and the optional Kerbalism four-gas interior."""
from copy import deepcopy
from config_nodes import Node,parse,dump
from native_model import load
from native_derivatives import write
from support_art import Batch,node,lathe,emit

def port_avionics(p):
    def powered(name, rate, settings):
        resource = Node('RESOURCE', [('name','ElectricCharge'), ('rate',rate)])
        return Node('MODULE', [('name',name)] + settings, [resource])

    size = int(p.get('bulkheadProfiles').removeprefix('size'))
    torque = format(0.5 * size, 'g')
    p.set('CrewCapacity', '0')
    p.set('vesselType', 'Probe')
    p.children.extend([
        powered('ModuleRWPortCommand', '0.025', [('minimumCrew','0')]),
        Node('MODULE', [('name','ModuleSAS'), ('SASServiceLevel','3')]),
        powered('ModuleReactionWheel', format(0.05 * size, 'g'),
                [(axis+'Torque',torque) for axis in ('Pitch','Yaw','Roll')]),
        Node('MODULE', [('name','ModuleDataTransmitter'), ('antennaType','INTERNAL'),
             ('antennaPower','5000'), ('packetInterval','1'), ('packetSize','2'),
             ('packetResourceCost','12'), ('requiredResource','ElectricCharge')])
    ])

def service_ports(models,parts):
    model=load(models/'RW_OctoSupport_Medium.mu')
    model.name='RWSS_PortSleeve'
    model.root=node(model.name)
    sleeve=node('RWSS_DockedPassage')
    model.root['children'].append(sleeve)
    surfaces=Batch()
    # Closed annular walls. The inner bore matches the 2.5 m service core.
    lathe(surfaces['frame'],[(-.19,.485),(-.19,.565),(.19,.565),(.19,.485),(-.19,.485)],segments=64)
    for y in (-.18,-.11,-.055,0,.055,.11,.18):
        lathe(surfaces['steel'],[(y-.008,.563),(y-.005,.582),(y+.005,.582),(y+.008,.563)],segments=64)
    emit(model,sleeve,'ServiceBellows',surfaces)
    write(model,models/(model.name+'.mu'))
    for f in parts.glob('*Docking_*.cfg'):
        p=parse(f.read_text(encoding='utf-8-sig')).children[0]
        scale=float(p.get('node_stack_top').split(',')[1])/.19
        p.children.append(Node('MODEL',[('model','RoosterWorksStationSupport/Models/'+model.name),('scale',', '.join([format(scale,'.12g')]*3))]))
        passage = Node('MODULE',[('name','ModuleRWServicePassage')])
        if f.stem.startswith('RWSD_Docking_'):
            passage.set('dampSquareCapture','true')
        p.children.append(passage)
        port_avionics(p)
        f.write_text(dump(p),encoding='utf8')

def gas_storage(parts,compat):
    needs=':NEEDS[Kerbalism,ProfileDefault,CommunityResourcePack,B9PartSwitch]'
    definitions={}
    for f in compat.glob('*.cfg'):
        if f.name=='KerbalismProcessGases.cfg':continue
        for t in parse(f.read_text(encoding='utf-8-sig')).children:
            if t.header=='B9_TANK_TYPE':definitions[t.get('name')]=t
    profiles={};patches=[]
    for f in sorted(parts.glob('*.cfg')):
        p=parse(f.read_text(encoding='utf-8-sig')).children[0]
        switch=next((m for m in p.children if m.get('moduleID') in ('SupportStorage','HubStorage')),None)
        if switch is None:continue
        xenon=next(c for c in switch.children if c.get('name')=='Xenon')
        old=definitions[xenon.get('tankType')]
        name='RWSS_ProcessGas_'+old.get('name')
        if name not in profiles:
            density=float(next(r for r in old.children if r.get('name')=='XenonGas').get('unitsPerVolume'))
            tank=Node('B9_TANK_TYPE'+needs,[('name',name),('tankMass',old.get('tankMass')),('tankCost',old.get('tankCost'))])
            # Four equal-volume compartments. Kerbalism's reference stores 5 Xe units/L.
            for gas,units in [('CarbonDioxide',60),('Ammonia',35),('Hydrogen',700),('Nitrogen',180)]:
                tank.children.append(Node('RESOURCE',[('name',gas),('unitsPerVolume',format(density*units/20,'.12g')),('percentFilled','100')]))
            profiles[name]=tank
        sub=deepcopy(xenon)
        sub.set('name','RWSS_ProcessGases');sub.set('title','Kerbalism Process Gases');sub.set('tankType',name)
        sub.set('descriptionDetail','Four pressure compartments for carbon dioxide, ammonia, hydrogen and nitrogen.')
        edit=Node('@MODULE[ModuleB9PartSwitch]:HAS[#moduleID['+switch.get('moduleID')+']]');edit.children.append(sub)
        patch=Node('@PART['+p.get('name')+']'+needs);patch.children.append(edit);patches.append(patch)
    (compat/'KerbalismProcessGases.cfg').write_text('\n'.join(dump(n) for n in [*profiles.values(),*patches]),encoding='utf8')
