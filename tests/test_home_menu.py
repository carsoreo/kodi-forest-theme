"""The ready Home for a new skin (home_menu.py): only where nobody has one, without any account, and out again as if it had not been there."""
import apart        # first: the settings of this machine stay out of it
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "night")]
import forest_settings
import test_whole_install
from test_tv_scripts import BASH

BROUGHT = [{"label": "Discover", "guid": "guid-1", "widgets": [{"label": "$LOCALIZE[31398]", "path": "special://skin/extras/playlists/NewMovies.xsp", "guid": "guid-2"}]}]
SETTINGS = '<settings version="2">\n    <setting id="hubs.menustyle" type="string"></setting>\n    <setting id="hub.home.replacewindow" type="string" />\n    <setting id="Shortcuts.RebuildDateTime" type="string">2026-12-25</setting>\n    <setting id="focuscolor.name" type="string">x</setting>\n</settings>\n'


def tearDownModule(): test_whole_install.tearDownModule()


class HomeMenu(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="home-menu-")); self.addCleanup(shutil.rmtree, self.dir, True); self.kodi, self.theme = self.dir / ".kodi", self.dir / "kodi-theme"
        self.theme.mkdir(); shutil.copy(ROOT / "tools/forest_settings.py", self.theme); shutil.copy(ROOT / "night/accent.py", self.theme)
        self.skin = self.kodi / "userdata/addon_data/skin.arctic.fuse.2/settings.xml"; self.skin.parent.mkdir(parents=True); self.skin.write_text(SETTINGS, "utf-8", newline="\n")
        self.nodes = self.kodi / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"
        self.nodes.mkdir(parents=True)
        self.menu = self.nodes / "skinvariables-shortcut-1101menu.json"
        brought = self.kodi / "addons/skin.arctic.fuse.2/shortcuts/prebuilt/library-basic"
        brought.mkdir(parents=True)
        (brought / "skinvariables-shortcut-sidemenu.json").write_text(json.dumps(BROUGHT))
        # as the skin's setup copies it
        self.side = self.nodes / "skinvariables-shortcut-sidemenu.json"; self.side.write_text(json.dumps([dict(BROUGHT[0], guid="guid-other")], indent=4))
        (self.nodes / "skinvariables-shortcut-powermainmenu.json").write_text('[{"label": "Mine"}]')

    def run_it(self):
        r = subprocess.run([sys.executable, str(ROOT / "home_menu.py")],
                           env=dict(os.environ, KODI_DIR=self.kodi.as_posix(), KODI_THEME=self.theme.as_posix(), PYTHONDONTWRITEBYTECODE="1"), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr); return r.stdout

    def files(self): return {p.relative_to(self.dir).as_posix(): p.read_bytes() for p in self.dir.rglob("*") if p.is_file() and "taken-out" not in p.as_posix()}
    def off(self): forest_settings.put("home_menu", False, self.theme.as_posix())
    def fen(self): f = self.kodi / "addons/plugin.video.fenlight/addon.xml"; f.parent.mkdir(parents=True); f.write_text("<addon/>")

    def test_a_new_skin_gets_a_home_without_any_account(self):
        self.assertIn("Kodi's library.", self.run_it()); menu = json.loads(self.menu.read_text("utf-8")); text = self.menu.read_text("utf-8")
        self.assertEqual([t["label"] for t in menu], ["$LOCALIZE[20342]", "$LOCALIZE[20343]"])
        self.assertEqual(forest_settings.named(menu, yours=forest_settings.OWN["tabs"][0]), ["Movies", "TV Shows"])
        # OK on a tab opens all there is, not the first row: that one is empty on a new Kodi
        self.assertEqual([t["path"] for t in menu], ["videodb://movies/titles/", "videodb://tvshows/titles/"])
        for t in menu:
            self.assertEqual(len(t["widgets"]), 4)
            for r in t["widgets"]:
                self.assertRegex(r["path"], r"^(special://skin/extras/playlists/\w+\.xsp|library://video/)")
                self.assertRegex(r["label"], r"^\$LOCALIZE\[\d+\]$")
        guids = re.findall(r'"guid": "([^"]+)"', text); self.assertEqual(len(guids), len(set(guids)))
        self.assertNotRegex(text, r"(?i)plugin://|trakt|tmdb|imdb"); said = self.skin.read_text("utf-8")
        self.assertIn(">1101<", said)
        self.assertIn(">Text<", said)
        self.assertNotIn("2026-12-25", said)
        self.assertIn('id="focuscolor.name" type="string">x<', said)
        self.assertEqual(said.count("hub.home.replacewindow"), 1)
        before = self.files(); self.assertEqual(self.run_it(), ""); self.assertEqual(self.files(), before, "a second run changes nothing")

    def test_remove_knows_the_one_of_earlier_versions_too(self):
        """up to 1.9.1 a tab opened its first row; an update leaves such a menu as it is, and it is no change of somebody's"""
        import forest_remove, types
        text = (ROOT / "home_menu.py").read_text("utf-8"); program = types.ModuleType("home_menu"); path = list(sys.path); exec(text, program.__dict__); sys.path[:] = path
        plan = types.SimpleNamespace(d={"programs": {"home_menu.py": text}}); self.menu.with_name(self.menu.name + ".forest-home").write_text("{}")
        for fen in (True, False):
            old = program.menu(fen, True); self.assertEqual([t["path"] for t in old[:2]], [t["widgets"][0]["path"] for t in old[:2]])
            for menu in (old, program.menu(fen)): self.assertTrue(forest_remove.taken_out(plan, self.menu.as_posix(), menu, menu))
            old[0]["label"] = "Mine"; self.assertFalse(forest_remove.taken_out(plan, self.menu.as_posix(), old, old))

    def test_with_fen_light_its_rows_and_the_browse_tab(self):
        self.fen(); self.assertIn("and Fen Light", self.run_it()); menu = json.loads(self.menu.read_text("utf-8")); self.assertEqual([t["label"] for t in menu][2:], ["Browse"])
        for t in menu[:2]: self.assertEqual([r["path"].startswith("plugin://plugin.video.fenlight/") for r in t["widgets"]], [False, True, True, False, False, False])
        self.assertNotIn("trakt", self.menu.read_text("utf-8"))        # that needs an account

    def test_a_home_of_ones_own_is_left_alone(self):
        side, skin = self.side.read_text(), self.skin.read_text()
        cases = {"a menu for it": lambda: self.menu.write_text("[]"), "a broken menu": lambda: self.menu.write_text("{"),
                 "the skin's menu changed": lambda: self.side.write_text(side.replace("NewMovies", "Mine")),
                 "another hub's menu": lambda: (self.nodes / "skinvariables-shortcut-1102menu.json").write_text("[]"),
                 "another Home chosen": lambda: self.skin.write_text(skin.replace('replacewindow" type="string" />', 'replacewindow" type="string">1103</setting>')),
                 "a look of the tabs chosen": lambda: self.skin.write_text(skin.replace('menustyle" type="string">',
                     'menustyle" type="string">Icon')), "no settings yet": self.skin.unlink,
                 "logins of the skin": lambda: (self.nodes.parent / (self.nodes.name + "-anna")).mkdir(),
                 "a login in use": lambda: self.skin.write_text(skin.replace("</settings>", '<setting id="SkinVariables.SkinUser" type="string">anna</setting></settings>')),
                 "the detailed layout": lambda: self.skin.write_text(skin.replace("</settings>",
                     '<setting id="hub.home.enabledetailedinformation" type="bool">true</setting></settings>')),
                 "a spotlight of one's own": lambda: self.skin.write_text(skin.replace("</settings>",
                     '<setting id="hub.home.spotlight.path" type="string">special://profile/playlists/video/Mine.xsp</setting></settings>'))}
        for what, change in cases.items():
            with self.subTest(what=what):
                change()
                before = self.files()
                self.assertFalse(forest_settings.home_is_free(self.kodi.as_posix()))
                self.assertEqual(self.run_it(), "")
                self.assertEqual(self.files(), before)
                self.side.write_text(side)
                self.skin.write_text(skin, newline="\n")
                self.menu.unlink(missing_ok=True)
                shutil.rmtree(self.nodes.parent / (self.nodes.name + "-anna"), True)
                (self.nodes / "skinvariables-shortcut-1102menu.json").unlink(missing_ok=True)

    def test_off_takes_it_out_and_keeps_what_was_changed(self):
        self.fen()
        before = self.files()
        self.run_it()
        self.menu.write_text(self.menu.read_text().replace("Popular", "Mine"))
        (self.nodes / "skinvariables-shortcut-fbbrowse3.json").write_text("[]")
        (self.nodes / "fbbrowse.forest-tiles").write_text("[]")
        self.off(); self.assertIn("the skin's own again", self.run_it()); now = self.files(); now.pop("kodi-theme/forest.json", None); now.pop("forest.json", None)
        # only the time for building anew
        changed = {p for p in {*now, *before} if now.get(p) != before.get(p) and not p.endswith(".lock")}; self.assertEqual(changed, {self.skin.relative_to(self.dir).as_posix()})
        self.assertEqual(re.sub(r"(Rebuild\w+\" type=\"string\">)[^<]*", r"\1", self.skin.read_text("utf-8")), re.sub(r"(Rebuild\w+\" type=\"string\">)[^<]*", r"\1", SETTINGS))
        kept = next(self.nodes.glob("taken-out-*"))
        self.assertIn("Mine", (kept / self.menu.name).read_text())
        self.assertTrue((kept / "skinvariables-shortcut-fbbrowse3.json").exists())
        self.assertEqual(self.run_it(), "")

    def test_what_the_skin_sets_itself_is_no_choice(self):
        self.skin.write_text(SETTINGS.replace("</settings>",
                                              '<setting id="hub.home.spotlight.path" type="string">special://skin/extras/playlists/RandomMovies.xsp</setting><setting id="hub.home.disablesubmenu" type="bool">true</setting></settings>'))
        self.assertTrue(forest_settings.home_is_free(self.kodi.as_posix()))

    def test_broken_off_anywhere_the_next_run_goes_on(self):
        self.run_it()
        whole = {p: d for p, d in self.files().items()}
        record = self.menu.with_name(self.menu.name + ".forest-home")
        half = json.loads(record.read_text())
        half.pop("done")
        half = json.dumps(half)
        for what in ("only the record", "record and menu", "all but done"):
            with self.subTest(broken=what):
                record.write_text(half)
                if what != "all but done": self.skin.write_text(SETTINGS, "utf-8", newline="\n")
                if what == "only the record": self.menu.unlink()
                self.assertTrue(forest_settings.home_half(self.kodi.as_posix()))
                self.assertIn("Home: tabs", self.run_it())
                now = self.files()
                same = lambda d: re.sub(rb"(Rebuild\w+\" type=\"string\">)[^<]*", rb"\1", d)
                self.assertEqual({p for p in {*now, *whole} if same(now.get(p, b"")) != same(whole.get(p, b""))}, set())
                self.assertFalse(forest_settings.home_half(self.kodi.as_posix()))
        self.off(); self.run_it(); self.assertNotIn("1101", self.skin.read_text("utf-8"))

    def test_out_and_in_again(self):
        self.run_it()
        (self.nodes / "skinvariables-shortcut-1101menu-globalwidgets.json").write_text("[]")
        self.off()
        self.run_it()
        forest_settings.put("home_menu", True, self.theme.as_posix())
        self.assertIn("Home: tabs", self.run_it())

    def test_a_choice_made_since_stays(self):
        self.run_it()
        self.skin.write_text(self.skin.read_text("utf-8").replace(">1101<", ">1103<"), "utf-8")
        self.off()
        self.run_it()
        self.assertIn(">1103<", self.skin.read_text("utf-8"))
        self.assertNotIn(">Text<", self.skin.read_text("utf-8"))


