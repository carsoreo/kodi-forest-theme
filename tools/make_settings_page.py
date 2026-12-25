"""Makes the window of the settings page (script.forest.settings) and its pictures. Run: python tools/make_settings_page.py; needs Pillow.
The page is one list of ROWS lines, each a button with what it says beside it; Python fills the first ones and the rest stay hidden. The
panel is the one of Fen Light's settings: its edges, corners, colours and letters."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; ADDON = ROOT / "script.forest.settings"
ROWS, HEIGHT, HEAD = 32, 80, 70          # a line, and the heading over the first one of a group
WIDTH, LEFT, TOP, TALL = 1200, 360, 115, 850
INNER = WIDTH - 40
P = "Window.Property(%s.%d)"


def label(left, width, text, visible="", align="left", colour="FFF3F1EA", font="font12", top=0, height=HEIGHT):
    return ('<control type="label"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><align>%s</align><aligny>center</aligny><font>%s</font><textcolor>%s</textcolor><label>%s</label>%s</control>'
            % (left, top, width, height, align, font, colour, text, "".join("<visible>%s</visible>" % v for v in ([visible] if visible else []))))


def row(n, headed):
    """headed: with the name of its group over it. Both kinds are there for every line, and one of them shows"""
    me, top = (200 if headed else 100) + n, HEAD if headed else 0
    there = lambda i: "!String.IsEmpty(%s)" % (P % ("label", i)); head = lambda i: "String.IsEmpty(%s)" % (P % ("head", i))
    way = lambda tag, i: "" if not 0 <= i < ROWS else "".join('<%s condition="%s + %s%s">%d</%s>' % (tag, there(i), mod, head(i), base + i, tag)
                                                              for mod, base in (("", 100), ("!", 200)))
    on = "Control.HasFocus(%d)" % me; value = P % ("value", n); swatch = "String.IsEmpty(%s)" % (P % ("color", n))
    out = '            <control type="group"><height>%d</height><visible>%s + %s%s</visible>' % (HEIGHT + top, there(n), "!" if headed else "", head(n))
    if headed:
        out += label(40, INNER - 80, "$INFO[%s]" % (P % ("head", n)), colour="FF9A9E9C",
                     height=HEAD) + '<control type="image"><left>40</left><top>58</top><width>%d</width><height>2</height><texture colordiffuse="FF3A3D3C">white.png</texture></control>' % (INNER - 80)
    out += ('<control type="button" id="%d"><top>%d</top><width>%d</width><height>%d</height><font>font12</font><textcolor>FFF3F1EA</textcolor><focusedcolor>FFF3F1EA</focusedcolor><align>left</align><aligny>center</aligny>'
            '<textoffsetx>40</textoffsetx><textwidth>440</textwidth><label>$INFO[%s]</label><texturefocus colordiffuse="$INFO[Window.Property(accent)]" border="39">pill.png</texturefocus><texturenofocus/>%s%s</control>'
            % (me, top, INNER, HEIGHT, P % ("label", n), way("onup", n - 1), way("ondown", n + 1)))
    width = INNER - 80 - 440          # a color has its disc behind its name, but not on the bar, which has that color itself
    out += label(480, width, "$INFO[%s]" % value, "%s + !%s" % (swatch, on), "right", top=top) + label(480, width - 50, "$INFO[%s]" % value,
            "!%s + !%s" % (swatch, on), "right", top=top)
    out += label(480, width, "$INFO[%s]" % (P % ("focus", n)), on, "right", top=top)
    return (out + '<control type="image"><left>%d</left><top>%d</top><width>32</width><height>32</height><texture colordiffuse="$INFO[%s]">circle.png</texture><visible>!%s + !%s</visible></control></control>\n'
            % (INNER - 72, top + 24, P % ("color", n), swatch, on))


def window():
    soft = ('<animation type="WindowOpen"><effect type="fade" start="0" end="100" time="200" tween="cubic" easing="out"/><effect type="slide" start="0,24" end="0,0" time="200" tween="cubic" easing="out"/></animation>'
            '<animation effect="fade" start="100" end="0" time="120" tween="cubic" easing="out">WindowClose</animation>')
    out = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- Made by tools/make_settings_page.py: change it there -->
<window>
    <controls>
        <control type="image"><width>1920</width><height>1080</height><texture colordiffuse="FF000000">white.png</texture><animation effect="fade" end="80" time="120">WindowOpen</animation><animation effect="fade" start="80" end="0" time="120" tween="cubic" easing="out">WindowClose</animation></control>
        <control type="group"><left>%d</left><top>%d</top>%s
        <control type="image"><width>%d</width><height>%d</height><texture colordiffuse="FF3A3D3C" border="30">box.png</texture></control>
        <control type="image"><left>2</left><top>2</top><width>%d</width><height>%d</height><texture colordiffuse="FF171918" border="30">box.png</texture></control>
        %s
        <control type="grouplist" id="50"><left>20</left><top>100</top><width>%d</width><height>%d</height><orientation>vertical</orientation><itemgap>0</itemgap><include condition="Skin.HasSetting(Forest.Less)">Forest_NoScroll</include><scrolltime tween="cubic" easing="out">150</scrolltime><pagecontrol>60</pagecontrol>
''' % (LEFT, TOP, soft, WIDTH, TALL, WIDTH - 4, TALL - 4, label(60, 800, "Forest", font="font_midi_bold", top=35, height=40), INNER, TALL - 130)
    out += "".join(row(n, headed) for n in range(ROWS) for headed in (False, True))
    out += '''        </control>
        <control type="scrollbar" id="60"><left>%d</left><top>110</top><width>6</width><height>%d</height><texturesliderbackground colordiffuse="FF232625" border="3">bar.png</texturesliderbackground><texturesliderbar colordiffuse="FF4A4D4B" border="3">bar.png</texturesliderbar><texturesliderbarfocus colordiffuse="FF4A4D4B" border="3">bar.png</texturesliderbarfocus><textureslidernib/><textureslidernibfocus/><showonepage>false</showonepage><orientation>vertical</orientation></control>
        </control>
    </controls>
</window>
''' % (WIDTH - 14, TALL - 150)
    return out


def pictures():
    from PIL import Image, ImageDraw, ImageFont
    def shape(w, h, r):
        im = Image.new("L", (w * 4, h * 4), 0)
        ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
        out = Image.new("RGBA", (w, h), (255, 255, 255, 0))
        out.putalpha(im.resize((w, h), Image.LANCZOS))
        return out
    def tree(size, ink):
        im = Image.new("L", (size * 4, size * 4), 0)
        font = ImageFont.truetype(str(ROOT / "browse-art/fa-solid.otf"), ink * 4)
        ImageDraw.Draw(im).text((size * 2, size * 2), "\uf1bb", fill=255, font=font, anchor="mm")
        out = Image.new("RGBA", (size, size), (255, 255, 255, 0)); out.putalpha(im.resize((size, size), Image.LANCZOS)); return out
    media, own = ADDON / "resources/skins/Default/media", ADDON / "resources/media"
    shape(64, 64, 32).save(media / "circle.png")
    shape(64, 64, 30).save(media / "box.png")
    shape(6, 12, 3).save(media / "bar.png")
    shape(160, 80, 40).save(media / "pill.png")
    Image.new("RGBA", (8, 8), (255, 255, 255, 255)).save(media / "white.png")
    tree(100, 84).save(own / "tree.png"); icon = Image.new("RGBA", (256, 256), "#187542"); icon.alpha_composite(tree(256, 150)); icon.convert("RGB").save(own / "icon.png")


if __name__ == "__main__":
    (ADDON / "resources/skins/Default/1080i/forest-page.xml").write_text(window(), "utf-8", newline="\n")
    if "--window" not in sys.argv: pictures()
