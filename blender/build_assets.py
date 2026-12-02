"""Build the Evening Tide asset library and its web-ready GLB files."""

import math
import random
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[1]
WEB_MODELS = ROOT / "public" / "models"
BLEND_FILE = ROOT / "blender" / "evening-tide-assets.blend"
TEXTURES = ROOT / "public" / "textures"
sys.path.insert(0, str(ROOT / "blender"))
from boat_timber import FINISHES, make_timber, map_timber


def linear(channel):
    return channel / 12.92 if channel < 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def material(name, hex_color, roughness=0.72, metal=0.0, alpha=1.0, glow=0.0):
    name = f"Evening Tide · {name}"
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    rgb = tuple(linear(int(hex_color[i:i + 2], 16) / 255) for i in (0, 2, 4))
    mat.diffuse_color = (*rgb, alpha)
    mat.use_nodes = True
    shader = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Alpha"].default_value = alpha
    shader.inputs["Emission Color"].default_value = (*rgb, 1)
    shader.inputs["Emission Strength"].default_value = glow
    return mat


def setup_blender_surfaces(mats):
    images = {}

    def node_for(tree, filename, color_space, row):
        image = images.get(filename)
        if image is None:
            path = TEXTURES / filename
            if not path.is_file():
                return None
            image = bpy.data.images.load(str(path))
            image.colorspace_settings.name = color_space
            image.pack()
            images[filename] = image
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        node.location = (-660,row)
        return node

    maps = {
        "plaster":("plaster-diff.jpg","plaster-nor_gl.jpg","plaster-rough.jpg",None),
        "stone":("limestone-diff.jpg","limestone-nor_gl.jpg","limestone-rough.jpg",None),
        "paving":("pavers-diffuse.png","pavers-normal.png",None,"pavers-ao.png"),
    }
    groups = [("plaster",["ivory","blush","roof0","roof1","roof2","clay","copper"],.42),
              ("stone",["stone","bark"],.60),("paving",["paving"],.66)]
    for group,kinds,strength in groups:
        diffuse,normal,rough,ao = maps[group]
        for kind in kinds:
            tree = mats[kind].node_tree
            shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
            color = node_for(tree,diffuse,"sRGB",420)
            normal_tex = node_for(tree,normal,"Non-Color",120)
            if color:
                tint = tree.nodes.new("ShaderNodeMixRGB")
                tint.blend_type = "MULTIPLY"
                tint.location = (-370,420)
                tint.inputs[0].default_value = .33 if group!="paving" else .50
                tint.inputs[1].default_value = shader.inputs["Base Color"].default_value
                tree.links.new(color.outputs["Color"],tint.inputs[2])
                output = tint.outputs["Color"]
                occlusion = node_for(tree,ao,"Non-Color",-420) if ao else None
                if occlusion:
                    multiply = tree.nodes.new("ShaderNodeMixRGB")
                    multiply.blend_type = "MULTIPLY"
                    multiply.location = (-135,420)
                    multiply.inputs[0].default_value = .74
                    tree.links.new(output,multiply.inputs[1])
                    tree.links.new(occlusion.outputs["Color"],multiply.inputs[2])
                    output = multiply.outputs["Color"]
                tree.links.new(output,shader.inputs["Base Color"])
            if normal_tex:
                normal_node = tree.nodes.new("ShaderNodeNormalMap")
                normal_node.location = (-320,82)
                normal_node.inputs["Strength"].default_value = strength
                tree.links.new(normal_tex.outputs["Color"],normal_node.inputs["Color"])
                tree.links.new(normal_node.outputs["Normal"],shader.inputs["Normal"])
            roughness = node_for(tree,rough,"Non-Color",-165) if rough else None
            if roughness:
                tree.links.new(roughness.outputs["Color"],shader.inputs["Roughness"])


