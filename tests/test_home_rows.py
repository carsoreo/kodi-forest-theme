"""kodi_home_rows.py against a throw-away Kodi tree (KODI_DIR), run in this process with pgrep and the clock replaced."""
import apart        # first: the settings of this machine stay out of it
import contextlib, io, json, os, re, runpy, shutil, sqlite3, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))        # forest_settings.py, which lies in the theme folder on a device
SKIN_SETTINGS = '<settings version="2">\n    <setting id="Shortcuts.RebuildDateTime" type="string">1</setting>\n</settings>\n'
row = lambda label, action: {"label": label, "path": "plugin://plugin.video.fenlight/?mode=x&action=" + action, "target": "videos", "guid": "guid-" + action}
MENU = [{"label": "Movies", "widgets": [row("My Watchlist", "trakt_watchlist"), row("Trending", "trakt_movies_trending"), row("Popular", "tmdb_movies_popular")]},
        {"label": "TV Shows", "widgets": [row("Up Next", "next"), row("Trending", "trakt_tv_trending")]},
        {"label": "Anime", "widgets": [row("Trending", "trakt_anime_trending"),
                                       dict(row("Up Next", "x"), path="plugin://plugin.video.fenlight/?mode=build_next_episode&is_anime_list=true&name=Up+Next")]},
        {"label": "Music", "widgets": [row("Artists", "artists")]}]


