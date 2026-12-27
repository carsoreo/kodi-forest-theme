"""Tests for the TV (Batocera) scripts: the root *.sh patchers and night/kodi-night.sh.

Each test builds a throwaway Kodi folder, points the scripts at it with KODI_DIR / KODI_THEME and runs them with bash,
the way Batocera does at every start of Kodi. Two layers run the same assertions:
  - Fixture*: small hand-made files in tests/fixtures/tv holding just the anchors each patch looks for (always run);
  - Upstream*: the real add-on files in tests/upstream/tv (not in the repo; skipped when that folder is absent).
Run from the repo root:  python -m unittest discover -s tests -v
"""
import apart        # first: the settings of this machine stay out of it
import importlib.util
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tokenize
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/tv/addons"
UPSTREAM = ROOT / "tests/upstream/tv"
DEVICE_THEME = b"/userdata/system/kodi-theme"

SKIN = "skin.arctic.fuse.2/1080i/"
TMDBH = "plugin.video.themoviedb.helper/resources/tmdbhelper/lib/"

# Batocera runs /userdata/system/scripts in name order
# (what is done to Fen Light is in test_fen_light.py)
START = ["forest-bloom-kodi.sh", "kodi-film-page.sh", "kodi-player-theme.sh", "kodi-polish.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh",
         "kodi-text-motion.sh", "tmdbh-small-fixes.sh", "tmdbh-trakt-pages-fix.sh",
         "night/zz-kodi-night.sh"]

# script -> the files it patches: (file, backup suffix, marker the patch leaves, (old, new) edit that removes its anchor)
# The edit stands for "upstream changed shape"; None = the whole file is replaced, there is no anchor.
PATCHES = {
    "forest-bloom-kodi.sh": [
        (SKIN + "Includes_Images.xml", ".orig", "/forest-bloom-flat.jpg", ('<variable name="Image_Foreground">', '<variable name="Image_Front">')),
        (SKIN + "Includes_Background.xml", ".orig", "forest-bloom-art-card v26", ("background/combined_flixart.png", "background/other.png"))],
    "kodi-player-theme.sh": [
        (SKIN + "Includes_OSD.xml", ".pre-player", 'colordiffuse="fffaed8f"', ("$VAR[ColorGradient]", "$VAR[ColorOther]")),
        (SKIN + "DialogSeekBar.xml", ".pre-player", "forest-bloom-player osd-back v12", ("<controls>", "<controls >")),
        (SKIN + "Custom_1152_OSD_VideoInfoOverlay.xml", ".pre-player", "forest-bloom-player osd-back v12", ("<controls>", "<controls >")),
        (SKIN + "Custom_1146_OSD_AudioStreams.xml", ".pre-player", "forest-bloom-player lists v1", ("SetFocus(6206)", "SetFocus(6299)")),
        (SKIN + "Custom_1147_OSD_SubtitleStreams.xml", ".pre-player", "forest-bloom-player lists v1", ("SetFocus(6207)", "SetFocus(6299)")),
        (SKIN + "DialogSlider.xml", ".pre-player", "forest-bloom-player slider v1", ("<controls>", "<controls >"))],
    "kodi-polish.sh": [
        (SKIN + "Includes_Layouts.xml", ".pre-polish", "forest-bloom-polish v4", ("$VAR[Image_MediaList_Thumb]", "$VAR[Image_Other_Thumb]")),
        (SKIN + "Includes_Widgets.xml", ".pre-polish", "/empty/landscape.png", ("fallback/no-results-", "fallback/none-")),
        (SKIN + "Includes_Info.xml", ".pre-polish", "forest-bloom-polish: still plot v6", ("<font>font_main_plot</font>", "<font>font_plot</font>"))],
    "kodi-film-page.sh": [
        (SKIN + "DialogVideoInfo.xml", ".pre-page", "forest-page v4", ("<include>DialogInfo_Main_Group</include>", "<include>DialogInfo_Other_Group</include>")),
        (SKIN + "Includes_DialogInfo.xml", ".pre-page", "forest-page v4", ('<include name="DialogInfo_Button_PlayBrowse">', '<include name="DialogInfo_Button_Play">')),
        (SKIN + "Includes_Spotlight.xml", ".pre-page", "forest-page v4", ("<centertop>160</centertop>", "<centertop>150</centertop>")),
        (SKIN + "Includes_Info.xml", ".pre-page", "forest-page v4", ("<textcolor>ff2a2a2a</textcolor>", "<textcolor>ff2b2b2b</textcolor>"))],
    "kodi-tabs-five.sh": [
        (SKIN + "Includes_Categories.xml", ".pre-tabs5", "forest-bloom-tabs5 v5", ("<movement>3</movement>", "<movement>2</movement>")),
        (SKIN + "Includes_Hubs.xml", ".pre-tabs5", "forest-bloom-tabs5 v5", ("Skin.String(Hubs.MenuStyle,Text)", "Skin.String(Hubs.MenuStyle,Words)"))],
    "kodi-tabs-games.sh": [
        (SKIN + "Includes_Hubs.xml", ".pre-games", "forest-bloom-games v2", ('<include name="Hub_Categories_Search">', '<include name="Hub_Categories_Find">')),
        (SKIN + "Includes_Expressions.xml", ".pre-games", "forest-bloom-games v2", ('name="Exp_HomeMenu_HasFocus"', 'name="Exp_HomeMenu_Focus"')),
        (SKIN + "Custom_1163_Dialog_CustomMenu.xml", ".pre-games", "forest-bloom-games v2", ("<width>80</width>", "<width>90</width>"))],
    "kodi-text-motion.sh": [
        (SKIN + "Includes.xml", ".pre-ways", "forest-ways v1", ("<includes>", "<includes >")),
        (SKIN + "Includes_Font.xml", ".pre-ways", "forest-ways v1", ('<include name="Font_Default', '<include name="Font_Other')),
        (SKIN + "Font.xml", ".pre-ways", "forest-ways v1", ("Font_Default", "Font_Other"))],
    "tmdbh-small-fixes.sh": [
        (TMDBH + "query/database/trakt_stats.py", ".pre-polish", "forest-bloom-polish", ("in base_v.items()", "in base_v.values()")),
        (TMDBH + "monitor/images.py", ".pre-polish", "forest-bloom-polish: dark logos", ("format('crop_v2')", "format('crop_v3')"))],
    "tmdbh-trakt-pages-fix.sh": [
        (TMDBH + "api/trakt/sync/datatype.py", ".pre-pages", "forest-bloom-tmdbh-pages v3", ("return data.json()", "return data.json() or None")),
        (TMDBH + "api/trakt/sync/datasync.py", ".pre-guard", "forest-bloom-tmdbh-pages v3", ("if aired_episodes <= watched_episodes:", "if aired_episodes < watched_episodes:"))],
}
ALL_OR_NOTHING = {"kodi-text-motion.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh", "tmdbh-trakt-pages-fix.sh"}   # these patch their files together
TOGETHER = dict.fromkeys((SKIN + "DialogVideoInfo.xml", SKIN + "Includes_DialogInfo.xml"), [SKIN + "DialogVideoInfo.xml", SKIN + "Includes_DialogInfo.xml"])      # of kodi-film-page.sh
# an older version of a marker, where the generic "vN -> v0" would not be one the script knows how to replace
OLDER = {"forest-bloom-polish: still plot v6": "forest-bloom-polish: still plot v5"}
BLOOM_COLOURS = re.compile("151E1B|1C2723|2A3833|46574F|8FA39B|B8C4BF|FAED8F|FF616B", re.I)


def find_bash():
    """Git Bash on Windows (never System32's bash.exe, which is WSL); plain bash elsewhere."""
    if os.name != "nt":
        return shutil.which("bash")
    found = [Path(d) / "bash.exe" for d in os.environ.get("PATH", "").split(os.pathsep)
             if d and "system32" not in d.lower() and "windowsapps" not in d.lower()]
    git = shutil.which("git")
    if git:
        found += [Path(git).resolve().parents[1] / "usr/bin/bash.exe", Path(git).resolve().parents[1] / "bin/bash.exe"]
    return next((str(p) for p in found if p.is_file()), None)


BASH = find_bash()
_templates = {}


def tearDownModule():
    for d in _templates.values():
        shutil.rmtree(d, ignore_errors=True)
    _templates.clear()   # another test file may build a Box after this one


def lf(data):
    return data.replace(b"\r\n", b"\n")


def template(layer):
    """The untouched add-ons folder for a layer, built once: fixtures as they are, or the real files with every
    patched file put back to the original saved next to it."""
    if layer in _templates:
        return _templates[layer]
    out = Path(tempfile.mkdtemp(prefix="kodi-tv-template-"))
    if layer == "fixtures":
        for src in FIXTURES.rglob("*"):
            if src.is_file():
                dst = out / src.relative_to(FIXTURES)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(lf(src.read_bytes()))          # whatever git did to line endings on checkout
    else:
        first = [".orig", ".pre-player", ".pre-tabs5", ".pre-polish", ".pre-pages", ".pre-guard", ".pre-night", ".pre-episodes", ".pre-games"]
        for src in UPSTREAM.rglob("*"):
            name = src.name
            if not src.is_file() or ".bak-" in name or name == "Forest night.xml" or name.endswith(tuple(first)):
                continue
            orig = next((Path(str(src) + s) for s in first if Path(str(src) + s).exists()), src)
            dst = out / src.relative_to(UPSTREAM)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(orig, dst)
    _templates[layer] = out
    return out


