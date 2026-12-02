"""Build the archipelago's editable autumn tree specimens and export one instancing library."""
import math
import json
import random
import subprocess
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector


ROOT = Path(__file__).resolve().parents[1]
UP = Vector((0, 0, 1))
TAU = math.tau
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))


def srgb(hexcode):
    values = (int(hexcode[i:i+2], 16) / 255 for i in (0, 2, 4))
    return Vector(tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055)**2.4 for x in values))


def axis(angle):
    return Vector((math.cos(angle), math.sin(angle), 0))


def clustered_leaves():
    # A tile of overlapping, individually shaded leaves for the dense interior sprays.
    # Alpha gaps break up grazing silhouettes and reveal the tier underneath.
    size=384
    yy,xx=np.mgrid[0:size,0:size]/size
    pixels=np.ones((size,size,4),dtype=np.float32)
    pixels[:,:,3]=0
    rng=random.Random(617)
    for layer,grid in enumerate((8,9)):
        for y in range(grid):
            for x in range(grid):
                u=(x+rng.random())/grid
                v=(y+rng.random())/grid
                theta=rng.uniform(-1.2,1.2)
                dx=np.mod(xx-u+.5,1)-.5
                dy=np.mod(yy-v+.5,1)-.5
                across=(dx*math.cos(theta)+dy*math.sin(theta))*grid/rng.uniform(.32,.52)
                along=(dy*math.cos(theta)-dx*math.sin(theta))*grid/rng.uniform(.61,.97)
                edge=(1-np.abs(along)**1.39)*(1+.09*np.sin(17*along))
                mask=(np.abs(across)<edge)
                strength=rng.uniform(.68,.88) if layer==0 else rng.uniform(.82,1.05)
                # Real maple lamina retains a scarlet edge and a lighter gold midrib.
                # Preserve the differences in hue when these overlapping sprays minify.
                side_veins=np.exp(-22*np.abs(np.sin(8.5*along-4.2*np.abs(across))))
                midrib=np.exp(-np.abs(across)*27)
                surface=strength*(.92+.09*(1-np.abs(along))+.06*(across>0)+.06*side_veins)
                gold=rng.uniform(.69,1.07)
                multipliers=[1.,gold*(.92+.055*side_veins+.19*midrib),.83+.13*midrib]
                for channel,factor in enumerate(multipliers):
                    pixels[:,:,channel][mask]=np.clip((surface*factor)[mask],0,1)
                pixels[:,:,3][mask]=1
    img=bpy.data.images.new('Overlapping autumn leaves',width=size,height=size,alpha=True)
    img.pixels.foreach_set(pixels.ravel())
    img.pack()
    return img


