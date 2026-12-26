"""The settings page in Kodi (script.forest.settings), without Kodi: which lines there are, what a press does, what is written, and that Kodi
is never closed by itself or while something plays. And what it leaves to do for Kodi's next start (forest_start.py, forest_restart.py)."""
import apart        # first: the settings of this machine stay out of it
import http.server, importlib.util, json, os, sys, tempfile, threading, types, unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]; ADDON = ROOT / "script.forest.settings"
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "night"), str(ROOT)]
import accent, forest_restart, forest_settings as f, forest_start, install, make_settings_page, on_device


def load(name, path, **modules):
    spec = importlib.util.spec_from_file_location(name, path); module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, modules), mock.patch.object(sys, "dont_write_bytecode", True): spec.loader.exec_module(module)
    return module


rows = load("forest_page_rows", ADDON / "rows.py")
default = lambda name: f.KNOWN[name][0]


def with_lists(kodi):
    """a Fen Light that has the lists behind the Home rows"""
    p = Path(kodi, "addons/plugin.video.fenlight/resources/lib/caches/navigator_cache.py"); p.parent.mkdir(parents=True); p.write_text("tmdb_movies_on_this_day")


class Lines(unittest.TestCase):
    def names(self, device, get=default, root="/nowhere", kodi="/nowhere"): return [l.name for l in rows.lines(f, device, get, kodi, root)]

    def test_order_and_words_are_those_of_the_other_two_pages(self):
        found = rows.lines(f, "tv", default, "/nowhere", "/nowhere")
        self.assertEqual([(l.heading, l.label) for l in found][:9],
                         [("Look", "Color"), ("", "Text size"), ("", "Motion"), ("Sound", "Sounds"), ("Time and place", "Clock"), ("", "Date"),
                          ("", "Temperature"), ("", "Language"), ("Kodi", "Volume")])
        self.assertEqual([[w for _, w in l.choices] for l in found][1:4], [["Normal", "Large"], ["Full", "Less"], ["Off", "Mist", "Wood", "Dew", "Felt", "Reed", "Chip"]])

    def test_each_device_has_its_own_and_none_that_only_an_installer_can_use(self):
        tv, deck = self.names("tv"), self.names("deck")
        self.assertIn("games_button", tv)
        self.assertNotIn("games_button", deck)
        for name in ("genre_menus", "line_file", "tidy_home"): self.assertNotIn(name, tv + deck)
        self.assertNotIn("photo_seconds", tv); self.assertIn("photo_seconds", self.names("tv", lambda n: "/photos" if n == "photos" else default(n)))

    def test_the_games_letters_only_where_the_games_are(self):
        with tempfile.TemporaryDirectory() as root:
            there = Path(root + rows.GAMES_THERE); there.parent.mkdir(parents=True); there.touch()
            self.assertEqual(self.names("tv", root=root)[:5], ["accent", "text", "motion", "letters", "season_letters"])
            self.assertNotIn("letters", self.names("deck", root=root))
            self.assertNotIn("letters", self.names("tv"))

    def test_what_would_change_nothing_here_is_not_there(self):
        with tempfile.TemporaryDirectory() as kodi:
            def add(name): p = Path(kodi, "addons", name); p.mkdir(parents=True); (p / "addon.xml").touch()
            self.assertEqual({"english", "suggestions", "rows"} & {*self.names("tv", kodi=kodi)}, set())
            self.assertIn("trakt_notice", self.names("tv", kodi=kodi))
            add("plugin.program.autocompletion")
            add("resource.language.en_us")
            gui = Path(kodi, "userdata/guisettings.xml"); gui.parent.mkdir(); gui.write_text('<settings><setting id="locale.country">USA (12h)</setting></settings>')
            self.assertLessEqual({"english", "suggestions"}, {*self.names("tv", kodi=kodi)})
            self.assertNotIn("english", self.names("deck", kodi=kodi))
            gui.write_text('<settings><setting id="locale.country">UK (24h)</setting></settings>')
            self.assertNotIn("english", self.names("tv", kodi=kodi))
            with_lists(kodi)
            for device in ("tv", "deck"): self.assertIn("rows", self.names(device, kodi=kodi))

    def test_every_choice_makes_sense_and_every_default_has_a_word(self):
        for _, group in rows.LINES:
            for name, label, choices, when in group:
                with self.subTest(setting=name):
                    line = rows.Line(name, label, choices, when, ""); self.assertTrue(line.word(default(name)))
                    for value, word in line.choices: self.assertEqual(f.KNOWN[name][1](value), value); self.assertEqual(line.word(value), word)
                    if line.choices: self.assertIn(default(name), [v for v, _ in line.choices] )

    def test_left_and_right(self):
        line = {l.name: l for l in rows.lines(f, "tv", lambda n: "/photos" if n == "photos" else default(n), "/nowhere", "/nowhere")}
        self.assertEqual([line["sounds"].next(v, s) for v, s in (("off", 1), ("off", -1), ("chip", 1))], ["mist", "chip", "off"])
        self.assertEqual((line["accent"].next("#2A5FB0", 1), line["accent"].word("#2A5FB0")), ("forest", "#2A5FB0"))
        self.assertEqual([line["volume"].next(v, s) for v, s in (("keep", 1), ("keep", -1), (100, 1), (0, -1), (83, 1), (83, -1), (50, 1))], [50, None, None, "keep", 85, 80, 55])
        self.assertEqual((line["photo_seconds"].next(300, 1), line["photo_seconds"].word(40), line["night_hours"].word("23-7"),
                          line["photos"].word("/a/My photos/"), line["photos"].word("")), (None, "40 s", "23:00 to 7:00", "My photos", "Off"))

    def test_the_window_has_room_for_them_all_and_is_the_one_its_maker_makes(self):
        self.assertLessEqual(sum(len(g) for _, g in rows.LINES), make_settings_page.ROWS)
        text = make_settings_page.window()
        ET.fromstring(text.encode())
        self.assertEqual((ADDON / "resources/skins/Default/1080i/forest-page.xml").read_text("utf-8"), text)


