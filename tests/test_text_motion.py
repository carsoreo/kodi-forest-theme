"""kodi-text-motion.sh and the two settings behind it: with neither chosen the skin is what it was, to the letter; with "large" its fonts and
the boxes they stand in grow; with "less" nothing moves. On the cut-down skin of tests/fixtures, and on the real one where it is there."""
import apart        # first: the settings of this machine stay out of it
import json, re, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
import forest_settings as f
import test_tv_scripts
from test_tv_scripts import BASH, SKIN, UPSTREAM, Box, lf

SCRIPT, MARK, PLACE = "kodi-text-motion.sh", "<!-- forest-ways v1 -->", "<!-- forest-room v3 -->"
ASK = re.compile(r'<include( content="[^"]*")? condition="(?:\$PARAM\[five\] \+ (?:!\[\$PARAM\[more\]\] \+ )?)?(!?)Skin\.HasSetting\(Forest\.(Large|Less)\)(?: \+ Skin\.String\(Hubs\.MenuStyle,Text\))?">(.*?)</include>', re.S)
FILE = re.compile(r'<include file="Includes_Forest(?:_\w+)?\.xml"[^>]*/>')


def tearDownModule(): test_tv_scripts._templates.clear()


def seen(text, large=False, less=False):
    """a skin file as Kodi resolves the two questions in it"""
    def answer(m):
        if {"Large": large, "Less": less}[m[3]] == bool(m[2]): return ""
        return "<include%s>%s</include>" % (m[1] or "", m[4])
    return ASK.sub(answer, text)


