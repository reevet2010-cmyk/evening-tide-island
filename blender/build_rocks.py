"""Author the six Evening Tide sea-worn limestone forms and their instanced web meshes.

Run in a background Blender process, with --factory-startup and --python-exit-code 1.
"""

from math import copysign, cos, exp, pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Euler


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "public" / "models" / "shore-rocks.glb"
SOURCE = ROOT / "blender" / "shore-rocks.blend"
RINGS = ((.73, -.57), (.92, -.43), (.99, -.27), (.91, -.16), (.99, -.10),
         (.97, .08), (.91, .14), (.94, .19), (.86, .32), (.78, .38),
         (.53, .40), (.24, .42), (.022, .43))
SIDES = 24
# Width in metres of one repeat of the coastal Rock 3 scan.
SCAN_WIDTH = 1.5
VARIANTS = (
    ("Tide notch", -.16, .11, .04), ("Layered shelf", .09, .10, -.06),
    ("Split crown", .20, .07, .08), ("Leaning ledge", -.19, .13, .10),
    ("Scoured shoulder", -.01, .14, -.04), ("Wave-cut slab", .13, .10, -.09),
)


def smooth(a, b, value):
    t = min(1., max(0., (value - a) / (b - a)))
    return t * t * (3 - 2 * t)


def linear(c):
    c /= 255
    return c / 12.92 if c < .04045 else ((c + .055) / 1.055) ** 2.4


def rock_material():
    material = bpy.data.materials.new("Weathered coastal limestone")
    material.use_nodes = True
    material.diffuse_color = tuple(linear(c) for c in (196, 179, 159)) + (1.,)
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    colors = material.node_tree.nodes.new("ShaderNodeVertexColor")
    colors.layer_name = "Mineral and tide stain"
    colors.location = (-680, 320)
    shader.inputs["Roughness"].default_value = .86
    material.node_tree.links.new(colors.outputs["Color"], shader.inputs["Base Color"])
    return material, shader, colors


def create_rock(collection, material, index):
    title, ledge, erosion, lean = VARIANTS[index]
    seed = 194 + 37 * index

    def rng():
        nonlocal seed
        seed = (1664525 * seed + 1013904223) & 0xffffffff
        return seed / 4294967296

    field, rotation = rng() * 39., rng() * pi
    vertices, faces, tones = [], [], []
    for row, (radius, h) in enumerate(RINGS):
        for col in range(SIDES):
            a = col * 2 * pi / SIDES + rotation
            ripple = .078 * cos(a * 3 + field) + .065 * sin(a * 5 + h * 3.6)
            layer = h - ledge + .075 * sin(a - rotation)
            exposed = .3 + .7 * (.5 + .5 * cos(a - field))
            lip = -.075 * exp(-((layer + .037) / .11) ** 2) + .044 * exp(-((layer - .11) / .09) ** 2)
            hollow = erosion * exp(-((h + .03) / .23) ** 2) * max(0., cos(a - field + .42)) ** 4
            rock_radius = radius * (.94 + ripple + lip * exposed - hollow)
            # Clip corners along oblique joint planes before rounding the edges.
            exponent = .57 + .06 * (index % 4)
            x = copysign(abs(cos(a))**exponent, cos(a))
            z = copysign(abs(sin(a))**exponent, sin(a))
            clip = max(1., (x+.68*z)/(1.08+.12*sin(field)), (-x+.42*z)/1.16)
            x = x/clip*rock_radius - h*(.31+lean)
            z = z/clip*rock_radius
            abrasion = .03 * radius * sin(3.7 * a + h * 3.2 + field)
            joint = x+.29*z+lean+.06*sin(z*4+field)
            crown_fissure = (.08+.018*index)*smooth(.12,.37,h)*exp(-(joint/.12)**2)
            y = h*(.76+.10*(index%3)) + z*(.10+lean) + abrasion - crown_fissure
            vertices.append((x, -z, y))
            band = exp(-((layer - .11) / .077) ** 2)
            seam = exp(-((layer+.05)/.044)**2)
            tone = .93+.48*ripple+.13*band-.14*seam-.95*crown_fissure
            tones.append(tuple(linear(c)*tone for c in (211, 213, 214)) + (1.,))
    for row in range(len(RINGS) - 1):
        for col in range(SIDES):
            nxt = (col + 1) % SIDES
            faces.append((row * SIDES + col, (row + 1) * SIDES + col,
                          (row + 1) * SIDES + nxt, row * SIDES + nxt))
    for row in (0, len(RINGS) - 1):
        cap = tuple(row * SIDES + c for c in (range(SIDES) if row == 0 else reversed(range(SIDES))))
        faces.append(cap)

    mesh = bpy.data.meshes.new(title)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(f"ShoreRock{index + 1:02d}", mesh)
    collection.objects.link(obj)
    obj["landform"] = title
    obj.data.materials.append(material)
    texture_uv = mesh.uv_layers.new(name="Weathering UV")
    for face in mesh.polygons:
        face.use_smooth = True
        # Box projection keeps mineral grain the same size across the crown
        # and the cliff faces, including the nearly horizontal upper rings.
        axis = max(range(3), key=lambda j: abs(face.normal[j]))
        for loop in face.loop_indices:
            point = mesh.vertices[mesh.loops[loop].vertex_index].co
            u, v = ((point.y,point.z),(point.x,point.z),(point.x,point.y))[axis]
            texture_uv.uv[loop].vector = (u/SCAN_WIDTH+field*.12, v/SCAN_WIDTH+field*.08)
    color = mesh.color_attributes.new(name="Mineral and tide stain", type="FLOAT_COLOR", domain="POINT")
    mesh.color_attributes.active_color = color
    for vertex, tone in zip(color.data, tones):
        vertex.color = tone
    rounded = obj.modifiers.new("Sea-rounded bedding edges", "SUBSURF")
    rounded.levels = rounded.render_levels = 1
    rounded.uv_smooth = "PRESERVE_BOUNDARIES"
    grain = bpy.data.textures.new(title + " salt weathering", type="CLOUDS")
    grain.noise_scale = .30 + .018 * index
    grain.noise_depth = 1
    carved = obj.modifiers.new("Weathered face relief", "DISPLACE")
    carved.texture = grain
    carved.strength = .060
    carved.mid_level = .50
    reduced = obj.modifiers.new("Web silhouette budget", "DECIMATE")
    reduced.ratio = .70
    reduced.use_collapse_triangulate = True
    obj.asset_mark()
    obj.asset_data.description = f"Wave-eroded shoreline limestone: {title}. Origin at mean water level."
    return obj


