"""Square hub frame and receiver hardware, in native 2.5 m part coordinates."""
from itertools import combinations, product
import numpy as np
from support_art import Batch, node, emit, beam, plate, bolt, tube, lathe, quad, unit

UP = np.array([0., 1., 0.])
AXES = np.eye(3)


def skin(batch, material, corners):
    center = np.mean(corners, axis=0)
    normal = unit(np.cross(corners[1]-corners[0], corners[2]-corners[0]))
    if np.dot(normal, center) < 0:
        normal = -normal
        corners = corners[::-1]
    front = [center + .96*(p-center) + .007*normal for p in corners]
    back = [p - .018*normal for p in front]
    for face, outward in [(front, normal), (back[::-1], -normal)]:
        if len(face) == 4:
            quad(batch[material], face)
        else:
            batch[material].triangle(face, [outward]*3, [(0,0),(1,0),(.5,1)])
    for i, p in enumerate(front):
        j = (i+1) % len(front)
        quad(batch['frame'], [p, back[i], back[j], front[j]])
        bolt(batch, center+.81*(p-center)+normal*.005, normal, .018)


def square_hub(model, collider):
    model.name = 'RWR_SquareHub'
    root = model.root
    root['name'] = model.name
    keep = {'RWG_Tank','RWG_Battery','RWG_Xenon','RWJ_Mixed','RWJ_Core'}
    root['children'] = [c for c in root['children'] if c['name'] in keep]
    frame = Batch()
    skins = [Batch(), Batch()]
    a, end = 1.175, 1.42

    def rail(p, q, width):
        beam(frame['steel'], p, q, width)
        collider(root, p, q, width)

    def panels(corners):
        for batch, color in zip(skins, ('white','grey')):
            skin(batch, color, corners)

    # Square girders roll 45 degrees on placement. Use the resulting face
    # coordinates on every axis, with a tapered shoulder around the storage bay.
    half = a/np.sqrt(2)
    throat, outer = 1.29, end-.038
    for axis in range(3):
        d,u,v = AXES[axis],AXES[(axis+1)%3],AXES[(axis+2)%3]
        for x,y in product((-1,1), repeat=2):
            mid=a*(x*u+y*v)
            rail(mid-a*d, mid+a*d, .075)
        corners = [half*t for t in (u+v,-u+v,-u-v,u-v)]
        for normal in (d,-d):
            for i,p in enumerate(corners):
                q=corners[(i+1)%4]
                base,adj = a*(normal+p/half),a*(normal+q/half)
                neck,near = p+throat*normal,q+throat*normal
                start,stop = p+outer*normal,q+outer*normal
                rail(base,neck,.074)
                rail(neck,start,.074)
                beam(frame['steel'],start,stop,.086,.076,normal)
                collider(root,start,stop,.076)
                beam(frame['frame'],neck,near,.044)
                for anchor in (neck,near):
                    beam(frame['frame'],(base+adj)/2,anchor,.039)
                panels([base,adj,near,neck])
                panels([neck,near,stop,start])

    # Each corner manifold connects the three adjacent faces.
    for signs in product((-1,1), repeat=3):
        diagonal=np.array(signs)/np.sqrt(2)
        beam(frame['frame'],.982*diagonal,1.069*diagonal,.066)
        for color,r in [('blue',1.006),('yellow',1.045)]:
            corner=r*diagonal
            for i,d in enumerate(AXES):
                tube(frame[color],corner,corner+(end*signs[i]-corner[i])*d,.009,10)
    emit(model, root, 'SquareHubFrame', frame)
    for name, batch in zip(('ArmorPanels','ArmorPanelsGrey'), skins):
        group=node(name)
        root['children'].append(group)
        emit(model,group,name,batch)


def receiver_hardware(batch):
    for quarter in range(4):
        radial = AXES[2] if quarter%2==0 else AXES[0]
        radial = radial*(1 if quarter<2 else -1)
        tangent = np.cross(UP, radial)
        def at(radius, offset, y):
            return radial*radius+tangent*offset+UP*y

        # A twin-rod capture carriage bolts into the projecting square corner.
        beam(batch['frame'], at(.842,0,.117), at(1.105,0,.117), .197,.057,UP)
        for side in (-1,1):
            offset = side*.070
            beam(batch['steel'], at(.856,offset,.149), at(1.047,offset,.149), .039,.048,UP)
            tube(batch['black'],at(.917,side*.038,.156),at(1.050,side*.038,.156),.021,16)
            tube(batch['bronze'],at(.856,side*.038,.156),at(.931,side*.038,.156),.012,16)
            bolt(batch,at(1.052,offset,.147),UP,.023)
        beam(batch['grey'],at(.812,0,.157),at(.871,0,.157),.134,.053,UP)
        beam(batch['bronze'],at(.820,0,.184),at(.837,0,.184),.105,.007,UP)

        # Dark bottom and annular machined rim make the socket visibly recessed.
        center=at(1.078,0,0)
        tube(batch['black'],center+.141*UP,center+.148*UP,.035,20)
        lathe(batch['steel'],[(.139,.043),(.170,.043),(.174,.037),
                              (.174,.026),(.147,.026)],center,24)
        normal=unit(radial+tangent)
        right=np.cross(UP,normal)
        p=normal*.844-UP*.020
        plate(batch,p,right,UP,.39,.156,.035,'black')
        for index in range(9):
            base=p+right*((index-4)*.038)+normal*.022
            beam(batch['grey'],base-UP*.044,base+UP*.044+right*.018,.014,.013,normal)
        for offset in (-.213,.213):
            plate(batch,p+right*offset,right,UP,.031,.14,.028,'steel')
