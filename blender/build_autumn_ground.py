"""Editable islands, raised meadow and reed beds, stone paths and split coastal limestone."""
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"blender"))
from autumn_rock_material import apply_rock_material
TAU = 2 * math.pi


def mix(a, b, t):
    return tuple(x+(y-x)*t for x, y in zip(a, b))


def smooth(a, b, x):
    u = max(0., min(1., (x-a)/(b-a)))
    return u*u*(3-2*u)


def color(code):
    values = [int(code[n:n+2],16)/255 for n in (0, 2, 4)]
    return tuple(c/12.92 if c < .04045 else ((c+.055)/1.055)**2.4 for c in values)


def tone(rgb, f):
    return tuple(max(0, min(1, c*f)) for c in rgb)


def material(name, base, roughness=.87, colored=True, relief=None):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*base, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    if colored:
        attr = mat.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Pigment"
        mat.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    if relief:
        image=bpy.data.images.load(str(ROOT/'public'/'textures'/relief[0]),check_existing=True)
        image.colorspace_settings.name='Non-Color'
        image.pack()
        scan=mat.node_tree.nodes.new('ShaderNodeTexImage')
        scan.image=image
        normal=mat.node_tree.nodes.new('ShaderNodeNormalMap')
        normal.inputs['Strength'].default_value=relief[1]
        mat.node_tree.links.new(scan.outputs['Color'],normal.inputs['Color'])
        mat.node_tree.links.new(normal.outputs['Normal'],bsdf.inputs['Normal'])
    return mat


