"""How the game draws a villager, rebuilt as Blender shader nodes from the game's own files.

The villager materials (b0, cloth, e, m: all the same) run this texture combiner (read from the model's MTOB,
PICA stages 0-3, checked on cat00):
    lit   = min(1, fragment primary + vertex colour)
    shine = fragment secondary x texture alpha                      (the alpha is the shine mask, not transparency)
    out   = min(1, lit x texture colour + lit x shine)
Fragment primary = scene ambient + light diffuse x max(N.L, 0)        (material ambient and diffuse are 1)
Fragment secondary = specular0 x light specular x D0[|N.V|] + specular1 x light specular x D1[|N.H|]
                     (layer configuration 2; D0 = lu_npc_rim1, the rim light; D1 = lu_npc_spc1, the highlight)
Vertex colour = the hemisphere light (the meshes have no vertex colours of their own), by the game's vertex shader
(Shader/nwgfx_DefaultShader.bcsdr, code 0x172-0x17a):  t = N.dir x lerp + lerp  (lerp = 0.5 in most files: the
normal's side, 0 to 1);  colour = (ground + (sky - ground) x t) x material diffuse.
Not known: whether the game hands the direction over as stored (it is not unit length in the files: here it is made
unit length) and in which space (here: the world's). Ground and sky differ little, so this moves the result by a few
hundredths at most.

The lights are the game's scene files Light/<scene>.bltpa (ambient: +4 RGBA floats), .bltpf (one directional
light: +4 diffuse RGBA, +0x14 specular RGBA (both specular colours), +0x24 its own ambient, +0x34 two s16 angles:
the vector (0, -1, 0) turned about X by the first and about Y by the second, 65536 = a full turn; FUN_002563d8)
and .bltph (hemisphere: +4 ground RGBA, +0x14 sky RGBA, +0x24 lerp, +0x28 direction). The town and the houses'
rooms take their light from Environment/EnvironmentParameter.bin by the time of day, which is not decoded: the
scenes offered are the ones with files (the campsite tent is "CampNpc").
The look-up tables are in LUT/Lut_GardenPlus.bcres: 256 entries, the value in the low 12 bits.

The game works on the colour values as they are stored (no linear light), so the images are read as raw numbers
(Non-Color), the sums are done on those, and the result is turned into Blender's linear colour at the end; with the
scene's view transform on Standard the picture then shows the game's numbers.
"""
import math, os, struct
try:
    from . import cgfx_model as cm
except ImportError:
    import cgfx_model as cm

DEFAULT_SCENE = "CampNpc"
GROUP = "VV Game Look"

# ---- the game's files ------------------------------------------------------------------------------------------
def scenes(romfs):
    """the light scenes that have an ambient and a directional light file, by name"""
    d = os.path.join(romfs, "Light")
    try: names = os.listdir(d)
    except OSError: return []
    have = {os.path.splitext(n)[0] for n in names if n.endswith(".bltpf")}
    return sorted(n for n in have if os.path.isfile(os.path.join(d, n + ".bltpa")))

def game_to_blender(v):
    """a game vector (x right, y up, z to the viewer) as the add-on places the model: (x, -z, y)"""
    return (v[0], -v[2], v[1])

def _norm(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)

