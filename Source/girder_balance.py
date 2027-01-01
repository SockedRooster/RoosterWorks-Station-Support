"""Balance straight trusses against the 2.5 m by 7.5 m NFC XL reference."""
from math import sin, tau, pi
from config_nodes import Node, dump, parse


def rebalance(parts, compat, read_config):
    # Relative polygon areas for equal corner-to-corner diameters. Square tanks
    # use the actual .76 horizontal scale of their octagonal payload donor.
    capacity_ratio = {'Octo': 1, 'Hex': 6*sin(tau/6)/(8*sin(tau/8)), 'Square': .76**2}
    types = {}
    existing = {}
    for path in compat.glob('BatterySwitch_*.cfg'):
        for tank in parse(path.read_text(encoding='utf-8-sig')).children:
            existing[tank.get('name')] = tank

    for path in sorted(parts.glob('*.cfg')):
        part = parse(read_config(path)).children[0]
        switch = next((m for m in part.children if m.get('moduleID') in ('SupportStorage','SupportInterior')), None)
        if switch is None:
            continue
        name = part.get('name')
        family = next(f for f in capacity_ratio if f in name)
        sides = {'Hex':6, 'Octo':8, 'Square':4}[family]
        width = 1.25*int(part.get('bulkheadProfiles')[-1])
        span = lambda end: float(part.get('node_stack_'+end).split(',')[1])
        length = (span('top')-span('bottom'))*float(part.get('rescaleFactor','1'))
        perimeter_ratio = sides*sin(pi/sides)/(8*sin(pi/8))
        frame = .45*(length/7.5)*(width/2.5)*perimeter_ratio
        capacity = 6000*(length/7.5)*(width/2.5)**2*capacity_ratio[family]
        part.set('mass',format(frame,'.9g'))
        skins = next(m for m in part.children if m.get('name')=='ModulePartVariants')
        for skin in skins.children:
            if skin.header=='VARIANT' and skin.get('name')!='Open':
                skin.set('mass',format(frame*.5,'.9g'))
        base = float(switch.get('baseVolume','1'))
        for subtype in switch.children:
            kind = subtype.get('name')
            if kind in ('Empty','ServiceCore'):
                subtype.set('addedMass',format(0 if kind=='Empty' else frame*.4,'.9g'))
            elif kind in ('Battery','Standard'):
                tank = existing[subtype.get('tankType')]
                per_unit = {'ElectricCharge':1/EC_PER_TONNE, 'MonoPropellant':.0004/1.5}
                hardware = sum(per_unit[r.get('name')]*float(r.get('unitsPerVolume')) for r in tank.children)
                subtype.set('addedMass',format(base*hardware,'.9g'))
            elif kind in ('LFO','LF','Ox','Mono','Xenon'):
                # Keep shared legacy tank definitions intact for hubs. B9 multiplies
                # these densities and tank dry masses by this switch's baseVolume.
                resources, dry = {
                    'LFO':([('LiquidFuel',.45),('Oxidizer',.55)],.000625),
                    'LF':([('LiquidFuel',1)],.000625),
                    'Ox':([('Oxidizer',1)],.000625),
                    'Mono':([('MonoPropellant',1.5)],.0004),
                    'Xenon':([('XenonGas',15.75)],.00123046875),
                }[kind]
                density = round(capacity/base,7)
                key = (subtype.get('tankType'),density)
                if key not in types:
                    ident = 'RWSS_Girder_'+kind+'_'+format(density,'.7f').rstrip('0').rstrip('.').replace('.','p')
                    tank = Node('B9_TANK_TYPE',[('name',ident),('tankMass',format(dry*density,'.10g')),('tankCost','0')])
                    for resource,ratio in resources:
                        tank.children.append(Node('RESOURCE',[('name',resource),('unitsPerVolume',format(ratio*density,'.10g'))]))
                    types[key] = tank
                subtype.set('tankType',types[key].get('name'))
                subtype.set('addedMass','0')
        path.write_text(dump(part),encoding='utf8')
    unique = {t.get('name'):t for t in types.values()}
    (compat/'GirderTankTypes.cfg').write_text('\n'.join(dump(t) for t in unique.values()),encoding='utf8')
    # Life support already charges for its own hardware through tankMass.
    for filename in ('KerbalismLifeSupport.cfg','RoadmapKerbalism.cfg'):
        path = compat/filename
        root = parse(path.read_text(encoding='utf-8-sig'))
        for patch in root.children:
            for mod in patch.children:
                for sub in mod.children:
                    if sub.get('name')=='RWSS_KerbalismLifeSupport':
                        sub.set('addedMass','0')
        path.write_text(dump(root),encoding='utf8')

