"""Browse tab tile art for Kodi (Forest bloom theme): Font Awesome 6 glyph on a green panel with an accent glow.
Run: python make_art.py  -> out/*.jpg (1280x720), copied to /userdata/system/kodi-theme/browse/ on the box."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
W, H = 1280, 720
INK = (243, 241, 234)                         # warm white, the focus colour
SAGE = (143, 163, 155)
# one quiet sage glow for the whole set: coral or yellow goes muddy on the green
TILES = {  # name: (Font Awesome 6 codepoint, accent)
    "movies": ("", SAGE), "tv": ("", SAGE), "anime": ("", SAGE),
    "discover": ("", SAGE), "search": ("", SAGE), "lists": ("", SAGE),
    "favorites": ("", SAGE), "people": ("", SAGE), "random": ("", SAGE),
    "tonight": ("\uf017", SAGE),       # By Runtime: a clock
    "year": ("\uf080", SAGE),          # Year in Review: a bar chart
    "surprise": ("\uf522", SAGE),      # Home's Surprise Me: dice
}


BOX = 300                                     # 96 px on a 410 px tile


def ink(char, size):
    """the glyph drawn at this font size, cut to the pixels it covers"""
    canvas = Image.new("L", (2 * size, 2 * size), 0)
    ImageDraw.Draw(canvas).text((size // 2, size // 2), char, font=ImageFont.truetype(str(HERE / "fa-solid.otf"), size), fill=255)
    return canvas.crop(canvas.getbbox())


def glyph(char):
    """the glyph at the largest size whose drawing fits in BOX x BOX"""
    size = int(300 * BOX / max(ink(char, 300).size)) + 2
    while max(ink(char, size).size) > BOX: size -= 1
    return ink(char, size)


def tile(char, accent):
    # panel: one step lighter than the page at the top-left, settling to the page colour
    bg = Image.new("RGB", (W, H))
    top, bottom = (42, 56, 51), (24, 33, 29)
    px = bg.load()
    for y in range(H):
        for x in range(0, W, 4):
            t = min(1, (x / W) * 0.35 + (y / H) * 0.65)
            c = tuple(round(a + (b - a) * t) for a, b in zip(top, bottom))
            for k in range(4):
                px[x + k, y] = c
    # soft accent glow behind the glyph
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse((W / 2 - 230, H / 2 - 230, W / 2 + 230, H / 2 + 230), fill=45)
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    bg = Image.composite(Image.new("RGB", (W, H), accent), bg, glow)
    # glyph, centred, in a box of BOX x BOX: the widest glyph and the tallest come out the same size on the tile
    drawing = glyph(char)
    layer = Image.new("L", (W, H), 0)
    layer.paste(drawing, ((W - drawing.width) // 2, (H - drawing.height) // 2))
    bg.paste(Image.new("RGB", (W, H), INK), (0, 0), layer)
    return bg


if __name__ == "__main__":
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    for name, (char, accent) in TILES.items():
        tile(char, accent).save(out / f"{name}.jpg", quality=88, optimize=True)
    print("made", len(TILES), "tiles in", out)