def light(romfs, scene):
    """-> dict: ambient, diffuse, specular (RGB 0-1), to_light (unit vector, Blender axes), ground, sky, hemi_dir,
    hemi_lerp"""
    d = os.path.join(romfs, "Light")
    a = open(os.path.join(d, scene + ".bltpa"), "rb").read()
    f = open(os.path.join(d, scene + ".bltpf"), "rb").read()
    out = {"ambient": struct.unpack_from("<3f", a, 4), "diffuse": struct.unpack_from("<3f", f, 4),
           "specular": struct.unpack_from("<3f", f, 0x14)}
    own = struct.unpack_from("<3f", f, 0x24)                  # the light's own ambient (0 in every file)
    out["ambient"] = tuple(x + y for x, y in zip(out["ambient"], own))
    a1, a2 = (v / 65536.0 * 2 * math.pi for v in struct.unpack_from("<2h", f, 0x34))
    s1, c1, s2, c2 = math.sin(a1), math.cos(a1), math.sin(a2), math.cos(a2)
    out["to_light"] = _norm(game_to_blender((s1 * s2, c1, s1 * c2)))    # minus the way the light travels
    try:
        h = open(os.path.join(d, scene + ".bltph"), "rb").read()
        out["ground"] = struct.unpack_from("<3f", h, 4); out["sky"] = struct.unpack_from("<3f", h, 0x14)
        out["hemi_lerp"] = struct.unpack_from("<f", h, 0x24)[0]
        out["hemi_dir"] = _norm(game_to_blender(struct.unpack_from("<3f", h, 0x28)))
    except (OSError, struct.error):
        out["ground"] = out["sky"] = (0.0, 0.0, 0.0); out["hemi_dir"] = (0.0, 0.0, 1.0); out["hemi_lerp"] = 0.5
    return out

def lut(romfs, name):
    """-> the table's 256 values, 0-1 (index 0: input 0)"""
    d = open(os.path.join(romfs, "LUT", "Lut_GardenPlus.bcres"), "rb").read()
    rd = cm.R(d)
    for sets in rd.sections()[2]:
        for n, o in rd.dict(rd.rel(sets[1] + 0x1c)):
            if n != name: continue
            # the PICA command: the first value, the header (register 0x1c8, 255 more values), then the rest
            words = [rd.u32(o + 0x14)] + [rd.u32(o + 0x1c + 4 * i) for i in range(255)]
            return [(w & 0xfff) / 4095.0 for w in words]
    raise KeyError(name)

def material_colors(path):
    """a model's materials: name -> {"specular0", "specular1"} (RGB), from its MTOB records"""
    d = open(path, "rb").read()
    out = {}
    at = d.find(b"MTOB")
    while at >= 0:
        o = at - 4
        name = d[o + 0xc + struct.unpack_from("<I", d, o + 0xc)[0]:]
        name = name[:name.index(b"\0")].decode("latin1")
        out[name] = {"specular0": struct.unpack_from("<3f", d, o + 0x54), "specular1": struct.unpack_from("<3f", d, o + 0x64)}
        at = d.find(b"MTOB", at + 4)
    return out

# ---- the picture, worked out in plain Python (for checks without Blender, and tools/) ------------------------------
def shade(tex, alpha, normal, view, lt, rim, spc, spec0=(0.8, 0.8, 0.8), spec1=(0.8, 0.8, 0.8)):
    """one point: texture colour and alpha 0-1, unit normal and to-viewer vectors (Blender axes) -> RGB 0-1"""
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    nl = max(0.0, dot(normal, lt["to_light"]))
    w = lt.get("hemi_lerp", 0.5)
    t = dot(normal, lt["hemi_dir"]) * w + w
    lit = [min(1.0, lt["ambient"][k] + lt["diffuse"][k] * nl + lt["ground"][k] + (lt["sky"][k] - lt["ground"][k]) * t)
           for k in range(3)]
    h = _norm(tuple(a + b for a, b in zip(lt["to_light"], view)))
    look = lambda table, x: table[max(0, min(255, int(abs(x) * 256)))]
    sec = [min(1.0, lt["specular"][k] * (spec0[k] * look(rim, dot(normal, view)) + spec1[k] * look(spc, dot(normal, h))))
           for k in range(3)]
    return tuple(min(1.0, lit[k] * tex[k] + lit[k] * sec[k] * alpha) for k in range(3))

# ---- Blender ------------------------------------------------------------------------------------------------------
def _lut_image(bpy, name, values):
    img = bpy.data.images.get(name)
    if not img: img = bpy.data.images.new(name, 256, 1, alpha=False, float_buffer=True)
    px = []
    for v in values: px += (v, v, v, 1.0)
    img.pixels = px; img.colorspace_settings.name = "Non-Color"; img.use_fake_user = True
    return img

