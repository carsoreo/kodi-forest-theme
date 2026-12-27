"""Browse tab tile art for Kodi (Forest bloom theme): a Font Awesome 6 glyph on a plain panel, the same as the empty tiles (empty-art/).
Run: python make_art.py  -> out/*.jpg (1280x720), copied to /userdata/system/kodi-theme/browse/ on the box."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
W, H = 1280, 720
INK = (243, 241, 234)                         # warm white, the focus colour
PANEL = (34, 46, 42)                          # night/recolor_art.py knows it
TILES = {  # name: Font Awesome 6 codepoint
    "movies": "", "tv": "", "anime": "",
    "discover": "", "search": "", "lists": "",
    "favorites": "", "people": "", "random": "",
    "tonight": "\uf017",           # By Runtime: a clock
    "year": "\uf080",              # Year in Review: a bar chart
    "surprise": "\uf522",          # Home's Surprise Me: dice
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


def tile(char):
    bg = Image.new("RGB", (W, H), PANEL)
    # glyph, centred, in a box of BOX x BOX: the widest glyph and the tallest come out the same size on the tile
    drawing = glyph(char)
    layer = Image.new("L", (W, H), 0)
    layer.paste(drawing, ((W - drawing.width) // 2, (H - drawing.height) // 2))
    bg.paste(Image.new("RGB", (W, H), INK), (0, 0), layer)
    return bg


if __name__ == "__main__":
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    for name, char in TILES.items():
        tile(char).save(out / f"{name}.jpg", quality=88, optimize=True)
    print("made", len(TILES), "tiles in", out)
