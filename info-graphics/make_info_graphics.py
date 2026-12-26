"""Graphics for the Fen Light info screen (Forest bloom theme): rating rings, watch-progress bars, age-rating badge;
the numbers on the posters of Home's Top 10 This Week, the strip on those of Finish the Series, the bar on a show's; and the tile at the end of a row.
Kodi has no circular progress control, so each 5% step is its own image; the skin picks one by name.
Run: python make_info_graphics.py -> out/ (copied to /userdata/system/kodi-theme/info/ on the box)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).with_name("out")
TRACK = (42, 56, 51, 255)       # panel green #2A3833
INK = (243, 241, 234, 255)      # warm white
YELLOW = (250, 237, 143, 255)   # progress accent
SAGE = (143, 163, 155, 255)
SS = 4                          # supersampling for smooth edges


def ring(pct, size=220, stroke=16):
    s = size * SS
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = stroke * SS
    box = (w / 2, w / 2, s - w / 2, s - w / 2)
    d.ellipse(box, outline=TRACK, width=w)
    if pct and pct < 100:
        start, end = -90, -90 + 360 * pct / 100
        d.arc(box, start, end, fill=INK, width=w)
        # round caps
        import math
        r = s / 2 - w  # PIL strokes inward from the box edge, so the stroke centre sits w/2 inside it
        for a in (start, end):
            cx, cy = s / 2 + r * math.cos(math.radians(a)), s / 2 + r * math.sin(math.radians(a))
            d.ellipse((cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2), fill=INK)
    elif pct == 100:
        d.ellipse(box, outline=INK, width=w)
    return im.resize((size, size), Image.LANCZOS)


def bar(pct, width=600, height=16):
    w, h = width * SS, height * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=TRACK)
    if pct:
        fill = max(h, round(w * pct / 100))
        d.rounded_rectangle((0, 0, fill - 1, h - 1), radius=h // 2, fill=YELLOW)
    return im.resize((width, height), Image.LANCZOS)


def badge(width=120, height=48, stroke=3):
    w, h = width * SS, height * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((stroke * SS // 2, stroke * SS // 2, w - stroke * SS // 2 - 1, h - stroke * SS // 2 - 1),
                                         radius=10 * SS, outline=SAGE, width=stroke * SS)
    return im.resize((width, height), Image.LANCZOS)


def rank(n, width=58, height=64):
    """a poster's place in its top left corner, twice the size it is shown at (kodi-polish.sh)"""
    if n > 9: width += 18
    s = 2 * SS
    im = Image.new("RGBA", (width * s, height * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, width * s - 1, height * s - 1), radius=16 * s, fill=(23, 25, 24, 242), corners=(True, False, True, False))
    font = ImageFont.truetype(str(Path(__file__).parent.parent / "fonts/ForestInter-Bold.ttf"), 44 * s)
    l, t, r, b = d.textbbox((0, 0), str(n), font=font)
    d.text(((width * s - l - r) / 2, (height * s - t - b) / 2), str(n), font=font, fill=INK)
    return im.resize((width * 2, height * 2), Image.LANCZOS)


def series(width=217, height=44):
    """the strip across the top of a poster that Finish the Series writes on, twice the size it is shown at (kodi-polish.sh)"""
    s = 2 * SS
    im = Image.new("RGBA", (width * s, height * s), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, width * s - 1, height * s - 1), radius=16 * s, fill=(23, 25, 24, 242), corners=(True, True, False, False))
    return im.resize((width * 2, height * 2), Image.LANCZOS)


def season(pct, width=108, height=6):
    """the bar at the foot of a show's poster: how much of what aired is watched, twice the size it is shown at (kodi-polish.sh)"""
    s = 2 * SS
    im = Image.new("RGBA", (width * s, height * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for part, colour in ((100, (42, 45, 43, 255)), (pct, (47, 168, 102, 255))):
        d.rounded_rectangle((0, 0, max(height * s, round(width * s * part / 100)) - 1, height * s - 1), radius=height * s // 2, fill=colour)
    return im.resize((width * 2, height * 2), Image.LANCZOS)


def more(size=320):
    """the tile at the end of a row that opens all of it: an arrow, in the middle of nothing (the tile has the ground). As big and as heavy as the icons of tiles without a
    picture are, and a step quieter than they"""
    s = size * SS; n = s / 238; im = Image.new("L", (s, s)); d = ImageDraw.Draw(im); at = lambda x, y: ((x + 69) * n, (y + 69) * n)
    wide = 9 * n
    for line in ((at(8, 50), at(90, 50)), (at(58, 18), at(90, 50)), (at(58, 82), at(90, 50))):
        d.line(line, fill=179, width=round(wide))
        for x, y in line: d.ellipse((x - wide / 2, y - wide / 2, x + wide / 2, y + wide / 2), fill=179)
    out = Image.new("RGBA", (size, size), "white"); out.putalpha(im.resize((size, size), Image.LANCZOS)); return out


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for p in range(0, 101, 5):
        ring(p).save(OUT / f"ring_{p}.png", optimize=True)
        bar(p).save(OUT / f"bar_{p}.png", optimize=True)
    for n in range(1, 11): rank(n).save(OUT / f"rank_{n}.png", optimize=True)
    for p in range(1, 100): season(p).save(OUT / f"season_{p}.png", optimize=True)
    series().save(OUT / "series.png", optimize=True)
    badge().save(OUT / "badge.png", optimize=True)
    more().save(OUT / "more.png", optimize=True)
    print("made", len(list(OUT.glob("*.png"))), "images in", OUT)
