"""Box-mapped tidal limestone, with a damp foot, splash deposits and lichen."""
from pathlib import Path

import bpy

TEXTURES = Path(__file__).resolve().parents[1] / "public" / "textures"


def apply_rock_material(mat):
    """Apply to the joined coastal mesh whose origin is world zero and units are metres."""
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()

    def feed(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        else:
            socket.default_value = value

    def math_node(op, a, b=None, label=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        node.label = label or ""
        feed(node.inputs[0],a)
        if b is not None:
            feed(node.inputs[1],b)
        return node.outputs[0]

    def smooth(low, high, value, label):
        node = nodes.new("ShaderNodeMapRange")
        node.label = label
        node.interpolation_type = "SMOOTHSTEP"
        node.clamp = True
        for slot,val in enumerate((value,low,high,0.,1.)):
            feed(node.inputs[slot],val)
        return node.outputs[0]

    def mix(a,b,t,label,op="MIX"):
        node = nodes.new("ShaderNodeMixRGB")
        node.blend_type, node.label = op, label
        for slot,val in enumerate((t,a,b)):
            feed(node.inputs[slot],val)
        return node.outputs[0]

    geo = nodes.new("ShaderNodeNewGeometry")
    scaled = nodes.new("ShaderNodeVectorMath")
    scaled.operation = "SCALE"
    scaled.inputs["Scale"].default_value = 1/3.15
    feed(scaled.inputs[0],geo.outputs["Position"])
    scaled.label = "3.15 metre mineral tile"

    def box_image(filename, color, label):
        image = bpy.data.images.load(str(TEXTURES/filename),check_existing=True)
        image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        image.pack()
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        tex.projection, tex.projection_blend = "BOX", .30
        tex.label = label
        feed(tex.inputs["Vector"],scaled.outputs["Vector"])
        return tex.outputs["Color"]

    grain = box_image("autumn-limestone-diff.jpg",True,"Calcite, tilted mineral seams and scanned grit")
    shore = box_image("autumn-limestone-shore.jpg",False,"R salt deposits • G roughness • B growth")
    height = box_image("autumn-limestone-height.png",False,"Integrated scanned surface slopes")
    masks = nodes.new("ShaderNodeSeparateColor")
    feed(masks.inputs["Color"],shore)
    salt, rough, algae = masks.outputs[:3]
    pos = nodes.new("ShaderNodeSeparateXYZ")
    feed(pos.inputs[0],geo.outputs["Position"])
    x,y,z = pos.outputs[:3]
    normal = nodes.new("ShaderNodeSeparateXYZ")
    feed(normal.inputs[0],geo.outputs["Normal"])
    # Blender Y corresponds to -Z in the web scene.
    heading = math_node("SUBTRACT",math_node("MULTIPLY",x,.67),math_node("MULTIPLY",y,.54))
    h = math_node("ADD",heading,math_node("MULTIPLY",algae,1.18))
    waterline = math_node("ADD",.045,math_node("ADD",math_node("MULTIPLY",.13,math_node("SINE",h)),
                                              math_node("MULTIPLY",.47,algae)),"Irregular still water level")
    above = math_node("SUBTRACT",z,waterline,label="Height above the wet line")
    wet = math_node("SUBTRACT",1.,smooth(-.22,.54,above,"Tidal moisture"))
    salt_band = math_node("MULTIPLY",smooth(-.11,.17,above,"Salt above spray"),
                          math_node("SUBTRACT",1.,smooth(.25,.79,above,"Top of splash zone")))
    weed = math_node("MULTIPLY",math_node("SUBTRACT",1.,smooth(.13,.69,z,"Intertidal zone")),
                     smooth(.48,.69,algae,"Brown-green sea growth"))
    lichen = math_node("MULTIPLY",smooth(.54,.82,normal.outputs["Z"],"Upward ledges"),
                       math_node("MULTIPLY",smooth(1.,1.8,z,"Dry stone"),smooth(.59,.72,algae,"Lichen patches")))
    pig = nodes.new("ShaderNodeVertexColor")
    pig.layer_name = "Pigment"
    scale = nodes.new("ShaderNodeVectorMath")
    scale.operation = "SCALE"
    feed(scale.inputs[0],pig.outputs["Color"])
    scale.inputs["Scale"].default_value = 1.32
    tinted = nodes.new("ShaderNodeVectorMath")
    tinted.operation = "ADD"
    feed(tinted.inputs[0],scale.outputs["Vector"])
    tinted.inputs[1].default_value = (.12,.13,.17)
    dry = mix(grain,mix((.90,.90,.92,1),tinted.outputs["Vector"],.76,"Blender stone pigment"),1.,
              "Dry limestone","MULTIPLY")
    dry = mix(dry,(.23,.18,.062,1),math_node("MULTIPLY",.32,lichen),"Lichen on ledges")
    wet_tone = mix((.33,.30,.30,1),(.15,.17,.078,1),weed,"Soaked stone and algae")
    wet_color = mix(dry,wet_tone,1.,"Water-darkened rock","MULTIPLY")
    albedo = mix(mix(dry,wet_color,wet,"Tidal limestone"),(.75,.69,.60,1),
                 math_node("MULTIPLY",math_node("MULTIPLY",salt_band,salt),.58),"Salt on raised grains")
    finish = mix(rough,math_node("ADD",.22,math_node("MULTIPLY",algae,.14)),wet,"Wet film roughness")
    relief = nodes.new("ShaderNodeBump")
    relief.label = "Scan relief on all three axes"
    feed(relief.inputs["Height"],height)
    relief.inputs["Distance"].default_value = .12
    feed(relief.inputs["Strength"],math_node("SUBTRACT",1.,math_node("MULTIPLY",wet,.35)))
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    feed(bsdf.inputs["Base Color"],albedo)
    feed(bsdf.inputs["Roughness"],finish)
    feed(bsdf.inputs["Normal"],relief.outputs["Normal"])
    output = nodes.new("ShaderNodeOutputMaterial")
    feed(output.inputs["Surface"],bsdf.outputs[0])

    # Lay the graph out from final finish back to its photograph inputs.
    depth = {output:0}
    frontier = [output]
    while frontier:
        n = frontier.pop()
        for socket in n.inputs:
            for link in socket.links:
                source = link.from_node
                if depth.get(source,-1) <= depth[n]:
                    depth[source] = depth[n]+1
                    frontier.append(source)
    column_offsets = {}
    for n,level in depth.items():
        row = column_offsets.get(level,0)
        n.location = (-210*level,-row)
        column_offsets[level] = row+(345 if n.type in {"TEX_IMAGE","BSDF_PRINCIPLED","MAP_RANGE"} else 185)
    return mat
