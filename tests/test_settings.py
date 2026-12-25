"""forest.json (tools/forest_settings.py): what is read and written, what it does in Kodi, and an installation from before 1.9.0."""
import apart        # first: the settings of this machine stay out of it
import contextlib, io, json, os, re, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "night")]
import forest_settings as f
import install

SHARED = json.loads((ROOT / "tests/settings.json").read_text("utf-8"))          # every project of Forest has the same file
GUI = '<settings version="2">\n    <setting id="locale.temperatureunit" default="true">regional</setting>\n    <setting id="locale.use24hourclock" default="true">regional</setting>\n</settings>\n'


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.tmp = Path(tmp.name)
        self.box, self.theme, self.kodi = self.tmp / "box", self.tmp / "theme", self.tmp / "kodi"
        self.theme.mkdir(); (self.kodi / "userdata").mkdir(parents=True)
        p = mock.patch.object(f, "BOX", self.box.as_posix()); p.start(); self.addCleanup(p.stop)
        self.gui = self.kodi / "userdata/guisettings.xml"; self.gui.write_text(GUI, newline="\n")

    def t(self): return self.theme.as_posix()
    def get(self, name): return f.get(name, self.t())
    def put(self, name, value): f.put(name, value, self.t())
    def said(self, where=None): return json.loads(((where or self.theme) / "forest.json").read_text("utf-8"))
    def device(self, device="tv"): return {"device": device, "kodi": self.kodi.as_posix(), "theme": self.t(), "scripts": (self.tmp / "scripts").as_posix()}


class Apart(unittest.TestCase):
    def test_no_test_reaches_the_settings_of_this_machine(self):
        import accent, apart, kodi_notices, on_device
        for path in (on_device.WEEKLY, on_device.CRASHES, on_device.STEADY, kodi_notices.OUT):
            self.assertTrue(path.startswith(os.environ["FOREST_ROOT"]), path)
        self.assertTrue(f.BOX.startswith(os.environ["FOREST_ROOT"])); self.assertTrue(accent.SHARED.startswith(os.environ["FOREST_ROOT"])); self.assertFalse(os.path.exists(f.BOX))
        self.assertTrue(Path(apart.ROOT).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()))
        needs = re.compile(r"^\s*(?:import|from) .*\b(forest_settings|accent|install|on_device|test_tv_scripts|standin|kodi_notices|health_\w+)\b", re.M)
        for path in (ROOT / "tests").glob("test_*.py"):
            text = path.read_text("utf-8"); first = needs.search(text)
            if first: self.assertIn("import apart", text[:first.start()], path.name)


class TheSharedKeys(Base):
    def test_every_project_reads_them_alike(self):
        for on_box in (False, True):
            if on_box: self.box.mkdir()
            path = (self.box if on_box else self.theme) / "forest.json"
            for case in SHARED["read"]:
                with self.subTest(file=case["file"], box=on_box):
                    path.unlink(missing_ok=True)
                    if case["file"] is not None: path.write_text(case["file"], "utf-8")
                    self.assertEqual({k: self.get(k) for k in case["want"]}, case["want"])

    def test_every_project_writes_them_alike(self):
        self.box.mkdir(); path = self.box / "forest.json"
        for case in SHARED["write"]:
            with self.subTest(file=case["file"]):
                path.unlink(missing_ok=True)
                if case["file"] is not None: path.write_text(case["file"], "utf-8")
                self.put(*case["set"]); self.assertEqual(self.said(self.box), case["want"]); self.assertFalse(Path(str(path) + ".new").exists())
        self.assertEqual(Path(str(path) + ".broken").read_text(), "not json", "what could not be read is kept")