def add_source_textures(material, shader, colors):
    tree = material.node_tree
    def bitmap(filename, space, y):
        image = bpy.data.images.load(str(ROOT / "public" / "textures" / filename), check_existing=True)
        image.colorspace_settings.name = space
        image.pack()
        node = tree.nodes.new("ShaderNodeTexImage")
        node.location = (-680, y)
        node.image = image
        return node.outputs["Color"]
    diffuse = bitmap("coastal-rock-diff.jpg", "sRGB", 0)
    tint = tree.nodes.new("ShaderNodeMixRGB")
    tint.location = (-320, 320)
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = .94
    tree.links.new(colors.outputs["Color"], tint.inputs[1])
    tree.links.new(diffuse, tint.inputs[2])
    tree.links.new(tint.outputs["Color"], shader.inputs["Base Color"])
    normal = tree.nodes.new("ShaderNodeNormalMap")
    normal.location = (-320, -100)
    normal.inputs["Strength"].default_value = .68
    tree.links.new(bitmap("coastal-rock-nor_gl.jpg", "Non-Color", -300), normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    tree.links.new(bitmap("coastal-rock-rough.jpg", "Non-Color", -600), shader.inputs["Roughness"])


def build():
    if not bpy.app.background:
        raise RuntimeError("Run this builder with blender --background --factory-startup")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    collection = bpy.data.collections.new("Shore limestone")
    bpy.context.scene.collection.children.link(collection)
    material, shader, colors = rock_material()
    rocks = [create_rock(collection, material, i) for i in range(6)]
    # Keep frame origins identical in the GLB. The library uses a spaced display grid.
    result = bpy.ops.export_scene.gltf(filepath=str(MODEL), export_format="GLB",
        collection=collection.name, export_animations=False, export_apply=True, export_vertex_color="ACTIVE")
    if "FINISHED" not in result:
        raise RuntimeError("Could not export the six shore rocks")
    add_source_textures(material, shader, colors)
    for i, obj in enumerate(rocks):
        obj.location = (((i % 3) - 1) * 2.7, (.5 - i // 3) * 2.8, 0)
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.region_3d.view_distance = 10.8
            space.region_3d.view_rotation = Euler((radians(56), 0, radians(-13))).to_quaternion()
            space.shading.type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE), compress=True)
    print(f"Saved {len(rocks)} editable coastal limestone assets.")


if __name__ == "__main__":
    build()