class Geometry:
    def __init__(self):
        self.vertices, self.faces, self.tones = [], [], []

    def vertex(self, x, z, y, rgb):
        self.vertices.append((x,-z,y))
        self.tones.append((*rgb, 1))
        return len(self.vertices)-1

    def write(self, name, collection, mat, smooth_shading=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        mesh.polygons.foreach_set('use_smooth',[smooth_shading]*len(mesh.polygons))
        mesh.materials.append(mat)
        attr = mesh.color_attributes.new('Pigment','BYTE_COLOR','POINT')
        attr.data.foreach_set('color',[v for c in self.tones for v in c])
        mesh.color_attributes.active_color = attr
        uv = mesh.uv_layers.new(name="Metres")
        uv.uv.foreach_set('vector',[v for lp in mesh.loops for v in
            (self.vertices[lp.vertex_index][0]*.32, self.vertices[lp.vertex_index][1]*.32)])
        obj = bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        obj.asset_mark()
        return obj

    def box(self,x,z,y,l,w,h,a,rgb):
        c,s=math.cos(a),math.sin(a)
        first=len(self.vertices)
        for dz in (0,h):
            for u,v in ((-l/2,-w/2),(l/2,-w/2),(l/2,w/2),(-l/2,w/2)):
                self.vertex(x+c*u-s*v,z+s*u+c*v,y+dz,rgb)
        for face in ((0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
            self.faces.append(tuple(first+j for j in face))


def build_terrain(layout, collection):
    ochre, moss, meadow = map(color, ("bc7e3d","64522c","958242"))
    sand, humus, rock = map(color, ("ffe0b9","80532d","aa8e89"))
    waterbed, sedge = map(color, ("685d36","d99532"))
    grade, wet = Geometry(), Geometry()
    cover=[]
    grass_sites=[s for s in layout['landmarks'] if s['asset'] in ('villa','barn','garden','pavilion')]
    for grid in layout["grids"]:
        nx,nz,spacing = grid["nx"],grid["nz"],grid["spacing"]
        data=grid["samples"]
        base=len(grade.vertices)
        water_index={}
        for j in range(nz):
            for i in range(nx):
                k=j*nx+i
                h,edge,lake,sandy=data[4*k:4*k+4]
                x,z=grid['x0']+i*spacing,grid['z0']+j*spacing
                fleck=math.cos(x*1.3+z*.55)
                patch=.5+.21*math.sin(x*.27+z*.13)+.17*math.sin(z*.43-x*.12)+.085*fleck
                # The banks are ochre and rust. Near the houses the grass is mown and olive.
                nearest=min(math.hypot(x-s['x'],z-s['z'])-s['radius'] for s in grass_sites)
                lawn=1-smooth(1.4,6.9,nearest)
                turf=mix(moss,meadow,smooth(.15,.81,patch))
                dry_grass=mix(color("905a2c"),ochre,smooth(.16,.72,patch))
                dry_grass=mix(dry_grass,color("dc9d53"),.54*smooth(.56,.91,patch)*smooth(.9,2.45,h))
                soil=mix(dry_grass,turf,lawn*.82+.14*(1.-lawn)*smooth(.48,.83,patch))
                substrate=mix(rock,sand,.28+.72*sandy)
                # A wind-scuffed transition breaks up the edge of the grassy foredune.
                dune_edge=.68*math.sin(x*.72+z*.26)+.41*math.sin(z*.95-x*.47)
                bank=smooth(-.15,1.38+3.95*sandy,edge+dune_edge*(.49-.34*sandy))
                ground=mix(substrate,soil,bank)
                marsh=mix(waterbed,sedge,smooth(-.6,.8,lake))
                marsh=mix(marsh,humus,.14+.36*patch)
                ground=mix(marsh,ground,smooth(1.6,6.8,lake))
                if edge<0:
                    # Shallow detached reef clusters sit above a continuous pale shelf.
                    shelf=mix(color('f0d6af'),color('a0bda7'),smooth(.8,11.,-edge))
                    ripple=math.sin(3.22*z+1.39*x+.85*math.sin(x*.81+z*.39))
                    shelf=tone(shelf,1.+.045*ripple*sandy)
                    ground=mix(ground,shelf,smooth(.04,1.85,-edge))
                grain=.94+.065*math.sin(x*.98+z*1.25)+.022*math.sin(x*2.6-z*.73)
                wet_sand=.85+.15*smooth(-.2,.9,h)
                grade.vertex(x,z,h,tone(ground,grain*wet_sand))
                cover.append(bank)
                if grid['id']=='main' and lake<2.:
                    deep=smooth(-.15,2.5,-lake)
                    blue=mix(color('66817f'),color('30769c'),deep*.84+.16)
                    water_index[k]=wet.vertex(x,z,layout['lakeLevel'],tone(blue,.94+patch*.12))
        for j in range(nz-1):
            for i in range(nx-1):
                k=j*nx+i
                ids=(k,k+nx,k+nx+1,k+1)
                if max(data[4*v+1] for v in ids)>-13.6:
                    grade.faces.append(tuple(base+v for v in ids))
                if all(v in water_index for v in ids):
                    wet.faces.append(tuple(water_index[v] for v in ids))
    surface=grade.write("AutumnGround",collection,material("Loam, sand & rush banks",ochre))
    biomes=surface.data.attributes.new(name='_ground_cover',type='FLOAT',domain='POINT')
    biomes.data.foreach_set('value',cover)
    wet.write("MarshWater",collection,material("Lagoon reflections",waterbed,.22))


def build_jointed_outcrop(stone,tufts,block,rng):
    """Inclined, parted bedrock with wave-cut ledges and detached talus from the same seam."""
    x,z,heading,wide,deep,top,seed=block
    cs,sn=math.cos(heading),math.sin(heading)
    tint=color(rng.choice(("d5c6bb","e6d9cc","bfb2b7","decbbe","bdb1b2")))
    soil=color("92753a")
    lean=.45+.24*math.sin(.14*x+.31*z)+rng.uniform(-.10,.10)
    shear=rng.uniform(-.19,.17)
    # Angular faces meet along softly broken arrises. Subdivision leaves room for
    # a branching diagonal cleft to continue across more than one side of a slab.
    profile=[(-.92,-.39),(-.66,-.83),(-.16,-1.0),(.54,-.93),(.95,-.47),
             (1.,.16),(.62,.78),(-.25,.89),(-.89,.52)]
    profile=[(u*rng.uniform(.86,1.05),v*rng.uniform(.89,1.08)) for u,v in profile]
    rim=[]
    for j,(u,v) in enumerate(profile):
        un,vn=profile[(j+1)%len(profile)]
        divisions=2 if z< -54 else 4
        for k in range(divisions):
            f=k/divisions
            rim.append((u+(un-u)*f,v+(vn-v)*f))
    n=len(rim)
    def point(u,v,h):
        return (x+cs*u-sn*v,z+sn*u+cs*v,h)
    def slab(shift,landward,scale,height,root,chip):
        outline=rim[::2] if chip else rim
        n=len(outline)
        base=len(stone.vertices)
        split1=rng.uniform(.28,.43); split2=rng.uniform(.60,.75)
        layers=[(-.09,.99),(.04,1.11),(.16,1.02),(split1-.025,.95),(split1,.88),
                (split1+.030,.99),(.52,.94),(split2-.022,.88),(split2,.84),
                (split2+.027,.92),(.84,.86),(.94,.78),(1.,.64)]
        if chip: layers=[layers[i] for i in (0,1,3,4,5,9,11,12)]
        offset=rng.random()*TAU
        tilt=rng.uniform(.11,.25)
        peaks=[]
        for row,(t,r) in enumerate(layers):
            band=(t==split1 or t==split2)
            for j,(u,v) in enumerate(outline):
                angle=TAU*j/n
                face=max(0.,-v)
                groove=u-(.03+.21*math.sin(offset)+.38*t)
                crack=math.exp(-(groove/.108)**2)*face*smooth(.05,.29,t)
                runnel=.074*math.cos(4*angle+.85*t+offset)+.035*math.cos(8*angle-2*t)
                local=r+runnel-.19*crack
                uu=(u*local+lean*(t-.18))*wide*scale+shift
                vv=(v*local+.58*t-.21+shear*u*t)*deep*scale+landward
                high=root+height*t+(u*(.075+.11*lean)+v*.15)*height*smooth(0,.32,t)
                # The two bedding planes dip through the face and emerge at its
                # sides. They lose their definition near the weathered crown.
                high+=height*(u*tilt+.041*math.sin(2*angle+offset))*math.sin(math.pi*max(0,t))
                high+=height*(.044*math.sin(angle*3+offset)+.028*math.sin(angle*5+3*t))*(.45+.55*t)
                if band: high-=.026*height*crack
                mineral=mix(color("968a92"),tint,.32+.68*smooth(-.16,.72,t))
                pigment=mix(mineral,soil,.58*smooth(.85,1.,t)*smooth(.03,.70,v)) if not chip else mineral
                cleft=face*(.30+.70*smooth(-.4,.45,math.sin(2*angle+.8*offset)))
                lum=(.72+.28*smooth(.04,1.09,high))*(1.-.36*crack)*(1.-.33*cleft if band else 1.)
                lum*=.94+.053*math.sin(3*angle+offset)+.025*math.cos(9*angle+2*t)
                coords=point(uu,vv,high)
                stone.vertex(*coords,tone(pigment,lum))
                if row==len(layers)-1:peaks.append(coords)
        for j in range(len(layers)-1):
            for k in range(n):
                h=(k+1)%n
                stone.faces.append(tuple(base+m for m in (j*n+k,(j+1)*n+k,(j+1)*n+h,j*n+h)))
        lid=stone.vertex(sum(v[0] for v in peaks)/n,sum(v[1] for v in peaks)/n,
                         sum(v[2] for v in peaks)/n+height*.072,tone(tint,.96))
        first=base+(len(layers)-1)*n
        for k in range(n):stone.faces.append((first+(k+1)%n,first+k,lid))
        if not chip:
            for j in range(rng.randrange(3,9)):
                px,pz,py=peaks[rng.randrange(n//2,n-1)]
                grass_clump(tufts,rng,px,pz,py-.035,rng.uniform(.12,.33),color(rng.choice(("b98b3e","d6a24a","92722e"))),False)
    slab(0.,0.,1.,top+.47,-.53,False)
    # Fragments calved forward from a joint share the tilt and colour of their parent.
    for side in (-1,1):
        if rng.random()<.82:
            f=rng.uniform(.32,.62)
            slab(side*wide*rng.uniform(.41,.80),-deep*rng.uniform(.66,1.11),f,
                 max(.64,top*rng.uniform(.33,.61)),-.26,True)


def build_strand_plate(stone,tufts,bed,rng):
    """A tilted limestone plate, undercut by the water at its free seaward end."""
    x,z,heading,width,toe,run,crest,drift=bed
    tx,tz=math.cos(heading),math.sin(heading)
    def world(u,v,h):
        return (x+tx*u+tz*v,z+tz*u-tx*v,h)
    tint=color(rng.choice(("cec4bd","bdafb3","dfcebf","d9c6b2","c7bfc1")))
    inner=color("9d9190")
    # The end cheeks lean together, leaving actual finger-width diagonal joints.
    # Each station has one recessed shelf that tapers out before it crosses the face.
    fault=rng.uniform(.24,.68)
    hinge=rng.uniform(-.59,.43)
    rake=rng.uniform(.22,.62)
    fissure=rng.uniform(.05,.24)
    root=-.48
    depth=run-toe
    crossfall=rng.uniform(-.13,.12)
    columns=(-1,-.90,-.60,-.23,.14,.53,.87,1.)
    rows=[]
    for i,u in enumerate(columns):
        bevel=smooth(.82,1.,abs(u))
        top=crest+crest*(crossfall*u+.058*math.sin(4*u+fault))
        cut=fault+.17*u+.035*math.sin(4*u+crest)
        bite=.026+fissure*(1.-smooth(.14,.91,abs(u-hinge)))
        crown=run+.21*math.sin(2.2*u+1.7*fault)
        toe_at=toe+.27*math.sin(3*u+fault)-.13*u
        steps=[(toe_at+.09,root,0.),(toe_at-.07,.10+.15*u,.08),
               (toe_at+depth*.48*cut,top*cut-.08,cut-.035),
               (toe_at+depth*.48*cut+bite,top*cut+.035,cut),
               (toe_at+depth*.48*cut+.035,top*cut+.14,cut+.04),
               (crown-.63,top-.26,.91),(crown-.42,top-.042,.97),
               (crown+.21,top+.04,1.),(crown+.77,top-.10,.98),
               (crown+1.00,root,.04)]
        ring=[]
        for j,(v,h,t) in enumerate(steps):
            end_clip=bevel*(.22+.09*math.cos(i+2*t))
            # A chipped hip cuts across the broad upper facet. The top is a
            # slanted plane with blunt end lips, with no central peak.
            h-=end_clip*max(t,0.)+.24*smooth(.56,1.,u)*smooth(.73,.98,t)
            # Two cleavage planes meet along an oblique arris. Break up the toe
            # and turn the outer facet away from the sun instead of smoothing a
            # single sheet from one side of each plate to the other.
            crestline=hinge+.37*(t-.46)
            facet=max(0.,u-crestline)*rake+.44*rake*max(0.,crestline-u)
            v+=width*facet*(.55+.63*math.sin(math.pi*t))
            h-=width*facet*smooth(.62,1.,t)*.27
            v+=end_clip*(1.-smooth(.68,.97,t))
            qu=u*width+drift*t+.075*math.sin(4*t+u)*width
            rgb=mix(inner,tint,.64+.23*t+.065*math.sin(2.9*u+t))
            if u>crestline:rgb=mix(rgb,color("a59ba7"),.24*smooth(0.,.55,u-crestline))
            if j==3:
                rgb=tone(rgb,1.-.35*smooth(.12,.39,bite))
            if i in (0,len(columns)-1):
                rgb=tone(rgb,.81)
            pos=world(qu,v,h)
            ring.append(stone.vertex(*pos,rgb))
            if j==8 and i%2==1:
                for _ in range(rng.randrange(3,7)):
                    px,pz,py=world(qu+rng.uniform(-.19,.19),v+rng.uniform(-.27,.05),h-.025)
                    grass_clump(tufts,rng,px,pz,py,rng.uniform(.12,.30),color("ac803b"),False)
        if rows:
            prev=rows[-1]
            for j in range(len(ring)):
                k=(j+1)%len(ring)
                stone.faces.append((prev[j],ring[j],ring[k],prev[k]))
        rows.append(ring)
    # Local alongshore x landward points upward in Blender's coordinate frame.
    # Section winding viewed from +alongshore is clockwise.
    stone.faces.append(tuple(rows[0]))
    stone.faces.append(tuple(reversed(rows[-1])))


def coast_stones(layout, collection, submerged=False):
    geometry=Geometry()
    hues=(('254e48','395c43','254748','42654c','29494f','345943') if submerged else
          ('aea2a5','d7c5be','9e959f','b49e8e','cac3c2','e1cec7'))
    palette=[color(c) for c in hues]
    poses=layout['reefPoses' if submerged else 'stonePoses']
    for i,(x,z,y,heading,sx,sy,sz,seed) in enumerate(poses):
        rng=random.Random(i*13+737)
        sides=rng.choice((7,8,9) if submerged else (8,9,10))
        azimuth=rng.random()*TAU
        base=len(geometry.vertices)
        base_rgb=palette[int(seed*len(palette))%len(palette)]
        radii=[rng.uniform(.74,1.18) for _ in range(sides)]
        shift=rng.uniform(-.34,.34)
        crown=rng.uniform(-.19,.22)
        c,s=math.cos(heading),math.sin(heading)
        rings=((.75,-.47),(.96,-.21),(1.,-.04),(.90,.20),(.70,.40),(.25,.51)) if submerged else (
            (.55,-.67),(.82,-.44),(.99,-.20),(1.,.01),(.95,.23),(.84,.39),(.64,.51),(.34,.55),(.12,.56))
        for r,h in rings:
            for n in range(sides):
                a=azimuth+TAU*n/sides
                ax=math.cos(a)*radii[n]*r+shift*h
                az=math.sin(a)*radii[n]*r + .09*h*math.sin(3*a+seed*6)
                high=h+.103*math.sin(a*2+seed*6)+(.15+crown)*ax
                lum=(.56+.61*smooth(-.53,.53,h))*(.97+.08*math.sin(2*a+.7)+.025*rng.random())
                geometry.vertex(x+c*ax*sx-s*az*sz,z+s*ax*sx+c*az*sz,y+sy*high,tone(base_rgb,lum))
        for row in range(len(rings)-1):
            for n in range(sides):
                n2=(n+1)%sides
                geometry.faces.append(tuple(base+j for j in (row*sides+n,(row+1)*sides+n,(row+1)*sides+n2,row*sides+n2)))
        geometry.faces.append(tuple(base+(len(rings)-1)*sides+j for j in reversed(range(sides))))
        geometry.faces.append(tuple(base+j for j in range(sides)))
    for x,z,y,r,seed in ([] if submerged else layout['shingle']):
        base=len(geometry.vertices)
        a=TAU*seed
        rgb=tone(palette[int(seed*6)],.62+seed*.22)
        for j in range(6):
            t=a+TAU*j/6
            geometry.vertex(x+r*math.cos(t),z+r*.68*math.sin(t),y-r*.14,rgb)
        geometry.vertex(x+r*.16,z-r*.14,y+r*.44,rgb)
        for j in range(6):
            geometry.faces.append((base+j,base+6,base+(j+1)%6))
    if not submerged:
        clifftop=Geometry()
        for i,block in enumerate(layout['cliffBlocks']):
            build_jointed_outcrop(geometry,clifftop,block,random.Random(i*17+853))
        for i,bed in enumerate(layout['tiltedBeds']):
            build_strand_plate(geometry,clifftop,bed,random.Random(i*401+179))
        if clifftop.faces:
            straw=material("Fescue on the cliff lip",color("bd8d40"))
            straw.use_backface_culling=False
            clifftop.write("ClifftopFescue",collection,straw,False)
    name="SubtidalReef" if submerged else "WaveCutOutcrops"
    matname="Submerged basalt" if submerged else "Salt bleached limestone"
    obj=geometry.write(name,collection,material(matname,palette[0]))
    if not submerged:
        # Preserve limestone joint planes; keep the already weathered lower cobbles smooth.
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        for e in bm.edges:
            if len(e.link_faces)==2 and e.calc_face_angle(0)>1.32:
                e.smooth=False
        bm.to_mesh(obj.data)
        bm.free()


def build_paths(layout, collection):
    mortar, pavers=Geometry(),Geometry()
    gravel=color("b0936e")
    stones=list(map(color,("d6b899","c6a788","e5c7a8","ba9b7e","d7c3ac","c7ad93")))
    rng=random.Random(44197)
    for ribbon in layout["ribbons"]:
        start=len(mortar.vertices)
        for row in ribbon:
            for j,(x,z,h) in enumerate(row):
                mortar.vertex(x,z,h,tone(gravel,1 if j in (1,2) else .89))
        for i in range(len(ribbon)-1):
            k=start+4*i
            for j in range(3):
                mortar.faces.append((k+j,k+j+1,k+j+5,k+j+4))

        # Interleave three arcing rows of irregular small slabs. Each has its own fine joint.
        stations=[0.]
        for a,b in zip(ribbon,ribbon[1:]):
            stations.append(stations[-1]+math.hypot(b[1][0]-a[1][0],b[1][1]-a[1][1]))
        def point(distance, across):
            from bisect import bisect_right
            i=max(0,min(len(stations)-2,bisect_right(stations,distance)-1))
            t=(distance-stations[i])/max(.00001,stations[i+1]-stations[i])
            left=mix(ribbon[i][0],ribbon[i+1][0],t)
            right=mix(ribbon[i][3],ribbon[i+1][3],t)
            return mix(left,right,across)
        for row_i,(side0,side1) in enumerate(((.015,.18),(.19,.49),(.50,.80),(.81,.98))):
            d=0.
            while d<stations[-1]-.06:
                length=rng.uniform(.27,.55)*(1.17 if row_i in (0,3) else 1)
                end=min(d+length,stations[-1])
                tilt=rng.uniform(-.012,.012)
                rgb=tone(rng.choice(stones),rng.uniform(.90,1.05))
                if row_i in (0,3):rgb=mix(rgb,color("e3c9a9"),.29)
                points=[point(d+.009,side0+tilt),point(d+.015,side1+tilt),
                        point(end-.011,side1-tilt),point(end-.007,side0-tilt)]
                ids=[pavers.vertex(x,z,h+.009,rgb) for x,z,h in points]
                pavers.faces.append(tuple(ids))
                d=end
    mortar.write("GardenPaths",collection,material("Shell grit joints",gravel))
    stone_mat=material("Hewn path pavers",stones[0],relief=('limestone-nor_gl.jpg',.42))
    pavers.write("HandLaidLimestone",collection,stone_mat,False)


def grass_clump(geom, rng, x, z, y, h, pigment, reed):
    for blade in range(7 if reed else 5):
        angle=rng.random()*TAU
        sn,cs=math.sin(angle),math.cos(angle)
        reach=h*rng.uniform(.32,.65)
        height=h*rng.uniform(.65,1.13)
        w=h*(.065 if reed else .103)
        cx=x+cs*reach*.30
        cz=z+sn*reach*.30
        base=tone(pigment,.62)
        mid=tone(pigment,rng.uniform(.93,1.08))
        tip=tone(pigment,1.18)
        a=geom.vertex(cx-w*sn,cz+w*cs,y,base)
        b=geom.vertex(cx+w*sn,cz-w*cs,y,base)
        c=geom.vertex(cx+reach*cs*.43+w*sn*.72,cz+reach*sn*.43-w*cs*.72,y+height*.62,mid)
        d=geom.vertex(cx+reach*cs*.43-w*sn*.72,cz+reach*sn*.43+w*cs*.72,y+height*.63,mid)
        e=geom.vertex(cx+reach*cs,cz+reach*sn,y+height,tip)
        geom.faces.extend([(a,b,c,d),(d,c,e)])
        if reed and blade in (0,2) and h>.39:
            # Compact bronze flower spike droops from a standing reed.
            tx,tz=cx+reach*cs,cz+reach*sn
            scale=w*.73
            ids=[geom.vertex(tx+cs*scale,tz+sn*scale,y+height-w*.2,mid),
                 geom.vertex(tx,tz,y+height+w*4.8,tone(pigment,1.26)),
                 geom.vertex(tx-cs*scale,tz-sn*scale,y+height-w*.35,mid)]
            geom.faces.append(tuple(ids))


def build_meadow(layout, collection):
    reed,turf=Geometry(),Geometry()
    straw=[color(v) for v in ("df9a30","c07823","b48232","ce8b23","dfac4d")]
    grass=[color(v) for v in ("aa7339","c18b42","78582c","c59a52","957a3c")]
    rng=random.Random(22986)
    for x,z,y,size,seed in layout['meadow']:
        grass_clump(reed,rng,x,z,y,size,straw[int(seed*len(straw))],True)
    for x,z,y,size,lake,seed in layout['turf']:
        pigment=grass[int(seed*len(grass))]
        pigment=mix(straw[int(seed*len(straw))],pigment,smooth(2.1,8,lake))
        grass_clump(turf,rng,x,z,y,size,pigment,False)
    for geom,name,palette in ((reed,"ReedBeds",straw),(turf,"CoastalMeadowTufts",grass)):
        mat=material(name,palette[0])
        mat.use_backface_culling=False
        geom.write(name,collection,mat,False)


def build():
    if not bpy.app.background:
        raise RuntimeError("Use Blender in background mode")
    sample=subprocess.run([shutil.which("node"),str(ROOT/'blender'/'autumn_ground_samples.mjs')],
                          check=True,capture_output=True,text=True,cwd=ROOT)
    layout=json.loads(sample.stdout)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    c=bpy.data.collections.new("Autumn archipelago · landscape")
    bpy.context.scene.collection.children.link(c)
    build_terrain(layout,c)
    coast_stones(layout,c)
    coast_stones(layout,c,submerged=True)
    build_paths(layout,c)
    build_meadow(layout,c)
    bpy.context.scene.unit_settings.system="METRIC"
    bpy.context.scene.view_settings.view_transform="Standard"
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            view=area.spaces.active
            view.shading.type="SOLID"
            view.shading.color_type="VERTEX"
            view.shading.studio_light="paint.sl"
            view.overlay.show_floor=False
            view.region_3d.view_rotation=Vector((0,1,-.78)).to_track_quat('-Z','Y')
            view.region_3d.view_distance=184
            view.region_3d.view_location=(0,40,0)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models'/'autumn-ground.glb'),export_format='GLB',
                              export_animations=False,export_vertex_color='ACTIVE',export_attributes=True,export_apply=True)
    # The web shader projects the same scans in metres. Preserve the editable
    # native graph in the source after exporting the portable vertex pigments.
    apply_rock_material(c.objects["WaveCutOutcrops"].data.materials[0])
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'blender'/'autumn-ground.blend'),compress=True)
    print("Built",len(layout['stonePoses']),"limestone forms and",len(layout['meadow']),"rush clumps.")


if __name__=='__main__':
    build()
