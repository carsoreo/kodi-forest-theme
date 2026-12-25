"""browse-art/browse_menu.py against a throw-away Kodi tree (KODI_DIR)."""
import apart        # first: the settings of this machine stay out of it
import contextlib, io, json, os, runpy, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))        # forest_settings.py, which lies in the theme folder on a device
SKIN_SETTINGS = '<settings version="2">\n    <setting id="Shortcuts.RebuildDateTime" type="string">1</setting>\n</settings>\n'
MINE = {"label": "My row", "path": "plugin://script.skinvariables/?menu=mine", "guid": "guid-mine"}
OLD = {"label": "Browse", "path": "plugin://script.skinvariables/?info=x&menu=fbbrowse2&skin=y", "guid": "guid-browse-menu"}


class BrowseMenu(unittest.TestCase):
    def setUp(self):
        self.kodi = Path(tempfile.mkdtemp(prefix="browse-")); self.addCleanup(shutil.rmtree, self.kodi, True)
        self.nodes = self.kodi / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"; self.nodes.mkdir(parents=True)
        self.settings = self.kodi / "userdata/addon_data/skin.arctic.fuse.2/settings.xml"; self.settings.parent.mkdir()
        self.settings.write_text(SKIN_SETTINGS, encoding="utf-8")

    def write(self, name, data): (self.nodes / f"skinvariables-shortcut-{name}.json").write_text(json.dumps(data), encoding="utf-8")
    def read(self, name): return json.loads((self.nodes / f"skinvariables-shortcut-{name}.json").read_text(encoding="utf-8"))
    def rows(self): return self.read("1101menu")[0].get("widgets")

    def run_script(self):
        with mock.patch.dict(os.environ, {"KODI_DIR": str(self.kodi)}), contextlib.redirect_stdout(io.StringIO()):
            os.environ.pop("KODI_THEME", None)
            with contextlib.suppress(SystemExit): runpy.run_path(str(ROOT / "browse-art/browse_menu.py"))

    def test_first_run_then_again_then_deleted(self):
        self.write("1101menu", [{"label": "Browse"}])
        self.run_script(); self.assertEqual([r["guid"] for r in self.rows()], ["guid-browse-menu"]); self.assertEqual(len(self.read("fbbrowse4_11")), 11)
        self.assertNotIn(">1<", self.settings.read_text(encoding="utf-8"))                   # a menu rebuild is asked for
        before = [p.read_bytes() for p in sorted(self.nodes.iterdir())]; self.settings.write_text(SKIN_SETTINGS, encoding="utf-8")
        self.run_script(); self.assertEqual([p.read_bytes() for p in sorted(self.nodes.iterdir())], before)
        self.assertIn(">1<", self.settings.read_text(encoding="utf-8"))                      # and no second one
        self.write("1101menu", [{"label": "Browse", "widgets": [MINE]}])
        self.run_script(); self.assertEqual(self.rows(), [MINE])

    def test_a_skin_that_never_rebuilt_its_menus_is_asked_to(self):
        self.write("1101menu", [{"label": "Browse"}]); self.settings.write_text('<settings version="2">\n</settings>\n', encoding="utf-8"); self.run_script()
        self.assertRegex(self.settings.read_text(encoding="utf-8"), r'<setting id="Shortcuts.RebuildDateTime" type="string">\d+</setting>\n</settings>')

    def test_the_older_row_gets_the_new_section_and_keeps_your_rows_and_tiles(self):
        tile = lambda name: {"label": name.title(), "path": "x", "guid": "guid-bm-" + name}
        tools = {"label": "Tools", "path": "ActivateWindow(x)", "guid": "guid-tools"}
        films = dict(tile("movies"), label="Films")
        self.write("fbbrowse2", [tile("favorites"), films, tools])                           # moved, renamed, the rest deleted
        self.write("1101menu", [{"label": "Browse", "widgets": [MINE, OLD]}])
        self.run_script()
        self.assertEqual(self.rows()[0], MINE); self.assertIn("menu=fbbrowse4_11&", self.rows()[1]["path"])
        tiles = self.read("fbbrowse4_11")
        self.assertEqual([t["label"] for t in tiles], ["Favorites", "Films", "By Runtime", "Year in Review", "Tools"]); self.assertEqual(tiles[1], films)

    def test_a_tab_with_another_name_and_a_run_that_broke_off(self):
        tonight = {"label": "What Fits Tonight", "path": "x", "guid": "guid-bm-tonight"}     # written, but not yet in the list
        self.write("fbbrowse2", [tonight]); self.write("1101menu", [{"label": "Browse"}, {"label": "Sections", "widgets": [OLD]}])
        self.run_script()
        self.assertEqual([t["label"] for t in self.read("fbbrowse4_11")], ["What Fits Tonight", "Year in Review"]); self.assertNotIn("widgets", self.read("1101menu")[0])
        self.assertIn("menu=fbbrowse4_11&", self.read("1101menu")[1]["widgets"][0]["path"])
        menu = [{"label": "Movies"}]; self.write("1101menu", menu); self.run_script(); self.assertEqual(self.read("1101menu"), menu)

    def test_the_old_wording_is_replaced_and_yours_is_not(self):
        tonight = {"label": "What Fits Tonight", "path": "plugin://plugin.video.fenlight/?name=What+Fits+Tonight&mode=navigator.fits_tonight",
                   "plot": "Next Episodes and your Trakt watchlist, cut to the time you have.", "guid": "guid-bm-tonight"}
        people = {"label": "Actors", "path": "x", "plot": "Popular actors and directors, and everything they made.", "guid": "guid-bm-people"}
        search = {"label": "Search", "path": "x", "plot": "My own words", "guid": "guid-bm-search"}
        self.write("fbbrowse3_10", [tonight, people, search])
        (self.nodes / "fbbrowse.forest-tiles").write_text(json.dumps("movies tv anime discover search lists favorites people random tonight".split()), encoding="utf-8")
        self.write("1101menu", [{"label": "Browse", "widgets": [dict(OLD, path=OLD["path"].replace("fbbrowse2", "fbbrowse3_10"))]}])
        self.run_script(); tiles = self.read("fbbrowse4_11")
        self.assertIn("menu=fbbrowse4_11&", self.rows()[0]["path"]); self.assertNotIn(">1<", self.settings.read_text(encoding="utf-8"))
        self.assertEqual([(t["label"], t["plot"]) for t in tiles],
                         [("By Runtime", "Next Episodes and Trakt Watchlist"), ("Actors", "Actors and directors"), ("Search", "My own words"),
                          ("Year in Review", "Hours, genres, directors, actors")])
        self.assertEqual([t["path"] for t in tiles], ["plugin://plugin.video.fenlight/?name=By+Runtime&mode=navigator.fits_tonight", "x", "x",
                          "plugin://plugin.video.fenlight/?name=Year+in+Review&mode=navigator.year_in_review"])
        self.settings.write_text(SKIN_SETTINGS, encoding="utf-8"); self.run_script()
        self.assertEqual(self.read("fbbrowse4_11"), tiles); self.assertIn(">1<", self.settings.read_text(encoding="utf-8"))       # nothing left to do

    def test_a_row_you_pointed_at_something_else_is_left_alone(self):
        row = dict(OLD, path="plugin://plugin.video.fenlight/?mode=x")
        self.write("fbbrowse2", []); self.write("1101menu", [{"label": "Browse", "widgets": [row]}])
        self.run_script(); self.assertEqual(self.rows(), [row])

    def test_a_section_fen_light_lacks_is_left_out_until_it_has_it(self):
        self.write("1101menu", [{"label": "Browse"}])
        code = self.kodi / "addons/plugin.video.fenlight/navigator.py"; code.parent.mkdir(parents=True)
        names = "main discover search my_content favorites people random_lists"
        code.write_text(names, encoding="utf-8"); self.run_script()
        self.assertNotIn("By Runtime", [t["label"] for t in self.read("fbbrowse4_9")]); self.assertIn("menu=fbbrowse4_9&", self.rows()[0]["path"])
        code.write_text(names + " fits_tonight", encoding="utf-8"); self.run_script()
        self.assertEqual(self.read("fbbrowse4_10")[7]["label"], "By Runtime"); self.assertIn("menu=fbbrowse4_10&", self.rows()[0]["path"])


if __name__ == "__main__":
    unittest.main()
