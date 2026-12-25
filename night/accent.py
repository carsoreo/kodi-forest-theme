#!/usr/bin/env python3
"""The one colour that is yours to choose, and every other accent colour made from it. In the theme folder on the device:

    accent.py blue           one of the presets, or a colour of your own: accent.py "#2A5FB0"
    accent.py show           what is set, and the colours that come of it
    accent.py list           the presets

From the computer: python install.py tv --accent blue. kodi-night.sh puts the colour in: on the TV at the next start of
Kodi, on the mobile device with the next install.

The choice is in forest.json: {"accent": "blue"}. On a Batocera box that is /userdata/system/forest.json, for every project of Forest
there; elsewhere, and in an older installation, the one in the theme folder (forest_settings.py). Without a choice, or with one that is no colour, everything is green.
Hue and strength come from the choice. How light each colour is does not: cream text has to be read on the area, and the
area has to be seen on the page and on dialogs. A choice outside that narrow band is moved into it.

The maths, the presets and the setting are those of forest/accent.py in batocera-forest; tests/accents.json is the same file in both.
Only the standard library: it runs at every start of Kodi, on devices without Pillow."""
import hashlib, json, math, os, re, shutil, struct, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.environ.get("FOREST_ROOT", "") + "/userdata/system/forest.json"         # the tests use a folder
OWN = HERE + "/forest.json"
CARD, CREAM = "#171918", "#F3F1EA"
DEFAULT = "#187542"
# every accent colour of the theme. area: focus fills, highlights, progress. ring: round the tile in focus, the bar on a
# show's poster. saver: words in the accent (the screensaver, the start-up's status). The rest: batocera-forest's own
ROLES = {"area": DEFAULT, "ring": "#2FA866", "pressed": "#125A33", "logo": "#34B86C", "saver": "#5FD39A", "glow": "#78E6AA", "light": "#D6FFE8", "flash": "#DEFFEC"}
PRESETS = {"forest": DEFAULT, "teal": "#0E7274", "blue": "#2C66B8", "violet": "#7653B7", "rose": "#A8436F", "red": "#B43F39", "amber": "#8F5E10", "slate": "#5C6B78"}


# ---- colours: sRGB, light as it adds up, and OKLCH (how light, how strong, which hue)

def channels(text): return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))
def whole(text): return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))
def hexa(rgb): return "#%02X%02X%02X" % tuple(round(255 * min(max(v, 0), 1)) for v in rgb)
def linear(v): return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
def gamma(v): return v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
def luminance(text): return sum(k * linear(v) for k, v in zip((.2126, .7152, .0722), channels(text)))


def contrast(a, b):
    """1 to 21, as WCAG counts it"""
    a, b = sorted((luminance(a), luminance(b)))
    return (b + .05) / (a + .05)


def oklch(rgb):
    r, g, b = map(linear, rgb)
    l, m, s = (math.copysign(abs(v) ** (1 / 3), v)
               for v in (.4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b,
                         .0883024619 * r + .2817188376 * g + .6299787005 * b))
    light, a, b = .2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s
    return light, math.hypot(a, b), math.atan2(b, a)


def straight(light, strong, hue):
    """linear red, green and blue; may lie outside 0 to 1"""
    a, b = strong * math.cos(hue), strong * math.sin(hue)
    l, m, s = (v ** 3 for v in (light + .3963377774 * a + .2158037573 * b, light - .1055613458 * a - .0638541728 * b, light - .0894841775 * a - 1.291485548 * b))
    return 4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s


def rgb(light, strong, hue):
    """a colour that a screen can show: as strong as asked, or as strong as there is"""
    light = min(max(light, 0), 1)
    fits = lambda c: all(-1e-4 <= v <= 1.0001 for v in straight(light, c, hue))
    if not fits(strong):
        low, high = 0.0, strong
        for _ in range(14):
            middle = (low + high) / 2
            low, high = (middle, high) if fits(middle) else (low, middle)
        strong = low
    return tuple(gamma(min(max(v, 0), 1)) for v in straight(light, strong, hue))


def as_light_as(target, strong, hue):
    """the colour of this hue with this luminance"""
    low, high = 0.0, 1.0
    for _ in range(16):
        middle = (low + high) / 2
        if luminance(hexa(rgb(middle, strong, hue))) < target: low = middle
        else: high = middle
    return hexa(rgb(high, strong, hue))


FLOOR, ROOF = 3.05, 4.6             # a little more than 3 and 4.5: colours are whole numbers
MOST = 1.3                          # how much stronger than the greens the ring and the rest may be: neon tires on a TV
LOWEST = FLOOR * (luminance(CARD) + .05) - .05          # a dialog is lighter than the page, so it is the one that counts
HIGHEST = (luminance(CREAM) + .05) / ROOF - .05