@unittest.skipUnless(BASH, "bash not found")
class Whole(unittest.TestCase):
    """the installer, on a stand-in for a box whose skin is new"""
    def test_the_installer_puts_it_in_and_takes_it_out(self):
        root, d = test_whole_install.device(self, "tv")
        nodes = d["kodi"] / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"
        skin = d["kodi"] / "userdata/addon_data/skin.arctic.fuse.2/settings.xml"
        for p in nodes.iterdir(): p.unlink()
        (d["kodi"] / "addons/plugin.video.fenlight/addon.xml").write_text('<addon id="plugin.video.fenlight" version="2.1.63"/>')
        skin.write_text(skin.read_text("utf-8").replace(">Text<", "><"), "utf-8", newline="\n"); menu = nodes / "skinvariables-shortcut-1101menu.json"
        out = test_whole_install.go(root, "tv")
        self.assertIn("Home: tabs for movies", out)
        tabs = json.loads(menu.read_text("utf-8"))
        self.assertEqual([t["label"] for t in tabs], ["$LOCALIZE[20342]", "$LOCALIZE[20343]", "Browse"])
        self.assertTrue(tabs[2]["widgets"], "the tiles are in the new tab after the first install")
        first = test_whole_install.seen(root)
        self.assertNotIn("Home: tabs", test_whole_install.go(root, "tv"))
        self.assertEqual(test_whole_install.seen(root), first, "a second install changes nothing")
        test_whole_install.go(root, "tv", "--set", "home_menu", "off")
        self.assertIn("the skin's own again", test_whole_install.go(root, "tv"))
        self.assertFalse(menu.exists())
        self.assertNotIn("Home:", test_whole_install.go(root, "tv"))
        self.assertFalse(menu.exists())


if __name__ == "__main__": unittest.main()