def _srgb_to_linear_group(bpy):
    name = "VV sRGB to linear"
    g = bpy.data.node_groups.get(name)
    if g: return g
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    g.interface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
    g.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, l = g.nodes, g.links
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    sep = n.new("ShaderNodeSeparateColor"); comb = n.new("ShaderNodeCombineColor")
    l.new(gi.outputs[0], sep.inputs[0])
    for k in range(3):
        low = n.new("ShaderNodeMath"); low.operation = "DIVIDE"; low.inputs[1].default_value = 12.92
        add = n.new("ShaderNodeMath"); add.operation = "ADD"; add.inputs[1].default_value = 0.055
        div = n.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[1].default_value = 1.055
        pw = n.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 2.4
        cut = n.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = 0.04045
        mix = n.new("ShaderNodeMix"); mix.data_type = "FLOAT"
        c = sep.outputs[k]
        l.new(c, low.inputs[0]); l.new(c, add.inputs[0]); l.new(add.outputs[0], div.inputs[0]); l.new(div.outputs[0], pw.inputs[0])
        l.new(c, cut.inputs[0]); l.new(cut.outputs[0], mix.inputs["Factor"])
        l.new(low.outputs[0], mix.inputs["A"]); l.new(pw.outputs[0], mix.inputs["B"])
        l.new(mix.outputs["Result"], comb.inputs[k])
    l.new(comb.outputs[0], go.inputs[0])
    return g

def _linear_to_srgb_group(bpy):
    name = "VV linear to sRGB"
    g = bpy.data.node_groups.get(name)
    if g: return g
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    g.interface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
    g.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    n, l = g.nodes, g.links
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    sep = n.new("ShaderNodeSeparateColor"); comb = n.new("ShaderNodeCombineColor")
    l.new(gi.outputs[0], sep.inputs[0])
    for k in range(3):
        low = n.new("ShaderNodeMath"); low.operation = "MULTIPLY"; low.inputs[1].default_value = 12.92
        pos = n.new("ShaderNodeMath"); pos.operation = "MAXIMUM"; pos.inputs[1].default_value = 0.0
        pw = n.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 1.0 / 2.4
        mul = n.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 1.055
        off = n.new("ShaderNodeMath"); off.operation = "SUBTRACT"; off.inputs[1].default_value = 0.055
        cut = n.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = 0.0031308
        mix = n.new("ShaderNodeMix"); mix.data_type = "FLOAT"
        c = sep.outputs[k]
        l.new(c, low.inputs[0]); l.new(c, pos.inputs[0]); l.new(pos.outputs[0], pw.inputs[0])
        l.new(pw.outputs[0], mul.inputs[0]); l.new(mul.outputs[0], off.inputs[0])
        l.new(c, cut.inputs[0]); l.new(cut.outputs[0], mix.inputs["Factor"])
        l.new(low.outputs[0], mix.inputs["A"]); l.new(off.outputs[0], mix.inputs["B"])
        l.new(mix.outputs["Result"], comb.inputs[k])
    l.new(comb.outputs[0], go.inputs[0])
    return g

