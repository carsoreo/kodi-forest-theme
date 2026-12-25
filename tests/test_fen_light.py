"""The Forest look for Fen Light (fenlight/): put in, again, another colour, an update, undone, on a small stand-in that is written here.
None of Fen Light's own files are in this repository. With an untouched copy of the add-on in tests/upstream/fenlight-original (git leaves
that folder out) the same is done to it, its own program fills the windows, and every added line is held against its text."""
import contextlib, importlib.util, io, re, shutil, sys, tempfile, types, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent; HERE = ROOT / "fenlight"; REAL = ROOT / "tests/upstream/fenlight-original"
sys.path[:0] = [str(HERE), str(ROOT / "night"), str(ROOT / "tools"), str(ROOT)]
import apart        # first: the settings of this machine stay out of it
import accent, forest_look, install, look, on_device, windows

ADDON = '<addon id="plugin.video.fenlight" version="%s" name="stand-in"/>\n'
# as little as the edits need, written for this test
FILES = {look.HOOK: "def create(info):\r\n\tif info:\r\n\t\tfunction = manual_function_import(info)\r\n\t\treturn function()\r\n",
         look.SKIN + "1080i/extras.xml": '<window>\r\n<font>font13</font> <!-- FENLIGHT_30 -->\r\n</window>\r\n',
         look.SKIN + "1080i/playback_notifications.xml": "<window><controls/></window>",
         look.SKIN + "1080i/ok.xml": '<window id="1">\r\n<control type="image">\r\n<texture colordiffuse="FFCCCCCC">a.png</texture>\r\n<visible>Control.HasFocus(1)</visible></control>'
                                     '<control type="image"><texture colordiffuse="FFCCCCCC">a.png</texture></control><textcolor>FFCCCCCC</textcolor><label>[UPPERCASE]a[/UPPERCASE]</label></window>',
         look.LIB + "indexers/episodes.py": "def rows(season, episode, handle):\n\tone.setLabel(display)\n\tkodi_utils.set_sort_way(handle, 'episodes')\n\ttext = '%sx%s - ' % (a, b)\n\ttwo.setLabel(display)"}


def tree(root): return {p.relative_to(root).as_posix(): p.read_bytes() for p in Path(root).rglob("*") if p.is_file()}


