"""Editable ashlar courtyard walls, quay parapets and beach stair flights."""
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(HERE))
from build_autumn_ground import Geometry, color, material, tone


def point(a,b,t):
    return tuple(p+(q-p)*t for p,q in zip(a,b))


def course(geom,a,b,width,low,high,rgb,chamfer=.009):
    """Battered or bevelled ashlar courses. a/b contain the two independent elevations."""
    dx,dz=b[0]-a[0],b[1]-a[1]
    length=math.hypot(dx,dz)
    if length < .015:
        return
    dx,dz=dx/length,dz/length
    chamfer=min(chamfer,width*.16,(high-low)*.30,length*.15)
    ring=[]
    sections=((low,0),(high,0)) if chamfer<=0 else ((low,chamfer),(low+chamfer,0),(high-chamfer,0),(high,chamfer))
    for elev,inset in sections:
        corners=[]
        for v,sign in ((inset,1),(length-inset,1),(length-inset,-1),(inset,-1)):
            x,z,h=point(a,b,v/length)
            radius=sign*(width/2-inset)
            corners.append(geom.vertex(x-dz*radius,z+dx*radius,h+elev,rgb))
        if ring:
            geom.faces.extend((ring[j],ring[(j+1)%4],corners[(j+1)%4],corners[j]) for j in range(4))
        else:
            geom.faces.append(tuple(reversed(corners)))
        ring=corners
    geom.faces.append(tuple(ring))


def cylinder(geom,x,z,y,r,h,rgb,n=10):
    rims=[]
    for radius,level in ((r*.83,y),(r,y+.02),(r,y+h-.025),(r*.82,y+h)):
        ids=[]
        for i in range(n):
            t=-i*math.tau/n
            ids.append(geom.vertex(x+math.cos(t)*radius,z+math.sin(t)*radius,level,rgb))
        if rims:
            geom.faces.extend((rims[j],rims[(j+1)%n],ids[(j+1)%n],ids[j]) for j in range(n))
        rims=ids
    geom.faces.append(tuple(rims))