def branch_image(conifer):
    """A deterministic hand-shaped leaf spray. Retain warm edge colors under transparent texels for mipmaps."""
    size = 384
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[:, :, 3] = 0
    rng = random.Random(1802 if conifer else 2803)

    def polygon(vertices, shade):
        points = np.array(vertices) * (size-1)
        low = np.maximum(np.floor(points.min(axis=0)).astype(int), 0)
        high = np.minimum(np.ceil(points.max(axis=0)).astype(int) + 1, size)
        if np.any(high <= low):
            return
        yy, xx = np.mgrid[low[1]:high[1], low[0]:high[0]]
        xx = xx + .5
        yy = yy + .5
        fill = np.zeros(xx.shape, dtype=bool)
        for a, b in zip(points, np.roll(points, -1, axis=0)):
            if abs(b[1]-a[1]) > .00001:
                fill ^= ((a[1] > yy) != (b[1] > yy)) & (xx < (b[0]-a[0])*(yy-a[1])/(b[1]-a[1])+a[0])
        patch = pixels[low[1]:high[1], low[0]:high[0]]
        rgb=np.broadcast_to(shade,(3,))
        patch[fill] = (*rgb,1)

    def line(p, q, w, shade):
        delta = q-p
        perp = np.array((-delta[1], delta[0])) / max(np.linalg.norm(delta), 1e-8) * w
        polygon((p-perp,p+perp,q+perp*.3,q-perp*.3),shade)

    def blade(base, delta, width, shade):
        # Lobed edges and a lighter upper half keep broad leaves legible in close views.
        perp = np.array((-delta[1],delta[0]))/np.linalg.norm(delta)*width
        spine = base+delta*.46
        if conifer:
            polygon((base,spine+perp,base+delta,spine-perp),shade)
        else:
            hue=np.array((1.,rng.uniform(.76,1.08),rng.uniform(.77,.98)))
            shade=np.clip(shade*hue,0,1)
            left = [base,base+delta*.23+perp*.73,base+delta*.42+perp*.57,
                    base+delta*.52+perp,base+delta*.62+perp*.52,base+delta*.77+perp*.61,base+delta]
            polygon(left,shade)
            polygon([2*(base+delta*t)-v for t,v in zip((0,.23,.42,.52,.62,.77,1),left)],
                    shade*np.array((.90,.84,.84)))
            vein=np.minimum(1,shade*np.array((1.06,1.17,1.12)))
            line(base,base+delta*.84,width*.085,vein)
            for sign in (-1,1):
                line(base+delta*.36,base+delta*.58+sign*perp*.70,width*.05,vein)

    start = np.array((.47,.025))
    end = np.array((.53,.97))
    line(start,end,.014,.46)
    levels = 12 if conifer else 7
    for j in range(levels):
        t = .03 + j*(.85/levels)
        spread = (.37 if conifer else .29) * math.sin((t+.10)*math.pi)**.7
        for sign in (-1,1):
            p = start + (end-start)*(t + rng.uniform(-.016,.016))
            q = p + np.array((spread*sign*rng.uniform(.89,1.15),.13+rng.random()*.065))
            line(p,q,.007,.53)
            n = 8 if conifer else 4
            for k in range(n):
                root = p + (q-p)*(k+.42)/n
                for edge in (-1,1):
                    dx = sign*rng.uniform(.048,.094) if conifer else sign*rng.uniform(.047,.118)
                    dy = rng.uniform(.034,.069)*edge + (.016 if conifer else .028)
                    blade(root,np.array((dx,dy)),rng.uniform(.006,.011) if conifer else rng.uniform(.022,.041),
                          rng.uniform(.62,1))
            blade(q,np.array((sign*.045,.047)),.012 if conifer else .024,.95)
    img = bpy.data.images.new('Fir needle spray' if conifer else 'Autumn leaf spray',
                              width=size,height=size,alpha=True)
    img.pixels.foreach_set(pixels.ravel())
    img.pack()
    return img


