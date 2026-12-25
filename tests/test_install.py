"""Tests for install.py, tools/on_device.py and tools/health_check.py. The install runs for real on a throwaway Kodi folder."""
import apart        # first: the settings of this machine stay out of it
import base64
import contextlib
import io
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tests")]
import health_check
import health_weekly
import install
import on_device
import test_tv_scripts
from test_tv_scripts import BASH, UPSTREAM, Box

# stands for recolor_art.py's output, which needs Pillow
ART = {name + "/" + p.name: b"night " + p.name.encode() for name, src in install.GRAPHICS.items() for p in (ROOT / src).glob("*.*")}
ART["player/ring-arc.png"] = b"ring"


def tearDownModule():
    test_tv_scripts.tearDownModule(); test_tv_scripts._templates.clear()      # test_tv_scripts.py builds its own again


def has(device, **known):
    return dict(dict.fromkeys(install.tests(device), True), **{"fen_light": True, **known})


class FileMap(unittest.TestCase):
    def test_every_top_level_script_goes_to_the_tv(self):
        out = install.files("tv", has("tv"), ART)
        for p in ROOT.glob("*.sh"): self.assertEqual(out["/userdata/system/scripts/" + p.name], p.read_bytes())
        self.assertIn("/userdata/system/scripts/zz-kodi-night.sh", out)

    def test_every_script_that_runs_is_copied_first(self):
        for device in install.DEVICES:
            out = install.files(device, has(device), ART); d = install.DEVICES[device]
            for name, command, _ in install.steps(device, has(device)):
                with self.subTest(device=device, step=name):
                    self.assertTrue(name.startswith("service ") or d["scripts"] + "/" + name in out or d["theme"] + "/" + name in out, command)

    def test_the_weekly_check_and_the_lines_after_a_start_go_to_the_tv_only(self):
        out = install.files("tv", has("tv"), ART)
        for name in ("kodi_notices.py", "health_weekly.py", "health_check.py", "on_device.py"):       # each beside the ones it imports
            self.assertEqual(out["/userdata/system/kodi-theme/" + name], (ROOT / "tools" / name).read_bytes())
        self.assertEqual(out["/userdata/system/services/health_weekly"], (ROOT / "health_weekly").read_bytes())
        self.assertEqual(out["/userdata/system/services/crash_record"], (ROOT / "crash_record").read_bytes()); self.assertIn("/userdata/system/kodi-theme/kodi_crash.py", out)
        self.assertIn("/userdata/system/scripts/kodi-notices.sh", out)
        deck = install.files("deck", has("deck"), ART)        # nothing of it on the mobile device
        self.assertEqual([p for p in deck if "notices" in p or "health" in p or p.endswith("on_device.py")],
                         [])
        on = lambda **known: [name for name, _, _ in install.steps("tv", has("tv", **known)) if name.startswith("service ")]
        self.assertEqual(on(), []); self.assertEqual(on(health_weekly=False), ["service health_weekly"])
        self.assertEqual(on(crash_record=False), ["service crash_record"])

    def test_what_ends_the_frozen_starts_goes_to_the_tv_only(self):
        self.assertEqual(install.files("tv", has("tv"), ART)[install.TV + install.STEADY], (ROOT / "tools/usercustomize.py").read_bytes())
        self.assertEqual([p for p in install.files("deck", has("deck"), ART) if "usercustomize" in p], [])

    def test_the_games_add_on_goes_to_the_tv_only(self):
        out = install.files("tv", has("tv"), ART); home = install.DEVICES["tv"]["kodi"] + "/addons/script.forest.games/"
        here = {p.relative_to(ROOT / "script.forest.games").as_posix(): p.read_bytes() for p in (ROOT / "script.forest.games").rglob("*")
                if p.is_file() and "__pycache__" not in p.parts}
        self.assertIn("addon.xml", here); self.assertEqual({p[len(home):]: data for p, data in out.items() if p.startswith(home)}, here)
        self.assertEqual([p for p in install.files("deck", has("deck"), ART) if "forest.games" in p], [])

    def test_what_the_weekly_check_is_left_names_every_file_with_forest_night_on_and_off(self):
        left = install.health("tv", has("tv"), ART, "1.5.22"); theme = "/userdata/system/kodi-theme/"
        self.assertEqual((left["version"], sorted(left["tests"])), ("1.5.22", sorted(install.tests("tv"))))
        self.assertEqual(left["marks"]["kodi-tabs-five.sh"], sorted(health_check.marks((ROOT / "kodi-tabs-five.sh").read_text("utf-8"))))
        self.assertEqual(sorted(left["marks"]), sorted(install.PATCHES["tv"] + ["night/kodi-night.sh"]))
        night, day = left["files"]["night"], left["files"]["day"]
        self.assertEqual(day, {p: install.hashlib.sha256(d).hexdigest() for p, d in install.files("tv", has("tv", night=False), ART).items()})
        self.assertEqual(night[theme + "browse/movies.jpg"], install.hashlib.sha256(ART["browse/movies.jpg"]).hexdigest())       # the live one is Forest night's
        self.assertEqual(night[theme + "pre-night-art/browse/movies.jpg"], day[theme + "browse/movies.jpg"])
        self.assertFalse([p for p in day if p.endswith(("VERSION", "health.json"))])

    def test_an_install_sends_the_tv_what_the_weekly_check_needs_and_the_deck_nothing(self):
        for device in install.DEVICES:
            sent = []
            def remote(name, capture=True, **data):
                sent.append(data)
                if data["do"] == "look":
                    return {"has": has(device), "settings": {"fen_light": True}, "hashes": dict.fromkeys(data["paths"]), "version": None, "marks": [],
                            "busy": None, "running": False}
            with mock.patch.object(install, "remote", remote), mock.patch.object(install, "night_art", lambda: ART), contextlib.redirect_stdout(io.StringIO()):
                install.main(device)
            version = (ROOT / "VERSION").read_text("utf-8").strip()
            self.assertEqual([d["do"] for d in sent], ["home"] * (device == "deck") + ["look", "install"])
            self.assertEqual(sent[-1]["health"], install.health("tv", has("tv"), ART, version) if device == "tv" else None)

    def test_tv_sizes_never_reach_the_deck(self):
        names = {p.rsplit("/", 1)[-1] for p in install.files("deck", has("deck"), ART)}
        self.assertFalse(names & {"forest-bloom-kodi.sh", "kodi-polish.sh", "kodi-player-theme.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh", "Includes_Hubs.xml"})

    def test_nothing_private_and_unix_line_endings(self):
        for device in install.DEVICES:
            for path, data in install.files(device, has(device), ART).items():
                with self.subTest(path=path):
                    self.assertNotRegex(path, r"settings\.(db|xml)|batocera\.conf|__pycache__")
                    if path.endswith((".sh", ".py", ".xml")) or "/services/" in path: self.assertNotIn(b"\r\n", data)

    def test_controller_map_points_at_the_devices_own_script(self):
        for device, d in install.DEVICES.items():
            with self.subTest(device=device):
                out = install.files(device, has(device), ART); keymap = out[d["kodi"] + "/userdata/keymaps/joystick.xml"].decode()
                self.assertIn("RunScript(%s/confirm_stop.py)" % d["theme"], keymap)
                self.assertIn(d["theme"] + "/confirm_stop.py", out)

    def test_the_map_of_this_version_is_known_as_ours(self):
        """a new joystick.xml adds its hash to KEYMAPS, and the old ones stay: devices still have them"""
        for device, d in install.DEVICES.items():
            with tempfile.TemporaryDirectory() as tmp:
                path = pathlib.Path(tmp, "joystick.xml")
                path.write_bytes(install.files(device, has(device), ART)[d["kodi"] + "/userdata/keymaps/joystick.xml"])
                self.assertTrue(on_device.our_map(d, path))
                path.write_bytes(path.read_bytes().replace(b"</b>", b"</b><y>Stop</y>")); self.assertFalse(on_device.our_map(d, path))

    def test_the_starter_of_this_version_is_known_as_ours(self): self.assertTrue(on_device.our_starter(ROOT / "tools/usercustomize.py"), "add its hash to STARTERS")

    def test_a_map_of_your_own_gets_ours_beside_it(self):
        d = install.DEVICES["tv"]; maps = lambda **h: [p.rsplit("/", 1)[1] for p in install.files("tv", has("tv", **h), ART) if "/keymaps/" in p]
        self.assertEqual([maps(), maps(keymap=False), maps(keymap=False, second_map=False), maps(stop_prompt=False)], [["joystick.xml"], ["forest-joystick.xml"], [], []])

    def test_originals_of_the_graphics_stay_out_of_the_way_of_forest_night(self):
        live = "/userdata/system/kodi-theme/browse/movies.jpg"
        self.assertIn(live, install.files("tv", has("tv", night=False), ART))
        on = install.files("tv", has("tv"), ART)
        self.assertNotIn(live, on); self.assertIn(live.replace("browse/", "pre-night-art/browse/"), on)


