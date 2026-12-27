"""Recolour the Forest bloom theme graphics for the "Forest night" look: green-tinted darks become neutral near-black,
yellow progress marks and the rating ring become the accent green. Usage: recolor_art.py <kodi-theme dir> <out dir>"""
import os, sys
from PIL import Image
ACCENT = (0x18, 0x75, 0x42)
TRACK, INK, YELLOW, TILE = (42, 56, 51), (243, 241, 234), (250, 237, 143), (34, 46, 42)      # the colours make_info_graphics.py and make_art.py draw with
NIGHT_TRACK, NIGHT_GREY = (0x23, 0x26, 0x25), (0x9A, 0x9E, 0x9C)         # panel colour, secondary grey (kodi-night.sh)
src, out = sys.argv[1], sys.argv[2]
def fix(path, rel):
    im = Image.open(path); mode = im.mode; im = im.convert("RGBA"); px = im.load()
    lit = INK if "info/ring_" in rel else YELLOW if "info/bar_" in rel else None
    badge = "info/badge" in rel; tile = rel.startswith("browse/")
    for y in range(im.size[1]):
        for x in range(im.size[0]):
            r, g, b, a = px[x, y]
            if a == 0: continue
            if tile:       # a drawing on a plain panel (browse-art/make_art.py): the panel goes to this look's own, the drawing stays
                t = min(max((r - TILE[0]) / (INK[0] - TILE[0]), 0), 1); px[x, y] = tuple(round(n + (c - n) * t) for n, c in zip(NIGHT_TRACK, INK)) + (a,)
            elif lit:      # two flat colours and their smoothed edges: map the mix itself, so no edge pixel keeps an old colour
                t = min(max((r - TRACK[0]) / (lit[0] - TRACK[0]), 0), 1)
                px[x, y] = tuple(round(n + (c - n) * t) for n, c in zip(NIGHT_TRACK, ACCENT)) + (a,)
            elif badge: px[x, y] = NIGHT_GREY + (a,)                                              # sage outline
            elif r > 200 and g > 190 and b < 185 and r - b > 50: px[x, y] = ACCENT + (a,)        # yellow
            elif max(r, g, b) < 135 and g >= r and g >= b and g - min(r, b) >= 3:                 # green-tinted dark
                v = int((r + g + b) / 3 * (0.62 + 0.16 * min(max((g - 30) / 60, 0), 1))); px[x, y] = (v, v, v, a)
    dst = os.path.join(out, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
    (im.convert("RGB") if mode == "RGB" or rel.endswith(".jpg") else im).save(dst, quality=92)
n = 0
for sub in ("browse", "info", "empty", "player"):
    for f in sorted(os.listdir(os.path.join(src, sub))):
        if f.lower().endswith((".png", ".jpg")): fix(os.path.join(src, sub, f), sub + "/" + f); n += 1
# start-up loader: a ring track and a three-quarter arc that the skin spins
from PIL import ImageDraw
for name, colour, sweep in (("ring-track.png", (0x23, 0x26, 0x25), 360), ("ring-arc.png", ACCENT, 250)):
    big = Image.new("RGBA", (960, 960), (0, 0, 0, 0))
    ImageDraw.Draw(big).arc((40, 40, 920, 920), -90, -90 + sweep, fill=colour + (255,), width=64)
    os.makedirs(os.path.join(out, "player"), exist_ok=True)
    big.resize((240, 240), Image.LANCZOS).save(os.path.join(out, "player", name)); n += 1
Image.new("RGB", (1920, 1080), (0x0F, 0x11, 0x10)).save(os.path.join(out, "forest-bloom-flat.jpg"), quality=92); n += 1
print(n, "files")
