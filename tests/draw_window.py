"""Draws a window of an add-on without Kodi, to look at a layout on the PC: what stands where, what is cut off, what covers what. It knows
the parts of Kodi's window language that fenlight/windows.py uses, and is no proof of what Kodi does. Needs Pillow.

    python tests/draw_window.py title|show|cast|reviews|card out.png [poster.jpg]    the Forest windows, with made-up contents
    draw(xml text, out, props, focus, lists, media)                                  any window"""
import re, sys, xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SIZES = {"font10": 21, "font12": 24, "font13": 28, "font_main_plot": 28, "font14": 33, "font60": 56}
GLYPHS = {"play": 0xF04B, "videoplay": 0xF008, "tags": 0xF02C, "images": 0xF302, "circle-info": 0xF05A, "masks-theater": 0xF630,
          "video-addons": 0xF03D, "sliders": 0xF1DE, "write": 0xF303,
          "building": 0xF1AD, "genre": 0xF630, "earth-americas": 0xF57D, "clock": 0xF017, "calendar": 0xF133, "list": 0xF03A, "forward-step": 0xF051,
          "user-pen": 0xF4FF, "signal": 0xF012, "heart": 0xF004}


class Window:
    def __init__(self, props, focus, lists, media):
        self.props, self.focus, self.lists, self.media, self.item, self.pages, self.known = props, focus, lists, media, None, {}, {}
        self.canvas = Image.new("RGBA", (1920, 1080), (0, 0, 0, 255))

    # ---- what the text and the conditions say
    def value(self, name):
        m = re.fullmatch(r"(Window\.Property|ListItem\.Property|Container\((\d+)\)\.ListItem\.Property|Control\.GetLabel)\(([^)]*)\)|Container\((\d+)\)\.NumItems|(.*)", name)
        kind, box, what, count, other = m.groups()
        if count: return str(len(self.lists.get(int(count), ())))
        if kind == "Window.Property": return str(self.props.get(what, ""))
        if kind == "ListItem.Property": return str((self.item or {}).get(what, ""))
        if box: return str((self.lists.get(int(box)) or [{}])[0].get(what, ""))
        return {"System.Time": "7:31 PM", "Player.TimeRemaining": "0:42", "Player.TimeRemaining()": "0:42"}.get(other or "", "")

    def text(self, said):
        def one(m):
            name, _, rest = m[1].partition(","); found = self.value(name); before, _, end = rest.partition(","); return before + found + end if found else ""
        return re.sub(r"\$INFO\[((?:[^\[\]]|\[[^\]]*\])*)\]", one, said or "")

    def true(self, said):
        said = said.strip()
        if not said or said == "true": return True
        if said == "false": return False
        for sign, how in (("|", any), ("+", all)):
            parts, deep, at = [], 0, 0
            for i, c in enumerate(said):
                deep += (c in "[(") - (c in "])")
                if c == sign and not deep: parts.append(said[at:i]); at = i + 1
            if parts: return how(self.true(p) for p in parts + [said[at:]])
        if said[0] == "!": return not self.true(said[1:])
        if said[0] == "[": return self.true(said[1:-1])
        name, inside = re.match(r"([\w.]+?)\((.*)\)$", said).groups() if said.endswith(")") else (said, "")
        if name == "Control.HasFocus": return int(inside) == self.focus
        if name.startswith("String.Is") or name.startswith("Integer."):
            left, _, right = inside.partition(","); left = self.value(left)
            if name == "String.IsEmpty": return not left
            if name == "String.IsEqual": return left.lower() == right.lower()
            left, right = (int(re.sub(r"\D", "", v) or 0) for v in (left, right)); return left > right if name == "Integer.IsGreater" else left == right
        m = re.fullmatch(r"Container\((\d+)\)\.HasNext", said)
        if m: return self.pages.get(int(m[1]), False)
        return False

    # ---- one control
    def tag(self, e, name, default=""): found = e.find(name); return default if found is None else (found.text or "").strip()
    def number(self, e, name, default=0):
        said = self.tag(e, name); return float(said) if re.fullmatch(r"-?[\d.]+", said) else default
    def shown(self, e): return all(self.true(v.text or "") for v in e.findall("visible"))
    def font(self, e, bold=False): return ImageFont.truetype(str(ROOT / ("fonts/ForestInter-%s.ttf" % ("Bold" if bold else "Regular"))), SIZES.get(self.tag(e, "font"), 28))

    def width(self, e, space):
        said = self.tag(e, "width")
        if said != "auto": return self.number(e, "width", space)
        text = self.text(self.tag(e, "label"))
        wide = self.font(e, "[B]" in text).getlength(re.sub(r"\[[^\]]*\]", "", text)) + 2 * self.number(e, "textoffsetx") * (e.get("type") == "button")
        limits = e.find("width").attrib; return min(max(wide, float(limits.get("min", 0))), float(limits.get("max", 9999)))

    def draw(self, e, x, y, wide, high, light=1.0):
        if e.tag != "control" or not self.shown(e): return
        kind = e.get("type")
        w, h = self.width(e, wide - self.number(e, "left")), self.number(e, "height", high - self.number(e, "top"))
        x += self.number(e, "left")
        y += self.number(e, "top")
        for a in e.iter("animation"):
            if a not in list(e) or (a.text or "") != "Conditional" or not self.true(a.get("condition", "true")): continue
            if a.get("effect") == "slide": dx, dy = map(float, a.get("end").split(",")); x += dx; y += dy
            if a.get("effect") == "fade": light *= float(a.get("end")) / 100
        behind = self.canvas
        if kind in ("grouplist", "list", "fixedlist", "panel"): self.canvas = Image.new("RGBA", behind.size, (0, 0, 0, 0))          # what goes over its edge is not seen
        if kind in ("group", "grouplist"):
            at = 0
            gap = self.number(e, "itemgap")
            down = self.tag(e, "orientation") == "vertical"
            mine = [c for c in e.findall("control") if self.shown(c)] if kind == "grouplist" else ()
            if kind == "group": [self.draw(c, x, y, w, h, light) for c in e.findall("control")]
            focused = next((n for n, c in enumerate(mine) if any(i.get("id") == str(self.focus) for i in c.iter("control"))), 0) if down else 0
            at = -sum(self.number(c, "height") + gap for c in mine[:focused])
            for c in mine:
                size = self.number(c, "height") if down else self.width(c, w); self.draw(c, x + (0 if down else at), y + (at if down else 0), w, h, light)
                at += size + gap + self.number(c, "top" if down else "left")
        elif kind == "image": self.image(e.find("texture"), e, x, y, w, h, light)
        elif kind == "label" or kind == "textbox": self.write(e, x, y, w, h, light, kind == "textbox" or self.tag(e, "wrapmultiline") == "true")
        elif kind == "button":
            on = e.get("id") == str(self.focus); self.image(e.find("texturefocus" if on else "texturenofocus"), e, x, y, w, h, light)
            self.write(e, x + self.number(e, "textoffsetx"), y, w - 2 * self.number(e, "textoffsetx"), h, light, False)
        elif kind in ("list", "fixedlist", "panel"):
            plain, special = e.find("itemlayout"), e.find("focusedlayout"); step = float(plain.get("width"))
            for n, item in enumerate(self.lists.get(int(e.get("id")), ())):
                if step * n > w: break
                self.item = item; [self.draw(c, x + step * n, y, step, float(plain.get("height")), light) for c in (special if n == 0 else plain).findall("control")]
            self.item = None
        if self.canvas is not behind:
            part = tuple(min(max(round(v), 0), most) for v, most in ((x, 1920), (y, 1080), (x + w, 1920), (y + h, 1080)))
            if part[2] > part[0] and part[3] > part[1]: behind.alpha_composite(self.canvas.crop(part), part[:2])
            self.canvas = behind

    def write(self, e, x, y, w, h, light, lines):
        text = self.text(self.tag(e, "label"))
        colour = self.tag(e, "disabledcolor" if self.tag(e, "enable") == "false" else "focusedcolor"
                          if e.get("type") == "button" and e.get("id") == str(self.focus) else "textcolor", "FFFFFFFF")
        if not text: return
        bold = text.startswith("[B]") and text.endswith("[/B]"); font = self.font(e, bold); high = 39 if self.tag(e, "font") == "font_main_plot" else round(font.size * 1.36)
        runs, weight, tone = [], False, colour
        for piece in re.split(r"(\[/?B\]|\[/?I\]|\[COLOR [^\]]*\]|\[/COLOR\])", text):
            if piece == "[B]": weight = True
            elif piece == "[/B]": weight = False
            elif piece.startswith("[COLOR"): tone = piece[7:-1]
            elif piece == "[/COLOR]": tone = colour
            elif piece and piece not in ("[I]", "[/I]"): runs.append((piece, tone, weight))
        rows = [[]]
        if lines:
            for piece, tone, weight in runs:
                for word in re.findall(r"\[CR\]|\n|[^\s\[]+\s?|\[|\s", piece.replace("[CR]", "\n")):
                    if word == "\n": rows.append([]); continue
                    if rows[-1] and sum(self.font(e, b).getlength(t) for t, _, b in rows[-1]) + self.font(e, weight).getlength(word.rstrip()) > w: rows.append([])
                    rows[-1].append((word, tone, weight))
            fit = max(int(h // high), 1); self.pages[int(e.get("id") or 0)] = len(rows) > fit
            if e.get("type") == "textbox": rows = rows[:fit]
        else: rows = [runs]
        y += max(h - high * len(rows), 0) / 2 if self.tag(e, "aligny") == "center" else 0
        for n, row in enumerate(rows):
            wide = sum(self.font(e, b).getlength(t) for t, _, b in row); at = x + {"center": (w - wide) / 2, "right": w - wide}.get(self.tag(e, "align"), 0)
            sheet = Image.new("RGBA", self.canvas.size); pen = ImageDraw.Draw(sheet)
            for t, tone, b in row: pen.text((at, y + n * high + high / 2), t, font=self.font(e, b), fill=self.shade(tone, light), anchor="lm"); at += self.font(e, b).getlength(t)
            cut = Image.new("L", self.canvas.size)
            ImageDraw.Draw(cut).rectangle((x - 1, 0, x + w + 2, 1080), fill=255)
            sheet.putalpha(ImageChops.multiply(sheet.getchannel("A"), cut))
            self.canvas.alpha_composite(sheet)

    def shade(self, said, light=1.0):
        said = self.text(said) or "FFFFFFFF"
        if re.fullmatch(r"[0-9A-Fa-f]{8}", said): return tuple(int(said[i:i + 2], 16) for i in (2, 4, 6)) + (round(int(said[:2], 16) * light),)
        try: return ImageColor.getrgb(said) + (round(255 * light),)
        except ValueError: return 255, 255, 255, 255

    def image(self, texture, e, x, y, w, h, light):
        name = self.text(self.props.get("#%s" % e.get("id"), "") or (texture.text if texture is not None else "") or "")
        if not name or w <= 0 or h <= 0: return
        look = texture.attrib if texture is not None else {}; w, h = max(round(w), 1), max(round(h), 1)
        icon = re.search(r"extras/icons/([\w-]*)\.png$", name)
        if icon or name.endswith("ratings/tmdb.png"):
            glyph = GLYPHS.get(icon[1] if icon else "", 0xF128); art = Image.new("RGBA", (w, h), (255, 255, 255, 0)); mask = Image.new("L", (w, h))
            ImageDraw.Draw(mask).text((w / 2, h / 2), chr(glyph), font=ImageFont.truetype(str(ROOT / "browse-art/fa-solid.otf"), round(h * .5)), fill=255, anchor="mm")
            art.putalpha(mask)
        else:
            path = next((p for p in (m / name for m in self.media) if p.is_file()), Path(name))
            if not path.is_file(): return
            art = Image.open(path).convert("RGBA"); keep = self.tag(e, "aspectratio"); edge = int(look.get("border", 0) or 0)
            if keep == "keep":
                size = min(w / art.width, h / art.height); art = art.resize((max(round(art.width * size), 1), max(round(art.height * size), 1)), Image.LANCZOS)
                a = e.find("aspectratio").attrib
                x += {"left": 0, "right": w - art.width}.get(a.get("align"), (w - art.width) / 2)
                y += {"top": 0, "bottom": h - art.height}.get(a.get("aligny"), (h - art.height) / 2)
            elif keep == "scale":
                size = max(w / art.width, h / art.height)
                art = art.resize((round(art.width * size), round(art.height * size)), Image.LANCZOS)
                a, b = (art.width - w) // 2, (art.height - h) // 2
                art = art.crop((a, b, a + w, b + h))
            elif edge:
                W, H = art.size; out = Image.new("RGBA", (w, h)); cols, rows = ((0, edge, W - edge, W), (0, edge, w - edge, w)), ((0, edge, H - edge, H), (0, edge, h - edge, h))
                for i in range(3):
                    for j in range(3):
                        a, b = cols[0][i], cols[0][i + 1]; c, d = rows[0][j], rows[0][j + 1]; tw, th = cols[1][i + 1] - cols[1][i], rows[1][j + 1] - rows[1][j]
                        if tw > 0 and th > 0:
                            out.paste(art.crop((a if b > a else a - 1, c if d > c else c - 1, max(b, a + 1) if b > a else a,
                                                max(d, c + 1) if d > c else c)).resize((tw, th)), (cols[1][i], rows[1][j]))
                art = out
            else: art = art.resize((w, h), Image.LANCZOS)
        if look.get("diffuse"):
            mask = next((m / look["diffuse"] for m in self.media if (m / look["diffuse"]).is_file()), None)
            if mask: art.putalpha(ImageChops.multiply(art.getchannel("A"), Image.open(mask).convert("RGBA").getchannel("A").resize(art.size)))
        r, g, b, a = self.shade(look.get("colordiffuse") or self.tag(e, "colordiffuse") or "FFFFFFFF", light)
        art = Image.merge("RGBA", [c.point(lambda v, k=k: v * k // 255) for c, k in zip(art.split(), (r, g, b, a))])
        self.canvas.alpha_composite(art, (max(round(x), 0), max(round(y), 0))) if x < 1920 and y < 1080 else None


def draw(xml, out, props, focus, lists, media):
    root = ET.fromstring(xml.encode("utf-8")); screen = Window(props, focus, lists, [Path(m) for m in media])
    for _ in range(2):          # the first time round finds out which texts run on
        screen.canvas = Image.new("RGBA", (1920, 1080), tuple(props.get("#behind", (0, 0, 0, 255))))
        for e in root.find("controls"): screen.draw(e, 0, 0, 1920, 1080)
    screen.canvas.convert("RGB").save(out)


def main(what, out, poster=None):
    import shutil, tempfile
    sys.path.insert(0, str(ROOT / "fenlight")); import windows
    media = Path(tempfile.mkdtemp()); shutil.copytree(ROOT / "fenlight/art", media / "forest_look")
    film = {"title": "The Long Way", "media_type": "movie", "plot_enabled": "true", "clearlogo": "false", "forest.rating": "7.3",
            "forest.percent": "35", "forest.bar": "35", "forest.progress": "35% watched", "forest.ends": "Ends 7:45 PM",
            "forest.plot": "A girl finds a young dragon with a broken wing, and the two grow close. One day the dragon is taken away from her, and she sets out to find it, over mountains and through a city at the edge of the snow, longer than she had thought possible. In the end she sees what the way has made of her, and of the friend she was looking for.",
            "forest.fact1": "2010", "forest.fact2": "PG", "forest.fact3": "14m", "#200": poster or ""}
    for n, (label, icon) in enumerate((("Playback", "play"), ("Trailer", "videoplay"), ("Keywords", "tags"), ("Images", "images"),
                                       ("Extra Info", "circle-info"), ("Genres", "masks-theater"), ("Director", "video-addons"), ("Options", "sliders")), 10):
        film["button%d.label" % n], film["forest.button%d" % n] = label, icon
    for n, d in enumerate((("Director", "Ada Example", "video-addons"), ("Writer", "Ben Example / Cleo Example", "write"),
                           ("Studio", "Example Pictures", "building"), ("Genre", "Animation / Fantasy", "genre"), ("Country", "Netherlands", "earth-americas")), 1):
        film.update({"forest.detail%d.%s" % (n, k): v for k, v in zip(("label", "value", "icon"), d)})
    show = dict(film, **{"forest.percent": "", "forest.next": "Next Episode: S1 E4  ·  Last Aired: S2 E8",
                         "forest.plot": "Two sisters keep a lighthouse.", "button10.label": "Browse", "forest.button10": "list"})
    lists = {2050: [{"name": "Person Number %d" % n, "role": "Role %d" % n, "thumbnail": poster or ""} for n in range(9)],
             2051: [{"name": "Film", "release_date": "2012", "vote_average": "6.9", "thumbnail": poster or ""}] * 9,
             2054: [{"text": "[B]8/10[/B][CR]" + "A review that goes on for a while and says many things. " * 14}] * 4,
             2058: [{"name": "Violence & Gore", "ranking": "MILD (x04)"}] * 5}
    card = {"mode": "next_episode", "episode_label": "Two Sisters  ·  S1 E5  ·  The Lamp", "thumb": poster or "",
            "episode_status.label": "Season Finale", "#behind": (70, 90, 110, 255)}
    xml, props, focus = {"title": (windows.page, film, 10), "show": (windows.page, show, 11), "cast": (windows.page, film, 2050),
                         "reviews": (windows.page, film, 2054), "plot": (windows.page, film, 50), "card": (windows.card, card, 11)}[what]
    draw(xml().replace("%THEME%", str(ROOT / "none")).replace(str(ROOT / "none") + "/info", str(ROOT / "info-graphics/out")), out, props, focus, lists, [media])


if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit(__doc__)
    main(*sys.argv[1:4])
