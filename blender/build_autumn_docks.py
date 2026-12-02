"""Bake the four working island piers, including the forked harbour landing."""
import json
import math
import random
import shutil
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from boat_timber import baked_image


def linear(hex_code):
    c = [int(hex_code[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c)


def finish(name, color, roughness, metal=0., emission=0.):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*linear(color), 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Metallic'].default_value = metal
    if emission:
        p.inputs['Emission Color'].default_value = m.diffuse_color
        p.inputs['Emission Strength'].default_value = emission
    return m


def quarter_sawn_teak():
    m = finish('Sun-bleached honey teak · longitudinal grain', 'dfa778', .73)
    size = 512
    v, u = np.mgrid[:size, :size]/size
    tau = 2*np.pi
    warp = v+.009*np.sin(tau*u+np.sin(tau*v))+.003*np.cos(tau*(3*u+2*v))
    knots = np.zeros_like(u)
    for cu, cv, ru, rv in ((.27, .36, .10, .05), (.77, .82, .057, .032)):
        dx, dy = (u-cu+.5)%1-.5, (v-cv+.5)%1-.5
        r = (dx/ru)**2+(dy/rv)**2
        warp += dy*.69*np.exp(-r*.63)
        knots += np.exp(-r*2.8)+.4*np.exp(-r)*np.cos(np.sqrt(r)*20)
    bands = (.5+.5*np.cos(tau*(25*warp+.30*np.sin(tau*(warp*4+u)))))**6
    pores = (.5+.5*np.sin(tau*(111*warp+.26*np.sin(tau*8*warp))))**9
    f = 1.02-.115*bands-.052*pores-.18*knots+.036*np.cos(tau*(u+3*warp))
    silver = (.5+.5*np.sin(tau*(2*warp+.13*np.sin(tau*u))))**3
    rgb = np.clip(f[..., None]*(np.asarray([.80, .61, .42])+silver[...,None]*[.024,.048,.070]), 0, 1)
    grain = baked_image('Quarter-sawn teak · honey and pale growth rings',rgb,True)
    slope = lambda a: np.roll(f, -1, a)-np.roll(f, 1, a)
    n = np.stack([-slope(1)*.78, -slope(0)*2., np.ones_like(u)], axis=-1)
    relief = baked_image('Quarter-sawn teak · fine growth ridges', .5+.5*n/np.linalg.norm(n,axis=-1,keepdims=True))
    nodes, links = m.node_tree.nodes, m.node_tree.links
    p = nodes.get('Principled BSDF')
    pigment = nodes.new('ShaderNodeTexImage')
    pigment.image = grain
    links.new(pigment.outputs['Color'],p.inputs['Base Color'])
    normal_texture = nodes.new('ShaderNodeTexImage')
    normal_texture.image = relief
    normal = nodes.new('ShaderNodeNormalMap')
    normal.inputs['Strength'].default_value = .42
    links.new(normal_texture.outputs['Color'],normal.inputs['Color'])
    links.new(normal.outputs['Normal'],p.inputs['Normal'])
    return m


def lerp(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))


def length(a,b):
    return math.dist(a,b)


def clip_x(poly, limit, left):
    out = []
    for a,b in zip(poly,poly[1:]+poly[:1]):
        ia,ib = ((q[0] >= limit if left else q[0] <= limit) for q in (a,b))
        if ia:
            out.append(a)
        if ia != ib:
            out.append(lerp(a,b,(limit-a[0])/(b[0]-a[0])))
    return out


class Part:
    """Keep grouped parts editable while sharing one mesh per finish and pier."""
    def __init__(self, mat, origin):
        self.mat, self.origin = mat, origin
        self.vertices, self.faces, self.uv, self.smooth = [], [], [], []

    def ring_mesh(self, rings, uv, smooth):
        count = len(rings[0])
        base = len(self.vertices)
        for ring in rings:
            for x,z,y in ring:
                self.vertices.append((x-self.origin[0], -(z-self.origin[1]), y))
                self.uv.append(uv(x,z,y))
        self.faces.append(tuple(base+i for i in range(count)))
        self.smooth.append(False)
        for k in range(len(rings)-1):
            old = base+k*count
            for i in range(count):
                j = (i+1)%count
                self.faces.append((old+j,old+i,old+count+i,old+count+j))
                self.smooth.append(smooth)
        self.faces.append(tuple(base+(len(rings)-1)*count+i for i in reversed(range(count))))
        self.smooth.append(False)

    def prism(self,poly,bottom,top,axis=(1.,0.),phase=0.):
        if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1])) < 0:
            poly = list(reversed(poly))
        self.ring_mesh([[(x,z,h) for x,z in poly] for h in (bottom,top)],
            lambda x,z,y:((x*axis[0]+z*axis[1])/3.5+phase,(-x*axis[1]+z*axis[0])/.95+phase*.321+y*.24), False)

    def beam(self,a,b,width,bottom,top):
        size = length(a,b)
        dx,dz = (b[0]-a[0])/size,(b[1]-a[1])/size
        wx,wz = -dz*width/2,dx*width/2
        self.prism([(a[0]-wx,a[1]-wz),(b[0]-wx,b[1]-wz),
                    (b[0]+wx,b[1]+wz),(a[0]+wx,a[1]+wz)],bottom,top,(dx,dz))

    def turned(self,p,profile,sides=16):
        rings=[[(p[0]+r*math.cos(i*math.tau/sides),p[1]+r*math.sin(i*math.tau/sides),h)
            for i in range(sides)] for h,r in profile]
        self.ring_mesh(rings,lambda x,z,y:(x*.43,y),True)

    def write(self,name,collection,parent,bevel):
        if not self.faces:
            return
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices,[],self.faces)
        mesh.update()
        mesh.materials.append(self.mat)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        uv = mesh.uv_layers.new(name='Grain direction')
        uv.uv.foreach_set('vector',[component for loop in mesh.loops for component in self.uv[loop.vertex_index]])
        o=bpy.data.objects.new(name,mesh)
        collection.objects.link(o)
        o.parent=parent
        if bevel:
            mod=o.modifiers.new('Soft milled edges','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.limit_method='ANGLE'
            mod.harden_normals=True
            normals=o.modifiers.new('Planar board faces','WEIGHTED_NORMAL')
            normals.keep_sharp=True


def build_pier(d, materials):
    origin=d['points'][0]
    col=bpy.data.collections.new(d['id'])
    bpy.context.scene.collection.children.link(col)
    root=bpy.data.objects.new(d['id'],None)
    root.location=(origin[0],-origin[1],0)
    root.empty_display_size=.5
    col.objects.link(root)
    parts={k:Part(mat,origin) for k,mat in materials.items()}
    deck,plinth,white,bronze,gold,glass=(parts[k] for k in materials)
    rng=random.Random(d['id'])
    piles=[]

    def pile(p,level,tall=False,radius=.165):
        # The dark tidal foot transitions into newly painted white timber, an
        # antique brass collar and a domed amber-glass navigation lamp.
        if any(length(p,q)<.68 for q in piles):
            return
        piles.append(p)
        top=level+(1.58 if tall else .73)
        water_mark=.15
        plinth.turned(p,[(-1.75,radius*.86),(-.55,radius),(water_mark+.04,radius)])
        white.turned(p,[(water_mark,radius),(water_mark+.10,radius*1.02),(top-.10,radius),(top-.06,radius*.96)])
        bronze.turned(p,[(water_mark-.055,radius*1.02),(water_mark+.055,radius*1.025)])
        bronze.turned(p,[(top-.16,radius*1.03),(top-.117,radius*1.07),(top-.095,radius*1.04)])
        gold.turned(p,[(top-.097,radius),(top-.05,radius*1.10),(top-.015,radius*1.07),(top+.005,radius*.93)])
        glass.turned(p,[(top,radius*.88),(top+.046,radius*.87),(top+.076,radius*.75)])
        gold.turned(p,[(top+.065,radius*.89),(top+.11,radius*.83),(top+.15,radius*.67),
                       (top+.18,radius*.43),(top+.19,radius*.12)])

    for run in d['runs']:
        a,b=run['start']; e,c=run['end']
        length_m=(length(a,e)+length(b,c))*.5
        stair=run['steps']
        count=stair or max(1,round(length_m/.255))
        along=(b[0]-a[0],b[1]-a[1])
        axis=tuple(v/math.hypot(*along) for v in along)
        level=d['level']
        def height(t):
            if not stair:
                return level
            i=min(stair-1,int(t*stair))
            return d['startHeight']+(level-d['startHeight'])*i/stair
        for i in range(count):
            f0=(i+.008)/count; f1=(i+.992)/count
            edge=[lerp(a,e,f0),lerp(b,c,f0),lerp(b,c,f1),lerp(a,e,f1)]
            y=height((i+.5)/count)
            deck.prism(edge,y-(.235 if stair else .132),y,axis,rng.random()*5)
            if stair:
                # Pale nosing catches dusk light and makes the treads readable from above.
                bronze.beam(lerp(edge[2],edge[3],.018),lerp(edge[2],edge[3],.982),.021,y-.008,y+.003)
            # Galvanized fasteners at either end of each board.
            for side in (.10,.90):
                pin=lerp(lerp(a,e,(f0+f1)*.5),lerp(b,c,(f0+f1)*.5),side)
                bronze.turned(pin,[(y+.001,.016),(y+.004,.015)],8)
        for outer1,outer2 in ((a,e),(b,c)):
            n=stair or 1
            for j in range(n):
                f,t=j/n,(j+1)/n
                lo,hi=lerp(outer1,outer2,f),lerp(outer1,outer2,t)
                y=height((f+t)*.5)
                plinth.beam(lo,hi,.21,y-.38,y-.075)
                white.beam(lo,hi,.14,y-.235,y+.020)
                deck.beam(lo,hi,.155,y+.019,y+.064)
        if stair:
            stations=(0.,.97)
        elif length_m>5.9:
            stations=(.09,.51,.96)
        elif run['type']=='finger':
            stations=(.95,)
        elif length_m>3.:
            stations=(.12,.95)
        else:
            stations=()
        for t in stations:
            aa,bb=lerp(a,e,t),lerp(b,c,t)
            y=height(t)
            tip=run['terminal'] and t>.90 and run['type'] in ('finger','jetty')
            for u in (-.013,1.013):
                pile(lerp(aa,bb,u),y,tall=tip,radius=.225 if tip else .153)
            plinth.beam(lerp(aa,bb,-.02),lerp(aa,bb,1.02),.215,y-.42,y-.19)
        if run['terminal'] and run['type'] in ('finger','jetty'):
            white.beam(e,c,.115,level-.245,level+.025)
            deck.beam(e,c,.14,level+.023,level+.066)
            # A pair of low cleats, set inboard so mooring lines can clear the fascia.
            for u in (.24,.76):
                foot=lerp(lerp(a,e,.85),lerp(b,c,.85),u)
                ax,az=axis
                bronze.turned(foot,[(level+.005,.097),(level+.027,.101),(level+.09,.049)],14)
                ends=[(foot[0]+t*ax,foot[1]+t*az) for t in (-.145,.145)]
                bronze.beam(*ends,.058,level+.084,level+.132)

    if d['junction']:
        ring=d['junction']; level=d['level']
        minx,maxx=min(p[0] for p in ring),max(p[0] for p in ring)
        n=math.ceil((maxx-minx)/.24)
        for i in range(n):
            left=minx+(maxx-minx)*(i+.008)/n
            right=minx+(maxx-minx)*(i+.992)/n
            poly=clip_x(clip_x(ring,left,True),right,False)
            if len(poly)>2:
                deck.prism(poly,level-.135,level,(0.,1.),rng.random()*5)
        portals=[d['runs'][-3]['end'],d['runs'][-2]['start'],d['runs'][-1]['start']]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            if any(a in ends and b in ends for ends in portals):
                continue
            white.beam(a,b,.14,level-.24,level+.025)
            deck.beam(a,b,.155,level+.022,level+.062)
            # Keep the opening clear where boats pull between the two fingers.
            q=lerp(a,b,.5)
            if q[1]>d['points'][-1][1]:
                plinth.turned(q,[(-1.65,.20),(level-.10,.21)])
    for name,part in parts.items():
        bevel={'Teak':.008}.get(name,0.)
        part.write(d['id']+'_'+name,col,root,bevel)


def build():
    if not bpy.app.background:
        raise RuntimeError('Run this builder with blender -b')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    raw=subprocess.check_output([shutil.which('node'),'--input-type=module','-e',
        "import {dockDesigns} from './src/autumn-docks.js';console.log(JSON.stringify(dockDesigns))"],cwd=ROOT)
    designs=json.loads(raw)
    materials={'Teak':quarter_sawn_teak(),'Timberwork':finish('Tidal oak · tarred lower pile','65412a',.86),
        'MarineWhite':finish('Marine enamel · chalk white','ffffff',.46),
        'Bronze':finish('Patinated bronze · structural bands','674c34',.49,.51),
        'Brass':finish('Gilded bronze · domed pile caps','edac39',.33,.46),
        'Glass':finish('Amber opal · navigation lamps','ffe2a3',.28,0.,1.4)}
    for dock in designs:
        build_pier(dock,materials)
    bpy.context.scene.view_settings.view_transform='Standard'
    bpy.context.scene.unit_settings.system='METRIC'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view=area.spaces.active
            view.shading.color_type='MATERIAL'
            view.shading.studio_light='paint.sl'
            view.overlay.show_floor=False
            view.region_3d.view_location=(34.4,-46.,.9)
            view.region_3d.view_distance=27.
            view.region_3d.view_rotation=Vector((-.38,1.,-.71)).to_track_quat('-Z','Y')
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'autumn-docks.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'public/models/autumn-docks.glb'),export_format='GLB',
        export_animations=False,export_apply=True)


if __name__=='__main__':
    build()