def material(name, image=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=.84
    pigment = tree.nodes.new('ShaderNodeVertexColor')
    pigment.layer_name='Pigment'
    if not image:
        tree.links.new(pigment.outputs['Color'],shader.inputs['Base Color'])
        return mat
    tex = tree.nodes.new('ShaderNodeTexImage')
    tex.image=image
    mix = tree.nodes.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1
    tree.links.new(pigment.outputs['Color'],mix.inputs[1])
    tree.links.new(tex.outputs['Color'],mix.inputs[2])
    tree.links.new(mix.outputs[0],shader.inputs['Base Color'])
    cutoff = tree.nodes.new('ShaderNodeMath')
    cutoff.operation='GREATER_THAN'
    cutoff.inputs[1].default_value=.28
    tree.links.new(tex.outputs['Alpha'],cutoff.inputs[0])
    tree.links.new(cutoff.outputs[0],shader.inputs['Alpha'])
    return mat


class Part:
    def __init__(self):
        self.pos, self.tint, self.face, self.uv = [], [], [], []

    def point(self,p,col,uv=(0,0)):
        self.pos.append(tuple(p))
        self.tint.append((*col,1))
        self.uv.append(uv)
        return len(self.pos)-1

    def limb(self,points,radii,col,sides):
        first=len(self.pos)
        for row,p in enumerate(points):
            tangent=(points[min(row+1,len(points)-1)]-points[max(0,row-1)]).normalized()
            u=tangent.cross(Vector((1,0,0)) if abs(tangent.z)>.9 else UP).normalized()
            v=tangent.cross(u)
            for i in range(sides):
                ang=i*TAU/sides
                self.point(p+(u*math.cos(ang)+v*math.sin(ang))*radii[row],col*(.8+.2*math.cos(ang*.97)))
                if row:
                    a=first+(row-1)*sides+i
                    b=first+(row-1)*sides+(i+1)%sides
                    self.face.append((a,b,b+sides,a+sides))

    def spray(self,base,spine,side,bend,col,tip_col):
        first=len(self.pos)
        for t,w in ((0,.31),(.46,1),(.99,.65)):
            center=base+spine*t+bend*math.sin(t*math.pi)
            for sign in (-1,1):
                self.point(center+sign*side*w,col.lerp(tip_col,t),((sign+1)/2,t))
        for i in (first,first+2):
            self.face.append((i,i+1,i+3,i+2))

    def leaf_mass(self,base,width,depth,height,angle,shade,light,rng):
        # Small tapered clusters support the individual leaf sprays when seen across the water.
        # Shared vertices and slowly varying radial lobes keep the crown smooth on a close walk.
        direction,side=axis(angle),axis(angle+math.pi/2)
        sides=11
        offset=rng.uniform(0,TAU)
        radii=[rng.uniform(.84,1.12) for _ in range(sides)]
        low=self.point(base-UP*height*.43,shade,(.5,0))
        first=len(self.pos)
        for ring,(z,profile) in enumerate(((-.28,.63),(-.05,1),(.18,.85),(.34,.51))):
            for j in range(sides):
                a=j*TAU/sides+offset
                r=profile*radii[j]*(1+.06*math.sin(3*a+ring*.45))
                spine=base+direction*(width*(z+.4)*.21)
                point=spine+(direction*(width*math.cos(a))+side*(depth*math.sin(a)))*r
                point+=UP*height*(z+.055*math.sin(2*a+ring*.55))
                color=shade.lerp(light,.13+.19*ring+.10*math.cos(a))
                # A planar UV projection includes the underside when the player walks up to a tree.
                uv=(.5+.43*math.cos(a)*r,.5+.43*math.sin(a)*r)
                self.point(point,color,uv)
                if ring:
                    k=first+(ring-1)*sides
                    self.face.append((k+j,k+(j+1)%sides,k+sides+(j+1)%sides,k+sides+j))
        tip=self.point(base+direction*width*.17+UP*height*.48,light,(.5,.5))
        for j in range(sides):
            self.face.append((low,first+(j+1)%sides,first+j))
            self.face.append((tip,first+3*sides+j,first+3*sides+(j+1)%sides))

    def needle_fan(self,base,forward,side,reach,drop,shade,light):
        # The drooping, opaque branch midrib keeps the silhouette of needle-covered whorls
        # continuous at distance. The textured sprays extend outside its serrated edge.
        root=self.point(base,shade*.64)
        rows=[]
        for t,w in ((.34,.24),(.67,.19),(.88,.08)):
            center=base+forward*reach*t+UP*(drop*t-reach*.07*math.sin(t*math.pi))
            rows.append([self.point(center+side*(reach*w*sign)+UP*reach*(.04 if sign==0 else -.06),
                                    shade.lerp(light,.17+.43*t+(.13 if sign==0 else 0)))
                         for sign in (-1,0,1)])
        end=self.point(base+forward*reach+UP*(drop+.06*reach),light)
        for j in (0,1):
            self.face.append((root,rows[0][j],rows[0][j+1]))
            for a,b in zip(rows,rows[1:]):
                self.face.append((a[j],b[j],b[j+1],a[j+1]))
            self.face.append((rows[-1][j],end,rows[-1][j+1]))

    def make(self,name,mat,collection,parent):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.pos,[],self.face)
        mesh.update()
        data=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
        data.data.foreach_set('color',[c for row in self.tint for c in row])
        mesh.color_attributes.active_color=data
        uv=mesh.uv_layers.new(name='Leaf UV')
        uv.uv.foreach_set('vector',[c for loop in mesh.loops for c in self.uv[loop.vertex_index]])
        mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
        mesh.materials.append(mat)
        obj=bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        obj.parent=parent


