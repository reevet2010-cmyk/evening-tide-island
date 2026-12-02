"""An 8 x 4 m ocean-view plunge pool. Blender Z=0 is the finished deck level."""
from pathlib import Path
import math
import random

import bpy
from mathutils import Color, Vector


ROOT = Path(__file__).resolve().parent.parent
WATER_LEVEL = -.135


def linear(code):
    c = Color(tuple(int(code[i:i+2],16)/255 for i in (0,2,4)))
    return tuple(c.from_srgb_to_scene_linear())


def material(name, color, rough, metal=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*linear(color), 1)
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['Metallic'].default_value = metal
    return mat


def shape(name, vertices, faces, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(material)
    return obj


def softened(obj, width):
    for face in obj.data.polygons:
        face.use_smooth = True
    bevel = obj.modifiers.new('Sanded edges', 'BEVEL')
    bevel.width, bevel.segments = width, 3
    bevel.harden_normals = True
    weights = obj.modifiers.new('Face-weighted normals', 'WEIGHTED_NORMAL')
    weights.keep_sharp = True


class Slabs:
    def __init__(self):
        self.points, self.faces = [], []

    def box(self, x0,y0,x1,y1,bottom,top):
        offset = len(self.points)
        self.points += [(x,y,z) for z in (bottom,top)
                        for x,y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
        self.faces.extend(tuple(offset+i for i in face) for face in
                          [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])

    def strip(self,x0,y0,x1,y1,cols,rows,bottom,top):
        for i in range(cols):
            for j in range(rows):
                self.box(x0+(x1-x0)*i/cols+.002, y0+(y1-y0)*j/rows+.002,
                         x0+(x1-x0)*(i+1)/cols-.002,y0+(y1-y0)*(j+1)/rows-.002,
                         bottom,top)

    def finish(self, name, mat, bevel):
        obj = shape(name,self.points,self.faces,mat)
        if bevel:
            softened(obj,bevel)
        layer = obj.data.uv_layers.new(name="Travertine")
        for poly in obj.data.polygons:
            axis = max(range(3), key=lambda j:abs(poly.normal[j]))
            for k in poly.loop_indices:
                x,y,z = obj.data.vertices[obj.data.loops[k].vertex_index].co
                a,b = (x,y) if axis == 2 else ((y,z) if axis == 0 else (x,z))
                layer.data[k].uv = (a*.55+.123, b*.55+.32)
        return obj


def tile_atlas(mat):
    # A metrically scaled 8 x 8 ceramic sheet. Slight ripples in the glaze,
    # vitreous edges and recessed grout remain visible in the baked color.
    rng = random.Random(41751)
    colors = [linear(c) for c in ('7eacaa','85aeab','73a9a8','8eb4b0','8caeb0','75a5a9')]
    grout = linear('afc1bd')
    palette = [rng.choice(colors) for _ in range(64)]
    size, pixels = 256, []
    for j in range(size):
        for i in range(size):
            a,b = i%32,j%32
            border = min(a+.5,b+.5,31.5-a,31.5-b)
            k = min(1,max(0,border-0.32))
            tile = palette[(i//32)+8*(j//32)]
            variation = .97+.026*math.sin(i*.35+j*.21)+.022*rng.random()+.06*math.exp(-((border-2)/1.4)**2)
            pixels.extend([k*v*variation+(1-k)*g for v,g in zip(tile,grout)] + [1])
    image = bpy.data.images.new('Pool ceramic · eight by eight',size,size,alpha=False)
    image.pixels.foreach_set(pixels)
    image.pack()
    nodes = mat.node_tree.nodes
    texture = nodes.new('ShaderNodeTexImage')
    texture.image = image
    mat.node_tree.links.new(texture.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])


def basin_floor(x):
    blend = min(1,max(0,(x+1.05)/3.2))
    return -1.03-.80*blend


def shell(mat):
    points, faces, uvs = [], [], []
    def quad(coords,uv):
        n = len(points)
        points.extend(coords)
        faces.append((n,n+1,n+2,n+3))
        uvs.extend([(a/.96,b/.96) for a,b in uv])
    xs = [-4,-1.05,2.15,4]
    for a,b in zip(xs,xs[1:]):
        ha,hb=basin_floor(a),basin_floor(b)
        xy = [(a,-2),(b,-2),(b,2),(a,2)]
        quad([(x,y,basin_floor(x)) for x,y in xy],xy)
        for y in [-2,2]:
            verts=[(a,y,ha),(a,y,0),(b,y,0),(b,y,hb)]
            if y>0:
                verts.reverse()
            quad(verts,[(x,h) for x,_,h in verts])
    for x in [-4,4]:
        h=basin_floor(x)
        verts=[(x,-2,h),(x,2,h),(x,2,0),(x,-2,0)]
        if x>0:
            verts.reverse()
        quad(verts,[(y,h) for _,y,h in verts])
    obj = shape('MosaicVessel',points,faces,mat)
    uv = obj.data.uv_layers.new(name="120mm ceramic")
    for loop in obj.data.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]


def tube(name, points, radius, mat):
    curve = bpy.data.curves.new(name,'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.resolution_u = 8
    curve.use_fill_caps = True
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for pt,p in zip(spline.points,points):
        pt.co = (*p,1)
    obj = bpy.data.objects.new(name,curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)
    for poly in obj.data.polygons:
        poly.use_smooth=True


def fittings(metal, tread):
    for x in [-2.75,-2.21]:
        track=[(x,2.28,.016),(x,2.28,.47)]
        for k in range(1,25):
            angle = k*math.pi/24
            track.append((x,2.02+.26*math.cos(angle),.47+.26*math.sin(angle)))
        track.extend([(x,1.76,-.80),(x,1.81,-.87),(x,1.99,-.87)])
        tube('BentLadderRail',track,.026,metal)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=.069,depth=.013,location=(x,2.28,.041))
        flange = bpy.context.object
        flange.name = 'RailEscutcheon'
        flange.data.materials.append(metal)
        softened(flange,.003)
        flange.select_set(False)
    bars=Slabs()
    for height in [-.19,-.44,-.69]:
        bars.box(-2.75,1.728,-2.21,1.814,height-.020,height)
    bars.finish('NonSlipLadderTreads',tread,.007)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system='METRIC'
    mosaic=material('Glazed mosaic','7eaaa9',.33)
    tile_atlas(mosaic)
    shell(mosaic)
    stone=material('Honed pool limestone','cfbf9e',.71)
    nodes=stone.node_tree.nodes
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=bpy.data.images.load(str(ROOT/'public/textures/limestone-diff.jpg'))
    mix=nodes.new('ShaderNodeMixRGB')
    mix.blend_type='SOFT_LIGHT'
    mix.inputs[0].default_value=.26
    mix.inputs[1].default_value=(*linear('cfbf9e'),1)
    stone.node_tree.links.new(tex.outputs['Color'],mix.inputs[2])
    stone.node_tree.links.new(mix.outputs['Color'],nodes.get('Principled BSDF').inputs['Base Color'])
    foundation=material('Limestone bedding','aa9e86',.88)
    apron=Slabs()
    surround=Slabs()
    edge=Slabs()
    for y0,y1 in [(-3.5,-2.35),(2.35,3.5)]:
        apron.strip(-5.4,y0,5.4,y1,12,2,-.13,0)
    for x0,x1 in [(-5.4,-4.35),(4.35,5.4)]:
        apron.strip(x0,-2.35,x1,2.35,2,6,-.13,0)
    for y0,y1 in [(-2.35,-1.98),(1.98,2.35)]:
        edge.strip(-4.35,y0,4.35,y1,12,1,-.16,.033)
    for x0,x1 in [(-4.35,-3.98),(3.98,4.35)]:
        edge.strip(x0,-1.98,x1,1.98,1,6,-.16,.033)
    # Keep structural masonry behind the visible liner. Coplanar underwater
    # faces flicker through the glazed tile at shallow viewing angles.
    for y0,y1 in [(-3.5,-2.055),(2.055,3.5)]:
        surround.box(-5.4,y0,5.4,y1,-.53,-.09)
    for x0,x1 in [(-5.4,-4.055),(4.055,5.4)]:
        surround.box(x0,-2.055,x1,2.055,-.53,-.09)
    surround.finish('PoolFoundation',foundation,.009)
    apron.finish('TravertineTerrace',stone,.009)
    edge.finish('BullnoseCoping',stone,.019)
    metal=material('Brushed marine stainless','bccacc',.25,.86)
    tread=material('Satin marine stainless','a3b1b2',.42,.67)
    fittings(metal,tread)
    water=material('Freshwater surface','388f93',.12)
    bsdf=water.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Alpha'].default_value=.29
    bsdf.inputs['IOR'].default_value=1.333
    water.surface_render_method='BLENDED'
    rows, cols = 10, 20
    vertices=[(-4+8*i/cols,-2+4*j/rows,WATER_LEVEL) for j in range(rows+1) for i in range(cols+1)]
    faces=[(n,n+1,n+cols+2,n+cols+1) for j in range(rows) for i in range(cols) for n in [j*(cols+1)+i]]
    sheet=shape('QuietWater',vertices,faces,water)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_distance=14.5
                space.region_3d.view_location=(0,0,-.25)
                space.region_3d.view_rotation=Vector((.36,.75,-.72)).to_track_quat('-Z','Y')
                space.shading.color_type='MATERIAL'
                space.overlay.show_floor=False
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'blender/tidal-pool.blend'),compress=True)
    # glTF exports the generated ceramic map. Limestone detail is shared at runtime.
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models/tidal-pool.glb'),
        export_format='GLB',export_apply=True,export_materials='EXPORT',export_texcoords=True,export_normals=True)


if __name__=='__main__':
    build()