class HomeRows(unittest.TestCase):
    def setUp(self):
        self.kodi = Path(tempfile.mkdtemp(prefix="home-rows-"))
        self.addCleanup(shutil.rmtree, self.kodi, True)
        nodes = self.kodi / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"
        nodes.mkdir(parents=True)
        (self.kodi / "userdata/addon_data/skin.arctic.fuse.2").mkdir()
        self.settings = self.kodi / "userdata/addon_data/skin.arctic.fuse.2/settings.xml"
        self.settings.write_text(SKIN_SETTINGS, encoding="utf8")
        self.menu = nodes / "skinvariables-shortcut-1101menu.json"
        self.menu.write_text(json.dumps(MENU, indent=4), encoding="utf8")
        self.choose(tidy_home=True)             # as on every installation from before 1.9.0

    def choose(self, **kodi):
        theme = self.kodi / "kodi-theme"; theme.mkdir(exist_ok=True); (theme / "forest.json").write_text(json.dumps({"kodi": kodi}), encoding="utf8")

    def test_a_new_installation_only_gets_rows(self):
        """Up Next stays where you have it, and a Music tab with no songs yet is yours to keep"""
        self.choose(); menu = json.loads(self.menu.read_text(encoding="utf8")); menu[3].update(path="musicdb://", widgets=[dict(MENU[3]["widgets"][0], path="musicdb://artists/")])
        self.menu.write_text(json.dumps(menu), encoding="utf8"); self.run_script()
        self.assertEqual(self.labels()["Anime"], ["Trending", "Up Next", "New Seasons"]); self.assertEqual(self.labels()["Music"], ["Artists"])

    def test_the_rows_you_chose_and_the_rest_later(self):
        self.choose(rows=["New Seasons", "Highest Rated"]); self.run_script()
        self.assertEqual(self.labels()["Movies"], ["My Watchlist", "Trending", "Popular", "Highest Rated"])
        self.assertEqual(self.labels()["TV Shows"], ["Up Next", "Trending", "New Seasons", "Highest Rated"])
        self.choose(); self.run_script(); self.assertIn("Surprise Me", self.labels()["Movies"]); self.assertEqual(self.labels()["Movies"].count("Highest Rated"), 1)

    def test_none_and_tabs_in_another_language(self):
        self.choose(rows=False); self.run_script(); self.assertEqual(self.labels(), {t["label"]: [r["label"] for r in t["widgets"]] for t in MENU})
        menu = [dict(MENU[0], label="Filme"), dict(MENU[1], label="$LOCALIZE[20343]"), MENU[2]]; self.menu.write_text(json.dumps(menu), encoding="utf8")
        self.choose(tabs=["Filme", "Serien", "Anime", "Browse"]); self.run_script()
        self.assertIn("Surprise Me", self.labels()["Filme"]); self.assertIn("Binge-Worthy", self.labels()["$LOCALIZE[20343]"])

    def test_from_the_settings_page_home_has_the_rows_you_ticked(self):
        """also one you took out by hand before; one of your own stays where it is"""
        self.run_script()
        menu = json.loads(self.menu.read_text(encoding="utf8"))
        menu[0]["widgets"] = [r for r in menu[0]["widgets"] if r["label"] != "Surprise Me"]
        self.menu.write_text(json.dumps(menu), encoding="utf8")
        self.run_script(); self.assertNotIn("Surprise Me", self.labels()["Movies"]); before = self.settings.read_text(encoding="utf8")
        rows = [r for r in menu[1]["widgets"] if r["label"] != "Highest Rated"]
        next(r for r in rows if r["label"] == "New Seasons")["label"] = "What Is New"
        menu[1]["widgets"] = rows
        self.menu.write_text(json.dumps(menu), encoding="utf8")
        was = self.labels()
        change = json.dumps({"add": ["Surprise Me"], "remove": ["New Seasons"]})
        self.assertIn("live: string Shortcuts.RebuildDateTime 3000", self.run_script(kodi_running=True, clock=3000, words=("choice", change), FOREST_LIVE="1"))
        self.assertEqual(self.settings.read_text(encoding="utf8"), before, "Kodi would write its own over it")
        now = self.labels()
        self.assertEqual((now["TV Shows"], now["Anime"]),
                         ([n for n in was["TV Shows"] if n != "What Is New"], [n for n in was["Anime"] if n != "New Seasons"]),
                         "by its list, whatever its name, and no other row comes or goes")
        self.assertEqual(sorted(now["Movies"]), sorted(was["Movies"] + ["Surprise Me"]))
        self.choose()
        self.run_script()
        self.assertEqual(self.labels(), now, "an install leaves it so")

    def test_the_page_knows_the_same_rows(self):
        text = (ROOT / "kodi_home_rows.py").read_text("utf-8"); table = eval(re.search(r"^ROWS = (\{.*?^\})", text, re.S | re.M)[1]); found = {}
        for rows in table.values():
            for label, _, _, action in rows: found.setdefault(label, set()).add(action.split("&")[0])
        sys.path.insert(0, str(ROOT / "tools")); import forest_settings; self.assertEqual(found, {n: set(l) for n, l in forest_settings.ROW_LISTS.items()})

    def run_script(self, kodi_running=False, clock=2000, words=(), **env):
        pgrep = mock.Mock(return_value=types.SimpleNamespace(returncode=0 if kodi_running else 1))
        with mock.patch.dict(os.environ, {"KODI_DIR": str(self.kodi)}, **env), mock.patch.object(sys, "argv", ["kodi_home_rows.py", *words]), mock.patch("subprocess.run", pgrep), \
                mock.patch("time.time", return_value=clock), contextlib.redirect_stdout(io.StringIO()) as out:
            runpy.run_path(str(ROOT / "kodi_home_rows.py"))
        return out.getvalue()

    def labels(self):
        return {tab["label"]: [r["label"] for r in tab["widgets"]] for tab in json.loads(self.menu.read_text(encoding="utf8"))}

    def labels_of(self, tab): return [r["label"] for r in json.loads(self.menu.read_text(encoding="utf8"))[tab]["widgets"]]

    def test_rows_go_where_they_belong_and_a_second_run_changes_nothing(self):
        self.run_script()
        self.assertEqual(self.labels(), {
            "Movies": ["My Watchlist", "Surprise Me", "Trending", "Top 10 This Week", "Released on This Day", "Popular", "Because You Watched",
                "Finish the Series", "Highest Rated", "Under 90 Minutes"],
            "TV Shows": ["Up Next", "My Shows This Week", "New Seasons", "Trending", "Top 10 This Week", "Binge-Worthy", "Because You Watched", "Highest Rated"],
            "Anime": ["Up Next", "New Seasons", "Trending"],
            "Music": ["Artists"]})
        new = json.loads(self.menu.read_text(encoding="utf8"))[0]["widgets"][4]
        self.assertEqual(new["path"], "plugin://plugin.video.fenlight/?mode=build_movie_list&name=Released+on+This+Day&action=tmdb_movies_on_this_day")
        self.assertIn(">2000<", self.settings.read_text(encoding="utf8"))                    # a menu rebuild is asked for
        self.assertEqual(json.loads((self.menu.parent / (self.menu.name + ".before-home-rows")).read_text(encoding="utf8")), MENU)
        once = self.menu.read_bytes()
        self.run_script(clock=3000)
        self.assertEqual(self.menu.read_bytes(), once)
        self.assertIn(">2000<", self.settings.read_text(encoding="utf8"))                    # and no second rebuild

    def test_a_skin_that_never_rebuilt_its_menus_is_asked_to_and_without_settings_nothing_changes(self):
        self.settings.unlink(); before = self.menu.read_bytes()
        with self.assertRaises(FileNotFoundError): self.run_script()
        self.assertEqual(self.menu.read_bytes(), before)
        self.settings.write_text('<settings version="2">\n</settings>\n', encoding="utf8"); self.run_script()
        self.assertIn('<setting id="Shortcuts.RebuildDateTime" type="string">2000</setting>\n</settings>', self.settings.read_text(encoding="utf8"))

    def test_a_row_you_deleted_or_moved_stays_that_way(self):
        self.run_script()
        menu = json.loads(self.menu.read_text(encoding="utf8"))
        menu[0]["widgets"] = [r for r in menu[0]["widgets"] if r["label"] != "Highest Rated"]
        menu[2]["widgets"].reverse()                                                         # Anime: Up Next last again
        self.menu.write_text(json.dumps(menu, indent=4), encoding="utf8")
        before = self.menu.read_bytes()
        self.run_script(clock=3000)
        self.assertEqual(self.menu.read_bytes(), before)

    def test_a_row_deleted_before_the_list_was_kept_stays_deleted_and_an_emptied_list_brings_it_back(self):
        self.run_script()
        menu, record = json.loads(self.menu.read_text(encoding="utf8")), Path(str(self.menu) + ".forest-rows")
        menu[0]["widgets"] = [r for r in menu[0]["widgets"] if r["label"] != "Highest Rated"]
        menu[2]["widgets"] = [r for r in menu[2]["widgets"] if r["label"] != "New Seasons"]
        menu[1]["widgets"] = [r for r in menu[1]["widgets"] if r["label"] != "My Shows This Week"]      # newer than the first version
        self.menu.write_text(json.dumps(menu, indent=4), encoding="utf8"); record.unlink()
        self.run_script()
        self.assertNotIn("Highest Rated", self.labels()["Movies"]); self.assertIn("New Seasons", self.labels()["Anime"])
        self.assertEqual(self.labels()["TV Shows"][:3], ["Up Next", "My Shows This Week", "New Seasons"])
        record.write_text("[]", encoding="utf8"); self.run_script()
        self.assertIn("Highest Rated", self.labels()["Movies"])

    def test_an_install_from_1_3_0_gets_the_new_rows_once(self):
        menu, record = json.loads(json.dumps(MENU)), Path(str(self.menu) + ".forest-rows")
        menu[0]["widgets"].insert(1, row("Recommended For You", "trakt_recommendations"))
        self.menu.write_text(json.dumps(menu), encoding="utf8")
        (self.menu.parent / (self.menu.name + ".before-home-rows")).write_text("[]", encoding="utf8")
        record.write_text(json.dumps(["Movies: tmdb_movies_on_this_day", "Movies: tmdb_movies_highest_rated", "Movies: tmdb_movies_under_90_minutes",
                                      "TV Shows: this_week", "TV Shows: new_seasons_tvshows", "TV Shows: tmdb_tv_binge_worthy", "TV Shows: tmdb_tv_highest_rated",
                                      "Anime: new_seasons_tvshows&is_anime_list=true"]), encoding="utf8")
        self.run_script()
        self.assertEqual(self.labels()["Movies"],
                         ["My Watchlist", "Surprise Me", "Recommended for You", "Because You Watched", "Finish the Series", "Trending", "Top 10 This Week", "Popular"])
        self.assertEqual(self.labels()["TV Shows"], ["Up Next", "Trending", "Top 10 This Week", "Because You Watched"])
        tile = json.loads(self.menu.read_text(encoding="utf8"))[0]["widgets"][1]
        self.assertEqual(tile["widget_style"], "Landscape")
        self.assertTrue(dict(parse_qsl(tile["path"]))["picture"].endswith("kodi-theme/browse/surprise.jpg"), tile["path"])
        self.assertTrue((ROOT / "browse-art/out/surprise.jpg").is_file())
        menu = json.loads(self.menu.read_text(encoding="utf8")); del menu[0]["widgets"][1]          # deleted: stays that way
        self.menu.write_text(json.dumps(menu), encoding="utf8")
        self.run_script(clock=3000)
        self.assertNotIn("Surprise Me", self.labels()["Movies"])

    def test_a_tab_without_rows_gets_them(self):
        self.menu.write_text(json.dumps([{"label": "Movies"}, {"label": "Search"}]), encoding="utf8")
        self.run_script()
        self.assertEqual(self.labels_of(0),
                         ["Surprise Me", "Because You Watched", "Finish the Series", "Released on This Day", "Top 10 This Week", "Highest Rated", "Under 90 Minutes"])
        self.assertEqual(json.loads(self.menu.read_text(encoding="utf8"))[1], {"label": "Search"})

    def test_a_list_fen_light_lacks_is_left_out_until_it_has_it(self):
        code = self.kodi / "addons/plugin.video.fenlight/resources/lists.py"
        code.parent.mkdir(parents=True)
        old = "tmdb_movies_on_this_day tmdb_movies_highest_rated tmdb_movies_under_90_minutes this_week tmdb_tv_binge_worthy tmdb_tv_highest_rated"
        code.write_text(old, encoding="utf8")
        self.run_script()
        self.assertNotIn("New Seasons", sum(self.labels().values(), []))
        self.assertIn("Binge-Worthy", self.labels()["TV Shows"])
        code.write_text(old + " new_seasons_tvshows", encoding="utf8")
        self.run_script()
        self.assertEqual(self.labels()["TV Shows"][:3], ["Up Next", "My Shows This Week", "New Seasons"])
        self.assertEqual(self.labels()["Anime"], ["Up Next", "New Seasons", "Trending"])

    def music(self, songs):
        menu = MENU[:2] + [{"label": "Music", "path": "musicdb://", "widgets": [{"label": "Artists", "path": "musicdb://artists/"}]}]
        self.menu.write_text(json.dumps(menu, indent=4), encoding="utf8")
        (self.kodi / "userdata/Database").mkdir()
        con = sqlite3.connect(self.kodi / "userdata/Database/MyMusic83.db")
        con.execute("CREATE TABLE song (idSong integer)")
        con.executemany("INSERT INTO song VALUES (?)", [(n,) for n in range(songs)])
        con.commit(); con.close()
        return menu

    def test_a_music_tab_over_an_empty_library_is_taken_out_and_the_menu_from_before_kept(self):
        menu = self.music(songs=0)
        self.run_script()
        self.assertEqual(list(self.labels()), ["Movies", "TV Shows"])
        self.assertEqual(json.loads((self.menu.parent / (self.menu.name + ".before-music-tab")).read_text(encoding="utf8")), menu)
        self.menu.write_text(json.dumps(menu, indent=4), encoding="utf8")                    # put back, as the docs say
        self.run_script()
        self.assertIn("Music", self.labels())

    def test_a_music_tab_with_songs_behind_it_stays(self):
        self.music(songs=2)
        self.run_script()
        self.assertEqual(list(self.labels()), ["Movies", "TV Shows", "Music"])

    def test_names_go_into_title_case_in_every_menu_file(self):
        menu = [{"label": "Movies", "widgets": [row("Recommended For You", "trakt_recommendations")]}]
        self.menu.write_text(json.dumps(menu, indent=4), encoding="utf8")
        tiles = self.menu.parent / "skinvariables-shortcut-tiles.json"
        tiles.write_text(json.dumps([{"label": "Recommended For You"}, {"label": "Because you watched"}, {"label": "Movies"}]), encoding="utf8")
        self.run_script()
        self.assertEqual(self.labels()["Movies"][0], "Recommended for You")
        self.assertEqual([t["label"] for t in json.loads(tiles.read_text(encoding="utf8"))], ["Recommended for You", "Because You Watched", "Movies"])
        self.assertEqual(json.loads((tiles.parent / (tiles.name + ".before-home-rows")).read_text(encoding="utf8"))[0]["label"], "Recommended For You")
        self.assertIn(">2000<", self.settings.read_text(encoding="utf8"))                    # the skin rebuilds its menus
        once = tiles.read_bytes()
        self.run_script(clock=3000)
        self.assertEqual(tiles.read_bytes(), once)

    def test_refuses_while_kodi_runs(self):
        with self.assertRaises(AssertionError): self.run_script(kodi_running=True)
        self.assertEqual(json.loads(self.menu.read_text(encoding="utf8")), MENU)


if __name__ == "__main__":
    unittest.main()
