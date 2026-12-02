"""Build the editable island terrain and five fitted stone paths in Blender."""
import json
import math
from pathlib import Path
import shutil
import subprocess

import bpy
from mathutils import Color, Vector


ROOT = Path(__file__).resolve().parent.parent
TEXTURES = ROOT / "public" / "textures"
BLEND = ROOT / "blender" / "island-landscape.blend"
GLB = ROOT / "public" / "models" / "island-landscape.glb"


def smooth(lo, hi, x):
    t = min(1, max(0, (x - lo) / (hi - lo)))
    return t*t*(3 - 2*t)


def pigment(hex_color):
    rgb = Color(tuple(int(hex_color[n:n+2], 16)/255 for n in (0, 2, 4)))
    return rgb.from_srgb_to_scene_linear()


def blend(a, b, t):
    return a*(1-t) + b*t


def tile_uvs(mesh, uvs):
    # The web materials use bottom-left texture coordinates. Write the opposite
    # V here since Blender's glTF exporter converts UVs to glTF's top-left origin.
    layer = mesh.uv_layers.new(name="TileUV")
    layer.uv.foreach_set("vector", [coord for lp in mesh.loops
                        for coord in (uvs[lp.vertex_index][0], 1-uvs[lp.vertex_index][1])])


def mesh_object(name, collection, vertices, quads, uvs, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], quads)
    mesh.update()
    mesh.polygons.foreach_set("use_smooth", [True] * len(quads))
    tile_uvs(mesh, uvs)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    # Sculpt in quads, export the same two triangles used by the walking surface.
    triangulate = obj.modifiers.new("Walking surface diagonals", 'TRIANGULATE')
    triangulate.quad_method = 'FIXED'
    return obj


def material(name, base, roughness):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*base, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*base, 1)
    shader.inputs["Roughness"].default_value = roughness
    return mat


def preview_texture(mat, filename, non_color=False):
    graph = mat.node_tree
    coords = graph.nodes.get('Bottom-left UV')
    if not coords:
        uv = graph.nodes.new('ShaderNodeTexCoord')
        uv.location = (-950, 100)
        coords = graph.nodes.new('ShaderNodeVectorMath')
        coords.name = 'Bottom-left UV'
        coords.operation = 'MULTIPLY_ADD'
        coords.inputs[1].default_value = (1,-1,1)
        coords.inputs[2].default_value = (0,1,0)
        coords.location = (-720, 100)
        graph.links.new(uv.outputs['UV'], coords.inputs[0])
    node = graph.nodes.new('ShaderNodeTexImage')
    node.image = bpy.data.images.load(str(TEXTURES / filename), check_existing=True)
    if non_color:
        node.image.colorspace_settings.name = 'Non-Color'
    graph.links.new(coords.outputs['Vector'], node.inputs['Vector'])
    return node


