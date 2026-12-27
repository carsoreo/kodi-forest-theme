"""kodi-film-page.sh: the page of a film, a show, a season, an episode and a person as the skin has it for everybody without Fen Light. On the cut-down
skin of tests/fixtures, and on the real one where it is there."""
import apart        # first: the settings of this machine stay out of it
import re, sys, unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "fenlight")]
import test_tv_scripts, windows
from test_tv_scripts import BASH, SKIN, UPSTREAM, Box

SCRIPT, MARK = "kodi-film-page.sh", "<!-- forest-page v4 -->"
PERSON = "String.IsEqual(ListItem.Property(tmdb_type),person)"
FILES = ("DialogVideoInfo.xml", "Includes_DialogInfo.xml", "Includes_Spotlight.xml", "Includes_Info.xml")


def tearDownModule(): test_tv_scripts._templates.clear()
def number(e, name): said = e.findtext(name, "0"); return int(said) if re.fullmatch(r"-?\d+", said) else 0
def label(e): return e.findtext("label") or ""


@unittest.skipUnless(BASH, "bash not found")
class Page(unittest.TestCase):
    LAYER = "fixtures"

    @classmethod
    def setUpClass(cls):
        cls.box = Box(cls.LAYER); cls.was = {n: cls.box.text(SKIN + n) for n in FILES}
        cls.ran = cls.box.run(SCRIPT); cls.now = {n: cls.box.text(SKIN + n) for n in FILES}; cls.root = ET.fromstring(cls.now["DialogVideoInfo.xml"].encode())
        cls.film, cls.person, cls.skins = ([i for i in cls.root.find("controls").findall("include") if i.get("content") == "Object_Control"] + [None] * 3)[:3]

    @classmethod
    def tearDownClass(cls): cls.box.close()

    def test_it_takes(self):
        self.assertEqual((self.ran.returncode, self.ran.stderr), (0, "")); self.assertNotIn("not found", self.ran.stdout)
        for name in FILES: self.assertIn(MARK, self.now[name], name)

    def test_who_sees_which_page(self):
        """one of the three, whatever the layout and the kind of title; the skin's own two layouts and a music video keep the skin's page, word for word"""
        def true(said, layout, kind):
            said = re.sub(r"!?Skin\.String\(Info\.Layout,(\w+)\)", lambda m: str((layout == m[1]) != (m[0][0] == "!")), said)
            said = re.sub(r"!?String\.IsEqual\(ListItem\.(?:DBType|Property\(tmdb_type\)),(\w+)\)", lambda m: str((kind == m[1]) != (m[0][0] == "!")), said)
            return eval(said.replace("[", "(").replace("]", ")").replace("+", " and ").replace("|", " or ").replace("!", " not "))
        for layout in ("", "Flip", "Flix"):
            for kind in ("movie", "person", "musicvideo"):
                seen = [true(p.get("condition"), layout, kind) for p in (self.film, self.person, self.skins)]
                ours = kind != "musicvideo" and (not layout or layout == "Flix" and kind == "person")
                self.assertEqual(seen, [ours and kind == "movie", ours and kind == "person", not ours], (layout, kind))
        at = self.was["DialogVideoInfo.xml"].index("<include>DialogInfo_Main_Group</include>"); block = self.was["DialogVideoInfo.xml"][at:at + 150]
        self.assertIn(block, self.now["DialogVideoInfo.xml"])

    def test_places_are_those_of_fen_lights_page(self):
        fen = ET.fromstring(windows.page().encode()); places = lambda root: {tuple(number(c, k) for k in ("left", "top", "width", "height")) for c in root.iter("control")}
        for there in ((80, 248, 1120, 48), (80, 80, 1030, 155), (80, 80, 1120, 155)): self.assertIn(there, places(fen)); self.assertIn(there, places(self.film))
        lists = {c.get("id"): c for c in self.film.iter("control") if c.get("id")}
        self.assertEqual([number(lists["3995"], k) for k in ("width",)], [1120])
        stack = next(c for c in self.film.iter("control") if c.get("type") == "grouplist" and c.findtext("orientation") == "vertical")
        self.assertEqual(number(stack, "top"), 312)          # the plot begins there, and every step down to the names is a fixed one
        high = [number(c, "height") for c in stack.findall("control")]; self.assertEqual(high, [0, 0, 16, 40, 24, 8, 80, 28, 240])
        self.assertLessEqual(312 + 199 + 16 + 40 + 24 + 80 + 28 + 240, 960)          # the longest plot ends over the first row's name
        # without a rating the buttons stand as far under the plot as under the rating
        gaps = [c.findtext("visible") for c in stack.findall("control")][3:6]; self.assertEqual(gaps[0], gaps[1]); self.assertEqual(gaps[2], "![%s]" % gaps[1])

    def test_the_same_sizes_of_letters(self):
        fonts = {c.findtext("font") for c in self.film.iter("control") if c.findtext("font")}
        self.assertEqual(fonts, {"font_title_main", "font_head_bold", "font_main", "font_main_plot", "font_mini", "font_mini_bold", "font_tiny"})

    def test_what_says_nothing_is_not_there(self):
        text = "".join(label(c) for c in self.film.iter("control"))
        for word in ("VideoCodec", "AudioCodec", "VideoResolution", "Tagline", "Budget", "Revenue", "Awards"): self.assertNotIn(word, text)
        panel = re.search(r'<variable name="Forest_PageBox">.*?</variable>', self.now["Includes_DialogInfo.xml"])[0]          # but in the panel that Up opens
        self.assertEqual(len(re.findall(r"\$VAR\[Label_Overlay_PlotBox\]", panel)), 4)
        for name in ("Budget", "Revenue"): self.assertIn("!String.IsEqual(Window(Home).Property(TMDbHelper.ListItem.%s),$0)" % name, panel)
        self.assertIn('<param name="textbox">$VAR[Forest_PageBox]</param>', self.now["DialogVideoInfo.xml"])
        # the format too, whatever is known about the money
        self.assertEqual(len(re.findall(r"\$VAR\[Forest_PageFile\]</value>", panel)), 4)
        file = re.search(r'<variable name="Forest_PageFile">.*?</variable>', self.now["Includes_DialogInfo.xml"])[0]
        for word in ("VideoResolution", "VideoCodec", "VideoAspect", "AudioCodec"): self.assertIn("$INFO[ListItem." + word, file)

    def test_the_panel_does_not_begin_with_empty_lines(self):
        """every part of the skin's text but tagline and plot has two of them before it: without those two the file's format is the first, and has none"""
        text = self.now["Includes_DialogInfo.xml"]; value = lambda name: re.search(r'<variable name="%s"><value condition="([^"]*)">(.*?)</value></variable>' % name, text).groups()
        def shown(name, known):
            on = re.sub(r"(!?)String\.IsEmpty\((.*?\)?)\)(?= |\]|$)", lambda m: str(any(m[2].endswith(k) for k in known) == bool(m[1])), value(name)[0])
            return eval(on.replace("[", "(").replace("]", ")").replace("+", " and ").replace("|", " or ").replace("!", " not "))
        for known in ("Tagline)", "base_plot)", ".Plot)", "biography)"):
            self.assertEqual([shown(n, (known, "VideoCodec")) for n in ("Forest_PageFirst", "Forest_PageFile")], [False, True], known)
        for known, first in ((("VideoCodec",), True), (("VideoCodec", "Director.1.Name)"), True), ((), False)):
            self.assertEqual([shown(n, known) for n in ("Forest_PageFirst", "Forest_PageFile")], [first, False], known)
        self.assertFalse(value("Forest_PageFirst")[1].startswith("[CR]")); self.assertEqual("[CR][CR]" + value("Forest_PageFirst")[1], value("Forest_PageFile")[1])
        self.assertEqual(text.count("$VAR[Forest_PageFirst]$VAR[Label_Overlay_PlotBox]"), 4)

    def test_nothing_is_white_on_a_disc_but_the_focus(self):
        for page in (self.film, self.person):
            for c in page.iter("control"):
                t = c.find("texture")
                if t is None or t.text != "diffuse/circle/circle_50.png": continue
                if t.get("colordiffuse") != "main_fg_12": self.assertEqual(t.get("colordiffuse"), "$VAR[ColorSelected]")

    def test_an_icon_stands_on_its_pill(self):
        """the two rows of buttons have the same widths, one by one, whatever has the focus and whatever is not there"""
        for page in (self.film, self.person):
            row = next(c for c in page.iter("control") if c.get("id") == "9000")
            parent = next(p for p in page.iter("control") if row in list(p)); under, over = parent.findall("control")
            sizes = lambda c: [(e.findtext("width"), sorted((e.find("width")).items()), e.findtext("left"), label(e) if e.findtext("enable") == "false" else "",
                                [v.text for v in e.findall("visible")]) for e in c.findall("control")]
            self.assertEqual(sizes(under), sizes(over)); self.assertEqual([under.findtext(k) for k in ("left", "top", "width", "itemgap")], [over.findtext(k) for k in ("left", "top", "width", "itemgap")])

    def test_no_condition_says_not_twice(self):
        for name in FILES: self.assertNotIn("!!", self.now[name])

    def test_two_facts_have_a_dot_between_them_and_one_has_none(self):
        """every mix of what is known about a title"""
        for page in (self.film, self.person):
            line = next(c for c in page.iter("control") if c.findtext("top") == "248"); names = sorted({n for v in line.iter("visible") for n in re.findall(r"[\w.]+\((?:[^()]|\([^()]*\))*\)", v.text)})
            def true(said, known):
                for n in sorted(names, key=len, reverse=True): said = said.replace(n, str(known[n]))
                return eval(said.replace("[", "(").replace("]", ")").replace("+", " and ").replace("|", " or ").replace("!", " not "))
            import random; pick = random.Random(7)
            for _ in range(400):
                known = {n: pick.random() < .5 for n in names}; seen = [c.get("type") for c in line.findall("control") if all(true(v.text, known) for v in c.findall("visible"))]
                self.assertEqual(seen, (["label", "image"] * len(seen))[:len(seen)]); self.assertNotEqual(seen[-1:], ["image"])

    def test_the_way_through_the_page(self):
        ids = {c.get("id"): c for c in self.film.iter("control") if c.get("id")}
        self.assertEqual(ids["9000"].findtext("onup"), "61")
        for page in (self.film, self.person):          # Kodi links the parts of a row by their numbers: one without breaks the way to the right
            row = [c.get("id") for c in next(c for c in page.iter("control") if c.get("id") == "9000").findall("control")]; self.assertTrue(all(row)); self.assertEqual(len(row), len(set(row)))
        self.assertEqual({d.text for d in ids["9000"].findall("ondown")}, {"90001", "90002", "5000"})
        for n in ("90001", "90002"): self.assertEqual((ids[n].findtext("onup"), ids[n].findtext("ondown")), ("9000", "5000"))
        self.assertEqual(next(c for c in self.person.iter("control") if c.get("id") == "9000").findtext("ondown"), "5000")
        first = next(c for c in self.root.iter("control") if c.get("id") == "8000").findall("onfocus")
        self.assertEqual({f.text for f in first if f.text.startswith("SetFocus")}, {"SetFocus(4001)", "SetFocus(4005)"})          # a person of whom nothing is written has no Biography

    def test_the_spotlight_begins_where_its_text_begins(self):
        self.assertEqual(self.now["Includes_Spotlight.xml"].replace(MARK, "").replace('<param name="plotmore">true</param><param name="plotid">3994</param>', "", 1).strip(), re.sub(r"(<centertop>160</centertop>\s*<left>)20<", r"\g<1>40<", self.was["Includes_Spotlight.xml"]).strip())
        button = lambda t: re.search(r'<include name="DialogInfo_Button_PlayBrowse">.*?\n    </include>', t, re.S)[0]; now = button(self.now["Includes_DialogInfo.xml"])
        self.assertEqual((now.count("<left>-25</left>"), now.count("<left>63</left>"), "<left>80</left>" in now), (1, 2, False))          # 15 and 78 px in, as on the page

    def test_the_plates_stay_and_are_dim(self):
        part = lambda t: re.search(r'<include name="Info_Line_VideoQuality_Object">.*?(?=<include name="Info_Line_VideoQuality_Resolution")', t, re.S)[0]
        now, was = part(self.now["Includes_Info.xml"]), part(self.was["Includes_Info.xml"])
        self.assertEqual(self.now["Includes_Info.xml"].replace(now, was).replace(MARK, "").split(), self.was["Includes_Info.xml"].split())
        self.assertNotIn("ff2a2a2a", now); self.assertEqual(re.sub(r"colordiffuse=\"[^\"]*\"|color>[^<]*<", "", now), re.sub(r"colordiffuse=\"[^\"]*\"|color>[^<]*<", "", was))

    def test_a_newer_version_leaves_what_the_others_did(self):
        """it is made from the file of before it: on a new device that is one from before the other scripts too"""
        box = Box(self.LAYER); self.addCleanup(box.close)
        for name in (SCRIPT, "kodi-polish.sh", "kodi-text-motion.sh"): self.assertEqual(box.run(name).returncode, 0)
        same = lambda: {n: sorted(re.sub(r"\s*<!-- forest-[^>]*-->", "", box.text(SKIN + n)).split()) for n in FILES}; before = same()
        for name in FILES: box.edit(SKIN + name, "forest-page v4", "forest-page v0")
        self.assertEqual(box.run(SCRIPT).returncode, 0)
        for name in FILES: self.assertIn(MARK, box.text(SKIN + name))
        self.assertEqual([n for n, t in same().items() if t != before[n]], [])

    def test_with_the_other_scripts_in_either_order(self):
        """Batocera runs them by name or as the folder lists them: the page is the same"""
        seen = []
        for order in ((SCRIPT, "kodi-polish.sh", "kodi-text-motion.sh"), ("kodi-text-motion.sh", "kodi-polish.sh", SCRIPT)):
            box = Box(self.LAYER); self.addCleanup(box.close)
            for name in order: self.assertEqual(box.run(name).returncode, 0)
            seen.append({n: re.sub(r"\s*<!-- forest-(?:page|room|bloom-polish: numbers)[^>]*-->|\s|(?<=>)[^<>]*(?=/player/plot-fade)", "", box.text(SKIN + n)) for n in FILES})      # each box has a folder of its own
        for name in FILES: self.assertEqual(seen[0][name], seen[1][name], name)


