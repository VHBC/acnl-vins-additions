"""Draw the QR button's icon in the book's style (tools/make_book_icon.py): a small QR code, dark magenta on a white to pale pink
plate, 64x64 with the code about 37x37 in the middle. Writes custom_button/vins_qr.png."""
from PIL import Image, ImageDraw
ROOT = r"C:/Projects/acnl-outdoor-furniture"
SS = 8                                   # supersampling
INK = (128, 24, 80)                      # the book's outline
TOP, BOTTOM = (255, 255, 255), (255, 214, 236)
GRID = 11                                # modules across: big enough for the three corner squares and some data
CELL = 3                                 # pixels per module
DATA = ["...........",                   # the data modules: # = dark, over the corner squares' free cells
        "...........",
        ".....#.#...",
        ".....##....",
        "...........",
        "##.#.##.#.#",
        "...........",
        ".....#.##.#",
        ".....##.#..",
        ".....#..#.#",
        ".....##.##."]

def render():
    size = 64 * SS
    span = GRID * CELL
    left = (64 - span) // 2
    plate = Image.new("L", (size, size), 0)
    ImageDraw.Draw(plate).rounded_rectangle(
        [(left - 4) * SS, (left - 4) * SS, (left + span + 4) * SS - 1, (left + span + 4) * SS - 1], radius=4 * SS, fill=255)
    grad = Image.new("RGB", (size, size))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        t = min(1.0, max(0.0, (y / SS - left) / span))
        gd.line([(0, y), (size, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM)))
    edge = Image.new("L", (size, size), 0)
    ImageDraw.Draw(edge).rounded_rectangle(
        [(left - 4) * SS, (left - 4) * SS, (left + span + 4) * SS - 1, (left + span + 4) * SS - 1], radius=4 * SS,
        outline=255, width=int(2.0 * SS))
    ink = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(ink)
    cell = lambda x, y, w=1, h=1, on=255: d.rectangle(
        [(left + x * CELL) * SS, (left + y * CELL) * SS, (left + (x + w) * CELL) * SS - 1, (left + (y + h) * CELL) * SS - 1], fill=on)
    for x, y in ((0, 0), (7, 0), (0, 7)):    # corner squares: a 4 x 4 ring (a centre would read as mud at this size)
        cell(x, y, 4, 4)
        cell(x + 1, y + 1, 2, 2, 0)
    for y, row in enumerate(DATA):
        for x, c in enumerate(row):
            if c == "#": cell(x, y)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(grad, (0, 0), plate)
    solid = Image.new("RGBA", (size, size), INK + (255,))
    img.paste(solid, (0, 0), edge)
    img.paste(solid, (0, 0), ink)
    return img.resize((64, 64), Image.LANCZOS)

if __name__ == "__main__":
    img = render()
    img.save(f"{ROOT}/custom_button/vins_qr.png")
    # the whole button, as the layout draws it, on the screen's pink
    scene = Image.new("RGBA", (160, 160), (255, 109, 165, 255))
    d = ImageDraw.Draw(scene)
    for r, c in ((108, (236, 64, 150)), (88, (255, 226, 242))):
        d.ellipse([80 - r // 2, 80 - r // 2, 80 + r // 2, 80 + r // 2], fill=c)
    big = img.resize((128, 128), Image.NEAREST)
    scene.alpha_composite(big, (16, 16))
    scene.save(f"{ROOT}/custom_button/vins_qr_preview.png")
    print("wrote custom_button/vins_qr.png")
