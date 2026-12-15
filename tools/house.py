"""A villager's house from the outside, as the game puts it together (for the add-on's choices and its preview).

What the game reads from the villager's record (Npc/Normal/ConstPack.bin; ModuleOutdoor's house actor at code
offsets 0x2a08c and 0x34dd4, hobj::NpcHouse 0x535140, hobj::Door 0x530da8, hobj::Fence 0x5333ac):
  +0x1d low nibble   shape 0-5            Strc/hobj/npc_house/hobj_npchouse_<shape>/hobj_npchouse_<shape>.bcres
  +0x1e high nibble  wall 0-9             .../Textures/season00/wall_<shape>_<wall>.bcres (+ wall_mask_..., the lit windows)
  +0x1e low nibble   roof 0-9             .../Textures/season00/roof_<shape>_<roof>.bcres (season09: with snow)
  +8                 door 0-21            Strc/hobj/door/hobj_door/Textures/hobj_door_<door>_<a|b>.bcres on the model
                                          hobj_door_<a|b>.bcres: "a" for shapes 0, 1, 5, "b" for shapes 2, 3, 4
  +9                 fence 0-22           Strc/hobj/fence/hobj_fence_<fence>/hobj_fence_<fence>_n.bcres + Textures/season00
  +0x1f high nibble  0-5                  an effect by table 0x86597c (effects 0x1ed 0x1ea 0x1e9 0x1eb 0x1ec 0x1ee,
                                          started at a point of the house model): taken to be the chimney's smoke
All the models share the house's origin.
"""
import os
try:
    from . import cgfx_model as cm
except ImportError:
    import cgfx_model as cm

DOOR_MODEL = {0: "a", 1: "a", 5: "a", 2: "b", 3: "b", 4: "b"}
SMOKES = 6

def _count(folder, pattern):
    """how many of pattern.format(n) exist in a row from 0"""
    n = 0
    while os.path.isfile(os.path.join(folder, pattern.format(n))): n += 1
    return n

def limits(romfs):
    """-> {"shapes", "walls", "roofs", "doors", "fences", "smokes"}: how many of each the game has (0: files missing)"""
    h = os.path.join(romfs, "Strc", "hobj")
    shapes = _count(os.path.join(h, "npc_house"), "hobj_npchouse_{0:02d}/hobj_npchouse_{0:02d}.bcres")
    tex = os.path.join(h, "npc_house", "hobj_npchouse_00", "Textures", "season00")
    return dict(shapes=shapes, walls=_count(tex, "wall_0_{0:02d}.bcres"), roofs=_count(tex, "roof_0_{0:02d}.bcres"),
                doors=_count(os.path.join(h, "door", "hobj_door", "Textures"), "hobj_door_{0:02d}_a.bcres"),
                fences=_count(os.path.join(h, "fence"), "hobj_fence_{0:02d}/hobj_fence_{0:02d}_n.bcres"), smokes=SMOKES)

def _texture(path):
    """the file's first texture -> (w, h, rows), or None"""
    try:
        t = cm.textures(cm.R(open(path, "rb").read()))
    except OSError:
        return None
    return next(iter(t.values()), None)

def pieces(romfs, shape, wall, roof, door, fence):
    """-> [(name, [cgfx_model.Part], texture (w, h, rows) or None, alpha is "cutout" or None)] to draw, in the
    house's space. Raises OSError when the house model is missing."""
    h = os.path.join(romfs, "Strc", "hobj")
    hd = os.path.join(h, "npc_house", f"hobj_npchouse_{shape:02d}")
    model = cm.load(os.path.join(hd, f"hobj_npchouse_{shape:02d}.bcres"))
    tex = os.path.join(hd, "Textures", "season00")
    out = []
    for mat, name, file in (("m_wall", "wall", f"wall_{shape}_{wall:02d}.bcres"), ("m_roof", "roof", f"roof_{shape}_{roof:02d}.bcres")):
        out.append((name, [p for p in model["parts"] if p.material == mat], _texture(os.path.join(tex, file)), None))
    k = DOOR_MODEL.get(shape, "a")
    try:
        dm = cm.load(os.path.join(h, "door", "hobj_door", f"hobj_door_{k}.bcres"))
        out.append(("door", dm["parts"], _texture(os.path.join(h, "door", "hobj_door", "Textures", f"hobj_door_{door:02d}_{k}.bcres")), None))
    except OSError:
        pass
    try:
        fd = os.path.join(h, "fence", f"hobj_fence_{fence:02d}")
        fm = cm.load(os.path.join(fd, f"hobj_fence_{fence:02d}_n.bcres"))
        out.append(("fence", fm["parts"], _texture(os.path.join(fd, "Textures", "season00.bcres")), "cutout"))
    except OSError:
        pass
    return out
