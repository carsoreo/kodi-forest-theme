"""genre_folders.py against a throw-away Kodi tree (KODI_DIR)."""
import apart        # first: the settings of this machine stay out of it
import contextlib, io, json, os, re, runpy, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))        # forest_settings.py, which lies in the theme folder on a device
GUIDS = ["guid-00000001", "guid-0a1b2c3d"]
genre = lambda label: {"label": label, "icon": label + ".png", "path": "plugin://plugin.video.themoviedb.helper/?info=trakt&genre=" + label}
MENU = [genre(n) for n in ("Action", "Suspense", "War", "Western")]


class GenreFolders(unittest.TestCase):
    def setUp(self):
        self.kodi = Path(tempfile.mkdtemp(prefix="genres-")); self.addCleanup(shutil.rmtree, self.kodi, True)
        self.nodes = self.kodi / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"; self.nodes.mkdir(parents=True)
        self.menus = [self.nodes / ("skinvariables-shortcut-1101menu-customnode-%s.json" % g) for g in GUIDS]
        for m in self.menus: m.write_text(json.dumps(MENU))
        self.home = self.nodes / "skinvariables-shortcut-1101menu.json"
        self.home.write_text(json.dumps([{"label": "$LOCALIZE[20342]", "guid": GUIDS[0]}, {"label": "TV Shows", "guid": GUIDS[1]}]))
        (self.kodi / "theme").mkdir()

    def run_script(self):
        with mock.patch.dict(os.environ, {"KODI_DIR": str(self.kodi), "KODI_THEME": str(self.kodi / "theme")}), contextlib.redirect_stdout(io.StringIO()): 
            with contextlib.suppress(SystemExit): runpy.run_path(str(ROOT / "genre_folders.py"))
        return json.loads(self.menus[0].read_text())

    def test_the_weak_genres_get_a_folder_once(self):
        items = self.run_script(); self.assertEqual([i["label"] for i in items], ["Action", "War", "Western"]); self.assertEqual(items[0], MENU[0])
        self.assertEqual([re.search(r"menu=(\w+)", i["path"]).group(1) for i in items[1:]], ["fbg1moviewar", "fbg1moviewestern"])
        self.assertEqual([i["label"] for i in json.loads((self.nodes / "skinvariables-shortcut-fbg1moviewar.json").read_text())], ["Popular", "Top Rated", "New Releases"])
        before = {p: p.read_bytes() for p in self.nodes.iterdir()}; self.run_script(); self.assertEqual({p: p.read_bytes() for p in self.nodes.iterdir()}, before)

    def test_the_menus_of_your_tabs_or_the_ones_you_name_or_none(self):
        self.run_script(); self.assertIn("menu=fbg1tvwar", json.loads(self.menus[1].read_text())[2]["path"])
        for m in self.menus: m.write_text(json.dumps(MENU)); Path(str(m) + ".forest-genres").unlink()
        choose = lambda **kodi: (self.kodi / "theme/forest.json").write_text(json.dumps({"kodi": kodi}))
        choose(genre_folders=False); self.assertEqual(self.run_script(), MENU)
        self.home.write_text("[]"); choose(); self.assertEqual(self.run_script(), MENU)
        choose(genre_menus=",".join(GUIDS)); self.assertEqual(len(self.run_script()), 3)

    def test_off_puts_them_back_and_on_does_them_again(self):
        choose = lambda **kodi: (self.kodi / "theme/forest.json").write_text(json.dumps({"kodi": kodi})); before = [m.read_text() for m in self.menus]
        done = self.run_script()
        choose(genre_folders=False)
        self.run_script()
        self.assertEqual([json.loads(m.read_text()) for m in self.menus], [json.loads(b) for b in before])
        self.assertFalse((self.kodi / "theme/genres-were.json").exists())
        choose(); self.assertEqual(self.run_script(), done)
        done[1]["path"] = "plugin://mine"; self.menus[0].write_text(json.dumps(done)); choose(genre_folders=False)         # one of them is yours by now
        self.assertEqual(self.run_script(), [MENU[0], MENU[1], done[1], MENU[3]]); choose(); self.assertEqual(self.run_script(), done, "and yours stays yours")

    def test_off_that_breaks_off_at_the_menu(self):
        """the record goes first: afterwards off works again, and on does them all"""
        choose = lambda **kodi: (self.kodi / "theme/forest.json").write_text(json.dumps({"kodi": kodi}))
        done = self.run_script()
        choose(genre_folders=False)
        replace = os.replace
        def cut(new, path): replace(new, path) if str(path) != str(self.menus[0]) else self.fail("cut")
        with mock.patch("os.replace", cut), self.assertRaisesRegex(AssertionError, "cut"): self.run_script()
        self.assertEqual(json.loads(self.menus[0].read_text()), done); self.assertEqual(self.run_script(), MENU); choose(); self.assertEqual(self.run_script(), done)

    def test_off_on_a_device_from_before_leaves_what_it_does_not_know(self):
        done = self.run_script()
        (self.kodi / "theme/genres-were.json").unlink()
        (self.kodi / "theme/forest.json").write_text('{"kodi": {"genre_folders": false}}')
        self.assertEqual(self.run_script(), done)

    def test_what_you_changed_since_stays(self):
        """with the list of what was done, and on a device from before there was one"""
        for keep_list in (True, False):
            items = self.run_script(); items[1]["path"] = "plugin://mine"; items.append(genre("Suspense")); self.menus[0].write_text(json.dumps(items))
            if not keep_list: Path(str(self.menus[0]) + ".forest-genres").unlink()
            self.assertEqual(self.run_script(), items)


if __name__ == "__main__": unittest.main()