class StandIn(unittest.TestCase):
    def setUp(self):
        self.kodi = Path(tempfile.mkdtemp(prefix="fen-")); self.addCleanup(shutil.rmtree, self.kodi, True); self.root = self.kodi / "addons/plugin.video.fenlight"
        self.install(); self.known = {"version": "2.1.63", "files": {rel: look.digest(data) for rel, data in tree(self.root).items() if rel != "addon.xml"}}
        parts = {name: edits for name, edits in look.PARTS.items() if set(edits) <= set(FILES)}
        for name, value in (("PARTS", parts), ("busy", lambda: False), ("THEME", "/theme")):
            patch = mock.patch.object(look, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.colour()

    def colour(self, name="forest"):
        patch = mock.patch.object(accent, "read", lambda: (accent.colour(name), "")); patch.start(); self.addCleanup(patch.stop)

    def install(self, version="2.1.63", **files):
        shutil.rmtree(self.root, True); (self.root / look.SKIN / "media").mkdir(parents=True); (self.root / "addon.xml").write_text(ADDON % version)
        for rel, text in FILES.items(): (self.root / rel).parent.mkdir(parents=True, exist_ok=True); (self.root / rel).write_bytes(files.get(Path(rel).stem, text).encode())

    def copy(self): return look.Copy(str(self.kodi), self.known)
    def run_it(self, do): said, code = getattr(look, do)(self.copy()); return "\n".join(said), code

    def test_put_in_again_and_undone(self):
        before = tree(self.root); self.assertEqual(look.state(self.copy())[0], "WARN")
        said, code = self.run_it("apply"); self.assertEqual(code, 0); self.assertIn("all 4 parts", said); done = tree(self.root)
        self.assertIn(b"\t\tfrom windows import forest_look", done[look.HOOK])
        self.assertEqual(done[look.HOOK].count(b"\r\n"), done[look.HOOK].count(b"\n"))
        compile(done[look.HOOK], "hook", "exec")
        lists = done[look.LIB + "indexers/episodes.py"].decode()
        compile(lists, "lists", "exec")
        self.assertIn("text = 'S%s E%s \\u00b7 ' % (season, episode)", lists)
        self.assertEqual(lists.count("setLabel(display)"), 1)
        self.assertIn("'%L'", lists)
        dialog = done[look.SKIN + "1080i/ok.xml"].decode()
        self.assertEqual(re.findall("[0-9A-F]{8}", dialog), ["FF187542", "FF3A3D3C", "FFF3F1EA"])
        self.assertIn("<label>a</label>", dialog)
        self.assertIn('<window id="1"><!-- forest-fenlight', dialog)
        self.assertEqual(look.state(self.copy())[0], "OK"); self.assertIn("nothing new", self.run_it("apply")[0]); self.assertEqual(tree(self.root), done)
        self.assertEqual(self.run_it("undo")[1], 0)
        self.assertEqual(tree(self.root), before)
        self.assertIn("nothing to undo", self.run_it("undo")[0])
        self.assertEqual(tree(self.root), before)

    def test_another_colour(self):
        self.run_it("apply"); page = look.SKIN + "1080i/extras.xml"; self.assertIn(b"FF187542", tree(self.root)[page]); kept = tree(self.root)[page + look.KEPT]
        self.colour("blue")
        self.run_it("apply")
        text = tree(self.root)[page]
        self.assertNotIn(b"FF187542", text)
        self.assertIn(accent.palette(accent.colour("blue"))["area"][1:].encode(), text)
        self.assertEqual(tree(self.root)[page + look.KEPT], kept)

    def test_a_window_that_is_another_stays_whole(self):
        self.install("2.1.70", extras="<window>new</window>"); was = tree(self.root); said = self.run_it("apply")[0]; now = tree(self.root); page = look.SKIN + "1080i/extras.xml"
        self.assertIn("made for Fen Light 2.1.63, yours is 2.1.70: title page left as it was", said)
        self.assertEqual(now[page], was[page])
        self.assertNotIn(page + look.KEPT, now)
        self.assertIn(b"forest_look", now[look.HOOK]); self.assertIn("title page without it", look.state(self.copy())[1])
        self.install("2.1.70", base_window="pass\n")
        was = tree(self.root)
        said = self.run_it("apply")[0]
        self.assertIn("title page, next-episode card left as it was", said)
        now = tree(self.root)
        for rel in (look.HOOK, page, look.SKIN + "1080i/playback_notifications.xml"): self.assertEqual(now[rel], was[rel])
        self.assertFalse([p for p in now if "forest_look" in p])

    def test_the_same_version_with_changes_of_its_own(self):
        self.install(extras="<window>mine</window>"); self.assertIn("yours is a changed 2.1.63", self.run_it("apply")[0])

    def test_a_place_that_is_missing_or_there_twice(self):
        for text in ("a = 1\n", "function = manual_function_import(1)\nfunction = manual_function_import(1)\n"):
            with self.assertRaises(look.Other): look.hook(text)

    def test_after_an_update_it_asks_to_be_put_in_again(self):
        self.run_it("apply"); self.install(); level, said = look.state(self.copy()); self.assertEqual(level, "WARN"); self.assertIn("Run the installer again", said)
        self.run_it("apply"); self.assertEqual(look.state(self.copy())[0], "OK")

    def test_an_old_original_does_not_come_back_over_an_updated_file(self):
        self.run_it("apply"); page = self.root / look.SKIN / "1080i/extras.xml"; page.write_text("<window>updated</window>"); self.run_it("undo")
        self.assertEqual(page.read_text(), "<window>updated</window>")
        self.assertFalse(Path(str(page) + look.KEPT).exists())
        self.assertNotIn(b"forest", (self.root / look.HOOK).read_bytes())

    def test_fonts_that_fen_light_has_set_itself(self):
        """it writes the skin's fonts into its windows at the start: that is no other version"""
        page = self.root / look.SKIN / "1080i/extras.xml"; page.write_bytes(page.read_bytes().replace(b"font13", b"font_large")); was = page.read_bytes()
        self.run_it("apply"); self.assertEqual(look.state(self.copy())[0], "OK"); self.run_it("undo"); self.assertEqual(page.read_bytes(), was)

    def test_no_room_left(self):
        before = tree(self.root); real, count = look.write, []
        def full(path, data, like=None):
            count.append(path)
            if len(count) == 16: raise OSError("No space left on device")
            real(path, data, like)
        with mock.patch.object(look, "write", full): said, code = self.run_it("apply")
        self.assertEqual(code, 1); self.assertIn("No space left", said); self.assertEqual(tree(self.root), before)

    def test_a_window_that_does_not_fit_any_more_gets_its_own_back(self):
        before = tree(self.root); page, hook = look.SKIN + "1080i/extras.xml", look.HOOK
        self.run_it("apply")
        (self.root / hook).write_bytes(b"changed = 1\n")
        said = self.run_it("apply")[0]
        now = tree(self.root)
        self.assertIn("title page, next-episode card left as it was", said)
        self.assertEqual(now[page], before[page]); self.assertEqual(now[hook], b"changed = 1\n"); self.assertFalse([p for p in now if "forest_look" in p])
        self.install()
        self.run_it("apply")
        self.known["files"][page] = "of a later version"
        self.assertIn("title page left as it was", self.run_it("apply")[0])
        now = tree(self.root)
        self.assertEqual(now[page], before[page]); self.assertIn(b"forest_look", now[hook]); self.run_it("undo"); self.assertEqual(tree(self.root), before)

    def test_a_lost_original_is_said_and_nothing_is_done(self):
        self.run_it("apply"); page = look.SKIN + "1080i/extras.xml"; (self.root / (page + look.KEPT)).unlink(); was = tree(self.root)
        for do in ("apply", "undo"):
            said, code = self.run_it(do)
            self.assertEqual(code, 1)
            self.assertIn("No saved original of " + page, said)
            self.assertEqual(tree(self.root), was)
        self.assertIn("No saved original", look.state(self.copy())[1])

    def test_a_power_cut_at_any_moment(self):
        """before each file is moved into its place: the next undo has everything back, and nothing is left lying about"""
        before = tree(self.root); real = look.os.replace
        for at in range(1, 40):
            count = []
            def cut(a, b):
                count.append(a)
                if len(count) == at: raise KeyboardInterrupt
                real(a, b)
            with mock.patch.object(look.os, "replace", cut):
                try: self.run_it("apply"); whole = True
                except KeyboardInterrupt: whole = False
            self.run_it("undo"); self.assertEqual(tree(self.root), before, at)
            if whole: break
        self.assertTrue(whole); self.assertGreater(at, 10)

    def test_a_build_that_has_the_look_is_not_touched(self):
        for make in (lambda: (self.root / look.SKIN / "media/forest_info").mkdir(),
                     lambda: (self.root / look.SKIN / "1080i/extras.xml").write_text("<window><!-- forest-bloom-extras v9 --></window>")):
            self.install(); make(); before = tree(self.root)
            for do in ("apply", "undo", "state"):
                with mock.patch.object(look, "KODI", str(self.kodi)), contextlib.redirect_stdout(io.StringIO()) as out: self.assertEqual(look.main([do]), 0)
                self.assertIn("already: nothing done", out.getvalue()); self.assertEqual(tree(self.root), before)

    def test_without_the_add_on_and_with_kodi_open(self):
        with mock.patch.object(look, "KODI", str(self.kodi)), contextlib.redirect_stdout(io.StringIO()) as out:
            with mock.patch.object(look, "busy", lambda: True): self.assertEqual(look.main(["apply"]), 1)
            shutil.rmtree(self.root); self.assertEqual(look.main(["apply"]), 0)
        self.assertIn("Kodi is open", out.getvalue()); self.assertIn("not installed", out.getvalue())


class Windows(unittest.TestCase):
    def test_every_window_is_whole(self):
        for make in (windows.page, windows.card):
            root = ET.fromstring(make().encode()); ids = [c.get("id") for c in root.iter("control") if c.get("id")]; self.assertEqual(len(ids), len(set(ids)))
            for e in root.iter():
                for file in [e.text or "", e.get("diffuse", "")]:
                    if file.strip().startswith("forest_look/"): self.assertTrue((HERE / "art" / file.strip()[12:]).is_file(), file)
            for e in root.iter():
                if e.tag in ("onup", "ondown", "onleft", "onright"): self.assertIn(e.text, ids)

    def test_only_the_colours_the_accent_knows_are_green(self):
        blue = accent.tint(windows.page() + windows.card(), accent.palette(accent.colour("blue")))
        for green in ("187542", "2FA866", "5FD39A"): self.assertNotIn(green, blue)

    def test_the_words_of_the_title_page(self):
        self.assertEqual(forest_look.progress("0% Watched[B]  \u2022  [/B]Until: 07:45 PM"),
                         {"next": "", "percent": "0", "bar": "0", "progress": "Not started", "ends": "Ends 7:45 PM"})
        found = forest_look.progress("37% Watched[B]  \u2022  [/B]Until: 19:45")
        self.assertEqual((found["bar"], found["progress"], found["ends"]), ("35", "37% watched", "Ends 19:45"))
        self.assertEqual(forest_look.progress("100% Watched[B]  \u2022  [/B]Until: 10:05 PM")["ends"], "Rewatch ends 10:05 PM")
        self.assertEqual(forest_look.progress("100% Watched[B]  \u2022  [/B]None")["ends"], "")
        self.assertEqual(forest_look.progress("Next: S01E02[B]  \u2022  [/B]Last: S10E13")["next"], "Next: S1 E2  \u00b7  Last: S10 E13")
        self.assertEqual(forest_look.progress("")["next"], "")
        self.assertEqual(forest_look.names(["A" * 20, "B" * 20, "C"]), "A" * 20 + " +2")
        self.assertEqual(forest_look.names("United States of America"), "United States")
        self.assertEqual(forest_look.names(None), "")

    def test_a_window_nobody_dresses_and_one_that_fails(self):
        class Other: pass
        self.assertIs(forest_look.dress(Other), Other); self.assertIsNone(forest_look.dress(None))
        class Extras:
            def __init__(self): self.set_properties()
            def set_properties(self): self.fine = True
            def set_label(self, number, text): self.said = text
        self.assertEqual(forest_look.facts(mock.Mock(year="None", mpaa="", get_duration=lambda: "9m", stinger_dialog="")), {"fact1": "9m"})
        page = forest_look.dress(Extras)()
        page.set_label(3001, "x")
        self.assertTrue(page.fine)
        self.assertEqual(page.said, "x")
        self.assertIs(forest_look.dress(Extras), type(page))


class Installer(unittest.TestCase):
    def has(self, **more): return dict(dict.fromkeys([*install.tests("tv"), *install.tests("deck")], True), fen_there=False, **more)

    def test_nothing_goes_to_a_device_that_did_not_ask(self):
        self.assertIs(install.forest_settings.ALL["fen_light"][0], False); self.assertFalse(install.chosen({}, {})["fen_light"])
        for device in ("tv", "deck"):
            self.assertEqual([p for p in install.files(device, self.has(), {}) if "fenlight" in p], [])
            self.assertEqual([s for s in install.steps(device, self.has()) if "fenlight" in s[0]], [])

    def test_on_and_off_again(self):
        for device in ("tv", "deck"):
            out = [p.rsplit("/kodi-theme/")[-1] for p in install.files(device, self.has(fen_light=True), {}) if "fenlight" in p]
            self.assertEqual(any(p.endswith("/scripts/fenlight-look.sh") for p in out), device == "tv")
            self.assertLessEqual({"fenlight/" + n for n in ("look.py", "windows.py", "shades.py", "forest_look.py", "made_for.json", "art/ring.png")}, set(out))
            self.assertNotIn("fenlight/make_art.py", out)
            step = [s[1] for s in install.steps(device, self.has(fen_light=True)) if "fenlight" in s[0]]
            self.assertEqual(len(step), 1)
            self.assertTrue(step[0].endswith("look.py apply || true"))
            step = [s[1] for s in install.steps(device, dict(self.has(), fen_there=True)) if "fenlight" in s[0]]
            self.assertIn("look.py undo && rm -rf $KODI_THEME/fenlight ", step[0])

    def test_what_the_health_check_says(self):
        tmp = Path(tempfile.mkdtemp(prefix="fen-health-")); self.addCleanup(shutil.rmtree, tmp, True); d = {"kodi": (tmp / "kodi").as_posix(), "theme": (tmp / "theme").as_posix()}
        self.assertIsNone(on_device.fen_look(d, False)); self.assertEqual(on_device.fen_look(d, True)[0], "WARN")
        shutil.copytree(HERE, tmp / "theme/fenlight")
        shutil.copy(ROOT / "night/accent.py", tmp / "theme")
        self.assertEqual(on_device.fen_look(d, True), ["OK", "Fen Light is not installed: nothing done"])
        root = tmp / "kodi/addons/plugin.video.fenlight"
        root.mkdir(parents=True)
        (root / "addon.xml").write_text(ADDON % "3.0")
        level, text = on_device.fen_look(d, True)
        self.assertEqual(level, "WARN")
        self.assertIn("yours is 3.0", text)
        (root / look.SKIN / "media/forest_info").mkdir(parents=True); self.assertEqual([on_device.fen_look(d, on)[0] for on in (True, False)], ["OK", "OK"])


@unittest.skipUnless(REAL.is_dir(), "no untouched Fen Light in tests/upstream/fenlight-original")
class Original(unittest.TestCase):
    """with the add-on itself, on this PC only"""
    def setUp(self):
        self.kodi = Path(tempfile.mkdtemp(prefix="fen-real-"))
        self.addCleanup(shutil.rmtree, self.kodi, True)
        self.root = self.kodi / "addons/plugin.video.fenlight"
        shutil.copytree(REAL, self.root)

    def test_there_and_back(self):
        before = tree(self.root); copy = look.Copy(str(self.kodi)); self.assertEqual(look.made(copy)[2], [])
        self.assertEqual(look.apply(copy)[1], 0)
        self.assertEqual(look.state(copy)[0], "OK")
        changed = {r for r, d in tree(self.root).items() if before.get(r) != d and not r.endswith(look.KEPT) and "forest_look" not in r}
        self.assertEqual(changed, {rel for edits in look.PARTS.values() for rel in edits}); look.undo(copy); self.assertEqual(tree(self.root), before)

    def program(self, name, cls):
        """a window's class out of the add-on, with everything round it made up"""
        class Dialog:
            def __init__(self, *a): pass
            def setProperty(self, name, value): self.__dict__.setdefault("props", {})[name] = value
            def getProperty(self, name): return self.props.get(name, "")
            def getControl(self, number): return self.__dict__.setdefault("controls", {}).setdefault(int(number), mock.MagicMock())
        loose = {n: mock.MagicMock() for n in ("xbmc", "xbmcvfs", "apis", "apis.tmdb_api", "indexers", "indexers.images", "modules",
                 "modules.kodi_utils", "modules.settings", "modules.sources", "modules.utils", "modules.meta_lists",
                 "modules.metadata", "modules.episode_tools", "modules.watched_status", "caches", "caches.settings_cache")}
        loose["xbmcgui"] = types.SimpleNamespace(WindowXMLDialog=Dialog)
        loose["windows"] = types.ModuleType("windows")
        loose["windows"].__path__ = [str(REAL / look.LIB / "windows")]
        with mock.patch.dict(sys.modules, loose):
            for part in ("base_window", name):
                spec = importlib.util.spec_from_file_location("windows." + part, REAL / look.LIB / "windows" / (part + ".py"))
                module = importlib.util.module_from_spec(spec)
                sys.modules["windows." + part] = module
                spec.loader.exec_module(module)
        module.kodi_utils = mock.MagicMock() if name == "extras" else None; return module, getattr(module, cls)

    def ids(self, xml): return {int(c.get("id")) for c in ET.fromstring(xml.encode()).iter("control") if c.get("id")}

    def test_the_title_page_gets_all_it_asks_for(self):
        module, window = self.program("extras", "Extras"); there = self.ids(windows.page())
        wanted = {v for k, v in vars(window).items() if k.endswith("_id")} | set(window.button_ids) | {200, 201, 202, 2001, 3001} | {n + i for n in (4000, 4100) for i in range(1, 6)}
        self.assertEqual(wanted - there, {2000}, "2000 is a setting, not a control")
        module.settings.omdb_api_key.return_value = ""; module.kodi_utils.extras_button_label_values.return_value = {"movie": {a: a.title() for a in forest_look.ICONS}}
        actions = list(forest_look.ICONS); meta = {"mediatype": "movie", "title": "Film", "year": 2010, "rating": 7.38, "mpaa": "PG", "duration": 888,
                "genre": ["Animation"], "director": ["A"], "writer": ["B", "C"], "studio": ["D"],
                "country": ["United States of America"], "plot": "Plot.", "tagline": "Tag", "tmdb_id": 1, "imdb_id": "tt1",
                "extra_info": {"status": "Released"}, "stinger_keys": ["aftercreditsstinger"]}
        page = forest_look.for_title(window); page.get_setting = lambda self, sid, default="": actions[int(sid[-2:]) % len(actions)]
        page = page("extras.xml", "path", meta=meta, is_external="false", options_media_type="movie"); has = page.props
        self.assertEqual([has.get("forest.fact%d" % n, "") for n in range(1, 6)], ["2010", "PG", "14m", "After credits", ""])
        self.assertEqual((has["forest.rating"], has["forest.plot"]), ("7.3", "Plot."))
        self.assertEqual([has["forest.detail%d.value" % n] for n in range(1, 6)], ["A", "B / C", "D", "Animation", "United States"])
        self.assertTrue(all(has["forest.button%d" % n] != "circle-dot" for n in range(10, 18)))
        page.set_label(3001, "0% Watched"); self.assertEqual(has["forest.progress"], "Not started")
        used = set(re.findall(r"Window\.Property\(([\w.]+)\)", windows.page())); code = (REAL / look.LIB / "windows/extras.py").read_text("utf-8")
        for name in sorted(n for n in used if not n.startswith("forest.")): self.assertTrue("'%s'" % name in code or re.search(r"button\d+\.label|_rating$", name), name)

    def test_the_card_gets_all_it_asks_for(self):
        module, window = self.program("playback_notifications", "NextEpisode"); self.assertEqual({10, 11, 12, 200, 201} - self.ids(windows.card()), set())
        card = forest_look.for_card(window)("x", "y", meta={"title": "Show", "season": 1, "episode": 5, "ep_name": "Name"})
        self.assertEqual(card.props["episode_label"], "Show  \u00b7  S1 E5  \u00b7  Name")

    def test_nothing_of_its_text_is_in_this_repository(self):
        """every line of 40 characters or more that this repository has and its start point did not, and every piece of text in quotes or tags"""
        flat = lambda text: re.sub(r"\s+", " ", text).strip(); theirs = set()
        for p in REAL.rglob("*"):
            if p.suffix in (".xml", ".py", ".txt", ".md"): theirs |= {flat(l) for l in p.read_text("utf-8", "replace").splitlines()}
        theirs = {l for l in theirs if len(l) > 40}
        whole = "\n".join(theirs)
        ours = [HERE, ROOT / "tests/test_fen_light.py", ROOT / "tests/draw_window.py", ROOT / "docs/fen-light.md", ROOT / "fenlight-look.sh"]
        for p in (p for o in ours for p in ([o] if o.is_file() else o.rglob("*") if o.is_dir() else ()) if p.suffix in (".py", ".md", ".sh", ".json")):
            for n, line in enumerate(p.read_text("utf-8").splitlines(), 1):
                self.assertFalse(len(flat(line)) > 40 and flat(line) in whole, "%s, line %d" % (p.name, n))
                for piece in re.findall(r'"([^"]{41,})"|\'([^\']{41,})\'', line): self.assertFalse(flat(max(piece)) in whole, "%s, line %d: %s" % (p.name, n, max(piece)))
        made = {flat(l) for make in (windows.page, windows.card) for l in re.findall(r"<[^/][^>]*>[^<]*(?:</\w+>)?", make())}
        # what is left is the add-on's own language: a value or a number asked for by name, and Kodi's commands
        self.assertEqual([l for l in made
                          if len(l) > 40 and l in whole and not re.fullmatch(r"<(label|visible|texture|onload|colordiffuse|defaultcontrol|usecontrolcoords)\b.*", l)], [])


if __name__ == "__main__": unittest.main()