class Page(unittest.TestCase):
    """default.py with a stand-in Kodi"""
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())); self.kodi, self.theme = self.tmp / "box/.kodi", self.tmp / "box/kodi-theme"
        (self.kodi / "userdata").mkdir(parents=True)
        self.theme.mkdir()
        (self.theme / "forest_settings.py").write_text("")
        self.did, self.answers, self.asked, self.home, self.plays = [], [], [], {}, False
        self.values = {"locale.use24hourclock": "regional", "locale.timeformat": "regional", "locale.temperatureunit": "f",
                       "audiooutput.guisoundmode": 0, "audiooutput.guisoundvolume": 100, "lookandfeel.soundskin": "resource.uisounds.kodi"}
        test = self
        class Window:
            def __init__(self, *a): self.props = {}; self.focus = None
            def setProperty(self, k, v): self.props[k] = v
            def setFocusId(self, n): self.focus = n
            def getFocusId(self): return self.focus
            def close(self): self.closed = True
        class Home:
            def __init__(self, n): assert n == 10000
            def getProperty(self, k): return test.home.get(k, "")
            def setProperty(self, k, v): test.home[k] = v
        class Dialog:
            def yesno(self, *a, **k): test.asked.append((a, k)); return test.answers.pop(0)
            def select(self, *a, **k): return test.answers.pop(0)
            def multiselect(self, heading, names, preselect=None): test.asked.append([names[i] for i in preselect]); return test.answers.pop(0)
            def browseSingle(self, *a, **k): return test.answers.pop(0)
        def rpc(text):
            said = json.loads(text); p = said["params"]
            if said["method"] == "Settings.SetSettingValue": test.did.append((p["setting"], p["value"])); test.values[p["setting"]] = p["value"]; return '{"result": true}'
            if said["method"] == "Settings.GetSettingValue": return json.dumps({"result": {"value": test.values[p["setting"]]}})
            return '{"result": {}}'
        xbmc = types.SimpleNamespace(LOGWARNING=2, log=lambda t, l=0: test.did.append("log: " + t), executebuiltin=self.did.append,
                                     executeJSONRPC=rpc, Player=lambda: types.SimpleNamespace(isPlaying=lambda: test.plays), getLocalizedString=lambda n: "Filme")
        addon = types.SimpleNamespace(Addon=lambda i: types.SimpleNamespace(setSetting=lambda k, v: self.did.append((i, k, v))))
        gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=Home, Dialog=Dialog)
        vfs = types.SimpleNamespace(translatePath=lambda p: self.kodi.as_posix() + "/")
        self.enterContext(mock.patch.object(f, "BOX", (self.tmp / "box").as_posix()))
        self.m = load("forest_page_default", ADDON / "default.py", xbmc=xbmc, xbmcaddon=addon, xbmcgui=gui, xbmcvfs=vfs)
        self.enterContext(mock.patch.object(self.m.subprocess, "Popen", lambda a, **k: self.did.append(a)))
        self.enterContext(mock.patch.dict(sys.modules, forest_restart=forest_restart, forest_start=forest_start))
        self.way = self.enterContext(mock.patch.object(forest_restart, "way", return_value="self"))
        self.page = self.m.Page().begin(f, accent, rows, forest_start)
        self.page.onInit()

    def said(self): return json.loads((self.tmp / "box/forest.json").read_text("utf-8"))
    def at(self, name): self.page.focus = self.page.number([l.name for l in self.page.lines].index(name)); return self.page.focus
    def press(self, name, *keys):
        for key in keys:
            n = self.at(name)
            self.page.onClick(n) if key == "ok" else self.page.onAction(types.SimpleNamespace(getId=lambda key=key: {"left": 1, "right": 2, "back": 92}[key]))
    def shown(self, name): return self.page.props["value.%d" % [l.name for l in self.page.lines].index(name)]

    def test_what_kodi_can_do_at_once_it_does_and_the_rest_says_when(self):
        self.assertEqual((self.m.THEME, self.m.DEVICE, self.page.focus), (self.theme.as_posix(), "tv", 200))
        self.press("clock", "right")
        self.assertEqual((self.said(), self.did, self.shown("clock")), ({"clock": "12"}, [("locale.use24hourclock", "12hours"), ("locale.timeformat", "regional")], "12 hours"))
        self.press("text", "ok")
        self.assertIn("After the next start", self.shown("text"))
        self.press("text", "left")
        self.assertEqual(self.shown("text"), "Normal", "back as it was: nothing waits")
        self.assertEqual(self.said(), {"clock": "12"})
        self.press("clock", "left"); self.assertEqual((self.said(), self.values["locale.use24hourclock"]), ({}, "regional"))

    def test_another_style_picked_in_kodi_meanwhile_is_not_lost(self):
        self.press("sounds", "right")
        self.values[f.SOUNDS] = f.UI + "reed"
        self.press("clock", "right")
        self.assertEqual((self.said()["sounds"], self.values[f.SOUNDS]), ("reed", f.UI + "reed"))

    def test_sounds_there_and_back(self):
        self.press("sounds", "right")
        self.assertEqual(self.did, [("audiooutput.guisoundmode", 1), ("audiooutput.guisoundvolume", 50), ("lookandfeel.soundskin", "resource.uisounds.forest.mist")])
        self.did.clear()
        self.press("sounds", "right"); self.assertEqual(self.did, [("lookandfeel.soundskin", "resource.uisounds.forest.wood")]); self.press("sounds", "left", "left")
        self.assertEqual([self.values[k] for k in (f.MODE, f.LEVEL, f.SOUNDS)], [0, 100, "resource.uisounds.kodi"])
        self.assertTrue((self.theme / "region-was.json").exists(), "until Kodi has kept it")
        self.assertEqual(self.said(), {})

    def test_everybody_elses_keys_stay(self):
        (self.tmp / "box/forest.json").write_text('{"games": {"lists": ["party"]}, "remote": 1, "kodi": {"photos": "/p"}}')
        self.page.fill()
        self.press("weather", "ok")
        self.press("photo_captions", "ok")
        self.assertEqual(self.said(), {"games": {"lists": ["party"]}, "remote": 1, "kodi": {"photos": "/p", "weather": False, "photo_captions": False}})
        f.put("letters", "neon", self.m.THEME)
        f.put("season_letters", False, self.m.THEME)
        self.assertEqual(self.said()["games"], {"lists": ["party"], "letters": "neon", "season_letters": False})
        f.put("letters", "random", self.m.THEME)
        self.assertNotIn("letters", self.said()["games"])

    def test_one_question_at_the_end_and_only_when_something_waits(self):
        self.press("clock", "right"); self.page.finish(); self.assertEqual(self.asked, [])
        self.press("accent", "right"); self.press("volume", "right"); self.answers = [False]; self.page.finish(); (heading, text), words = self.asked[0]
        self.assertEqual((heading, text, words), ("After the next start", "Color, Volume", {"nolabel": "Later", "yeslabel": "Restart Kodi"}))
        self.assertNotIn("RestartApp", self.did)
        self.assertNotIn("Quit", self.did)

    def test_never_while_something_plays(self):
        self.press("accent", "right"); self.plays = True; self.page.finish(); self.assertEqual(self.asked, [])
        self.plays = False; self.answers = [True]; test = self
        with mock.patch.object(self.m, "playing", side_effect=[False, True]): self.page.finish()          # it began while the question was there
        self.assertNotIn("RestartApp", self.did)

    def test_the_ways_to_restart(self):
        self.press("accent", "right"); self.answers = [True, True, True]; self.page.finish(); self.assertEqual(self.did[-1], "RestartApp")
        self.way.return_value = "menu"
        self.page.finish()
        self.assertEqual(self.did[-1], "Quit")
        self.assertEqual(self.did[-2][2:], [self.m.THEME + "/forest_restart.py", str(os.getpid()), "menu"])
        self.way.return_value = None; self.page.finish(); self.assertEqual((self.did[-1], self.asked[-1][1]["yeslabel"]), ("Quit", "Close Kodi"))

    def test_where_nothing_runs_before_kodi_it_is_got_ready_now_also_when_it_goes_back(self):
        ran = []; said = "live: string focuscolor.name ff2c66b8\nlive: bool Forest.Large true\nlive: bool Forest.Less false\nlive: textures\nlive: done\n"
        run = lambda a, **k: ran.append(a[5:]) or types.SimpleNamespace(stdout=said.encode())
        gui = types.SimpleNamespace(create=lambda *a: None, close=lambda: None); self.m.xbmcgui.DialogProgressBG = lambda: gui
        with mock.patch.object(self.m, "DEVICE", "deck"), mock.patch.object(self.m.subprocess, "run", run):
            self.page.fill()
            self.press("trakt_notice", "ok")
            self.assertEqual(self.did, [("plugin.video.themoviedb.helper", "startup_notifications", "true")])
            self.press("text", "right")
            self.press("sounds", "right")
            self.did.clear()
            self.answers = [False]
            self.page.finish()
            self.assertEqual(ran, [["live", "text"]])
            self.assertEqual(self.did, ["Skin.SetString(focuscolor.name,ff2c66b8)", "Skin.SetBool(Forest.Large,true)", "Skin.Reset(Forest.Less)"])
            self.page.touched.clear()
            self.press("text", "left")
            self.asked.clear()
            self.page.finish()
            self.assertEqual((ran[1:], self.asked), ([["live", "text"]], []))

    def test_on_the_mobile_device_nothing_is_got_ready_beside_a_film(self):
        ran = []; self.m.xbmcgui.DialogProgressBG = lambda: types.SimpleNamespace(create=lambda *a: None, close=lambda: None)
        with mock.patch.object(self.m, "DEVICE", "deck"), mock.patch.object(self.m.subprocess, "run",
                                                                            lambda a, **k: ran.append(a[6:]) or types.SimpleNamespace(stdout=b"live: done\n")):
            self.page.fill()
            self.press("text", "right")
            self.press("date", "right")
            self.plays = True
            self.page.finish()
            self.assertEqual((ran, self.asked), ([], []))
            self.assertEqual(forest_start.waiting(self.m.THEME), ["date", "text"])
            self.plays = False
            self.page.touched.clear()
            self.answers = [False]
            self.page.finish()
            self.assertEqual([sorted(r) for r in ran], [["date", "text"]])
            self.assertEqual(len(self.asked), 1)
        self.press("text", "left")
        (self.theme / "later.json").unlink()
        self.press("text", "right")
        self.answers = [False]
        self.page.finish()
        self.assertEqual(forest_start.waiting(self.m.THEME), [], "on the TV the start scripts do it")

    def test_the_pictures_kodi_keeps_are_forgotten(self):
        asked = []
        self.enterContext(mock.patch.object(self.m, "ask", lambda method, **p: asked.append((method, p)) or {"textures": [{"textureid": len(asked)}]}))
        self.page.forget_pictures()
        self.assertEqual([m for m, p in asked], ["Textures.GetTextures", "Textures.RemoveTexture"] * 3)
        self.assertIn("/icons/trakt/", json.dumps(asked))
        self.assertIn("kodi-theme", json.dumps(asked))

    def test_rows_as_they_are_on_home(self):
        with_lists(self.kodi)
        menu = Path(self.kodi.as_posix() + f.NODES + ".json")
        menu.parent.mkdir(parents=True)
        menu.write_text(json.dumps([{"label": "$LOCALIZE[20342]",
                                     "widgets": [{"label": "What Is New",
                                                  "path": "plugin://plugin.video.fenlight/?mode=build_tvshow_list&action=new_seasons_tvshows"},
                                                 {"label": "Highest Rated", "path": "plugin://mine"}]}]))
        self.page.fill()
        self.assertEqual(self.shown("rows"), "1 of 10")
        self.answers = [None]; self.press("rows", "ok"); self.assertEqual(self.asked.pop(), ["New Seasons"]); self.assertFalse((self.tmp / "box/forest.json").exists())
        self.answers = [[f.ROWS.index("New Seasons"), 0]]
        self.press("rows", "ok")
        self.assertEqual(self.said(), {"kodi": {"rows": ["Surprise Me", "New Seasons"]}})
        self.assertIn("2 of 10", self.shown("rows"))
        self.assertIn("After the next start", self.shown("rows"))
        self.answers = [[0]]
        self.press("rows", "ok")
        self.assertEqual(self.asked.pop(), ["Surprise Me", "New Seasons"], "Home and what waits")
        self.answers = [False]
        self.page.finish()
        self.assertEqual((forest_start.waiting(self.m.THEME), forest_start.rows(self.m.THEME)), (["rows"], {"add": ["Surprise Me"], "remove": ["New Seasons"]}))
        self.answers = [[f.ROWS.index("New Seasons")]]
        self.press("rows", "ok")
        self.assertEqual(forest_start.waiting(self.m.THEME), [], "as Home has it: nothing waits")
        self.assertNotIn("After", self.shown("rows"))
        self.answers = [list(range(10))]
        self.press("rows", "ok")
        self.assertEqual((self.said(), forest_start.waiting(self.m.THEME)), ({}, ["rows"]), "all of them is the default, and still something to do")
        self.answers = [0, 0]; self.press("tabs", "ok"); self.assertEqual(self.said()["kodi"]["tabs"], ["Filme", "TV Shows", "Anime", "Browse"])

    def test_the_prompts_controller_map_comes_back(self):
        (self.theme / "joystick.xml").write_text("<keymap/>")
        self.press("stop_prompt", "ok")
        self.assertFalse((self.kodi / "userdata/keymaps").exists())
        self.press("stop_prompt", "ok")
        self.assertEqual((self.kodi / "userdata/keymaps/joystick.xml").read_text(), "<keymap/>"); self.assertIn("Action(reloadkeymaps)", self.did)

    def test_a_controller_map_of_your_own_stays_and_ours_goes_beside_it(self):
        (self.theme / "joystick.xml").write_text("ours: confirm_stop.py")
        own = self.kodi / "userdata/keymaps/joystick.xml"
        own.parent.mkdir()
        own.write_text("mine")
        self.press("stop_prompt", "ok", "ok")
        self.assertEqual((own.read_text(), (own.parent / "forest-joystick.xml").read_text()), ("mine", "ours: confirm_stop.py"))


