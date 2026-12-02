"""Bake the sculpted stone path onto a reusable one-quad UV tile."""

import math
import random
from pathlib import Path

import bpy

WIDTH = 4.8
LENGTH = 3.84
RESOLUTION = 768
OUTPUT = Path(__file__).resolve().parents[1] / "public" / "textures"


def material(name, color):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1)
    result.use_nodes = True
    shader = next(node for node in result.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = .95
    return result


def mesh_object(name, vertices, faces, materials):
    geometry = bpy.data.meshes.new(name)
    geometry.from_pydata(vertices, [], faces)
    geometry.update()
    obj = bpy.data.objects.new(name, geometry)
    bpy.context.collection.objects.link(obj)
    for mat in materials:
        geometry.materials.append(mat)
    return obj


def paving_high(mats):
    vertices = [(-1,-1,.003),(WIDTH+1,-1,.003),(WIDTH+1,LENGTH+1,.003),(-1,LENGTH+1,.003)]
    faces = [(0,1,2,3)]
    material_slots = [0]
    for row in range(-2,12):
        row_base = row * LENGTH / 10
        gap = row * math.pi
        for column in range(-2,10):
            rng = random.Random((row%10)*57 + (column%8)*17 + 703)
            width = WIDTH / 8
            x0 = column*width + (row%2)*width*.53
            y0 = row_base + math.sin(column*.785+gap)*.012
            swelling = rng.uniform(.035,.062)
            joint = rng.uniform(.020,.041)
            stone = 1 + rng.choices(range(6),weights=(6,5,5,7,3,4))[0]
            start = len(vertices)
            columns, rows = 12, 10
            for j in range(rows+1):
                for i in range(columns+1):
                    x = i/columns
                    y = j/rows
                    rounded = min(x,1-x,y,1-y)
                    rounding = min(1, rounded/.16)
                    roll = math.sin(rounding*math.pi*.5)
                    corner = max(0,.13-min(x,1-x))*max(0,.13-min(y,1-y))
                    px = x0+joint+(.6-2*joint)*x+math.sin(y*10.6+column)*.008*math.sin(x*math.pi)
                    py = y0+joint*.7+(LENGTH/10-joint*1.4)*y+math.sin(x*9.3+row)*.008*math.sin(y*math.pi)
                    groove = abs(math.sin(px*22.4+math.sin(py*18.1)*.76))
                    grain = rng.uniform(-.006,.006) + math.sin(px*37.2+py*21.9)*.0025
                    height = .004+roll*(swelling + grain - .015*groove**14) - corner*.15
                    vertices.append((px,py,height))
                    if i<columns and j<rows:
                        a = start+j*(columns+1)+i
                        faces.append((a,a+1,a+columns+2,a+columns+1))
                        material_slots.append(stone)
    result = mesh_object("Sculpted pavers – high", vertices, faces, mats)
    for face,slot in zip(result.data.polygons,material_slots):
        face.material_index = slot
        face.use_smooth = True
    return result


def run():
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Run this bake in a new background Blender session")
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj,do_unlink=True)

    OUTPUT.mkdir(parents=True,exist_ok=True)
    shades = [(.13,.105,.082),(.38,.295,.214),(.42,.336,.255),(.32,.258,.205),
              (.43,.364,.292),(.295,.228,.176),(.355,.296,.233)]
    rocks = [material(f"Limestone {i}",color) for i,color in enumerate(shades)]
    high = paving_high(rocks)
    target_material = material("Transfer target",(.5,.5,.5))
    low = mesh_object("Paving material quad – low",
                      [(0,0,0),(WIDTH,0,0),(WIDTH,LENGTH,0),(0,LENGTH,0)],[(0,1,2,3)],[target_material])
    uv = low.data.uv_layers.new(name="Paving UV")
    for index, coords in enumerate([(0,0),(1,0),(1,1),(0,1)]):
        uv.uv[index].vector = coords
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    node = target_material.node_tree.nodes.new("ShaderNodeTexImage")
    target_material.node_tree.nodes.active = node
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    passes = [("NORMAL","pavers-normal","Non-Color"),("AO","pavers-ao","Non-Color"),
              ("DIFFUSE","pavers-diffuse","sRGB")]
    for kind,path,color in passes:
        image = bpy.data.images.new(path,RESOLUTION,RESOLUTION,alpha=False)
        image.colorspace_settings.name = color
        node.image = image
        options = {"type":kind,"use_selected_to_active":True,"cage_extrusion":.15,
                   "max_ray_distance":.24,"margin":5,"use_clear":True}
        if kind == "DIFFUSE":
            options["pass_filter"] = {"COLOR"}
        if "FINISHED" not in bpy.ops.object.bake(**options):
            raise RuntimeError(f"Paver bake did not complete: {kind}")
        image.filepath_raw = str(OUTPUT/(path+".png"))
        image.file_format = "PNG"
        image.save()
        print(f"Baked {kind} from {len(high.data.polygons)} sculpted faces to {image.filepath_raw}",flush=True)


if __name__ == "__main__":
    run()
