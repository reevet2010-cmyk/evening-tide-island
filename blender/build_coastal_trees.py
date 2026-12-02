"""Build four original island tree specimens, their editable master and GLB."""
import math
import random
from pathlib import Path

import bpy
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[1]
UP = Vector((0, 0, 1))
TAU = math.tau


def color(hex_value):
    c = [int(hex_value[i:i+2], 16)/255 for i in (0, 2, 4)]
    return Vector([v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in c])


def radial(a):
    return Vector((math.cos(a), math.sin(a), 0))


def basis(direction):
    first = direction.cross(UP if abs(direction.z)<.91 else Vector((1,0,0))).normalized()
    return first,direction.cross(first).normalized()


class MeshPart:
    def __init__(self):
        self.vertices, self.faces, self.pigments = [], [], []

    def vertex(self, position, tint):
        self.vertices.append(position)
        self.pigments.append((*tint,1))
        return len(self.vertices)-1

    def rings(self, levels, n):
        first = len(self.vertices)
        for center, radius, tint, axis in levels:
            u,v = basis(axis)
            for i in range(n):
                a = TAU*i/n
                self.vertex(center+(u*math.cos(a)+v*math.sin(a))*radius,tint)
        for row in range(len(levels)-1):
            for i in range(n):
                a = first+row*n+i
                b = first+row*n+(i+1)%n
                self.faces.append((a,b,b+n,a+n))
        self.faces.append(tuple(first+(len(levels)-1)*n+n-i-1 for i in range(n))[::-1])

    def branch(self, points, radii, tint, sides=8):
        levels = []
        for i, p in enumerate(points):
            axis = (points[min(len(points)-1,i+1)]-points[max(0,i-1)]).normalized()
            levels.append((p,radii[i],tint*(.89+.11*i/(len(points)-1)),axis))
        self.rings(levels,sides)

    def object(self, name, material, collection, parent):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        pigment = mesh.color_attributes.new(name="Pigment",type='BYTE_COLOR',domain='POINT')
        for entry,value in zip(pigment.data,self.pigments):
            entry.color = value
        mesh.color_attributes.active_color = pigment
        mesh.materials.append(material)
        for face in mesh.polygons:
            face.use_smooth = True
        obj = bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        obj.parent = parent


