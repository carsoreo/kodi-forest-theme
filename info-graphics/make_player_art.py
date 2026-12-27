"""The dark grounds behind words that stand on a film: osd-text.png under the info panel's title, facts and plot (the left two
thirds), osd-rows.png under the rows of bookmarks, chapters and cast (the whole width). White snow behind them leaves the
plot 4.5:1, and the film stays to be seen beside and over them. The player's strip, osd-back.png, is a plain gradient of ours from before this script.
Run: python make_player_art.py -> player-art/ (copied to kodi-theme/player/)."""
from pathlib import Path

from PIL import Image

PAGE, DARK = (15, 17, 16), 0.87     # Forest night's page; how much of it lies over the film at the darkest
W, H = 480, 270                     # a quarter of the screen: Kodi smooths what it stretches


def ease(v): v = min(max(v, 0), 1); return v * v * (3 - 2 * v)


def ground(name, top, full, right=None):
    """from nothing at `top` to dark at `full` (screen pixels, down); with `right`, back to nothing between those two (across)"""
    im = Image.new("RGBA", (W, H)); px = im.load(); bayer = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    for y in range(H):
        for x in range(W):
            v = ease((y * 4 - top) / (full - top)) * (1 - ease((x * 4 - right[0]) / (right[1] - right[0])) if right else 1)
            px[x, y] = PAGE + (int(255 * DARK * v + (bayer[y % 4][x % 4] + .5) / 16),)      # a pattern of one step, or the slope shows bands
    im.save(Path(__file__).resolve().parents[1] / "player-art" / name, optimize=True)


ground("osd-text.png", 0, 340, (1120, 1920))
ground("osd-rows.png", 40, 370)

# over the end of a plot that is cut (kodi-polish.sh, kodi-film-page.sh): white from nothing to 92 %, coloured by the skin. Fen Light's look has the same (fenlight/make_art.py)
line = Image.new("L", (364, 1)); line.putdata([round(255 * .92 * ease((x + .5) / 364)) for x in range(364)])
im = Image.new("RGBA", (364, 4), (255, 255, 255, 0)); im.putalpha(line.resize(im.size)); im.save(Path(__file__).resolve().parents[1] / "player-art/plot-fade.png", optimize=True)