class OurOwn(Base):
    def test_every_default_is_a_value_that_makes_sense(self):
        for name, (default, kind, where, when, about) in f.ALL.items():
            with self.subTest(setting=name):
                self.assertEqual(kind(default), default)
                self.assertIn(where, ("tv", "deck", "both"))
                self.assertTrue(about and f.when(name))
                self.assertEqual(f.meant(name, f.shown(default)), default)

    def test_wrong_values_give_the_default(self):
        for name, bad in (("volume", (101, -1, True, "loud", None, "80")), ("games_button", ("off", 0, None)), ("tabs", (["a"], "Movies", ["a", "b", "c", ""], [1, 2, 3, 4])),
                          ("rows", (["No such row"], [], "all", 7)), ("photos", ("photos", 3, "/a\nb")), ("night_hours", ("7", "24-7", "7-7", 23)),
                          ("genre_menus", ("guid-1", "a,b", "../x,guid-1")),
                          ("photo_seconds", (3, "30", 1.5)), ("accent", ("grene", 7))):
            for value in bad:
                with self.subTest(setting=name, value=value):
                    (self.theme / "forest.json").write_text(json.dumps({name: value} if name in f.SHARED else {"kodi": {name: value}}), "utf-8")
                    self.assertEqual(self.get(name), f.ALL[name][0])

    def test_only_what_differs_is_stored_and_the_rest_stays(self):
        (self.theme / "forest.json").write_text('{"kodi": {"mine": 1}, "games": {"x": 2}, "clock": "24"}')
        self.put("volume", 80); self.assertEqual(self.said(), {"kodi": {"mine": 1, "volume": 80}, "games": {"x": 2}, "clock": "24"})
        self.put("volume", "keep"); self.put("clock", "auto"); self.assertEqual(self.said(), {"kodi": {"mine": 1}, "games": {"x": 2}})

    def test_the_box_has_one_file_and_an_older_place_is_not_left_to_count(self):
        (self.theme / "forest.json").write_text('{"accent": "blue"}'); self.box.mkdir(); self.assertEqual(self.get("accent"), "blue")
        self.put("accent", "red")
        self.assertEqual((self.said(self.box), self.said()), ({"accent": "red"}, {}))
        self.put("accent", "forest")
        self.assertEqual(self.get("accent"), "forest")

    def test_half_an_emoji(self):
        path = self.theme / "forest.json"
        path.write_text('{"other": "\\ud83d", "language": "\\ud83d", "kodi": {"line_title": "\\ud83d"}}')
        self.assertEqual((self.get("language"), self.get("line_title")), ("auto", ""))
        self.put("clock", "24")
        self.assertEqual((self.said()["clock"], self.said()["other"]), ("24", "\ud83d"))
        self.put("line_title", "H\u00fctte")
        self.assertEqual(self.get("line_title"), "H\u00fctte")

    def test_a_broken_shared_file_and_an_older_accent(self):
        """accent.py paints green then, and goes on doing so once the file is whole again"""
        self.box.mkdir()
        (self.theme / "forest.json").write_text('{"accent": "blue", "x": 1}')
        (self.box / "forest.json").write_text("{")
        self.assertEqual(self.get("accent"), "forest")
        self.put("volume", 100); self.assertEqual(self.get("accent"), "forest"); self.assertEqual((self.said(), self.said(self.box)), ({"x": 1}, {"kodi": {"volume": 100}}))

    def test_from_the_command_line(self):
        for name, typed, want in (("volume", "80", 80), ("volume", "keep", "keep"), ("volume", "101", None), ("games_button", "OFF", False),
                                  ("rows", "surprise me, New Seasons", ["Surprise Me", "New Seasons"]),
                                  ("rows", "off", False), ("rows", "x", None), ("photos", "off", ""),
                                  ("photos", "/userdata/photos", "/userdata/photos"), ("tabs", "Filme,Serien,Anime,Mehr", ["Filme", "Serien", "Anime", "Mehr"]),
                                  ("accent", "Blue", "blue"), ("accent", "#2c66b8", "blue"), ("accent", "x", None), ("temperature", "c", "C"),
                                  ("clock", "default", "auto"), ("night_hours", "22 - 6", "22-6")):
            with self.subTest(setting=name, typed=typed): self.assertEqual(f.meant(name, typed), want)

    def test_the_list_names_every_setting_of_a_device_once(self):
        now = {n: self.get(n) for n in f.ALL}
        for device, foreign in (("deck", "photos"), ("deck", "volume")):
            text = f.listing(now, device); self.assertNotIn("  %s " % foreign, text); self.assertNotIn("* ", text)
            for name, s in f.ALL.items(): self.assertEqual(sum(l[2:].startswith(name + " ") for l in text.splitlines()), int(s[2] in ("both", device)), name)


