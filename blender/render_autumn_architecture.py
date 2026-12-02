"""Render two neutral-light inspection sheets from the meshes shipped to Three.js."""
import math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
SHEETS = {
    "autumn-built-architecture": ("BlueVilla","RedBarn","Lighthouse","SeaPavilion","CrescentMansion","IslandTrattoria"),
    "autumn-built-amenities": ("PoolCourt","OutdoorCinema","TentCamp","WindStation","BlueBasins","CafeTerrace"),
}

def render_sheet(title,names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=str(ROOT/"public/models/autumn-landmarks.glb"))
    entries={name:bpy.data.objects[name] for name in names}
    for obj in list(scene.objects):
        if obj.name not in entries:
            bpy.data.objects.remove(obj,do_unlink=True)
    view=Vector((.28,-1,.60)).normalized()
    rotation=(-view).to_track_quat('-Z','Y')
    right=rotation@Vector((1,0,0))
    up=rotation@Vector((0,1,0))
    back=Vector((-view.x,-view.y,0)).normalized()
    for i,(name,obj) in enumerate(entries.items()):
        corners=[obj.matrix_world@Vector(v) for v in obj.bound_box]
        xx=[v.dot(right) for v in corners]
        yy=[v.dot(up) for v in corners]
        k=min(15.7/(max(xx)-min(xx)),14.1/(max(yy)-min(yy)))
        obj.scale*=k
        offset_x=((i%3)-1)*18.1-k*(max(xx)+min(xx))/2
        offset_y=(.5-i//3)*16.5-k*(max(yy)+min(yy))/2
        obj.location+=right*offset_x+back*offset_y/back.dot(up)
    bpy.ops.mesh.primitive_plane_add(size=240,location=(0,0,-.055))
    floor=bpy.data.materials.new('Warm stone studio floor')
    floor.diffuse_color=(.34,.31,.28,1)
    bpy.context.object.data.materials.append(floor)
    bpy.ops.object.camera_add(location=view*92)
    camera=bpy.context.object
    camera.rotation_euler=rotation.to_euler()
    camera.data.type='ORTHO'
    camera.data.ortho_scale=54
    camera.data.clip_end=200
    scene.camera=camera
    bpy.ops.object.light_add(type='SUN',location=(-12,-12,23))
    sun=bpy.context.object
    sun.rotation_euler=Vector((.67,.73,-1.24)).to_track_quat('-Z','Y').to_euler()
    sun.data.energy=2.0
    sun.data.angle=math.radians(14)
    world=bpy.data.worlds.new('Neutral skylight')
    scene.world=world
    world.use_nodes=True
    bg=next(n for n in world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.92,.95,1,1)
    bg.inputs['Strength'].default_value=.63
    scene.render.engine='CYCLES'
    scene.cycles.samples=8
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=4
    scene.view_settings.view_transform='Standard'
    scene.view_settings.exposure=-.33
    scene.render.resolution_x=1536
    scene.render.resolution_y=980
    scene.render.resolution_percentage=100
    scene.render.filepath=str(ROOT/'previews'/(title+'.png'))
    bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    for title,names in SHEETS.items():
        render_sheet(title,names)