def palette(accent=DEFAULT):
    """from one colour to all of them: {role: "#RRGGBB"}"""
    accent = colour(accent) or DEFAULT
    if accent == DEFAULT: return dict(ROLES)
    _, strong, hue = oklch(channels(accent)); known = oklch(channels(DEFAULT))[1]
    if strong < .012: strong, hue = 0.0, 0.0           # a grey: its hue is an accident of rounding
    light = luminance(accent)
    out = {"area": accent if LOWEST <= light <= HIGHEST else as_light_as(min(max(light, LOWEST), HIGHEST), strong, hue)}
    for role, now in ROLES.items():
        if role != "area": out[role] = as_light_as(luminance(now), min(strong / known, MOST) * oklch(channels(now))[1], hue)
    return out


# ---- the setting

def colour(value):
    """"blue", "#2456A8", "2456a8" or "#25a" -> "#2456A8"; None when it is no colour"""
    if not isinstance(value, str) or len(value) > 40: return None
    value = value.strip().lower()
    if value in PRESETS: return PRESETS[value]
    digits = value[value.startswith("#"):]
    if len(digits) not in (3, 6) or not set(digits) <= set("0123456789abcdef"): return None
    return "#" + (digits if len(digits) == 6 else "".join(c * 2 for c in digits)).upper()


def name(found): return next((n for n, c in PRESETS.items() if c == found), found)


def load(path):
    """what a JSON file says, or None"""
    try:
        with open(path, encoding="utf-8") as f: return json.loads(f.read(65536))
    except (OSError, ValueError, RecursionError): return None


def source():
    """the file that holds the choice: the shared one if it has any, else the theme's own"""
    said = load(SHARED)
    return SHARED if os.path.exists(SHARED) and (not isinstance(said, dict) or "accent" in said) else OWN


def read():
    """(the colour, what is wrong with the setting or ""). Never fails: Kodi must not start half coloured for a comma"""
    path = source()
    if not os.path.exists(path): return DEFAULT, ""
    said = load(path)
    if not isinstance(said, dict): return DEFAULT, path + " cannot be read"
    if "accent" not in said: return DEFAULT, ""
    found = colour(said["accent"])
    return (found, "") if found else (DEFAULT, "%s: no colour: %.40r" % (path, said["accent"]))


def write(path, data):
    """whole, then moved over the old one: a power cut leaves the old file or the new one"""
    new = path + ".new"
    with open(new, "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(new, path)


# ---- which colours are in the skin's files now: accent-used.json in the theme folder, the newest first and the last twelve.
# The stop prompt, the Games button's cover and the screensaver read their colour from it, so all of the theme changes at once

def used(theme):
    """the palettes that were put in, or [] when it was never anything but green"""
    said = load(theme + "/accent-used.json")
    return [p for p in said if isinstance(p, dict) and all(isinstance(p.get(r), str) and re.match("#[0-9A-F]{6}$", p[r]) for r in ROLES)] if isinstance(said, list) else []


def note(theme, new):
    """before the first file changes, so that one cut short is put right by the next run. Nothing while all is green as ever"""
    old = used(theme)
    if (old or [ROLES])[0] != new: write(theme + "/accent-used.json", json.dumps(([new] + [p for p in old if p != new])[:12]).encode())


TEXT = re.compile(r"(?<![0-9A-Fa-f])([0-9A-Fa-f]{2})([0-9A-Fa-f]{6})(?![0-9A-Fa-f])")      # AARRGGBB, as Kodi writes colours


def swap(text, colours):
    return TEXT.sub(lambda m: m.group(1) + colours.get(m.group(2).upper(), m.group(2)), text) if colours else text


def green(text, old):
    """the text with the colours of earlier choices back to the theme's greens"""
    return swap(text, {p[r][1:]: ROLES[r][1:] for p in reversed(old) for r in ("saver", "ring", "area") if p[r] != ROLES[r]})


def tint(text, new):
    """the theme's greens in the colours of the choice"""
    return swap(text, {ROLES[r][1:]: new[r][1:] for r in ("area", "ring", "saver") if new[r] != ROLES[r]})


# ---- pictures: each has one accent colour, plain or mixed with the grey of its track. Always painted from the green ones

PICTURES = (("/player/ring-arc.png", None, "area"), ("/info/ring_", "#232625", "area"), ("/info/bar_", "#232625", "area"), ("/info/season_", "#2A2D2B", "ring"))


def pixels(data):
    """(width, height, the pixels as bytes of red, green, blue and alpha) of a PNG; ValueError for one of another kind"""
    if data[:8] != b"\x89PNG\r\n\x1a\n": raise ValueError("no PNG")
    at, packed, head = 8, b"", None
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8]); body = data[at + 8:at + 8 + size]; at += 12 + size
        if kind == b"IHDR": head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT": packed += body
    if not head or head[2:] != (8, 6, 0, 0, 0): raise ValueError("not 8 bit with alpha")
    width, height = head[:2]; row = width * 4
    try: flat = zlib.decompress(packed)
    except zlib.error as e: raise ValueError(e)
    if len(flat) != (row + 1) * height: raise ValueError("cut short")
    out, up = bytearray(), bytearray(row)
    for y in range(height):
        how = flat[y * (row + 1)]; line = bytearray(flat[y * (row + 1) + 1:(y + 1) * (row + 1)])
        if how == 1:
            for i in range(4, row): line[i] = (line[i] + line[i - 4]) & 255
        elif how == 2:
            for i in range(row): line[i] = (line[i] + up[i]) & 255
        elif how == 3:
            for i in range(row): line[i] = (line[i] + ((line[i - 4] if i > 3 else 0) + up[i]) // 2) & 255
        elif how == 4:
            for i in range(row):
                a, b, c = (line[i - 4], up[i], up[i - 4]) if i > 3 else (0, up[i], 0); p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif how: raise ValueError("unknown filter")
        out += line; up = line
    return width, height, bytes(out)


def png(width, height, flat):
    def part(kind, body): return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + flat[y * width * 4:(y + 1) * width * 4] for y in range(height))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b"")