class Marks(unittest.TestCase):
    def test_a_new_skin_without_a_home_menu_gets_no_rows(self):
        settings = {n: v[0] for n, v in install.forest_settings.ALL.items()}
        for there in (True, False):
            has = install.chosen(dict.fromkeys(install.tests("tv"), there), settings); names = [n for n, _, _ in install.steps("tv", has)]
            for name in ("kodi_home_rows.py", "browse_menu.py", "genre_folders.py"): self.assertEqual(name in names, there, name)

    def test_marks_are_read_from_the_scripts(self):
        self.assertEqual(health_check.marks('MARK="a v1"\nCARD=\'b v2\'\nTAG = "<!-- c: d -->"\nMARK="$X/no"\n[ -f "$F" ] && ! grep -qF "e v3" "$F"\n    if "forest-f" not in t'),
                         {"a v1", "b v2", "c: d", "e v3", "forest-f"})
        for script in sum(install.PATCHES.values(), list(install.NIGHT.values())):
            with self.subTest(script=script): self.assertTrue(health_check.marks((ROOT / script).read_text("utf-8")))

    def test_what_goes_into_tmdb_helper_is_known_as_such(self):
        for device, scripts in install.PATCHES.items():
            found = set().union(*(health_check.marks((ROOT / s).read_text("utf-8")) for s in scripts))
            self.assertEqual(set(health_check.OTHERS) - found, set(), device)


