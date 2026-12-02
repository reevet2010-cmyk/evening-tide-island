"""Assemble the editable archipelago in its web positions. Run Blender in background."""
import json
import math
from pathlib import Path
import subprocess

import bpy
from mathutils import Matrix, Vector


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = HERE / "autumn-archipelago.blend"


def append_groups(file, names):
    with bpy.data.libraries.load(str(HERE / file), link=False) as (available, target):
        missing = set(names) - set(available.collections)
        if missing:
            raise ValueError(f"{file} is missing {missing}")
        target.collections = list(names)
    for group in target.collections:
        bpy.context.scene.collection.children.link(group)
    return target.collections


def layout():
    source = """
import {landmarks, modelForSite, ferryPose, shoreDistance, docks} from './src/autumn-layout.js';
import {Group} from 'three';
import {addGulls} from './src/gulls.js';
const flock=new Group(); addGulls(flock,new Group()).update(0); flock.updateMatrixWorld(true);
const shelf=[];
for(let z=-167;z<=77;z+=2) for(let x=-115;x<=95;x+=2) shelf.push(shoreDistance(x,z));
console.log(JSON.stringify({sites:landmarks.map(s=>({...s,model:modelForSite(s)})),
    ferry:ferryPose(0), shelf, docks:docks.map(d=>d.id), birds:flock.children.map(b=>b.matrix.elements)}));
"""
    raw = subprocess.check_output(["node", "--input-type=module", "-e", source], cwd=ROOT)
    return json.loads(raw)


def add_sea(depths):
    # A shaded, editable water surface for the Blender composition; the website animates its FFT ocean.
    points, faces, colors = [], [], []
    nx, nz = 106, 123
    for j in range(nz):
        for i in range(nx):
            k = len(points)
            x, z = -115+i*2, -167+j*2
            edge = depths[k]
            if i == 0: x = -1400
            if i == nx-1: x = 1400
            if j == 0: z = -222.057-(x+20.472)*10.9/105
            if j == nz-1: z = 1100
            points.append((x, -z, .012))
            amount = max(0, min(1, (edge+10)/10))
            amount = amount*amount*(3-2*amount)
            colors.extend((.005+.017*amount, .045+.34*amount, .12+.29*amount, 1.0))
            if i and j: faces.append((k-nx-1,k-1,k,k-nx))
    geo = bpy.data.meshes.new("Tidal shelf and offshore water")
    geo.from_pydata(points, [], faces)
    pigment = geo.color_attributes.new(name="Water depth", type="FLOAT_COLOR", domain="POINT")
    pigment.data.foreach_set("color", colors)
    geo.color_attributes.active_color = pigment
    obj = bpy.data.objects.new("Sea • deep water and turquoise shallows", geo)
    bpy.context.scene.collection.objects.link(obj)
    mat = bpy.data.materials.new("Coastal water")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes.get("Principled BSDF")
    shader.inputs["Roughness"].default_value = .17
    shader.inputs["IOR"].default_value = 1.333
    shader.inputs["Transmission Weight"].default_value = .28
    tint = nodes.new("ShaderNodeVertexColor")
    tint.layer_name = pigment.name
    links.new(tint.outputs["Color"], shader.inputs["Base Color"])
    coords = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.1
    noise.inputs["Detail"].default_value = 3.5
    links.new(coords.outputs["Object"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .23
    bump.inputs["Distance"].default_value = .12
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    geo.materials.append(mat)


def set_view(scene):
    bpy.ops.object.camera_add(location=(11.3,-84,103))
    camera = bpy.context.object
    camera.name = "Portrait • original island composition"
    camera.rotation_euler = (Vector((.4,21,0))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 32
    camera.data.lens = 16 / math.tan(math.radians(38))
    camera.data.clip_end = 3800
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 941, 1672
    scene.render.resolution_percentage = 100
    bpy.ops.object.light_add(type="SUN",location=(-80,-28,83))
    sun = bpy.context.object
    sun.name = "Late afternoon sun"
    sun.rotation_euler = Vector((.410,-.816,-.407)).to_track_quat("-Z","Y").to_euler()
    sun.data.energy, sun.data.angle, sun.data.color = 3.2,.065,(1,.84,.68)
    bpy.ops.object.light_add(type="SUN",location=(-25,-48,36))
    fill=bpy.context.object
    fill.name="Soft light from the open sea"
    fill.rotation_euler=Vector((.42,.81,-.60)).to_track_quat("-Z","Y").to_euler()
    fill.data.energy,fill.data.angle,fill.data.color=1.10,.36,(1,.89,.79)
    fill.data.use_shadow=False
    scene.world = bpy.data.worlds.new("Evening skylight")
    scene.world.color = (.34,.43,.57)
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    sky = scene.world.node_tree.nodes.new("ShaderNodeTexEnvironment")
    sky.image = bpy.data.images.load(str(ROOT/"public/textures/autumn-sky-dusk.jpg"))
    sky.image.pack()
    scene.world.node_tree.links.new(sky.outputs["Color"],bg.inputs["Color"])
    bg.inputs[1].default_value = .56
    scene.view_settings.view_transform = "Standard"
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            view = area.spaces.active
            view.region_3d.view_perspective = "CAMERA"
            view.region_3d.view_location = (0,32,1)
            view.clip_end = 3800
            view.shading.color_type = "VERTEX"
            view.shading.studio_light = "paint.sl"
            view.overlay.show_overlays = False


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = "Autumn Archipelago"
    plan = layout()
    append_groups("autumn-ground.blend", ["Autumn archipelago · landscape"])
    append_groups("autumn-terraces.blend", ["Autumn terraces"])
    docks = append_groups("autumn-docks.blend", plan["docks"])
    # Keep the teak, paint and brass visible alongside vertex-painted trees in solid view.
    for group in docks:
        for obj in group.objects:
            if obj.type == "MESH" and not obj.data.color_attributes:
                attr = obj.data.color_attributes.new(name="Dock finish",type="BYTE_COLOR",domain="POINT")
                attr.data.foreach_set("color",list(obj.data.materials[0].diffuse_color)*len(obj.data.vertices))
                obj.data.color_attributes.active_color = attr
    append_groups("autumn-forest.blend", ["main woodland","crescent woodland","chapel woodland"])
    buildings, = append_groups("autumn-landmarks.blend", ["Autumn architecture"])
    for site in plan["sites"]:
        model = buildings.objects[site["model"]]
        model.location = (site["x"],-site["z"],site["elevation"])
        model.rotation_euler.z = site["rotation"]
        model.scale = (site["scale"],)*3
    boat, pose = buildings.objects["Ferry"], plan["ferry"]
    boat.location = (pose["x"],-pose["z"],pose["y"])
    boat.rotation_euler.z = pose["yaw"]
    bird, = append_groups("evening-tide-assets.blend", ["seagull"])
    scene.collection.children.unlink(bird)
    birds = bpy.data.collections.new("Gulls over the channel")
    scene.collection.children.link(birds)
    basis = Matrix.Rotation(math.pi/2,4,"X")
    for i,values in enumerate(plan["birds"]):
        obj = bpy.data.objects.new(f"Gull {i+1:02d}",None)
        obj.instance_type, obj.instance_collection = "COLLECTION", bird
        obj.empty_display_size = .2
        obj.matrix_world = basis @ Matrix([values[k:k+4] for k in range(0,16,4)]).transposed() @ basis.inverted()
        birds.objects.link(obj)
    add_sea(plan["shelf"])
    set_view(scene)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    print("Assembled",len(plan["sites"]),"sites and",len(plan["docks"]),"piers")


if __name__ == "__main__":
    build()