@unittest.skipUnless(BASH, "bash not found")
class Skin(unittest.TestCase):
    LAYER = "fixtures"

    def setUp(self):
        self.box = Box(self.LAYER); self.addCleanup(self.box.close); self.was = self.skin(); self.run_ = self.box.run(SCRIPT, "manual"); self.now = self.skin()

    def skin(self): return {p.name: lf(p.read_bytes()).decode("utf-8") for p in (self.box.addons / SKIN).glob("*.xml")}

    def test_it_takes_and_a_second_run_changes_nothing(self):
        self.assertEqual(self.run_.returncode, 0, self.run_.stderr)
        before = self.box.files()
        again = self.box.run(SCRIPT, "manual")
        self.assertNotIn(" files", again.stdout)
        self.assertTrue(self.box.files() == before)
        for name in ("Includes.xml", "Includes_Font.xml", "Font.xml", "Settings.xml"):
            self.assertIn(PLACE if name == "Settings.xml" else MARK, self.now[name])
            ET.fromstring(self.now[name].encode())

    def test_with_neither_chosen_every_file_is_what_it_was(self):
        """but for the way to the page, the names of what is not used, and the mark"""
        changed = [n for n in self.was if self.now[n] != self.was[n]]; self.assertGreater(len(changed), 4)
        for name in changed:
            text = FILE.sub("", seen(self.now[name])).replace(MARK, "").replace(PLACE, "").rstrip()
            text = re.sub(r"<item><label>Forest</label>.*?</item>", "", text)
            text = re.sub(r'<include name="Font_Default\w*_Large">.*?</definition>\s*</include>\s*', "", text, flags=re.S)
            self.assertEqual(text.split(), self.was[name].split(), name)

    def test_the_new_names_are_all_there(self):
        new = "".join(t for n, t in self.now.items() if n.startswith("Includes_Forest"))
        used = set(re.findall(r">(Forest_\w+)</include>", "".join(self.now.values())))
        self.assertTrue(used)
        self.assertEqual({n for n in used if 'name="%s"' % n not in new}, set())

    def test_five_tabs_end_before_the_picture(self):
        """on the TV, beside the Games button, "Music" stood on the picture in large text"""
        box = Box(self.LAYER); self.addCleanup(box.close)
        for name in ("kodi-tabs-five.sh", "kodi-tabs-games.sh", SCRIPT): self.assertEqual(box.run(name, "manual").returncode, 0)
        now = {n: lf((box.addons / SKIN / n).read_bytes()).decode("utf-8") for n in ("Includes_Categories.xml", "Includes_Hubs.xml")}
        seq = lambda name: re.findall(r"<include condition=\"\$PARAM\[five\] \+ Skin\.HasSetting\(Forest\.Large\)\">%s</include><itemgap>(\d+)<"
                                      % name, now["Includes_Categories.xml"].replace("![$PARAM[more]] + ", ""))
        if "forest-bloom-tabs5" in now["Includes_Categories.xml"] and "<itemgap>" in now["Includes_Categories.xml"]:
            self.assertEqual((seq("Forest_TabGap"), seq("Forest_TabNames")), (["20"], ["40"])); self.assertNotIn("Forest_Tab", seen(now["Includes_Categories.xml"]))
        if "forest-bloom-games" in now["Includes_Hubs.xml"]:
            self.assertIn("<include>Forest_TabLeft</include><width>60</width>", seen(now["Includes_Hubs.xml"], large=True))
            self.assertNotIn("Forest_TabLeft", seen(now["Includes_Hubs.xml"]))
        if self.LAYER == "upstream": self.assertIn("Forest_TabLeft", now["Includes_Hubs.xml"]); self.assertIn("Forest_TabGap", now["Includes_Categories.xml"]); self.lined_up(box)

    def lined_up(self, box):
        """the menu under a tab stands at the tab: both windows count the same way to it"""
        read = lambda n: lf((box.addons / SKIN / n).read_bytes()).decode("utf-8"); new = read("Includes_Forest.xml")
        def drawn(name, start, large):          # with what the includes bring in place of the tag they stand before: Kodi takes the first of two
            text = read(name)
            text = seen(text[text.index(start):], large=large)
            return re.sub(r"<include>(Forest_\w+)</include><(itemgap|width)>\d+</\2>", lambda m: re.search('<include name="%s">(.*?)</include>' % m[1], new)[1], text)
        numbers = lambda tag, text: [int(n) for n in re.findall("<%s>(\\d+)<" % tag, text)]
        for large in (False, True):
            bar, tabs, menu = (drawn(*w, large)
                               for w in (("Includes_Hubs.xml", '<include name="Hub_Categories">'),
                                         ("Includes_Categories.xml", '<include name="Categories_Selector_FakeList">'), ("Custom_1163_Dialog_CustomMenu.xml", "<controls>")))
            for before in (1, 2):          # the search, and the Games button
                for tab in range(5):
                    there, here = (sum(numbers("width", w)[:before]) + before * numbers("itemgap", w)[0] + tab * numbers("itemgap", names)[0] for w,
                                   names in ((bar, tabs), (menu, menu)))
                    self.assertEqual(there, here, (large, before, tab))
        self.assertEqual(numbers("itemgap", tabs)[:2], [0, 20])

    def test_the_games_button_comes_back_after_it_was_off(self):
        """switched off and on again, it goes into files that this script has changed meanwhile: they end up as if it had never been away"""
        def go(*names):
            box = Box(self.LAYER); self.addCleanup(box.close)
            if self.LAYER == "fixtures":        # the cut-down menu lacks the line that makes room there
                box.edit(SKIN + "Custom_1163_Dialog_CustomMenu.xml", "    <controls>\n",
                         "    <controls>\n        <orientation>horizontal</orientation>\n        <itemgap>20</itemgap>\n")
            for name in names: self.assertEqual(box.run(name, "manual").returncode, 0)
            return {p.name: lf(p.read_bytes()).decode("utf-8") for p in (box.addons / SKIN).glob("*.xml")}
        always = go("kodi-tabs-five.sh", "kodi-tabs-games.sh", SCRIPT); again = go("kodi-tabs-five.sh", SCRIPT, "kodi-tabs-games.sh", SCRIPT)
        self.assertIn("Forest_MenuLeft", always["Custom_1163_Dialog_CustomMenu.xml"]); self.assertIn("forest-bloom-games", again["Custom_1163_Dialog_CustomMenu.xml"])
        self.assertEqual([n for n in always if always[n] != again.get(n)], [])

    def test_the_two_lines_of_a_notice(self):
        text = self.now.get("Includes_Furniture.xml", "")
        if "<top>17</top>" not in text: self.skipTest("the cut-down skin has no notice")
        for name, tag in (("Top", "top"), ("Bottom", "bottom")):
            self.assertEqual(seen(text, large=True).count("<include>Forest_Notice%s</include><%s>17</%s>" % (name, tag, tag)), 1)
            self.assertNotIn("Forest_Notice" + name, seen(text))

    def test_an_older_patch_is_redone_and_what_the_others_did_since_stays(self):
        path = self.box.addons / SKIN / "Includes_Categories.xml"
        old = self.now[path.name].replace("forest-room v3", "forest-room v1").replace("</includes>", "    <!-- polish came later -->\n</includes>")
        path.write_text(old, "utf-8", newline="\n")
        door = self.box.addons / SKIN / "Settings.xml"
        door.write_text(self.now[door.name].replace("forest-room v3", "forest-room v1"), "utf-8", newline="\n")
        self.box.run(SCRIPT, "manual")
        self.assertEqual(path.read_text("utf-8"), self.now[path.name].replace("</includes>", "    <!-- polish came later -->\n</includes>"))
        self.assertEqual(door.read_text("utf-8"), self.now[door.name])
        kept = Path(str(path) + ".pre-ways").read_text("utf-8"); self.assertIn("polish came later", kept); self.assertNotIn("Forest_", kept); self.assertNotIn("forest-room", kept)

    def sizes(self, text, include):
        part = text[text.index('<include name="%s">' % include):]; part = part[:part.index("</definition>")]
        return {k: float(v) for k, v in re.findall(r'<param name="((?:size|plot)_\w+)">([\d.]+)<', part)}

    def test_large_is_a_fifth_larger_and_a_line_is_no_higher(self):
        text = self.now["Includes_Font.xml"]
        for name in ("Font_Default", "Font_Default_Inter"):
            was, now = self.sizes(self.was["Includes_Font.xml"], name), self.sizes(text, name + "_Large"); self.assertEqual(set(was), set(now))
            for key in was:
                grown = now[key] / was[key]
                if key.startswith("size"): self.assertAlmostEqual(grown, 1.1 if key.endswith("_x2") else 1.2, delta=.03, msg=key)
                else: self.assertLess(grown * (1.1 if key.endswith("head") else 1.2), 1.02, key)
        fonts = seen(self.now["Font.xml"], large=True)
        self.assertIn(">Font_Default_Inter_Large<", fonts)
        self.assertNotRegex(fonts, r'"Font_Default(_Inter)?"|>Font_Default(_Inter)?<')

    def test_a_skin_with_other_fonts_is_left_alone_as_a_whole(self):
        box = Box(self.LAYER)
        self.addCleanup(box.close)
        (box.addons / SKIN / "Font.xml").write_text("<fonts><fontset id='Default'/></fonts>")
        before = {n: p.read_bytes() for n, p in ((p.name, p) for p in (box.addons / SKIN).glob("*.xml"))}
        out = box.run(SCRIPT, "manual").stdout; self.assertIn("the skin's fonts not found", out)
        for name, data in before.items(): self.assertEqual((box.addons / SKIN / name).read_bytes(), data, name)

    def test_after_an_update_of_the_skin_it_comes_back_and_the_copy_is_the_new_one(self):
        path = self.box.addons / SKIN / "Settings.xml"
        fresh = self.was["Settings.xml"].replace("</window>", "    <!-- 2.13 -->\n</window>")
        path.write_text(fresh, "utf-8", newline="\n")
        self.box.run(SCRIPT, "manual"); self.assertIn(PLACE, path.read_text("utf-8")); self.assertEqual(Path(str(path) + ".pre-ways").read_text("utf-8"), fresh)

    def test_the_theme_s_other_scripts_do_not_mind(self):
        """each start of Kodi runs them all over these files"""
        self.box.start(); self.box.run(SCRIPT, "manual"); before = self.skin(); self.box.start(); self.box.run(SCRIPT, "manual"); self.assertEqual(self.skin(), before)


