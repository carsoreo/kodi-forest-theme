"""Cheap guards for the look and motion of the theme (2026-11 UI review): well-formed XML, an animation budget for
everything the theme adds, contrast of the Forest night palette (read from night/kodi-night.sh, so a colour change is
checked by itself), no old-palette colours in Forest night output, and the art the scripts point at.
Standard library only; run from the repo root:  python -m unittest discover -s tests -v"""
import apart        # first: the settings of this machine stay out of it
import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import forest_settings
SKIP_DIRS = {".git", "upstream", "__pycache__", "node_modules"}


def tracked(*suffixes):
    """Repo files with one of the suffixes, without third-party reference copies and local build output."""
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (Path(base).name == "night" and d.startswith("art-"))]
        for name in files:
            if name.endswith(suffixes):
                yield Path(base, name)


def rel(path):
    return path.relative_to(ROOT).as_posix()


# ---------------------------------------------------------------- XML

class WellFormedXml(unittest.TestCase):
    def test_every_xml_file_parses(self):
        files = list(tracked(".xml"))
        self.assertGreater(len(files), 5)
        for f in files:
            with self.subTest(rel(f)):
                ET.parse(f)


FOCUSABLE = {"button", "togglebutton", "radiobutton", "edit", "list", "panel", "fixedlist", "wraplist", "slider", "sliderex",
             "spincontrol", "spincontrolex", "scrollbar", "mover", "resize", "epggrid", "gamecontroller"}


class WindowFocus(unittest.TestCase):
    """Kodi logs "Control N ... has been asked to focus, but it can't" at every window load when <defaultcontrol>
    names something that cannot take focus (the screensaver named its slideshow image)."""

    def test_defaultcontrol_is_absent_or_focusable(self):
        windows = [f for f in tracked(".xml") if ET.parse(f).getroot().tag == "window"]
        self.assertTrue(windows)
        for f in windows:
            root = ET.parse(f).getroot()
            default = root.find("defaultcontrol")
            if default is None:
                continue
            with self.subTest(rel(f)):
                target = [c for c in root.iter("control") if c.get("id") == (default.text or "").strip()]
                self.assertTrue(target, "defaultcontrol %r is not a control in this window" % default.text)
                kinds = {c.get("type") for c in target[0].iter("control")}      # a group counts through its children
                self.assertTrue(kinds & FOCUSABLE, "defaultcontrol %s is a %s, which cannot take focus"
                                % (default.text, target[0].get("type")))


# ---------------------------------------------------------------- motion

ANIMATION = re.compile(r"<animation\b([^>]*)>([^<]*)</animation>")
# files whose animations are the theme's own; deck/kodi-deck-skin/Includes_*.xml are snapshots of the skin and keep its stock ones
# (Fen Light's windows are checked in test_fen_light.py)
THEME_XML = ("screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml",
             "stop-prompt/resources/skins/Default/1080i/stop_prompt.xml")