def look_group(bpy, lt, rim, spc, spec0=(0.8, 0.8, 0.8), spec1=(0.8, 0.8, 0.8), name=GROUP):
    """The node group `name` (made again each time, so a change of light shows): Texture, Shine -> Shader.
    Shine: the texture's alpha (0 where a material has none: no highlight)."""
    old = bpy.data.node_groups.get(name)
    g = bpy.data.node_groups.new(name, "ShaderNodeTree")
    g.interface.new_socket("Texture", in_out="INPUT", socket_type="NodeSocketColor")
    g.interface.new_socket("Shine", in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    n, l = g.nodes, g.links
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    geo = n.new("ShaderNodeNewGeometry")
    def vec(v):
        c = n.new("ShaderNodeCombineXYZ")
        for k in range(3): c.inputs[k].default_value = v[k]
        return c.outputs[0]
    def vmath(op, a, b=None, scale=None):
        m = n.new("ShaderNodeVectorMath"); m.operation = op
        l.new(a, m.inputs[0])
        if b is not None: l.new(b, m.inputs[1])
        if scale is not None: l.new(scale, m.inputs["Scale"])
        return m.outputs["Value"] if op == "DOT_PRODUCT" else m.outputs["Vector"]
    def math1(op, a, b=None, const=None):
        m = n.new("ShaderNodeMath"); m.operation = op
        l.new(a, m.inputs[0])
        if b is not None: l.new(b, m.inputs[1])
        if const is not None: m.inputs[1].default_value = const
        return m.outputs[0]
    one = vec((1.0, 1.0, 1.0))
    N, V, L = geo.outputs["Normal"], geo.outputs["Incoming"], vec(lt["to_light"])
    # lit = min(1, ambient + diffuse x max(N.L, 0) + hemisphere)
    nl = math1("MAXIMUM", vmath("DOT_PRODUCT", N, L), const=0.0)
    prim = vmath("ADD", vec(lt["ambient"]), vmath("SCALE", vec(lt["diffuse"]), scale=nl))
    w = lt.get("hemi_lerp", 0.5)
    t = math1("ADD", math1("MULTIPLY", vmath("DOT_PRODUCT", N, vec(lt["hemi_dir"])), const=w), const=w)
    span = vec(tuple(s - gr for s, gr in zip(lt["sky"], lt["ground"])))
    hemi = vmath("ADD", vec(lt["ground"]), vmath("SCALE", span, scale=t))
    lit = vmath("MINIMUM", vmath("ADD", prim, hemi), one)
    # shine = light specular x (specular0 x rim[|N.V|] + specular1 x highlight[|N.H|])
    H = vmath("NORMALIZE", vmath("ADD", L, V))
    def table(name, values, x):
        tex = n.new("ShaderNodeTexImage"); tex.image = _lut_image(bpy, name, values)
        tex.interpolation = "Linear"; tex.extension = "EXTEND"
        c = n.new("ShaderNodeCombineXYZ"); c.inputs[1].default_value = 0.5
        l.new(math1("ADD", math1("MULTIPLY", math1("ABSOLUTE", x), const=255.0 / 256.0), const=0.5 / 256.0), c.inputs[0])
        l.new(c.outputs[0], tex.inputs["Vector"])
        return tex.outputs["Color"]
    r = table("VV lut rim", rim, vmath("DOT_PRODUCT", N, V))
    s = table("VV lut highlight", spc, vmath("DOT_PRODUCT", N, H))
    sp = lt["specular"]
    sec = vmath("ADD", vmath("MULTIPLY", vec(tuple(a * b for a, b in zip(sp, spec0))), r),
                vmath("MULTIPLY", vec(tuple(a * b for a, b in zip(sp, spec1))), s))
    sec = vmath("MINIMUM", sec, one)
    shine = vmath("SCALE", sec, scale=gi.outputs["Shine"])
    # out = min(1, lit x texture + lit x shine)
    total = vmath("MINIMUM", vmath("MULTIPLY", lit, vmath("ADD", gi.outputs["Texture"], shine)), one)
    conv = n.new("ShaderNodeGroup"); conv.node_tree = _srgb_to_linear_group(bpy)
    l.new(total, conv.inputs[0])
    em = n.new("ShaderNodeEmission")
    l.new(conv.outputs[0], em.inputs["Color"])
    l.new(em.outputs[0], go.inputs[0])
    if old:                                                  # materials move to the new one, the old one goes
        old.user_remap(g); bpy.data.node_groups.remove(old); g.name = name
    return g

def apply(bpy, mat, image, group, flat=None, alpha="shine", painted=False, shine=None):
    """The material draws `image` the game's way; without an image, the plain colour `flat` (RGB 0-1, as stored) with
    no highlight. The image's alpha: "shine" (the villagers' highlight mask), "cutout" (holes: the fences) or "none".
    painted: the image is one the user paints on (an ordinary sRGB image, left as it is: its colours are turned back
    into the stored numbers in the material). shine: a grey image that is the highlight mask instead of the alpha.
    -> the image's texture node (the one Texture Paint paints), or None."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    look = nt.nodes.new("ShaderNodeGroup"); look.node_tree = group
    tex = None
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = image
        tex.interpolation = "Linear"                         # the game filters its textures
        if painted:
            back = nt.nodes.new("ShaderNodeGroup"); back.node_tree = _linear_to_srgb_group(bpy)
            nt.links.new(tex.outputs["Color"], back.inputs[0]); nt.links.new(back.outputs[0], look.inputs["Texture"])
        else:
            image.colorspace_settings.name = "Non-Color"     # the stored numbers, as the game uses them
            image.alpha_mode = "CHANNEL_PACKED"              # the alpha is a mask of its own, not transparency
            nt.links.new(tex.outputs["Color"], look.inputs["Texture"])
        if shine:
            shine.colorspace_settings.name = "Non-Color"
            sh = nt.nodes.new("ShaderNodeTexImage"); sh.image = shine; sh.interpolation = "Linear"
            nt.links.new(sh.outputs["Color"], look.inputs["Shine"])
        elif alpha == "shine": nt.links.new(tex.outputs["Alpha"], look.inputs["Shine"])
        else: look.inputs["Shine"].default_value = 0.0
        if alpha == "cutout":                                # see-through where the alpha is low
            hole = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
            cut = nt.nodes.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = 0.5
            nt.links.new(tex.outputs["Alpha"], cut.inputs[0]); nt.links.new(cut.outputs[0], mix.inputs["Fac"])
            nt.links.new(hole.outputs[0], mix.inputs[1]); nt.links.new(look.outputs["Shader"], mix.inputs[2])
            nt.links.new(mix.outputs[0], out.inputs["Surface"])
            return tex
    else:
        look.inputs["Texture"].default_value = tuple(flat or (0.5, 0.5, 0.5)) + (1.0,)
        look.inputs["Shine"].default_value = 0.0
    nt.links.new(look.outputs["Shader"], out.inputs["Surface"])
    return tex

VERTEX_COLOR = "Col"

def apply_painted(bpy, mat, image, cutout=False, flat=(0.7, 0.7, 0.7)):
    """A building's material: the texture times the mesh's own vertex colours (its painted shading), as stored. The
    town's light by the time of day (Environment/EnvironmentParameter.bin, not decoded) is not applied: this is the
    building in plain white light. cutout: see-through where the texture's alpha is low (fences)."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    col = nt.nodes.new("ShaderNodeVertexColor"); col.layer_name = VERTEX_COLOR
    mul = nt.nodes.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"
    nt.links.new(col.outputs["Color"], mul.inputs[0])
    tex = None
    if image:
        image.colorspace_settings.name = "Non-Color"; image.alpha_mode = "CHANNEL_PACKED"
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = image; tex.interpolation = "Linear"
        nt.links.new(tex.outputs["Color"], mul.inputs[1])
    else:
        mul.inputs[1].default_value = tuple(flat)
    conv = nt.nodes.new("ShaderNodeGroup"); conv.node_tree = _srgb_to_linear_group(bpy)
    nt.links.new(mul.outputs["Vector"], conv.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(conv.outputs[0], em.inputs["Color"])
    if tex and cutout:
        hole = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
        cut = nt.nodes.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = 0.5
        nt.links.new(tex.outputs["Alpha"], cut.inputs[0]); nt.links.new(cut.outputs[0], mix.inputs["Fac"])
        nt.links.new(hole.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    else:
        nt.links.new(em.outputs[0], out.inputs["Surface"])