# Structural baseline from the installed NFC 7.5 m Octo. Prices below exclude
# consumables. Battery hardware uses the stock Z-1k mass and funds per EC.
FRAME_RATE = 800 / .45
EC_PER_TONNE = 20000

def balance_hardware(parts, compat, read_config):
    tanks = {}
    for pattern in ('BatterySwitch_*.cfg', 'GirderTankTypes.cfg'):
        for path in compat.glob(pattern):
            for tank in parse(read_config(path)).children:
                tanks[tank.get('name')] = tank
    for path in sorted(parts.glob('*.cfg')):
        p = parse(read_config(path)).children[0]
        if p.get('category') != 'Structural':
            continue
        switch = next(m for m in p.children if m.get('moduleID') in
                      ('HubStorage','AdapterInterior','SupportStorage'))
        name = p.get('name')
        frame = float(p.get('mass'))
        factor = 1
        # Retain mixed-diameter reducer spans and small hardware. Use the
        # 2.5 m joint as the load-bearing area reference for larger fittings.
        if 'Hub_' in name or 'SquareRound_' in name:
            ratio = int(name.rsplit('_', 1)[1])/250
            reference = 1.3 if 'Hub_' in name else .374
            target = reference * ratio**(2 if ratio > 1 else 3)
            factor = target / frame
            frame = target
            p.set('mass',format(frame,'.10g'))
        price = round(frame * FRAME_RATE)
        p.set('cost',price)
        p.set('entryCost',price*3)
        skins = next(m for m in p.children if m.get('name')=='ModulePartVariants')
        for skin in skins.children:
            if skin.header!='VARIANT' or skin.get('name')=='Open':
                continue
            mass = frame * (.5 if switch.get('moduleID')=='SupportStorage' else .25)
            skin.set('mass',format(mass,'.10g'))
            skin.set('cost',round(mass * FRAME_RATE))
        for sub in switch.children:
            if sub.header!='SUBTYPE':
                continue
            kind = sub.get('name')
            if kind=='Empty':
                sub.set('addedCost',0)
                continue
            if kind=='ServiceCore':
                mass = float(sub.get('addedMass'))*factor
                sub.set('addedMass',format(mass,'.10g'))
                sub.set('addedCost',round(mass*FRAME_RATE))
                continue
            volume = float(switch.get('baseVolume'))
            tank = tanks[sub.get('tankType')]
            units = {r.get('name'):volume*float(r.get('unitsPerVolume')) for r in tank.children}
            if kind in ('Battery','Standard'):
                ec = units['ElectricCharge']
                mono = units.get('MonoPropellant',0)
                mass = ec/EC_PER_TONNE + mono*.0004/1.5
                sub.set('addedMass',format(mass,'.12g'))
                sub.set('addedCost',round(.88*ec + .30*mono))
            else:
                # Price dry tank hardware, retaining the existing fuel capacities.
                mass = float(sub.get('addedMass',0)) + volume*float(tank.get('tankMass',0))
                sub.set('addedCost',round(mass*720))
        path.write_text(dump(p),encoding='utf8')