class Health(unittest.TestCase):
    GOOD = {"running": True, "answers": True, "version": "1.1.0", "marks": ["a v1"], "addons": {"plugin.video.fenlight": "2.1", "plugin.video.themoviedb.helper": "6.1"},
            "free_gb": {"/userdata": 300}, "sd": None, "updates": "2", "errors": {}, "unpinned": [], "copy": True, "restored": None}

    def check(self, differs={}, **change):
        lines = health_check.report(dict(self.GOOD, **change), {"a.sh": {"a v1"}}, differs, "1.1.0")
        with contextlib.redirect_stdout(io.StringIO()) as out: code = health_check.show(lines)
        return code, out.getvalue()

    def test_the_games_add_on_is_named_only_where_it_is(self):
        self.assertNotIn("Games button", self.check(games_off=None)[1]); self.assertIn("OK    Games button: on", self.check(games_off=False)[1])
        code, out = self.check(games_off=True); self.assertIn("WARN  Games button: its add-on is switched off in Kodi", out)
        # not every week
        self.assertEqual(health_weekly.problems([("WARN", "Games button: its add-on is switched off in Kodi, so the screen is black on the way to the games menu")]), [])

    def test_all_good(self):
        code, out = self.check()
        self.assertEqual(code, 0); self.assertNotRegex(out, "WARN|FAIL"); self.assertIn("device 1.1.0, repo 1.1.0", out)

    def test_a_fen_light_that_nobody_uses_is_not_missed(self):
        none = dict(self.GOOD["addons"], **{"plugin.video.fenlight": None})
        for used in ({}, {"fen_used": True}): self.assertIn("FAIL  Fen Light: not installed", self.check(addons=none, **used)[1])
        self.assertNotIn("Fen Light", self.check(addons=none, fen_used=False)[1])

    def test_broken_things_fail(self):
        for change in ({"marks": []}, {"answers": False}, {"updates": "0"}, {"free_gb": {"/userdata": 0}}, {"addons": dict.fromkeys(self.GOOD["addons"])},
                       {"unpinned": ["plugin.video.themoviedb.helper"]}):
            with self.subTest(change=change): self.assertEqual(self.check(**change)[0], 1)

    def test_another_tmdb_helper_is_no_fault(self):
        mark = "forest-bloom-polish: dark logos"
        with_helper = lambda version, **more: health_check.report(dict(self.GOOD,
                                                                       addons={"plugin.video.fenlight": "2.1",
                                                                               "plugin.video.themoviedb.helper": version}, **more), {"a.sh": {"a v1", mark}}, {}, "1.1.0")
        self.assertIn(("OK", "Patch a.sh: " + health_check.without([mark])), with_helper("6.22.9"))
        self.assertIn(("FAIL", "Patch a.sh: missing a v1"), with_helper("6.22.9", marks=[]))
        for version in ("6.15.6", None): self.assertIn(("FAIL", "Patch a.sh: missing " + mark), with_helper(version), "it was made for this one, so it is lost")

    def test_a_frozen_start_and_a_skin_file_that_is_not_valid_fail(self):
        self.assertIn("OK    Kodi: running and answering, add-ons too", self.check(addons_answer=True)[1])
        self.assertIn("OK    Kodi: running and answering\n", self.check(addons_answer=None)[1])        # no Fen Light to ask
        code, out = self.check(addons_answer=False)
        self.assertEqual(code, 1); self.assertIn("FAIL  Kodi: running, but its add-ons do not answer", out)
        self.assertIn("OK    Skin files: all valid XML", self.check(broken=[])[1])
        code, out = self.check(broken=["Home.xml", "VideoOSD.xml"])
        self.assertEqual(code, 1); self.assertIn("FAIL  Skin files: not valid XML: Home.xml, VideoOSD.xml", out)

    def test_a_settings_guard_that_did_not_run_before_this_start_is_said(self):
        # the device sends its own numbers and its own clock text: nothing here depends on the PC's time zone
        ran = dict(guard_hook=True, started=1_800_000_000, checked=[1_800_000_000 - 3, "2027-01-15 08:00"])
        self.assertIn("OK    Settings copy: there, checked 2027-01-15 08:00", self.check(**ran)[1])
        for change, said in (({"checked": [1_800_000_000 - 86400, "2027-01-14 08:00"]}, "2027-01-14 08:00"), ({"checked": [None, None]}, "never"), ({"checked": None}, "never")):
            with self.subTest(change=change):
                code, out = self.check(**dict(ran, **change)); self.assertEqual(code, 0)
                self.assertIn("WARN  Settings copy: there, but the settings guard did not run before this start of Kodi (last pass: %s)" % said, out)
        old = [1_800_000_000 - 86400, "2027-01-14 08:00"]
        self.assertNotIn("WARN", self.check(**dict(ran, guard_hook=False, checked=old))[1])      # the Deck: nothing runs before Kodi there
        self.assertNotIn("WARN", self.check(**dict(ran, started=None, checked=old))[1])          # Kodi is closed

    def test_a_damaged_note_of_the_guards_last_pass_does_not_stop_the_look(self):
        with tempfile.TemporaryDirectory() as kodi:
            self.assertEqual(on_device.checked(kodi), (None, None))
            stamp = pathlib.Path(kodi, "userdata/last-good/checked"); stamp.parent.mkdir(parents=True)
            for text in (b"", b"\0\0\0", b"2026-12-1", b"one\ntwo\n"):        # its time is the file's own, whatever a power cut left in it
                stamp.write_bytes(text); os.utime(stamp, (1_800_000_000, 1_800_000_000))
                at, when = on_device.checked(kodi)
                self.assertEqual(at, 1_800_000_000); self.assertRegex(when, r"^20\d\d-\d\d-\d\d \d\d:\d\d$")

    def test_things_worth_a_look_only_warn(self):
        for change in ({"running": False}, {"version": None}, {"sd": False}, {"updates": None}, {"errors": {"Kodi": 2}},
                       {"free_gb": {"/userdata": None}}, {"differs": {"/x/kodi-theme/browse/tv.jpg": None}}, {"unpinned": None}, {"copy": False}):
            with self.subTest(change=change):
                code, out = self.check(**change); self.assertEqual(code, 0); self.assertEqual(out.count("WARN"), 1)

    def test_a_restore_is_named(self):
        self.assertIn("Settings copy: there, last put back: 2026-12-14 10:00 guisettings.xml", self.check(restored="2026-12-14 10:00 guisettings.xml was broken")[1])

    def test_crashes_are_counted_and_a_recorder_that_is_off_is_said(self):
        self.assertNotIn("rash", self.check()[1])
        none = {"on": True, "kept": [], "days": None, "closing": None}
        self.assertIn("OK    Crashes of Kodi kept: none", self.check(crashes=none)[1])
        self.assertIn("OK    Crash while Kodi closed: last 2026-12-20 09:00", self.check(crashes=dict(none, closing="2026-12-20 09:00"))[1])
        kept = {"on": True, "closing": None, "kept": [["2026-12-16 10:00", ""], ["2026-12-22 10:00", "PyDict_SetDefault+0x3e"]], "days": 2}
        self.assertIn("WARN  Crashes of Kodi kept: 2, last 2026-12-22 10:00 in PyDict_SetDefault+0x3e (", self.check(crashes=kept)[1])
        self.assertIn("OK    Crashes of Kodi kept: 2", self.check(crashes=dict(kept, days=8))[1])       # said for a week, not for ever
        self.assertIn("WARN  Crash recorder: off", self.check(crashes=dict(none, on=False))[1])

    def test_steady_start_says_when_it_did_not_run(self):
        self.assertNotIn("Steady start", self.check()[1]); self.assertNotIn("Steady start", self.check(steady=None)[1])
        self.assertIn("OK    Steady start: ran in this Kodi", self.check(steady="all made")[1])
        self.assertIn("WARN  Steady start: its file is there but did not run in this Kodi", self.check(steady="")[1])
        self.assertIn("WARN  Steady start: ran in this Kodi, but not all of it worked: _ssl", self.check(steady="_ssl None: no")[1])


    def test_log_errors_are_counted_per_add_on_without_their_text(self):
        log = ("﻿2026-12-13 01:00:00.000 T:1    info <general>: Starting\n"
               "2026-12-13 01:00:01.000 T:1   error <general>: cannot open https://example.com/x?token=SECRET\n"
               "2026-12-13 01:00:02.000 T:2   error <general>: EXCEPTION Thrown\n  File \"/k/addons/plugin.video.fenlight/resources/lib/service.py\", line 1\n  key=SECRET\n"
               "2026-12-13 01:00:03.000 T:2 warning <general>: plugin.video.fenlight slow\n"
               "2026-12-13 01:00:04.000 T:2   error <general>: failed plugin://plugin.video.fenlight/?apikey=SECRET\n")
        self.assertEqual(on_device.log_errors(log), {"plugin.video.fenlight": 2, "Kodi": 1})