def terrain_asset(layout, collection):
    width, depth = layout["width"], layout["depth"]
    stride = width+1
    verts, faces, uv, colors, shore = [], [], [], [], []
    grass = [pigment(h) for h in ("92ac54", "6c9f47", "417843")]
    rock = [pigment(h) for h in ("6d5d59", "a2907d", "c6a589")]
    sand = pigment("d6bf96")
    sand_weights = []
    stone_weights = []
    for i, (h, edge, coverage, grain, slope) in enumerate(layout["field"]):
        x = i % stride - width/2
        z = i // stride - depth/2
        verts.append((x, -z, h))
        uv.append((x/2.3, z/2.3))
        shore.append(edge)
        turf = blend(grass[0], grass[1], smooth(.04, .68, coverage))
        turf = blend(turf, grass[2], smooth(.54, .95, coverage)*.79)*(.91+.18*grain)
        rock_layer = blend(rock[0], rock[1], smooth(.13, .86, grain))
        stripe = .5+.5*math.sin(h*3.5+x*.035-z*.06)
        rock_layer = blend(rock_layer, rock[2], stripe*.43)
        bare = max(1-smooth(4, 12, edge+grain*4), smooth(.55, 1, slope)*smooth(.36,.68,grain)*.63)
        sand_cover = (1-smooth(4, 9, edge+2.0*(grain-.5))) * (1-.83*smooth(.55, 1.02, slope))
        hue = blend(blend(turf, rock_layer, bare), sand*(.91+.17*grain), sand_cover)
        sand_weights.append(sand_cover)
        colors.extend((*hue, 1))
        stone_weights.append(max(1-smooth(1,3.1,h), smooth(.41,.85,slope)*.56))
        if i % stride < width and i // stride < depth:
            faces.append((i+1, i, i+stride, i+stride+1))
    mat = material("Meadow, limestone and tidal sand", grass[0], .98)
    obj = mesh_object("IslandTerrain", collection, verts, faces, uv, mat)
    mesh = obj.data
    colors_attr = mesh.color_attributes.new("GroundTint", 'FLOAT_COLOR', 'POINT')
    colors_attr.data.foreach_set("color", colors)
    mesh.color_attributes.active_color = colors_attr
    mesh.attributes.new("_SHORE_EDGE", 'FLOAT', 'POINT').data.foreach_set("value", shore)
    mesh.attributes.new("_SAND_COVER", 'FLOAT', 'POINT').data.foreach_set("value", sand_weights)
    mesh.attributes.new("StoneCover", 'FLOAT', 'POINT').data.foreach_set("value", stone_weights)
    graph = mat.node_tree
    tint = graph.nodes.new('ShaderNodeVertexColor')
    tint.layer_name = "GroundTint"
    tint.location = (-410, 330)
    rock_weight = graph.nodes.new('ShaderNodeAttribute')
    rock_weight.attribute_name = "StoneCover"
    rock_weight.location = (-450, -110)
    meadow = preview_texture(mat, 'meadow-diff.jpg')
    meadow.location = (-470, 150)
    stone = preview_texture(mat, 'limestone-diff.jpg')
    stone.location = (-470, -340)
    surface = graph.nodes.new('ShaderNodeMixRGB')
    surface.location = (-200, -70)
    graph.links.new(rock_weight.outputs['Fac'], surface.inputs[0])
    graph.links.new(meadow.outputs['Color'], surface.inputs[1])
    graph.links.new(stone.outputs['Color'], surface.inputs[2])
    detail = graph.nodes.new('ShaderNodeMixRGB')
    detail.blend_type = 'SOFT_LIGHT'
    detail.inputs[0].default_value = .34
    detail.location = (20, 160)
    graph.links.new(tint.outputs['Color'], detail.inputs[1])
    sand_mask = graph.nodes.new('ShaderNodeAttribute')
    sand_mask.attribute_name = '_SAND_COVER'
    sediment = graph.nodes.new('ShaderNodeMixRGB')
    graph.links.new(sand_mask.outputs['Fac'], sediment.inputs[0])
    graph.links.new(surface.outputs['Color'], sediment.inputs[1])
    sand_scan = preview_texture(mat, 'sand-diff.jpg')
    sand_normal = preview_texture(mat, 'sand-nor_gl.jpg', True)
    for node in (sand_scan, sand_normal):
        node.texture_mapping.scale = (.58,.58,1)
    graph.links.new(sand_scan.outputs['Color'], sediment.inputs[2])
    graph.links.new(sediment.outputs['Color'], detail.inputs[2])
    shader = graph.nodes.get("Principled BSDF")
    relief = graph.nodes.new('ShaderNodeNormalMap')
    graph.links.new(sand_mask.outputs['Fac'], relief.inputs['Strength'])
    graph.links.new(sand_normal.outputs['Color'], relief.inputs['Color'])
    graph.links.new(relief.outputs['Normal'], shader.inputs['Normal'])
    shader.location = (240, 130)
    graph.links.new(detail.outputs['Color'], shader.inputs['Base Color'])
    graph.nodes.get('Material Output').location = (540, 130)
    return obj


def paving_material(name, hue):
    mat = material(name, hue, .94)
    graph = mat.node_tree
    shader = graph.nodes.get("Principled BSDF")
    diffuse = preview_texture(mat, "pavers-diffuse.png")
    diffuse.location = (-400, 240)
    normal_map = preview_texture(mat, "pavers-normal.png", True)
    normal_map.location = (-410, -50)
    normal = graph.nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value = .87
    normal.location = (-120, -90)
    graph.links.new(normal_map.outputs['Color'], normal.inputs['Color'])
    graph.links.new(normal.outputs['Normal'], shader.inputs['Normal'])
    graph.links.new(diffuse.outputs['Color'], shader.inputs['Base Color'])
    return mat


def paths_asset(layout, collection):
    main = paving_material("Harbor paving", (.7,.62,.53))
    side = paving_material("Garden paving", (.59,.51,.43))
    for path in layout["paths"]:
        vertices = [point for row in path['rows'] for point in row]
        uv = [((x+160)/4.8, (-y+92)/3.84) for x,y,_ in vertices]
        quads = [(a+1, a+6, a+5, a)
                 for start in range(0,len(vertices)-5,5) for a in range(start,start+4)]
        mesh_object(path['name'], collection, vertices, quads, uv, main if path['primary'] else side)


def build():
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required to evaluate the shared terrain and route parameters")
    sample = subprocess.run([node, str(ROOT / "blender" / "landscape_samples.mjs")],
                            cwd=ROOT, capture_output=True, text=True, check=True)
    layout = json.loads(sample.stdout)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    collection = bpy.data.collections.new('Landscape')
    paths = bpy.data.collections.new('Stone paths')
    scene.collection.children.link(collection)
    collection.children.link(paths)
    island = terrain_asset(layout, collection)
    paths_asset(layout, paths)
    bpy.context.view_layer.objects.active = island
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.shading.color_type = 'VERTEX'
                space.overlay.show_floor = False
                space.region_3d.view_rotation = Vector((-.15,.92,-.48)).to_track_quat('-Z','Y')
                space.region_3d.view_distance = 244
                space.region_3d.view_location = (0,0,4)
    bpy.ops.file.pack_all()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND), compress=True)
    # Browser shader programs already own their time-dependent textures.
    bpy.ops.export_scene.gltf(filepath=str(GLB), export_format='GLB', export_apply=True,
                              export_attributes=True, export_vertex_color='ACTIVE', export_texcoords=True,
                              export_normals=True, export_materials='EXPORT', export_image_format='NONE')


if __name__ == '__main__':
    build()