class TwoAtOnce(Base):
    def test_all_values_go_in_with_one_write(self):
        (self.theme / "VERSION").write_text("1.8.0"); seen, write = [], f.write
        with mock.patch.object(f, "write", lambda path, data: seen.append(path) or write(path, data)): new = f.migrate(self.device())
        self.assertGreater(len(new), 5); self.assertEqual(len(seen), 1)

    def test_what_another_writes_in_between_is_kept_and_ours_too(self):
        """one that does not know the lock, right after our file came into its place"""
        (self.theme / "VERSION").write_text("1.8.0")
        write, path = f.write, self.theme / "forest.json"
        path.write_text('{"accent": "blue"}')
        late = ['{"accent": "blue", "remote": 1}']
        def beside(p, data): write(p, data); late and path.write_text(late.pop())
        with mock.patch.object(f, "write", beside): new = f.migrate(self.device())
        self.assertEqual(self.said(), {"accent": "blue", "remote": 1, "kodi": new}); self.assertEqual(set(new), set(f.before(dict(self.device(), theme=self.old())) ))

    def old(self):
        other = self.tmp / "other"; other.mkdir(); (other / "VERSION").write_text("1.8.0"); return other.as_posix()

    def test_no_stamp_when_nothing_was_kept(self):
        (self.theme / "VERSION").write_text("1.8.0")
        with mock.patch.object(f, "write", lambda *a: None), self.assertRaises(OSError): f.migrate(self.device())
        self.assertFalse((self.theme / "settings-since").exists()); self.assertTrue(f.migrate(self.device())); self.assertTrue((self.theme / "settings-since").exists())

    def test_programs_at_the_same_moment(self):
        """twelve at once: with the lock every value is there afterwards; without one (Windows) none of them fails for the other's file"""
        code = "import sys; sys.path.insert(0, %r); import forest_settings as f; f.put(sys.argv[1], f.meant(*sys.argv[1:3]), sys.argv[3])" % str(ROOT / "tools")
        some = [("volume", "80"), ("photo_seconds", "60"), ("weather", "off"), ("tidy_home", "on"), ("dates", "day-first"), ("night_hours", "22-6"),
                ("line_title", "Word"), ("clock", "24"), ("temperature", "C"), ("language", "de"), ("stop_prompt", "off"), ("rows", "off")]
        running = [subprocess.Popen([sys.executable, "-c", code, n, v, self.t()], stderr=subprocess.PIPE, text=True) for n, v in some]; said = [p.communicate()[1] for p in running]
        if os.name != "nt": self.assertEqual(said, [""] * len(some)); self.assertEqual({n: self.get(n) for n, _ in some}, {n: f.meant(n, v) for n, v in some})
        self.assertNotIn("FileNotFoundError", "".join(said)); self.assertIsNotNone(f.read(self.t() + "/forest.json")); self.assertEqual(list(self.theme.glob("*.new")), [])

    @unittest.skipIf(os.name == "nt", "no flock")
    def test_a_lock_that_is_never_given_up_holds_nothing_up_for_long(self):
        import fcntl
        with open(self.theme / "forest.json.lock", "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX); began = time.monotonic(); self.put("clock", "24"); self.assertTrue(1.5 < time.monotonic() - began < 6)
        inode = os.stat(self.theme / "forest.json.lock").st_ino
        self.assertEqual(self.get("clock"), "24")
        self.put("clock", "12")
        self.assertEqual(os.stat(self.theme / "forest.json.lock").st_ino, inode)

    def test_what_can_be_told_of_a_damaged_file(self):
        good = {"remote": {"name": "a, ] b", "n": [1, 2]}, "accent": "blue"}; path = self.theme / "forest.json"; whole = json.dumps(good).encode()
        for n, bad in enumerate((b"\xef\xbb\xbf" + whole, whole[:-1] + b",}", whole.replace(b"2]", b"2,]"), whole.replace(b"}, ", b"} "), whole[:-1],
                                 json.dumps(good).encode("utf-16")), 1):
            with self.subTest(file=bad):
                path.write_bytes(bad)
                self.put("clock", "24")
                self.assertEqual(self.said(), {**good, "clock": "24"})
                self.assertEqual((self.theme / ("forest.json.broken" + (str(n) if n > 1 else ""))).read_bytes(), bad)
        path.write_bytes(bad); self.put("clock", "24"); self.assertEqual(len(list(self.theme.glob("*.broken*"))), n, "the same one is not kept twice")
        path.write_bytes(b'{"accent": "blue", "remote": {"a": '); self.put("clock", "24"); self.assertEqual(self.said(), {"accent": "blue", "clock": "24"})


class InKodi(Base):
    def test_clock_and_temperature_go_into_kodis_region_and_back(self):
        self.assertEqual(f.region(self.kodi.as_posix(), self.t()), []); self.assertEqual(self.gui.read_text(), GUI)
        self.put("clock", "24"); self.put("temperature", "C"); f.region(self.kodi.as_posix(), self.t()); text = self.gui.read_text()
        self.assertIn('<setting id="locale.use24hourclock">24hours</setting>', text); self.assertIn('<setting id="locale.temperatureunit">c</setting>', text)
        self.assertEqual(f.region(self.kodi.as_posix(), self.t()), [])
        self.put("clock", "12")
        f.region(self.kodi.as_posix(), self.t())
        self.assertIn("12hours", self.gui.read_text())
        self.put("clock", "auto")
        f.region(self.kodi.as_posix(), self.t())
        self.assertIn('<setting id="locale.use24hourclock" default="true">regional</setting>', self.gui.read_text())
        self.put("temperature", "auto")
        f.region(self.kodi.as_posix(), self.t())
        self.assertEqual(self.gui.read_text(), GUI)
        self.assertFalse((self.theme / "region-was.json").exists())

    WAS = '    <setting id="audiooutput.guisoundmode">0</setting>\n    <setting id="audiooutput.guisoundvolume" default="true">100</setting>\n    <setting id="lookandfeel.soundskin" default="true">resource.uisounds.kodi</setting>\n'

    def test_sounds_go_into_kodis_settings_and_off_puts_the_three_back(self):
        go = lambda: f.region(self.kodi.as_posix(), self.t()); now = lambda: [f.of_kodi(self.kodi.as_posix(), i) for i in (f.MODE, f.LEVEL, f.SOUNDS)]
        for was in (GUI, GUI.replace("</settings>", self.WAS + "</settings>")):
            with self.subTest(before=was):
                self.gui.write_text(was, newline="\n")
                go()
                self.assertEqual(self.gui.read_text(), was)
                self.put("sounds", "mist")
                go()
                self.assertEqual(now(), ["1", "50", "resource.uisounds.forest.mist"])
                self.assertEqual(go(), [])
                self.put("sounds", "dew")
                go()
                self.assertEqual(now(), ["1", "50", "resource.uisounds.forest.dew"])
                self.put("sounds", "off")
                go()
                self.assertEqual(self.gui.read_text(), was)
                self.assertFalse((self.theme / "region-was.json").exists())

    def test_what_you_set_in_kodi_yourself_counts(self):
        go = lambda: f.region(self.kodi.as_posix(), self.t()); now = lambda: [f.of_kodi(self.kodi.as_posix(), i) for i in (f.MODE, f.LEVEL, f.SOUNDS)]
        def by_hand(old, new): text = self.gui.read_text(); self.assertIn(old, text); self.gui.write_text(text.replace(old, new), newline="\n")
        self.gui.write_text(GUI.replace("</settings>", self.WAS + "</settings>"), newline="\n")
        self.put("sounds", "mist")
        go()
        by_hand(">50<", ">70<")
        go()
        self.assertEqual(now()[1], "70")
        by_hand("forest.mist", "forest.reed")
        go()
        self.assertEqual((now()[2], self.get("sounds")), ("resource.uisounds.forest.reed", "reed"), "another of ours, picked in Kodi's own settings: the page says so too")
        by_hand('guisoundmode">1<', 'guisoundmode">0<')
        go()
        self.assertEqual(now()[0], "0", "silence stays")
        by_hand("resource.uisounds.forest.reed", "resource.uisounds.other")
        go()
        self.assertEqual((now()[2], self.get("sounds")), ("resource.uisounds.other", "reed"))
        self.put("sounds", "off"); go(); self.assertEqual(now(), ["0", "70", "resource.uisounds.other"], "only what is still ours goes back")

    def test_a_kodi_that_was_cut_off_before_it_kept_its_settings(self):
        """the page has set them in the Kodi that was open; the file is still the one from before"""
        go = lambda: f.region(self.kodi.as_posix(), self.t()); now = lambda: [f.of_kodi(self.kodi.as_posix(), i) for i in (f.MODE, f.LEVEL, f.SOUNDS)]; open_ = {}
        def ask(method, setting, value=None):
            if method.endswith("SetSettingValue"):
                if setting == "locale.use24hourclock" and value != open_[setting]: open_[f.TIMES] = "h:mm:ss xx"          # as Kodi does
                open_[setting] = str(value); return True
            return {"value": open_[setting]}
        open_[f.TIMES] = "regional"
        def live(**values):
            open_.update({i: f.of_kodi(self.kodi.as_posix(), i) for i in (f.MODE, f.LEVEL, f.SOUNDS, "locale.use24hourclock", "locale.temperatureunit")})
            for n, v in values.items(): self.put(n, v); self.assertTrue(f.region_live(ask, self.t()))
        was = GUI.replace("</settings>", self.WAS + "</settings>"); self.gui.write_text(was, newline="\n")
        live(sounds="mist"); self.assertEqual(open_[f.SOUNDS], f.UI + "mist"); go(); self.assertEqual(now(), ["1", "50", f.UI + "mist"], "off to mist, cut off"); go()
        live(sounds="wood"); go(); self.assertEqual((now()[2], self.get("sounds")), (f.UI + "wood", "wood"), "the older one in the file is not taken for your choice"); go()
        live(sounds="off")
        self.assertEqual(open_[f.MODE], "0")
        go()
        self.assertEqual(self.gui.read_text(), was, "mist to off, cut off")
        self.assertFalse((self.theme / "region-was.json").exists())
        live(clock="24")
        self.assertEqual(open_[f.TIMES], "regional")
        go()
        go()
        live(clock="auto")
        self.assertEqual((open_["locale.use24hourclock"], open_[f.TIMES]), ("regional", "regional"))
        go()
        self.assertEqual(self.gui.read_text().replace(' default="true"', ""), was.replace(' default="true"', ""))
        self.assertFalse((self.theme / "region-was.json").exists())

    def test_off_and_on_again_in_a_kodi_that_was_cut_off(self):
        """its file still has the style from before "off": that is not your new choice"""
        go = lambda: f.region(self.kodi.as_posix(), self.t()); open_ = {f.TIMES: "regional", "locale.use24hourclock": "regional", "locale.temperatureunit": "regional"}
        def ask(method, setting, value=None):
            if method.endswith("SetSettingValue"): open_[setting] = str(value); return True
            return {"value": open_[setting]}
        self.gui.write_text(GUI.replace("</settings>", self.WAS + "</settings>"), newline="\n")
        self.put("sounds", "dew")
        go()
        go()
        open_.update({i: f.of_kodi(self.kodi.as_posix(), i) for i in (f.MODE, f.LEVEL, f.SOUNDS)})
        for style in ("off", "mist"): self.put("sounds", style); f.region_live(ask, self.t())
        self.assertEqual(open_[f.SOUNDS], f.UI + "mist"); go(); self.assertEqual((self.get("sounds"), f.of_kodi(self.kodi.as_posix(), f.SOUNDS)), ("mist", f.UI + "mist"))

    def test_somebody_without_any_sounds_gets_none_back(self):
        for none in ('    <setting id="lookandfeel.soundskin"></setting>\n', '    <setting id="lookandfeel.soundskin" />\n'):
            with self.subTest(none):
                was = GUI.replace("</settings>", none + "</settings>"); self.gui.write_text(was, newline="\n"); go = lambda: f.region(self.kodi.as_posix(), self.t())
                self.put("sounds", "mist")
                go()
                self.assertEqual(self.gui.read_text().count("lookandfeel.soundskin"), 1)
                self.assertEqual(f.of_kodi(self.kodi.as_posix(), f.SOUNDS), f.UI + "mist")
                go()
                self.put("sounds", "off"); go(); self.assertEqual(self.gui.read_text(), was)

    def test_a_disk_that_is_full_at_that_moment(self):
        self.put("sounds", "mist"); self.put("clock", "24")
        with mock.patch.object(f, "save", side_effect=OSError("no space")), self.assertRaises(OSError): f.region(self.kodi.as_posix(), self.t())
        f.region(self.kodi.as_posix(), self.t())
        self.assertIn("forest.mist", self.gui.read_text())
        self.put("sounds", "off")
        self.put("clock", "auto")
        f.region(self.kodi.as_posix(), self.t())
        self.assertEqual(self.gui.read_text(), GUI)

    def test_the_shared_date_comes_before_the_themes_own(self):
        first = lambda: f.month_first(self.kodi.as_posix(), self.t())
        for date, dates, want in (("auto", "month-first", True), ("auto", "day-first", False), ("day first", "month-first", False), ("month first", "day-first", True)):
            self.put("date", date)
            self.put("dates", dates)
            self.assertIs(first(), want, (date, dates))

    def test_never_while_kodi_is_open(self):
        self.put("clock", "24"); f.region(self.kodi.as_posix(), self.t()); before = self.gui.read_text(), self.said(), (self.theme / "region-was.json").read_text()
        with mock.patch.object(f, "kodi_open", lambda: True):
            for value in ("auto", "12"): self.put("clock", value); self.assertEqual(f.region(self.kodi.as_posix(), self.t()), [])
        self.assertEqual((self.gui.read_text(), (self.theme / "region-was.json").read_text()), (before[0], before[2]))
        self.put("clock", "auto"); f.region(self.kodi.as_posix(), self.t()); self.assertEqual(self.gui.read_text(), GUI, "at the next start")

    def test_a_kodi_that_is_back_already_leaves_no_record(self):
        self.put("clock", "24"); f.region(self.kodi.as_posix(), self.t()); self.gui.write_text(GUI, newline="\n"); self.put("clock", "auto")
        self.assertEqual(f.region(self.kodi.as_posix(), self.t()), []); self.assertFalse((self.theme / "region-was.json").exists()); self.assertEqual(self.gui.read_text(), GUI)

    def test_a_kodi_without_those_lines(self):
        self.gui.write_text("<settings>\n</settings>\n", newline="\n")
        self.put("clock", "24")
        f.region(self.kodi.as_posix(), self.t())
        self.assertIn(">24hours<", self.gui.read_text())
        self.put("clock", "auto"); f.region(self.kodi.as_posix(), self.t()); self.assertEqual(self.gui.read_text(), "<settings>\n</settings>\n")

    def test_which_comes_first_the_month_or_the_day(self):
        for language, country, want in (("en_us", "", True), ("en_gb", "USA (12h)", True), ("en_gb", "UK (24h)", False), ("de_de", "Deutschland", False)):
            self.gui.write_text('<settings><setting id="locale.language">resource.language.%s</setting><setting id="locale.country">%s</setting></settings>' % (language, country))
            self.assertEqual(f.month_first(self.kodi.as_posix(), self.t()), want, language + country)
        self.put("dates", "month-first"); self.assertTrue(f.month_first(self.kodi.as_posix(), self.t()))


class FromBefore(Base):
    def genres(self):
        nodes = Path(self.kodi.as_posix() + f.NODES).parent; nodes.mkdir(parents=True)
        for g in f.GENRES.split(","): (nodes / ("skinvariables-shortcut-1101menu-customnode-%s.json" % g)).write_text("[]")

    def test_an_installation_from_before_keeps_its_ways_once(self):
        self.genres(); (self.theme / "VERSION").write_text("1.8.0\n"); (self.theme / "forest.json").write_text('{"accent": "blue", "kodi": {"dates": "day-first"}}')
        seen = f.values(self.device())
        self.assertEqual((seen["volume"], seen["dates"], seen["photos"]), (100, "day-first", "/userdata/screensaver/slides/"))
        self.assertNotIn("volume", self.said()["kodi"], "looking changes nothing")
        new = f.migrate(self.device()); self.assertEqual(new, {**{k: v for k, v in f.WAS["tv"].items() if k != "dates"}, "genre_menus": f.GENRES})
        self.assertEqual(self.said(), {"accent": "blue", "kodi": {"dates": "day-first", **new}}); self.assertEqual(f.values(self.device()), seen)
        self.put("volume", "keep"); self.assertEqual(f.migrate(self.device()), {}); self.assertEqual(self.get("volume"), "keep")

    def test_what_it_did_not_know_then_stays_alone(self):
        """another box's genre menus, and tabs under Kodi's own words: 1.8.0 left them out"""
        nodes = Path(self.kodi.as_posix() + f.NODES).parent; nodes.mkdir(parents=True); (self.theme / "VERSION").write_text("1.8.0")
        for g in ("guid-aaaa1111", "guid-00000002"): (nodes / ("skinvariables-shortcut-1101menu-customnode-%s.json" % g)).write_text("[]")
        menu = [{"label": "$LOCALIZE[20342]", "guid": "guid-aaaa1111"}, {"label": "TV Shows", "guid": "guid-00000002"}, {"label": "browse"}]
        (nodes / "skinvariables-shortcut-1101menu.json").write_text(json.dumps(menu))
        self.assertEqual(f.named(menu, self.t()), ["Movies", "TV Shows", None]); new = f.migrate(self.device())
        self.assertEqual((new["tabs"], new["genre_folders"]), (["-", "TV Shows", "Anime", "Browse"], False))
        self.assertNotIn("genre_menus", new)
        self.assertEqual(f.named(menu, self.t()), [None, "TV Shows", None])

    def test_by_hand(self):
        (self.theme / "VERSION").write_text("1.8.0")
        with contextlib.redirect_stdout(io.StringIO()) as out: self.assertEqual(f.main(["migrate", self.t(), (self.tmp / "scripts").as_posix(), self.kodi.as_posix(), "deck"]), 0)
        self.assertIn("dates: month-first", out.getvalue()); self.assertEqual(self.said(), {"kodi": f.WAS["deck"]})

    def test_the_mobile_device_and_an_install_that_broke_off(self):
        (self.tmp / "scripts").mkdir(); (self.tmp / "scripts/deck-kodi-polish.sh").write_text("")
        self.assertEqual(f.migrate(self.device("deck")), f.WAS["deck"])

    def test_a_new_installation_gets_the_defaults_also_after_one_that_broke_off(self):
        self.assertEqual(f.migrate(self.device()), {})
        (self.tmp / "scripts").mkdir()
        (self.tmp / "scripts/kodi-polish.sh").write_text("")
        (self.theme / "confirm_stop.py").write_text("")
        self.assertEqual(f.migrate(self.device()), {})
        self.assertEqual({n: self.get(n) for n in f.ALL}, {n: s[0] for n, s in f.ALL.items()})
        self.assertFalse((self.theme / "forest.json").exists())

    def test_the_version_number_does_not_tell_an_old_one_but_this_file_does(self):
        """another release may come first: 1.9.0 without settings is an old one too. One copied by hand has this file"""
        for version in ("1.5.9", "1.8.0", "1.9.0", "2.0.0"): (self.theme / "VERSION").write_text(version); self.assertTrue(f.before(self.device()), version)
        (self.theme / "forest_settings.py").write_text(""); self.assertEqual(f.before(self.device()), {})

    def test_what_was_not_the_default_is_never_a_default_now(self):
        for values in f.WAS.values():
            for name, value in values.items(): self.assertNotEqual(f.ALL[name][0], value, name); self.assertEqual(f.ALL[name][1](value), value)


class TheCommand(unittest.TestCase):
    def run_it(self, *words, home=None):
        sent = []
        def remote(device, capture=True, **data): sent.append((device, dict(data), dict(install.DEVICES[device]))); return home if data["do"] == "home" else None
        with mock.patch.object(install, "remote", remote), mock.patch.dict(install.DEVICES), mock.patch.dict(install.HOSTS), contextlib.redirect_stdout(io.StringIO()) as out:
            try: install.command(words)
            except SystemExit as e: return sent, str(e)
            return sent, out.getvalue()

    def test_one_setting(self):
        sent, out = self.run_it("tv", "--set", "volume", "80")
        self.assertEqual([d["set"] for _, d, _ in sent], [{"volume": 80}])
        self.assertIn("volume: 80, from the next start of Kodi", out)
        self.assertIn("after the next install", self.run_it("deck", "--set", "clock", "24")[1])
        for words in (("volume", "300"), ("nothing", "1")):
            sent, out = self.run_it("tv", "--set", *words)
            self.assertEqual(sent, [])
            self.assertIn(words[0], out)

    def test_a_mobile_device_of_somebody_else(self):
        sent, _ = self.run_it("deck", "--settings", home="/home/kim")
        self.assertEqual(sent[-1][2]["theme"], "/home/kim/.var/app/tv.kodi.Kodi/data/kodi-theme")
        self.assertEqual(sent[-1][2]["sd"], "/home/kim/Videos/Movies")

    def test_an_address(self):
        with mock.patch.object(install.subprocess, "run") as run, mock.patch.dict(install.HOSTS):
            run.return_value = mock.Mock(returncode=0, stdout=b"1\n"); install.command(["tv", "--settings", "--host", "root@192.168.1.20"])
            self.assertEqual(run.call_args[0][0][-2:], ["root@192.168.1.20", "python3 -"])
        self.assertIn("no address", self.run_it("tv", "--settings", "--host", "-oProxyCommand=x")[1])


if __name__ == "__main__": unittest.main()