class Model:
    def __init__(self, name, collection):
        self.name = name
        self.collection = collection
        self.geometry = defaultdict(lambda: ([], [], []))

    def mesh(self, mat, vertices, faces, smooth=False):
        verts, polys, smoothing = self.geometry[mat]
        offset = len(verts)
        verts.extend(vertices)
        polys.extend(tuple(i + offset for i in face) for face in faces)
        smoothing.extend([smooth] * len(faces))

    def box(self, mat, xyz, size, rotation=(0, 0, 0)):
        half = Vector(size) * 0.5
        rotate = Euler(rotation).to_matrix()
        center = Vector(xyz)
        mat_name = mat.name.split(" · ")[-1]
        bevel_materials = {"ivory", "blush", "stone", "paving", "wood", "sage", "bronze"}
        maritime_plank = mat_name in FINISHES and min(size) >= .036
        if maritime_plank or (min(size) >= 0.15 and mat_name in bevel_materials):
            bevel = min(0.067 if mat_name in {"ivory","blush","stone","paving"} else 0.034,min(size)*0.165)
            solid = bmesh.new()
            try:
                bmesh.ops.create_cube(solid,size=1.0)
                for vert in solid.verts:
                    vert.co = Vector(tuple(vert.co[i]*size[i] for i in range(3)))
                bmesh.ops.bevel(solid,geom=list(solid.edges),offset=bevel,segments=3,
                               affect="EDGES",clamp_overlap=True)
                solid.verts.index_update()
                self.mesh(mat,[center+rotate @ v.co for v in solid.verts],
                          [tuple(v.index for v in face.verts) for face in solid.faces],smooth=True)
            finally:
                solid.free()
            return
        corners = [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                   (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
        verts = [center + rotate @ Vector(tuple(c[i] * half[i] for i in range(3))) for c in corners]
        self.mesh(mat, verts, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def roof_tile(self, mat, xyz, width, length, pitch):
        rotation = Euler((pitch,0,0)).to_matrix()
        center = Vector(xyz)
        points = []
        for end in (-1,1):
            for i in range(7):
                angle = math.pi*i/6
                points.append(center + rotation @ Vector((
                    -math.cos(angle)*width/2, end*length/2, math.sin(angle)*0.085,
                )))
        self.mesh(mat,points,[(i,i+1,i+8,i+7) for i in range(6)],smooth=True)
        self.mesh(mat,points,[tuple(range(6,-1,-1)),tuple(range(7,14))])

    def rings(self, mat, rings, cap=True, smooth=True):
        n = len(rings[0])
        faces = [(row*n+i, row*n+(i+1)%n, (row+1)*n+(i+1)%n, (row+1)*n+i)
                 for row in range(len(rings)-1) for i in range(n)]
        if cap:
            faces += [tuple(reversed(range(n))), tuple((len(rings)-1)*n+i for i in range(n))]
        self.mesh(mat, [vertex for ring in rings for vertex in ring], faces, smooth)

    def lathe(self, mat, xyz, profile, sides=32, cap=True):
        self.rings(mat, [[(xyz[0]+r*math.cos(i*math.tau/sides),
                           xyz[1]+r*math.sin(i*math.tau/sides), xyz[2]+z)
                          for i in range(sides)] for r,z in profile], cap)

    def rod(self, mat, start, end, radius, end_radius=None, sides=8):
        start, end = Vector(start), Vector(end)
        rotation = Vector((0,0,1)).rotation_difference(end-start)
        self.rings(mat, [[center + rotation @ Vector((r*math.cos(i*math.tau/sides), r*math.sin(i*math.tau/sides), 0))
                          for i in range(sides)] for center,r in [(start,radius),(end,end_radius or radius)]])

    def ellipsoid(self, mat, xyz, scale, sides=10, bands=7, jagged=0, seed=0):
        rng = random.Random(seed)
        x,y,z = xyz
        sx,sy,sz = scale
        rings = []
        for band in range(bands+1):
            phi = -math.pi/2 + (band+0.025)/(bands+0.05)*math.pi
            ring = []
            for side in range(sides):
                angle = side * math.tau / sides
                wobble = 1 + rng.uniform(-jagged,jagged)
                ring.append((x+sx*math.cos(angle)*math.cos(phi)*wobble,
                             y+sy*math.sin(angle)*math.cos(phi)*wobble,z+sz*math.sin(phi)*wobble))
            rings.append(ring)
        self.rings(mat,rings)

    def leaf(self, mat, root, direction, length, width, curl=0.08, roll=0.0):
        forward = Vector(direction).normalized()
        up = Vector((0,0,1))
        if abs(forward.dot(up)) > 0.93:
            up = Vector((0,1,0))
        side = forward.cross(up).normalized()
        normal = side.cross(forward).normalized()
        side, normal = (side*math.cos(roll)+normal*math.sin(roll),
                        normal*math.cos(roll)-side*math.sin(roll))
        root = Vector(root)
        outline = [(0,0),(.23,-.66),(.52,-1),(.75,-.58),(1,0),(.75,.58),(.52,1),(.23,.66)]
        vertices = [root + forward*(length*t) + side*(width*w)
                    + normal*length*(curl*t*t-abs(w)*0.025) for t,w in outline]
        vertices.append(root+forward*(length*.51)+normal*(length*curl*.38+width*.23))
        self.mesh(mat,vertices,[(8,i,(i+1)%8) for i in range(8)],smooth=True)

    def finish(self):
        for mat, (vertices, faces, smoothing) in self.geometry.items():
            name = self.name + " · " + mat.name.split(" · ")[-1]
            data = bpy.data.meshes.new(name)
            data.from_pydata(vertices, [], faces)
            data.update()
            for polygon, smooth in zip(data.polygons, smoothing):
                polygon.use_smooth = smooth
            kind = mat.name.split(" · ")[-1]
            if kind in FINISHES:
                map_timber(data,kind)
            texture_periods = {"ivory":2.8,"blush":2.8,"stone":1.45,"paving":2.7,
                               "clay":1.3,"copper":2.2,"bark":1.2,
                               "roof0":1.5,"roof1":1.5,"roof2":1.5}
            if kind in texture_periods:
                uv = data.uv_layers.new(name="Surface")
                period = texture_periods[kind]
                for face in data.polygons:
                    dx,dy,dz = (abs(axis) for axis in face.normal)
                    for index in face.loop_indices:
                        loc = data.vertices[data.loops[index].vertex_index].co
                        u,v = (loc.x,loc.y) if dz>=max(dx,dy) else ((loc.y,loc.z) if dx>dy else (loc.x,loc.z))
                        uv.uv[index].vector = (u/period,v/period)
            obj = bpy.data.objects.new(name, data)
            self.collection.objects.link(obj)
            data.materials.append(mat)
            if self.name in {"dock","rowboat"} and kind in FINISHES:
                modifier = obj.modifiers.new("Weighted timber edge normals", "WEIGHTED_NORMAL")
                modifier.mode = "FACE_AREA_WITH_ANGLE"
                modifier.keep_sharp = True
            if kind in {"ivory","blush","stone","paving","wood","sage","bronze"} and (
                self.name.startswith("cottage") or self.name in {"conservatory","pavilion","harbor-terrace"}
            ):
                normal = obj.modifiers.new("Area-weighted bevel normals", "WEIGHTED_NORMAL")
                normal.mode = "FACE_AREA_WITH_ANGLE"
                normal.keep_sharp = True
            if kind.startswith(("olive","cypress","roof","rose")) or kind in {"leaves","magenta"}:
                colors = data.color_attributes.new(name="Tide Tint",type="BYTE_COLOR",domain="POINT")
                bottom = min(v.co.z for v in data.vertices)
                span = max(0.12,max(v.co.z for v in data.vertices)-bottom)
                for vertex in data.vertices:
                    x,y,z = vertex.co
                    noise = 0.5 + 0.5*math.sin(x*4.6+y*7.7+z*2.3)
                    value = 0.78 + 0.13*(z-bottom)/span + 0.09*noise
                    colors.data[vertex.index].color = (value,value*0.99,value*0.96,1)


def cottage(model, mats, tall):
    rng = random.Random(56 if tall else 19)
    width, depth, eaves = (7.6, 5.8, 5.9) if tall else (6.0, 4.8, 3.6)
    wall = mats["ivory"] if tall else mats["blush"]
    x, y = width/2, depth/2
    ridge = eaves + 1.55
    model.box(mats["stone"], (0,0,0.15), (width+0.27,depth+0.27,0.48))
    model.box(wall, (0,0,eaves/2+0.1), (width,depth,eaves))
    for side in (-1, 1):
        xx = x * side
        gable = [(xx,-y,eaves),(xx,y,eaves),(xx,0,ridge)]
        model.mesh(wall, gable, [(0,1,2) if side>0 else (2,1,0)])
        pitch = math.atan2(ridge-eaves,y)
        roof_y = y/2 + 0.13
        model.box(mats["roof0"], (0,side*roof_y,(ridge+eaves)/2), (width+0.66, (y+0.53)/math.cos(pitch), 0.18), (-side*pitch,0,0))
        for course in range(math.ceil((y + 0.3)/0.39)):
            v = (course+0.5)*0.39
            for col in range(math.ceil((width + 0.55)/0.34)):
                u = -(width+0.38)/2 + col*0.34 + (course%2)*0.065
                z = ridge - (ridge-eaves)*v/y + 0.14
                color = rng.choices((0,1,2),weights=(5,6,2))[0]
                model.roof_tile(mats[f"roof{color}"], (u,side*v,z), 0.349, 0.47, -side*pitch)
    model.rod(mats["roof1"], (-x-0.27,0,ridge+0.10), (x+0.27,0,ridge+0.10), 0.14, sides=10)
    model.box(wall, (x*0.57,y*0.47,ridge), (0.53,0.58,1.53))
    model.box(mats["stone"], (x*0.57,y*0.47,ridge+0.72), (0.77,0.78,0.17))
    model.box(mats["dark"], (0,-y-0.045,1.24), (1.44,0.15,2.45))
    model.box(mats["sage"], (0,-y-0.14,1.2), (1.23,0.095,2.36))
    for j in range(8):
        model.box(mats["trim"], (-0.52+j*0.146,-y-0.193,1.18), (0.021,0.015,2.3))
    model.box(mats["stone"], (0,-y-0.37,0.09), (1.74,0.74,0.19))
    for side in (-1,1):
        model.box(mats["wood_dark"], (0,side*(y+0.23),eaves+0.02), (width+0.68,0.10,0.115))
        for floor in ([2.06,4.45] if tall else [2.10]):
            for offset in [-x*0.61,x*0.61]:
                front = side*(y+0.06)
                model.box(mats["dark"], (offset,front,floor), (1.02,0.16,1.4))
                model.box(mats["warm" if (offset<0 or floor>3) else "warm_dim"], (offset,front+side*0.09,floor), (0.80,0.04,1.18))
                model.box(mats["trim"], (offset,front+side*0.12,floor), (0.066,0.05,1.28))
                model.box(mats["trim"], (offset,front+side*0.12,floor+0.12), (0.86,0.05,0.065))
                model.box(mats["stone"], (offset,front+side*0.17,floor-0.70), (1.19,0.45,0.15))
                for hinge in [-0.69,0.69]:
                    model.box(mats["sage"], (offset+hinge,front+side*0.015,floor), (0.31,0.11,1.30))
                    for slat in range(10):
                        model.box(mats["trim"],(offset+hinge,front+side*0.064,floor-0.48+slat*0.102),
                                  (0.268,0.046,0.031),(side*0.18,0,0))
        model.box(mats["dark"], (side*(x+0.04),-0.62,2.3), (0.15,0.83,1.19))
        model.box(mats["warm_dim"], (side*(x+0.13),-0.62,2.3), (0.06,0.67,1.01))
    for index in [-1,1]:
        model.box(mats["bronze"], (index*1.05,-y-0.12,2.12), (0.23,0.24,0.46))
        model.box(mats["warm"], (index*1.05,-y-0.25,2.12), (0.17,0.15,0.31))
    for offset in [-x,x]:
        for course in range(int(eaves/0.45)):
            model.box(mats["stone"], (offset*0.967,-y-0.035,0.4+course*0.44),
                      (0.38+(course%2)*0.15,0.09,0.18))


def petal(model, mat, root, forward, across, normal, length, width, cup):
    """A cupped petal with a broad, rolled outer lip facing the viewer."""
    outline = [(0,.0),(.28,-.63),(.72,-1),(.94,-.66),(1,-.16),
               (.98,.29),(.9,.78),(.64,.97),(.23,.51)]
    vertices = [root + forward*(length*t) + across*(width*w) +
                normal*(cup*length*(t*t*.57+abs(w)*.21))
                for t,w in outline]
    vertices.append(root + forward*(length*.55) + normal*(length*cup*.035))
    model.mesh(mat,vertices,[(9,i,(i+1)%9) for i in range(9)],smooth=True)


def rose(model, mats, center, size, family, rotation):
    # Outer guard petals are the brightest broad surfaces, with more saturated
    # folds towards the heart. Tilt the blossom towards its side of the shrub.
    tiers = {
        'blush': ('rose','rose','rose_mid'),
        'pink': ('rose_mid','magenta','rose_mid'),
        'red': ('rose_red','rose_red','rose_dark'),
    }[family]
    up = Vector((math.cos(rotation)*.43,math.sin(rotation)*.43,1)).normalized()
    u = Vector((-math.sin(rotation),math.cos(rotation),0))
    v = up.cross(u)
    center = Vector(center)
    for tier, count in enumerate((7,5,4)):
        for k in range(count):
            a = k*math.tau/count + rotation*.53+tier*.59
            radial = math.cos(a)*u + math.sin(a)*v
            side = -math.sin(a)*u + math.cos(a)*v
            start = center + radial*size*(.075-tier*.015) + up*(size*tier*.061)
            forward = (radial + up*(.15+.46*tier)).normalized()
            normal = forward.cross(side).normalized()
            petal(model,mats[tiers[tier]],start,forward,side,normal,
                  size*(1-tier*.22),size*(.49-tier*.065),.47+.035*math.sin(a*3))
    model.ellipsoid(mats['rose_dark' if family=='red' else 'magenta'],
                    center+up*(size*.38),(size*.14,size*.14,size*.15),sides=7,bands=4)


def flower_pot(model, mats, x, y, scale, seed):
    rng = random.Random(seed)
    pot = [(0.224,0),(0.247,0.035),(0.26,0.09),(0.293,0.20),(0.330,0.34),
           (0.354,0.385),(0.367,0.388),(0.370,0.422),(0.353,0.447),(0.327,0.442),(0.321,0.41),
           (0.302,0.365)]
    model.lathe(mats["clay"],(x,y,0),[(r*scale,z*scale) for r,z in pot],sides=32,cap=False)
    model.lathe(mats["soil"],(x,y,0),[(0.309*scale,0.357*scale),(0.310*scale,0.369*scale)],sides=27)
    for branch in range(11):
        a = branch*2.399+rng.uniform(-.21,.19)
        length = rng.uniform(.19,.42)*scale
        end = Vector((x+math.cos(a)*length,y+math.sin(a)*length,rng.uniform(.62,.99)*scale))
        start = Vector((x+(rng.random()-.5)*.18*scale,y+(rng.random()-.5)*.14*scale,.359*scale))
        middle = start.lerp(end,.59)+Vector((0,0,.08*scale))
        model.rod(mats["leaves"],start,middle,.0124*scale,.0084*scale,sides=6)
        model.rod(mats["leaves"],middle,end,.0084*scale,.004*scale,sides=5)
        for i in range(7):
            phase = a+i*2.36
            root = middle.lerp(end,i/8)
            model.leaf(mats["leaves" if i%3 else "foliage_light"],root,
                       (math.cos(phase),math.sin(phase),rng.uniform(-.21,.57)),rng.uniform(.121,.225)*scale,
                       rng.uniform(.033,.067)*scale,curl=.16,roll=rng.uniform(-1,1))
        if branch != 7:
            palette = ('pink','red','blush','pink','red','blush')
            rose(model,mats,end,rng.uniform(.077,.112)*scale,palette[(branch+seed)%6],a)


def conservatory(model, mats):
    w, d, wall, rise = 5.4, 4.05, 3.45, 2.2
    model.box(mats["stone"], (0,0,0.15), (2*w+0.8,2*d+0.65,0.32))
    model.box(mats["paving"], (0,0,0.33), (2*w,2*d,0.12))
    for x in (-w,w):
        model.box(mats["stone"], (x,0,0.69), (0.36,d*2+0.43,0.79))
    for y in (-d,d):
        for x in (-3.23,3.23):
            model.box(mats["stone"], (x,y,0.69), (4.46,0.35,0.79))

    def arch(theta, y):
        return (w*math.cos(theta),y,wall+rise*math.sin(theta))

    ys = [-d + j*d/3 for j in range(7)]
    thetas = [math.pi*j/18 for j in range(19)]
    for y in ys:
        for i in range(len(thetas)-1):
            model.rod(mats["bronze"], arch(thetas[i],y), arch(thetas[i+1],y), 0.051, sides=6)
        for x in (-w,w):
            model.box(mats["bronze"], (x,y,2.22), (0.11,0.11,2.43))
    for theta in thetas[::3]:
        model.rod(mats["bronze"], arch(theta,-d), arch(theta,d), 0.043, sides=6)
    for i in range(len(thetas)-1):
        a,b = thetas[i:i+2]
        model.mesh(mats["glass"], [arch(a,-d),arch(a,d),arch(b,d),arch(b,-d)], [(0,1,2,3)])
    for x in (-w,w):
        model.box(mats["glass"], (x,0,2.29), (0.019,2*d,2.34))
        for z in (1.11,2.12,wall):
            model.box(mats["bronze"], (x,0,z), (0.09,2*d+0.18,0.08))
    for y in (-d,d):
        for x in (-4.0,-2.5,-0.98,0.98,2.5,4.0):
            top = wall+rise*math.sqrt(1-(x/w)**2)
            model.box(mats["bronze"], (x,y,(top+1.0)/2), (0.085,0.085,top-1))
        for sign in (-1,1):
            model.box(mats["glass"], (sign*3.21,y,2.25), (4.40,0.018,2.4))
        model.mesh(mats["glass"], [(0,y,wall)] + [arch(theta,y) for theta in thetas],
                   [(0,i+1,i+2) for i in range(len(thetas)-1)])
        model.box(mats["bronze"], (0,y,3.37), (2*w,0.09,0.09))
    model.box(mats["bronze"], (0,d,1.92), (0.085,0.07,3.15))
    model.box(mats["glass"], (0,d,1.91), (1.9,0.04,3.16))
    for y in [-2.15,0,2.15]:
        model.rod(mats["bronze"], (0,y,wall+rise-0.1), (0,y,3.13), 0.032)
        model.ellipsoid(mats["warm"], (0,y,3.03), (0.21,0.21,0.25))
        for x in [-3.32,3.32]:
            flower_pot(model,mats,x,y,1.48,int((x+5)*20+y*3))
    for i in range(6):
        flower_pot(model,mats,-4.82+i*1.94,-d-0.78,0.76 + 0.16*(i%2),10+i)


def pavilion(model,mats):
    model.lathe(mats["stone"], (0,0,0), [(4.4,0),(4.4,0.20),(4.03,0.20),(4.03,0.44),(3.73,0.44),(3.73,0.66)], sides=48)
    model.lathe(mats["paving"], (0,0,0), [(3.69,0.65),(3.69,0.70)], sides=48)
    for i in range(6):
        angle = (i+0.5)*math.tau/6
        x,y = 3.16*math.cos(angle),3.16*math.sin(angle)
        model.lathe(mats["ivory"], (x,y,0), [(0.34,0.69),(0.34,0.85),(0.23,0.94),
                    (0.23,1.06),(0.19,3.82),(0.25,3.93),(0.29,4.06),(0.29,4.23)], sides=12)
    profile = [(3.95,4.16),(3.99,4.30),(3.66,4.49),(3.15,4.66),(2.65,4.94),
               (2.10,5.32),(1.55,5.77),(1.18,6.28),(0.94,6.60),(0.44,6.78),(0.14,6.82)]
    model.lathe(mats["copper"], (0,0,0), profile, sides=64)
    model.lathe(mats["bronze"], (0,0,0), [(3.99,4.23),(4.03,4.33),(3.84,4.44)], sides=64)
    for i in range(16):
        a = i*math.tau/16
        points = [(r*math.cos(a),r*math.sin(a),z+0.035) for r,z in profile[1:]]
        for start,end in zip(points,points[1:]):
            model.rod(mats["copper_edge"],start,end,0.047,sides=6)
    model.lathe(mats["bronze"], (0,0,0), [(0.15,6.78),(0.13,7.08),(0.055,7.44)], sides=14)
    model.ellipsoid(mats["copper_edge"], (0,0,7.10),(0.19,0.19,0.19))
    model.rod(mats["bronze"], (0,0,4.36), (0,0,3.20), 0.026)
    model.lathe(mats["dark"], (0,0,0), [(0.36,2.82),(0.36,2.89),(0.11,3.24)], sides=10)
    model.ellipsoid(mats["warm"], (0,0,2.89), (0.20,0.20,0.18))
    for x in [-1.12,1.12]:
        model.box(mats["wood"], (x,1.60,1.11), (1.64,0.47,0.16))
        model.box(mats["wood"], (x,1.83,1.45), (1.64,0.13,0.33))
        for foot in [-0.61,0.61]:
            model.box(mats["bronze"], (x+foot,1.60,0.91), (0.12,0.34,0.39))
    for i, (x,y) in enumerate([(-2.1,-2.2),(2.2,-2.12),(-2.12,2.18)]):
        flower_pot(model, mats, x, y, 0.96, i+98)


def dock(model,mats):
    rng = random.Random(49)
    for i in range(27):
        model.box(mats["wharf_deck"],(0,i*0.34,rng.uniform(-.002,.002)),
                  (2.82+rng.uniform(-0.06,0.06),.328,0.19))
        for x in (-.92,.92):
            model.lathe(mats["bronze"],(x,i*.34,.095),[(.0145,0),(.014,.0035),(.011,.005)],sides=12)
    for x in (-0.92,0.92):
        model.box(mats["boat_floor"],(x,4.42,-0.20),(0.24,9.38,0.27))
    for i in range(5):
        for x in (-1.29,1.29):
            y = 0.24+i*2.06
            top = .535+rng.uniform(-.024,.024)
            model.lathe(mats["wharf_pile"],(x,y,0),[(.128,-4.6),(.143,-1.18),
                (.138,.16),(.137,top-.050),(.134,top-.021),(.125,top-.008)],sides=36,cap=False)
            model.lathe(mats["wharf_end"],(x,y,top),[(.125,-.008),(.118,-.002),(.106,0)],sides=36)
            for wrap in range(3):
                h = .236 + wrap*.044
                model.lathe(mats["rope"],(x,y,h),[(.139,0),(.154,.005),(.159,.018),
                    (.153,.034),(.140,.039)],sides=32,cap=False)


def batten(model,mat,path,width,thickness):
    vertices=[]
    faces=[]
    for x,y,z in path:
        vertices.extend([(x-width/2,y-thickness/2,z),(x+width/2,y-thickness/2,z),
                         (x+width/2,y+thickness/2,z),(x-width/2,y+thickness/2,z)])
    for i in range(len(path)-1):
        for j in range(4):
            a=i*4+j
            b=i*4+(j+1)%4
            faces.append((a,b,b+4,a+4))
    faces.extend([(3,2,1,0),tuple(range(len(vertices)-4,len(vertices)))])
    model.mesh(mat,vertices,faces,smooth=True)


def boat(model,mats):
    sides=64
    def outline(scale, z):
        return [(1.18*scale*math.sin(i*math.tau/sides)*(0.84-0.19*math.cos(i*math.tau/sides)),
                 2.74*scale*math.cos(i*math.tau/sides),z+0.32*abs(math.cos(i*math.tau/sides))**5)
                for i in reversed(range(sides))]
    hull = [(.46,-.43),(.64,-.36),(.82,-.19),(.92,.025),(1.00,.27)]
    # Each clinker strake laps the one below, casting a narrow continuous seam.
    for (ra,za),(rb,zb) in zip(hull,hull[1:]):
        model.rings(mats["boat_hull"],[outline(ra,za),outline(ra+.013,za+.009),
            outline(rb+.004,zb-.010),outline(rb,zb)],cap=False)
    keel=outline(.46,-.43)
    model.mesh(mats["boat_hull"],keel,[tuple(reversed(range(sides)))])
    model.rings(mats["boat_stripe"],[outline(.965,.14),outline(.982,.18)],cap=False)
    for (ra,za),(rb,zb) in zip([(.49,-.29),(.68,-.16),(.81,-.02),(.89,.12)],
                                 [(.68,-.16),(.81,-.02),(.89,.12),(.952,.29)]):
        model.rings(mats["boat_inner"],[outline(rb,zb),outline(ra-.005,za+.010),outline(ra,za)],cap=False)
    model.rings(mats["boat_trim"],[outline(1.005,.248),outline(1.022,.266),outline(1.026,.310),
        outline(1.017,.333),outline(.968,.337),outline(.951,.326),outline(.948,.293)],cap=False)
    for j in range(7):
        model.box(mats["boat_floor"],((j-3)*.143,0,-.084),(.139,3.68-abs(j-3)*.27,.045))
    def beam_at(y,scale):
        c=max(-1.,min(1.,y/(2.74*scale)))
        return 1.18*scale*math.sqrt(max(0.,1-c*c))*(.84-.19*c)
    for y in (-1.61,-1.05,-.55,0,.55,1.05,1.61):
        for side in (-1,1):
            rib=[]
            for r,z in ((.60,-.21),(.72,-.126),(.803,-.014),(.87,.122),(.928,.25)):
                rise=.32*min(1,abs(y/(2.74*r)))**5
                rib.append((side*(beam_at(y,r)-.018),y,z+rise))
            batten(model,mats["boat_trim"],rib,.052,.064)
    for y in (-1.22,0,1.23):
        half=beam_at(y,.925)-.008
        for end in (-1,1):
            model.box(mats["boat_seat"],(0,y+end*.083,.147),(half*2,.159,.067))
            for sx in (-1,1):
                model.lathe(mats["bronze"],(sx*(half-.081),y+end*.083,.1805),
                    [(.014,0),(.015,.003),(.010,.007)],sides=12)
    shaft_start=Vector((-.69,-1.48,.27))
    shaft_end=Vector((.48,1.10,.299))
    model.rod(mats["boat_oar"],shaft_start,shaft_end,.033,.042,sides=24)
    travel=(shaft_end-shaft_start).normalized()
    across=Vector((travel.y,-travel.x,0)).normalized()
    blade=[]
    for distance,width,thick in ((-.02,.040,.029),(.09,.069,.026),(.25,.118,.022),
                                 (.47,.129,.018),(.60,.106,.016),(.64,.038,.011)):
        center=shaft_end+distance*travel
        blade.append([center+across*(width*math.cos(i*math.tau/18))+Vector((0,0,thick*math.sin(i*math.tau/18)))
                      for i in range(18)])
    model.rings(mats["boat_oar"],blade)


def olive_shoot(model, mats, start, angle, rise, reach, tone, rng):
    """Opposite leaves grow down an arched young olive shoot."""
    root = Vector(start)
    along = Vector((math.cos(angle), math.sin(angle), rise))
    lift = Vector((0,0,1))
    end = root + along*reach + lift*(reach*.11)
    # A tapered three-plane twig needs no end caps below its first leaves.
    along_side = Vector((-math.sin(angle), math.cos(angle), 0))*.009
    points=[root-along_side, root+along_side, root+lift*.012, end]
    model.mesh(mats["olive0"],points,[(0,1,3),(1,2,3),(2,0,3)],smooth=True)
    for row in range(5):
        t = .16+row*.176
        anchor = root + along*reach*t + lift*(reach*.11*t*t)
        opening = .96 - .40*t
        for sign in (-1,1):
            yaw = angle + sign*(opening+rng.uniform(-.14,.14))
            heading = Vector((math.cos(yaw),math.sin(yaw),rise*.39+rng.uniform(-.33,.40))).normalized()
            across = Vector((-heading.y,heading.x,rng.uniform(-.26,.27))).normalized()
            length = reach * rng.uniform(.38,.55)*(1.09-.32*t)
            width = length*rng.uniform(.19,.235)
            middle = anchor + heading*(length*.40)
            left = middle + across*width
            right = middle - across*width
            ridge = middle + lift*(width*.22)
            tip = anchor + heading*length + lift*(length*(t*.15-.105))
            color = max(0,min(3,tone + rng.choice([-1,0,0,0,1])))
            if row % 2:
                model.mesh(mats[f"olive{color}"],[anchor,left,ridge,right,tip],
                           [(0,2,1),(0,3,2),(1,2,4),(2,3,4)],smooth=True)
            else:
                model.mesh(mats[f"olive{color}"],[anchor,left,tip,right],
                           [(0,2,1),(0,3,2)],smooth=True)


def olive(model,mats):
    rng = random.Random(186)
    lateral_rng = random.Random(725)
    foot = Vector((0,0,0))
    knot = Vector((-.18,.11,.78))
    fork = Vector((.08,.01,1.41))
    model.rod(mats["bark"], foot, knot, .27, .22, sides=13)
    model.rod(mats["bark"], knot, fork, .22, .16, sides=12)
    for n in range(5):
        a = n*2.399
        root = (math.cos(a)*rng.uniform(.48,.75),math.sin(a)*rng.uniform(.49,.71),-.03)
        model.rod(mats["bark"],root,foot,.053,.15,sides=7)
    for arm in range(3):
        phi = arm*math.tau/3 + (.32,-.16,.18)[arm]
        elbow = fork + Vector((math.cos(phi)*.62,math.sin(phi)*.63,.49+arm*.11))
        model.rod(mats["bark"],fork,elbow,.15-.011*arm,.085,sides=10)
        for fork_index in range(3):
            a = phi + (fork_index-1)*.66 + rng.uniform(-.13,.13)
            extent = rng.uniform(1.0,1.52)
            outer = elbow+Vector((math.cos(a)*extent,math.sin(a)*extent,rng.uniform(.38,.89)))
            model.rod(mats["bark"],elbow,outer,.084,.033,sides=8)
            # Stagger primary clusters both horizontally and vertically. Inner
            # shoots hang lower, the leading spur carries the crown upward.
            for b in range(5):
                axis = a + (b-2)*.58 + rng.uniform(-.18,.18)
                root = elbow.lerp(outer, (.32,.57,.86,.69,.43)[b])
                h = rng.uniform(.29,.86) + (.15 if b==2 else -.09)
                h += .48 if (arm+fork_index)%3==0 else -.16
                length = rng.uniform(.46,.88)
                cluster = root + Vector((math.cos(axis)*length,math.sin(axis)*length,h))
                model.rod(mats["bark"], root, cluster, .035, .009, sides=5)
                size = rng.uniform(.50,.83)
                if b in (1, 3):
                    # Side fork just inside the crown, with two opposing leafy shoots.
                    base = root.lerp(cluster,.54)
                    azimuth = axis + (1 if b == 1 else -1)*1.12
                    tip = base + Vector((.34*math.cos(azimuth),.34*math.sin(azimuth),.24))
                    model.rod(mats["bark"], base, tip, .018, .005, sides=5)
                    for spread in (-.68,.74):
                        olive_shoot(model,mats,tip,azimuth+spread,.15+spread*.34,
                                    size*.79,1,lateral_rng)
                # This inner fork fills the space between the large scaffold limbs.
                for sprig in range(6):
                    direction = axis + (sprig-2.5)*.88 + rng.uniform(-.20,.20)
                    base = root.lerp(cluster,.24+sprig*.143)
                    rise = rng.uniform(-.70,.82) + (.29 if b==2 else -.08)
                    olive_shoot(model,mats,base,direction,rise,size*rng.uniform(.83,1.19),
                                2 if sprig>=3 else 1,rng)
        # Short crown leaders through the central fork avoid a hollow-top ring.
        leader = fork.lerp(elbow,.41) + Vector((.21*math.cos(phi),.21*math.sin(phi),1.28))
        model.rod(mats["bark"],fork.lerp(elbow,.41),leader,.051,.015,sides=6)
        for n in range(12):
            angle=phi+n*2.399
            base=elbow.lerp(leader,.31+n*.053)
            olive_shoot(model,mats,base,angle,rng.uniform(.21,.87),rng.uniform(.50,.78),2,rng)


def cypress_spray(model, mat, origin, angle, reach, width, rise):
    """Flattened, forked fans of scale foliage, each with a raised central shoot."""
    axis = Vector((math.cos(angle)*reach,math.sin(angle)*reach,rise))
    side = Vector((-math.sin(angle),math.cos(angle),0))
    outer = Vector((math.cos(angle),math.sin(angle),0))
    verts, faces = [], []
    for sign in [-1,1]:
        for j in range(3):
            start=.11+j*.16
            end=.52+j*.18
            def tip(t, fraction, skin):
                return origin + t*axis + side*(sign*width*fraction) + outer*(skin*width)
            base=tip(start,.04,.09)
            broad=tip(start+.19,.96-j*.14,.09)
            peak=tip(end,1.24-j*.18,.04)
            inner=tip(end-.035,.16,.05)
            vein=tip(start+.24,.45,.28)
            n=len(verts)
            verts.extend([base,broad,peak,inner,vein])
            faces.extend([(n,n+1,n+4),(n+1,n+2,n+4),(n+2,n+3,n+4),(n+3,n,n+4)])
    n=len(verts)
    verts.extend([origin,origin+axis*.55-side*width*.22,origin+axis*.65+outer*width*.24,
                  origin+axis*1.09,origin+axis*.55+side*width*.22])
    faces.extend([(n,n+1,n+2),(n+1,n+3,n+2),(n+3,n+4,n+2),(n+4,n,n+2)])
    model.mesh(mat,verts,faces,smooth=True)


def cypress(model,mats):
    rng = random.Random(48)
    model.rod(mats["bark"],(0,0,0),(.055,.035,4.77),.16,.027,sides=11)
    # Broader low and middle fans overlap in dense, upward-growing whorls.
    # An off-axis leader and unequal tips break rotational symmetry.
    for tier in range(14):
        t = tier/13
        level=.40+4.14*t
        radius=(.54+.47*math.sin(t*math.pi*.99))*(1.-t*.93)
        core=Vector((.08*math.sin(t*4.2)+.035*t,.06*math.sin(t*3.8+1.),level))
        shoots=8 if tier<10 else 5
        for branch in range(shoots):
            angle=tier*2.399+branch*math.tau/shoots+rng.uniform(-.18,.18)
            extent=radius*rng.uniform(.76,1.19)
            root=core+Vector((math.cos(angle)*extent*.13,math.sin(angle)*extent*.13,rng.uniform(-.1,.10)))
            length=(.52+.15*(1-t))*rng.uniform(.82,1.21)
            span=(.13+.12*(1-t))*rng.uniform(.85,1.13)
            color=mats[f"cypress{rng.choices([0,1,2],[.26,.48,.26])[0]}"]
            cypress_spray(model,color,root,angle,extent,span,length)
            stem=root+Vector((math.cos(angle)*extent*.42,math.sin(angle)*extent*.42,length*.31))
            side=1 if branch%2 else -1
            cypress_spray(model,mats[f"cypress{(tier+branch)%3}"],stem,angle+side*.74,
                          extent*.64,span*.74,length*rng.uniform(.81,1.22))
            if 2 <= tier <= 9 and branch % 3 == 0:
                cypress_spray(model,color,stem,angle-side*.83,extent*.60,span*.78,length*.92)


def seagull(model,mats):
    model.ellipsoid(mats["gull_white"], (0,-0.014,0.0),(0.146,0.35,0.12), sides=15,bands=10)
    model.ellipsoid(mats["gull_wing"], (0,-0.057,0.057),(0.128,0.252,0.076), sides=14,bands=8)
    model.ellipsoid(mats["gull_white"], (0,0.277,0.067),(0.079,0.117,0.075), sides=13,bands=9)
    model.ellipsoid(mats["gull_white"], (0,0.183,0.047),(0.093,0.125,0.089), sides=13,bands=8)
    model.rod(mats["gull_beak"], (0,0.352,0.057),(0,0.447,0.045),0.032,0.008, sides=8)
    for sign in (-1,1):
        model.ellipsoid(mats["gull_tip"],(sign*0.067,0.302,0.099),(0.012,0.013,0.012),sides=8,bands=5)
    tail = [(0,-0.217,0.021),(-0.105,-0.42,-0.009),(0,-0.45,0.0),(0.105,-0.42,-0.009)]
    model.mesh(mats["gull_white"],tail,[(0,1,2),(0,2,3)])

    profile = [
        (0.002,0.172,-0.19,0.016), (0.13,0.193,-0.176,0.035), (0.29,0.170,-0.151,0.062),
        (0.40,0.149,-0.135,0.073), (0.52,0.103,-0.141,0.065), (0.62,0.040,-0.159,0.054),
        (0.72,-0.023,-0.182,0.041), (0.79,-0.081,-0.200,0.023), (0.85,-0.138,-0.209,0.004),
        (0.88,-0.182,-0.202,-0.003),
    ]
    for sign, side in [(-1,"left"),(1,"right")]:
        wing = Model(f"seagull-{side}",model.collection)
        leading = [(sign*x,a,z) for x,a,b,z in profile]
        trailing = [(sign*x,b,z-0.012 if i%3 else z-0.021) for i,(x,a,b,z) in enumerate(profile)]
        crest = [(sign*x,a*0.65+b*0.35,z+0.030*(1-x/0.94)) for x,a,b,z in profile]
        for i in range(len(profile)-1):
            mat = mats["gull_wing"] if i<6 else mats["gull_tip"]
            for near,far in [(leading,crest),(crest,trailing)]:
                vertices = [near[i],far[i],far[i+1],near[i+1]]
                face = (0,1,2,3) if sign>0 else (3,2,1,0)
                wing.mesh(mats["gull_white"] if i==7 and near is crest else mat, vertices,[face],smooth=True)
        wing.finish()
        for obj in model.collection.objects:
            if obj.name.startswith(wing.name + " ·"):
                obj.location.x = sign*0.12


def lantern(model,mats):
    model.lathe(mats["dark"], (0,0,0), [(0.25,0),(0.26,0.12),(0.13,0.21),(0.056,1.87)], sides=10)
    model.box(mats["bronze"], (0,0,1.89),(0.31,0.31,0.11))
    model.box(mats["warm"], (0,0,2.13),(0.23,0.23,0.40))
    for x in [-0.137,0.137]:
        for y in [-0.137,0.137]:
            model.rod(mats["dark"],(x,y,1.92),(x,y,2.35),0.027,sides=5)
    model.lathe(mats["dark"], (0,0,0), [(0.24,2.34),(0.16,2.42),(0.03,2.61)], sides=4)


def terrace(model, mats):
    model.box(mats["stone"], (0,0,0.08),(7.8,4.85,0.22))
    for i in range(9):
        for j in range(7):
            x = (i-4)*0.84 + (j%2)*0.15
            model.box(mats["paving"], (x,(j-3)*0.66,0.20),(0.81,0.63,0.075))
    for x in [-3.45,3.45]:
        for y in [-1.89,1.89]:
            model.box(mats["wood_dark"], (x,y,1.28),(0.19,0.19,2.35))
            model.box(mats["stone"], (x,y,0.31),(0.30,0.30,0.17))
        model.box(mats["wood"], (x,0,2.44),(0.13,4.04,0.13))
    for y in [-1.93,1.93]:
        model.box(mats["wood_dark"], (0,y,2.50),(7.23,0.18,0.16))
        for i in range(16):
            x = -3.45+i*0.46
            x_next = min(3.45,x+0.46)
            z = 2.46-0.30*(1-(x/3.45)**2)
            z_next = 2.46-0.30*(1-(x_next/3.45)**2)
            if x_next > x+0.01:
                model.rod(mats["dark"],(x,y,z),(x_next,y,z_next),0.021,sides=5)
            if i%2:
                model.ellipsoid(mats["warm"],(x,y,z-0.061),(0.054,0.054,0.084),sides=7,bands=4)
    for idx,x in enumerate([-2.03,0,2.03]):
        model.lathe(mats["wood"], (x,0.24,0), [(0.44,0.94),(0.44,1.01)], sides=20)
        model.lathe(mats["bronze"], (x,0.24,0), [(0.24,0.22),(0.067,0.31),(0.047,0.97)], sides=12)
        model.lathe(mats["dark"], (x,0.24,0), [(0.097,1.01),(0.097,1.10),(0.068,1.22)], sides=10)
        model.ellipsoid(mats["warm"],(x,0.24,1.16),(0.046,0.046,0.062),sides=7,bands=4)
        for side in [-1,1]:
            y = 0.24+side*0.82
            model.box(mats["wood"],(x,y,0.64),(0.43,0.39,0.063))
            model.box(mats["wood_dark"],(x,y+side*0.18,0.86),(0.41,0.075,0.41))
            for chair_x in (-0.17,0.17):
                for chair_y in (-0.15,0.15):
                    model.rod(mats["bronze"],(x+chair_x,y+chair_y,0.24),(x+chair_x,y+chair_y,0.64),0.023)
        if idx != 1:
            flower_pot(model,mats,x*1.45,-1.46,0.96,idx+16)


def wildflowers(model,mats):
    rng = random.Random(44)
    for i in range(30):
        angle = rng.random()*math.tau
        radius = math.sqrt(rng.random())
        x = math.cos(angle)*radius*.70
        y = math.sin(angle)*radius*.62
        z = rng.uniform(.24,.63)*(1.04-radius*.29)
        base = Vector((x*.61,y*.64,0))
        blossom = Vector((x,y,z))
        model.rod(mats["leaves"],base,blossom,.009,.004,sides=5)
        for j in range(2):
            leaf_angle = angle+1.43+j*2.71
            model.leaf(mats["leaves"],base.lerp(blossom,.31+j*.21),
                       (math.cos(leaf_angle),math.sin(leaf_angle),.44),rng.uniform(.085,.16),.023,curl=.18)
        choices = ('rose','rose_mid','rose_red','cream','rose','rose_red','magenta','lavender')
        mat = mats[choices[i%len(choices)]]
        petal_size = rng.uniform(.040,.066)
        up = Vector((.43*math.cos(angle),.43*math.sin(angle),1)).normalized()
        across = Vector((-math.sin(angle),math.cos(angle),0))
        away = up.cross(across)
        for j in range(5):
            shift = j*math.tau/5+angle
            forward = math.cos(shift)*across + math.sin(shift)*away
            side = up.cross(forward)
            pts = [blossom,blossom+forward*petal_size*.72-side*petal_size*.44+up*.006,
                   blossom+forward*petal_size+up*.012,
                   blossom+forward*petal_size*.70+side*petal_size*.44+up*.008,
                   blossom+forward*petal_size*.54+up*.001]
            model.mesh(mat,pts,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],smooth=True)
        ring = [blossom+Vector((.009*math.cos(i*math.tau/6),.009*math.sin(i*math.tau/6),.008)) for i in range(6)]
        model.mesh(mats["pollen"],ring,[(0,1,2,3,4,5)])


def bougainvillea(model,mats):
    rng = random.Random(97)
    for branch in range(11):
        phase = rng.uniform(-1,1)
        x_end = phase*rng.uniform(.58,1.38)
        height = rng.uniform(1.52,2.68)
        y_end = rng.uniform(-.38,.15)
        points = []
        for index in range(12):
            t = index / 11
            x = x_end*t+math.sin(t*8.9+phase)*.21*math.sin(t*math.pi)
            y = y_end*t+math.sin(t*10+phase)*.07
            z = height*t+.14*math.sin(t*math.pi)
            points.append(Vector((x,y,z)))
        for index,(start,end) in enumerate(zip(points,points[1:])):
            radius = .033-index*.00235
            model.rod(mats["vine"],start,end,radius,max(.005,radius*.88),sides=7)
            if index<2:
                continue
            for j in range(3):
                angle = rng.uniform(-math.pi,math.pi)
                heading = Vector((math.cos(angle),math.sin(angle)*.81,rng.uniform(-.36,.71)))
                base = start.lerp(end,rng.uniform(.16,1.0))
                joint = base+heading.normalized()*rng.uniform(.035,.11)
                model.rod(mats["vine"],base,joint,.0055,.003,sides=5)
                leaf_mat = mats["leaves" if j%3 else "foliage_light"]
                model.leaf(leaf_mat,joint,heading,rng.uniform(.106,.206),rng.uniform(.036,.068),
                           curl=rng.uniform(-.06,.22),roll=rng.uniform(-1.4,1.4))
                if index<4 or rng.random()<.41:
                    continue
                flower = joint+Vector((rng.uniform(-.044,.044),rng.uniform(-.065,.022),.043))
                for k in range(3):
                    direction = angle+k*2.094
                    hues = (('rose','rose','rose_mid'),('magenta','magenta','rose_mid'),
                            ('rose_red','rose_dark','rose_red'))
                    color = hues[(branch//2+index//3+j//2)%3][k]
                    model.leaf(mats[color],flower,
                               (math.cos(direction),math.sin(direction)*.76,rng.uniform(.19,.62)),
                               rng.uniform(.078,.129),rng.uniform(.035,.056),curl=.28,roll=rng.uniform(-.68,.68))
                model.ellipsoid(mats["cream"],flower+Vector((0,0,.020)),(.009,.009,.013),sides=6,bands=4)


def build():
    WEB_MODELS.mkdir(parents=True, exist_ok=True)
    palette = {
        "ivory":"ebd5b9", "blush":"d9aba0", "stone":"9e8974", "paving":"c4a889",
        "roof0":"a45947","roof1":"ab6350","roof2":"955140","sage":"4b6252",
        "trim":"39483a","dark":"342c2e","warm_dim":"eaa666","bronze":"806044",
        "copper":"88745d","copper_edge":"bc8461","wood":"a57455","wood_dark":"614739",
        "rope":"b0a18a","boat":"5c716d","bark":"614f36","clay":"ab684e",
        "leaves":"526543","foliage_light":"78885b","vine":"6f583a","soil":"514034","pollen":"c39948",
        "rose":"ffa9c6","rose_mid":"f44783","rose_red":"d72c39","rose_dark":"982039",
        "cream":"efdbc4","magenta":"cd2b75","lavender":"a38fbe",
        "olive0":"4c5b3c","olive1":"62734a","olive2":"7b8b60","olive3":"949c74",
        "cypress0":"344a37","cypress1":"435b41","cypress2":"5e6d50",
        "gull_white":"f2eade","gull_wing":"a0aab0","gull_tip":"303c4a","gull_beak":"d4a042",
    }
    mats = {name:material(name,value) for name,value in palette.items()}
    make_timber(mats)
    for kind in palette:
        if kind.startswith("rose") or kind == "magenta":
            mats[kind] = material(kind,palette[kind],.64)
        elif kind.startswith(("olive","cypress")) or kind in {"leaves","foliage_light","lavender","cream"}:
            mats[kind] = material(kind,palette[kind],0.9)
    mats["glass"] = material("glass","a6c0b2",0.17,0.08,0.20)
    mats["warm"] = material("warm","ffd097",0.4,glow=2.1)
    mats["warm_dim"] = material("warm_dim","eaa666",0.5,glow=1.15)
    assets = {
        "cottage-tall": lambda m: cottage(m,mats,True),
        "cottage-low": lambda m: cottage(m,mats,False),
        "conservatory": lambda m: conservatory(m,mats),
        "pavilion": lambda m: pavilion(m,mats),
        "dock": lambda m: dock(m,mats),
        "rowboat": lambda m: boat(m,mats),
        "olive": lambda m: olive(m,mats),
        "cypress": lambda m: cypress(m,mats),
        "lantern": lambda m: lantern(m,mats),
        "harbor-terrace": lambda m: terrace(m,mats),
        "wildflowers": lambda m: wildflowers(m,mats),
        "bougainvillea": lambda m: bougainvillea(m,mats),
        "seagull": lambda m: seagull(m,mats),
    }
    original = bpy.context.window.scene
    standalone = bpy.app.background and not bpy.data.filepath
    library = bpy.data.scenes.new("Evening Tide | Asset Library")
    library.unit_settings.system = "METRIC"
    for area in bpy.context.screen.areas if standalone else ():
        if area.type == "VIEW_3D":
            view = area.spaces.active.region_3d
            view.view_distance = 63
            view.view_location = (0, 0, 1.6)
            view.view_rotation = Euler((math.radians(57), 0, math.radians(25))).to_quaternion()
            area.spaces.active.shading.color_type = "MATERIAL"
    try:
        bpy.context.window.scene = library
        for index,(name,build_model) in enumerate(assets.items()):
            collection = bpy.data.collections.new(name)
            library.collection.children.link(collection)
            model = Model(name,collection)
            build_model(model)
            model.finish()
            result = bpy.ops.export_scene.gltf(
                filepath=str(WEB_MODELS / (name + ".glb")), export_format="GLB",
                collection=collection.name, export_animations=False, export_apply=True,
                export_vertex_color="ACTIVE",
            )
            if "FINISHED" not in result:
                raise RuntimeError(f"GLB export failed for {name}: {result}")
            offset = Vector(((index%4-1.5)*14,(1-index//4)*14,0))
            for obj in collection.objects:
                obj.location += offset
            collection.instance_offset = offset
            collection.asset_mark()
        if not standalone:
            bpy.data.libraries.write(str(BLEND_FILE), {library}, compress=True)
        print(f"Exported {len(assets)} Blender assets to {WEB_MODELS}")
    finally:
        if not standalone:
            bpy.context.window.scene = original
            for collection in list(library.collection.children):
                for obj in list(collection.objects):
                    data = obj.data
                    bpy.data.objects.remove(obj, do_unlink=True)
                    if data.users == 0:
                        bpy.data.meshes.remove(data)
                bpy.data.collections.remove(collection)
            bpy.data.scenes.remove(library)
    if standalone:
        setup_blender_surfaces(mats)
        for obj in list(original.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.scenes.remove(original)
        for collection in list(bpy.data.collections):
            if collection.users == 0:
                bpy.data.collections.remove(collection)
        for mat in list(bpy.data.materials):
            if not mat.name.startswith("Evening Tide · "):
                bpy.data.materials.remove(mat)
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_FILE), compress=True)


if __name__ == "__main__":
    build()
