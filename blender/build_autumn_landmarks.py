"""Build the architectural miniatures for the autumn archipelago. Run with Blender -b."""
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_assets import Model, material

TAU = math.tau
PALETTE = {
    "shell": "f9f6ed", "stonework": "d7c6ab", "sandstone": "bda487", "chalk": "ffffff",
    "deck": "a66b41", "mahogany": "654129", "teak": "bd8653", "bronzeTrim": "81562e",
    "iron": "283444", "gold": "e5a23a", "sunlight": "ffb944", "poolglass": "189fc8",
    "shutter": "32689a", "window": "39596f", "screen": "202d43", "film": "827fb0",
    "slateA": "28548b", "slateB": "31629b", "slateC": "3b6fa9",
    "tileA": "b74923", "tileB": "e47736", "tileC": "cb5a29", "ridge": "e98a49",
    "claret": "922d27", "barnRed": "c63e2b", "siding": "df5137", "lanternRed": "d53326",
    "snow": "ffffff", "linen": "fbf7ec", "stripe": "d28649", "basin": "136bc2",
    "water": "068ecb", "shallow": "4ad7f4", "leaf": "619147", "hedge": "48733a",
    "grass": "879d55", "soil": "877047", "flower": "edaa46", "brick": "c7805a",
    "cream": "efe0bd", "black": "473d36", "navy": "26394f",
    "hydrangea": "6489e0", "petalLilac": "b3a2ed", "foxglove": "d94e8a",
    "marigold": "ffb82d", "shoot": "789f46", "deepLeaf": "426e43"
}
M = {}


def box(a, m, x, y, z, w, d, h, rx=0, ry=0, rz=0):
    a.box(M[m], (x,y,z), (w,d,h), (rx,ry,rz))


def rod(a, m, start, end, radius=.04, top=None, sides=8):
    a.rod(M[m],start,end,radius,top,sides)


def disk(a, m, x, y, z, r, h, sides=40):
    a.lathe(M[m],(x,y,z),[(r,0),(r,h)],sides)


def torus(a,m,x,y,z,r,thick,n=42):
    rings = []
    for j in range(9):
        phi=TAU*j/8
        rings.append([(x+(r+thick*math.cos(phi))*math.cos(i*TAU/n),
                       y+(r+thick*math.cos(phi))*math.sin(i*TAU/n),z+thick*math.sin(phi)) for i in range(n)])
    a.rings(M[m],rings,False)


def mound(a,m,x,y,z,w,d,h,n=12):
    a.ellipsoid(M[m],(x,y,z),(w,d,h),sides=n,bands=6)


def polygon(a, m, verts, faces):
    a.mesh(M[m], verts, faces)