def build():
    if not bpy.app.background:
        raise RuntimeError("Build with background Blender.")
    query="import {terraceDesign} from './src/autumn-terraces.js';console.log(JSON.stringify(terraceDesign));"
    plan=json.loads(subprocess.check_output([shutil.which('node'),'--input-type=module','-e',query],cwd=ROOT))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    master=bpy.data.collections.new("Autumn terraces")
    bpy.context.scene.collection.children.link(master)
    groups={}
    mesh_parts={}
    palette=[color(s) for s in ('9c8d81','b9a89a','ad9b88','a79589','baad9d','ab9b91','c2ad97')]
    mortar=color('87796c')
    limestone=[color(s) for s in ('e3c9a4','edd5b1','d8bf9b','f3d9b8')]
    granite=[color(s) for s in ('bdada0','cbb9a7','c7b2a0','b6a69b')]
    rng=random.Random(51816)

    def part(group,kind):
        if group not in groups:
            groups[group]=bpy.data.collections.new(group)
            master.children.link(groups[group])
        return mesh_parts.setdefault((group,kind),Geometry())

    def box(mesh,x,z,y,long,wide,high,angle,rgb):
        dx,dz=math.cos(angle)*long/2,math.sin(angle)*long/2
        course(mesh,(x-dx,z-dz,y),(x+dx,z+dz,y),wide,0,high,rgb,.012)

    def lamp(mesh,x,z,y):
        metal=color('5d4533')
        cylinder(mesh,x,z,y,.125,.09,metal)
        cylinder(mesh,x,z,y+.09,.045,.12,metal)
        cylinder(mesh,x,z,y+.20,.101,.20,color('ffe5a2'),8)
        cylinder(mesh,x,z,y+.40,.13,.04,metal,8)
        cylinder(mesh,x,z,y+.44,.072,.05,color('a97936'),8)

    for wall in plan['walls']:
        a,b=wall['a'],wall['b']
        w,h,g=wall['width'],wall['height'],wall['group']
        mesh=part(g,'Dressed masonry')
        length=math.dist(a[:2],b[:2])
        foundation=-1.75 if wall['retain'] else -.94 if g=='Beach stair cheeks' else -.59
        # The wall core closes the joints, with individual split-face blocks proud of each side.
        course(mesh,a,b,w-.054,foundation,h-.07,mortar)
        count=max(2,round((h-.07-foundation)/.205))
        rise=(h-.07-foundation)/count
        for row in range(count):
            lo=foundation+row*rise
            cells=max(1,round(length/(.57+.04*(row%3))))
            bounds=sorted({0,1,*((i+.46*(row%2))/cells for i in range(cells+1) if .07<(i+.46*(row%2))/cells<.93)})
            for u,v in zip(bounds,bounds[1:]):
                gap=min(.008/length,(v-u)*.09)
                start,end=point(a,b,u+gap),point(a,b,v-gap)
                course(mesh,start,end,w+rng.uniform(-.013,.016),lo+.008,lo+rise-.010,rng.choice(palette),0)
        cap=part(g,'Limestone copings')
        cells=max(1,math.ceil(length/1.03))
        for j in range(cells):
            start,end=point(a,b,(j+.006)/cells),point(a,b,(j+.994)/cells)
            course(cap,start,end,w+.096,h-.074,h+.045,rng.choice(limestone),.018)

    for p in plan['posts']:
        x,z,y,h,g=p['x'],p['z'],p['y'],p['h'],p['group']
        stone=part(g,'Dressed masonry')
        footing=1.45 if g=='Strand promenade' else .68
        box(stone,x,z,y-footing,.405,.405,h+footing-.04,0,rng.choice(palette))
        box(stone,x,z,y-.03,.46,.46,.12,0,rng.choice(granite))
        box(stone,x,z,y+h-.09,.44,.44,.07,0,rng.choice(palette))
        box(part(g,'Limestone copings'),x,z,y+h-.02,.50,.50,.10,0,rng.choice(limestone))
        if p.get('lamp'):
            lamp(part(g,'Garden details'),x,z,y+h+.08)

    for st in plan['stairs']:
        g=st['name'];dx,dz=st['dx'],st['dz']
        top,bottom,w,n,L=st['top'],st['bottom'],st['width'],st['count'],st['length']
        mesh=part(g,'Stone treads')
        def stair_point(run,side,y):
            return [st['x']+run*dx+side*dz,st['z']+run*dz-side*dx,y]
        platforms=[(-.45,0,top)]+[(j*L/n,(j+1)*L/n,top+(bottom-top)*j/n) for j in range(n)]+[(L,L+.45,bottom)]
        for i,(start,end,y) in enumerate(platforms):
            joints=[-.5,-.21,.12,.5] if i%2 else [-.5,-.09,.20,.5]
            for u,v in zip(joints,joints[1:]):
                side=w*(v+u)*.5
                course(mesh,stair_point(start,side,y),stair_point(end+.009,side,y),
                       w*(v-u)-.008,-.29,0,rng.choice(limestone),.014)
                course(mesh,stair_point(end-.036,side,y),stair_point(end+.025,side,y),
                       w*(v-u)-.005,-.041,.003,rng.choice(limestone),.008)

    for p in plan['benches']:
        x,z,y,dx,dz,g=[p[k] for k in ('x','z','y','dx','dz','group')]
        angle=math.atan2(dz,dx)
        mesh=part(g,'Garden details')
        for u in (-.5,.5):
            box(mesh,x+dx*u,z+dz*u,y,.23,.45,.40,angle,color('8a7e72'))
        for v in (-.18,-.06,.06,.18):
            box(mesh,x-dz*v,z+dx*v,y+.40,1.53,.104,.074,angle,color('b28153'))

    for p in plan['planters']:
        x,z,y,dx,dz,g=[p[k] for k in ('x','z','y','dx','dz','group')]
        angle=math.atan2(dz,dx)
        l,w=p['l'],p['w']
        mesh=part(g,'Garden details')
        for j in range(32):
            u,v=j*math.tau/32,(j+1)*math.tau/32
            def rim(t):return (x+dx*math.cos(t)*l/2-dz*math.sin(t)*w/2,
                                z+dz*math.cos(t)*l/2+dx*math.sin(t)*w/2,y)
            a,b=rim(u),rim(v)
            course(mesh,a,b,.096,-.13,.38,rng.choice(palette),.009)
            course(mesh,a,b,.121,.36,.425,rng.choice(limestone),.008)
        greens=[color(k) for k in ('5e751e','70802a','899333','46632b')]
        petals=[color(k) for k in ('efa73d','f5c657','ef9953','d16840','fff0ba')]
        for j in range(31):
            t=rng.random()*math.tau;r=math.sqrt(rng.random())
            u,v=.45*l*r*math.cos(t),.40*w*r*math.sin(t)
            cx,cz=x+dx*u-dz*v,z+dz*u+dx*v
            h=.15+.25*(1-r)+rng.random()*.11
            cylinder(mesh,cx,cz,y+.27,.12+rng.random()*.05,h,rng.choice(greens),8)
            if j%2==0:
                for k in range(3):
                    cylinder(mesh,cx+.052*math.cos(k*2.1),cz+.052*math.sin(k*2.1),y+.27+h-.018,.038,.035,rng.choice(petals),7)

    mats={}
    for (group,kind),geo in mesh_parts.items():
        if kind not in mats:
            relief=None if kind=='Garden details' else ('limestone-nor_gl.jpg',.34)
            mats[kind]=material('Terrace · '+kind,limestone[0],.83,relief=relief)
        obj=geo.write(group+' · '+kind,groups[group],mats[kind],False)
        uv=obj.data.uv_layers[0]
        for face in obj.data.polygons:
            axis=max(range(3),key=lambda k:abs(face.normal[k]))
            for k in face.loop_indices:
                p=geo.vertices[obj.data.loops[k].vertex_index]
                uv.data[k].uv=((p[1],p[2]),(p[0],p[2]),(p[0],p[1]))[axis]

    bpy.context.scene.unit_settings.system='METRIC'
    bpy.context.scene.view_settings.view_transform='Standard'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.shading.color_type='VERTEX'
            space.shading.studio_light='paint.sl'
            space.overlay.show_overlays=False
            space.region_3d.view_location=(10,-27.4,1.6)
            space.region_3d.view_distance=40
            space.region_3d.view_rotation=Vector((-.22,.82,-.63)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'autumn-terraces.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models/autumn-terraces.glb'),export_format='GLB',
                              export_animations=False,export_vertex_color='ACTIVE',export_apply=True)
    print("Terrace assembly",len(plan['stairs']),"flights",len(plan['walls']),"wall runs",len(mesh_parts),"editable meshes")


if __name__=='__main__':
    build()