@unittest.skipUnless(UPSTREAM.is_dir(), "the real skin is not here")
class RealSkin(Skin):
    LAYER = "upstream"

    def setUp(self):
        super().setUp()
        if MARK in self.was["Includes.xml"]: self.skipTest("this copy of the skin is patched already")

    def test_every_place_was_found(self):
        self.assertNotIn("not found", self.run_.stdout)

    def test_no_list_slides_and_no_plot_scrolls(self):
        for name, text in self.now.items():
            # not of this theme
            if name.startswith(("Custom_1195", "LoginScreen", "script-", "Custom_1192", "MyWeather", "screensaver", "MusicOSD", "Includes_Weather_Radar")): continue
            for m in re.finditer(r"<scrolltime(?![^>]*>0<)[^>]*>|<autoscroll delay=", seen(text, less=True)):
                self.assertRegex(seen(text, less=True)[:m.start()], r"<include>Forest_No(Scroll|Autoscroll)</include>$", name)


class Switches(unittest.TestCase):
    """forest_settings.skin(): what turns those on, with Kodi closed"""
    ADDON = '<addon id="s">\n<extension debugging="false" effectslowdown="1" point="xbmc.gui.skin">\n</extension></addon>\n'
    OLD = '<settings version="2">\n    <setting id="ForestBloom" type="bool">true</setting>\n</settings>\n'

    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())); self.theme = self.tmp / "theme"; self.theme.mkdir()
        self.addon, self.settings = self.tmp / "addons" / f.SKIN / "addon.xml", self.tmp / "userdata/addon_data" / f.SKIN / "settings.xml"
        for path, text in ((self.addon, self.ADDON), (self.settings, self.OLD)): path.parent.mkdir(parents=True); path.write_text(text, newline="\n")

    def go(self, **values):
        for name, value in values.items(): f.put(name, value, str(self.theme))
        f.skin(str(self.tmp), str(self.theme)); return self.addon.read_text(), self.settings.read_text()

    def test_nothing_is_written_while_nothing_is_chosen(self):
        self.assertEqual(self.go(), (self.ADDON, self.OLD)); self.assertFalse((self.theme / "region-was.json").exists())

    def test_there_and_back(self):
        addon, settings = self.go(motion="less", text="large"); self.assertEqual(addon, self.ADDON.replace('down="1"', 'down="0.00001"'))
        self.assertIn('<setting id="Forest.Large" type="bool">true</setting>', settings)
        self.assertIn('<setting id="Forest.Less" type="bool">true</setting>', settings)
        self.assertEqual(self.go(), (addon, settings))
        self.assertEqual(json.loads((self.theme / "region-was.json").read_text()), {"pace": "1"})
        addon, settings = self.go(motion="full", text="normal")
        self.assertEqual(addon, self.ADDON)
        self.assertEqual(settings.count(">false</setting>"), 2)
        self.assertFalse((self.theme / "region-was.json").exists())

    def test_kodi_makes_nothing_of_every_time(self):
        """CAnimEffect: a whole number of milliseconds, of the time in the file with this factor. And Skin.cpp puts 1 in the place of 0"""
        self.assertGreater(float(f.STILL), 0); self.assertEqual(int(60000 * float(f.STILL)), 0)

    def test_as_kodi_writes_its_switches(self):
        self.settings.write_text('<settings version="2">\n    <setting id="forest.large" type="bool">false</setting>\n    <setting id="forest.less" type="bool" />\n</settings>\n')
        _, settings = self.go(motion="less", text="large")
        self.assertEqual((settings.count("true"), settings.lower().count("forest.large"), settings.lower().count("forest.less")), (2, 1, 1))
        ET.fromstring(settings)

    def test_an_update_of_the_skin_and_a_lost_record(self):
        self.go(motion="less"); self.addon.write_text(self.ADDON); self.assertIn('down="0.00001"', self.go()[0])
        self.addon.write_text(self.ADDON.replace('down="1"', 'down="0"')); self.assertIn('down="0.00001"', self.go()[0], "Kodi takes 0 for nothing said")
        (self.theme / "region-was.json").unlink(); self.assertIn('down="1"', self.go(motion="full")[0], "never left standing still")


if __name__ == "__main__": unittest.main()