@unittest.skipUnless(BASH, "bash not found")
@unittest.skipUnless((UPSTREAM / "skin.arctic.fuse.2/1080i/DialogVideoInfo.xml").exists(), "tests/upstream is empty: no copy of the real skin")
class RealSkin(Page):
    LAYER = "upstream"

    def test_every_button_of_the_skin_is_there(self):
        """with its number, its switch and what it does"""
        items = self.box.text(SKIN + "Includes_Items.xml"); a = items.index('<include name="Items_DialogVideoInfo_MenuBar">'); items = ET.fromstring(items[a:items.index("\n    </include>", a)] + "</include>")
        row = next(c for c in self.film.iter("control") if c.get("id") == "9000"); mine = {c.get("id"): c for c in row.findall("control") if c.findtext("enable") != "false"}
        theirs = {i.find("param[@name='id']").text: i for i in items.iter("include") if i.get("content") == "DialogInfo_Button_Expansion"}
        self.assertEqual(set(mine), {"4001", *theirs}); self.assertEqual([i for i in mine if i != "4001"], list(theirs))
        for n, i in theirs.items():
            self.assertEqual([o.text for o in mine[n].findall("onclick")], [o.text for o in i.findall("onclick")], n)
            switch = re.search(r"!Skin\.HasSetting\([\w.]+\)", i.get("condition"))[0]; self.assertIn(switch, [v.text for v in mine[n].findall("visible")])

    def test_what_it_uses_of_the_skin_is_there(self):
        """names of parts, words and pictures that a newer skin may have dropped"""
        skin = "".join(p.read_text("utf-8", errors="replace") for p in (self.box.addons / SKIN).glob("*.xml") if p.name != "DialogVideoInfo.xml")
        page = ET.tostring(self.film, "unicode") + ET.tostring(self.person, "unicode")
        for name in set(re.findall(r"\$VAR\[(\w+)", page)): self.assertRegex(skin, r'<variable name="%s"' % name)
        for name in set(re.findall(r'content="(\w+)"', page)): self.assertIn('<include name="%s"' % name, skin)
        for name in set(re.findall(r"\$EXP\[(\w+)", page)): self.assertIn('<expression name="%s"' % name, skin)
        words = (self.box.addons / "skin.arctic.fuse.2/language/resource.language.en_gb/strings.po").read_text("utf-8")
        for n in set(re.findall(r"\$LOCALIZE\[(31\d+)\]", page)): self.assertIn('msgctxt "#%s"' % n, words)


if __name__ == "__main__": unittest.main()
