"""Original RoosterWorks flight hardware. Geometry is authored in local game metres."""
import math
import numpy as np
from support_art import lathe, tube, beam, plate, bolt, quad, vessel

UP=np.array([0.,1.,0.])
X=np.array([1.,0.,0.])
Z=np.array([0.,0.,1.])

from reactor_skin import tile_uv

def swept_pipe(mesh, points, radius, sides=12):
    """Sweep one circular section through straight runs and tangent circular bends."""
    points=np.asarray(points,dtype=float)
    segments=np.diff(points,axis=0)
    lengths=np.linalg.norm(segments,axis=1)
    if np.any(lengths<1e-8):
        raise ValueError("Pipe route contains coincident stations")
    directions=segments/lengths[:,None]
    stations=[(points[0],directions[0])]
    for i,corner in enumerate(points[1:-1]):
        incoming,outgoing=directions[i:i+2]
        angle=math.acos(np.clip(incoming@outgoing,-1,1))
        if angle<1e-5:
            continue
        axis=np.cross(incoming,outgoing)
        axis/=np.linalg.norm(axis)
        inward=np.cross(axis,incoming)
        trim=min(3*radius*math.tan(angle/2),.45*min(lengths[i:i+2]))
        bend_radius=trim/math.tan(angle/2)
        start=corner-trim*incoming
        for theta in np.linspace(0,angle,max(3,math.ceil(angle/(math.pi/16))+1)):
            sn,cs=math.sin(theta),math.cos(theta)
            stations.append((start+bend_radius*(sn*incoming+(1-cs)*inward),
                             cs*incoming+sn*inward))
    stations.append((points[-1],directions[-1]))
    ref=np.eye(3)[np.argmin(np.abs(directions[0]))]
    circles=[]
    for center,tangent in stations:
        ref=ref-(ref@tangent)*tangent
        ref/=np.linalg.norm(ref)
        v=np.cross(tangent,ref)
        angles=np.arange(sides)*math.tau/sides
        normals=np.cos(angles)[:,None]*ref+np.sin(angles)[:,None]*v
        circles.append((center+radius*normals,normals))
    for (a,na),(b,nb) in zip(circles,circles[1:]):
        for j in range(sides):
            k=(j+1)%sides
            mesh.quad([tuple(q) for q in (a[j],a[k],b[k],b[j])],
                      [tuple(n) for n in (na[j],na[k],nb[k],nb[j])])
    for end,sign in ((0,-1),(-1,1)):
        ring=circles[end][0]
        center,tangent=stations[end]
        for j in range(sides):
            pair=[ring[j],ring[(j+1)%sides]][::sign]
            mesh.triangle([tuple(v) for v in [center,*pair]],[tuple(sign*tangent)]*3,[(.5,.5),(0,0),(1,0)])

def service_cover(batch,p,right,width,height,depth,tile):
    normal=plate(batch,p,right,UP,width,height,depth,'frame')
    corners=[(0,0),(1,0),(1,1),(0,1)]
    face=p+normal*(depth*.51+.0002)
    quad(batch['reactor_skin'],[face+right*((u-.5)*width*.93)+UP*((v-.5)*height*.93) for u,v in corners],
         [tile_uv(tile,u,v) for u,v in corners])

def hoop(batch, center, radius, width, key, sides=36):
    lip=width*.23
    lathe(batch[key],[(-width/2,radius-lip),(-width/2+lip,radius),
                      (width/2-lip,radius),(width/2,radius-lip)],center,sides)

def shield_tile(batch,r,bottom,height,angle):
    # Faceted, individually removable shield cassettes with turned-in end lips.
    rings=[]
    for y,radius in [(.305,.84),(.322,.91),(.545,.91),(.563,.84)]:
        rings.append([np.array([math.sin(a)*radius*r,bottom+y*height,math.cos(a)*radius*r])
                      for a in np.linspace(angle-.182,angle+.182,7)])
    for row,(low,high) in enumerate(zip(rings,rings[1:])):
        for i in range(6):
            pts=[low[i],low[i+1],high[i+1],high[i]]
            if row==1:
                quad(batch['reactor_skin'],pts,[tile_uv(0,u,v) for u,v in ((i/6,0),((i+1)/6,0),((i+1)/6,1),(i/6,1))])
            else:
                quad(batch['white'],pts)
    for edge in (0,-1):
        for low,high in zip(rings,rings[1:]):
            a,b=low[edge],high[edge]
            inset=np.array([.89,1,.89])
            pts=[a,b,b*inset,a*inset]
            quad(batch['frame'],pts if edge==0 else pts[::-1])