class Box:
    """A throwaway Kodi folder (addons/, userdata/) and kodi-theme folder, as on the TV before any script ran."""

    def __init__(self, layer):
        self.layer = layer
        self.tmp = Path(tempfile.mkdtemp(prefix="kodi-tv-"))
        self.kodi, self.theme, self.addons = self.tmp / "kodi", self.tmp / "kodi-theme", self.tmp / "kodi/addons"
        shutil.copytree(template(layer), self.addons)
        for d in ("empty", "player", "browse", "night-art/browse", "night-art/player"):
            (self.theme / d).mkdir(parents=True)
        shutil.copyfile(ROOT / "Forest bloom.xml", self.theme / "Forest bloom.xml")
        shutil.copyfile(ROOT / "night/kodi-night.sh", self.theme / "kodi-night.sh")
        for f in ("empty/landscape.png", "player/osd-back.png", "browse/movies.jpg", "forest-bloom-flat.jpg"):
            (self.theme / f).write_bytes(b"bloom art")
        for f in ("night-art/browse/movies.jpg", "night-art/forest-bloom-flat.jpg", "night-art/player/ring-arc.png"):
            (self.theme / f).write_bytes(b"night art")
        # the fonts with the narrow 1, as install.py puts them on the device: without them step 4 leaves the fonts alone
        (self.theme / "fonts").mkdir()
        (self.addons / "skin.arctic.fuse.2/fonts").mkdir(parents=True, exist_ok=True)
        for f in ROOT.glob("fonts/ForestInter-*.ttf"):
            shutil.copyfile(f, self.theme / "fonts" / f.name)
        skin_data = self.kodi / "userdata/addon_data/skin.arctic.fuse.2"
        skin_data.mkdir(parents=True)
        (self.kodi / "userdata/addon_data/plugin.video.themoviedb.helper").mkdir()
        self.settings, self.gui = skin_data / "settings.xml", self.kodi / "userdata/guisettings.xml"
        self.settings.write_bytes(b'<settings version="2">\n    <setting id="focuscolor.name" type="string">fff3f1ea</setting>\n'
                                  b'    <setting id="revertselectedtext" type="bool">true</setting>\n'
                                  b'    <setting id="defaultuser.revertselectedtext" type="bool">false</setting>\n'
                                  b'    <setting id="hubs.menustyle" type="string">Text</setting>\n</settings>\n')
        self.gui.write_bytes(b'<settings version="2">\n    <setting id="lookandfeel.skin">skin.arctic.fuse.2</setting>\n'
                             b'    <setting id="lookandfeel.skincolors">Forest bloom</setting>\n'
                             b'    <setting id="audiooutput.volumesteps" default="true">90</setting>\n</settings>\n')
        # python / python3 as the scripts call them, whatever this machine names its interpreter; pgrep: Kodi is not running
        shim = self.tmp / "shim"
        shim.mkdir()
        py = 'exec "%s" "$@"' % Path(sys.executable).as_posix()
        for name, body in (("python", py), ("python3", py), ("pgrep", "exit 1")):
            (shim / name).write_bytes(("#!/bin/sh\n" + body + "\n").encode())
            (shim / name).chmod(0o755)
        self.env = dict(os.environ, KODI_DIR=self.kodi.as_posix(), KODI_THEME=self.theme.as_posix())
        self.env["PATH"] = os.pathsep.join([str(shim), str(Path(BASH).parent), os.environ.get("PATH", "")])

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run(self, script, *args):
        return subprocess.run([BASH, (ROOT / script).as_posix(), *(args or ("gameStart", "kodi"))], env=self.env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def start(self):
        """One Kodi start: every script, in Batocera's order."""
        return [self.run(s) for s in START]

    def night(self, mode):
        return self.run("night/kodi-night.sh", self.kodi.as_posix(), self.theme.as_posix(), mode)

    def file(self, rel):
        return self.addons / rel

    def text(self, rel):
        return lf(self.file(rel).read_bytes()).decode("utf-8")

    def edit(self, rel, old, new):
        data = self.file(rel).read_bytes()
        assert old.encode() in data, "%r not in %s" % (old, rel)
        self.file(rel).write_bytes(data.replace(old.encode(), new.encode()))

    def files(self):
        return {p.relative_to(self.tmp).as_posix(): p.read_bytes() for p in self.tmp.rglob("*")
                if p.is_file() and "__pycache__" not in p.parts and "shim" not in p.parts}

    def update(self, rel):
        """An add-on or skin update: the file is the publisher's again (here with one more line, as a new version would
        have), while the copies the scripts saved of the old version are still lying next to it."""
        fresh = (template(self.layer) / rel).read_bytes()
        nl = b"\r\n" if b"\r\n" in fresh else b"\n"
        fresh += (b"<!-- new upstream version -->" if rel.endswith(".xml") else b"# new upstream version") + nl
        self.file(rel).write_bytes(fresh)
        return fresh


def well_formed(path):
    if path.suffix == ".xml":
        ET.parse(path)
    elif path.suffix == ".py":
        compile(path.read_bytes(), str(path), "exec")


@unittest.skipUnless(BASH, "bash not found")
class Base(unittest.TestCase):
    layer = None
    maxDiff = 2000

    def box(self):
        b = Box(self.layer)
        self.addCleanup(b.close)
        return b

    def load(self, box, rel, name):
        spec = importlib.util.spec_from_file_location(name, box.file(rel))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def ok(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def targets(self, script):
        return [t for t in PATCHES[script] if (template(self.layer) / t[0]).exists()]

    def assertSameFiles(self, before, after):
        self.assertEqual(sorted(before), sorted(after))
        self.assertEqual([f for f in before if before[f] != after[f]], [])


def tab_slide(y):
    """Down while the tab row has focus and back up, as the skin moves its own title on Home"""
    return "".join('<animation effect="slide" start="%s" end="%s" time="200" tween="cubic" easing="out" reversible="false" condition="%s$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>' % m
                   for m in (("0", "0,%d" % y, ""), ("0,%d" % y, "0", "!")))


def kodi_true(rule, params, count, at):
    """A <visible> rule as Kodi reads it, for a list of `count` items with item `at` (from 1) in focus."""
    for name, value in params.items(): rule = rule.replace("$PARAM[%s]" % name, value)
    rule = re.sub(r"\b(true|false)\b", lambda m: m.group(1).title(), rule)
    rule = re.sub(r"String\.IsEmpty\(Container\(\d+\)\.ListItemNoWrap\((-?\d+)\)\.CurrentItem\)", lambda m: str(not 1 <= at + int(m.group(1)) <= count), rule)
    rule = re.sub(r"Integer\.IsGreater\(Container\(\d+\)\.NumAllItems,(\d+)\)", lambda m: str(count > int(m.group(1))), rule)
    py = rule.replace("[", "(").replace("]", ")").replace("+", " and ").replace("|", " or ").replace("!", " not ")
    assert re.fullmatch(r"(?:True|False|and|or|not|[\s()])+", py), "not read: " + rule
    return eval(py)


def bar_of_names(test, t, wide, switch=("true", "false")):
    """The two arrows of a bar of names against the names' own rules (which of them are drawn), for every list of 1 to 12
    names and every name in focus: an arrow after the last name exactly while names follow it, one before the first
    exactly while names are out of sight there. wide: the switch that gives the bar more than four places.
    Returns how many names a long list shows with the switch on and off."""
    root = ET.fromstring(t.encode())
    block = lambda name: next(i for i in root.iter("include") if i.get("name") == name)
    places = [(i.findtext("param[@name='visible']") or "true", int(i.findtext("param[@name='pos']"))) for i in block("Categories_Selector_FakeList_Items").findall("include")]
    names = block("Categories_Selector_FakeList")
    parent = {child: p for p in names.iter() for child in p}
    arrows = [c for c in names.iter("control") if (c.findtext("visible") or "").startswith("$PARAM[more] + ")]
    test.assertEqual(len(arrows), 2)
    before, after = arrows
    # after: the last thing in the row of names, so it stands behind the last one drawn, whatever its width
    row = parent[after]
    test.assertEqual((row.get("type"), list(row)[-1], list(row)[-2].findtext("param[@name='include']")), ("grouplist", after, "Categories_Selector_Fake_Label"))
    # before: beside the group that slides, not in it, 36 left of the first name's pill (16 wide, so 20 clear of it)
    slides = parent[row]
    test.assertIsNotNone(slides.find("animation"))
    test.assertEqual(list(parent[slides]).index(before) + 1, list(parent[slides]).index(slides))
    test.assertEqual((before.findtext("left"), before.findtext("width"), before.findtext("top"), before.findtext("height")),
                     ("-34", "16", slides.findtext("top"), slides.findtext("height")))
    for arrow, flip in ((before, "true"), (after, None)):
        picture = arrow.find("control/texture")
        # the names' own quiet grey
        test.assertEqual((picture.text, picture.get("flipx"), picture.get("colordiffuse")), ("arrows/arrow-small-right.png", flip, "$PARAM[color_nf]"))
        test.assertIsNone(arrow.find(".//animation"))
    for on in switch:
        params = {"id": "502", "more": "true", wide: on, "include": "x", "color_nf": "x", "tap": "false"}
        for count in range(1, 13):
            for at in range(1, count + 1):
                drawn = [at + pos for rule, pos in places if 1 <= at + pos <= count and kodi_true(rule, params, count, at)]
                test.assertEqual(drawn, list(range(drawn[0], drawn[-1] + 1)))
                test.assertIn(at, drawn)
                got = kodi_true(before.findtext("visible"), params, count, at), kodi_true(after.findtext("visible"), params, count, at)
                test.assertEqual(got, (drawn[0] > 1, drawn[-1] < count), "%s=%s, %d names, name %d in focus, drawn %s" % (wide, on, count, at, drawn))
                test.assertEqual((kodi_true(before.findtext("visible"), dict(params, more="false"), count, at),
                                  kodi_true(after.findtext("visible"), dict(params, more="false"), count, at)), (False, False))
    return [len([1 for rule, pos in places if kodi_true(rule, dict(params, **{wide: on}), 12, 1)]) for on in switch]


class PatchCases:
    """What every patching script must do, run for each of them on its own."""

    def test_the_controls_come_back_without_a_wait(self):
        box = self.box(); rel = SKIN + "Includes_OSD.xml"
        self.ok(box.run("kodi-polish.sh")); t = box.text(rel)
        lines = [x for x in re.findall(r"<animation [^>]*>", t) if "Exp_OSD_HideControls]" in x]
        for x in lines: self.assertNotIn("delay=", x)
        if self.layer != "fixtures": self.assertTrue(lines)

    def test_the_player_opens_and_closes_at_one_pace(self):
        """Nothing in the player waits before it opens; opening takes 0.2 s, closing 0.15"""
        box = self.box(); self.ok(box.run("kodi-polish.sh")); self.ok(box.run("kodi-player-theme.sh"))
        for name in ("DialogSeekBar.xml", "Custom_1152_OSD_VideoInfoOverlay.xml", "VideoOSD.xml"):
            for attrs, kind in re.findall(r"<animation ([^>]*)>(WindowOpen|WindowClose)</animation>", box.text(SKIN + name)):
                with self.subTest(name, kind=kind, attrs=attrs):
                    self.assertNotIn("delay=", attrs)
                    self.assertLessEqual(int(re.search(r'time="(\d+)"', attrs).group(1)), 200 if kind == "WindowOpen" else 150)

    def test_the_genre_menu_opens_with_the_dimming(self):
        """Up on a tab: the skin's panel waits 150 ms while the screen dims, half of the time the opening takes.
        Here both of its ways in start at once, and a second run changes nothing"""
        box = self.box(); rel = SKIN + "Custom_1163_Dialog_CustomMenu.xml"
        if self.layer == "fixtures": self.assertEqual(box.text(rel).count('_delay">150</param>'), 4)
        self.ok(box.run("kodi-polish.sh")); menu = box.text(rel)
        self.assertEqual((menu.count('_delay">150</param>'), menu.count('<param name="visible_delay">0</param>'),
                          menu.count('<param name="windowopen_delay">0</param>')), (0, 2, 2))
        self.assertIn("forest-bloom-polish: tab copy", menu)
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), menu)

    def test_a_bar_of_names_shows_when_more_follow(self):
        """A bar that asks for it draws a small arrow after its last name while more follow and one before its first while
        names are out of sight there; nothing moves and nothing is animated. Home's row names ask too, its tabs do not."""
        box = self.box(); rel = SKIN + "Includes_Categories.xml"
        five, off = '<param name="five">false</param>', '<param name="more">false</param><definition>'
        animations = box.text(rel).count("<animation")
        self.assertNotIn("the bar of names not found", self.ok(box.run("kodi-polish.sh")).stdout)
        first = box.text(rel)
        # four names, as the skin has them: the arrows read "five", which is off here until the tabs script brings its own
        self.assertEqual((first.count("forest-bloom-polish: bar more v1"), first.count(five), first.count(five + off)), (2, 1, 1))
        self.assertEqual(bar_of_names(self, first, "five", ("false",)), [4])
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), first)
        # the tabs script runs after this one at a start of Kodi: five names, and the arrows count five at once
        self.ok(box.run("kodi-tabs-five.sh"))
        self.assertEqual(bar_of_names(self, box.text(rel), "five"), [5, 4])
        t = box.text(rel)
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), t)    # and the next start changes nothing
        self.assertEqual((t.count("forest-bloom-polish: bar more v1"), t.count(off), t.count(five + off), t.count('<param name="more">$PARAM[more]</param>')), (2, 2, 1, 1))
        self.assertEqual(t.count("<animation"), animations)
        hubs = box.text(SKIN + "Includes_Hubs.xml")
        self.assertEqual(hubs.count('<param name="more">'), hubs.count('<include name="Hub_Submenu_List">'))      # Home's row names, not its tabs
        other = self.box()                                                        # the file reads the same whichever of the two scripts ran first
        self.ok(other.run("kodi-tabs-five.sh")); self.ok(other.run("kodi-polish.sh"))
        self.assertEqual(other.text(rel), t)

    def test_a_changed_bar_of_names_is_reported(self):
        box = self.box(); rel = SKIN + "Includes_Categories.xml"
        box.edit(rel, "<top>view_line_top</top>", "<top>0</top>")
        self.assertIn("the bar of names not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn("bar more", box.text(rel)); self.assertNotIn('<param name="more">', box.text(rel))       # none of it: no arrow without its switch
        ET.fromstring(box.text(rel).encode())

    def test_applies_marks_and_keeps_the_original(self):
        for script in PATCHES:
            with self.subTest(script=script):
                box = self.box()
                before = box.files()
                self.ok(box.run(script))
                for rel, suffix, marker, _ in self.targets(script):
                    self.assertIn(marker, box.text(rel), rel)
                    self.assertEqual(box.file(rel + suffix).read_bytes(), before["kodi/addons/" + rel], rel + suffix)
                    well_formed(box.file(rel))

    def test_second_run_changes_nothing(self):
        for script in PATCHES:
            with self.subTest(script=script):
                box = self.box()
                self.ok(box.run(script))
                once = box.files()
                self.ok(box.run(script))
                self.assertSameFiles(once, box.files())

    def test_the_rest_of_the_seek_bar_can_be_seen(self):
        box = self.box()
        osd = box.addons / (SKIN + "Includes_OSD.xml")
        for _ in range(2):       # fresh, then over a skin patched before this step existed
            self.ok(box.run("kodi-player-theme.sh"))
            self.assertEqual(1, box.text(SKIN + "Includes_OSD.xml").count('<texturebg colordiffuse="59ededed"'))
            osd.write_bytes(osd.read_bytes().replace(b"59ededed", b"00ffffff"))

    def test_the_bar_alone_moves_up_for_subtitles(self):
        box = self.box()
        self.ok(box.run("kodi-player-theme.sh"))
        xml = box.text(SKIN + "DialogSeekBar.xml")
        strip = xml[xml.index("osd-back v12"):xml.index("</control>", xml.index("osd-back v12"))]
        self.assertIn("<visible>Window.IsActive(videoosd) | Window.IsVisible(1152)</visible>", strip)   # not behind the bar alone
        lift = re.search('<include>Animation_OSD_Seekbar_Slide</include><animation effect="slide" start="0" end="0,-120"[^>]* condition="([^"]*)"', xml)
        self.assertEqual("VideoPlayer.HasSubtitles + VideoPlayer.SubtitlesEnabled + !Window.IsVisible(videoosd)", lift.group(1))
        # an add-on may move them with Kodi's slider: the bar stays, the slider is not seen
        self.assertEqual(1, xml.count("<visible>!Window.IsActive(DialogSlider.xml) | !String.IsEmpty(Window(Home).Property(fenlight.subs_moving))</visible>"))
        group = ET.fromstring(box.text(SKIN + "DialogSlider.xml").encode()).find("controls")
        self.assertEqual(["String.IsEmpty(Window(Home).Property(fenlight.subs_moving))"], [v.text for v in group.findall("control/visible")])
        self.assertEqual(1, len(group))
        self.assertLess(xml.index("combined_flixart.png"), xml.index("<include>Animation_OSD_Seekbar_Slide</include>"))     # the controls' shade is behind the bar

    def test_a_video_behind_the_menus_is_dimmed_and_the_card_stays_in_the_overlay(self):
        box = self.box()
        self.ok(box.run("forest-bloom-kodi.sh"))
        xml = box.text(SKIN + "Includes_Background.xml")
        overlay = xml.index('<include name="Background_Main_Overlay">')
        ground = xml.index("<!-- forest-bloom-solid-ground -->")
        # the ground lets a playing video through at about half, and the video shrinks into place from the player
        self.assertIn('end="45"', xml[ground:xml.index("</control>", ground)])
        self.assertIn('<width>flixart_size_w</width>\n                    <animation type="WindowOpen" condition="Window.Previous(fullscreenvideo)"><effect type="zoom" start="150" end="100" center="1920,0" delay="150"', xml)
        # everything over the video fades in: its three edge masks and the rest of the background, not the video itself
        video = xml[xml.index('<include name="Background_Video">'):xml.index('<include name="Background_Main_Overlay">')]
        self.assertEqual(video.count('<effect type="fade" start="1" end="100" delay="150"'), 3)
        main = xml[xml.index('<include name="Background_Main">'):]
        self.assertLess(main.index("fades in from the player"), main.index("Background_Main_Plain"))
        self.assertLess(main.index("<include>Background_Main_Overlay</include>"), main.index("</control>\n        </definition>"))
        # the artwork cards are not shown while a video plays behind the menus: the video is there instead
        for card in ("<!-- forest-bloom-art-card", "<!-- forest-bloom-browse-card -->"):
            i = xml.index(card)
            self.assertIn("+ $EXP[Exp_Video_IsNotPlaying]</visible>", xml[i:xml.index("</control>", i)])
        # a show's seasons page (the combined view) has the picture too: the place was empty there. Only seasons:
        # the skin gives the same view to genres, actors, studios and more
        i = xml.index("<!-- forest-bloom-art-card")
        self.assertIn("[Window.IsVisible(videos) + [String.Contains(Container.Viewmode,Row) | [String.IsEqual(Container.Viewmode,Combined) + Container.Content(seasons)]]]]",
                      xml[i:xml.index("</control>", i)])
        # a title without a picture has no card: the skin's stand-in is a purple one
        self.assertIn("+ !String.Contains(Window(Home).Property(TMDbHelper.ListItem.BlurImage.Original),skin/extras/backgrounds)", xml[i:xml.index("</control>", i)])
        # Browse has its own title, the section's name at once (the skin's showed the last tab's title for a moment)
        i = xml.index("<!-- forest-bloom-browse-title")
        self.assertIn("<label>$INFO[Container(3601).ListItem.Label]</label>", xml[i:xml.index("</control>", i)])
        # and not "No Results", which its row holds while the cards load
        self.assertIn("+ !String.IsEqual(Container(3601).ListItem.Label,$LOCALIZE[31046])</visible>", xml[i:xml.index("</control>", i)])
        # the card and the ground are both inside the overlay, the card after the ground (it is drawn over it): a line
        # added earlier in the file once moved the card into the include before, under the ground
        self.assertLess(overlay, ground)
        self.assertLess(ground, xml.index("<!-- forest-bloom-art-card"))
        self.assertLess(xml.index("<!-- forest-bloom-art-card"), xml.index("\n    </include>", overlay))

    def test_the_music_tab_has_a_card_and_the_artist(self):
        box = self.box()
        self.ok(box.run("forest-bloom-kodi.sh"))
        self.ok(box.run("forest-bloom-kodi.sh"))       # a second run adds nothing
        xml = box.text(SKIN + "Includes_Background.xml")
        tree = ET.fromstring(xml.encode())
        on = "Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Music) + Skin.HasSetting(ForestBloom)"
        for name in ("<!-- forest-bloom-music-card -->", "<!-- forest-bloom-music-artist -->"):
            self.assertEqual(xml.count(name), 1, name)
        card, artist = xml.index("<!-- forest-bloom-music-card -->"), xml.index("<!-- forest-bloom-music-artist -->")
        # in the overlay, drawn over the ground, and in the Browse card's place
        overlay = xml.index('<include name="Background_Main_Overlay">')
        self.assertLess(xml.index("<!-- forest-bloom-solid-ground -->"), card)
        self.assertLess(artist, xml.index("\n    </include>", overlay))
        group = next(g for g in tree.iter("control") if g.get("type") == "group" and g.findtext("visible", "").startswith(on + " + $EXP"))
        self.assertEqual([group.findtext(k) for k in ("left", "top", "width", "height")], ["1401", "60", "439", "439"])      # square, and it ends where the other cards do: 1060 + 780
        self.assertEqual(group.findtext("visible"), on + " + $EXP[Exp_Video_IsNotPlaying] + !$EXP[Exp_InfoDialogs]")
        pictures = xml[card:artist]
        self.assertEqual(pictures.count("/art-cover-mask.png\">$INFO[Container("), 2)      # the album's cover, whole, in the card's shape
        self.assertEqual(pictures.count("<fadetime>200</fadetime>"), 2)
        for row, shown in (("4601", "Control.IsVisible(4601)"), ("4602", "Control.IsVisible(4602)")):
            self.assertIn("$INFO[Container(%s).ListItem.Art(thumb)]</texture>\n                <visible>%s + ![" % (row, shown), pictures)
            # no picture: the row's own icon (the disc), whole, on the card's fill
            self.assertIn('<texture colordiffuse="main_fg_100">$INFO[Container(%s).ListItem.Icon]</texture>\n                <visible>%s + String.StartsWith('
                          % (row, shown), pictures)
            # the skin's title is an album's artist, so the line names the album, and only when the title is not already it
            self.assertIn("<label>$INFO[Container(%s).ListItem.Title]</label>" % row, xml[artist:])
            self.assertIn("<visible>%s + !String.IsEqual(Container(%s).ListItem.DBType,artist) + [!String.IsEmpty(Container(%s).ListItem.Artist)"
                          " | !String.IsEmpty(Container(%s).ListItem.AlbumArtist)]</visible>" % (shown, row, row, row), xml[artist:])
        self.assertIn('<texture colordiffuse="main_fg_12">', pictures)
        # the icon is as large as the Browse card's drawing (182 px) and in the card's middle
        icons = [c for c in group.findall("control") if c.find("texture").text.endswith(".ListItem.Icon]")]
        self.assertEqual([c.find("texture").text for c in icons], ["$INFO[Container(%s).ListItem.Icon]" % row for row in ("4601", "4602")])
        for icon, lean in zip(icons, (4, 0)):        # the skin's disc stands 1% left of its picture's middle; the person is taken as centred
            left, top, width, height = [int(icon.findtext(k)) for k in ("left", "top", "width", "height")]
            self.assertEqual((width, height, icon.findtext("aspectratio")), (436, 436, "keep"))      # the disc is 42% of the skin's picture: 183 px
            self.assertLessEqual(top + height, 439); self.assertGreaterEqual(top, 0)  # inside the card
            self.assertAlmostEqual(left + width / 2 - lean, 439 / 2, delta=0.5)       # the card's middle
            self.assertAlmostEqual(60 + top + height / 2, 279.5, delta=0.5)           # 60 + 439 / 2
        # the album's name: one line under the title, only while a row has focus (the title is TMDb Helper's otherwise)
        words = xml[artist:xml.index("\n    </include>", artist)]
        self.assertIn("<visible>%s + ControlGroup(400).HasFocus() + $EXP[Exp_Video_IsNotPlaying] + !$EXP[Exp_InfoDialogs]</visible>" % on, words)
        self.assertNotIn("Exp_HomeMenu_HasFocus", words)
        self.assertEqual(words.count("<font>font_main_plot</font>"), 2)
        self.assertEqual(words.count("<textcolor>D9F3F1EA</textcolor>"), 2)
        self.assertNotIn("<wrapmultiline>", words)
        # the other tabs' card stays off, or a backdrop left from another tab shows through the music card
        i = xml.index("<!-- forest-bloom-art-card")
        self.assertIn("[Window.IsVisible(home) + !String.IsEqual(Container(300).ListItem.Label,Browse) + !String.IsEqual(Container(300).ListItem.Label,Music)]",
                      xml[i:xml.index("</control>", i)])

    def test_home_words_glide_with_the_skin_title(self):
        """The tab row in focus moves Home's title down in 0.2 s, slowing at the end: the Browse title and description
        under it move the same way, where they jumped there at once"""
        box = self.box()
        self.ok(box.run("forest-bloom-kodi.sh"))
        xml = box.text(SKIN + "Includes_Background.xml")
        self.assertNotIn('time="0" condition="$EXP[Exp_HomeMenu_HasFocus]"', xml)
        self.assertEqual(xml.count(tab_slide(175)), 2)

    def test_changed_upstream_file_is_left_alone(self):
        for script in PATCHES:
            for rel, suffix, marker, change in self.targets(script):
                if not change:
                    continue
                with self.subTest(script=script, file=rel):
                    box = self.box()
                    box.edit(rel, *change)
                    before = box.files()
                    self.ok(box.run(script))
                    after = box.files()
                    together = [t[0] for t in PATCHES[script]] if script in ALL_OR_NOTHING else TOGETHER.get(rel, [rel]) if script == "kodi-film-page.sh" else [rel]
                    for f in together:
                        if script == "kodi-polish.sh":
                            # its step 4 (how numbers are written) is a patch of its own on some of the same files, so the file
                            # is not byte-for-byte what it was: the patch whose place changed must be the one left out
                            self.assertNotIn(marker.encode(), after["kodi/addons/" + f], f)
                        else: self.assertEqual(after["kodi/addons/" + f], before["kodi/addons/" + f], f)
                        well_formed(box.file(f))

    def test_reapplies_after_an_update_and_renews_the_saved_original(self):
        for script in PATCHES:
            with self.subTest(script=script):
                box = self.box()
                self.ok(box.run(script))
                fresh = {t[0]: box.update(t[0]) for t in self.targets(script)}
                self.ok(box.run(script))
                for rel, suffix, marker, change in self.targets(script):
                    self.assertIn(marker, box.text(rel), rel)
                    if change:
                        self.assertIn("new upstream version", box.text(rel), rel)
                    self.assertEqual(box.file(rel + suffix).read_bytes(), fresh[rel], rel + suffix + " is not the new original")
                    well_formed(box.file(rel))

    def test_older_version_of_a_patch_is_replaced_not_patched_twice(self):
        for script in PATCHES:
            versioned = [t for t in self.targets(script) if re.search(r" v\d+$", t[2])]
            if not versioned:
                continue
            with self.subTest(script=script):
                box = self.box()
                before = box.files()
                self.ok(box.run(script))
                once = box.files()
                for rel, suffix, marker, _ in versioned:
                    box.edit(rel, marker, OLDER.get(marker, re.sub(r"\d+$", "0", marker)))
                self.ok(box.run(script))
                after = box.files()
                for rel, suffix, marker, _ in versioned:
                    self.assertEqual(after["kodi/addons/" + rel], once["kodi/addons/" + rel], rel)
                    self.assertEqual(after["kodi/addons/" + rel + suffix], before["kodi/addons/" + rel], rel + suffix)

    def test_the_games_button_never_saves_a_patched_file_as_the_original(self):
        box = self.box()
        self.ok(box.run("kodi-tabs-games.sh"))
        box.file("skin.arctic.fuse.2/1080i/Includes_Hubs.xml.pre-games").unlink()
        box.edit("skin.arctic.fuse.2/1080i/Includes_Hubs.xml", "forest-bloom-games v2", "forest-bloom-games v0")
        before = box.files()
        self.assertIn("original is gone", self.ok(box.run("kodi-tabs-games.sh")).stdout)
        self.assertSameFiles(before, box.files())

    def test_the_games_button_runs_its_add_on_or_closes_kodi_without_it(self):
        box = self.box(); self.ok(box.run("kodi-tabs-games.sh"))
        button = next(c for c in ET.parse(box.file(SKIN + "Includes_Hubs.xml")).iter("control") if c.get("id") == "316")
        self.assertEqual([(a.get("condition"), a.text) for a in button.findall("onclick")],
                         [("System.AddonIsEnabled(script.forest.games)", "RunScript(script.forest.games)"), ("!System.AddonIsEnabled(script.forest.games)", "Quit")])

    def test_the_games_button_of_1_5_26_gets_the_new_action(self):
        box = self.box(); before = box.files(); self.ok(box.run("kodi-tabs-games.sh")); once = box.files()
        hubs = SKIN + "Includes_Hubs.xml"
        for rel in (hubs, SKIN + "Includes_Expressions.xml", SKIN + "Custom_1163_Dialog_CustomMenu.xml"): box.edit(rel, "forest-bloom-games v2", "forest-bloom-games v1")
        new = re.search(r'<onclick condition="System.AddonIsEnabled.*?Quit</onclick>', box.file(hubs).read_bytes().decode("utf-8"), re.S).group(0)
        box.edit(hubs, new, "<onclick>Quit</onclick>")          # as version 1 left it
        self.ok(box.run("kodi-tabs-games.sh")); after = box.files()
        self.assertSameFiles(once, after); self.assertEqual(after["kodi/addons/" + hubs + ".pre-games"], before["kodi/addons/" + hubs])

    def test_other_events_do_nothing(self):
        box = self.box()
        before = box.files()
        for script in START:
            self.ok(box.run(script, "gameStop", "kodi"))
        self.assertSameFiles(before, box.files())


class StartCases:
    """All scripts together, in the order Batocera runs them."""

    def test_two_starts_in_a_row(self):
        box = self.box()
        for r in box.start():
            self.ok(r)
        once = box.files()
        for r in box.start():
            self.ok(r)
        self.assertSameFiles(once, box.files())
        for p in box.addons.rglob("*"):
            if p.suffix in (".xml", ".py"):
                well_formed(p)



class NightCases:
    """night/kodi-night.sh on top of the Forest bloom patches."""

    def bloom(self, start=True):
        box = self.box()
        if start:
            box.start()
        else:          # kodi-night.sh only needs the bloom colour file in the skin
            shutil.copyfile(box.theme / "Forest bloom.xml", box.file("skin.arctic.fuse.2/colors/Forest bloom.xml"))
        db = box.kodi / "userdata/Database/Textures13.db"
        db.parent.mkdir()
        (box.kodi / "userdata/Thumbnails/a").mkdir(parents=True)
        con = sqlite3.connect(db)
        con.execute("create table texture (id integer primary key, url text, cachedurl text)")
        con.execute("create table sizes (idtexture integer, size integer)")
        con.commit()
        con.close()
        box.db = db
        return box

    def cache(self, box, url=None):
        con = sqlite3.connect(box.db)
        if url:
            n = (con.execute("select max(id) from texture").fetchone()[0] or 0) + 1
            con.execute("insert into texture values (?, ?, ?)", (n, url, "a/%d.jpg" % n))
            con.execute("insert into sizes values (?, 1)", (n,))
            con.commit()
            (box.kodi / ("userdata/Thumbnails/a/%d.jpg" % n)).write_bytes(b"cached")
        urls = [r[0] for r in con.execute("select url from texture order by id")]
        con.close()
        return urls

    def test_usage_and_guards(self):
        box = self.bloom(start=False)
        bad = box.night("reverse")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("apply|revert|refresh", bad.stdout)
        before = box.files()
        self.ok(box.night("refresh"))                    # Forest night is not on: refresh is a no-op
        self.ok(box.night("revert"))                     # nothing to put back
        self.assertSameFiles(before, box.files())
        self.ok(box.night("apply"))
        applied = box.files()
        again = box.night("apply")
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("already applied", again.stdout + again.stderr)
        self.assertSameFiles(applied, box.files())

    def test_apply_recolours_everything(self):
        box = self.bloom()
        self.cache(box, box.theme.as_posix() + "/browse/movies.jpg")
        self.cache(box, "image://somewhere/else.jpg")
        self.ok(box.night("apply"))
        self.assertIn('<setting id="lookandfeel.skincolors">Forest night</setting>', box.gui.read_text())
        settings = box.settings.read_text()
        self.assertEqual(settings.count(">ff187542</setting>"), 6)
        self.assertEqual(settings.count('revertselectedtext" type="bool">true'), 2)
        ET.parse(box.settings)
        for rel in (SKIN + "Includes_OSD.xml", "skin.arctic.fuse.2/colors/Forest night.xml"):
            self.assertIsNone(BLOOM_COLOURS.search(box.text(rel)), rel)
            well_formed(box.file(rel))
        self.assertRegex(box.text("skin.arctic.fuse.2/colors/Forest night.xml"), "(?i)ff187542")
        hubs = box.text(SKIN + "Includes_Hubs.xml")
        for expect in ("forest-night-startup -->", "forest-night-startup-bg", "forest-bloom-tabs5 v5", box.theme.as_posix() + "/player/ring-arc.png"):
            self.assertIn(expect, hubs)
        self.assertNotIn("Object_StartUp_Logo", hubs)
        well_formed(box.file(SKIN + "Includes_Hubs.xml"))
        self.assertEqual((box.theme / "browse/movies.jpg").read_bytes(), b"night art")
        self.assertEqual((box.theme / "pre-night-art/browse/movies.jpg").read_bytes(), b"bloom art")
        self.assertEqual(self.cache(box), ["image://somewhere/else.jpg"])          # Kodi's copy of the theme image is dropped
        self.assertFalse((box.kodi / "userdata/Thumbnails/a/1.jpg").exists())

    def test_apply_then_revert_restores_every_original(self):
        for default in (False, True):
            with self.subTest(skin_colours_at_default=default):
                box = self.bloom(start=not default)
                if default:      # Kodi marks an untouched setting like this, and then ignores the value
                    box.gui.write_bytes(box.gui.read_bytes().replace(b'skincolors">Forest bloom', b'skincolors" default="true">SKINDEFAULT'))
                before = box.files()
                self.ok(box.night("apply"))
                self.assertIn('<setting id="lookandfeel.skincolors">Forest night</setting>', box.gui.read_text())
                if default:
                    self.ok(box.night("revert"))
                    self.assertEqual([f for f in before if box.files().get(f) != before[f]], [])
                    continue
                for r in box.start():
                    self.ok(r)
                self.ok(box.night("revert"))
                after = box.files()
                self.assertEqual([f for f in before if after.get(f) != before[f]], [])
                self.assertEqual(sorted(set(after) - set(before)),          # the night colour file, and art that had no original
                                 ["kodi-theme/Forest night.xml", "kodi-theme/player/ring-arc.png", "kodi/addons/skin.arctic.fuse.2/colors/Forest night.xml"])
                for r in box.start():                                       # and the bloom scripts find nothing to redo
                    self.ok(r)
                self.assertEqual([f for f in before if box.files().get(f) != before[f]], [])

    def test_revert_keeps_settings_changed_since(self):
        box = self.bloom()
        self.ok(box.night("apply"))
        box.gui.write_bytes(box.gui.read_bytes().replace(b' default="true">90<', b">50<"))
        box.settings.write_bytes(box.settings.read_bytes().replace(b">Text<", b">Icons<"))
        self.ok(box.night("revert"))
        gui, settings = box.gui.read_text(), box.settings.read_text()
        self.assertIn('<setting id="audiooutput.volumesteps">50</setting>', gui)
        self.assertIn('<setting id="lookandfeel.skincolors">Forest bloom</setting>', gui)
        self.assertIn('<setting id="hubs.menustyle" type="string">Icons</setting>', settings)
        self.assertIn('<setting id="focuscolor.name" type="string">fff3f1ea</setting>', settings)
        self.assertNotIn("187542", settings)
        self.assertNotIn("gradientcolor", settings)          # apply added it, so it goes
        ET.parse(box.gui), ET.parse(box.settings)

    def test_refresh_is_idempotent_and_leaves_the_texture_cache_alone(self):
        box = self.bloom()
        self.ok(box.night("apply"))
        for r in box.start():
            self.ok(r)
        self.cache(box, box.theme.as_posix() + "/browse/movies.jpg")
        once = box.files()
        for r in box.start():
            self.ok(r)
        self.assertIn("0 graphics", self.ok(box.night("refresh")).stdout)
        self.assertSameFiles(once, box.files())
        self.assertEqual(len(self.cache(box)), 1)
        # new graphics in night-art do go in, and only then is Kodi's copy dropped
        (box.theme / "night-art/browse/movies.jpg").write_bytes(b"darker night art")
        self.assertIn("1 graphics", self.ok(box.night("refresh")).stdout)
        self.assertEqual((box.theme / "browse/movies.jpg").read_bytes(), b"darker night art")
        self.assertEqual((box.theme / "pre-night-art/browse/movies.jpg").read_bytes(), b"bloom art")
        self.assertEqual(self.cache(box), [])

    def test_refresh_goes_on_without_the_skins_settings(self):
        """Kodi's settings gone: the start-up screen and the pictures still come back after a skin update"""
        box = self.bloom()
        self.ok(box.night("apply")); startup = box.text(SKIN + "Includes_Hubs.xml"); settings, gui = box.settings.read_bytes(), box.gui.read_bytes()
        box.update(SKIN + "Includes_Hubs.xml"); box.settings.unlink(); box.gui.unlink()
        r = self.ok(box.night("refresh")); self.assertIn("the skin has no settings yet", r.stdout); self.assertFalse(box.settings.exists() or box.gui.exists())
        self.assertIn("forest-night-startup -->", startup); self.assertIn("forest-night-startup -->", box.text(SKIN + "Includes_Hubs.xml"))
        box.settings.write_bytes(settings.replace(b"ff187542", b"ffffffff")); box.gui.write_bytes(gui); self.ok(box.night("refresh"))
        self.assertEqual(box.settings.read_bytes(), settings)

    def test_old_accent_migrates(self):
        box = self.bloom()
        self.ok(box.night("apply"))
        saved = {f: b for f, b in box.files().items() if f.endswith(".pre-night")}
        # the ring's variable only compares with the accent of today; kodi-polish.sh writes it, no Forest night ever did
        ring = re.compile(rb'<variable name="ColorRing">.*?</variable>', re.S)
        recoloured = [p for p in list(box.addons.rglob("*.xml")) + [box.settings]
                      if re.search(b"187542", ring.sub(b"", p.read_bytes()), re.I)]
        self.assertGreater(len(recoloured), 3)
        for p in recoloured:          # as the first Forest night left them
            old = (b"1F8A4F", b"166A3C")[recoloured.index(p) % 2]      # both earlier accents
            p.write_bytes(re.sub(b"187542", old, p.read_bytes()))
        self.ok(box.night("refresh"))
        for p in recoloured:
            self.assertNotRegex(p.read_bytes().decode("utf-8"), "(?i)1F8A4F|166A3C", p.name)
            self.assertRegex(p.read_bytes().decode("utf-8"), "(?i)187542", p.name)
        self.assertEqual({f: b for f, b in box.files().items() if f.endswith(".pre-night")}, saved)

    def test_update_while_night_is_on_then_revert_gives_the_new_version(self):
        box = self.bloom()
        self.ok(box.night("apply"))
        updated = [SKIN + "Includes_Hubs.xml", SKIN + "Includes_Categories.xml", SKIN + "Includes_OSD.xml"]
        fresh = {rel: box.update(rel) for rel in updated}
        for r in box.start():
            self.ok(r)
        for rel in updated:          # patched and recoloured again
            self.assertIn("new upstream version", box.text(rel), rel)
            well_formed(box.file(rel))
        self.assertIn("forest-night-startup -->", box.text(SKIN + "Includes_Hubs.xml"))
        once = box.files()
        for r in box.start():
            self.ok(r)
        self.assertSameFiles(once, box.files())
        self.ok(box.night("revert"))
        for rel in updated:          # the new version comes back, never the old one that was saved before the update
            self.assertIn("new upstream version", box.text(rel), rel)
        self.assertIn("forest-bloom-tabs5 v5", box.text(SKIN + "Includes_Hubs.xml"))
        self.assertNotIn("forest-night", box.text(SKIN + "Includes_Hubs.xml"))

    def test_changed_start_up_screen_is_left_alone(self):
        box = self.bloom(start=False)
        box.edit(SKIN + "Includes_Hubs.xml", "<include>Object_StartUp_Logo</include>", "<include>Object_Other_Logo</include>")
        before = box.file(SKIN + "Includes_Hubs.xml").read_bytes()
        self.assertIn("left alone", self.ok(box.night("apply")).stdout)
        self.assertEqual(box.file(SKIN + "Includes_Hubs.xml").read_bytes(), before)
        self.ok(box.night("refresh"))
        self.assertEqual(box.file(SKIN + "Includes_Hubs.xml").read_bytes(), before)


class FixturePatches(PatchCases, Base):
    layer = "fixtures"


class FixtureStart(StartCases, Base):
    layer = "fixtures"

    def test_polish_details(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        info = box.text(SKIN + "Includes_Info.xml")
        self.assertIn('<param name="plotheight">120</param>', info)
        self.assertIn('<param name="plotheight">200</param>', info)          # only the home panel's own height
        self.assertEqual(info.count("<autoscroll>false</autoscroll>"), 1)
        # an older version (v5, 138 high) is brought up to date in place: one height, one marker
        box.edit(SKIN + "Includes_Info.xml", "still plot v6", "still plot v5")
        box.edit(SKIN + "Includes_Info.xml", '<param name="plotheight">120</param>', '<param name="plotheight">138</param>')
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Info.xml"), info)
        strings = "skin.arctic.fuse.2/language/resource.language.en_gb/strings.po"
        po = box.text(strings)
        box.edit(strings, 'msgctxt "#31046"\nmsgid "No Results"', 'msgctxt "#31046"\nmsgid "Nothing here yet"')      # what versions before 1.3.0 wrote
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(strings), po)
        self.assertEqual(box.text(SKIN + "Includes_Widgets.xml").count(box.theme.as_posix() + "/empty/"), 3)



class FixtureNight(NightCases, Base):
    layer = "fixtures"


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class UpstreamPatches(PatchCases, Base):
    layer = "upstream"

    def test_the_info_panel_comes_back_at_once_on_a_new_row(self):
        """1.5.27: only Browse keeps its 0.2 s wait; a file with the earlier shared pair ends up the same as a fresh one"""
        box = self.box(); rel = SKIN + "Includes_Info.xml"
        self.ok(box.run("kodi-polish.sh")); first = box.text(rel)
        back = re.findall(r'<animation effect="fade" start="0" end="100"[^>]*condition="!\[[^>]*reversible="false">Conditional</animation>', first)
        row = [a for a in back if "TMDbHelper.IsUpdating" in a and "IsUpdatingRatings" not in a]; browse = [a for a in back if "Label,Browse)" in a]
        self.assertEqual((len(row), len(browse)), (1, 1))
        self.assertNotIn("delay=", row[0]); self.assertIn('delay="200"', browse[0])
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), first)
        pair = re.search(r'(?:<animation effect="fade"[^>]*reversible="false">Conditional</animation>){4}', first).group(0)
        a, b = ("Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Browse)", row[0].split('condition="![')[1].split(']" reversible')[0])
        old = ('<animation effect="fade" start="100" end="0" time="0" condition="[%s] | [%s]" reversible="false">Conditional</animation>'
               '<animation effect="fade" start="0" end="100" delay="200" time="150" tween="sine" easing="out" condition="![[%s] | [%s]]" reversible="false">Conditional</animation>') % (a, b, a, b)
        box.file(rel).write_bytes(box.file(rel).read_bytes().replace(pair.encode(), old.encode()))
        self.assertNotEqual(box.text(rel), first)
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), first)

    def test_the_skin_has_no_waits_left_in_the_player_and_notices(self):
        """Files the fixtures do not carry: the player's side panels, the green box's bounce, the notices"""
        box = self.box(); self.ok(box.run("kodi-polish.sh"))
        anim, furniture = box.text(SKIN + "Includes_Animations.xml"), box.text(SKIN + "Includes_Furniture.xml")
        head = anim[:anim.index("<!-- Standard -->")]
        self.assertNotIn('time="300"', head); self.assertNotIn('time="200" delay="200"', head)
        self.assertNotIn('start="96.5"', anim); self.assertNotIn('delay="400"', furniture)
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual((box.text(SKIN + "Includes_Animations.xml"), box.text(SKIN + "Includes_Furniture.xml")), (anim, furniture))

    def test_motion_is_one_system(self):
        """Nothing on Home starts slow, overshoots or waits; the hero's words leave while the next title loads."""
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        anim = box.text(SKIN + "Includes_Animations.xml")
        self.assertNotIn('easing="in"', anim[anim.index("<!-- Standard -->"):])
        for f in ("Animations", "Hubs", "Categories", "Background"):
            xml = re.sub("<!--.*?-->", "", box.text(SKIN + "Includes_%s.xml" % f), flags=re.S)
            self.assertNotIn('tween="back"', xml, f)
            self.assertEqual(re.findall(r'<scrolltime tween="quadratic">[34]00<', xml), [], f)
            self.assertNotIn('easing="out">200</scrolltime>', xml, f)                       # a press moves the row in 0.15 s
        self.assertIn('<param name="scrolltime">150</param>', box.text(SKIN + "Includes_Categories.xml"))
        self.ok(box.run("kodi-tabs-five.sh"))                                               # it finds the list by that pace, whatever it is
        info = box.text(SKIN + "Includes_Info.xml")
        self.assertEqual(info.count('start="100" end="0" time="0" condition="Window.IsVisible(home)'), 2)
        self.assertNotIn('start="100" end="60"', info)
        for waits in re.findall(r'start="100" end="0" time="0" condition="(Window.IsVisible\(home\)[^"]*)"', info):
            self.assertIn("!String.IsEqual(Window(Home).Property(TMDbHelper.ListItem.base_label),ListItem.Label)]]", waits)      # no old logo or ratings beside the new words
        self.assertEqual(info.count('start="0" end="100" delay="300"'), 1)
        hubs = box.text(SKIN + "Includes_Hubs.xml")
        self.assertEqual(hubs.count("<param name=\"adapative\">true</param>"), hubs.count("$VAR[Label_WidgetContainer_400_Plot]"))      # no gap round a short plot
        before = info, anim, hubs
        self.assertNotIn("(skin changed)", box.run("kodi-polish.sh").stdout)
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual((box.text(SKIN + "Includes_Info.xml"), box.text(SKIN + "Includes_Animations.xml"), box.text(SKIN + "Includes_Hubs.xml")), before)

    def include(self, t, name):
        return next(i for i in ET.fromstring(t.encode()).iter("include") if i.get("name") == name)

    def windows_animations(self, root):
        return [(a.get("type") or a.text, a) for a in root.iter("animation")]

    def test_what_comes_softly_goes_softly(self):
        """1.6.2: notices, volume bar, the genre menu and the recent searches left in one frame"""
        box = self.box()
        module = box.file("plugin.video.fenlight/resources/lib/modules/recent_searches.py")
        module.parent.mkdir(parents=True, exist_ok=True)
        module.write_bytes(b"")
        self.assertNotIn("(skin changed)", self.ok(box.run("kodi-polish.sh")).stdout)
        for name in ("DialogNotification.xml", "DialogVolumeBar.xml"):
            with self.subTest(name):
                self.assertEqual(box.file(SKIN + name + ".pre-episodes").read_bytes(), (template("upstream") / (SKIN + name)).read_bytes())
                out = [a for a in ET.fromstring(box.text(SKIN + name).encode()).findall("animation") if a.get("type") == "WindowClose"]
                self.assertEqual([[(e.get("type"), e.get("end"), e.get("time"), e.get("easing")) for e in a.findall("effect")] for a in out],
                                 [[("fade", "0", "150", "out"), ("slide", "0,-48", "150", "out")]])
        menu = [a for kind, a in self.windows_animations(ET.fromstring(box.text(SKIN + "Custom_1163_Dialog_CustomMenu.xml").encode())) if kind == "WindowClose"]
        self.assertEqual([(a.get("time"), a.get("end"), a.get("easing")) for a in menu], [("150", "0", "out")])
        search = SKIN + "Includes_Search.xml"; first = box.text(search)
        recent = self.include(first, "Forest_RecentSearches").find("control").findall("animation")
        self.assertEqual([(a.text, a.get("start"), a.get("time")) for a in recent],
                         [("WindowOpen", "0", "200"), ("WindowClose", "100", "150"), ("Visible", "0", "200"), ("Hidden", "100", "150")])
        # a TV with 1.6.1 has the list with its first fade only
        old = re.sub(r'(WindowOpen</animation>)<animation effect="fade"[^>]*>WindowClose</animation>.{1,250}?Hidden</animation>(<left>80</left><top>440</top>)', r"\1\2", first)
        self.assertNotEqual(old, first); box.file(search).write_bytes(old.encode())
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(search), first)

    def test_a_press_is_never_lost_to_the_players_panels(self):
        """They open and close as Left and Right pass their buttons. Kodi ignores presses while a dialog that has the focus
        fades out, and gives SetFocus to it: none of them, nor the include they share with the skin, may have a way out"""
        box = self.box(); self.ok(box.run("kodi-polish.sh")); self.ok(box.run("kodi-player-theme.sh"))
        self.assertNotIn("WindowClose", ET.tostring(self.include(box.text(SKIN + "Includes_Animations.xml"), "Animation_SlideIn_Dialog"), "unicode"))
        self.assertNotIn("WindowClose", ET.tostring(self.include(box.text(SKIN + "Includes_OSD.xml"), "OSD_Stream_Selector"), "unicode"))
        for name in ("1143_OSD_NextOverlay", "1145_OSD_InfoPanel", "1146_OSD_AudioStreams", "1147_OSD_SubtitleStreams", "1148_OSD_VideoStreams", "1153_OSD_VideoInfoOverlayTop"):
            for kind, a in self.windows_animations(ET.fromstring(box.text(SKIN + "Custom_%s.xml" % name).encode())):
                with self.subTest(name, kind=kind):
                    self.assertNotEqual(kind, "WindowClose")
                    if kind == "WindowOpen": self.assertEqual(a.get("reversible"), "false")      # turned round it is a way out too
        # the busy sign takes the focus too
        self.assertNotIn("WindowClose", ET.tostring(self.include(box.text(SKIN + "Includes_Furniture.xml"), "Furniture_Busy_Main"), "unicode"))

    def test_the_players_panels_only_fade_in(self):
        box = self.box(); self.ok(box.run("kodi-polish.sh"))
        for name in ("Includes_OSD.xml", "Custom_1148_OSD_VideoStreams.xml", "Custom_1153_OSD_VideoInfoOverlayTop.xml"):
            rise = [i.findtext("param[@name='posy']") for i in ET.fromstring(box.text(SKIN + name).encode()).iter("include") if i.get("content") == "Animation_SlideIn_Dialog"]
            self.assertEqual(rise, ["0"], name)
        self.assertIn('<param name="posy">48</param>', box.text(SKIN + "DialogPlayerProcessInfo.xml"))      # opened by a press of its own
        card = [e for e in ET.fromstring(box.text(SKIN + "Custom_1143_OSD_NextOverlay.xml").encode()).iter("effect")]
        self.assertEqual([(e.get("time"), e.get("delay"), e.get("easing")) for e in card], [("200", "200", "out")] * 4)

    def test_the_info_panels_strip_comes_with_its_text(self):
        """The window fades as a whole; a fade of the strip's own at that moment multiplied with it. The seek bar's window does not fade"""
        box = self.box(); self.ok(box.run("kodi-player-theme.sh"))
        for name, kinds in (("Custom_1152_OSD_VideoInfoOverlay.xml", ["Visible", "Hidden"]), ("DialogSeekBar.xml", ["Visible", "Hidden", "WindowOpen", "WindowClose"])):
            root = ET.fromstring(box.text(SKIN + name).encode())
            self.assertEqual([[a.text for a in c.findall("animation")] for c in root.find("controls").findall("control")[:2]], [kinds, kinds], name)
            self.assertEqual(bool(root.findall("animation")), "1152" in name)

    def test_back_turns_an_opening_side_menu_round(self):
        box = self.box(); self.ok(box.run("kodi-polish.sh")); t = box.text(SKIN + "Includes_Animations.xml")
        calls = self.include(t, "Animation_Direction").findall("definition/include")
        self.assertEqual([(i.findtext("param[@name='type']"), i.findtext("param[@name='reversible']")) for i in calls],
                         [(k, "true") for k in ("Visible", "WindowOpen", "Hidden", "WindowClose")])
        # pairs with a condition use these
        for name in ("Animation_Slide_In", "Animation_Slide_Out"): self.assertEqual(self.include(t, name).findtext("param[@name='reversible']"), "false")
        for name in ("SlideIn_Dialog", "SlideIn_Dialog_Left", "SlideIn_Dialog_Conditional", "Overlay_FadeIn"):
            for e in self.include(t, "Animation_" + name).find("definition").iter():
                if "fade" in (e.get("type"), e.get("effect")): self.assertEqual((e.get("tween"), e.get("easing")), ("sine", "out"), name)

    def test_the_ratings_fade_in_and_two_waits_are_gone(self):
        box = self.box(); self.ok(box.run("kodi-polish.sh")); rel = SKIN + "Includes_Info.xml"; first = box.text(rel)
        self.assertEqual(first.count('start="0" end="100" delay="300" time="150" tween="sine" easing="out" condition="![Window.IsVisible(home)'), 1)
        away = [c for c in re.findall(r'start="100" end="0" time="0" condition="(Window.IsVisible\(home\)[^"]*)" reversible="false"', first) if "IsUpdatingRatings" in c]
        back = re.findall(r'start="0" end="100" time="150" tween="sine" easing="out" condition="!\[(Window.IsVisible\(home\)[^"]*IsUpdatingRatings[^"]*)\]" reversible="false"', first)
        self.assertEqual(len(away), 1); self.assertEqual(away, back)      # one is the other's opposite
        # as 1.6.1 left it: away and back in one frame
        old = first.replace(away[0] + '" reversible="false"', away[0] + '"')
        old = (re.sub(r'<animation effect="fade" start="0" end="100" time="150"[^>]*IsUpdatingRatings[^>]*>Conditional</animation>', "", old)
               .replace('delay="300" time="150" tween="sine" easing="out"', 'delay="300" time="0"'))
        self.assertNotEqual(old, first); box.file(rel).write_bytes(old.encode()); self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), first)
        self.assertEqual([p.text for p in self.include(box.text(SKIN + "Includes_DialogInfo.xml"), "DialogInfo_Main_Group").iter("param") if p.get("name") == "delay"], ["0", "0"])
        self.assertEqual([p.text for p in self.include(box.text(SKIN + "Includes_Dialogs.xml"), "Dialog_Preview_Def").iter("param") if p.get("name") == "posx"], ["0", "0"])

    def test_moved_places_of_1_6_2_are_reported(self):
        box = self.box()
        for name, old, new in (("DialogNotification.xml", "<controls>", "<controls >"), ("DialogVolumeBar.xml", "<controls>", "<controls >"),
                               ("Includes_OSD.xml", '"posy">48<', '"posy">50<'),
                               ("Custom_1148_OSD_VideoStreams.xml", '"posy">48<', '"posy">50<'), ("Custom_1153_OSD_VideoInfoOverlayTop.xml", '"posy">48<', '"posy">50<'),
                               ("Custom_1143_OSD_NextOverlay.xml", 'delay="600"', 'delay="601"'),
                               ("Custom_1163_Dialog_CustomMenu.xml", 'time="0">WindowClose', 'time="1">WindowClose'),
                               ("Includes_Animations.xml", '<include name="Animation_Direction">', '<include name="Animation_Side">'),
                               ("Includes_Dialogs.xml", '<param name="posx">320<', '<param name="posx">321<')):
            box.edit(SKIN + name, old, new)
        box.edit(SKIN + "Includes_Animations.xml", 'delay="$PARAM[delay]">WindowOpen', 'delay="$PARAM[wait]">WindowOpen')
        out = self.ok(box.run("kodi-polish.sh")).stdout
        for what in ("the window of DialogNotification.xml", "the window of DialogVolumeBar.xml", "the player's panel in Includes_OSD.xml",
                     "the player's panel in Custom_1148_OSD_VideoStreams.xml",
                     "the player's panel in Custom_1153_OSD_VideoInfoOverlayTop.xml", "the next episode's card", "the genre menu's way out",
                     "the side menus' slide", "the picture beside a list of choices", "the dimming behind a dialog"):
            self.assertIn(what + " not found (skin changed)", out)

    def test_a_changed_skin_is_reported(self):
        box = self.box()
        for name, anchor in (("Info", "$PARAM[mainlogo_visible]"), ("DialogInfo", "<!-- Country -->"), ("Hubs", "$VAR[Label_WidgetContainer_400_Plot]")):
            p = box.file(SKIN + "Includes_%s.xml" % name)
            b = p.read_bytes()
            self.assertIn(anchor.encode(), b)
            p.write_bytes(b.replace(anchor.encode(), anchor.replace("i", "y").replace("o", "y").encode()))
        out = box.run("kodi-polish.sh").stdout
        for what in ("logo or ratings", "info screen's details", "plot box"):
            self.assertIn(what + " not found (skin changed)", out)

    def test_more_changed_anchors_are_reported(self):
        box = self.box()
        for name, old in (("Includes_Defaults.xml", "_fg_30</disabledcolor>"), ("Custom_1163_Dialog_CustomMenu.xml", '<param name="windowopen_delay">150</param>'),
                          ("Custom_1170_Dialog_HomeMenu.xml", "<include>Animation_Right_Delay</include>"), ("Includes_Views.xml", '<include name="View_Hint_Text">')):
            p = box.file(SKIN + name)
            b = p.read_bytes()
            self.assertIn(old.encode(), b, name)
            p.write_bytes(b.replace(old.encode(), old.replace("_", "-").replace("Delay", "Wait").encode()))
        out = box.run("kodi-polish.sh").stdout
        for what in ("disabled entries' colour", "genre menu's wait", "options menu's panel", "hint under a list"):
            self.assertIn(what + " not found (skin changed)", out)

    def test_the_last_changed_anchors_are_reported(self):
        box = self.box()
        for name, old in (("VideoOSD.xml", 'Window.IsVisible(1152)">WindowOpen'), ("Includes_Objects.xml", "main_fg_30"),
                          ("Includes_Colors.xml", '<variable name="ColorWatchedProgress">')):
            p = box.file(SKIN + name)
            b = p.read_bytes()
            self.assertIn(old.encode(), b, name)
            p.write_bytes(b.replace(old.encode(), old.replace("_", "-").replace("Window", "Dialog").replace("Watched", "Seen").encode()))
        out = box.run("kodi-polish.sh").stdout
        for what in ("player controls' fade", "page dots", "progress ring's track", "watched bar's colour"):
            self.assertIn(what + " not found (skin changed)", out)

    def test_the_a_to_z_bar_marks_its_letter_with_a_disc(self):
        box = self.box()
        cut = lambda t: t[t.index('<include name="View_Alphabet_Filter">'):t.index("<content>", t.index('<include name="View_Alphabet_Filter">'))]
        panel = lambda bar: bar[bar.index('<control type="panel"'):]
        size = lambda bar: re.findall(r"<(?:width|height|top|left|centerleft|centertop)>[^<]*<",
                                      panel(bar)[:panel(bar).index("<itemlayout")]) + re.findall(r'<(?:item|focused)layout [^>]*>', bar)
        disc = '<control type="image"><texture colordiffuse="$VAR[ColorHighlight]">common/circle.png</texture><width>38</width><height>38</height><centerleft>50%</centerleft><centertop>50%</centertop></control>'
        before = size(cut(box.text(SKIN + "Includes_Views.xml")))
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_Views.xml")
        bar = cut(t)
        # the bar is as big as it was, and its letters stand where they stood: a disc of 38 in the middle of a letter's 40 x 40, nothing else placed
        self.assertEqual(size(bar), before)
        self.assertEqual(before, ["<width>560<", "<centerleft>50%<", "<height>85<", '<itemlayout width="40" height="40">', '<focusedlayout width="40" height="40">'])
        letters = panel(bar)[panel(bar).index("<itemlayout"):]
        self.assertEqual(letters.count(disc), 1)
        self.assertEqual(re.findall(r"<(?:width|height|top|left|right|bottom|centerleft|centertop|textoffset[xy])>", letters.replace(disc, "")), [])
        self.assertEqual(letters.count("<align>center</align>"), letters.count('<control type="label">'))
        self.assertEqual(bar.count("common/circle.png"), 1)
        self.assertIn("<width>38</width><height>38</height>", bar)
        self.assertNotIn("Texture_Highlight_Scrollbar_H", bar)
        self.assertEqual(bar.count("<include>Color_SelectedText</include>"), 1)
        self.assertEqual(bar.count("main_fg_30"), 3)        # the letters out of focus, and the typed word, keep their colour
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Views.xml"), t)

    def test_a_moved_a_to_z_bar_is_reported(self):
        box = self.box()
        p = box.file(SKIN + "Includes_Views.xml")
        p.write_bytes(p.read_bytes().replace(b"<top>35</top>", b"<top>36</top>"))
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the A to Z bar's focus not found (skin changed)", out)
        self.assertNotIn(b"common/circle.png</texture><width>38</width>", p.read_bytes())     # no disc on top of the old mark

    def test_the_music_info_screen_builds_no_youtube_row(self):
        """The YouTube add-on has no key on the TV: an album's, artist's or song's info screen does not call it, films keep their trailers."""
        box = self.box()
        out = box.run("kodi-polish.sh").stdout
        self.assertNotIn("YouTube row not found", out)
        t = box.text(SKIN + "Includes_DialogInfo.xml")
        music = t[t.index('<include name="DialogInfo_MusicWidgets">'):t.index('<include name="DialogInfo_Onload">')]
        row = music[music.rindex('<include content="Widget_Info_Row"', 0, music.index("plugin.video.youtube")):]
        self.assertTrue(row.startswith('<include content="Widget_Info_Row" condition="false">'), row[:80])
        self.assertEqual(music.count('condition="false"'), 1)                                # the music screen's other rows stay
        self.assertEqual(t.count("plugin.video.youtube"), 1)
        self.assertIn("<content>$VAR[Path_VideoInfo_Trailers]</content>", t)                 # films' trailers (TMDb Helper) are untouched
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_DialogInfo.xml"), t)

    def test_a_moved_youtube_row_is_reported(self):
        box = self.box()
        p = box.file(SKIN + "Includes_DialogInfo.xml")
        p.write_bytes(p.read_bytes().replace(b'<param name="label">YouTube</param>', b'<param name="label">Youtube</param>'))
        self.assertIn("the music info screen's YouTube row not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn(b'condition="false"', p.read_bytes())

    def test_the_options_menu_ends_under_its_last_entry(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_DialogContextMenu.xml")
        self.assertEqual(t.count("forest-bloom-polish: menu height"), 1)
        self.assertEqual([t.count('<control type="grouplist" id="%d">' % (9940 + k)) for k in range(1, 10)], [1] * 8 + [0])
        self.assertEqual(t.count("Control.IsVisible(1040) | Control.IsVisible(10000)"), 1)          # every entry counted, once
        # a panel for each count, 1 to 9 entries; the longest ends 120 px over the edge
        self.assertEqual(t.count('<param name="subline">false</param>'), 9)
        self.assertNotIn('<param name="dialog_size">$PARAM[dialog_size]</param>\n                </include>', t)
        self.assertEqual([t.count("<top>20</top><bottom>%d</bottom>" % (1000 - 200 - 80 * rows)) for rows in range(1, 10)], [1] * 9)      # one entry ends at 360, nine at 1000
        self.assertIn("<visible>!Container(9941).HasNext</visible>", t)
        self.assertIn("<visible>Container(9942).HasNext + !Container(9943).HasNext</visible>", t)
        self.assertIn("<visible>Container(9948).HasNext</visible>", t)
        self.assertNotIn("base_fanart", t)                                       # the title's banner and the 160 px it took
        self.assertIn("<control type=\"group\"><top>20</top><bottom>60</bottom>\n                    <!-- Header -->", t)
        self.assertEqual(t.count('<include content="Dialog_Head"><param name="left">100</param>'), 1)     # the title lines up with the entries
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_DialogContextMenu.xml"), t)

    def unpatched_menu(self, box):
        p = box.file(SKIN + "Includes_DialogContextMenu.xml")
        if b"forest-bloom-polish: menu height" in p.read_bytes():       # the TV's copy is patched and kept none from before
            self.skipTest("the options menu on the TV is already patched")
        return p

    def test_a_moved_options_menu_is_reported(self):
        box = self.box()
        p = self.unpatched_menu(box)
        p.write_bytes(p.read_bytes().replace(b"<!-- Header -->", b"<!-- Head -->"))
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the options menu's panel not found (skin changed)", out)
        self.assertNotIn(b"Forest_MenuRows", p.read_bytes())         # no panels left without the list moved to fit them

    def test_a_moved_options_menu_title_is_reported(self):
        box = self.box()
        p = self.unpatched_menu(box)
        p.write_bytes(p.read_bytes().replace(b'<param name="label">$PARAM[header]</param>', b'<param name="label">$PARAM[title]</param>'))
        self.assertIn("the options menu's title not found (skin changed)", box.run("kodi-polish.sh").stdout)

    def test_the_genre_menu_ends_a_row_higher_with_an_arrow_for_more(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Custom_1163_Dialog_CustomMenu.xml")
        self.assertNotIn("dialog_w440_h820.png", t)
        self.assertEqual(t.count("dialog_w440_h740.png"), 2)        # 9 genres or more: the panel of 8, which the list scrolls in
        self.assertEqual(t.count("forest-bloom-polish: genre more"), 1)
        arrow = t[t.index("forest-bloom-polish: genre more"):]
        self.assertIn("arrows/arrow-menu-up.png</texture><visible>Container(450).HasNext</visible>", arrow)
        self.assertRegex(t, r"<top>20</top>\s*<bottom>100</bottom>\s*<include content=\"Animation_ConditionalFade\">")
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Custom_1163_Dialog_CustomMenu.xml"), t)

    def test_a_moved_genre_menu_is_reported(self):
        box = self.box()
        p = box.file(SKIN + "Custom_1163_Dialog_CustomMenu.xml")
        p.write_bytes(p.read_bytes().replace(b"dialog_w440_h820.png", b"dialog_w460_h820.png"))
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the genre menu's last rows not found (skin changed)", out)
        b = p.read_bytes()
        self.assertNotIn(b"genre more", b)              # the list keeps its 8 rows, as its panel does
        self.assertRegex(b, rb"<top>100</top>\s*<bottom>20</bottom>\s*<include content=\"Animation_ConditionalFade\">")

    def test_the_genre_menu_hangs_under_its_tab_and_ends_with_the_posters(self):
        box = self.box()
        rel = SKIN + "Custom_1163_Dialog_CustomMenu.xml"
        start = box.text(rel)
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(rel)
        self.assertEqual(t.count('<animation effect="slide" start="0" end="20" condition="![Window.IsVisible(Home)'), 1)       # panel 130 -> 160, the pill's left edge
        self.assertNotIn('end="-10"', t)
        self.assertEqual(t.count("forest-bloom-polish: genre left"), 1)
        # ends at 900, not 880
        self.assertRegex(t, r'h740\.png</param>\s*<param name="visible">Integer\.IsGreater\(Container\(450\)\.NumItems,8\)</param>\s*<param name="bottom">60</param>')
        # 8 genres: the list just fits
        self.assertRegex(t, r'h740\.png</param>\s*<param name="visible">Integer\.IsEqual\(Container\(450\)\.NumItems,8\)</param>\s*<param name="bottom">80</param>')
        arrow = t[t.index("forest-bloom-polish: genre more v2"):]
        self.assertTrue(arrow.startswith("forest-bloom-polish: genre more v2 --><centerleft>50%</centerleft><bottom>12</bottom>"))
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(rel), t)
        # a skin patched by 1.5.15 (the TV's) gets the same file, with one arrow
        arrow = re.search(r'<control type="image"><!-- forest-bloom-polish: genre more v2 -->.*?</control>', t).group(0)
        old, panel = re.subn(r'h820(\.png</param>\s*<param name="visible">Integer\.IsGreater\(Container\(450\)\.NumItems,7\)</param>\s*<param name="bottom">)0<',
                             r"h740\g<1>80<", start)
        old, rows = re.subn(r'(<top>100</top>\s*<bottom>)20(</bottom>\s*<include content="Animation_ConditionalFade">.*?</include>)',
                            lambda m: m.group(1) + "100" + m.group(2) + arrow.replace("genre more v2", "genre more").replace("<bottom>12<", "<bottom>22<"), old, flags=re.S)
        self.assertEqual((panel, rows), (1, 1))
        box.file(rel).write_bytes(old.encode())
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(rel), t)

    def test_a_moved_genre_menu_edge_is_reported(self):
        box = self.box()
        p = box.file(SKIN + "Custom_1163_Dialog_CustomMenu.xml")
        p.write_bytes(p.read_bytes().replace(b'start="0" end="-10"', b'start="0" end="-12"'))
        self.assertIn("the genre menu's left edge not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn(b"genre left", p.read_bytes())

    def test_the_options_menu_ends_on_the_screens_edge(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        rel = SKIN + "Includes_DialogContextMenu.xml"
        t = box.text(rel)
        menu = ET.fromstring(t.encode()).find("include[@name='Dialog_ContextMenu']/definition")
        group = next(g for g in menu.findall("control") if g.findtext("include") == "$PARAM[dialog_size]")
        self.assertEqual(group.findtext("right"), "40")         # the first <right> counts: the panel's 1880 -> 1840
        self.assertEqual(t.count("forest-bloom-polish: menu edge"), 1)
        bar = ET.fromstring(t.encode()).find("include[@name='Dialog_ContextMenu_BodyContent']/definition")
        scroll = next(g for g in bar.iter("control") if g.find("include[@content='Dialog_Scrollbar']") is not None)
        self.assertEqual(scroll.findtext("right"), "-10")      # in the gap between the entries (1820) and the panel's edge (1840)
        inc = scroll.find("include[@content='Dialog_Scrollbar']")
        self.assertEqual(inc.findtext("include"), "Texture_Scrollbar_SliderBar_V")
        self.assertEqual(inc.find("texturesliderbackground").get("colordiffuse"), "$VAR[Color_DialogBorder]")
        self.assertIsNone(inc.find("param[@name='showonepage']"))     # the skin's own false: hidden while all fits
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(rel), t)

    def test_a_moved_options_menu_edge_is_reported(self):
        box = self.box()
        p = box.file(SKIN + "Includes_DialogContextMenu.xml")
        p.write_bytes(p.read_bytes().replace(b"<include>$PARAM[dialog_size]</include>", b"<include>$PARAM[size]</include>")
                      .replace(b"<onleft>996</onleft>", b"<onleft>995</onleft>"))
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the options menu's right edge not found (skin changed)", out)
        self.assertIn("the options menu's scrollbar not found (skin changed)", out)
        self.assertNotIn(b"menu edge", p.read_bytes())

    def test_the_hint_moves_only_inside_its_own_include(self):
        box = self.box()
        p = box.file(SKIN + "Includes_Views.xml")
        other = '<include name="Forest_Test_Other"><param name="centerbottom">-50</param></include>'
        p.write_bytes(p.read_bytes().replace(b"</includes>", other.encode() + b"\n</includes>"))
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_Views.xml")
        self.assertIn(other, t)
        hint = t[t.index('<include name="View_Hint_Text">'):]
        self.assertIn('<param name="centerbottom">-16</param>', hint[:hint.index("<include name=", 10)])

    def test_the_seasons_row_shows_five_seasons(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_Views_Combined.xml")
        row = t[t.index('<include name="View_Combined_List_Horz">'):]
        row = row[:row.index("<include name=", 10)]
        self.assertEqual(row.count('<param name="list_w">1000</param><param name="five">true</param><param name="list_move">4</param>'), 1)
        self.assertEqual(t.count('<param name="five">'), 1)                  # only that row
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Views_Combined.xml"), t)    # a second run changes nothing
        # a skin patched before the list stopped short of its fifth pill gets the new row, not a second one
        box.edit(SKIN + "Includes_Views_Combined.xml", '<param name="list_move">4</param>', "")
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Views_Combined.xml"), t)

    def test_a_loading_row_shows_grey_tiles(self):
        """the skin's own stand-in tiles while the row says it is loading, not while it only has no cards; only in the rows"""
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            self.assertNotIn("(skin changed)", self.ok(box.run(script)).stdout)
            t = box.text(SKIN + "Includes_Widgets.xml")
            ET.parse(box.file(SKIN + "Includes_Widgets.xml"))
            self.assertEqual(t.count("forest-bloom-polish: stand-in tiles while a row loads"), 1, script)
            self.assertNotIn("no stand-in tiles", t)
            busy = t[t.index('<include name="Widget_Busy">'):t.index('<include name="_Widget_Row">')]
            self.assertIn('<param name="tiles">false</param>', busy)                # the other lists that use them keep none
            self.assertIn("</animation><visible>$PARAM[tiles]</visible>", busy)
            self.assertIn("</control>\n    </definition>\n    </include>", busy)
            label = t[t.index('<include name="Widget_Label">'):]
            self.assertIn('<param name="tiles">Container($PARAM[id]).IsUpdating</param>', label[:label.index("<include name=", 10)])
            self.assertEqual(t.count("$PARAM[tiles]"), 1)
            self.ok(box.run(script))
            self.assertEqual(box.text(SKIN + "Includes_Widgets.xml"), t)          # a second run changes nothing
            # a skin patched by 1.5.15, which hid the tiles everywhere, gets them back in the rows
            stand_in = '<effect type="fade" start="0" end="100" time="200" delay="200" />\n                </animation>'
            older = self.box()
            older.edit(SKIN + "Includes_Widgets.xml", stand_in, stand_in + "<visible>false</visible><!-- forest-bloom-polish: no stand-in tiles -->")
            self.ok(older.run(script))
            self.assertEqual(older.text(SKIN + "Includes_Widgets.xml").replace(older.tmp.name, box.tmp.name), t)

    def test_moved_stand_in_tiles_are_reported(self):
        box = self.box()
        box.edit(SKIN + "Includes_Widgets.xml", "$PARAM[busy_visible]</param>\n                    <param name=\"include\">",
                 "$PARAM[busy_shown]</param>\n                    <param name=\"include\">")
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the rows' stand-in tiles not found (skin changed)", out)
        t = box.text(SKIN + "Includes_Widgets.xml")
        self.assertNotIn("$PARAM[tiles]", t)
        self.assertEqual(t.count("<visible>false</visible><!-- forest-bloom-polish: no stand-in tiles -->"), 1)    # hidden, as before

    def test_a_tab_with_one_row_has_no_bar_of_row_names(self):
        one = "<visible>!Integer.IsEqual(Container($PARAM[id]).NumItems,1)</visible><!-- forest-bloom-polish: one row, no bar -->"
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            self.assertNotIn("(skin changed)", self.ok(box.run(script)).stdout)
            t = box.text(SKIN + "Includes_Hubs.xml")
            ET.parse(box.file(SKIN + "Includes_Hubs.xml"))
            self.assertEqual(t.count(one), 1, script)
            bar = t[t.index('<include name="Hub_Submenu_List_Definition_Content">'):]
            self.assertIn("NumItems,0)</visible>" + one + "\n    </include>", bar[:bar.index("<include name=", 10)])
            self.ok(box.run(script))
            self.assertEqual(box.text(SKIN + "Includes_Hubs.xml"), t)              # a second run changes nothing
        box = self.box()
        for r in box.start(): self.ok(r)
        self.assertEqual(box.text(SKIN + "Includes_Hubs.xml").count(one), 1)      # kept through the other scripts at a start
        box = self.box()
        box.edit(SKIN + "Includes_Hubs.xml", "!Integer.IsEqual(Container($PARAM[id]).NumItems,0)</visible>\n    </include>",
                 "Integer.IsGreater(Container($PARAM[id]).NumItems,0)</visible>\n    </include>")
        out = box.run("kodi-polish.sh").stdout
        self.assertIn("the bar of row names not found (skin changed)", out)
        self.assertNotIn("one row, no bar", box.text(SKIN + "Includes_Hubs.xml"))

    def test_the_seasons_bar_starts_at_the_screen_edge(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_Views_Combined.xml")
        bar = t[t.index('<include name="View_Combined_List_Horz_Selector_Content">'):]
        bar = bar[:bar.index("<include name=", 10)]
        self.assertRegex(bar, r"<onright>\$PARAM\[id\]2</onright>\s*<left>60</left>\s*<centerbottom>100</centerbottom>")      # 60 + the pill's 20 = x 80
        self.assertNotIn("<left>40</left>", bar)
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Views_Combined.xml"), t)

    def test_the_seasons_bar_asks_for_its_arrows(self):
        box = self.box()
        self.assertNotIn("(skin changed)", self.ok(box.run("kodi-polish.sh")).stdout)
        t = box.text(SKIN + "Includes_Views_Combined.xml")
        row = t[t.index('<include name="View_Combined_List_Horz">'):]
        row = row[:row.index("<include name=", 10)]
        self.assertEqual(row.count('<param name="list_move">4</param><param name="more">true</param>'), 1)
        self.assertEqual(t.count('<param name="more">'), 1)                    # only that bar
        ET.fromstring(t.encode())
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Views_Combined.xml"), t)
        box.edit(SKIN + "Includes_Views_Combined.xml", '<param name="more">true</param>', "")
        box.edit(SKIN + "Includes_Views_Combined.xml", '<param name="detailed">true</param>', '<param name="detail">true</param>')
        self.assertIn("the seasons bar's names not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn('<param name="more">', box.text(SKIN + "Includes_Views_Combined.xml"))

    def test_the_words_under_a_lists_icons_are_bigger_only_there(self):
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        info, views = box.text(SKIN + "Includes_DialogInfo.xml"), box.text(SKIN + "Includes_Views.xml")
        hint = info[info.index('<include name="DialogInfo_Button_HintLabel">'):]
        hint = hint[:hint.index("</include>")]
        self.assertIn('<param name="font">font_hint</param><param name="offsety">84</param>', hint)     # the old look, for its other uses
        self.assertIn("<font>$PARAM[font]</font>", hint)
        self.assertIn("<textoffsety>$PARAM[offsety]</textoffsety>", hint)
        self.assertNotIn("font_hint</font>", hint)
        button = info[info.index('<include name="DialogInfo_Button">'):]
        self.assertIn('<param name="include_hintlabel">false</param><param name="hint_font">font_hint</param><param name="hint_offsety">84</param>',
                      button[:button.index("<definition>")])
        self.assertEqual(info.count('<param name="font">$PARAM[hint_font]</param><param name="offsety">$PARAM[hint_offsety]</param>'), 1)
        bar = views[views.index('<include name="View_Sorting_Buttons">'):]
        bar = bar[:bar.index("<include name=", 10)]
        self.assertEqual(bar.count('<param name="hint_font">font_mini</param><param name="hint_offsety">80</param>'), 12)       # every button there
        self.assertEqual(views.count("hint_font"), 12)                                                                        # and nowhere else
        for f in ("Includes_DialogInfo.xml", "Includes_Views.xml"):
            ET.fromstring(box.text(SKIN + f).encode())
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual((box.text(SKIN + "Includes_DialogInfo.xml"), box.text(SKIN + "Includes_Views.xml")), (info, views))

    def test_a_moved_seasons_bar_or_hint_is_reported(self):
        box = self.box()
        for name, old, new in (("Includes_Views_Combined.xml", rb"(<onright>\$PARAM\[id\]2</onright>\s*)<left>40</left>", rb"\1<left>45</left>"),
                               ("Includes_DialogInfo.xml", rb"<textoffsety>84</textoffsety>", b"<textoffsety>86</textoffsety>"),
                               ("Includes_Views.xml", rb'<include name="View_Sorting_Buttons">', b'<include name="View_Sort_Buttons">')):
            p = box.file(SKIN + name)
            b, n = re.subn(old, new, p.read_bytes(), count=1)
            self.assertEqual(n, 1, name)
            p.write_bytes(b)
        out = box.run("kodi-polish.sh").stdout
        for what in ("the seasons bar", "the buttons' hint words", "the icons at the foot of a list"):
            self.assertIn(what + " not found (skin changed)", out)
        self.assertNotIn("$PARAM[hint_font]", box.text(SKIN + "Includes_DialogInfo.xml"))       # none of it, so the words keep a font

    def test_a_scrolled_row_shows_no_poster_at_the_left_edge(self):
        """The skin draws one poster past each end of a row: scrolled right, 40 px of it stood at the screen's left edge.
        The row starts at x 40 now and draws nothing left of it; every row style keeps its posters at x 80"""
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        rel = SKIN + "Includes_Widgets.xml", SKIN + "Includes_Lists.xml"
        widgets, lists = before = [box.text(r) for r in rel]
        content = next(i for i in ET.fromstring(widgets.encode()).iter("include") if i.get("name") == "Widget_Content")
        row = next(i for i in content.iter("include") if i.get("content") == "$PARAM[include]")
        self.assertEqual([p.text for p in row.findall("param") if p.get("name") == "offset_x"], ["40"])
        self.assertEqual(row.findtext("left"), "40")
        styles = [i for i in ET.fromstring(lists.encode()).iter("include") if re.fullmatch(r"List_\w+_Row", i.get("name") or "")]
        for style in styles:
            core = [i for i in style.iter("include") if i.get("content") in ("List_Core", "_List_Card_Row")]
            if core:
                with self.subTest(row=style.get("name")):
                    self.assertIn("offset_x", [p.get("name") for p in core[0].findall("param")])      # the 40, or the skin's own 80 elsewhere
        self.assertEqual(lists.count('<param name="offset_y">$PARAM[offset_y]</param><param name="offset_x">$PARAM[offset_x]</param>'), 3)
        out = box.run("kodi-polish.sh").stdout
        self.assertNotIn("(skin changed)", out)
        self.assertEqual([box.text(r) for r in rel], before)                  # a second run changes nothing

    def test_a_moved_row_edge_is_reported(self):
        box = self.box()
        box.edit(SKIN + "Includes_Widgets.xml", "<top>$PARAM[widgettop]</top>", "<top>widget_items_t</top>")
        box.edit(SKIN + "Includes_Lists.xml", '<include name="List_Gallery_Row">', '<include name="List_Wall_Row">')
        out = box.run("kodi-polish.sh").stdout
        for what in ("rows' left edge", "banner rows"):
            self.assertIn(what + " not found (skin changed)", out)

    def test_search_ticks_and_music(self):
        """Search letters in three rows of nine, half-typed words not kept, cream ticks, the song's name as the big line."""
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        names = "Includes_Search", "Includes_Colors", "Custom_1151_OSD_MusicInfoOverlay", "Includes_Info"
        read = lambda: [box.text(SKIN + n + ".xml") for n in names]
        search, colors, music, info = before = read()
        self.assertEqual(search.count("common/circle.png"), 2)
        self.assertIn('layout width="64"', search)
        self.assertIn("index(1)) + ControlGroup(5000).HasFocus()", search)
        self.assertIn('"ColorWatchedProgress"><value>fff3f1ea</value></variable>', colors)
        self.assertEqual(music.count('"top_label">$INFO[MusicPlayer.Title]<'), 2)
        self.assertNotIn("280,280", music)
        self.assertEqual(info.count("Player.HasVideo + Control.HasFocus(300)"), 1)
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(read(), before)

    def test_the_song_stays_on_its_screen(self):
        """Kodi takes cover and name away after some seconds: with no visualisation behind them, as on a new Kodi, the screen was black. They stay, and nothing burns in"""
        rel = SKIN + "Custom_1151_OSD_MusicInfoOverlay.xml"; box = self.box(); self.ok(box.run("kodi-polish.sh")); t = box.text(rel); root = ET.fromstring(t.encode())
        shown = lambda rule, **on: eval(re.sub(r"[\w.]+(?:\([\w().]+\))?", lambda m: str(on.get(re.split(r"[.(]", m[0])[0] + "_" + re.split(r"[.(]", m[0])[1], False)), rule).replace("[", "(").replace("]", ")").replace("+", " and ").replace("|", " or ").replace("!", " not "))
        rule = root.findall("visible")[0].text
        for on, there in ((dict(Player_ShowInfo=True), True), (dict(Player_HasAudio=True), True), (dict(Player_HasAudio=True, Visualisation_Enabled=True), False), (dict(Window_IsActive=True), True), ({}, False)):
            self.assertEqual(bool(shown(rule, **on)), there, on)
        alone = "Player.HasAudio + !Visualisation.Enabled + !Window.IsVisible(DialogSeekBar.xml) + "; moves = [a for a in root.iter("animation") if (a.get("condition") or "").startswith(alone)]
        self.assertEqual([(a.get("effect"), a.get("end")) for a in moves], [("fade", "55"), ("slide", "28,0"), ("slide", "0,24")]); self.assertTrue(moves[0].get("condition").endswith("System.IdleTime(300)"))
        stands = {tuple(str(m % 10) in re.findall(r"\(mm\),(\d)\)", a.get("condition")) for a in moves[1:]) for m in range(10)}; self.assertEqual(len(stands), 4)          # four places, none of them for long
        self.ok(box.run("kodi-polish.sh")); self.assertEqual(box.text(rel), t)
        box = self.box(); box.edit(rel, "<visible>Player.ShowInfo | ", "<visible>Player.ShowInfo |  "); said = self.ok(box.run("kodi-polish.sh")).stdout; self.assertIn("it goes black after some seconds", said)

    def test_the_recent_searches_stand_beside_the_keys(self):
        """One press left of the letters while nothing is typed, and only with a Fen Light that has the list."""
        box = self.box(); search, paths = SKIN + "Includes_Search.xml", SKIN + "Includes_Paths.xml"
        self.ok(box.run("kodi-polish.sh"))
        self.assertNotIn("Forest_RecentSearches", box.text(search)); self.assertNotIn('"!Window.IsVisible(1185)"', box.text(paths))
        module = box.file("plugin.video.fenlight/resources/lib/modules/recent_searches.py"); module.parent.mkdir(parents=True, exist_ok=True); module.write_bytes(b"")
        self.ok(box.run("kodi-polish.sh")); t = box.text(search); root = ET.fromstring(t.encode())
        self.assertEqual(t.count("Forest_RecentSearches"), 2)                      # the list, and its one place in the window
        panel = next(i for i in root.findall("include") if i.get("name") == "Search_Panel")
        self.assertEqual([(i.get("content") or i.text) for i in panel.findall("include")], ["Dialog_Dim_Overlay", "Forest_RecentSearches"])       # over the dimmed page
        recent = next(c for c in root.iter("control") if c.get("id") == "9995")
        content = recent.find("content")
        self.assertEqual((content.get("limit"), content.text), ("8", "plugin://plugin.video.fenlight/?mode=search.recent&reload=$INFO[Skin.String(SearchHistory)]"))
        self.assertNotIn("NumItems", " ".join(v.text for v in recent.findall("visible")))      # a list that hides itself while empty never loads
        self.assertEqual(recent.findtext("onright"), "9992")
        for keys in ("9992", "9994"):
            left = [(a.get("condition"), a.text) for a in next(c for c in root.iter("control") if c.get("id") == keys).findall("onleft") if a.text != "noop"]
            typed = "Window.IsVisible(1185) + String.IsEmpty(Control.GetLabel(9099).index(1))"
            self.assertEqual(left, [(typed + " + Integer.IsGreater(Container(9995).NumItems,0)", "SetFocus(9995)"), ("![%s]" % typed, "SetFocus(5000)")], keys)
        self.assertNotIn("<ondown>SetFocus(9993,0,absolute)</ondown>", t)             # empty until something is typed: Down stops on the button above it
        none = "Window.IsVisible(1185) + Integer.IsEqual(Container(9993).NumItems,0)"
        # from the start without the list; the button's own leads to itself
        self.assertEqual((t.count('<ondown condition="![%s]">SetFocus(9993,0,absolute)</ondown>' % none), t.count('<ondown condition="%s">SetFocus(5098)</ondown>' % none)), (3, 3))
        self.assertIn('<value condition="!Window.IsVisible(1185)">plugin://script.skinvariables/?info=get_split_string', box.text(paths))      # not under the keys as well
        once = box.files(); self.ok(box.run("kodi-polish.sh")); self.assertSameFiles(once, box.files())
        other = self.box(); shutil.copytree(module.parents[3], other.file("plugin.video.fenlight"), dirs_exist_ok=True)
        other.edit(search, '<include name="Search_Panel_Autocomplete">', '<include name="Search_Panel_Other">')
        self.assertIn("the recent searches stay under them", other.run("kodi-polish.sh").stdout)
        self.assertNotIn("Forest_RecentSearches", other.text(search)); self.assertNotIn('"!Window.IsVisible(1185)"', other.text(paths))

    def test_no_question_about_trakt_at_every_title_page(self):
        """A newer TMDb Helper asks to install its module for Trakt when the skin wants the comments; the one the theme was made for has no such module."""
        box = self.box(); paths = SKIN + "Includes_Paths.xml"; self.ok(box.run("kodi-polish.sh")); self.assertNotIn("sync.trakt", box.text(paths))
        module = box.file("plugin.video.themoviedb.helper/resources/tmdbhelper/lib/sync/providers/catalog.py")
        module.parent.mkdir(parents=True, exist_ok=True)
        module.write_bytes(b"")
        self.ok(box.run("kodi-polish.sh")); wanted = next(v for v in ET.fromstring(box.text(paths).encode()).iter("variable") if v.get("name") == "Path_VideoInfo_OnlineComments")
        self.assertEqual((wanted[0].get("condition"), wanted[0].text), ("!System.HasAddon(script.module.tmdbhelper.sync.trakt)", "special://skin/extras/playlists/Null.xsp"))
        once = box.files(); self.ok(box.run("kodi-polish.sh")); self.assertSameFiles(once, box.files())
        module.unlink(); self.ok(box.run("kodi-polish.sh")); self.assertNotIn("sync.trakt", box.text(paths))

    def landscape_tile(self, t):
        tile = t[t.index('<include name="Layout_Landscape">'):]
        return tile[:tile.index("</definition>")]

    def test_the_badge_sits_inside_a_landscape_tile(self):
        """The watched badge on an episode tile: inside its lower right corner, with the focus on it too; other tiles keep the skin's place."""
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        objects, layouts = box.text(SKIN + "Includes_Objects.xml"), box.text(SKIN + "Includes_Layouts.xml")
        badge = objects[objects.index('<include name="Object_Indicator">'):]
        badge = badge[:badge.index("</include>")]
        self.assertIn('<param name="badge_centerbottom">0</param><param name="badge_right">25</param><param name="badge_size">64</param>', badge)
        self.assertIn("<centerbottom>$PARAM[badge_centerbottom]</centerbottom>", badge)
        self.assertNotIn("<width>64</width>", badge)
        focus = objects[objects.index('<include name="Object_SelectBox">'):]
        focus = focus[:focus.index("</definition>")]
        self.assertIn('condition="$PARAM[indicator]"><param name="badge_centerbottom">$PARAM[badge_centerbottom]</param>', focus)
        inside = '<param name="badge_centerbottom">32</param><param name="badge_right">-2</param><param name="badge_size">68</param>'
        self.assertEqual(self.landscape_tile(layouts).count(inside), 2)        # the tile, and the tile with the focus
        self.assertEqual(layouts.count(inside), 4)                            # and on a poster, nowhere else
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual((box.text(SKIN + "Includes_Objects.xml"), box.text(SKIN + "Includes_Layouts.xml")), (objects, layouts))

    def test_a_photo_fills_a_landscape_tile(self):
        """An episode's 4:3 picture fills its 16:9 tile; an icon or a poster there is still shown whole."""
        box = self.box()
        self.ok(box.run("kodi-polish.sh"))
        t = box.text(SKIN + "Includes_Layouts.xml")
        tile = self.landscape_tile(t)
        self.assertEqual(tile.count("forest-bloom-polish: tile fill"), 1)
        self.assertEqual(tile.count('<param name="aspectratio">keep</param>'), 1)
        self.assertEqual(tile.count('<param name="aspectratio">scale</param>'), 2)  # the photo, and the detailed tile as before
        self.assertIn("!String.IsEqual($PARAM[listitem].Art(thumb),$PARAM[listitem].Art(tvshow.poster))", tile)
        self.assertEqual(t.count("forest-bloom-polish: tile fill"), 1)
        self.ok(box.run("kodi-polish.sh"))
        self.assertEqual(box.text(SKIN + "Includes_Layouts.xml"), t)

    def test_a_square_tile_in_focus_keeps_its_panel_under_the_frame(self):
        """An album in focus on Home's Music tab was a green tile. It keeps its dark panel and its cream disc, and has
        the frame a poster in focus has: the same object, 3 px out and 3 px in, in the highlight colour."""
        rel = SKIN + "Includes_Layouts.xml"
        cut = lambda t, name: t[t.index('<include name="%s">' % name):t.index("</definition>", t.index('<include name="%s">' % name))]
        fill = re.compile(r'<include content="Object_Control" condition="([^"]*)">(?:<!--[^>]*-->)?\s*<param name="control">image</param>\s*<include>Texture_Box_Highlight_V</include>')
        disc = re.compile(r'<include content="Object_Layout_Image_Icon">\s*<param name="selected">([^<]*)</param>')
        frame = '<include content="Object_SelectBox" condition="$PARAM[selected]">'
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            skins = cut(box.text(rel), "Layout_Square")
            self.assertEqual((fill.findall(skins), disc.findall(skins)), (["$PARAM[selected]"], ["$PARAM[selected]"]))
            self.assertNotIn("square tile's highlight not found", self.ok(box.run(script)).stdout)
            t = box.text(rel)
            ET.parse(box.file(rel))
            square, poster = cut(t, "Layout_Square"), cut(t, "Layout_Poster")
            self.assertEqual(fill.findall(square), ["false"], script)                # the green fill is not built
            self.assertEqual(disc.findall(square), ["false"], script)                # and the disc keeps the colour it has out of focus
            self.assertIn('<include content="Object_ItemBack">', square)             # the dark panel, as out of focus
            # the frame is the poster's own, drawn after the picture in both
            self.assertEqual((square.count(frame), poster.count(frame)), (1, 1))
            self.assertLess(square.index("Object_Layout_Image_Icon"), square.index(frame))
            ring = box.text(SKIN + "Includes_Objects.xml")
            ring = ring[ring.index('<include name="Object_SelectBox">'):]
            ring = ring[:ring.index("</definition>")]
            self.assertTrue(re.search(r'<param name="pad">-3</param></include>.*?<include>Texture_SelectBox_Thin</include>', ring, re.S))
            # a poster's fill stays (its picture covers it), and so does every other tile's
            self.assertEqual(fill.findall(poster), ["$PARAM[selected]"])
            self.assertEqual(len(fill.findall(t)), len(fill.findall(box.text(rel + ".pre-episodes"))))
            self.assertEqual(t.count("forest-bloom-polish: square ring"), 1)
            self.ok(box.run(script))
            self.assertEqual(box.text(rel), t)                                       # a second run changes nothing

    def test_a_moved_square_tile_is_reported(self):
        rel = SKIN + "Includes_Layouts.xml"
        box = self.box()
        box.edit(rel, '<include name="Layout_Square">', '<include name="Layout_Squares">')
        self.assertIn("the square tile's highlight not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn("square ring", box.text(rel))
        # the disc's colour is not where it was: the fill stays too, or the disc could be dark on the dark panel
        box = self.box()
        skins = box.file(rel).read_bytes()
        moved = re.sub(rb'(<include content="Object_Layout_Image_Icon">\s*)<param name="selected">\$PARAM\[selected\]</param>\s*', rb"\1", skins, count=1)
        self.assertNotEqual(moved, skins)
        box.file(rel).write_bytes(moved)
        self.assertIn("the square tile's highlight not found (skin changed)", box.run("kodi-polish.sh").stdout)
        self.assertNotIn("square ring", box.text(rel))
        self.assertNotIn('condition="false">', box.text(rel))

    MUSIC_PAGE = "DialogMusicInfo", "Includes_DialogInfo", "Includes_Info"

    def test_the_music_info_screen_follows_the_film_page(self):
        """An album, artist or song: its name may use the column (1120 px, the film page's title), the name and the plot are
        as high as their text, the facts and ratings lines take room only with something in them, so the buttons follow the
        text; the Play pill starts at x 80 and is the film page's (208 wide, disc 15 in, word 78 in)."""
        params = lambda node: {p.get("name"): p.text for p in node.findall("param")}
        named = lambda root, name: next(i for i in root.iter("include") if i.get("name") == name)
        asks = "titlewidth", "titleautoheight", "adapative", "facts", "rated"
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            self.assertNotIn("(skin changed)", self.ok(box.run(script)).stdout)
            read = lambda: [box.text(SKIN + n + ".xml") for n in self.MUSIC_PAGE]
            before = read()
            page, dialog, info = [ET.fromstring(t.encode()) for t in before]
            panels = [i for i in page.iter("include") if i.get("content") == "DialogInfo_Info_Group"]
            self.assertEqual(len(panels), 2, script)                                  # the usual layout and the Flix one
            for panel in panels:
                with self.subTest(script=script, layout=panel.get("condition")):
                    have = params(panel)
                    self.assertEqual([have.get(n) for n in asks[:3]], ["1120", "true", "true"])
                    # the album's name counts for a song or a music video only, as on the skin's line; the year for all
                    self.assertRegex(have["facts"],
                                     r"^\[\[String\.IsEqual\(ListItem\.DBType,song\) \| String\.IsEqual\(ListItem\.DBType,musicvideo\) \|[^\]]*\] \+ \[!String\.IsEmpty\(ListItem\.Album\) \|[^\]]*\]\] \| !String\.IsEmpty\(ListItem\.Year\) \| ")
                    self.assertEqual(have["facts"].count("ListItem.Album"), 1)
                    self.assertIn("!String.IsEmpty(ListItem.Rating)", have["rated"])
            # the asks reach the panel, and a page that asks for nothing keeps the skin's own values
            group = named(dialog, "DialogInfo_Info_Group")
            panel = next(i for i in group.iter("include") if i.get("content") == "Info_Panel" and "person)" in i.get("condition", "") and i.get("condition").startswith("!"))
            self.assertEqual([params(panel).get(n) for n in asks], ["$PARAM[%s]" % n for n in asks])
            self.assertEqual([n for n in asks if n in params(group)], [])
            self.assertNotIn('<param name="facts">', box.text(SKIN + "DialogVideoInfo.xml"))
            panel = named(info, "Info_Panel")
            self.assertEqual((params(panel)["facts"], params(panel)["rated"]), ("true", "true"))
            rules = [[v.text for v in g.findall("visible")] for g in panel.iter("control")]
            self.assertEqual(sum("$PARAM[facts]" in r for r in rules), 2)             # the facts line, and the 12 px of air over it
            self.assertEqual(sum("$PARAM[rated]" in r for r in rules), 1)
            for r in rules:
                if "$PARAM[facts]" in r or "$PARAM[rated]" in r: self.assertIn("$PARAM[details]", r)      # the skin's own rule still counts
            # the Play pill
            row = named(dialog, "_DialogInfo_MusicDetails")
            bar = next(g for g in row.iter("control") if g.find("control") is not None and g.find("control").get("id") == "9000")
            self.assertEqual((bar.findtext("left"), bar.findtext("height")), ("40", "80"))      # 40 + the panel's 40 = x 80; 80 high as before
            play = next(i for i in bar.iter("include") if i.get("content") == "DialogInfo_Button_Expansion")
            have = params(play)
            self.assertEqual([have.get(n) for n in ("width", "icon_left", "label_left", "label_right")], ["208", "-25", "103", "20"])
            # the skin puts the disc 40 px and the word label_left right of icon_left: 15 and 78 from the pill's edge, the film page's.
            # The word's box ends label_right before the pill's: 110 px, and "Browse" is 88
            self.assertEqual((int(have["icon_left"]) + 40, int(have["icon_left"]) + int(have["label_left"])), (15, 78))
            button = named(dialog, "DialogInfo_Button_Expansion")
            self.assertEqual([params(button).get(n) for n in ("width", "icon_left", "label_left", "label_right")], ["288", "-20", "120", "40"])
            labels = [c for c in button.iter("control") if c.get("type") == "label" and c.findtext("left") == "$PARAM[label_left]"]
            self.assertEqual([c.findtext("right") for c in labels], ["$PARAM[label_right]"] * 2)
            self.assertNotIn("<left>120</left>", ET.tostring(button, encoding="unicode"))
            self.assertEqual(before[1].count('<param name="label_left">'), 2)         # the film and show pages' buttons keep the skin's
            self.ok(box.run(script))
            self.assertEqual(read(), before)                                          # a second run changes nothing

    def test_a_music_page_without_a_cover_shows_the_default_icon(self):
        """Its art box was an empty panel: the item's default icon in the middle of it, grey, and the skin's own picture hidden then."""
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            self.ok(box.run(script))
            t = box.text(SKIN + "Includes_DialogInfo.xml")
            root = ET.fromstring(t.encode())
            art = [i for i in root.iter("include") if i.get("content") == "Object_BigPoster" and any(p.text == "diffuse/square_w560_h560.png" for p in i.findall("param"))]
            self.assertEqual(len(art), 1, script)
            icon = art[0].find("control")
            when = icon.findtext("visible")
            self.assertEqual((icon.get("type"), icon.findtext("centerleft"), icon.findtext("centertop"), icon.findtext("width"),
                             icon.findtext("height"), icon.findtext("aspectratio")),
                             ("image", "50%", "50%", "436", "436", "keep"))
            # the grey of the row names, not the highlight
            self.assertEqual((icon.find("texture").get("colordiffuse"), icon.find("texture").text), ("main_fg_30", "$VAR[Forest_NoCover]"))
            self.assertIn("String.IsEmpty(ListItem.Art(poster))", when)
            self.assertIn("String.StartsWith(ListItem.Icon,Default)", when)
            self.assertEqual(next(p.text for p in art[0].findall("param") if p.get("name") == "icon_visible"), "![%s]" % when)      # one or the other, never both
            names = [v for v in root.iter("variable") if v.get("name") == "Forest_NoCover"]
            self.assertEqual(len(names), 1)
            self.assertEqual([v.text for v in names[0]], ["$INFO[ListItem.Icon]", "DefaultArtist.png", "DefaultAlbumCover.png"])
            self.assertIsNone(names[0][-1].get("condition"))
            # the skin's box still takes what is put in it, between its panel and its picture
            poster = box.text(SKIN + "Includes_Objects.xml")
            poster = poster[poster.index('<include name="Object_BigPoster">'):]
            poster = poster[:poster.index("</definition>")]
            self.assertLess(poster.index("common/box.png"), poster.index("<nested />"))
            self.assertIn("<visible>$PARAM[icon_visible]</visible>", poster[poster.index("<nested />"):])
            self.ok(box.run(script))
            self.assertEqual(box.text(SKIN + "Includes_DialogInfo.xml"), t)

    def test_a_moved_music_page_is_reported(self):
        moves = (("DialogMusicInfo", '<param name="extended_include">DialogInfo_MusicDetails</param>', '<param name="extended_include">DialogInfo_Music</param>',
                  "the music info screen's panel", "music page"),
                 ("Includes_DialogInfo", '<include content="Info_Panel" condition="!String.IsEqual(ListItem.Property(tmdb_type),person)">',
                     '<include content="Info_Panel" condition="!String.IsEqual(ListItem.DBType,person)">',
                  "the info screens' panel", "page asks"),
                 ("Includes_DialogInfo", "<param name=\"diffuse\">diffuse/square_w560_h560.png</param>", "<param name=\"diffuse\">diffuse/square_w600_h600.png</param>",
                  "the music info screen's art box", "no cover"),
                 ("Includes_DialogInfo", '<include name="_DialogInfo_MusicDetails">', '<include name="_DialogInfo_Music">', "the music info screen's Play button", "play pill"),
                 ("Includes_DialogInfo", '<param name="icon_left">-20</param>', '<param name="icon_left">-24</param>', "the music info screen's Play button", "play pill"),
                 ("Includes_Info", "<visible>$PARAM[ratings]</visible>", "<visible>$PARAM[rating]</visible>", "the panel's facts and ratings lines", "empty lines"))
        for name, old, new, what, mark in moves:
            with self.subTest(what=what, moved=old):
                box = self.box()
                box.edit(SKIN + name + ".xml", old, new)
                self.assertIn("kodi-polish: %s not found (skin changed)" % what, box.run("kodi-polish.sh").stdout)
                t = box.text(SKIN + name + ".xml")
                self.assertNotIn("forest-bloom-polish: " + mark, t)
                ET.fromstring(t.encode())
                if mark == "play pill": self.assertNotIn("label_left", t); self.assertNotIn('<param name="width">208</param>', t)      # all of it or none
                if mark == "empty lines": self.assertNotIn("$PARAM[facts]", t)

    def test_a_tab_with_one_row_is_as_bright_as_the_others_under_the_tabs(self):
        """Browse's row stood at 30% while the tabs had the focus. A row is at full strength while it is the one the skin has
        noted; the tab's bar of row names noted it, and a tab with one row has no bar. The tabs' hidden button notes the
        tab's first row itself, before it tries the bar."""
        rel = SKIN + "Includes_Lists.xml"
        note = "SetProperty(TMDbHelper.WidgetContainer,$INFO[$PARAM[container]ListItem.Property(item)]601,Home)"
        for script in ("kodi-polish.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh"):
            box = self.box()
            self.assertNotIn("(skin changed)", self.ok(box.run(script)).stdout)
            t = box.text(rel)
            button = next(i for i in ET.fromstring(t.encode()).iter("include") if i.get("name") == "List_ButtonMenu_Row_HiddenButton_Home_Categories")
            acts = [(a.get("condition"), a.text) for a in button.iter("onfocus")]
            does = [a for _, a in acts]
            self.assertEqual(does.count(note), 1, script)
            at = does.index(note)
            self.assertEqual(does[at + 1], "SetFocus(3002)")          # the bars: one that is there still has the last word
            self.assertEqual(acts[at][0], acts[at + 1][0] + " + Window.IsActive(home)")      # on a change of tab, for a tab that has rows, on Home only
            self.assertIn("!String.IsEmpty(ListItem.Property(use_as_widget))", acts[at][0])
            self.assertIn("SetFocus($INFO[$PARAM[container]ListItem.Property(item)]601)", does)      # the skin's own name for a tab's first row
            # what dims a row, and why nothing noted the row of a tab with one
            self.assertIn("!Integer.IsEqual(Window.Property(TMDBHelper.WidgetContainer),$PARAM[id])", box.text(SKIN + "Includes_Widgets.xml"))
            hubs = box.text(SKIN + "Includes_Hubs.xml")
            bar = hubs[hubs.index('<include name="Hub_Submenu_List_Definition_Content">'):]
            bar = bar[:bar.index("<include name=", 10)]
            self.assertIn("<onfocus>SetProperty(TMDbHelper.WidgetContainer,$PARAM[submenu_widget_id],$PARAM[property_window_id])</onfocus>", bar)
            self.assertIn("forest-bloom-polish: one row, no bar", bar)
            # on the TV's own menu every bar <n>302 notes the row <n>601, in Home
            menu = ET.parse(box.file(SKIN + "script-skinvariables-generator-includes-.xml")).getroot()
            bars = [{p.get("name"): p.text for p in i.findall("param")} for i in menu.iter("include") if i.get("content") == "Hub_Submenu_List"]
            self.assertGreaterEqual(len(bars), 4)
            for b in bars:
                self.assertEqual((int(b["submenu_widget_id"]) - 601, b["property_window_id"]), (int(b["id"]) - 302, "Home"), b["id"])
            self.ok(box.run(script))
            self.assertEqual(box.text(rel), t)                        # a second run changes nothing

    def test_a_moved_tabs_button_is_reported(self):
        rel = SKIN + "Includes_Lists.xml"
        for old, new in (('<include name="List_ButtonMenu_Row_HiddenButton_Home_Categories">', '<include name="List_ButtonMenu_Row_HiddenButton_Home_Tabs">'),
                         (">SetFocus(3002)<", ">SetFocus(3003)<"), ("ListItem.Property(item)]601)", "ListItem.Property(item)]701)")):
            with self.subTest(moved=old):
                box = self.box()
                box.edit(rel, old, new)
                self.assertIn("kodi-polish: the tabs' hidden button not found (skin changed)", box.run("kodi-polish.sh").stdout)
                self.assertNotIn("first row noted", box.text(rel))


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class UpstreamSkinMoved(Base):
    """what the scripts say and do when the skin or one of our own patches is not as expected, on the real files"""
    layer = "upstream"

    def test_changes_that_found_no_place_say_so(self):
        box = self.box()
        moved = (("Includes_Search.xml", '<control type="panel" id="9992">', '<control id="9992" type="panel">', "the search keys"),
                 ("Includes_Layouts.xml", '<param name="control">textbox</param>', '<param name="control">textbox</param><!-- x -->', "the episode cards' text"),
                 ("Includes_Categories.xml", '<include content="Categories_Selector_Fake_Item_Visible">',
                     '<include content="Categories_Selector_Fake_Item_Visible" >', "the names at the bottom"),
                 ("DialogVideoInfo.xml", "<include>DialogInfo_Onload</include>", "<include >DialogInfo_Onload</include>", "the info screen's start"),
                 ("Includes_OSD.xml", '<texture colordiffuse="panel_bg_70">background/combined_flixart.png</texture>',
                     '<texture colordiffuse="panel_bg_70" >background/combined_flixart.png</texture>', "the player's shade"),
                 ("Home.xml", "<window>", "<window >", "Home's window"),
                 ("Includes_Hubs.xml", "<include>Background_Transition</include>", "<include >Background_Transition</include>", "Home's content"),
                 ("Includes_Labels.xml", '<variable name="Label_WidgetContainer_400_Title">', '<variable  name="Label_WidgetContainer_400_Title">', "Home's title"),
                 ("Includes_Views_List.xml", "<height>585</height>", "<height>586</height>", "the big picture beside a list"),
                 ("Includes_Info.xml", "<!-- InfoLine -->", "<!-- Info Line -->", "Home's facts line"),
                 ("Includes_Info.xml", '<param name="plotheight">160</param>', '<param name="plotheight" >160</param>', "Home's plot height"),
                 ("Includes_Info.xml", "$PARAM[visible] + $PARAM[is_collection]</param>", "$PARAM[visible] +  $PARAM[is_collection]</param>", "the facts line's first dot"),
                 ("Includes_Constants.xml", '<constant name="info_plot_w">720<', '<constant name="info_plot_w">740<', "the plot's width"),
                 ("Custom_1151_OSD_MusicInfoOverlay.xml", "<width>280</width>", "<width>300</width>", "the music screen's cover"))
        for file, old, new, _ in moved: box.edit(SKIN + file, old, new)
        self.ok(box.run("kodi-player-theme.sh")); out = self.ok(box.run("kodi-polish.sh")).stdout
        for *_, what in moved: self.assertIn("kodi-polish: %s not found (skin changed)" % what, out)
        t = box.text(SKIN + "Custom_1151_OSD_MusicInfoOverlay.xml"); self.assertIn("<height>280</height>", t); self.assertNotIn('="460"', t)      # the cover: all of it or none

    def test_nothing_is_said_of_the_skin_as_it_is(self):
        box = self.box()
        for r in box.start() + box.start(): self.assertNotIn("(skin changed)", self.ok(r).stdout)

    def test_the_skins_shade_goes_only_where_the_seek_bars_window_has_one(self):
        """without either, the player's white controls stood on a bright film"""
        mark = "forest-bloom-polish: shade in VideoOSD"; box = self.box(); (box.theme / "player/osd-back.png").unlink()
        self.ok(box.run("kodi-player-theme.sh")); out = self.ok(box.run("kodi-polish.sh")).stdout
        self.assertNotIn(mark, box.text(SKIN + "Includes_OSD.xml")); self.assertIn("the skin's own stays", out)
        (box.theme / "player/osd-back.png").write_bytes(b"x")
        self.ok(box.run("kodi-player-theme.sh"))
        self.ok(box.run("kodi-polish.sh"))
        self.assertIn(mark, box.text(SKIN + "Includes_OSD.xml"))

    def test_the_progress_bar_has_an_end_whichever_script_ran_first(self):
        for order in (("kodi-player-theme.sh", "kodi-polish.sh"), ("kodi-polish.sh", "kodi-player-theme.sh")):
            box = self.box()
            for script in order: self.ok(box.run(script))
            t = box.text(SKIN + "Includes_OSD.xml"); bar = t[t.index('<control type="progress" id="499">'):]; bar = bar[:bar.index("</control>")]
            self.assertIn('<texturebg colordiffuse="59ededed"', bar, order)

    def test_a_file_that_another_script_changed_is_not_saved_as_the_original(self):
        box = self.box(); rel = SKIN + "Includes_Background.xml"; box.edit(rel, "background/combined_flixart.png", "background/other.png"); own = box.file(rel).read_bytes()
        for _ in range(2):
            for r in box.start(): self.ok(r)
        self.assertEqual(box.file(rel + ".orig").read_bytes(), own); self.assertIn("forest-bloom", box.text(rel))


@unittest.skipUnless((ROOT / "tests/upstream/deck").is_dir(), "tests/upstream/deck (the mobile device's add-on files) is not here")
class UpstreamMobile(Base):
    layer = "fixtures"

    def test_a_bar_of_names_shows_when_more_follow_on_the_mobile_device(self):
        """Its tabs script gives Home six places and every other bar four: the arrows count with it, whichever script ran first."""
        deck, rel = ROOT / "tests/upstream/deck", SKIN + "Includes_Categories.xml"
        run = lambda box, script: self.assertNotIn("the bar of names not found", self.ok(box.run("deck/kodi-deck-skin/deck-kodi-%s.sh" % script, "manual")).stdout)
        box = self.box()
        shutil.rmtree(box.addons); shutil.copytree(deck, box.addons)
        run(box, "tabs-six"); run(box, "polish")
        t = box.text(rel)
        self.assertEqual((t.count("forest-bloom-polish: bar more v1"), t.count('<param name="five">')), (2, 0))
        self.assertIn("[$PARAM[six] + !String.IsEmpty(Container($PARAM[id]).ListItemNoWrap(6).CurrentItem)]", t)
        self.assertEqual(bar_of_names(self, t, "six"), [6, 4])
        self.assertEqual(box.text(SKIN + "Includes_Views_Combined.xml").count('<param name="more">true</param>'), 1)
        self.assertEqual(box.text(SKIN + "Includes_Hubs.xml").count('<param name="more">'), 1)      # Home's row names, not its tabs
        run(box, "polish"); self.assertEqual(box.text(rel), t)
        other = self.box()                                                        # the files from before the tabs script, this script first
        shutil.rmtree(other.addons); shutil.copytree(deck, other.addons)
        for f in other.addons.rglob("*.pre-six"): shutil.copyfile(f, f.with_suffix(""))
        self.assertNotIn("$PARAM[six]", other.text(rel))
        run(other, "polish"); run(other, "tabs-six"); run(other, "polish")
        self.assertEqual(bar_of_names(self, other.text(rel), "six"), [6, 4])
        self.assertEqual(other.text(rel).count('<param name="five">'), 0)


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class UpstreamStart(StartCases, Base):
    layer = "upstream"

    def test_result_is_what_runs_on_the_tv(self):
        """Originals -> one start -> Forest night -> one start must give the files that are on the TV now, the saved
        originals included. What differs is listed here with its reason."""
        box = self.box()
        # the TV's Fen Light has it
        module = box.file("plugin.video.fenlight/resources/lib/modules/recent_searches.py"); module.parent.mkdir(parents=True, exist_ok=True); module.write_bytes(b"")
        box.start()
        self.ok(box.night("apply"))
        for r in box.start():
            self.ok(r)
        explained = {
            # patched by an earlier version of kodi-polish.sh that put a version in its comment
            TMDBH + "query/database/trakt_stats.py": lambda b: b.replace(b"# forest-bloom-polish v1", b"# forest-bloom-polish"),
            # written by script.skinvariables from the skin settings: holds the focus colour of the moment it last ran
            SKIN + "script-skinvariables-generator-textures-includes.xml": None,
            # two comments there still have the wording they were installed with
            SKIN + "Includes_Background.xml": lambda b: b.replace(b'"Nothing here yet"', b'"No Results"'),
            # a line of spaces an earlier version left behind; the script does not write it today
            SKIN + "Home.xml": lambda b: b.replace(b"\n    \n", b"\n", 1),
            # The rest are saved copies only.
            # an older step 4 changed this file on the TV and kept this copy; on a fresh build the player's step leaves step 4 nothing to change
            SKIN + "VideoOSD.xml.pre-episodes": None,
            SKIN + "Includes_Background.xml.pre-episodes": lambda b: b.replace(b'"Nothing here yet"', b'"No Results"'),
            # this one still holds the plot box from before it was exactly three lines high
            SKIN + "Includes_Info.xml.pre-episodes": lambda b: b.replace(b'plotheight">132<', b'plotheight">120<').replace(b"still plot v5", b"still plot v6"),
            # These differ because of the order things reached the TV: there Forest night recoloured this file before
            # kodi-polish.sh step 4 first changed it, so each saved copy holds the other's change. On a fresh build polish
            # runs first. The file itself is compared (and equal).
            SKIN + "Includes_OSD.xml.pre-episodes": None,
            SKIN + "Includes_OSD.xml.pre-night": None,
            # the same for Includes_Hubs.xml: kodi-tabs-five.sh and Forest night changed it on the TV long before step 4
            # first did (the menus fading in from the player)
            SKIN + "Includes_Hubs.xml.pre-episodes": None,
            SKIN + "Includes_Hubs.xml.pre-night": None,
            SKIN + "Includes_Hubs.xml.pre-tabs5": None,
            # and the Games button came to a TV that already had Forest night's changes in it
            SKIN + "Includes_Hubs.xml.pre-games": None,
            # and to a genre menu that still had its tab's name on top (1.5.30 took it away)
            SKIN + "Custom_1163_Dialog_CustomMenu.xml.pre-games": None,
            # and for the bright name of the current row, which came after the five tabs
            SKIN + "Includes_Categories.xml.pre-tabs5": None,
            SKIN + "Includes_Categories.xml.pre-episodes": None,
            # an early kodi-polish.sh saved the words file before changing them; today it changes them without a copy
            "skin.arctic.fuse.2/language/resource.language.en_gb/strings.po.pre-polish": None,
        }
        different = []
        for theirs in UPSTREAM.rglob("*"):
            rel = theirs.relative_to(UPSTREAM).as_posix()
            if not theirs.is_file() or ".bak-" in rel or (rel in explained and explained[rel] is None):
                continue
            mine = box.file(rel)
            if not mine.exists():
                different.append(rel + " (missing)")
                continue
            want = explained.get(rel, lambda b: b)(lf(theirs.read_bytes()))
            got = lf(mine.read_bytes()).replace(box.theme.as_posix().encode(), DEVICE_THEME)
            if want != got:
                different.append(rel)
        self.assertEqual(different, [])


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class UpstreamNight(NightCases, Base):
    layer = "upstream"


class RepoLint(unittest.TestCase):
    BINARY = (".png", ".jpg", ".jpeg", ".otf", ".ttf", ".ico", ".gif", ".zip", ".db", ".bin")

    @classmethod
    def setUpClass(cls):
        try:
            names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split("\n")
        except (OSError, subprocess.CalledProcessError):
            names = [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if not {".git", "upstream", "__pycache__"} & {*p.parts}]
        cls.files = [ROOT / n for n in names if n and (ROOT / n).is_file() and not n.lower().endswith(cls.BINARY)]
        cls.shell = [p for p in cls.files if p.suffix == ".sh" or p.read_bytes()[:9] in (b"#!/bin/sh", b"#!/bin/ba")]

    def test_no_control_bytes(self):
        # a "\1" written through a Python string in a bash heredoc lands as byte 0x01 and silently deletes the match
        bad = [p.relative_to(ROOT).as_posix() for p in self.files if p.suffix != ".wav" and re.search(b"[\x00-\x08\x0b\x0c\x0e-\x1f]", p.read_bytes())]
        self.assertEqual(bad, [])

    def test_shell_scripts_have_unix_line_endings(self):
        self.assertEqual([p.name for p in self.shell if b"\r" in p.read_bytes()], [])

    @unittest.skipUnless(BASH, "bash not found")
    def test_shell_scripts_parse(self):
        self.assertGreater(len(self.shell), 10)
        for p in self.shell:
            r = subprocess.run([BASH, "-n", p.as_posix()], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, p.name + ": " + r.stderr)

    @unittest.skipUnless(sys.version_info >= (3, 12), "an older Python refuses such a file by itself")
    def test_python_3_11_can_read_it(self):
        """in the braces of an f-string it takes no backslash, and not the quotes that the string itself has"""
        for p in self.files:
            if p.suffix != ".py": continue
            strings = []          # the f-strings that are open: the quotes of each
            with p.open("rb") as f:
                for t in tokenize.tokenize(f.readline):
                    if t.type == tokenize.FSTRING_END: strings.pop(); continue
                    if strings and t.type != tokenize.FSTRING_MIDDLE:
                        self.assertFalse("\\" in t.string or strings[-1] in t.string, "%s:%d %s" % (p.name, t.start[0], t.string))
                    if t.type == tokenize.FSTRING_START: strings.append(t.string.lstrip("rRfFbB"))

    def test_embedded_python_compiles(self):
        found = 0
        for p in self.shell:
            text = p.read_text(encoding="utf-8")
            for m in re.finditer(r"^([^\n#]*)<<-?\s*'(\w+)'[^\n]*\n(.*?)^\2$", text, re.S | re.M):
                if "PY" in m.group(2) or "python" in m.group(1):
                    found += 1
                    compile(m.group(3), "%s (heredoc at line %d)" % (p.name, text[:m.start()].count("\n") + 1), "exec")
        self.assertGreater(found, 10)

    def test_browse_icons_are_one_size(self):
        """Each Browse tile's drawing fills the same box: 300 px of the 1280 px picture, 96 px on a 410 px tile."""
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        for p in sorted((ROOT / "browse-art/out").glob("*.jpg")):
            ink = Image.open(p).convert("L").point(lambda v: 255 if v > 100 else 0)
            l, t, r, b = ink.getbbox()
            self.assertIn(max(r - l, b - t), range(296, 305), p.name)

    def test_python_and_xml_files_parse(self):
        for p in self.files:
            if "fixtures" in p.parts:
                continue
            if p.suffix == ".py":
                compile(p.read_bytes(), str(p), "exec")
            elif p.suffix == ".xml":
                ET.parse(p)


if __name__ == "__main__":
    unittest.main()