class ForTheNextStart(unittest.TestCase):
    def setUp(self): self.theme = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_each_job_once_and_the_rows_as_chosen(self):
        self.assertEqual(forest_start.jobs(["rows", "tabs", "genre_folders"], False), ["genre_folders.py", "browse_menu.py", "kodi_home_rows.py", "kodi_home_rows.py choice"])
        self.assertEqual(forest_start.jobs(["accent", "date"], False), [], "the TV's own start scripts do that")
        self.assertEqual(forest_start.jobs(["accent", "date", "rows"], True), ["kodi_home_rows.py choice", "deck-kodi-polish.sh", "kodi-text-motion.sh", "tmdbh-small-fixes.sh", "kodi-night.sh"])

    def test_what_waits_is_done_once(self):
        ran = []
        theme = str(self.theme)
        forest_start.leave(["rows", "volume"], theme, ["Surprise Me"])
        forest_start.leave(["tabs"], theme)
        self.assertEqual(forest_start.waiting(theme), ["tabs", "rows"])
        with mock.patch.object(forest_start, "run", lambda job, *a: ran.append(job) or (True, "")): forest_start.main(theme, theme); forest_start.main(theme, theme)
        self.assertEqual(ran, ["genre_folders.py", "browse_menu.py", "kodi_home_rows.py", "kodi_home_rows.py choice"])
        (self.theme / "later.json").write_text("nonsense")
        self.assertEqual(forest_start.waiting(theme), [])

    def test_beside_an_open_kodi_what_waited_is_done_too(self):
        ran = []; theme = str(self.theme); forest_start.leave(["rows"], theme, ["Surprise Me"]); works = [False]
        def run(job, *a): ran.append(job); return works[0], ""
        with mock.patch.object(forest_start, "run", run):
            forest_start.main(theme, theme, "live", "accent")
            self.assertEqual(ran, ["kodi_home_rows.py choice", "kodi-night.sh"])
            self.assertEqual(forest_start.waiting(theme), ["rows", "accent"], "it did not work: it waits")
            self.assertEqual(forest_start.rows(theme)["add"], ["Surprise Me"])
            works[0] = True
            forest_start.main(theme, theme, "live")
            self.assertEqual(ran[2:], ["kodi_home_rows.py choice", "kodi-night.sh"])
            self.assertFalse((self.theme / "later.json").exists())
        forest_start.leave(["accent"], theme)
        with mock.patch.object(forest_start, "run", lambda *a: forest_start.leave(["tabs"], theme) or (True, "")): forest_start.main(theme, theme, "live", "accent")
        self.assertIn("tabs", forest_start.waiting(theme), "chosen while it was at work")

    def test_the_installer_brings_every_part_to_both_devices(self):
        for device in install.DEVICES:
            out = install.files(device, dict.fromkeys(install.tests(device), True), {})
            d = install.DEVICES[device]
            there = {p.rsplit("/", 1)[1] for p in out if p.rsplit("/", 1)[0] == d["theme"]}
            jobs = {j.split()[0] for table in (forest_start.MENUS, forest_start.LOOK) for group in table.values()
                    for j in group} - ({"genre_folders.py"} if device == "deck" else {"deck-kodi-polish.sh", "kodi-text-motion.sh", "tmdbh-small-fixes.sh"})
            self.assertEqual(jobs - there, set(), device)
            self.assertLessEqual({"forest_start.py", "forest_restart.py", "forest_settings.py", "accent.py", "joystick.xml"}, there)
            for a in on_device.ADDONS: self.assertEqual("%s/addons/%s/addon.xml" % (d["kodi"], a) in out, device == "tv" or a not in ("script.forest.games", "screensaver.forestbloom"), a)

    def test_the_sounds_are_free_whole_and_small(self):
        styles = f.KNOWN["sounds"][1].can.split(", ")[1:]
        self.assertEqual({p.name for p in (ROOT / "sounds").iterdir()}, {f.UI + s for s in styles})
        self.assertLess(sum(p.stat().st_size for p in (ROOT / "sounds").rglob("*") if p.is_file()), 1 << 20)
        for s in styles:
            folder = ROOT / "sounds" / (f.UI + s)
            addon = ET.parse(folder / "addon.xml").getroot()
            self.assertEqual((addon.get("id"), addon.findtext(".//license")), (folder.name, "CC0-1.0"))
            for used in ET.parse(folder / "resources/sounds.xml").getroot().iter("file"): self.assertTrue((folder / "resources" / used.text).is_file(), used.text)