UI_MAX_MS = 300          # an occasional pop-up (card, dialog) may take this long
FOCUS_MAX_MS = 200       # anything a D-pad focus move sets off: instant, or close to it
# (file, effect, time) of the animations allowed past a limit, each with its reason
SLOW_OK = {
    # Home's ratings: 0.3 s until TMDb Helper has the new title's (they are hidden meanwhile), then a fade of 0.15
    ("kodi-polish.sh", "fade", 450), ("deck/kodi-deck-skin/deck-kodi-polish.sh", "fade", 450),
    # ambient, not UI: the screensaver overlay fades out, moves while hidden, fades in, once every five minutes
    ("screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml", "fade", 1200),
    # and its photos: one comes over the last in 3 s, and settles into its place meanwhile
    ("screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml", "fade", 3000),
    ("screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml", "zoom", 4000),
    # leaving Browse, the info panel waits 200 ms for TMDb Helper's title (without it the old one flashed), then 150 ms
    ("kodi-polish.sh", "fade", 350), ("deck/kodi-deck-skin/deck-kodi-polish.sh", "fade", 350),
    # against burn-in, once every minute or two: on the player's screen for music all of it moves by some px, and it gets darker
    *((f, *what) for f in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh") for what in (("slide", 4000), ("fade", 2000))),
}
FOCUS_SLOW_OK = set()    # e.g. ("forest-bloom-kodi.sh", "slide", 400) if the Browse description is made to travel with its title


def theme_animations():
    """(file, attributes, type) of every <animation> in the patch scripts' snippets and in the theme's own window files."""
    sources = [f for f in tracked(".sh")] + [ROOT / p for p in THEME_XML]
    for f in sources:
        text = f.read_text(encoding="utf-8").replace('\\"', '"')
        for attrs, kind in ANIMATION.findall(text):
            yield rel(f), dict(re.findall(r'([\w-]+)="([^"]*)"', attrs)), kind.strip()


class AnimationBudget(unittest.TestCase):
    def setUp(self):
        self.anims = list(theme_animations())

    def test_the_known_animations_are_found(self):
        effects = {(f, a.get("effect")) for f, a, _ in self.anims}
        for expected in ((THEME_XML[0], "fade"), ("night/kodi-night.sh", "rotate"),
                         ("deck/kodi-deck-skin/deck-kodi-tabs-six.sh", "zoom"), ("forest-bloom-kodi.sh", "slide")):
            self.assertIn(expected, effects)

    def test_no_ease_in(self):
        # ease-in starts slowly, at the very moment the viewer is watching for a response
        for f, a, _ in self.anims:
            with self.subTest(f, **a):
                self.assertNotEqual(a.get("easing"), "in")

    def test_nothing_grows_out_of_nothing(self):
        for f, a, _ in self.anims:
            if a.get("effect") != "zoom":
                continue
            with self.subTest(f, **a):
                for end in ("start", "end"):
                    sizes = [float(v) for v in a.get(end, "100").split(",")[:2]]
                    self.assertGreaterEqual(min(sizes), 50, "zoom %s=%s: scale from (or to) almost nothing" % (end, a.get(end)))
                self.assertIn("center", a, "a zoom without center= grows from the screen's top-left corner")

    def test_movement_names_its_curve(self):
        # Kodi's default is linear: right for a spinner, lifeless for anything that travels
        for f, a, _ in self.anims:
            if a.get("effect") not in ("slide", "zoom") or int(a.get("time", 0)) == 0:
                continue
            with self.subTest(f, **a):
                self.assertIn("tween", a)
                self.assertIn(a.get("easing"), ("out", "inout"))

    def test_durations(self):
        for f, a, kind in self.anims:
            ms = int(a.get("time", 0)) + int(a.get("delay", 0))
            with self.subTest(f, **a):
                if a.get("loop") == "true":      # a spinner: constant speed, about a turn a second
                    self.assertIn(a.get("tween", "linear"), ("linear",))
                    self.assertTrue(600 <= ms <= 1500, "spinner takes %d ms a turn" % ms)
                elif kind in ("Focus", "Unfocus") or "HasFocus" in a.get("condition", ""):
                    self.assertTrue(ms <= FOCUS_MAX_MS or (f, a.get("effect"), ms) in FOCUS_SLOW_OK,
                                    "%d ms on a focus move (limit %d)" % (ms, FOCUS_MAX_MS))
                else:
                    self.assertTrue(ms <= UI_MAX_MS or (f, a.get("effect"), ms) in SLOW_OK,
                                    "%d ms (limit %d); add it to SLOW_OK with the reason if it is meant" % (ms, UI_MAX_MS))

    def test_the_screensaver_fades_in_and_ends_at_once(self):
        window = ET.parse(ROOT / THEME_XML[0]).getroot().findall("animation")
        # reversible: a key while it opens would play it backwards
        self.assertEqual([(a.text, a.get("time"), a.get("reversible")) for a in window], [("WindowOpen", "300", "false")])

    def test_screensaver_overlay_moves_only_while_hidden(self):
        overlay = next(c for c in ET.parse(ROOT / THEME_XML[0]).getroot().iter("control") if c.get("id") == "100")
        fade = [int(a.get("time")) for a in overlay.findall("animation") if a.text == "VisibleChange"]
        code = (ROOT / "screensaver.forestbloom/default.py").read_text(encoding="utf-8")
        wait = re.search(r"def drift\(.*?waitForAbort\(([\d.]+)\)", code, re.S)
        self.assertTrue(fade and wait)
        self.assertLess(max(fade), float(wait.group(1)) * 1000, "the overlay would jump while it is still fading out")


    def test_a_photo_settles_and_then_stands_still(self):
        code = (ROOT / "screensaver.forestbloom/default.py").read_text(encoding="utf-8")
        shown = forest_settings.ALL["photo_seconds"][0]
        ways = int(re.search(r"WAYS = (\d+)", code).group(1))
        for number, side in ((1, "lower"), (2, "upper")):
            picture = next(c for c in ET.parse(ROOT / THEME_XML[0]).getroot().iter("control") if c.get("id") == str(number))
            zooms = [a for a in picture.findall("animation") if a.get("effect") == "zoom"]
            self.assertEqual(len(zooms), ways)
            for n, a in enumerate(zooms, 1):
                self.assertIn("way_%s),%d)" % (side, n), a.get("condition")); self.assertIn("run_%s),1)" % side, a.get("condition"))
                self.assertEqual((a.get("tween"), a.get("easing")), ("cubic", "out"))
                self.assertLess(int(a.get("time")), shown * 1000 / 4, "Kodi draws at whole pixels: a slow zoom ticks")
                self.assertGreaterEqual(min(int(a.get("start")), int(a.get("end"))), 100, "the edge of the photo would show")


# ---------------------------------------------------------------- palette

def luminance(colour):
    channels = [int(colour[-6:][i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def apca(text, ground):
    """APCA lightness contrast (Lc, 0.0.98G-4g), as a positive number. WCAG 2's ratio overrates light text on a dark page:
    a grey can pass 4.5:1 there and still be hard to read, which is what this one shows."""
    def y(colour):
        r, g, b = (int(colour[-6:][i:i + 2], 16) / 255 for i in (0, 2, 4))
        v = 0.2126729 * r ** 2.4 + 0.7151522 * g ** 2.4 + 0.0721750 * b ** 2.4
        return v + (0.022 - v) ** 1.414 if v < 0.022 else v
    t, g = y(text), y(ground)
    if abs(g - t) < 0.0005: return 0.0
    s = (g ** 0.56 - t ** 0.57) * 1.14 if g > t else (g ** 0.65 - t ** 0.62) * 1.14
    return 0.0 if abs(s) < 0.1 else (abs(s) - 0.027) * 100


NIGHT_SH = ROOT / "night/kodi-night.sh"
HEX6 = re.compile(r"[0-9A-Fa-f]{6}")


def night_swaps():
    """The SWAPS list of kodi-night.sh as (pattern, replacement) pairs."""
    text = NIGHT_SH.read_text(encoding="utf-8")
    start = text.index("SWAPS = [") + len("SWAPS = ")
    end = text.index("\ndef recolour(", start)
    return ast.literal_eval(text[start:end].strip())


def recolour(text):
    for old, new in night_swaps():
        text = re.sub(old, new, text, flags=re.I)
    return text


def night_palette():
    """Roles of the Forest night colours, found through what each Forest bloom colour is swapped for."""
    swaps = night_swaps()
    plain = {old.upper(): new.upper() for old, new in swaps if HEX6.fullmatch(old)}
    special = " ".join(new for old, new in swaps if not HEX6.fullmatch(old))
    return {
        "page": plain["151E1B"], "dialog": plain["1C2723"], "panel": plain["2A3833"], "accent": plain["FAED8F"],
        "secondary": plain["8FA39B"], "label": plain["B8C4BF"], "logo": plain["C9D6D0"],
        "text": re.search(r"<focusedcolor>FF([0-9A-F]{6})", special).group(1),          # on the accent highlight
        "status": re.search(r"<textcolor>FF([0-9A-F]{6})", special).group(1),            # the former yellow text
    }, plain


BLOOM = {"151E1B", "1C2723", "2A3833", "222E2A", "46574F", "8FA39B", "B8C4BF", "C9D6D0", "071612", "03100C", "FAED8F", "FF616B",
         "0F261F"}
RETIRED = {"1F8A4F", "2EBE70", "0F4F2D", "166A3C"}          # Forest night accents tried and dropped


class NightPalette(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, cls.plain = night_palette()
        cls.surfaces = [cls.p[k] for k in ("page", "dialog", "panel")]

    def test_palette_is_the_one_reviewed(self):
        # not a ban on changing colours: the ratios below are what must hold. This only shows a change at a glance.
        self.assertEqual((self.p["page"], self.p["dialog"], self.p["panel"], self.p["accent"]), ("0F1110", "171918", "232625", "187542"))

    def test_text_on_the_highlight(self):
        self.assertGreaterEqual(contrast(self.p["text"], self.p["accent"]), 4.5)       # 5.07 with F3F1EA on 187542

    def test_text_on_surfaces(self):
        for surface in self.surfaces:
            with self.subTest(surface=surface):
                self.assertGreaterEqual(contrast(self.p["text"], surface), 7)           # 13.5 to 16.8
                for role in ("secondary", "label", "logo", "status"):
                    self.assertGreaterEqual(contrast(self.p[role], surface), 4.5, role)  # lowest: secondary on panel, 5.63

    def test_faintest_text_on_surfaces(self):
        # row names, the clock, tabs and hints: the skin's own 30% grey is 2.5:1
        bloom = (ROOT / "Forest bloom.xml").read_text(encoding="utf-8")
        for group in ("main", "dialog", "panel"):
            argb = re.search(r'name="%s_fg_30">([0-9a-f]{8})<' % group, bloom).group(1)
            alpha, rgb = int(argb[:2], 16) / 255, argb[2:]
            for surface in self.surfaces:
                seen = "".join("%02X" % round(int(rgb[i:i + 2], 16) * alpha + int(surface[i:i + 2], 16) * (1 - alpha)) for i in (0, 2, 4))
                self.assertGreaterEqual(contrast(seen, surface), 4.5, group + " on " + surface)      # lowest: 4.63, on panels

    def test_quiet_text_steps_keep_their_floors(self):
        """The skin's three quieter steps of text, as they land on each surface. Floors from APCA for the sizes they are
        used at, seen from across the room: reading text (plots, facts) Lc 60, second lines Lc 50, words that are only picked out
        (row names, the clock, letters, hints) Lc 45. The skin's own steps are 56, 44 and 36."""
        bloom = (ROOT / "Forest bloom.xml").read_text(encoding="utf-8")
        on_page = {}
        for step, floor in (("70", 60), ("50", 50), ("30", 45)):
            for group in ("main", "dialog", "panel"):
                found = re.search(r'name="%s_fg_%s">([0-9a-f]{8})<' % (group, step), bloom)
                self.assertIsNotNone(found, "%s_fg_%s is not set: the skin's own value is a step lower" % (group, step))
                alpha, rgb = int(found.group(1)[:2], 16) / 255, found.group(1)[2:]
                for surface in self.surfaces:      # the same floor on dialogs and panels: lowest measured 68.6, 56.3, 48.7
                    mixed = "".join("%02X" % round(int(rgb[i:i + 2], 16) * alpha + int(surface[i:i + 2], 16) * (1 - alpha)) for i in (0, 2, 4))
                    self.assertGreaterEqual(apca(mixed, surface), floor, "%s_fg_%s on %s" % (group, step, surface))
                    self.assertGreaterEqual(contrast(mixed, surface), 4.5)
                    if surface == self.surfaces[0]: on_page.setdefault(step, set()).add(round(apca(mixed, surface), 1))
        self.assertTrue(all(len(v) == 1 for v in on_page.values()), on_page)          # main, dialog and panel text are one ladder
        lc = {step: v.pop() for step, v in on_page.items()}
        # still three steps, in order, under the headings' 90% (Lc 82): the tones must stay apart to mean anything
        self.assertTrue(lc["30"] + 5 <= lc["50"] and lc["50"] + 5 <= lc["70"] <= 75, lc)

    def test_apca_matches_its_published_examples(self):
        # from the APCA reference: black on white 106.0, white on black 107.9 (as magnitudes), #888 on white 63.1
        for text, ground, lc in (("000000", "FFFFFF", 106.0), ("FFFFFF", "000000", 107.9), ("888888", "FFFFFF", 63.1)):
            self.assertAlmostEqual(apca(text, ground), lc, delta=0.15)

    def test_labels_on_the_highlight_stay_readable_as_large_text(self):
        # a list's second line is in the "logo" grey on the green row (24 px, so the 3:1 large-text floor)
        self.assertGreaterEqual(contrast(self.p["logo"], self.p["accent"]), 3)          # 4.49

    def test_highlight_stands_out_from_surfaces(self):
        # the accent as a focus fill, focus ring or progress bar: WCAG 1.4.11 asks 3:1 for the thing that shows where focus
        # is. 187542 is 3.31 on the page and 3.08 on dialogs (166A3C was 2.85 and 2.66); on panels it is 2.66, where the
        # focused thing also changes shape or fill. Text on it is 5.07.
        self.assertGreaterEqual(contrast(self.p["accent"], self.p["page"]), 3)
        self.assertGreaterEqual(contrast(self.p["accent"], self.p["dialog"]), 3)

    def test_art_script_uses_the_same_colours(self):
        code = (ROOT / "night/recolor_art.py").read_text(encoding="utf-8")
        def triple(name):
            m = re.search(name + r"\s*=\s*\((0x[0-9A-Fa-f]{2}), (0x[0-9A-Fa-f]{2}), (0x[0-9A-Fa-f]{2})\)", code.replace("NIGHT_TRACK, NIGHT_GREY", "NIGHT_PAIR"))
            return "".join(v[2:] for v in m.groups()).upper() if m else None
        self.assertEqual(triple("ACCENT"), self.p["accent"])
        pair = re.search(r"NIGHT_TRACK, NIGHT_GREY = \(([^)]*)\), \(([^)]*)\)", code)
        track, grey = ("".join(v.strip()[2:] for v in g.split(",")).upper() for g in pair.groups())
        self.assertEqual((track, grey), (self.p["panel"], self.p["secondary"]))

    def test_skin_settings_use_the_accent(self):
        # by its role, as it can be another colour (night/accent.py); test_accent.py holds that this accent is the one there is by default
        self.assertIn('"area": "#%s"' % self.p["accent"], NIGHT_SH.read_text(encoding="utf-8"))
        self.assertIn('"ff" + colours["area"][1:].lower()', NIGHT_SH.read_text(encoding="utf-8"))


class NoOldColoursInNight(unittest.TestCase):
    OLD = BLOOM | RETIRED

    def leaks(self, text):
        return sorted({m.upper() for m in re.findall(r"(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{2})?([0-9A-Fa-f]{6})(?![0-9A-Fa-f])", text)} & self.OLD)

    def test_colour_file(self):
        night = recolour((ROOT / "Forest bloom.xml").read_text(encoding="utf-8"))
        values = re.findall(r"<color name=\"[^\"]+\">[0-9a-fA-F]{2}([0-9a-fA-F]{6})</color>", night)
        self.assertGreater(len(values), 20)
        allowed = set(night_palette()[1].values()) | {"EDEDED"}      # the skin's own text grey, the same in both themes
        self.assertEqual(sorted({v.upper() for v in values} - allowed), [], "a Forest bloom colour with no Forest night swap")

    def test_snippets_that_kodi_night_recolours(self):
        # these scripts write Forest bloom colours into files that kodi-night.sh then recolours as text
        for name in ("kodi-player-theme.sh", "deck/kodi-deck-skin/deck-kodi-player-theme.sh"):
            with self.subTest(name):
                self.assertEqual(self.leaks(recolour((ROOT / name).read_text(encoding="utf-8"))), [])

    def test_snippets_that_nothing_recolours(self):
        # ...and these write into skin files that are not recoloured, so a literal old colour here would show in Forest night
        for name in ("forest-bloom-kodi.sh", "kodi-polish.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh",
                     "deck/kodi-deck-skin/deck-kodi-tabs-six.sh"):
            with self.subTest(name):
                self.assertEqual(self.leaks((ROOT / name).read_text(encoding="utf-8")), [])

    def test_kodi_night_writes_no_retired_accent(self):
        for name in ("night/kodi-night.sh", "deck/kodi-deck-skin/kodi-night.sh"):
            text = (ROOT / name).read_text(encoding="utf-8")
            targets = [new for _, new in ast.literal_eval(text[text.index("SWAPS = [") + 8:text.index("\ndef recolour(")].strip())]
            with self.subTest(name):
                self.assertEqual(sorted({t.upper()[-6:] for t in targets} & self.OLD), [])

    def test_both_copies_of_kodi_night_colour_alike(self):
        def colouring(name):
            text = (ROOT / name).read_text(encoding="utf-8")
            return text[text.index("SWAPS = ["):text.index("\ndef recolour(")], re.findall(r"<animation[^\n]*", text)
        self.assertEqual(colouring("night/kodi-night.sh"), colouring("deck/kodi-deck-skin/kodi-night.sh"))

    def test_recoloured_info_graphics_keep_no_old_pixel(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        p, _ = night_palette()
        accent, track, grey = (tuple(int(p[k][i:i + 2], 16) for i in (0, 2, 4)) for k in ("accent", "panel", "secondary"))
        with tempfile.TemporaryDirectory() as tmp:
            src, out = Path(tmp, "theme"), Path(tmp, "night")
            for sub in ("browse", "info", "empty", "player"):
                (src / sub).mkdir(parents=True)
            for name in ("ring_70.png", "ring_100.png", "bar_50.png", "bar_5.png", "badge.png"):
                (src / "info" / name).write_bytes((ROOT / "info-graphics/out" / name).read_bytes())
            subprocess.run([sys.executable, str(ROOT / "night/recolor_art.py"), str(src), str(out)], check=True, capture_output=True)
            for f in sorted((out / "info").iterdir()):
                im = Image.open(f).convert("RGBA")
                pixels = {im.getpixel((x, y)) for x in range(im.width) for y in range(im.height)}
                odd = [c for c in pixels if c[3] and not (c[:3] == grey if f.name == "badge.png" else
                       all(min(a, t) <= v <= max(a, t) for v, a, t in zip(c, accent, track)))]
                with self.subTest(f.name):
                    self.assertEqual(odd[:5], [], "pixels that are neither the accent, the track, nor a mix of the two")


# ---------------------------------------------------------------- art

ART_DIRS = {"browse": "browse-art/out", "info": "info-graphics/out", "empty": "empty-art", "player": "player-art"}
# made on the way to the device, not kept in the repo: by recolor_art.py (start-up ring, flat page colour) ...
GENERATED = {"player/ring-track.png", "player/ring-arc.png", "forest-bloom-flat.jpg"}
# ... or only ever on the device (FINDING: the screensaver's background picture has no source here)
DEVICE_ONLY = {"forest-bloom-bg.jpg"}


# every way the scripts spell "the theme folder on the device" in front of a picture
THEME_DIR = r'(?:kodi-theme|\$T|\$THEME|\{theme\}|theme \+ """|(\{ART\}))/'
PICTURE = re.compile(THEME_DIR + r"((?:(?:browse|info|empty|player)/)?[\w$\[\]{}().-]+?\.(?:png|jpg))")


class ArtExists(unittest.TestCase):
    def references(self):
        found = set()
        for f in list(tracked(".sh")) + [ROOT / p for p in THEME_XML]:
            for art_var, name in PICTURE.findall(f.read_text(encoding="utf-8")):
                name = re.sub(r"\$INFO\[.*\]", "*", name)                 # a name built at run time: any of the set
                found.add((("info/" if art_var else "") + name, rel(f)))    # ART is the info folder
        return found

    def test_referenced_art_is_in_the_repo(self):
        refs = self.references()
        self.assertGreaterEqual(len({r for r, _ in refs}), 5, "the scripts spell the theme folder in a new way: extend THEME_DIR")
        for ref, where in sorted(refs):
            if ref in GENERATED | DEVICE_ONLY:
                continue
            sub, _, name = ref.rpartition("/")
            with self.subTest(ref, used_in=where):
                self.assertTrue(list((ROOT / ART_DIRS.get(sub, "")).glob(name)), "missing in " + (ART_DIRS.get(sub) or "the repo root"))

    def test_empty_row_tiles_exist(self):
        # kodi-polish.sh swaps the skin's fallback/no-results-<shape>.png for <theme>/empty/<shape>.png
        for shape in ("square", "poster", "landscape"):
            self.assertTrue((ROOT / "empty-art" / (shape + ".png")).is_file(), shape)

    def test_generated_art_has_a_generator(self):
        code = (ROOT / "night/recolor_art.py").read_text(encoding="utf-8")
        for ref in GENERATED:
            self.assertIn(ref.rpartition("/")[2], code)

    def test_every_ring_and_bar_step_exists(self):
        # the info screen builds the file name from the rating and the watched percentage, in steps of five
        for step in range(0, 101, 5):
            for kind in ("ring", "bar"):
                self.assertTrue((ROOT / "info-graphics/out" / ("%s_%d.png" % (kind, step))).is_file(), "%s_%d.png" % (kind, step))
        self.assertTrue((ROOT / "info-graphics/out/badge.png").is_file())
        for n in range(1, 100): self.assertTrue((ROOT / ("info-graphics/out/season_%d.png" % n)).is_file(), n)      # the bar on a show's poster
        self.assertTrue((ROOT / "info-graphics/out/series.png").is_file())      # Finish the Series
        for n in range(1, 11): self.assertTrue((ROOT / ("info-graphics/out/rank_%d.png" % n)).is_file(), n)      # Home's Top 10 This Week

    def test_browse_tiles_exist(self):
        menu = (ROOT / "browse-art/browse_menu.py").read_text(encoding="utf-8")
        names = re.findall(r'^\s*\("[^"]+", "[^"]+", "(\w+)", "', menu, re.M)
        self.assertEqual(len(names), 11)
        for name in names:
            self.assertTrue((ROOT / "browse-art/out" / (name + ".jpg")).is_file(), name)


if __name__ == "__main__":
    unittest.main()