def deciduous(species,rng):
    wood, canopy, within = Part(), Part(), Part()
    h, radius, bark, lower, middle, upper = species
    bark,lower,middle,upper=(srgb(code) for code in (bark,lower,middle,upper))
    def pigment(t):
        return lower.lerp(middle,2*t) if t<.5 else middle.lerp(upper,2*t-1)
    trunk=[Vector((.04*math.sin(i*1.3),.06*math.cos(i),h*t)) for i,t in enumerate((-.01,.12,.32,.58,.82,.96))]
    wood.limb(trunk,[h*r for r in (.042,.030,.023,.015,.007,.002)],bark,8)
    for j in range(23):
        t=(j+.42)/23
        a=GOLDEN_ANGLE*j+rng.uniform(-.22,.22)
        outward,tangent=axis(a),axis(a+math.pi/2)
        # Three dominant leaders give the crown an uneven outline distinct from an evenly trimmed ball.
        reach=radius*(.53+.65*math.sin(t*math.pi)**.7)*(1-.60*t)*rng.uniform(.79,1.14)*(.96+.21*math.cos(a*3+.7))
        root=Vector((0,0,h*(.22+.64*t)))
        elbow=root+outward*reach*.61+UP*h*.08
        tip=root+outward*reach+UP*(h*(.18-.065*t+.044*math.cos(a*3+.7)))
        wood.limb([root,elbow,tip],[.073*(1-.53*t),.035,.009],bark,5)
        crown_radius=radius*(.47-.21*t)*rng.uniform(.82,1.10)
        interior=pigment(.11+.20*t+.22*rng.random())
        within.leaf_mass(elbow.lerp(tip,.72)+UP*h*.05,crown_radius*1.02,crown_radius*.84,
                         h*(.26-.08*t),a,interior*(.64+.20*t),pigment(.51+.28*t),rng)
        for k in range(4):
            delta=(k-1.55)*.56+rng.uniform(-.15,.15)
            fork=axis(a+delta)
            join=elbow.lerp(tip,.13+.21*k)
            branch_end=join+fork*(reach*.24+.16)+UP*rng.uniform(.17,.45)
            wood.limb([join,branch_end],[.018,.003],bark,3)
            for n in range(3):
                direction=a+delta+(n-1)*1.21+rng.uniform(-.30,.30)
                facing=axis(direction)
                lift=rng.uniform(.22,.74)
                size=radius*rng.uniform(.43,.66)
                orig=join.lerp(branch_end,.25+.31*n)
                side=axis(direction+math.pi/2)*size*rng.uniform(.40,.60)
                side+=UP*size*rng.uniform(-.29,.29)
                # Tilt and curl alternate over the crown, so its open edge has overlapping leaflets.
                semitone=.13+.21*t+.51*rng.random()
                tint=pigment(semitone)*(.79+.19*t)
                canopy.spray(orig,(facing*.90+UP*lift)*size,side,UP*.16,tint,pigment(min(1,semitone+.22+.1*t)))
    return wood,canopy,within


def evergreen(h,radius,rng):
    wood,canopy=Part(),Part()
    bark=srgb('755238')
    shade,lit=srgb('163727'),srgb('61814a')
    trunk=[Vector((0,0,h*t)) for t in (-.01,.25,.61,.97,1.0)]
    wood.limb(trunk,[.13,.095,.062,.013,.003],bark,7)
    for tier in range(13):
        t=tier/13
        root=Vector((0,0,h*(.14+.845*t)))
        span=radius*(1-.86*t)*rng.uniform(.89,1.10)
        arms=max(4,round(9-4*t))
        for n in range(arms):
            a=GOLDEN_ANGLE*tier+TAU*n/arms+rng.uniform(-.11,.11)
            f,s=axis(a),axis(a+math.pi/2)
            reach=span*rng.uniform(.85,1.14)
            bow=-.20*reach*(1-t)
            main=f*reach+UP*bow
            shade_here=shade.lerp(lit,rng.uniform(.15,.48))
            wood.needle_fan(root,f,s,reach*.91,bow,shade_here,lit)
            canopy.spray(root,main,s*reach*.40,UP*(bow-.02),shade_here,lit*.92)
            for sign in (-1,1):
                facing=axis(a+sign*.67)
                canopy.spray(root+main*.31,facing*reach*.71+UP*.13,axis(a+sign*.67+math.pi/2)*reach*.22,
                             UP*bow*.67,shade_here*.81,lit*rng.uniform(.62,.94))
    canopy.spray(trunk[-3].lerp(trunk[-1],.73),UP*h*.14,Vector((.1,0,0)),Vector((0,.03,0)),shade,lit)
    return wood,canopy,None