def roof(a,x,y,z,w,d,h,slate=False):
    """Hand-laid, hipped courses. Shadow reveals and copper ridge fins remain readable from above."""
    w,d=w/2,d/2
    ridge=max(.04,w-d*.73)
    colors=("slateA","slateB","slateC") if slate else ("tileA","tileB","tileC")
    corners=[Vector((x-w,y-d,z)),Vector((x+w,y-d,z)),Vector((x+w,y+d,z)),Vector((x-w,y+d,z))]
    high=[Vector((x-ridge,y,z+h)),Vector((x+ridge,y,z+h))]
    for i,(q0,q1) in enumerate([(0,1),(1,1),(1,0),(0,0)]):
        l,r=corners[i],corners[(i+1)%4]
        lt,rt=high[q0],high[q1]
        verts=[l,r,rt,lt] if q0!=q1 else [l,r,lt]
        a.mesh(M[colors[0]],verts,[tuple(range(len(verts)))])
        rows=max(5,round(d/.48))
        for j in range(rows):
            f0=j/rows; f1=min(1,(j+.93)/rows)
            lo0,lo1=l.lerp(lt,f0), r.lerp(rt,f0)
            hi0,hi1=l.lerp(lt,f1), r.lerp(rt,f1)
            cols=max(2,round((lo1-lo0).length/.55))
            offset=(j%2)*.5
            for k in range(-1,cols):
                left=max(0,(k+offset)/cols);right=min(1,(k+1+offset)/cols)
                if right-left<.005: continue
                v=[lo0.lerp(lo1,left),lo0.lerp(lo1,right),hi0.lerp(hi1,right),hi0.lerp(hi1,left)]
                for p in v:p.z+=.034
                a.mesh(M[colors[(k*7+j*11+i+(k//3)*2)%3]],v,[(0,1,2,3)])
        rod(a,colors[2],l,lt,.063)
    rod(a,colors[2],high[0],high[1],.09)
    for p,q in zip(corners,corners[1:]+corners[:1]):
        rod(a,"chalk",p,q,.105)


def gable(a,x,y,z,w,d,h,blue):
    """Front-facing gable. The bargeboards stand out against the patterned roof."""
    w,d=w*.5,d*.5
    for side in (-1,1):
        yy=y+d*side
        vs=[(x-w,yy,z),(x+w,yy,z),(x,yy,z+h)]
        polygon(a,"shell",vs,[(0,1,2) if side<0 else (2,1,0)])
        for s in (-1,1):rod(a,"chalk",(x+s*w,yy,z),(x,yy,z+h),.10)
    for s in (-1,1):
        fx=x+s*w*.5
        angle=s*math.atan2(h,w)
        box(a,"slateB" if blue else "tileB",fx,y,z+h/2,w/math.cos(angle)+.16,d*2+.20,.14,ry=angle)
    rod(a,"gold" if blue else "ridge",(x,y-d-.09,z+h+.07),(x,y+d+.09,z+h+.07),.084)


def window(a,x,y,z,w,h):
    box(a,"bronzeTrim",x,y,z,w+.16,.11,h+.16)
    box(a,"window",x,y-.072,z,w,.05,h)
    for xx in (-.5,0,.5):box(a,"chalk",x+w*xx,y-.115,z,.064,.063,h+.08)
    for yy in (-.5,.10,.5):box(a,"chalk",x,y-.115,z+yy*h,w+.13,.075,.07)
    box(a,"stonework",x,y-.15,z-h*.5-.05,w+.35,.32,.105)


def fence(a,m,points,h=.70):
    posts = []
    for p,q in zip(points,points[1:]):
        p,q=Vector(p),Vector(q)
        count=max(1,math.ceil((q-p).length/1.70))
        posts.extend(p.lerp(q,i/count) for i in range(count))
        for dz in (.38,.86):
            up=Vector((0,0,h*dz))
            rod(a,m,p+up,q+up,.049,sides=6)
    posts.append(Vector(points[-1]))
    for p in posts:
        box(a,m,p.x,p.y,p.z+h/2,.12,.12,h+.12)


def arcface(a,x,y,z,w,height,depth=.36):
    # A continuous wall spandrel with a round-headed opening and individual voussoirs.
    radius=w/2
    rows=[]
    for j in range(19):
        t=j*math.pi/18
        xx=x-radius*math.cos(t); zz=z+height-radius+radius*math.sin(t)
        rows.append(((xx,y-depth/2,zz),(xx,y+depth/2,zz),(xx,y+depth/2,z+height+.2),(xx,y-depth/2,z+height+.2)))
    a.rings(M["shell"],rows,True,False)
    for j in range(16):
        t=math.pi*(j+.5)/16
        box(a,"stonework",x-radius*math.cos(t),y-depth*.53,z+height-radius+radius*math.sin(t),
            .13,.10,math.pi*radius/16*.93,ry=t)


def stairs(a,x,y,w,count=4):
    for j in range(count):
        box(a,"stonework",x,y+j*.31,.09*(j+1),w,.42,.18*(j+1))


def planter(a,x,y,r=.62):
    disk(a,"brick",x,y,.02,r*.66,.42,16)
    torus(a,"stonework",x,y,.44,r*.66,.06,16)
    mound(a,"hedge",x,y,.55,r,r*.92,.48)
    for i in range(6):
        t=i*TAU/6
        mound(a,"flower",x+math.cos(t)*r*.69,y+math.sin(t)*r*.69,.79,.13,.12,.095,7)


def parasol(a,x,y,r=1.25,h=2.12):
    rod(a,"teak",(x,y,.08),(x,y,h+.2),.061)
    n=12
    for j in range(n):
        vs=[(x,y,h+.42)]
        for f in (0,.5,1):
            t=(j+f)*TAU/n
            vs.append((x+r*math.cos(t),y+r*math.sin(t),h-.14+.12*math.sin(f*math.pi)))
        polygon(a,("snow","linen")[j%2],vs,[(0,1,2),(0,2,3)])
        rod(a,"linen",vs[0],vs[1],.020)
    mound(a,"gold",x,y,h+.46,.09,.09,.10)


def table(a,x,y,r=.56):
    disk(a,"teak",x,y,.78,r,.082,22)
    rod(a,"mahogany",(x,y,.14),(x,y,.8),.09)
    for j in range(3):
        t=j*TAU/3+.2;dx=math.cos(t);dy=math.sin(t)
        cx=x+dx*(r+.32);cy=y+dy*(r+.32)
        box(a,"teak",cx,cy,.43,.44,.45,.09,rz=t)
        for s in (-1,1):
            for u in (-1,1):
                px=cx+dx*.16*s-dy*.15*u;py=cy+dy*.16*s+dx*.15*u
                rod(a,"mahogany",(px,py,.06),(px,py,.45+(s+1)*.2),.031)
        box(a,"teak",cx+dx*.18,cy+dy*.18,.74,.07,.46,.20,rz=t)


def wall_lamp(a,x,y,z,s=.8):
    rod(a,"iron",(x,y+.16*s,z+.38*s),(x,y-.09*s,z+.38*s),.045*s)
    box(a,"bronzeTrim",x,y-.11*s,z+.34*s,.35*s,.29*s,.09*s)
    box(a,"sunlight",x,y-.11*s,z+.09*s,.22*s,.19*s,.42*s)
    box(a,"bronzeTrim",x,y-.11*s,z-.15*s,.29*s,.23*s,.07*s)


def flower_bed(a,x,y,scale,kind,seed):
    rng=random.Random(seed)
    colors={"blue":("8094d3","adafe4"),"pink":("d76c93","efadc0"),"gold":("e9a43e","f6bd57")}
    for i,rgb in enumerate(colors[kind]):
        key=f"Petal{kind}{i}"
        if key not in M: M[key]=material(key,rgb)
    mound(a,"hedge",x,y,.33*scale,scale,.62*scale,.48*scale)
    for i in range(10):
        t=TAU*i/10+rng.uniform(-.20,.20); r=rng.uniform(.08,.81)
        px=x+scale*r*math.cos(t);py=y+.65*scale*r*math.sin(t)
        z=scale*(.67+.22*(1-r)+rng.uniform(-.06,.05))
        mound(a,f"Petal{kind}{i%2}",px,py,z,.19*scale,.18*scale,.17*scale,8)


def chimney(a,x,y,z):
    box(a,"stonework",x,y,z,.61,.66,1.84)
    for j in range(6):
        yy=y-.351
        for k in range(2):
            xx=x+(k-.5)*.28
            box(a,("sandstone","stonework","cream")[(j+k)%3],xx,yy,z-.71+j*.267,.257,.054,.22)
    box(a,"cream",x,y,z+.88,.85,.91,.17)
    for xx in (x-.15,x+.15):disk(a,"brick",xx,y,z+.92,.108,.22,12)


def lit_window(a,x,y,z,w,h,shutters=False):
    box(a,"stonework",x,y,z,w+.19,.13,h+.24)
    box(a,"sunlight",x,y-.088,z,w,.095,h)
    for k in (-.51,0,.51):
        box(a,"mahogany",x+k*w,y-.152,z,.077,.048,h+.06)
    for k in (-.49,-.08,.30,.50):
        box(a,"mahogany",x,y-.152,z+h*k,w+.05,.05,.064)
    box(a,"chalk",x,y-.09,z-h/2-.09,w+.36,.23,.13)
    if shutters:
        for s in (-1,1):
            sx=x+s*w*.72
            box(a,"shutter",sx,y-.04,z,.34*w,.12,h)
            for i in range(6):
                box(a,"slateB",sx,y-.12,z-h*.39+i*h*.15,w*.27,.047,.053)


def radial_window(a,x,y,z,r):
    outline=[(x+r*math.cos(t*TAU/32),y,z+r*math.sin(t*TAU/32)) for t in range(32)]
    polygon(a,"sunlight",outline,[tuple(range(32))])
    for n,p in enumerate(outline): rod(a,"chalk",p,outline[(n+1)%32],r*.099,sides=8)
    for n in range(8):
        t=n*TAU/8
        rod(a,"chalk",(x+r*.28*math.cos(t),y-.03,z+r*.28*math.sin(t)),
            (x+r*.94*math.cos(t),y-.03,z+r*.94*math.sin(t)),.042)
    for n in range(18):
        t=n*TAU/18; u=(n+1)*TAU/18
        rod(a,"chalk",(x+r*.28*math.cos(t),y-.035,z+r*.28*math.sin(t)),
            (x+r*.28*math.cos(u),y-.035,z+r*.28*math.sin(u)),.033)


def arched_door(a,x,y,z,width,height,glazed=False):
    radius=width/2;sill=z+height-radius
    contour=[(x-radius,y,z),(x+radius,y,z)]
    for j in range(17):
        t=j*math.pi/16
        contour.append((x+radius*math.cos(t),y,sill+radius*math.sin(t)))
    polygon(a,"sunlight" if glazed else "mahogany",contour,[tuple(range(len(contour)))])
    for j in range(13):
        t=(j+.5)*math.pi/13
        box(a,"stonework" if j%4 else "cream",x+radius*math.cos(t),y-.037,sill+radius*math.sin(t),
            width*.145,.21,math.pi*radius/13*.96,ry=-t)
    for s in (-1,1):
        box(a,"stonework",x+s*radius,y-.04,(sill+z)/2,width*.12,.18,sill-z)
    for k in range(1,6):
        xx=radius*(k/3-1)
        top=sill+math.sqrt(max(0,radius*radius-xx*xx))-.04
        box(a,"mahogany" if glazed else "deck",x+xx,y-.025,(top+z)/2,.045,.035,top-z)
    if glazed:
        for level in (.30,.65):box(a,"mahogany",x,y-.058,z+height*level,width*.97,.04,.055)
    else:mound(a,"gold",x+width*.24,y-.068,z+height*.44,.06,.04,.06,8)


def lighthouse(a):
    disk(a,"sandstone",0,0,-.14,4.14,.32,72)
    disk(a,"cream",0,0,.17,4.07,.12,72)
    for j in range(40):
        t=TAU*j/40
        end=(3.98*math.cos(t),3.98*math.sin(t),.296)
        rod(a,"sandstone",(2.88*math.cos(t),2.88*math.sin(t),.296),end,.018,sides=4)
    for j in range(3):
        for i in range(24):
            t=(i+.5*(j%2))*TAU/24
            box(a,("cream","stonework","sandstone")[(i+j*7)%3],1.75*math.cos(t),1.75*math.sin(t),
                .40+j*.245,.47,.24,.23,rz=t+math.pi/2)
    def radius(z): return 1.78-.087*z
    for mat,z0,z1 in [("chalk",.92,3.64),("lanternRed",3.64,5.45),("chalk",5.45,7.58)]:
        a.lathe(M[mat],(0,0,0),[(radius(z0),z0),(radius(z1),z1)],64)
    a.lathe(M["cream"],(0,0,7.47),[(1.10,0),(1.15,.13),(1.34,.20),(1.43,.31)],56)
    arched_door(a,0,-1.77,.38,1.03,1.72)
    for z in (3.0,6.55):
        r=radius(z)
        arched_door(a,0,-r-.012,z-.37,.43,.82,True)
    for x in (-.88,.88):
        wall_lamp(a,x,-1.60,1.57,.86)
        planter(a,x*1.25,-1.87,.45)
    disk(a,"iron",0,0,7.76,1.51,.18,56)
    for i in range(20):
        t=i*TAU/20
        rod(a,"iron",(1.45*math.cos(t),1.45*math.sin(t),7.91),(1.45*math.cos(t),1.45*math.sin(t),8.49),.025)
    for z in (8.12,8.49):torus(a,"iron",0,0,z,1.45,.039,50)
    disk(a,"bronzeTrim",0,0,7.93,1.02,.20,40)
    disk(a,"sunlight",0,0,8.10,.87,1.10,28)
    mound(a,"snow",0,-.55,8.65,.42,.43,.44,18)
    for i in range(10):
        t=i*TAU/10
        rod(a,"bronzeTrim",(.96*math.cos(t),.96*math.sin(t),8.09),(.96*math.cos(t),.96*math.sin(t),9.27),.056)
    torus(a,"gold",0,0,8.49,.96,.032)
    dome=[(1.10,0),(1.16,.09),(1.10,.16),(.99,.35),(.85,.51),(.61,.70),(.34,.81),(.10,.86)]
    a.lathe(M["lanternRed"],(0,0,9.23),dome,52)
    for i in range(8):
        t=TAU*i/8
        points=[(r*math.cos(t),r*math.sin(t),9.23+h+.014) for r,h in dome[2:]]
        for p,q in zip(points,points[1:]):rod(a,"tileB",p,q,.026)
    mound(a,"lanternRed",0,0,10.24,.18,.18,.19)
    for j in range(12):
        t=j*TAU/12
        if abs(math.sin(t)+1)<.18:continue
        flower_bed(a,2.47*math.cos(t),2.47*math.sin(t),.65,"pink" if j%3 else "gold",j)
    for j in range(8):
        t=(j+.5)*TAU/8;x=3.85*math.cos(t);y=3.85*math.sin(t)
        disk(a,"cream",x,y,.27,.135,.50,12)
        mound(a,"gold",x,y,.84,.11,.11,.12,10)
    stairs(a,0,-2.85,1.5,3)


def veranda_rail(a, p, q, base=.81):
    p=Vector((*p,base));q=Vector((*q,base))
    up=Vector((0,0,.71))
    rod(a,"chalk",p,q,.044,sides=4);rod(a,"chalk",p+up,q+up,.055,sides=4)
    rod(a,"chalk",p,q+up,.045,sides=4);rod(a,"chalk",p+up,q,.045,sides=4)


def villa(a):
    box(a,"sandstone",0,.05,.12,12.65,7.82,.42)
    box(a,"teak",0,-.05,.54,12.28,7.66,.48)
    box(a,"shell",0,.72,2.30,9.89,4.62,3.08)
    for x in (-4.14,-2.56,2.56,4.14):
        lit_window(a,x,-1.61,2.22,1.10,1.65)
    box(a,"mahogany",0,-1.624,1.93,1.55,.16,2.30)
    lit_window(a,0,-1.728,2.22,1.26,1.54)
    box(a,"teak",0,-1.737,1.11,1.24,.07,.53)
    # Casement windows wrap around both sides of the lodge behind the veranda.
    for sign in (-1,1):
        for y in (-.48,1.47):
            sx=sign*4.96
            box(a,"chalk",sx,y,2.26,.11,1.20,1.69)
            box(a,"sunlight",sx+sign*.067,y,2.26,.04,1.02,1.50)
            for yy in (-.48,0,.48):
                box(a,"mahogany",sx+sign*.10,y+yy,2.26,.035,.046,1.50)
            for h in (1.83,2.37,2.96):
                box(a,"mahogany",sx+sign*.10,y,h,.035,1.00,.048)
    roof(a,0,.36,3.58,12.96,7.99,2.89,True)
    # Deep cross gable over the covered front porch, with a circular divided window.
    # Project the porch gable beyond the main eave so it reads from the aerial camera.
    gable(a,0,-1.91,3.98,5.04,4.03,2.22,True)
    porch_front=-3.94
    polygon(a,"slateB",[(-2.48,porch_front,4.),(2.48,porch_front,4.),(0,porch_front,6.20)],[(0,1,2)])
    # Stagger fine slate courses across the forward gable, behind the round tracery.
    for row in range(8):
        z=4.04+.246*row
        limit=2.42*(6.18-z-.21)/2.18
        for col in range(-5,6):
            left=max(-limit,(col+.5*(row%2))*.48)
            right=min(limit,(col+1+.5*(row%2))*.48-.016)
            if right>left:
                box(a,("slateA","slateB","slateC")[(col+2*row)%3],(left+right)*.5,porch_front-.015,z+.104,
                    right-left,.023,.209)
    radial_window(a,0,porch_front-.055,4.86,.59)
    for x in (-4.50,4.50):
        box(a,"shell",x,-1.40,4.85,1.30,1.75,1.78)
        lit_window(a,x,-2.29,5.13,.81,.84)
        gable(a,x,-1.40,5.70,1.76,1.98,.80,True)
    for x in (-5.89,-3.81,-1.78,1.78,3.81,5.89):
        for y in ((-3.63,0,3.32) if abs(x)>5.5 else (-3.63,)):
            box(a,"chalk",x,y,2.18,.16,.16,2.83)
            box(a,"cream",x,y,1.00,.27,.27,.48)
            for side in (-1,1):
                rod(a,"cream",(x,y,2.88),(x+.56*side,y,3.53),.079,sides=6)
            wall_lamp(a,x,y+.10,2.53,.61)
    for x0,x1 in ((-5.89,-3.81),(-3.81,-1.78),(1.78,3.81),(3.81,5.89)):
        veranda_rail(a,(x0,-3.62),(x1,-3.62))
    for x in (-5.89,5.89):
        veranda_rail(a,(x,-3.62),(x,0));veranda_rail(a,(x,0),(x,3.32))
    # The furniture stands on the raised porch boards (z=.78).
    for x in (-3.06,2.87):
        for sx in (-.51,.51):
            for sy in (-.21,.21):
                rod(a,"mahogany",(x+sx,-2.31+sy,.78),(x+sx,-2.31+sy,1.20),.049)
        box(a,"teak",x,-2.31,1.19,1.32,.65,.13)
        box(a,"linen",x,-2.32,1.32,1.23,.59,.15)
        box(a,"linen",x,-2.02,1.60,1.22,.15,.51,rx=-.15)
    chimney(a,3.81,1.14,6.00)
    chimney(a,-3.20,1.70,5.48)
    stairs(a,0,-4.83,3.43,5)
    for i,x in enumerate((-5.39,-4.27,-2.84,2.78,4.13,5.39)):
        flower_bed(a,x,-3.60-.26*(i%2),.78,("blue","pink","gold")[i%3],8+i)


def barn(a):
    box(a,"grass",0,-.90,.05,14.7,10.51,.24)
    # Gambrel roof with two pitches on either side and a narrow ridge ventilator.
    cx=-1.56; cy=1.68; half=2.69; front=cy-2.79
    profile=[(-half,3.63),(-1.96,5.26),(0,6.32),(1.96,5.26),(half,3.63)]
    box(a,"claret",cx,cy,1.91,2*half,5.58,3.40)
    for sign in (-1,1):
        yy=cy+sign*2.79
        pts=[(cx+x,yy,h) for x,h in profile]
        polygon(a,"barnRed",pts,[tuple(range(5)) if sign>0 else tuple(reversed(range(5)))])
        for j in range(1,32):
            x=-half+2*half*j/32; h=next(h0+(h1-h0)*(x-x0)/(x1-x0) for (x0,h0),(x1,h1) in zip(profile,profile[1:]) if x0<=x<=x1)
            box(a,"barnRed" if j%4 else "siding",cx+x,yy+sign*.03,(h+.24)/2,.127,.06,h-.24)
    for (x0,h0),(x1,h1) in zip(profile,profile[1:]):
        grade=math.atan2(h1-h0,x1-x0)
        box(a,"slateA",cx+(x0+x1)/2,cy,(h0+h1)/2+.025,math.hypot(x1-x0,h1-h0)+.07,5.95,.13,ry=-grade)
        for row in range(5):
            v=(row+.5)/5
            for k in range(11):
                y=cy+(k-5)*.53+.086*(row%2)
                box(a,("slateA","slateB","slateC")[(k+row//2)%3],cx+x0+(x1-x0)*v,y,h0+(h1-h0)*v+.10,
                    math.hypot(x1-x0,h1-h0)*.19,.508,.042,ry=-grade)
        rod(a,"chalk",(cx+x0,front-.17,h0+.10),(cx+x1,front-.17,h1+.10),.090,sides=6)
    box(a,"snow",cx,cy+.22,6.40,.83,.72,.81)
    for x in (-.26,0,.26):box(a,"claret",cx+x,cy-.15,6.51,.12,.06,.32)
    roof(a,cx,cy+.22,6.81,1.18,1.05,.45,True)
    box(a,"barnRed",2.95,1.70,1.51,3.72,4.89,2.61)
    gable(a,2.96,1.70,2.85,4.12,5.24,1.13,True)
    for x in (2.10,3.70):lit_window(a,x,-.761,1.64,.74,1.07)
    for s in (-1,1):
        mid=cx+s*.70
        box(a,"mahogany",mid,front-.09,1.58,1.39,.15,2.54)
        box(a,"barnRed",mid,front-.20,1.58,1.24,.10,2.40)
        for k in (-1,1):
            rod(a,"snow",(mid+k*.58,front-.28,.39),(mid-k*.58,front-.28,2.73),.068,sides=4)
        box(a,"chalk",cx+s*1.43,front-.18,1.62,.17,.19,2.70)
    box(a,"snow",cx,front-.22,2.95,3.29,.18,.19)
    lit_window(a,cx,front-.08,4.70,.82,.99)
    fence(a,"teak",[(-6.68,2.67,.17),(-6.68,-4.55,.17),(-4.67,-5.71,.17),(4.56,-5.71,.17),(6.49,-4.17,.17),(6.49,2.54,.17)],.98)
    for j,(x,y,s,cow) in enumerate([(-3.56,-2.80,.76,False),(-1.11,-4.24,.69,False),(2.91,-3.44,1.06,True)]):
        foot=.18
        for dx in (-.45,.45):
            for dy in (-.20,.20):
                rod(a,"mahogany",(x+s*dx,y+s*dy,foot),(x+s*.94*dx,y+s*dy,foot+.76*s),.05*s)
        mound(a,"snow",x,y,foot+.82*s,.79*s,.38*s,.39*s)
        if cow:
            for dx,dy in [(-.47,-.20),(.04,-.27),(.26,.20)]:
                mound(a,"mahogany",x+dx*s,y+dy*s,foot+.88*s,.25*s,.15*s,.23*s)
        mound(a,"cream",x+.69*s,y,foot+.73*s,.30*s,.25*s,.31*s)
        for side in (-1,1):mound(a,"black",x+.70*s,y+side*.23*s,foot+.90*s,.108*s,.105*s,.078*s,7)
    for j in range(5):
        box(a,"gold",-5.0+(j%2)*.55,1.89+(j//2)*.47,.49+(j//4)*.49,.78,.54,.49)
    for j in range(4):flower_bed(a,2.12+j*.76,-.95,.43,"gold",44+j)


def crescent_mansion(a):
    box(a,"stonework",0,.12,.19,15.62,7.50,.50)
    for s in (-1,1):
        x=s*4.89
        box(a,"shell",x,.32,2.,4.55,5.99,3.39)
        roof(a,x,.32,3.65,5.15,6.55,1.62,True)
        lit_window(a,x,-2.70,1.97,1.24,1.61,True)
        box(a,"shell",x,-.93,4.20,1.30,1.30,1.31)
        gable(a,x,-.96,4.82,1.67,1.49,.59,True)
        lit_window(a,x,-1.65,4.34,.62,.66)
        chimney(a,s*2.62,1.39,6.63)
    box(a,"cream",0,.91,3.04,6.55,4.78,5.40)
    roof(a,0,.91,5.74,7.49,5.51,1.92,True)
    box(a,"chalk",0,-2.44,3.25,6.77,1.94,.30)
    for x in (-3.,-1.,1.,3.):
        rod(a,"stonework",(x,-3.19,.45),(x,-3.19,2.99),.21,.18,12)
        box(a,"chalk",x,-3.19,.63,.55,.58,.42)
        box(a,"cream",x,-3.19,3.,.52,.55,.28)
        rod(a,"chalk",(x,-3.16,3.53),(x,-3.16,5.99),.17,.15,16)
    for x in (-2,0,2):
        arcface(a,x,-3.17,.51,1.71,2.61,.28)
        lit_window(a,x,-1.51,4.75,1.04,1.45,True)
    arched_door(a,0,-1.533,.42,1.68,2.62,True)
    for x in (-2.48,2.48):wall_lamp(a,x,-1.58,2.04)
    box(a,"cream",0,-3.17,3.50,6.55,.26,.19)
    box(a,"chalk",0,-3.17,4.06,6.55,.26,.14)
    for j in range(31):
        x=-3.10+j*6.20/30
        a.lathe(M["cream"],(x,-3.17,3.55),[(.086,0),(.063,.12),(.09,.21),(.059,.31),(.060,.46)],8)
    gable(a,0,-2.39,6.,5.62,1.96,1.20,True)
    radial_window(a,0,-3.392,6.42,.27)
    stairs(a,0,-4.86,3.04,5)
    for i,x in enumerate((-6.94,-5.80,-4.73,-3.42,3.39,4.64,5.74,6.81)):
        flower_bed(a,x,-2.99-.23*(i%2),.76,"blue" if i%3 else "pink",84+i)

def limestone_court(a, rx, ry):
    # The terrace has a curved retaining edge of individual cut stones.
    for band,(inner,outer,n) in enumerate(((0,.27,10),(.27,.50,21),(.50,.73,34),(.73,1,48))):
        for j in range(n):
            start=TAU*(j+.29*(band%2))/n
            stop=start+TAU/n-.004
            inside=max(.022,inner+.003)
            ring=[(rx*r*math.cos(t),ry*r*math.sin(t)) for r,t in
                  ((inside,start),(outer,start),(outer,(start+stop)/2),(outer,stop),(inside,stop))]
            z=.08+(j*7%5)*.002
            bottom=-.22 if band==3 else -.07
            points=[(x,y,h) for h in (bottom,z) for x,y in ring]
            nvert=len(ring)
            faces=[tuple(range(nvert,2*nvert))]+[(k,(k+1)%nvert,(k+1)%nvert+nvert,k+nvert) for k in range(nvert)]
            polygon(a,("cream","stonework","shell","stonework","cream")[j%5],points,faces)


def arch_portal(a,cx,cy,azimuth,half,base,spring,cap,deep=.45,wall="shell"):
    # Deep open arch with cut stone returns and a projecting central keystone.
    c,s=math.cos(azimuth),math.sin(azimuth)
    def xyz(u,v,z):
        return (cx+c*u-s*v,cy+s*u+c*v,z)
    for j in range(19):
        angles=(math.pi*j/19,math.pi*(j+1)/19)
        section=[]
        for t in angles:
            x,h=half*math.cos(t),spring+half*math.sin(t)
            section.extend([xyz(x,-deep/2,h),xyz(x,deep/2,h),xyz(x,deep/2,cap),xyz(x,-deep/2,cap)])
        a.mesh(M[wall],section,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        gap=.011
        outline=[]
        keystone=.084 if j==9 else 0
        for v in (-deep*.5-.075-keystone*.28,-deep*.5+.018):
            for t,r in ((angles[0]+gap,half),(angles[0]+gap,half+.18+keystone),
                        (angles[1]-gap,half+.18+keystone),(angles[1]-gap,half)):
                outline.append(xyz(r*math.cos(t),v,spring+r*math.sin(t)))
        a.mesh(M["chalk" if j%4!=1 else "cream"],outline,[(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)])
    for side in (-1,1):
        x,y,_=xyz(side*(half+.18),0,base)
        box(a,wall,x,y,(base+cap)/2,.36,deep,cap-base,rz=azimuth)
        x,y,_=xyz(side*(half+.16),0,base)
        box(a,"chalk",x,y,base+.105,.50,deep+.14,.21,rz=azimuth)
        box(a,"stonework",x,y,spring-.075,.49,deep+.12,.14,rz=azimuth)
        box(a,"chalk",x,y,spring+.025,.54,deep+.16,.08,rz=azimuth)


def pantiles(a, corners, peaks, color_seed):
    # Each roof pitch carries tapered half-round terracotta tiles with visible overlap.
    ceramic=("tileA","tileC","tileB","tileA","tileC","tileB","ridge")
    for face,(l,r,lt,rt) in enumerate(peaks):
        l,r,lt,rt=(Vector(corners[k]) for k in (l,r,lt,rt))
        verts=[l,r,rt] if (rt-lt).length<.001 else [l,r,rt,lt]
        a.mesh(M["tileA"],verts,[tuple(range(len(verts)))])
        length=(r-l).length
        across=(r-l).normalized()
        mid=(l+r)*.5
        up=(lt+rt)*.5-mid
        rise=up.normalized()
        normal=across.cross(rise).normalized()
        if normal.z<0: normal.negate()
        low=(lt-l).dot(across)
        high=(rt-l).dot(across)
        rows=max(2,round(up.length/.48))
        cols=max(3,round(length/.33))
        for i in range(cols):
            u=length*(i+.5)/cols
            limit=1.
            if low>.001: limit=min(limit,(u-.07)/low)
            if length-high>.001: limit=min(limit,(length-u-.07)/(length-high))
            for j in range(rows):
                start=j/rows
                stop=min(limit,(j+1.035)/rows)
                if stop-start<.035:continue
                strips=[]
                for t,radius in ((start,.151),(stop,.127)):
                    center=l+across*u+up*t+normal*.025
                    strips.append([center+across*(math.cos(k*math.pi/5)*radius)+normal*(math.sin(k*math.pi/5)*radius) for k in range(6)])
                faces=[(k,k+6,k+7,k+1) for k in range(5)]
                a.mesh(M[ceramic[(i*73+j*17+face*13+color_seed)%len(ceramic)]],strips[0]+strips[1],faces,True)
        rod(a,"bronzeTrim",l,r,.09,sides=8)


def hanging_lantern(a,x,y,z):
    rod(a,"mahogany",(x,y,z-.06),(x,y,z-.47),.031,sides=6)
    disk(a,"bronzeTrim",x,y,z-.53,.16,.07,8)
    disk(a,"sunlight",x,y,z-.79,.128,.27,8)
    disk(a,"bronzeTrim",x,y,z-.83,.15,.055,8)
    for k in range(4):
        t=TAU*k/4+math.pi/4
        px=x+.129*math.cos(t);py=y+.129*math.sin(t)
        rod(a,"mahogany",(px,py,z-.81),(px,py,z-.49),.017,sides=5)


def pavilion(a):
    limestone_court(a,5.74,4.3)
    # Freestanding pavilion. The front and side openings reveal the furnished interior.
    box(a,"stonework",0,.45,.23,6.6,4.49,.30)
    box(a,"cream",0,.45,.405,6.51,4.40,.062)
    for y,az in ((-1.55,0),(2.43,math.pi)):
        for x in (-1.47,1.47):
            arch_portal(a,x,y,az,1.27,.42,1.92,3.40)
    for x,az in ((3.09,math.pi/2),(-3.09,-math.pi/2)):
        for y in (-.55,1.43):
            arch_portal(a,x,y,az,.83,.42,2.30,3.40)
    box(a,"chalk",0,.44,3.41,6.66,4.50,.17)
    box(a,"mahogany",0,.44,3.53,6.91,4.75,.09)
    corners=[(-3.63,-2.23,3.57),(3.63,-2.23,3.57),(3.63,3.11,3.57),(-3.63,3.11,3.57),
             (-.95,.44,5.41),(.95,.44,5.41)]
    pantiles(a,corners,[(0,1,4,5),(1,2,5,5),(2,3,5,4),(3,0,4,4)],2)
    for l,r in ((0,4),(1,5),(2,5),(3,4),(4,5)):rod(a,"ridge",corners[l],corners[r],.12,sides=10)
    stairs(a,0,-3.13,2.55,3)
    for x in (-1.47,1.47):
        table(a,x,.33,.53)
        hanging_lantern(a,x,-.17,3.37)
    for x,y in ((-4.22,-.29),(4.31,.29)):
        table(a,x,y,.52)
        parasol(a,x,y,1.25,1.99)
    for x,y in ((-2.53,-2.15),(2.57,-2.15),(-3.29,1.96),(3.44,2.36)):
        planter(a,x,y,.49)


def trattoria(a):
    limestone_court(a,5.88,4.41)
    # The large gabled dining room opens onto a terrace beneath a timber pergola.
    cx,front,back=-1.57,-.95,3.00
    box(a,"brick",cx,1,.20,5.41,4.12,.25)
    box(a,"cream",cx,1,.355,5.25,4.00,.07)
    for x in (cx-2.38,cx+2.38):
        box(a,"stonework",x,1.05,1.93,.34,4,3.07)
    box(a,"stonework",cx,2.97,1.94,5.04,.28,3.08)
    arch_portal(a,cx,front,0,2.14,.39,1.26,3.48,.49,"cream")
    for y in (front,back):
        polygon(a,"cream",[(cx-2.56,y,3.43),(cx+2.56,y,3.43),(cx,y,4.69)],[(0,1,2) if y==front else (2,1,0)])
    corners=[(cx-2.79,front-.31,3.43),(cx-2.79,back+.35,3.43),(cx,front-.31,4.80),(cx,back+.35,4.80),
             (cx+2.79,back+.35,3.43),(cx+2.79,front-.31,3.43)]
    pantiles(a,corners,[(0,1,2,3),(4,5,3,2)],3)
    for u,v in ((0,2),(5,2),(2,3),(1,3),(3,4)):
        rod(a,"ridge",corners[u],corners[v],.103,sides=10)
    box(a,"chalk",cx,front-.05,3.82,.49,.12,.51)
    box(a,"mahogany",cx,front-.13,3.82,.31,.08,.34)
    for x in (cx-.07,cx+.07):box(a,"gold",x,front-.18,3.82,.036,.035,.30)
    for x in (cx-1.45,cx+1.40):
        window(a,x,2.76,1.83,.79,1.42)
        table(a,x,.64,.44)
    box(a,"mahogany",cx,2.70,1.70,1.18,.16,2.64)
    for x in (cx-.27,cx+.27):
        box(a,"sunlight",x,2.60,1.91,.44,.052,1.45)
        box(a,"mahogany",x,2.55,1.91,.048,.038,1.48)
        box(a,"mahogany",x,2.53,1.71,.47,.044,.052)
    hanging_lantern(a,cx-1.28,-.70,3.18)
    hanging_lantern(a,cx+1.28,-.70,3.18)
    # Short cantilevered rafters project past the two rows of timber columns.
    for x in (1.16,4.18):
        for y in (-.95,1.01,2.96):
            box(a,"mahogany",x,y,1.56,.17,.18,2.88)
            box(a,"teak",x,y,.34,.29,.28,.40)
            rod(a,"teak",(x,y,2.44),(x+(1 if x<2 else -1)*.48,y,2.96),.072,sides=4)
        box(a,"mahogany",x,1,2.94,.20,4.67,.23)
    for i in range(13):
        y=-1.21+i*.366
        box(a,"teak",2.68,y,3.10,3.64,.13,.17,ry=.055)
    for x in (1.56,2.70,3.84):
        box(a,"bronzeTrim",x,1,3.18, .067,4.63,.063)
    table(a,2.58,1.77,.55)
    stairs(a,-1.52,-2.64,2.28,4)
    for x,y,r in ((1.13,-2.60,.49),(3.78,-1.59,.51),(4.42,.70,.44)):
        table(a,x,y,r)
        parasol(a,x,y,.99,1.98)
    for x,y in ((-3.84,-1.52),(-.08,-2.01),(4.53,1.93),(-4.43,1.15)):
        planter(a,x,y,.46)


def terrace_tiles(a,x,y,z,r):
    disk(a,"sandstone",x,y,z-.27,r,.29,40)
    disk(a,"stonework",x,y,z+.02,r*.97,.055,40)
    rings=max(2,round(r/.58))
    for row in range(rings):
        inner=r*.96*row/rings
        outer=r*.96*(row+1)/rings
        n=max(6,round(TAU*outer/.85))
        for j in range(n):
            start=(j+row*.46)*TAU/n+.009
            end=start+TAU/n-.018
            quad=[(x+rr*math.cos(t),y+rr*math.sin(t),z+.085) for rr,t in
                  ((inner+.013,start),(outer-.013,start),(outer-.013,end),(inner+.013,end))]
            polygon(a,("cream","stonework","linen")[(row*7+j*3+j//4)%3],quad,[(0,1,2,3)])


def terrace_lamp(a,x,y,z):
    disk(a,"bronzeTrim",x,y,z,.18,.10,12)
    rod(a,"mahogany",(x,y,z+.10),(x,y,z+.83),.10,.073)
    disk(a,"sunlight",x,y,z+.81,.135,.27,10)
    disk(a,"bronzeTrim",x,y,z+1.08,.147,.07,10)


def cafe(a):
    terrace_tiles(a,0,0,-.02,4.88)
    # The upper dining level steps down into two circular courts facing the coast.
    for x,y,r in [(-2.45,.82,2.21),(1.67,1.65,2.42)]:
        terrace_tiles(a,x,y,.35,r)
    stacks=[(-2.58,1.1,1.31,.43),(.83,2.05,1.52,.43),(3.31,.33,1.13,.43),
            (-1.75,-2.03,1.43,.06),(1.31,-2.32,1.18,.06)]
    for x,y,r,level in stacks:
        disk(a,"deck",x,y,level+.02,1.06,.095,16)
        furniture=Model("Dining set",a.collection)
        table(furniture,x,y,.58)
        for mat,(points,faces,shading) in furniture.geometry.items():
            a.mesh(mat,[(p[0],p[1],p[2]+level+.08) for p in points],faces)
        parasol(a,x,y,r,2.03+level)
        for j in range(3):
            theta=TAU*j/3+.8
            disk(a,"snow",x+.32*math.cos(theta),y+.32*math.sin(theta),.95+level,.135,.022,12)
        disk(a,"bronzeTrim",x+.15,y,.95+level,.095,.16,10)
        mound(a,"flower",x+.15,y,1.17+level,.13,.12,.11,7)
    box(a,"mahogany",-1.01,3.84,.77,2.12,.66,1.12)
    box(a,"chalk",-1.01,3.84,1.36,2.25,.77,.12)
    for k in range(5):
        disk(a,"snow",-1.63+k*.25,3.8,1.44,.081,.10,10)
    for j in range(12):
        angle=.12+j*.42
        planter(a,4.61*math.cos(angle),4.61*math.sin(angle),.43 if j%3 else .55)
    for x in (-.75,0,.75):box(a,"chalk",x,-4.60,.087,.68,.49,.14)


def deckchair(a,x,y,z=.24):
    box(a,"teak",x,y,z+.18,.66,1.66,.13)
    box(a,"snow",x,y-.20,z+.28,.60,1.16,.13)
    box(a,"linen",x,y+.50,z+.47,.60,.75,.14,rx=.50)
    for dx in (-.22,.22):
        for dy in (-.55,.55):box(a,"mahogany",x+dx,y+dy,z+.09,.09,.09,.20)
    box(a,"snow",x,y+.58,z+.57,.47,.24,.11,rx=.5)


def pool(a):
    box(a,"sandstone",0,0,.07,10.6,14.8,.38)
    box(a,"linen",0,0,.25,10.32,14.50,.085)
    for row in range(16):
        for side in (-1,1):
            box(a,("cream","linen","stonework")[row%3],side*3.85,-6.79+row*.88,.30,2.09,.86,.03)
    box(a,"basin",0,-.50,.32,4.97,11.03,.08)
    box(a,"water",0,-.50,.374,4.77,10.83,.035)
    for k in range(3):
        x=(k-1)*1.17
        box(a,"basin",x,-.57,.397,.085,9.62,.008)
        for sign in (-1,1):
            box(a,"basin",x,-.57+sign*4.78,.398,.47,.075,.010)
    for i in range(-7,8):
        box(a,"poolglass",i*.317,-.5,.394,.014,10.77,.003)
    for j in range(33):
        box(a,"poolglass",0,-5.79+j*.33,.394,4.71,.012,.003)
    for side in (-1,1):
        box(a,"chalk",side*2.55,-.50,.37,.22,11.22,.14)
        box(a,"chalk",0,-.50+side*5.53,.37,5.27,.24,.14)
        for y in (-4.56,-2.49,-.42,1.65,3.72):deckchair(a,side*3.68,y,.34)
        for y in (-6.30,5.86):planter(a,side*4.32,y,.52)
    for i in range(4):
        box(a,"shallow",0,-5.68+i*.24,.401,2.91-i*.37,.20,.014)
    stairs(a,0,-7.67,2.97,4)
    # A linen canopy collected around four posts and a cushioned bench beneath it.
    for x in (-1.81,1.81):
        for y in (3.99,6.79):
            rod(a,"teak",(x,y,.32),(x,y,3.28),.093)
            a.lathe(M["snow"],(x,y,.39),[(.20,0),(.09,.87),(.16,1.51),(.35,2.80)],10)
            torus(a,"gold",x,y,1.27,.105,.028,12)
    apex=(.03,5.45,4.19)
    corners=[(-2.01,3.74,3.10),(2.01,3.74,3.10),(2.01,6.99,3.10),(-2.01,6.99,3.10)]
    for j,p in enumerate(corners):
        nxt=corners[(j+1)%4]
        polygon(a,"snow" if j%2 else "linen",[p,nxt,apex],[(0,1,2)])
        rod(a,"cream",p,apex,.040)
        rod(a,"snow",p,nxt,.067)
    box(a,"teak",0,6.01,.62,2.93,.92,.28)
    box(a,"snow",0,5.93,.83,2.93,.88,.16)
    box(a,"linen",0,6.35,1.13,2.99,.16,.52)
    for x in (-.82,0,.82):box(a,"cream",x,6.19,1.12,.55,.22,.40,rx=-.20)
    for xx,yy in ((-.75,-5.99),(.0,-5.99),(2.28,-2.72),(2.28,-1.92)):
        along_x=xx>2
        tx,ty=(xx+.41,yy) if along_x else (xx,yy+.47)
        rod(a,"iron",(xx,yy,.39),(xx,yy,.95),.038)
        rod(a,"iron",(xx,yy,.95),(tx,ty,.95),.038)
        rod(a,"iron",(tx,ty,.95),(tx,ty,.39),.038)


def film_frame(a):
    # Rectify the dusk film still from the user's reference onto the physical screen.
    # Its small color palette is baked into the same vertex-color mesh as the furniture.
    import numpy as np
    ref=bpy.data.images.load(str(HERE/"references"/"autumn-amenities.png"),check_existing=True)
    width,height=ref.size
    pixels=np.empty(width*height*4,dtype=np.float32)
    ref.pixels.foreach_get(pixels)
    pixels=pixels.reshape(height,width,4)
    corners=np.array([[727,201],[907,229],[912,123],[727,99]],float)
    corners*=np.array([width/1536,height/1024])
    matrix=[]
    for (u,v),(px,py) in zip(((0,0),(1,0),(1,1),(0,1)),corners):
        matrix.extend(((u,v,1,0,0,0,-u*px,-v*px),(0,0,0,u,v,1,-u*py,-v*py)))
    homography=np.append(np.linalg.solve(matrix,corners.reshape(-1)),1).reshape(3,3)
    nx,ny=80,40
    vv,uu=np.mgrid[0:ny,0:nx]
    coords=homography@np.stack(((uu.ravel()+.5)/nx,(vv.ravel()+.5)/ny,np.ones(nx*ny)))
    px,py=np.rint(coords[:2]/coords[2]).astype(int)
    colors=pixels[height-1-py,px,:3]
    # Median-cut in perceptual space gives the tiny bright sun its own color.
    perceptual=np.sqrt(np.maximum(0,colors))
    groups=[np.arange(len(colors))]
    for level in range(6):
        halves=[]
        for ids in groups:
            channel=int(np.argmax(np.ptp(perceptual[ids],axis=0)))
            ordered=ids[np.argsort(perceptual[ids,channel])]
            halves.extend(np.array_split(ordered,2))
        groups=halves
    for j,ids in enumerate(groups):
        paint=bpy.data.materials.new(f"Film still {j:02d}")
        paint.diffuse_color=(*colors[ids].mean(axis=0),1)
        points=[];faces=[]
        for k in ids:
            x=-3.51+int(k%nx)*7.02/nx
            z=1.39+int(k//nx)*3.38/ny
            n=len(points)
            points.extend(((x,2.49,z),(x+7.02/nx,2.49,z),(x+7.02/nx,2.49,z+3.38/ny),(x,2.49,z+3.38/ny)))
            faces.append((n,n+1,n+2,n+3))
        a.mesh(paint,points,faces)


def cinema(a):
    disk(a,"sandstone",0,0,-.15,5.8,.32)
    disk(a,"brick",0,0,.16,5.60,.09)
    for x in (-3.71,3.71):
        rod(a,"mahogany",(x,2.68,.24),(x,2.68,4.79),.16)
        rod(a,"mahogany",(x,3.83,.27),(x,2.72,3.76),.10)
    box(a,"gold",0,2.72,3.05,7.60,.20,4.02)
    box(a,"screen",0,2.57,3.05,7.33,.08,3.75)
    film_frame(a)
    for row,count in enumerate((2,3,3)):
        for col in range(count):
            x=(col-(count-1)/2)*(2.18 if count==3 else 2.47)
            y=1.11-row*1.71-.070*x*x
            disk(a,"teak",x,y+.12,.67,.32,.091,14)
            rod(a,"iron",(x,y+.12,.25),(x,y+.12,.70),.06)
            disk(a,"sunlight",x,y+.12,.79,.082,.17,9)
            for side in (-1,1):
                xx=x+side*.63;angle=side*.18
                box(a,"navy",xx,y,.52,.65,.67,.39,rz=angle)
                box(a,"slateA",xx,y+.01,.73,.57,.60,.14,rz=angle)
                box(a,"slateA",xx,y-.28,.89,.71,.16,.52,rx=-.12,rz=angle)
                for dx in (-.29,.29):box(a,"screen",xx+dx,y,.76,.10,.61,.24,rz=angle)
    for j in range(14):
        angle=TAU*j/14
        x=5.35*math.cos(angle);y=5.35*math.sin(angle)
        if y<3.5:terrace_lamp(a,x,y,.24)
        if j%3==0 and abs(x)>3.5:planter(a,x*.94,y*.94,.45)


def bell_tent(a,x,y,r,h):
    disk(a,"teak",x,y,.02,r*1.10,.22,24)
    n=24
    peak=(x,y,h)
    for i in range(n):
        if i in (16,17,18,19):continue
        angle=i*TAU/n;end=(i+1)*TAU/n
        ring=lambda t,f,z:(x+r*f*math.cos(t),y+r*f*math.sin(t),z)
        profile=((1,.25),(.95,.88),(.56,h*.52),(.22,h*.83))
        verts=[ring(t,f,z) for f,z in profile for t in (angle,end)]+[peak]
        faces=[(j,j+1,j+3,j+2) for j in (0,2,4)]+[(6,7,8)]
        polygon(a,("linen","snow","cream","snow")[i%4],verts,faces)
        if i%3==0:
            rod(a,"cream",verts[2],ring(angle,1.23,.10),.022)
            rod(a,"bronzeTrim",ring(angle,1.23,.03),ring(angle,1.23,.19),.037)
    # Both entrance panels gather at the sides and separate over the bed.
    for s in (-1,1):
        panel=[(x,y-r*.19,h*.86),(x+s*r*.71,y-r*.70,h*.40),(x+s*r*.83,y-r*.71,.26),
               (x+s*r*.48,y-r*.84,.26),(x+s*r*.48,y-r*.78,h*.33)]
        polygon(a,"snow" if s<0 else "linen",panel,[(0,1,4),(1,2,3,4)])
        rod(a,"gold",panel[0],panel[4],.027)
        rod(a,"gold",panel[4],panel[3],.026)
    rod(a,"mahogany",(x,y,.25),(x,y,h+.14),.050)
    box(a,"teak",x,y-.12,.45,r*1.05,r*.91,.28)
    box(a,"cream",x,y-.16,.63,r*.99,r*.88,.15)
    for s in (-1,1):box(a,"linen",x+s*r*.23,y+r*.06,.76,r*.38,r*.26,.13)
    terrace_lamp(a,x+r*.78,y-r*.79,.23)


def camp(a):
    terrace_tiles(a,0,0,-.04,5.48)
    for x,y,r,h in [(-3.45,-.20,1.79,3.38),(.0,3.12,2.12,4.12),(3.38,-.30,1.76,3.41)]:
        bell_tent(a,x,y,r,h)
    hearth=(.05,-1.56)
    x,y=hearth
    terrace_tiles(a,x,y,.01,1.66)
    torus(a,"sandstone",x,y,.28,.71,.16,24)
    for j in range(6):
        t=j*TAU/6
        xx=x+.28*math.cos(t);yy=y+.28*math.sin(t)
        rod(a,"mahogany",(xx-.17,yy-.11,.26),(xx+.18,yy+.11,.33),.061)
        a.lathe(M["sunlight" if j%2 else "gold"],(xx,yy,.29),[(.16,0),(.11,.29),(.013,.50+j*.035)],8)
    for j in range(5):
        t=j*TAU/5+.49
        xx=x+1.48*math.cos(t);yy=y+1.48*math.sin(t);angle=t-math.pi/2
        for u in (-.17,0,.17):
            box(a,"teak",xx+u*math.cos(angle),yy+u*math.sin(angle),.49,.15,.59,.09,rz=angle)
        for u in (-.18,0,.18):
            box(a,"deck",xx+.31*math.cos(t)+u*math.cos(angle),yy+.31*math.sin(t)+u*math.sin(angle),.77,.15,.11,.58,rz=angle)
        for u in (-.18,.18):
            for v in (-.21,.21):
                cx=xx+u*math.cos(angle)+v*math.cos(t)
                cy=yy+u*math.sin(angle)+v*math.sin(t)
                rod(a,"mahogany",(cx,cy,.08),(cx,cy,.47),.036,sides=6)
    stairs(a,0,-5.63,1.94,3)
    for x,y in [(-4.20,-2.71),(3.82,-2.85),(-2.47,3.48),(2.25,3.56)]:planter(a,x,y,.43)


def solar_panel(a,x,y,z,w,d):
    slope=.22
    center=Vector((x,y,z))
    rot=Euler((slope,0,0)).to_matrix()
    def point(dx,dy,dz):return center+rot@Vector((dx,dy,dz))
    box(a,"chalk",x,y,z,w+.18,d+.17,.14,rx=slope)
    for row in range(4):
        for col in range(5):
            p=point(w*((col+.5)/5-.5),d*((row+.5)/4-.5),.080)
            box(a,"slateA" if (row+col)%4==0 else "navy",*p,w/5-.031,d/4-.028,.025,rx=slope)
    for k in (1,2):
        # Fine silver busbars catch sunlight across all the individual cell columns.
        for col in range(5):
            dx=w*((col+k/3)/5-.5)
            rod(a,"shutter",point(dx,-d*.49,.10),point(dx,d*.49,.10),.009,sides=4)


def station(a):
    box(a,"stonework",0,0,0,12.38,8.69,.39)
    for x,y in [(-3.71,-1.06),(-1.37,-.61),(1.47,-1.35),(3.57,-.22)]:
        box(a,"chalk",x,y,.96,2.12,2.66,1.66)
        box(a,"shell",x,y,1.83,2.26,2.79,.18,rx=.20)
        solar_panel(a,x,y,2.01,1.95,2.55)
        window(a,x,y-1.34,.99,.91,.91)
    for x in (-.95,.25):
        disk(a,"shutter",x,1.95,.22,.45,1.83,24)
        torus(a,"chalk",x,1.95,1.82,.46,.043,24)
        mound(a,"slateC",x,1.95,2.07,.45,.45,.14,16)
    for j in range(2):
        x=-1.08+j*.40
        rod(a,"iron",(x,2.01,1.74),(x,2.01,2.70),.11)
        rod(a,"shutter",(x,2.01,2.70),(x+2.45,2.01,2.70),.11)
        rod(a,"iron",(x+2.45,2.01,2.70),(x+2.45,2.01,1.37),.11)
    box(a,"slateC",4.65,.92,.75,1.31,1.35,1.19)
    for k in range(6):box(a,"shutter",4.65,.23,.40+k*.12,1.12,.05,.059)
    for x,y,h in [(-4.91,2.18,6.12),(.18,3.04,6.90),(4.80,2.22,5.58)]:
        disk(a,"shell",x,y,.16,.53,.38)
        rod(a,"chalk",(x,y,.49),(x,y,h),.22,.12,14)
        mound(a,"snow",x,y,h,.27,.51,.28)
        for j in range(3):
            angle=j*TAU/3+.25*x
            dx=math.cos(angle);dz=math.sin(angle)
            face=[(x,y-.46,h),(x+dx*.81-dz*.24,y-.51,h+dz*.81+dx*.24),
                  (x+dx*2.30,y-.46,h+dz*2.30),(x+dx*.85+dz*.07,y-.39,h+dz*.85-dx*.07)]
            back=[(px,py+.064,pz) for px,py,pz in face]
            polygon(a,"chalk",face+back,[(3,2,1,0),(4,5,6,7)]+
                    [(j,(j+1)%4,(j+1)%4+4,j+4) for j in range(4)])
        mound(a,"cream",x,y-.48,h,.21,.19,.21)
    stairs(a,0,-4.52,1.84,3)
    for x in (-4.98,4.93):planter(a,x,-3.32,.45)


def basins(a):
    box(a,"stonework",0,0,.01,14.3,10.4,.32)
    for x,y,r,h in [(-3.20,1.18,2.86,2.03),(2.48,1.33,2.46,2.66),(.70,-2.56,2.02,1.70)]:
        top=.17+h
        disk(a,"chalk",x,y,.17,r,h)
        torus(a,"basin",x,y,top-.12,r,.11,48)
        disk(a,"basin",x,y,top,r*.96,.04)
        disk(a,"water",x,y,top+.041,r*.89,.012)
        for j in range(3):torus(a,"poolglass",x,y,top+.055,r*(.37+.20*j),.016,40)
        torus(a,"chalk",x,y,top+.10,r,.085,48)
        torus(a,"teak",x,y,top+.52,r,.033,48)
        for j in range(20):
            t=j*TAU/20
            xx=x+r*math.cos(t);yy=y+r*math.sin(t)
            rod(a,"iron",(xx,yy,top+.10),(xx,yy,top+.52),.024)
            if j%2==0:rod(a,"slateB",(xx,yy,.17),(xx,yy,top-.11),.055)
        disk(a,"shutter",x,y,top+.06,r*.15,.25,20)
        disk(a,"chalk",x,y,top+.30,r*.18,.10,20)
        for offset in (-.17,.17):
            box(a,"iron",x+r*.49,y+offset,top+.40,r+.04,.08,.12)
            for j in range(5):
                xx=x+j*r*.25
                rod(a,"slateB",(xx,y+offset,top+.45),(xx,y+offset,top+.87),.025)
            rod(a,"teak",(x,y+offset,top+.87),(x+r,y+offset,top+.87),.033)
        for j in range(12):
            box(a,"cream",x+r*(j+.5)/12,y,top+.48,r/12-.022,.40,.055)
    box(a,"chalk",-4.09,-2.70,1.1,2.91,2.76,1.88)
    box(a,"snow",-4.09,-2.70,2.10,3.11,2.96,.18)
    box(a,"slateB",-4.18,-2.60,2.27,1.57,.80,.24,rx=.12)
    for x in (-4.84,-3.38):window(a,x,-4.10,1.16,.55,1.07)
    for x in (-5.90,5.83):disk(a,"slateC",x,2.98,.17,.38,1.73,18)
    stairs(a,-3.41,-4.75,1.54,3)


def gazebo(a):
    disk(a,"stonework",0,0,.02,2.20,.39,12)
    for j in range(8):
        t=j*TAU/8
        rod(a,"chalk",(1.8*math.cos(t),1.8*math.sin(t),.39),(1.8*math.cos(t),1.8*math.sin(t),2.84),.095)
    a.lathe(M["slateB"],(0,0,2.84),[(2.19,0),(1.43,.53),(.32,1.36),(.07,1.51)],8)
    for j in range(8):
        t=j*TAU/8
        for k in range(7):
            angle=t+.08*k
            mound(a,"hedge",4.35*math.cos(angle),3.64*math.sin(angle),.48,.51,.42,.47)
            if k%2==0: mound(a,"flower",3.65*math.cos(angle),2.98*math.sin(angle),.29,.24,.21,.24)


def ferry(a):
    rings=[]
    for x,width,h in [(-2.90,.28,.28),(-2.52,.83,.35),(-1.77,.94,.42),(1.67,.92,.44),(2.47,.63,.59),(2.93,.08,.82)]:
        rings.append([(x,-width,h),(x,-width*.83,-.10),(x,-width*.35,-.29),(x,width*.35,-.29),(x,width*.83,-.10),(x,width,h)])
    a.rings(M["navy"],rings,True,False)
    for side in (-1,1):
        lip=[v[0 if side<0 else -1] for v in rings]
        for p,q in zip(lip,lip[1:]):rod(a,"chalk",p,q,.083)
    box(a,"teak",0,0,.44,4.55,1.59,.14)
    box(a,"chalk",-.09,0,.89,3.78,1.44,.79)
    for side in (-1,1):
        for i in range(5):
            box(a,"window",-1.49+i*.69,side*.729,1.04,.49,.055,.43)
    box(a,"tileB",-.09,0,1.40,4.05,1.71,.16)
    box(a,"sunlight",.70,0,1.53,.33,.51,.11)
    for side in (-1,1):
        rod(a,"iron",(1.84,side*.73,.59),(2.61,side*.33,.79),.027)


BUILDERS = {
    "CrescentMansion":crescent_mansion,
    "Lighthouse":lighthouse, "BlueVilla":villa, "RedBarn":barn, "SeaPavilion":pavilion,
    "IslandTrattoria":trattoria, "CafeTerrace":cafe, "PoolCourt":pool, "OutdoorCinema":cinema, "TentCamp":camp,
    "WindStation":station, "BlueBasins":basins, "GardenGazebo":gazebo, "Ferry":ferry,
}


def flower_borders(model, name):
    # Flower beds frame the foundations, leaving the entrances and stairs open.
    plan = {
        "BlueVilla": [(-4.1,-4.05,1.42),(4.45,-3.94,1.28)],
        "CrescentMansion": [(-4.48,-3.65,1.10),(4.48,-3.65,1.1)],
        "SeaPavilion": [(-3.65,-3.47,.92),(3.52,-3.53,.87)],
        "IslandTrattoria": [(-4.01,-3.11,.92),(4.25,-3.13,.80)],
        "Lighthouse": [(-2.23,-1.97,1.12),(2.44,-1.68,.98),(-2.81,.72,.92)],
        "RedBarn":[(-5.11,-.78,.60),(4.82,-1.06,.60)],
    }
    rng=random.Random(1001+sum(map(ord,name)))
    for x,y,r in plan.get(name,[]):
        blue = name in ("BlueVilla","CrescentMansion")
        for _ in range(round(14*r)):
            theta=rng.random()*TAU
            reach=rng.random()**.5
            xx=x+r*reach*math.cos(theta)
            yy=y+r*.56*reach*math.sin(theta)
            h=.27+.36*(1-reach)+rng.random()*.17
            mound(model,rng.choice(("leaf","deepLeaf","shoot")),xx,yy,h,.28,.25,.24,8)
            petal=rng.choice(("hydrangea","petalLilac","hydrangea") if blue else ("foxglove","marigold","snow"))
            for j in range(5):
                a=j*TAU/5
                mound(model,petal,xx+.11*math.cos(a),yy+.11*math.sin(a),h+.16+rng.random()*.07,
                      .092,.088,.084,6)


def finish_index(key):
    if key in ("water","shallow","poolglass","basin"): return 1
    if key=="sunlight": return 2
    if key in ("slateA","slateB","slateC","tileA","tileB","tileC","ridge","stonework","sandstone","brick"): return 3
    if key in ("shell","cream","lanternRed"): return 4
    return 0


def bake_mesh(name, collection, model, finishes):
    # Each material patch owns its vertices, so a point-domain paint layer preserves sharp trim.
    vertices, faces, smooth, colors, channels = [], [], [], [], []
    for mat,(points,patch,shade) in model.geometry.items():
        offset=len(vertices)
        vertices.extend(points)
        faces.extend([tuple(offset+i for i in face) for face in patch])
        smooth.extend(shade)
        colors.extend([tuple(mat.diffuse_color)]*len(points))
        key=mat.name.split(" · ")[-1]
        channels.extend([finish_index(key)]*len(patch))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    for mat in finishes: mesh.materials.append(mat)
    mesh.polygons.foreach_set("use_smooth",smooth)
    mesh.polygons.foreach_set("material_index",channels)
    # Local metre-scale box mapping also covers the sides of steps and cornices.
    uv=mesh.uv_layers.new(name="Surface metres")
    texcoords=[0.]*(2*len(mesh.loops))
    for face in mesh.polygons:
        if face.material_index < 3: continue
        normal=face.normal
        axis=max(range(3),key=lambda j:abs(normal[j]))
        period=1.35 if face.material_index==3 else 1.85
        for loop in face.loop_indices:
            p=vertices[mesh.loops[loop].vertex_index]
            u,v=((p[1],p[2]),(p[0],p[2]),(p[0],p[1]))[axis]
            texcoords[2*loop]=u/period
            texcoords[2*loop+1]=v/period
    uv.uv.foreach_set("vector",texcoords)
    tint=mesh.color_attributes.new(name="Pigment",type="BYTE_COLOR",domain="POINT")
    tint.data.foreach_set("color",[v for c in colors for v in c])
    mesh.color_attributes.active_color=tint
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    obj.asset_mark()
    return obj


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.scene.view_settings.view_transform="Standard"
    collection=bpy.data.collections.new("Autumn architecture")
    bpy.context.scene.collection.children.link(collection)
    # Avoid allocating authoring palette shaders in the export; polygon pigments carry the colors.
    for k,rgb in PALETTE.items(): M[k]=material(k,rgb)
    finishes=[]
    for name,rough,metal in [("Painted timber",.73,.0),("Water and enamel",.24,.08),("Lantern glass",.32,0.),
                             ("Tiles and cut stone",.77,0.),("Painted plaster",.84,0.)]:
        mat=material(name,"ffffff",rough,metal)
        shader=next(n for n in mat.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
        vc=mat.node_tree.nodes.new("ShaderNodeVertexColor")
        vc.layer_name="Pigment"
        mat.node_tree.links.new(vc.outputs["Color"],shader.inputs["Base Color"])
        if name=="Lantern glass":
            # glTF cannot represent a vertex attribute on its emissive channel.
            # Use the actual lamp pigment for a warm Blender and web export.
            shader.inputs["Emission Color"].default_value=M["sunlight"].diffuse_color
            shader.inputs["Emission Strength"].default_value=1.55
        relief={"Tiles and cut stone":("limestone-nor_gl.jpg",.46),"Painted plaster":("plaster-nor_gl.jpg",.25)}.get(name)
        if relief:
            path=HERE.parent/"public"/"textures"/relief[0]
            image=bpy.data.images.load(str(path),check_existing=True)
            image.colorspace_settings.name="Non-Color"
            image.pack()
            bitmap=mat.node_tree.nodes.new("ShaderNodeTexImage")
            bitmap.image=image
            normal=mat.node_tree.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value=relief[1]
            mat.node_tree.links.new(bitmap.outputs["Color"],normal.inputs["Color"])
            mat.node_tree.links.new(normal.outputs["Normal"],shader.inputs["Normal"])
        finishes.append(mat)
    objects=[]
    for name,builder in BUILDERS.items():
        model=Model(name,collection)
        builder(model)
        flower_borders(model,name)
        objects.append(bake_mesh(name,collection,model,finishes))
    glb=HERE.parent/"public"/"models"/"autumn-landmarks.glb"
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format="GLB",collection=collection.name,export_animations=False,export_vertex_color="ACTIVE")
    for i,obj in enumerate(objects):
        obj.location=((i%4-1.5)*18,(1-i//4)*19,0)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                # Vertex pigments match glTF. Workbench stays responsive on ordinary GPUs.
                space.shading.type="SOLID"
                space.shading.color_type="VERTEX"
                space.shading.light="STUDIO"
                space.shading.studio_light="paint.sl"
                space.shading.show_shadows=False
                space.shading.show_cavity=False
                space.overlay.show_floor=False
                rv=area.spaces.active.region_3d
                rv.view_distance=68
                rv.view_location=(0,0,1)
                rv.view_rotation=Euler((math.radians(50),0,math.radians(-14))).to_quaternion()
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/"autumn-landmarks.blend"),compress=True)


if __name__ == "__main__":
    build()
