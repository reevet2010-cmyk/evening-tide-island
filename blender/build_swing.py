"""Build the Evening Tide garden swing, with its seat assembly hinged at the rail."""

import math
from pathlib import Path
import sys

import bpy
from mathutils import Euler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "blender"))
from build_assets import Model, material
from boat_timber import make_timber


def strand(model, mat, path, radius, sides=6):
    from mathutils import Vector
    rings=[]
    for i,pos in enumerate(path):
        p=Vector(pos)
        before=Vector(path[max(0,i-1)])
        after=Vector(path[min(len(path)-1,i+1)])
        axis=(after-before).normalized()
        reference=Vector((1,0,0)) if abs(axis.x)<.8 else Vector((0,1,0))
        right=axis.cross(reference).normalized()
        up=axis.cross(right)
        rings.append([p+radius*(right*math.cos(n*math.tau/sides)+up*math.sin(n*math.tau/sides))
                      for n in range(sides)])
    model.rings(mat,rings)


def build():
    if not bpy.app.background:
        raise RuntimeError("Run in a separate background Blender process")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    collection=bpy.data.collections.new("Garden swing")
    bpy.context.scene.collection.children.link(collection)
    mats={}
    make_timber(mats)
    # Use the existing UV-controlled timbers in these local orientations.
    oak,seat,cap=mats["wharf_pile"],mats["wharf_deck"],mats["boat_oar"]
    rope1=material("swing_hemp","b7a486",.98)
    rope2=material("swing_hemp_light","cfbd97",.97)
    bronze=material("swing_pin","76634f",.62,.68)
    foot=material("swing_foot","a9a290",.91)
    frame=Model("Oak frame",collection)
    for x in (-1.29,1.29):
        frame.lathe(foot,(x,0,-.12),[(.205,0),(.205,.15),(.182,.182)],sides=26)
        frame.lathe(oak,(x,0,0),[(.132,-.08),(.129,.13),(.115,2.48),(.107,2.62)],sides=32)
        frame.rod(cap,(x,0,1.985),(x*.61,0,2.57),.054,.051,sides=18)
        for z in (.13,.19):
            frame.lathe(bronze,(x,0,z),[(.131,0),(.134,.004),(.134,.018),(.131,.022)],sides=28)
        frame.rod(bronze,(x,-.123,2.51),(x,.126,2.51),.032,sides=18)
    frame.box(seat,(0,0,2.59),(3.18,.195,.187))
    pivot_height=2.47
    for x in (-.62,.62):
        frame.box(bronze,(x,0,2.50),(.078,.198,.064))
        frame.rod(bronze,(x-.068,0,pivot_height),(x+.068,0,pivot_height),.037,sides=20)
    frame.finish()
    frame_objects=set(collection.objects)
    moving=Model("Suspended seat",collection)
    # Local Z=0 is the hinge. The board, both sets of rope and all four stopper knots
    # keep the same transform whenever the web scene swings the exported Empty.
    for x in (-.62,.62):
        for phase,mat in ((0,rope1),(2*math.pi/3,rope2),(4*math.pi/3,rope1)):
            main=[(x+.010*math.cos(phase+u*math.tau*14),.010*math.sin(phase+u*math.tau*14),-.018-u*1.61)
                  for u in (i/84 for i in range(85))]
            strand(moving,mat,main,.011,5)
        for side in (-1,1):
            tip=side*.123
            strand(moving,rope1,[(x,0,-1.61),(x,tip*.58,-1.79),(x,tip,-1.944),
                                   (x,tip,-2.068)],.018,8)
            # The turns gather below the board in a compact stopper knot.
            knot=[(x+.023*math.cos(i*.25),tip+.023*math.sin(i*.25),-2.052+i*.00082)
                  for i in range(41)]
            strand(moving,rope2,knot,.012,7)
        neck=[(x+.027*math.cos(i*.32),.027*math.sin(i*.32),-1.63+i*.0019)
              for i in range(42)]
        strand(moving,rope1,neck,.009,6)
    for y in (-.105,.105):
        moving.box(seat,(0,y,-1.965),(1.49,.206,.085))
    for x in (-.48,.48):
        moving.box(cap,(x,0,-2.025),(.083,.37,.043))
    moving.finish()
    pivot=bpy.data.objects.new("SwingHinge",None)
    collection.objects.link(pivot)
    pivot.empty_display_type="PLAIN_AXES"
    pivot.empty_display_size=.25
    pivot.location=(0,0,pivot_height)
    for obj in list(collection.objects):
        if obj not in frame_objects and obj!=pivot:
            obj.parent=pivot
    bpy.context.view_layer.update()
    result=bpy.ops.export_scene.gltf(filepath=str(ROOT/"public/models/garden-swing.glb"),
        export_format="GLB",collection=collection.name,export_animations=False,export_apply=True,
        export_vertex_color="ACTIVE")
    if "FINISHED" not in result:
        raise RuntimeError("Swing glTF export failed")
    for area in bpy.context.screen.areas:
        if area.type=="VIEW_3D":
            view=area.spaces.active.region_3d
            view.view_distance=5.1
            view.view_location=(0,0,1.33)
            view.view_rotation=Euler((math.radians(80),0,math.radians(10))).to_quaternion()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/"blender/garden-swing.blend"),compress=True)


if __name__=="__main__":
    build()