def painted(data, track, old, new):
    """a picture with its accent colour old turned into new. Edge pixels keep their place between the track and the accent"""
    width, height, flat = pixels(data); known, out = {}, bytearray(flat)
    low, was, now = whole(track or old), whole(old), whole(new)
    for i in range(0, len(flat), 4):
        if not flat[i + 3]: continue
        pixel = flat[i:i + 3]
        if pixel not in known:
            t = 1 if track is None else min(max((pixel[1] - low[1]) / (was[1] - low[1]), 0), 1)
            known[pixel] = bytes(round(a + (b - a) * t) for a, b in zip(low, now)) if t else pixel
        out[i:i + 3] = known[pixel]
    return png(width, height, bytes(out))


def paint(source_dir, out, new):
    """the theme's pictures in the colour new, made once and kept in the folder out: {"/info/ring_50.png": file}. A picture that
    cannot be painted is left out, and stays green. made.json in it says of which green picture each was made (on_device.py)"""
    if new == ROLES: shutil.rmtree(out, ignore_errors=True); return {}
    old = load(out + "/made.json"); old = old if isinstance(old, dict) else {}; made = {}
    before = old.get("from") if old.get("accent") == new["area"] and isinstance(old.get("from"), dict) else {}
    if not before: shutil.rmtree(out, ignore_errors=True)          # another colour's: none of them may be taken for this one's
    for start, track, role in PICTURES:
        folder = os.path.dirname(start)
        for n in sorted(os.listdir(source_dir + folder)) if os.path.isdir(source_dir + folder) else []:
            rel = folder + "/" + n
            if not (rel.startswith(start) and n.endswith(".png")): continue
            with open(source_dir + rel, "rb") as f: data = f.read()
            of = hashlib.sha256(data).hexdigest()
            if (before.get(rel) or [""])[0] == of and os.path.exists(out + rel): made[rel] = before[rel]; continue
            try: picture = painted(data, track, ROLES[role], new[role])
            except ValueError: continue
            os.makedirs(out + folder, exist_ok=True); write(out + rel, picture); made[rel] = [of, hashlib.sha256(picture).hexdigest()]
    said = {"accent": new["area"], "from": made}
    if said != old and made: write(out + "/made.json", json.dumps(said, sort_keys=True).encode())
    return {rel: out + rel for rel in made}


# ---- the command

def main(argv):
    if argv == ["list"]:
        now = read()[0]
        for n, c in PRESETS.items(): print("%-8s %s%s" % (n, c, "  *" if c == now else ""))
        return 0
    if len(argv) > 1 or argv and argv[0].startswith("-"): print(__doc__); return 2
    if argv not in ([], ["show"]):
        chosen = colour(argv[0])
        if not chosen: print("no colour: %.40r. There are: %s, or your own, as \"#2A5FB0\"" % (argv[0], ", ".join(PRESETS)), file=sys.stderr); return 1
        try: import forest_settings         # beside this file: it knows where the one settings file of this device is
        except ImportError: said = load(OWN); write(OWN, (json.dumps({**(said if isinstance(said, dict) else {}), "accent": name(chosen)}) + "\n").encode())
        else: forest_settings.put("accent", name(chosen), os.path.dirname(OWN))
        print("saved %s; Kodi shows it from its next start (the mobile device: after the next install)" % name(chosen)); return 0
    found, wrong = read(); p = palette(found)
    print("%s, from %s" % (name(found), source() if os.path.exists(source()) else "the theme"), *("%-8s %s" % (r, p[r]) for r in ("area", "ring", "saver")), sep="\n")
    print("contrast: text on it %.1f, on a dialog %.1f" % (contrast(CREAM, p["area"]), contrast(p["area"], CARD)))
    if wrong: print(wrong + "; everything is green")
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