def material(name, roughness, translucent=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    graph = mat.node_tree
    bsdf = graph.nodes.get("Principled BSDF")
    vertex = graph.nodes.new("ShaderNodeVertexColor")
    vertex.layer_name = "Pigment"
    graph.links.new(vertex.outputs["Color"],bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Subsurface Weight"].default_value = translucent
    return mat


def palm(variant,rng):
    trunk, frond, nuts = MeshPart(), MeshPart(), MeshPart()
    h = (7.6,8.9)[variant]
    lean = (1.65,1.10)[variant]
    bark = color("97836b")

    def axis(t):
        return Vector((lean*t*t-.35*math.sin(t*math.pi),.42*math.sin(t*math.pi*.95),h*t))

    rings = []
    n = 31
    for i in range(n):
        for offset,thickness,dark in [(0,1,.93),(.18,1.065,.76),(.40,1.025,1.04)]:
            t = (i+offset)/n
            r = (.24-.073*t+.085*math.exp(-t*17))*thickness
            rings.append((axis(t),r,bark*dark,(axis(t+.001)-axis(t)).normalized()))
    rings.append((axis(1),.18,color("8f975a"),UP))
    trunk.rings(rings,14)
    for i in range(7):
        a = i*TAU/7
        p = radial(a)
        trunk.branch([p*.48-UP*.07,p*.25+UP*.12,UP*.38],[.064,.09,.084],bark*.80)
    crown = axis(1)
    for j in range(26):
        # A spreading skirt, a broad mid-storey and a shorter upright fan.
        # Successive azimuths follow the crown's spiral phyllotaxis.
        a = TAU*j*.381966+rng.uniform(-.095,.095)
        d = radial(a)
        side = radial(a+math.pi/2)
        tilt = j/25
        reach = (3.48-tilt*1.52)*rng.uniform(.91,1.09)
        lift = .48+2.18*tilt
        sag = 2.04-1.24*tilt
        start = crown + d*.11 - UP*(.33*(1-tilt))
        def spine(t):
            return start + d*(reach*t)+side*(.16*math.sin(t*math.pi))+UP*(lift*math.sin(t*math.pi*.65)-sag*t*t)
        ribs = [spine(t/7) for t in range(8)]
        tint = color(rng.choice(("678841","63874a","749955","91a45f","789353")))
        frond.branch(ribs,[.029*(1-t/9)**1.2 for t in range(8)],tint*1.13,4)
        for k in range(1,24):
            for sign in (-1,1):
                t = .026+(k-.35+.23*(sign>0))/24
                p = spine(t)
                length = (.18+.82*math.sin(t**.74*math.pi)**.72)*rng.uniform(.90,1.10)
                width = .024+.043*math.sin(t*math.pi)**.8
                aim = (side*sign*.88+d*(.17+.47*t)).normalized()
                across = Vector((-aim.y,aim.x,0))
                leaf = tint*rng.uniform(.77,1.16)
                v = len(frond.vertices)
                sweep = rng.uniform(.58,.88)+.10*(1-tilt)
                for progress,w in [(0,.26),(.47,1),(.79,.53)]:
                    mid = p+aim*length*progress+UP*length*(.19*progress-sweep*progress**2)
                    roll = .37*sign*(.5+progress)
                    frond.vertex(mid-(across+UP*roll)*width*w,leaf*.82)
                    frond.vertex(mid+(across+UP*roll)*width*w,leaf*1.055)
                tip = frond.vertex(p+aim*length-UP*length*(sweep-.13),leaf*.89)
                frond.faces.extend([(v,v+1,v+3,v+2),(v+2,v+3,v+5,v+4),(v+4,v+5,tip)])
    for i in range(8):
        a=i*2.4
        centre = crown+radial(a)*(.21+.13*(i%3))+UP*(-.21-.11*(i%4))
        r = rng.uniform(.136,.195)
        tint = color(rng.choice(("8a954c","929955","b09b62","758d50")))
        levels=[]
        for k in range(8):
            t=k/7
            levels.append((centre+UP*((t-.5)*r*2.4),max(.002,r*math.sin(t*math.pi)**.73),tint*(.79+.23*t),UP))
        nuts.rings(levels,10)
    return {"Trunk":trunk,"Leaf":frond,"Fruit":nuts}


def cherry(variant,rng):
    wood,petals,leaves = MeshPart(),MeshPart(),MeshPart()
    bark = color("83625b")
    trunk = [Vector(v) for v in [(0,0,-.14),(.09,-.04,.43),(-.18,.09,1.34),(.04,.16,2.02)]]
    wood.branch(trunk,[.39,.31,.245,.205],bark,13)
    for i in range(6):
        d = radial(i*TAU/6+.27)
        wood.branch([d*.63-UP*.10,d*.35+UP*.08,trunk[1]],[.07,.12,.18],bark*.88)
    palettes = [color(h) for h in ('ea699f','f886ac','ed72a9','ffacae','f78db4','ffc3c9')]
    heart = color("ce3975")
    peach = color("ffc9c1")

    def blossom(origin,normal,radius,tint):
        u,v = basis(normal)
        spin = rng.random()*TAU
        c = petals.vertex(origin,heart.lerp(tint,.08))
        base_pink = heart.lerp(tint,.31)
        rim = tint.lerp(peach,.23)
        ring = []
        for j in range(5):
            a = j*TAU/5+spin
            d = u*math.cos(a)+v*math.sin(a)
            s = -u*math.sin(a)+v*math.cos(a)
            cup = normal*radius*.18
            first=petals.vertex(origin+d*radius*.24,base_pink)
            ring.append(first)
            left=petals.vertex(origin+d*radius*.64-s*radius*.39+cup*.54,tint.lerp(heart,.17))
            lobe=petals.vertex(origin+d*radius*.98-s*radius*.14+cup,rim)
            notch=petals.vertex(origin+d*radius*.89+cup*.87,tint)
            lobe2=petals.vertex(origin+d*radius*.97+s*radius*.18+cup,rim.lerp(peach,.12))
            right=petals.vertex(origin+d*radius*.58+s*radius*.40+cup*.50,tint.lerp(heart,.10))
            petals.faces.extend([(first,left,lobe,notch),(first,notch,lobe2,right)])
        for j,p in enumerate(ring):
            petals.faces.append((c,p,ring[(j+1)%5]))

    green_palette = [color(h) for h in ('728b58','839856','8da667','a5b576','95a066')]
    copper_leaf = [color(h) for h in ('c39780','c6a187','bd9a7d')]

    def leaf(origin,direction,length,tint,curvature):
        lateral = direction.cross(UP)
        if lateral.length_squared < .0001:
            lateral = Vector((1,0,0))
        lateral.normalize()
        first = len(leaves.vertices)
        leaves.vertex(origin,tint*.66)
        mid = origin + direction*length*.49 + UP*(length*curvature)
        leaves.vertex(mid-lateral*(length*.19),tint*.84)
        leaves.vertex(mid+UP*(length*.055),tint)
        leaves.vertex(mid+lateral*(length*.22),tint*1.04)
        leaves.vertex(origin+direction*length-UP*(length*.11),tint*.92)
        leaves.faces.extend([(first,first+1,first+2),(first,first+2,first+3),
                             (first+1,first+4,first+2),(first+2,first+4,first+3)])

    def inner_spray(root, heading, scale):
        side = Vector((-heading.y, heading.x,0)).normalized()
        end = root+heading*scale+UP*scale*.33
        wood.branch([root,root.lerp(end,.56)+UP*.06,end],[.021,.014,.004],bark*.83,5)
        for n in range(6):
            centre = root.lerp(end,.12+n*.145)
            for sign in (-1,1):
                direction=(heading*.46+side*sign*rng.uniform(.58,.9)+UP*rng.uniform(-.56,.51)).normalized()
                where = centre+direction*.025
                young = rng.random()<.21
                h = rng.uniform(.18,.34)*(.83 if young else 1)
                leaf(where,direction,h,rng.choice(copper_leaf if young else green_palette),rng.uniform(-.02,.14))
                # Secondary leaflets silhouette the inner, shadowed canopy.
                fan=(direction*.57+heading*.50+UP*rng.uniform(-.68,.76)).normalized()
                leaf(where,fan,h*.76,rng.choice(green_palette)*.87,.08)

    fork_count = 7 if variant == 0 else 8
    for j in range(fork_count):
        d = radial(j*2.399 + rng.uniform(-.27,.27))
        side = Vector((-d.y,d.x,0))
        base = trunk[2].lerp(trunk[3],rng.random())
        length = rng.uniform(1.91,2.73)*(1.16 if variant==0 else .97)
        height = rng.uniform(1.62,2.65)*(.97 if variant==0 else 1.15)
        elbow = base+d*length*.39+UP*height*.64+side*rng.uniform(-.29,.29)
        tip = base+d*length+UP*height
        wood.branch([base,elbow,elbow.lerp(tip,.58)+UP*.10,tip],[.17,.13,.081,.038],bark*rng.uniform(.82,1.12),9)
        for layer in range(5):
            start = elbow.lerp(tip,layer*.153)-UP*rng.uniform(.05,.25)
            heading = (d*rng.uniform(-.28,.42)+side*(1 if layer%2 else -1)*.76+UP*rng.uniform(-.40,.49)).normalized()
            inner_spray(start,heading,rng.uniform(.60,.91))
        for k in range(5):
            t=(k+.22)/5
            start = elbow.lerp(tip,t)
            outward = (d*rng.uniform(.32,.72)+side*(1 if k%2 else -1)*rng.uniform(.47,.91)).normalized()
            middle = start+outward*.49+UP*rng.uniform(.26,.65)
            end = middle+outward*rng.uniform(.32,.88)+UP*rng.uniform(.13,.62)
            wood.branch([start,middle,end],[.057,.037,.013],bark*.86,7)
            for q in range(4):
                pivot = middle.lerp(end,.06+q*.26)
                sprigdir = (outward*.71+side*rng.uniform(-1,1)+UP*rng.uniform(.34,1.08)).normalized()
                twig = pivot+sprigdir*rng.uniform(.32,.65)
                wood.branch([pivot,twig],[.017,.0045],bark*.86,5)
                for f in range(8):
                    centre= pivot.lerp(twig,(f+1)/9)
                    direction = radial(rng.random()*TAU)
                    offset=direction*rng.uniform(.07,.22)+UP*rng.uniform(-.11,.09)
                    normal=(direction*.81+UP*rng.uniform(-.45,1.35)).normalized()
                    blossom(centre+offset,normal,rng.uniform(.077,.118),rng.choice(palettes))
                    if f%2==0:
                        for sign in (-1,1):
                            ld = (direction*.73+side*sign*.46+UP*rng.uniform(-.66,.43)).normalized()
                            leaf(centre,ld,rng.uniform(.15,.28),rng.choice(green_palette),rng.uniform(0,.14))
    return {"Trunk":wood,"Leaf":leaves,"Petal":petals}


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Coconut palms and flowering cherry"
    mats = {name:material(name,rough,trans) for name,rough,trans in [
        ("Trunk",.93,0),("Fruit",.64,0),("Leaf",.68,.08),("Petal",.75,.20)]}
    roots=[]
    for idx,(name,make) in enumerate([("CoconutA",palm),("CoconutB",palm),("CherryA",cherry),("CherryB",cherry)]):
        col=bpy.data.collections.new(name)
        scene.collection.children.link(col)
        root=bpy.data.objects.new(name,None)
        col.objects.link(root)
        root.asset_mark()
        for part,shape in make(idx%2,random.Random(131+idx*19)).items():
            shape.object(name+"_"+part,mats[part],col,root)
        roots.append(root)
    result=bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models/coastal-trees.glb'),
        export_format="GLB",export_vertex_color="ACTIVE",export_animations=False)
    if 'FINISHED' not in result:
        raise RuntimeError("Tree library export failed")
    for i,obj in enumerate(roots):
        obj.location=((i%2-.5)*9,(i//2-.5)*9,0)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                space=area.spaces.active
                space.shading.color_type="VERTEX"
                space.region_3d.view_distance=30
                space.region_3d.view_location=(0,0,3.7)
                space.region_3d.view_rotation=Euler((math.radians(68),0,math.radians(-19))).to_quaternion()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'blender/coastal-trees.blend'),compress=True)


if __name__=="__main__":
    build()
