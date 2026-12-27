"""Draws the pictures of the Forest look for Fen Light's windows: masks, a pill, a panel, a ring, a dot; all white, the windows give them
their colour. Run: python make_art.py -> art/ (look.py copies them into the add-on). Needs Pillow."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).with_name("art"); SS = 8


def shape(width, height, radius, stroke=0):
    """a white shape with round corners; with stroke only its outline"""
    alpha = Image.new("L", (width * SS, height * SS)); draw = ImageDraw.Draw(alpha); edge = (0, 0, width * SS - 1, height * SS - 1)
    if stroke: draw.rounded_rectangle(edge, radius * SS, outline=255, width=stroke * SS)
    else: draw.rounded_rectangle(edge, radius * SS, fill=255)
    image = Image.new("RGBA", (width, height), (255, 255, 255, 0)); image.putalpha(alpha.resize((width, height), Image.LANCZOS)); return image


def fade(width, height):
    """white from nothing at the left to 92 % at the right, along a smooth curve: over the end of a text that is cut"""
    line = Image.new("L", (width, 1)); line.putdata([round(255 * 0.92 * t * t * (3 - 2 * t)) for t in ((x + 0.5) / width for x in range(width))])
    image = Image.new("RGBA", (width, height), (255, 255, 255, 0)); image.putalpha(line.resize((width, height))); return image


PICTURES = {"white": (8, 8, 0), "dot": (60, 60, 30), "panel": (64, 64, 18), "pill": (80, 80, 40), "ring": (64, 64, 21, 6),
            "poster": (212, 318, 18), "still": (370, 208, 18), "cover": (560, 840, 24)}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, size in PICTURES.items(): shape(*size).save(OUT / (name + ".png"), optimize=True)
    fade(364, 4).save(OUT / "fade.png", optimize=True)