@unittest.skipUnless(BASH, "bash not found")
class Install(unittest.TestCase):
    LAYER = "fixtures"

    def setUp(self):
        self.box = b = Box(self.LAYER); self.addCleanup(b.close); tv = b.tmp.as_posix()
        self.device = dict(install.DEVICES["tv"], kodi=b.kodi.as_posix(), theme=b.theme.as_posix(), scripts=tv + "/scripts", backups=tv + "/backups")
        run = subprocess.run      # on Windows "bash" alone would be WSL's
        for patch in (mock.patch.dict(install.DEVICES, tv=self.device), mock.patch.object(install, "TV", tv), mock.patch.dict(os.environ, b.env),
                      mock.patch.object(on_device, "running", lambda name="": False), mock.patch.object(on_device, "WEEKLY", tv + "/logs/kodi-notices"),
                      mock.patch.object(on_device.subprocess, "run", lambda a, **k: run([BASH if a[0] == "bash" else a[0], *a[1:]], **k))):
            patch.start(); self.addCleanup(patch.stop)

    def install(self, **change):
        h = dict(dict.fromkeys(install.tests("tv"), False), health_weekly=True, crash_record=True, night=os.path.exists(str(self.box.gui) + ".pre-night"))
        want = install.files("tv", h, ART)
        changed = {p: (base64.b64encode(d).decode(), 0o644) for p, d in want.items() if not os.path.exists(p) or pathlib.Path(p).read_bytes() != d}
        data = dict(self.device, do="install", version="1.1.0", steps=install.steps("tv", h), files=changed, health=install.health("tv", h, ART, "1.1.0"))
        if self.LAYER == "fixtures":       # cut-down files: not all its anchors
            cut = ("kodi-polish.sh", "tmdbh-small-fixes.sh"); data["steps"] = [(n, c, [] if n in cut else m) for n, c, m in data["steps"]]; data["health"]["marks"].update(dict.fromkeys(cut, []))
        with contextlib.redirect_stdout(io.StringIO()) as out: on_device.install(dict(data, **change))
        return len(changed), out.getvalue()

    def test_first_install_then_again(self):
        self.box.theme.joinpath("shade.png").write_bytes(b"older")
        _, out = self.install()
        self.assertIn("Installed 1.1.0", out); self.assertIn("Forest night applied", out)
        self.assertEqual(self.box.theme.joinpath("VERSION").read_text(), "1.1.0\n")
        self.assertIn('id="ForestBloom" type="bool">true', self.box.settings.read_text())
        self.assertEqual([p.read_bytes() for p in self.box.tmp.glob("backups/theme-*/**/shade.png")], [b"older"])
        first = next(self.box.tmp.glob("backups/theme-*")); before = self.box.files()
        with mock.patch.object(on_device.time, "strftime", lambda *a: "/" + first.name): copied, out = self.install()      # in the same second
        after = self.box.files(); self.assertTrue(first.with_name(first.name + "-2").is_dir())
        self.assertIn("Forest night refreshed: 0 graphics", out)
        # when the settings guard last ran
        self.assertEqual({p for p in after if after[p] != before.get(p) and not p.startswith("backups/")} - {"kodi/userdata/last-good/checked"},
                         set(), "a second install changes nothing")

    def test_another_tmdb_helper_does_not_stop_the_install(self):
        mark, steps = "forest-bloom-polish: dark logos", lambda *marks: [("one.sh", "true", list(marks)), ("two.sh", "echo second", [])]
        helper = self.box.kodi / "addons/plugin.video.themoviedb.helper/addon.xml"; also = dict(others=health_check.OTHERS, made_for=health_check.MADE_FOR)
        is_now = lambda version: helper.write_text('<?xml version="1.0"?>\n<addon id="plugin.video.themoviedb.helper"\n  version="%s" name="x">\n</addon>' % version, "utf-8")
        is_now("6.22.9"); _, out = self.install(steps=steps(mark), **also); self.assertIn("other code: black title logos stay dark", out); self.assertIn("second", out)
        with self.assertRaises(SystemExit) as stop: self.install(steps=steps(mark, "of the skin"), **also)
        self.assertIn("(of the skin)", str(stop.exception))
        is_now("6.15.6")          # the one it was made for: then it is a fault
        with self.assertRaises(SystemExit) as stop: self.install(steps=steps(mark), **also)
        self.assertIn(mark, str(stop.exception))

    def addons_db(self, rules=()):
        db = self.box.kodi / "userdata/Database/Addons33.db"; db.parent.mkdir(exist_ok=True)
        self.box.kodi.joinpath("userdata/Database/Addons27.db").write_bytes(b"an older Kodi's")
        with contextlib.closing(sqlite3.connect(db)) as c, c:
            c.execute("CREATE TABLE update_rules (id integer primary key, addonID TEXT, updateRule INTEGER)")
            c.execute("CREATE TABLE installed (id INTEGER PRIMARY KEY, addonID TEXT UNIQUE, enabled BOOLEAN, installDate TEXT, lastUpdated TEXT, lastUsed TEXT, "
                      "origin TEXT NOT NULL DEFAULT '', disabledReason INTEGER NOT NULL DEFAULT 0)")
            c.executemany("insert into installed (addonID) values (?)",
                          [(a,) for a in ("plugin.video.themoviedb.helper", "skin.arctic.fuse.2", "script.skinvariables", "plugin.video.youtube")])
            c.executemany("insert into update_rules (addonID, updateRule) values (?, ?)", rules)
        def rules():
            with contextlib.closing(sqlite3.connect(db)) as c: return sorted(c.execute("select addonID, updateRule from update_rules").fetchall())
        return rules

    def test_patched_add_ons_lose_auto_update_and_settings_get_a_copy(self):
        self.assertIsNone(on_device.unpinned(self.device["kodi"]))        # no database: nothing to say
        rules = self.addons_db([("skin.arctic.fuse.2", 2)])
        self.assertEqual(on_device.unpinned(self.device["kodi"]), ["plugin.video.themoviedb.helper", "script.skinvariables"])
        _, out = self.install()
        self.assertIn("auto-update off for: plugin.video.themoviedb.helper, script.skinvariables", out)
        # only installed ones, a rule that is there stays
        self.assertEqual(rules(), [("plugin.video.themoviedb.helper", 1), ("script.skinvariables", 1), ("skin.arctic.fuse.2", 2)])
        self.assertEqual(on_device.unpinned(self.device["kodi"]), [])
        copy = self.box.gui.parent / "last-good/guisettings.xml"
        self.assertEqual(copy.read_bytes(), self.box.gui.read_bytes()); self.assertIn(b"Forest night", copy.read_bytes())
        _, out = self.install(backups=self.device["backups"] + "-2")
        self.assertNotIn("auto-update off", out)

    def test_the_games_add_on_is_switched_on_once_and_stays_off_when_switched_off(self):
        self.addons_db(); db = on_device.addons_db(self.device["kodi"])
        def row():
            with contextlib.closing(sqlite3.connect(db)) as c:
                return c.execute("select enabled, disabledReason, installDate from installed where addonID = 'script.forest.games'").fetchall()
        _, out = self.install(); self.assertIn("switched on: " + ", ".join(on_device.ADDONS), out)
        self.assertEqual({a for a in on_device.ADDONS if not (self.box.kodi / "addons" / a / "addon.xml").is_file()}, set())
        self.assertEqual([r[:2] for r in row()], [(1, 0)]); self.assertRegex(row()[0][2], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        with contextlib.closing(sqlite3.connect(db)) as c, c: c.execute("update installed set enabled = 0, disabledReason = 1 where addonID = 'script.forest.games'")
        _, out = self.install(backups=self.device["backups"] + "-2")
        self.assertNotIn("switched on", out); self.assertEqual([r[:2] for r in row()], [(0, 1)]); self.assertIs(on_device.games_off(self.device["kodi"]), True)
        # an install that stopped halfway, then a Kodi start: Kodi noted the new add-on as off, and nobody chose that
        with contextlib.closing(sqlite3.connect(db)) as c, c: c.execute("update installed set enabled = 0, disabledReason = 0 where addonID = 'script.forest.games'")
        _, out = self.install(backups=self.device["backups"] + "-3")
        self.assertIn("switched on: script.forest.games", out); self.assertEqual([r[:2] for r in row()], [(1, 0)]); self.assertIs(on_device.games_off(self.device["kodi"]), False)

    def test_the_games_add_on_is_only_switched_on_where_it_is(self):
        self.addons_db()                                                    # the mobile device: no such folder
        self.assertIs(on_device.enable(self.device["kodi"]), False); self.assertIsNone(on_device.games_off(self.device["kodi"]))

    def test_a_database_that_cannot_be_used_is_said_and_does_not_stop_the_install(self):
        self.addons_db()
        self.box.kodi.joinpath("userdata/Database/Addons40.db").write_bytes(b"")       # a newer Kodi's, still empty: not the one
        self.assertEqual(on_device.unpinned(self.device["kodi"]), ["plugin.video.themoviedb.helper", "script.skinvariables", "skin.arctic.fuse.2"])
        with mock.patch.object(on_device.sqlite3, "connect", side_effect=sqlite3.OperationalError("database is locked")):
            self.assertIsNone(on_device.pin(self.device["kodi"]))
            _, out = self.install()
        self.assertIn("could not be switched off", out)
        self.assertRegex(out, "script.forest.games, .*resource.uisounds.forest.chip could not be switched on")
        self.assertIn("Installed 1.1.0", out)

    def test_look_reports_the_switches_and_the_copy(self):
        ask = dict(self.device, paths=[], tests={}, marks=[], drives=[], sd=None)
        seen = on_device.look(ask)
        self.assertEqual((seen["unpinned"], seen["copy"], seen["restored"]), (None, False, None))
        self.addons_db(); self.install()
        log = self.box.gui.parent / "last-good/restored.log"; log.write_text("2026-12-14 10:00 a\n2026-12-15 10:00 guisettings.xml was broken, put back from the copy\n")
        seen = on_device.look(ask)
        self.assertEqual((seen["unpinned"], seen["copy"], seen["restored"]), ([], True, "2026-12-15 10:00 guisettings.xml was broken, put back from the copy"))

    def test_the_weekly_check_on_the_box_finds_what_the_check_from_the_computer_finds(self):
        theme = self.device["theme"]
        self.assertIsNone(health_weekly.lines(theme))                     # nothing left by an installer yet
        self.addons_db(); self.install(drives=[])
        said = lambda: {text.split(":")[0]: (level, text) for level, text in health_weekly.lines(theme)}
        fine = (["Theme version", "Theme files", "Skin files", "Settings copy", "Auto-update of the patched add-ons"]
                + ["Patch " + pathlib.Path(p).name for p in install.PATCHES["tv"] + ["kodi-night.sh"]])
        first = said()
        for line in fine: self.assertEqual(first[line][0], "OK", first[line])
        self.assertEqual(first["Kodi"], ("WARN", "Kodi: not running")); self.assertEqual(health_weekly.problems([first["Kodi"]]), [])
        shade = self.box.theme / "shade.png"; whole = shade.read_bytes(); shade.write_bytes(b"changed"); self.box.theme.joinpath("VERSION").unlink()
        after = said()
        self.assertEqual(after["Theme files"][0], "WARN"); self.assertRegex(after["Theme files"][1], r"^Theme files: 1 differ from the repo: \S*shade\.png$")
        self.assertEqual(after["Theme version"], ("WARN", "Theme version: device unknown, repo 1.1.0"))
        self.assertEqual({line for line in after if after[line] != first[line]}, {"Theme files", "Theme version"})
        shade.write_bytes(whole); self.box.theme.joinpath("VERSION").write_text("1.1.0\n")
        self.assertEqual(self.box.night("revert").returncode, 0)          # Forest night switched off on the box: its graphics are the other ones now
        off = said()
        self.assertEqual(off["Theme files"][0], "OK", off["Theme files"]); self.assertNotIn("Patch kodi-night.sh", off)      # its marks are not missed either
        self.assertEqual({line for line in off if off[line] != first[line]}, set())

    def test_an_install_takes_back_what_the_last_weekly_check_left_to_say(self):
        kept = self.box.tmp / "logs/kodi-notices"; kept.mkdir(parents=True)
        for name in ("health-notice", "health-checked", "health.log", "episodes-counted"): kept.joinpath(name).write_text("2\n")
        self.install()
        self.assertEqual(sorted(p.name for p in kept.iterdir()), ["episodes-counted", "health.log"])       # the next check comes within the hour

    def test_a_cut_settings_file_is_put_back_before_the_steps(self):
        self.install(); whole = self.box.gui.read_bytes()
        self.box.gui.write_bytes(whole[:50])
        _, out = self.install(backups=self.device["backups"] + "-2")
        self.assertIn("guisettings.xml was broken, put back from the copy", out); self.assertEqual(self.box.gui.read_bytes(), whole)

    def test_a_skin_file_that_is_not_valid_stops_the_install_and_shows_in_the_look(self):
        self.install(); self.assertEqual(on_device.broken_skin_files(self.device["kodi"]), [])
        # a file no patch has a mark in, so that only this check can notice it
        cut = next(p for p in sorted(self.box.kodi.glob("addons/skin.arctic.fuse.2/1080i/*.xml")) if b"forest-" not in p.read_bytes() and len(p.read_bytes()) > 400)
        whole = cut.read_bytes(); cut.write_bytes(whole[:len(whole) // 2])       # cut short, as a write that was killed leaves it
        self.assertEqual(on_device.broken_skin_files(self.device["kodi"]), [cut.name])
        self.assertEqual(on_device.look(dict(self.device, paths=[], tests={}, marks=[], drives=[], sd=None))["broken"], [cut.name])
        with self.assertRaisesRegex(SystemExit, "these skin files are not valid XML: " + cut.name): self.install(backups=self.device["backups"] + "-2")
        self.assertFalse(self.box.theme.joinpath("VERSION").exists())

    def test_an_answer_is_told_from_a_notice_and_from_silence(self):
        class Socket:
            def __init__(self, parts): self.parts = list(parts)
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def settimeout(self, t): pass
            def sendall(self, data): pass
            def recv(self, n): return self.parts.pop(0) if self.parts else b""
        notice = b'{"jsonrpc":"2.0","method":"Player.OnPlay","params":{"data":{}}}'
        for parts, result in (([notice + b'{"id":1,"jsonrpc":"2.0","result":[{"playerid":1}]}'], [{"playerid": 1}]), ([b'{"id":1,"jsonrpc":"2.0","result":[]}'], []),
                              ([notice, b'{"id":1,"jsonrpc":"2.0",', b'"result":"pong"}'], "pong"), ([notice], None), ([], None)):
            with self.subTest(parts=parts), mock.patch.object(on_device.socket, "create_connection", lambda *a, parts=parts: Socket(parts)):
                self.assertEqual(on_device.rpc("X"), result)
        with mock.patch.object(on_device, "running", lambda name="": True), mock.patch.object(on_device.socket, "create_connection", lambda *a: Socket([notice])):
            self.assertIn("does not answer", on_device.busy())       # a notice alone is not "nothing is playing"

    def test_add_ons_that_do_not_answer_are_told_from_kodi_that_does(self):
        def kodi(list_reply, enabled=True, installed=True):
            def ask(method, wait=5, **p):
                if method == "Addons.GetAddonDetails":
                    return {"id": 1, "result": {"addon": {"addonid": p["addonid"], "enabled": enabled}}} if installed else {"id": 1, "error": {"code": -32602}}
                return list_reply
            return mock.patch.object(on_device, "ask", ask)
        with kodi({"id": 1, "result": {"files": []}}): self.assertIs(on_device.addons_answer(), True)
        with kodi(None): self.assertIs(on_device.addons_answer(), False)                                   # no reply in time: frozen
        with kodi({"id": 1, "error": {"code": -32100}}): self.assertIsNone(on_device.addons_answer())      # an error is an answer, but says nothing
        with kodi(None, enabled=False): self.assertIsNone(on_device.addons_answer())                       # switched off: not asked
        with kodi(None, installed=False): self.assertIsNone(on_device.addons_answer())

    def test_stops_at_the_first_step_that_fails(self):
        for steps, text in (([("one", "exit 3", []), ("two", "touch $KODI_THEME/two", [])], "STOPPED at one: exit code 3"),
                            ([("one", "true", ["no-such-mark"]), ("two", "touch $KODI_THEME/two", [])], "no-such-mark")):
            with self.subTest(text=text), self.assertRaisesRegex(SystemExit, text): self.install(steps=steps, backups=self.device["backups"] + text[:4])
            self.assertFalse(self.box.theme.joinpath("two").exists()); self.assertFalse(self.box.theme.joinpath("VERSION").exists())

    def test_refuses_while_something_plays(self):
        before = self.box.files()
        with mock.patch.object(on_device, "running", lambda name="": True):
            for answer in ([{"playerid": 1}], None):
                with self.subTest(answer=answer), mock.patch.object(on_device, "rpc", lambda m, **k: answer), self.assertRaisesRegex(SystemExit, "Nothing was changed"):
                    self.install()
        self.assertEqual(self.box.files(), before)

    def test_a_copy_that_breaks_off_leaves_no_version(self):
        self.install(); version = self.box.theme / "VERSION"; self.assertTrue(version.exists())
        with mock.patch.object(on_device, "write", side_effect=OSError("disk full")), self.assertRaisesRegex(SystemExit, "STOPPED while copying: disk full"):
            self.install(files={"/x": (base64.b64encode(b"x").decode(), 0o644)}, backups=self.device["backups"] + "-2")
        self.assertFalse(version.exists())


@unittest.skipUnless(BASH and UPSTREAM.is_dir(), "no tests/upstream/tv")
class InstallUpstream(Install):
    LAYER = "upstream"


if __name__ == "__main__":
    unittest.main()
