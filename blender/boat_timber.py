"""Bake original tileable timber maps and prepare the UVs of the harbour assets."""

import bpy
import numpy as np


FINISHES = {
    "wharf_deck": (.80, .78, .72), "wharf_pile": (.60, .51, .41),
    "wharf_end": (.83, .74, .62), "boat_inner": (.92, .70, .53),
    "boat_trim": (.80, .62, .45), "boat_seat": (.77, .63, .49),
    "boat_floor": (.81, .71, .60), "boat_oar": (1., .80, .58),
    "boat_hull": (.30, .49, .47), "boat_stripe": (.93, .91, .80),
}


def baked_image(name, rgb, color=False):
    height, width = rgb.shape[:2]
    image = bpy.data.images.new(name, width=width, height=height, alpha=False)
    image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb, 0., 1.)
    image.pixels.foreach_set(rgba.ravel())
    image.file_format = "PNG"
    image.pack()
    return image


def make_timber(mats):
    size = 512
    v, u = np.mgrid[:size, :size] / size
    tau = np.pi * 2
    rng = np.random.default_rng(139)
    # One period in both directions. Fine pores bow around oval knots.
    warp = v + .009*np.sin(tau*u + 1.7*np.sin(tau*v)) + .004*np.sin(tau*(2*u+v))
    knots = np.zeros_like(v)
    for cu, cv, ru, rv in ((.24, .31, .078, .045), (.77, .82, .051, .025)):
        dx, dy = (u-cu+.5)%1-.5, (v-cv+.5)%1-.5
        radial = np.sqrt((dx/ru)**2 + (dy/rv)**2)
        warp += .70 * dy * np.exp(-.52*radial**2)
        knots += np.exp(-2.3*radial**2)+.35*np.exp(-.55*radial**2)*(.5+.5*np.cos(radial*21))
    phase = tau*(18*warp+.30*np.sin(tau*3*warp)+.12*np.cos(tau*(7*warp+u)))
    latewood = ((1+np.cos(phase))*.5)**6
    narrow = (.5+.5*np.sin(tau*(96*warp+.54*np.sin(phase)+.25*np.sin(tau*u))))**7
    fine = .54*np.sin(tau*139*warp)+.46*np.sin(tau*193*warp+np.sin(tau*(u+v)))
    grain = .70-.093*latewood-.055*narrow-.13*knots+.016*fine
    grain += .033*np.sin(tau*(3*warp+u))+.021*np.sin(tau*7*warp)+rng.normal(0,.011,v.shape)
    # Baked in sRGB so the small colour differences survive browser mip filtering.
    rgb = np.stack([grain+.055, grain+.012, grain-.068], axis=-1)
    base = baked_image("Harbour timber - growth rings and salt",rgb,True)
    du = np.roll(grain,-1,axis=1)-np.roll(grain,1,axis=1)
    dv = np.roll(grain,-1,axis=0)-np.roll(grain,1,axis=0)
    normal = np.stack([-du*.72,-dv*1.28,np.ones_like(v)],axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    relief = baked_image("Harbour timber - raised latewood", normal*.5+.5)
    end_radius = np.sqrt(((u-.46)*1.06)**2+((v-.54)*.94)**2)
    rings = (.5+.5*np.cos(tau*(end_radius*28 + .065*np.sin(tau*(u*6+v*4)))))**4
    angle = np.arctan2(v-.54,u-.46)
    cracks = np.zeros_like(v)
    for a,inner in ((-.59,.19),(1.93,.33),(-2.64,.31),(.83,.39)):
        cracks = np.maximum(cracks,np.exp(-((np.sin(angle-a)*end_radius)/.004)**2)*
                           (np.cos(angle-a)>0)*np.clip((end_radius-inner)*14,0,1))
    endtone = .69-.125*rings-.29*cracks+rng.normal(0,.025,v.shape)
    end_rgb = np.stack([endtone+.085,endtone+.035,endtone-.028],axis=-1)
    endcut = baked_image("Harbour timber - sawn end grain",end_rgb,True)
    for name in FINISHES:
        mat = bpy.data.materials.new("Evening Tide · " + name)
        mat.use_nodes = True
        tree = mat.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Roughness"].default_value = .76 if name in {"boat_oar","boat_trim"} else .91
        pigment = tree.nodes.new("ShaderNodeTexImage")
        pigment.image = endcut if name=="wharf_end" else base
        pigment.location = (-620,320)
        # glTF multiplies mesh COLOR_0 by this baked albedo.
        multiply = tree.nodes.new("ShaderNodeMixRGB")
        multiply.blend_type = "MULTIPLY"
        multiply.inputs[0].default_value = 1.
        multiply.location = (-280,320)
        vertex = tree.nodes.new("ShaderNodeVertexColor")
        vertex.layer_name = "Timber stain"
        vertex.location = (-620,100)
        tree.links.new(pigment.outputs["Color"],multiply.inputs[1])
        tree.links.new(vertex.outputs["Color"],multiply.inputs[2])
        tree.links.new(multiply.outputs["Color"],shader.inputs["Base Color"])
        if name!="wharf_end":
            image = tree.nodes.new("ShaderNodeTexImage")
            image.image = relief
            image.location = (-620,-130)
            bump = tree.nodes.new("ShaderNodeNormalMap")
            bump.location = (-270,-150)
            bump.inputs["Strength"].default_value = .25 if name in {"boat_hull","boat_stripe"} else .53
            tree.links.new(image.outputs["Color"],bump.inputs["Color"])
            tree.links.new(bump.outputs["Normal"],shader.inputs["Normal"])
        mats[name] = mat


def map_timber(data, kind):
    import math
    uv = data.uv_layers.new(name="Long grain")
    stains = data.color_attributes.new(name="Timber stain",type="BYTE_COLOR",domain="POINT")
    data.color_attributes.active_color = stains
    for vert in data.vertices:
        x,y,z = vert.co
        row = round(y/.34) if kind=="wharf_deck" else round(x/.15) if kind=="boat_floor" else 0
        tone = (.82+.16*math.sin(row*17.3+1.1)) if kind=="wharf_deck" else .94+.06*math.sin(row*17.3+1.1)
        if kind=="wharf_pile":
            tone *= .77 + .23*max(0.,min(1.,z+.22))
        stains.data[vert.index].color = tuple(min(1., c*tone) for c in FINISHES[kind])+(1.,)
    # Arc length around the hull keeps grain running fore-aft around the curved bow.
    angles = [i*2*math.pi/256 for i in range(257)]
    profile = [(1.18*math.sin(a)*(.84-.19*math.cos(a)),2.74*math.cos(a)) for a in angles]
    station = [0.]
    for a,b in zip(profile,profile[1:]):
        station.append(station[-1]+math.dist(a,b))
    def hull_uv(x,y,z):
        scale = 1.
        for _ in range(4):
            c=max(-1.,min(1.,y/(2.74*scale)))
            scale=max(.02,math.hypot(x/(1.18*(.84-.19*c)),y/2.74))
        c=max(-1.,min(1.,y/(2.74*scale)))
        angle = math.atan2(x/(1.18*(.84-.19*c)),y/2.74) % (2*math.pi)
        idx=angle*256/(2*math.pi)
        first=min(255,int(idx))
        along=station[first]+(idx-first)*(station[first+1]-station[first])
        return along/2.8,(z-.32*abs(c)**5+.36*(scale-1))/.75
    for face in data.polygons:
        dx,dy,dz = (abs(axis) for axis in face.normal)
        hull_seam = kind in {"boat_hull","boat_inner","boat_trim","boat_stripe"} and face.center.y>0 and face.center.x<0
        for loop in face.loop_indices:
            x,y,z = data.vertices[data.loops[loop].vertex_index].co
            if kind in {"wharf_pile","wharf_end"}:
                cx = 1.29 if x>0 else -1.29
                cy = .24+round((y-.24)/2.06)*2.06
                if kind=="wharf_end":
                    a,b = .5+(x-cx)/.32,.5+(y-cy)/.32
                else:
                    a,b = z/2.8,(x-cx)*2.1+(y-cy)*2.7+cy*.39
            elif kind=="wharf_deck":
                row=round(y/.34)
                a,b = x/3.2+row*.397,(y if dz>=dy else z)/.86+row*.617
            elif kind=="boat_seat":
                a,b = x/2.4, (y if dz>dy else z)/.78
            elif kind=="boat_oar":
                a,b = (x*.413+y*.911)/2.2,(x*.911-y*.413+z*.45)/.57
            elif kind in {"boat_hull","boat_inner","boat_trim","boat_stripe"}:
                a,b = hull_uv(x,y,z)
                if hull_seam and a<.12:
                    a+=station[-1]/2.8
            else:
                a,b = y/2.8,(x if dz>max(dx,dy) else z+x*.11)/.89
            uv.uv[loop].vector = (a,b)