class Restart(unittest.TestCase):
    def test_which_way_there_is(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())); proc = root / "proc"
        def kodi(*words):
            (proc / "7").mkdir(parents=True, exist_ok=True)
            (proc / "3").mkdir(exist_ok=True)
            (proc / "7/stat").write_text("7 (kodi.bin) S 3 1 1")
            (proc / "3/cmdline").write_bytes(b"\0".join(w.encode() for w in words) + b"\0")
        way = lambda: forest_restart.way(7, str(root / "theme"), str(proc))
        with mock.patch.object(forest_restart, "ROOT", root.as_posix()):
            kodi("/bin/sh", "/app/bin/kodi"); self.assertEqual(way(), "self"); kodi("/bin/bash", "/usr/bin/batocera-kodilauncher"); self.assertIsNone(way())
            (root / "theme").mkdir(); (root / "userdata/system").mkdir(parents=True); self.assertIsNone(way())
            (root / "userdata/roms/kodi").mkdir(parents=True); (root / "userdata/roms/kodi/Kodi.kodi").touch(); self.assertEqual(way(), "entry")

    def test_the_games_menu_opens_it(self):
        """a menu of the test's own, at a port of its own"""
        asked = []
        class Menu(http.server.BaseHTTPRequestHandler):
            def answer(self, text): self.send_response(200); self.end_headers(); self.wfile.write(text)
            def do_GET(self): asked.append(self.path); self.answer(b'{"msg":"NO GAME RUNNING"}' if len(asked) > 1 else b'{"path": "x"}')
            def do_POST(self): asked.append((self.path, self.rfile.read(int(self.headers["Content-Length"])).decode())); self.answer(b"OK")
            def log_message(self, *a): pass
        server = http.server.HTTPServer(("127.0.0.1", 0), Menu)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with mock.patch.object(forest_restart, "MENU",
                               "http://127.0.0.1:%d" % server.server_port), mock.patch.object(forest_restart, "gone", lambda pid: True), mock.patch.object(forest_restart.time, "sleep", lambda s: None):
            self.assertEqual(forest_restart.main("1", "entry"), 0)
        self.assertEqual(asked, ["/runningGame", "/runningGame", ("/launch", forest_restart.ENTRY)])


if __name__ == "__main__": unittest.main()