def plant_islands(roots):
    # Use exactly the website's deterministic stand positions, with Blender's Z-up convention.
    script="""import {species, treePlacements} from './src/autumn-forest.js';
const stands=treePlacements();
console.log(JSON.stringify(Object.fromEntries(species.map((name,i)=>[name,stands[i]]))))"""
    stands=json.loads(subprocess.check_output(['node','--input-type=module','-e',script],cwd=ROOT,text=True))
    forest=bpy.data.scenes.new('Planted woodland • three islands')
    forest.view_settings.view_transform='Standard'
    groups={}
    for root in roots:
        specimen=root.users_collection[0]
        specimen.instance_offset=root.location
        for n,tree in enumerate(stands[root.name]):
            island=tree['island']
            if island not in groups:
                group=bpy.data.collections.new(island+' woodland')
                forest.collection.children.link(group)
                groups[island]=group
            instance=bpy.data.objects.new(f'{root.name} {n+1:03d}',None)
            instance.empty_display_size=.25
            instance.instance_type='COLLECTION'
            instance.instance_collection=specimen
            instance.location=(tree['x'],-tree['z'],tree['y'])
            instance.rotation_euler.z=tree['yaw']
            height=tree['scale']
            instance.scale=(height*tree['width'],height*tree['width'],height)
            groups[island].objects.link(instance)
    print('Planted Blender instances:',{name:len(group.objects) for name,group in groups.items()})


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name='Autumn archipelago forest specimens'
    scene.view_settings.view_transform='Standard'
    bark=material('Stem and branches')
    leaves=material('Autumn foliage',branch_image(False))
    dense=material('Inner foliage',clustered_leaves())
    needles=material('Conifer boughs',branch_image(True))
    specimens=[
        # Warm alcoves in the limestone reference range from #732507 to #FC801B.
        # Exposed foliage gets sufficient orange in the albedo to stay copper in shade.
        ('AmberMaple',(4.34,1.38,'685244','943810','ee660d','ff9a31')),
        ('CopperOak',(4.38,1.42,'67503d','762807','c44d14','f48a37')),
        ('GoldenBirch',(4.95,1.12,'b5a182','a16c16','efa724','ffd763')),
        ('CoastalFir',(4.98,1.32)),('TallSpruce',(6.24,1.19)),
        ('ScarletMaple',(4.44,1.24,'6b4637','711c10','ba3214','f15d23'))]
    roots=[]
    for i,(name,traits) in enumerate(specimens):
        collection=bpy.data.collections.new(name)
        scene.collection.children.link(collection)
        root=bpy.data.objects.new(name,None)
        root.asset_mark()
        collection.objects.link(root)
        rng=random.Random(223+i*181)
        broadleaf=len(traits)==6
        wood,canopy,within=deciduous(traits,rng) if broadleaf else evergreen(*traits,rng)
        wood.make(name+'_Wood',bark,collection,root)
        canopy.make(name+'_Crown',leaves if broadleaf else needles,collection,root)
        if within:
            within.make(name+'_Cluster',dense,collection,root)
        roots.append(root)
    result=bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models/autumn-forest.glb'),export_format='GLB',
        export_vertex_color='ACTIVE',export_animations=False)
    if 'FINISHED' not in result:
        raise RuntimeError('Autumn tree mesh export failed')
    for i,root in enumerate(roots):
        root.location=((i-2.5)*5.5,0,0)
    plant_islands(roots)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                # The opening view costs very little and displays the authored pigments immediately.
                space.shading.type='SOLID'
                space.shading.color_type='VERTEX'
                space.shading.light='STUDIO'
                space.shading.studio_light='paint.sl'
                space.region_3d.view_distance=24
                space.region_3d.view_location=(0,0,2.2)
                space.region_3d.view_rotation=Euler((math.radians(70),0,math.radians(-9))).to_quaternion()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'blender/autumn-forest.blend'),compress=True)


if __name__=='__main__':
    build()