def detail_reactor(batch,r,bottom,h):
    for j in range(8):
        a=j*math.tau/8
        axis=np.array([math.sin(a),0,math.cos(a)])
        tang=np.cross(UP,axis)
        shield_tile(batch,r,bottom,h,a)
        center=axis*.916*r+UP*(bottom+.437*h)
        if j%2==0:
            for k in (-1,1):
                latch=center+tang*k*.17*r
                plate(batch,latch,tang,UP,.042*r,.073*h,.038*r,'black')
                tube(batch['bronze'],latch+axis*.023*r-UP*.021*h,latch+axis*.023*r+UP*.021*h,.017*r,8)
        for end in (-1,1):
            for edge in (-1,1):
                bolt(batch,center+tang*edge*.126*r+UP*end*.092*h,axis,.033*r)
        # Paired bent lines occupy exposed channels between the shield cassettes.
        angle=a+math.pi/8
        radial=np.array([math.sin(angle),0,math.cos(angle)])
        cross=np.cross(UP,radial)
        for k in (-1,1):
            offset=cross*k*.05*r
            path=[radial*rr*r+UP*(bottom+yy*h)+offset for rr,yy in
                  [(.82,.269),(.95,.29),(.95,.566),(.83,.60)]]
            swept_pipe(batch['bronze' if k<0 else 'steel'],path,.024*r,10)
            beam(batch['black'],path[1]+UP*.12*h-cross*.033*r,
                 path[1]+UP*.12*h+cross*.033*r,.053*r,.066*r,radial)
        # Access covers on the sloping top shoulder.
        pivot=axis*.66*r+UP*(bottom+.855*h)
        plate(batch,pivot,tang,UP,.25*r,.055*h,.055*r,'frame')
        for k in (-1,1):
            bolt(batch,pivot+axis*.029*r+tang*k*.089*r,axis,.032*r)
    for i in range(7):
        hoop(batch,UP*(bottom+(.055+.011*i)*h),(.78+.019*i)*r,.017*r,'black')
    for i in range(4):
        hoop(batch,UP*(bottom+(.885+.017*i)*h),(.64-.027*i)*r,.022*r,'steel')
    crown=UP*(bottom+h)
    tube(batch['black'],crown,crown+UP*.035*r,.225*r,32)
    tube(batch['bronze'],crown+UP*.035*r,crown+UP*.050*r,.18*r,32)
    for a in np.arange(8)*math.tau/8:
        bolt(batch,crown+UP*.052*r+np.array([math.sin(a),0,math.cos(a)])*.14*r,UP,.023*r)

def receiver(batch,p,f,h):
    rad=.205*f
    vessel(batch,p,rad,h,'white')
    for sign in (-1,1):
        hoop(batch,p+UP*h*.27*sign,rad*1.045,.062*f,'bronze')
    # External fill gauge, protective brackets and a capped fill valve.
    gauge=p+Z*rad+X*.046*f
    tube(batch['black'],gauge-UP*.16*h,gauge+UP*.16*h,.027*f,12)
    tube(batch['blue'],gauge-UP*.13*h+Z*.015*f,gauge+UP*.12*h+Z*.015*f,.018*f,12)
    for t in (-.145,.145):
        beam(batch['steel'],gauge+UP*t*h-Z*.035*f,gauge+UP*t*h+Z*.023*f,.070*f)
    collar=p+UP*.28*h
    for angle in np.arange(4)*math.pi/2:
        n=np.array([math.sin(angle),0,math.cos(angle)])
        bolt(batch,collar+n*rad*1.04,n,.031*f)
    y=p+X*.09*f+UP*(h*.43)
    tube(batch['bronze'],y,y+UP*.09*f,.034*f,12)
    tube(batch['grey'],y+UP*.075*f,y+UP*.105*f,.05*f,6)

def exchanger(batch,p,f,h):
    # A compressed plate stack with clipped corners, alternating gasket seams,
    # four tie rods, bolted end castings and twin external header pipes.
    cross=[(-.20,-.09),(-.145,-.15),(.145,-.15),(.20,-.09),
           (.20,.09),(.145,.15),(-.145,.15),(-.20,.09)]
    def slab(y,halfwidth,mat,shrink):
        rings=[[p+np.array([x*f*shrink,y+dy,z*f*shrink]) for x,z in cross]
               for dy in (-halfwidth,halfwidth)]
        for i in range(8):
            j=(i+1)%8
            quad(batch[mat],[rings[0][j],rings[0][i],rings[1][i],rings[1][j]])
        for ring,n in ((rings[0],-UP),(rings[1][::-1],UP)):
            for i in range(1,7):
                batch[mat].triangle([ring[0],ring[i],ring[i+1]],[n]*3,[(0,0),(0,1),(1,1)])
    plate(batch,p,X,UP,.33*f,h,.24*f,'black')
    for y in np.linspace(-.43*h,.43*h,23):
        slab(y,.010*h,'steel',1)
    for side in (-1,1):
        slab(side*h*.478,.024*h,'grey',1.10)
        for dx in (-.151,.151):
            for dz in (-.092,.092):
                bolt(batch,p+np.array([dx*f,side*.504*h,dz*f]),side*UP,.042*f)
    for dx in (-.183,.183):
        for dz in (-.115,.115):
            a=p+np.array([dx*f,0,dz*f])
            tube(batch['bronze'],a-UP*h*.50,a+UP*h*.50,.014*f,10)
    for side in (-1,1):
        a=p+X*side*.135*f+Z*.173*f
        low,high=a-UP*.37*h,a+UP*.37*h
        swept_pipe(batch['frame'],[low-Z*.13*f,low,high,high-Z*.13*f],.031*f,16)
    service_cover(batch,p+Z*.151*f,X,.21*f,.18*h,.028*f,2)

def motor_detail(batch,p,f):
    for j in range(10):
        a=math.tau*j/10
        n=np.array([math.sin(a),0,math.cos(a)])
        beam(batch['grey'],p+n*.149*f-UP*.085*f,p+n*.149*f+UP*.085*f,.017*f,.041*f,n)
    c=p+Z*.144*f
    service_cover(batch,c,X,.147*f,.12*f,.064*f,3)
    for s in (-1,1):
        bolt(batch,c+X*s*.051*f+Z*.034*f,Z,.019*f)
