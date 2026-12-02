"""Build and export the evening-tide coastal meadow specimen library in Blender."""
import math
from pathlib import Path
import random

import bpy
from mathutils import Euler, Vector


ROOT = Path(__file__).resolve().parents[1]


def linear(hex_value):
    channels = [int(hex_value[n:n + 2], 16) / 255 for n in (0, 2, 4)]
    return Vector([v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels])


ROOT_GREEN, LEAF_GREEN, LEAF_PALE, SEED = map(linear, ("305b38", "65b94c", "aede68", "b9c460"))


class Specimen:
    def __init__(self):
        self.points = []
        self.faces = []
        self.colors = []
        self.normals = []

    def point(self, xy, z, color, normal, brightness=1):
        self.points.append((*xy, z))
        self.colors.append((*[c*brightness for c in color], 1))
        self.normals.append(Vector(normal).normalized())
        return len(self.points) - 1

    def leaf(self, foot, angle, height, width, bend, twist, top, folded):
        start = len(self.points)
        steps = (0, .36, .73, 1) if folded else (0, .59, 1)
        offsets = (-1, 0, 1) if folded else (-1, 1)
        for t in steps:
            heading = angle + twist * t
            direction = Vector((math.cos(heading), math.sin(heading)))
            lateral = Vector((-direction.y, direction.x))
            mid = foot + direction * bend*t*t
            z = height*(t - .21*t**3)
            color = ROOT_GREEN.lerp(LEAF_GREEN, min(1, t*2.6)).lerp(top, t*t*.86)
            if t == 1:
                self.point(mid, z, color, (*(.34*direction), 1))
                continue
            half = width * (.74 if t == 0 else 1.0 - max(0, t-.38)*.97)
            for side in offsets:
                fold = width*.29 if side == 0 else 0
                shading = direction*.33 + lateral*(.42*side)
                self.point(mid + lateral*(side*half) + direction*fold, z, color, (*shading,.89),
                           .90 if side < 0 else 1)
        n = len(offsets)
        for row in range(len(steps)-2):
            for side in range(n-1):
                a = start+row*n+side
                self.faces.append((a,a+n,a+n+1,a+1))
        last = start+(len(steps)-2)*n
        for side in range(n-1):
            self.faces.append((last+side,last+n,last+side+1))

    def oat(self, rng, slim):
        a = rng.random()*math.tau
        along = Vector((math.cos(a), math.sin(a)))
        across = Vector((-along.y,along.x))
        foot = along*(rng.random()*.12)
        h = rng.uniform(.34,.46)
        start = len(self.points)
        for t in (0,.56,1):
            mid = foot+along*(.10*t*t)
            for side in (-1,1):
                self.point(mid+across*side*.0023,t*h,SEED if t>.5 else LEAF_GREEN,(*along,1))
        self.faces.extend([(start,start+2,start+3,start+1),(start+2,start+4,start+5,start+3)])
        for k in range(0,8,2 if slim else 1):
            t = .67+k*.041
            mid = foot+along*(.10*t*t)
            elbow = along*.009 + across*.022*(-1 if k%2 else 1)
            grain = len(self.points)
            self.point(mid,t*h,SEED,(*along,1),.76)
            self.point(mid+elbow*.5-along*.005,t*h+.006,SEED,(0,0,1))
            self.point(mid+elbow*.5+along*.005,t*h+.009,LEAF_PALE,(0,0,1))
            self.point(mid+elbow,t*h+.023,SEED,(*along,1))
            self.faces.extend([(grain,grain+1,grain+2),(grain+1,grain+3,grain+2)])

    def finish(self, name, material, collection):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(name,mesh)
        collection.objects.link(obj)
        mesh.materials.append(material)
        colors = mesh.color_attributes.new(name="Grass pigment",type="FLOAT_COLOR",domain="POINT")
        for entry, color in zip(colors.data,self.colors):
            entry.color = color
        mesh.color_attributes.active_color = colors
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        mesh.normals_split_custom_set_from_vertices(self.normals)
        obj.asset_mark()
        return obj


def tuft(variant, detail):
    rng = random.Random(871+variant*13)
    model = Specimen()
    for cluster in range(4):
        theta = rng.random()*math.tau
        r = .19*math.sqrt(rng.random())
        foot = Vector((r*math.cos(theta),r*math.sin(theta)))
        for leaf in range(5):
            angle = (leaf/5+rng.random()*.17)*math.tau+theta
            h = rng.uniform(.105,.31)*(1.09 if variant >= 4 else 1)
            w = rng.uniform(.005,.0098)
            bend = h*rng.uniform(.22,.86)
            twist = rng.uniform(-.70,.70)
            top = SEED if rng.random()<.11 else LEAF_PALE
            if detail == "touch" and (cluster == 3 or leaf == 4):
                continue
            if detail == "distant" and leaf%2 == 1:
                continue
            model.leaf(foot,angle,h,w,bend,twist,top,detail != "distant")
    if variant >= 4:
        for _ in range(2):
            model.oat(rng,detail=="distant")
    return model


def short_turf(touch):
    rng = random.Random(313)
    model = Specimen()
    for _ in range(42 if touch else 72):
        a = rng.random()*math.tau
        radius = .76*math.sqrt(rng.random())
        foot = Vector((math.cos(a)*radius,math.sin(a)*radius))
        h = rng.uniform(.045,.129)
        model.leaf(foot,rng.random()*math.tau,h,rng.uniform(.004,.0075),h*rng.uniform(.22,.62),
                   rng.uniform(-.38,.38),LEAF_GREEN.lerp(LEAF_PALE,.4),False)
    return model


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Coastal meadow"
    mat = bpy.data.materials.new("Meadow pigment")
    mat.use_nodes = True
    pigment = mat.node_tree.nodes.new("ShaderNodeVertexColor")
    pigment.layer_name = "Grass pigment"
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .83
    shader.inputs["Subsurface Weight"].default_value = .07
    mat.node_tree.links.new(pigment.outputs["Color"], shader.inputs["Base Color"])
    objects = []
    for row,detail in enumerate(("near","touch","distant")):
        collection = bpy.data.collections.new(detail.title())
        scene.collection.children.link(collection)
        for i in range(6):
            obj = tuft(i,detail).finish(f"Tuft_{i}_{detail}",mat,collection)
            objects.append((obj,(i*.95-2.37,1.25-row*1.15,0)))
        if detail != "distant":
            obj = short_turf(detail=="touch").finish(f"Turf_{detail}",mat,collection)
            objects.append((obj,(4.00,1.25-row*1.95,0)))
    # Export all discrete meshes at their local origin; the editable blend displays
    # the same objects separated into rows for direct comparison and editing.
    result = bpy.ops.export_scene.gltf(filepath=str(ROOT/"public/models/meadow.glb"),
        export_format="GLB", export_animations=False, export_vertex_color="ACTIVE",
        export_apply=True, export_yup=True)
    if "FINISHED" not in result:
        raise RuntimeError(f"Meadow export failed: {result}")
    for obj,location in objects:
        obj.location = location
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                viewport = area.spaces.active
                viewport.shading.color_type = "VERTEX"
                viewport.region_3d.view_location = (.8,.25,.17)
                viewport.region_3d.view_distance = 9.2
                viewport.region_3d.view_rotation = Euler((math.radians(54),0,math.radians(12))).to_quaternion()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"blender/meadow.blend"),compress=True)
    print(f"Saved {len(objects)} editable meadow specimens and the web mesh library.")


if __name__ == "__main__":
    build()
