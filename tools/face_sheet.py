"""One sheet for a villager's face textures: the 8 eye (e.0..e.7) and 6 mouth (m.0..m.5) expressions side by side,
4 to a row (eyes first, each kind starting a new row), each under a small label, with gutters between them.
compose() builds the sheet from the textures; split() cuts it back into them (only the texture areas are read, so
labels and gutters can be painted over freely). Rows are top first, (r, g, b, a). Pure Python.
"""
COLS, GUTTER, LABEL = 4, 4, 9
BG, LABEL_BG, INK = (40, 40, 40, 255), (24, 24, 24, 255), (235, 235, 235, 255)
SHORT = {"e": ["NORMAL", "HALF", "CLOSED", "ANGRY", "WORRIED", "HAPPY", "SURPRISE", "SQUEEZED"],  # 15 chars
         "m": ["CLOSED", "SMILE", "LAUGH", "FROWN", "UPSET", "SHOCKED"]}                             # fit a label

# 3x5 pixel font: each glyph is 5 rows of 3 bits
FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100110101010", "7": "111001010010010", "8": "010101010101010", "9": "010101011001110",
    " ": "000000000000000", "-": "000000111000000", ".": "000000000000010"}

def label(name):
    kind, _, n = name.partition(".")
    i = int(n) if n.isdigit() else 0
    words = SHORT.get(kind, [])
    return f"{'EYES' if kind == 'e' else 'MOUTH'} {i} {words[i] if i < len(words) else ''}".strip()

def layout(names, tw, th):
    """-> (sheet w, h, {name: (x, y) of its texture's top-left})."""
    pos, y = {}, GUTTER
    for kind in ("e", "m"):
        ks = sorted((n for n in names if n.startswith(kind + ".")), key=lambda n: int(n.split(".")[1]))
        for k, n in enumerate(ks):
            col, row = k % COLS, k // COLS
            pos[n] = (GUTTER + col * (tw + GUTTER), y + row * (LABEL + th + GUTTER) + LABEL)
        if ks: y += ((len(ks) + COLS - 1) // COLS) * (LABEL + th + GUTTER)
    return GUTTER + COLS * (tw + GUTTER), y, pos

def _text(img, x, y, s, w):
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for r in range(5):
            for c in range(3):
                if g[r * 3 + c] == "1" and 0 <= x + c < w: img[y + r][x + c] = INK
        x += 4

def compose(textures):
    """textures: name -> rows (all the same size) -> sheet rows."""
    names = list(textures)
    th, tw = len(textures[names[0]]), len(textures[names[0]][0])
    w, h, pos = layout(names, tw, th)
    img = [[BG] * w for _ in range(h)]
    for n, (x, y) in pos.items():
        for yy in range(y - LABEL, y - 1):
            for xx in range(x, x + tw): img[yy][xx] = LABEL_BG
        _text(img, x + 2, y - LABEL + 2, label(n), x + tw)
        for r in range(th):
            img[y + r][x:x + tw] = list(textures[n][r])
    return img

def split(sheet, names, tw, th):
    """sheet rows -> name -> rows (tw x th) for the names found on it."""
    w, h, pos = layout(names, tw, th)
    if len(sheet) < h or len(sheet[0]) < w: return {}
    return {n: [list(sheet[y + r][x:x + tw]) for r in range(th)] for n, (x, y) in pos.items()}
