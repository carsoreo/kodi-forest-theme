"""tools/walk_on_device.py against a stand-in for Kodi: what it refuses, and what it does when something goes wrong."""
import apart        # first: the settings of this machine stay out of it
import io
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import kodi_walk
import walk_on_device as walk

ALL = list(walk.scenes(None, None))
# one add-on folder a walk: every scene, in three walks
WALKS = [[s for s in ALL if s not in walk.FOLDERS] + ["seasons"], ["episodes"], ["films"], ["back"]]
ADDRESS = "plugin://plugin.video.fenlight/?mode=extras_menu_choice&media_type=movie&tmdb_id=10843&is_external=true"
WAY_OUT = {"Dialog.Close(all,true)", "ActivateWindow(home)", "SetFocus(%d)" % walk.TABS}
FEN = re.escape(walk.FEN)
# every built-in the walk may send, in full: a new one has to be put here on purpose
BUILTINS = [r"SetFocus\((300|601)\)", r"TakeScreenshot\(.*/temp/walk-test/\d\d-[\w-]+\.png,sync\)", r"Dialog\.Close\(all,true\)", r"ActivateWindow\(home\)",
            r"UpdateLibrary\(video,special://skin/foo\)", FEN + r"open_settings\)", FEN + r"trakt_manager_choice&tmdb_id=10843&imdb_id=None&tvdb_id=None&media_type=movie\)",
            r"ActivateWindow\(videos," + FEN + r"build_(season_list&tmdb_id=1396|episode_list&tmdb_id=1396&season=1|movie_list&action=tmdb_movies_popular),return\)"]
BUILTINS = [b.replace(FEN, r"RunPlugin\(" + FEN) if b.startswith(FEN) else b for b in BUILTINS]


class Kodi(walk.Kodi):
    """Answers like Kodi on Home and opens the windows the scenes ask for.
    plays_at: the call at which something starts to play. busy: looks that find Kodi busy after every press.
    depth: Back presses an add-on folder needs. plays_for: a built-in that starts playback and opens no window.
    busy_folder: an add-on folder that never stops loading. flicker: after a press Kodi looks quiet once, then busy.
    late: (part of a built-in, looks at the window, window): what that built-in opens only after so many looks.
    popup: a dialog that comes up when Home's row is given the focus."""
    def __init__(self, skin=walk.SKIN, playing=False, plays_at=None, stuck=False, busy=0, used=False, tab=1, kind="movie", opens=True, focuses=True,
                 error=None, limit_at=None, depth=1, plays_for=None, busy_folder=False,
                 screensaver=False, address=ADDRESS, flicker=False, late=None, popup=False, tabs=("Movies", "TV Shows", "Music"), crashes_at=None):
        super().__init__(limit=600)
        self.updates, self.crashes_at, self.gone = 0, crashes_at, False
        self.depth, self.deep, self.plays_for, self.busy_folder = depth, 0, plays_for, busy_folder
        self.screensaver, self.address, self.flicker, self.late, self.popup, self.tabs = screensaver, address, flicker, late, popup, tabs
        self.coming, self.looks, self.players = None, [], [{"playerid": 1}]
        self.skin, self.is_playing, self.plays_at, self.stuck, self.busy, self.used = skin, playing, plays_at, stuck, busy, used
        self.tab, self.kind, self.opens, self.focuses, self.error, self.limit_at = tab, kind, opens, focuses, error, limit_at
        self.at, self.focused, self.sent, self.calls, self.busy_left, self.began = walk.HOME, walk.TABS, [], 0, 0, None

    def ask(self, method, params):
        self.calls += 1
        if self.calls == self.plays_at: self.is_playing, self.began = True, len(self.sent)
        self.sent.append((method, params))
        if self.gone and method == self.error: raise walk.Gone("Kodi closed the connection")
        if method == self.error: return {"error": {"code": -32100, "message": "Bad client permission."}}
        return {"result": self.answer(method, params)}

    def answer(self, method, params):
        if method == "JSONRPC.Ping": return "pong"
        if method == "Player.GetActivePlayers": return self.players if self.is_playing else []
        if method == "Player.Stop": self.is_playing = False; return "OK"
        if method == "Settings.GetSettingValue": return {"value": self.skin}
        if method == "XBMC.GetInfoLabels": return {n: self.info(n) for n in params["labels"]}
        if method == "XBMC.GetInfoBooleans":
            whole = set(params["booleans"]) == set(walk.BUSY)
            busy = self.looks.pop(0) if whole and self.looks else self.busy_left > 0; self.busy_left -= self.busy_left > 0 and whole
            return {b: self.flag(b, busy) for b in params["booleans"]}
        if method == "Input.ExecuteAction":
            action = params["action"]
            self.sent[-1] = (method, dict(params, at=self.at, focused=self.focused, tab=self.tab, busy=self.busy_left > 0 or any(self.looks), playing=self.is_playing))
            self.busy_left, self.screensaver, self.looks = self.busy, False, [False, True] if self.flicker else []
            if action == self.limit_at: self.end = 0
            home, on_tabs, on_row = self.at == walk.HOME, self.focused == walk.TABS, self.focused == walk.ROW
            if action == "back" and self.at == walk.FOLDER and self.deep > 1: self.deep -= 1
            elif action == "back" and not self.stuck: self.at = walk.HOME
            elif home and on_tabs and action in ("left", "right"): self.tab = max(1, min(len(self.tabs), self.tab + (1 if action == "right" else -1)))
            elif home and self.opens and action == "select" and on_row: self.at = walk.TITLE
            elif home and self.opens and action == "up" and on_tabs: self.at = "DialogSelect.xml"
            elif home and self.opens and action == "contextmenu": self.at = "DialogContextMenu.xml"
            return "OK"
        raise AssertionError("the walk must not call " + method)

    def info(self, name):
        if name == "Window.Property(xmlfile)" and self.coming:
            self.coming[0] -= 1
            if self.coming[0] <= 0: self.at, self.coming = self.coming[1], None
        return {"Window.Property(xmlfile)": "/skin/1080i/" + self.at, "Container(300).NumItems": str(len(self.tabs)), "Container(300).CurrentItem": str(self.tab),
                "Container(300).ListItem.Label": self.tabs[self.tab - 1], "Container(601).ListItem.DBType": self.kind, "Container(601).ListItem.FileNameAndPath": self.address,
                "Container.NumItems": "5" if self.at == walk.FOLDER else "0"}.get(name, "")

    def flag(self, name, busy):
        # as Kodi does: off Home, Home's row reads as updating for ever (it left the first version of the walk inside a folder)
        if name == "Container(%d).IsUpdating" % walk.ROW: return busy or self.at != walk.HOME
        if name in walk.BUSY: return busy or self.busy_folder and self.at == walk.FOLDER
        windows = (walk.HOME, walk.FOLDER, "Settings.xml")        # the rest are dialogs
        return {"System.IdleTime(120)": not self.used, "System.ScreenSaverActive": self.screensaver, "Window.IsActive(home)": self.at not in windows[1:],
                "System.HasModalDialog": self.at not in windows, "Control.HasFocus(601)": self.focused == walk.ROW and (self.popup or self.at == walk.HOME)}[name]

    def builtin(self, command):
        self.sent.append(("builtin", command))
        if command.startswith("TakeScreenshot("): pathlib.Path(command[15:].rsplit(",", 1)[0]).write_bytes(b"png")
        elif command.startswith("SetFocus("):
            self.focused = int(command[9:-1]) if self.focuses and self.at == walk.HOME else self.focused
            if self.popup and self.focused == walk.ROW: self.at = "DialogConfirm.xml"
        elif command in ("Dialog.Close(all,true)", "ActivateWindow(home)"):
            if not self.stuck and (self.at != walk.FOLDER or command.startswith("Activate")): self.at = walk.HOME
        elif command.startswith("UpdateLibrary("):
            self.updates += 1
            if self.updates == self.crashes_at: self.error = "Input.ExecuteAction"; self.gone = True
        elif self.plays_for and self.plays_for in command: self.is_playing, self.began = True, len(self.sent)
        elif self.late and self.late[0] in command: self.coming = list(self.late[1:])
        elif self.opens:
            self.deep = self.depth
            self.at = {"open_settings": "settings_manager.xml", "trakt_manager_choice": "select.xml"}.get(command.split("mode=")[1].split("&")[0].rstrip(")"), walk.FOLDER)

    def presses(self): return [p for m, p in self.sent if m == "Input.ExecuteAction"]
    def pressed(self): return [p["action"] for p in self.presses()]
    def did(self): return [c for m, c in self.sent if m == "builtin"]


class Walk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.kodi = pathlib.Path(self.tmp.name)
        copy = self.kodi / "userdata/last-good/guisettings.xml"; copy.parent.mkdir(parents=True); copy.write_text("<settings/>")
        clock = [1000.0]       # no real waiting: the walk's clock moves when it sleeps
        for name, stand_in in {"time": lambda: clock[0], "sleep": lambda s: clock.__setitem__(0, clock[0] + s)}.items():
            patch = mock.patch.object(walk.time, name, stand_in); patch.start(); self.addCleanup(patch.stop)

    def run_walk(self, k, scenes=("row",), **more):
        return walk.walk(dict({"kodi": self.kodi.as_posix(), "name": "walk-test", "limit": 600, "scenes": scenes and list(scenes)}, **more), k)

    def all_scenes(self, **how):
        """every scene, one add-on folder a walk; the stand-ins and what came out"""
        runs = [(Kodi(**how), scenes) for scenes in WALKS]
        return [(k, self.run_walk(k, scenes, name="walk-test")) for k, scenes in runs]

    def test_the_stress_test_waits_every_time_and_says_where_kodi_went_away(self):
        k = Kodi(busy=2); out = self.run_walk(k, ("back",), rounds=5)
        self.assertEqual((out["stopped"], out["skipped"], out["shots"], out["said"], k.at), (None, {}, [], ["back: 5 rounds without a crash"], walk.HOME))
        backs = [p for p in k.presses() if p["action"] == "back"]
        self.assertEqual([(p["at"], p["busy"]) for p in backs], [(walk.FOLDER, False)] * 5)          # one press a round, never into a busy Kodi
        k = Kodi(busy=2); k.end = walk.time.time() + 90; out = self.run_walk(k, ("back",), rounds=5000)
        self.assertIsNone(out["stopped"]); self.assertLess(k.updates, 60)                            # it ends by itself, in time
        k = Kodi(); left = [2, 9, 9, 2]; k.scripts = lambda: left.pop(0) if len(left) > 1 else left[0]
        self.assertIsNone(self.run_walk(k, ("back",), rounds=1)["stopped"]); self.assertEqual(left, [2])      # it waits for Home's rows
        k = Kodi(); left = [2, 9]; k.scripts = lambda: left.pop(0) if len(left) > 1 else left[0]
        self.assertIn("kept running", self.run_walk(k, ("back",), rounds=3)["skipped"]["back"])
        out = self.run_walk(Kodi(crashes_at=3), ("back",), rounds=5)
        self.assertIn("KODI WENT AWAY in round 3", out["stopped"]); self.assertEqual(out["said"], ["back: 2 rounds without a crash"])
        self.assertIn("one add-on folder a walk", self.run_walk(Kodi(), ("back", "films"))["stopped"])

    def test_every_scene_leaves_pictures_and_the_walk_ends_on_home(self):
        shots = []
        for k, out in self.all_scenes(busy=2):
            self.assertEqual((out["stopped"], out["skipped"]), (None, {})); shots += out["shots"]
            self.assertTrue(all((self.kodi / "temp/walk-test" / s).exists() for s in out["shots"]))
            self.assertEqual((k.at, k.did()[-1]), (walk.HOME, "SetFocus(%d)" % walk.TABS))
            self.assertFalse((self.kodi / "temp/walk.lock").exists())
        for name in ("row", "genre-menu", "options-menu", "title-down3", "settings-down", "dialog", "seasons", "episodes-down", "films"):
            self.assertTrue(any(s[3:] == name + ".png" for s in shots), name)

    def test_without_scenes_it_takes_the_usual_ones(self):
        k = Kodi(); out = self.run_walk(k, None)
        self.assertEqual((out["stopped"], out["skipped"]), (None, {})); self.assertNotIn("RunPlugin(%splayback" % walk.FEN, " ".join(k.did()))
        self.assertFalse([c for c in k.did() if c.startswith("ActivateWindow(videos")])

    def test_it_sends_nothing_that_changes_a_setting_the_volume_or_the_library(self):
        for k, _ in self.all_scenes():
            self.assertLessEqual({m for m, _ in k.sent},
                                 {"JSONRPC.Ping", "Player.GetActivePlayers", "Settings.GetSettingValue", "XBMC.GetInfoBooleans", "XBMC.GetInfoLabels",
                                  "Input.ExecuteAction", "builtin"})
            self.assertLessEqual(set(k.pressed()), {"left", "right", "up", "down", "select", "back", "contextmenu", "info"})      # info opens the album info, read only
            for command in k.did(): self.assertTrue(any(re.fullmatch(b, command) for b in BUILTINS), command)

    def test_what_counts_as_busy(self):
        self.assertEqual(walk.BUSY, ["Window.IsActive(busydialog)", "Window.IsActive(busydialognocancel)", "Container.IsUpdating",
                                     "Window.IsVisible(home) + Container(601).IsUpdating"])

    def test_select_is_pressed_once_on_a_film_in_homes_first_row(self):
        for scenes in (WALKS[0], ["title"]):        # also when nothing before it went to the first tab
            k = Kodi(tab=2); self.assertIsNone(self.run_walk(k, scenes)["stopped"])
            selects = [p for p in k.presses() if p["action"] == "select"]
            self.assertEqual([(p["at"], p["focused"], p["tab"]) for p in selects], [(walk.HOME, walk.ROW, 1)])

    def test_select_is_not_pressed_on_anything_else(self):
        cases = {"not a film": Kodi(kind="episode"), "of no known kind": Kodi(kind=""), "did not take the focus": Kodi(focuses=False), "no address": Kodi(address=""),
                 "does not open Fen Light's title page (plugin://plugin.video.fenlight/?mode=playback.media": Kodi(address="plugin://plugin.video.fenlight/?mode=playback.media&media_type=movie"),
                 "does not open Fen Light's title page (/films/After Hours.mkv)": Kodi(address="/films/After Hours.mkv")}
        for why, k in cases.items():
            out = self.run_walk(k, ["title", "row"])
            self.assertIn(why, out["skipped"]["title"]); self.assertNotIn("select", k.pressed()); self.assertIsNone(out["stopped"])

    def test_a_dialog_over_home_gets_no_press(self):
        k = Kodi(popup=True); out = self.run_walk(k, ["options"])
        self.assertIn("did not take the focus", out["skipped"]["options"]); self.assertEqual(k.pressed(), []); self.assertEqual(k.at, walk.HOME)

    def test_no_press_while_kodi_is_busy(self):
        for how in ({"busy": 3, "depth": 3}, {"flicker": True}):         # also not the Back presses that leave a folder, and not after one quiet look
            k = Kodi(**how); out = self.run_walk(k, WALKS[0])
            self.assertEqual([p["action"] for p in k.presses() if p["busy"]], [], how)
            self.assertGreater(len(k.presses()), 25); self.assertGreaterEqual(k.pressed().count("back"), how.get("depth", 1)); self.assertIsNone(out["stopped"])

    def test_it_does_not_start_and_presses_nothing(self):
        on_title, in_settings = Kodi(), Kodi(); on_title.at, in_settings.at = walk.TITLE, "Settings.xml"
        cases = {"something is playing": Kodi(playing=True), "the skin is skin.estuary": Kodi(skin="skin.estuary"), "used in the last two minutes": Kodi(used=True),
                 "Kodi answered Player.GetActivePlayers with": Kodi(error="Player.GetActivePlayers"), "no scene named nope": Kodi(),
                 "a dialog is open (extras.xml)": on_title, "not on Home, or a dialog is open (Settings.xml)": in_settings, "one add-on folder a walk": Kodi()}
        for why, k in cases.items():
            out = self.run_walk(k, ["row", "nope"] if "nope" in why else ["seasons", "films"] if "folder" in why else ["row"])
            self.assertIn("not started", out["stopped"]); self.assertIn(why, out["stopped"]); self.assertEqual((k.presses(), k.did(), out["shots"]), ([], [], []), why)
        self.assertEqual((on_title.at, in_settings.at), (walk.TITLE, "Settings.xml"))        # whoever was there still is
        (self.kodi / "userdata/last-good/guisettings.xml").unlink()
        k = Kodi(); self.assertIn("no settings copy", self.run_walk(k)["stopped"]); self.assertEqual((k.presses(), k.did()), ([], []))
        self.assertFalse((self.kodi / "temp").exists())

    def test_two_walks_never_run_on_one_kodi(self):
        held = self.kodi / "temp/walk.lock"; held.parent.mkdir(); held.write_bytes(b"")
        k = Kodi(); out = self.run_walk(k)
        self.assertIn("not started: another walk is running", out["stopped"]); self.assertEqual((k.presses(), k.did()), ([], [])); self.assertTrue(held.exists())
        old = walk.time.time() - walk.LOCK_FOR - 1; os.utime(held, (old, old))          # one that died: its file is too old to be alive
        self.assertIsNone(self.run_walk(Kodi())["stopped"]); self.assertFalse(held.exists())
        self.assertGreater(walk.LOCK_FOR, 420 + 90 + 60)        # the limit, the way out, and room

    def test_now_starts_it_on_a_kodi_that_was_just_used(self):
        self.assertIsNone(self.run_walk(Kodi(used=True), now=True)["stopped"])

    def test_the_genre_menu_is_left_on_the_row_it_was_on(self):
        k = Kodi(); self.run_walk(k, ["genres"])
        self.assertEqual(k.pressed(), ["up", "down", "down", "up", "up"])

    def test_a_screensaver_is_woken_with_a_press_that_does_nothing(self):
        k = Kodi(screensaver=True, used=True); out = self.run_walk(k, ["row"])
        self.assertIsNone(out["stopped"]); self.assertEqual(k.pressed()[0], "noop"); self.assertNotIn("select", k.pressed())

    def test_a_tabs_name_is_made_fit_for_a_file_name(self):
        k = Kodi(tabs=("Movies", "TV Shows/Kids, 2")); out = self.run_walk(k, ["tabs"])
        self.assertEqual(out["shots"][2:], ["03-tab-tv-shows-kids-2.png", "04-tab-tv-shows-kids-2-row.png"]); self.assertIsNone(out["stopped"])

    def test_playback_that_starts_at_any_moment_ends_the_walk_within_one_step(self):
        clean = Kodi(); self.run_walk(clean, WALKS[0])
        for at in range(1, clean.calls):
            k = Kodi(plays_at=at); out = self.run_walk(k, WALKS[0])
            if "not started" in out["stopped"]: self.assertEqual((k.presses(), k.did()), ([], [])); continue
            self.assertIn("started to play", out["stopped"], at); self.assertIn(("Player.Stop", {"playerid": 1}), k.sent)
            after = [x for x in k.sent[k.began:] if x[0] == "builtin" and x[1] not in WAY_OUT or x[0] == "Input.ExecuteAction" and x[1]["action"] != "back"]
            self.assertLessEqual(len(after), 1, (at, after)); self.assertEqual(k.at, walk.HOME)
            # Select under a playing film: only when it began at that very call, after the look right before it
            self.assertFalse([x for x in k.sent[k.began + 1:] if x[0] == "Input.ExecuteAction" and x[1]["action"] == "select"], at)

    def test_music_and_pictures_are_stopped_too(self):
        k = Kodi(plays_at=9); k.players = [{"playerid": 0}, {"playerid": 2}]; out = self.run_walk(k, ["row"])
        self.assertIn("started to play", out["stopped"]); self.assertEqual([p["playerid"] for m, p in k.sent if m == "Player.Stop"][:2], [0, 2])

    def test_playback_in_place_of_a_window_is_stopped_at_once(self):
        k = Kodi(plays_for="open_settings"); out = self.run_walk(k, ["settings", "title"])
        self.assertEqual(out["stopped"], walk.PLAYED); self.assertIn(("Player.Stop", {"playerid": 1}), k.sent)
        looks = [x for x in k.sent[k.began:k.sent.index(("Player.Stop", {"playerid": 1}))] if x[0] == "XBMC.GetInfoLabels"]
        self.assertLessEqual(len(looks), 1); self.assertNotIn("select", k.pressed())      # not after 90 s of waiting for the window

    def test_playback_on_the_way_out_is_stopped_and_said_beside_the_first_reason(self):
        k = Kodi(opens=False, late=("open_settings", 24, "Settings.xml"))
        def late_film(command, real=k.builtin):
            real(command)
            if command == "Dialog.Close(all,true)": k.is_playing = True
        k.builtin = late_film; k.at = walk.HOME
        out = self.run_walk(k, ["settings"])
        self.assertRegex(out["stopped"], "^asked for settings_manager.xml.*; and something started to play"); self.assertFalse(k.is_playing)

    def test_a_film_that_starts_again_after_each_stop_is_stopped_each_time(self):
        # an add-on can start again after a stop: three more, 20 s apart, all after the first watch would have ended
        k = Kodi(plays_for="open_settings"); stops, real = [], k.answer
        def again(method, params):
            if method == "Player.Stop":
                stops.append(walk.time.time())
                if len(stops) < 4: k.restart = walk.time.time() + 20
            return real(method, params)
        k.answer, k.restart = again, None
        real_ask = k.ask
        def ask(method, params):
            if k.restart and walk.time.time() >= k.restart: k.is_playing, k.restart = True, None
            return real_ask(method, params)
        k.ask = ask
        out = self.run_walk(k, ["settings"])
        self.assertEqual(out["stopped"], walk.PLAYED); self.assertEqual(len(stops), 4); self.assertFalse(k.is_playing)
        self.assertEqual(k.at, walk.HOME)

    def test_a_press_that_opens_nothing_skips_the_scene_and_the_next_one_runs(self):
        k = Kodi(opens=False); out = self.run_walk(k, ["genres", "options", "row"])
        self.assertEqual(list(out["skipped"]), ["genres", "options"]); self.assertIsNone(out["stopped"]); self.assertIn("03-row-names.png", out["shots"])

    def test_a_window_that_was_asked_for_and_did_not_come_ends_the_walk(self):
        for scene in ("settings", "dialog", "seasons"):
            k = Kodi(opens=False); out = self.run_walk(k, [scene, "title"])
            self.assertIn("asked for", out["stopped"]); self.assertNotIn("select", k.pressed()); self.assertEqual(out["shots"], [])

    def test_another_window_in_its_place_ends_the_walk_too(self):
        k = Kodi(opens=False, late=("trakt_manager_choice", 2, "DialogBusy.xml")); out = self.run_walk(k, ["dialog", "title"])
        self.assertIn("asked for select.xml, Kodi shows DialogBusy.xml", out["stopped"]); self.assertEqual((out["shots"], k.presses()), ([], []))

    def test_a_window_that_comes_late_is_closed_on_the_way_out(self):
        for looks in range(23, 36):         # after the wait for it is over: during the way home, or in the watch after it
            k = Kodi(opens=False, late=("trakt_manager_choice", looks, walk.CHOICE)); out = self.run_walk(k, ["dialog", "title"])
            self.assertIn("asked for select.xml", out["stopped"]); self.assertEqual((k.at, k.coming, k.presses()), (walk.HOME, None, []), looks)

    def test_a_folder_that_stays_busy_ends_the_walk_and_is_still_left(self):
        k = Kodi(busy_folder=True); out = self.run_walk(k, ["seasons", "title", "row"])
        self.assertEqual(list(out["skipped"]), ["seasons"]); self.assertIn("could not get back to Home: Kodi stayed busy", out["stopped"])
        self.assertEqual((k.at, k.pressed()), (walk.HOME, ["back"])); self.assertEqual(out["shots"], [])

    def test_a_kodi_that_will_not_go_home_ends_the_walk(self):
        k = Kodi(stuck=True); out = self.run_walk(k, ["title", "row"])        # the title page opens and will not close
        self.assertIn("could not get back to Home; Kodi shows extras.xml", out["stopped"]); self.assertEqual(k.pressed().count("back"), 10)
        self.assertEqual([s[3:] for s in out["shots"]], ["title.png", "title-buttons.png", "title-down1.png", "title-down2.png", "title-down3.png"])

    def test_after_the_time_limit_it_still_goes_home(self):
        k = Kodi(limit_at="select"); out = self.run_walk(k, ["title", "row"])
        self.assertEqual(out["stopped"], "the time limit is over"); self.assertEqual(k.at, walk.HOME)
        self.assertEqual(k.pressed().count("select"), 1); self.assertNotIn("contextmenu", k.pressed())


class Wire(unittest.TestCase):
    """what goes to Kodi's two ports, and what is read back"""
    class Socket:
        def __init__(self, parts): self.parts, self.sent = list(parts), []
        def sendall(self, data): self.sent.append(json.loads(data))
        def recv(self, size): return self.parts.pop(0) if self.parts else b""
        def settimeout(self, seconds): pass

    def test_a_reply_is_found_among_notices_and_split_frames(self):
        notice = b'{"jsonrpc":"2.0","method":"Player.OnStop","params":{"data":null}}'
        reply = '{"id":1,"jsonrpc":"2.0","result":{"n":"Am\u00e9lie \u2713"}}'.encode().decode("unicode_escape").encode("utf-8")
        k = walk.Kodi(limit=60); k.sock = self.Socket([notice + b'{"id":0,"result":"stale"}' + reply[:30], reply[30:41], reply[41:]])
        self.assertEqual(k.rpc("XBMC.GetInfoLabels", labels=["n"]), {"n": "Am\u00e9lie \u2713".encode().decode("unicode_escape")})
        self.assertEqual(k.sock.sent, [{"jsonrpc": "2.0", "id": 1, "method": "XBMC.GetInfoLabels", "params": {"labels": ["n"]}}])
        k.sock = self.Socket([b'{"id":2,"jsonrpc":"2.0","error":{"code":-32601,"message":"Method not found."}}'])
        with self.assertRaisesRegex(walk.Stop, "Kodi answered Player.Nope with .*Method not found"): k.rpc("Player.Nope")
        k.sock = self.Socket([])
        with self.assertRaisesRegex(walk.Stop, "closed the connection"): k.rpc("JSONRPC.Ping")

    def test_a_built_in_goes_out_as_one_event_server_action(self):
        with mock.patch.object(walk.socket, "socket") as made:
            walk.Kodi(limit=60).builtin("SetFocus(300)")
        packet, to = made.return_value.__enter__.return_value.sendto.call_args.args
        self.assertEqual(to, ("127.0.0.1", 9777)); self.assertEqual((packet[:4], len(packet)), (b"XBMC", 32 + 15))
        self.assertEqual(struct.unpack(">BBHLLH", packet[4:18]), (2, 0, 0x0A, 1, 1, 15)); self.assertEqual(packet[32:], b"\x01SetFocus(300)\x00")


class OnThePc(unittest.TestCase):
    def test_a_pictures_name_is_matched_without_its_number(self):
        self.assertEqual(kodi_walk.bare("07-title-down1.png"), "title-down1.png")

    def test_it_says_which_screens_changed_and_makes_a_sheet_of_each(self):
        try: from PIL import Image
        except ImportError: self.skipTest("Pillow is not here")
        with tempfile.TemporaryDirectory() as tmp:
            old, new = pathlib.Path(tmp, "old"), pathlib.Path(tmp, "new"); old.mkdir(); new.mkdir()
            def picture(path, box=None):
                im = Image.new("RGB", (192, 108), (17, 19, 18))
                if box: im.paste((243, 241, 234), box)
                im.save(path)
            picture(old / "01-row.png"); picture(new / "01-row.png", (180, 100, 190, 104))         # the clock: 0.2%
            picture(old / "02-title.png"); picture(new / "03-title.png", (10, 10, 100, 40))       # a new headline: 13%
            picture(old / "03-gone.png"); picture(new / "02-settings.png")
            lines = kodi_walk.compare(old, new, ["01-row.png", "02-settings.png", "03-title.png"])
            self.assertEqual(lines[0], "1 of 2 screens changed since %s, each with a sheet-<name>.jpg (earlier | now):" % old)
            self.assertEqual(lines[1:], [" 13.0%  title", "no earlier picture of: settings"])
            self.assertEqual(sorted(p.name for p in new.glob("sheet-*")), ["sheet-title.jpg"])
            with Image.open(new / "sheet-title.jpg") as both: self.assertEqual(both.size, (192 * 2 + 20, 108))

    def test_the_help_names_every_scene(self):
        named = kodi_walk.__doc__.split("Scenes:")[1].split('Use "deck"')[0]
        self.assertEqual({w.strip("(),.") for w in named.split()} & set(ALL), set(ALL)); self.assertLessEqual(set(walk.DEFAULT), set(ALL))

    def run_main(self, answer, fetch=0, **how):
        """main() with ssh and scp replaced; (what it printed, how it ended, the commands run)"""
        def run(command, **more):
            if command[-1] == "python3 -": return mock.Mock(returncode=0, stdout=answer)
            if fetch: raise subprocess.CalledProcessError(fetch, command)
            return mock.Mock(returncode=0)
        said, ended = io.StringIO(), None
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(kodi_walk, "ROOT", pathlib.Path(tmp)), mock.patch.object(kodi_walk.subprocess, "run", side_effect=run) as ran:
            pathlib.Path(tmp, "tools").mkdir(); pathlib.Path(tmp, "tools/walk_on_device.py").write_text("DEVICE = 1\n")
            with mock.patch("sys.stdout", said):
                try: kodi_walk.main("tv", **how)
                except SystemExit as e: ended = e.code
        return said.getvalue(), ended, [c.args[0] for c in ran.call_args_list], [c.kwargs for c in ran.call_args_list]

    def test_the_device_gets_the_script_with_its_data_in_front(self):
        answer = b'Last login: today\n{"shots": [], "skipped": {}, "stopped": "not started: something is playing", "folder": "/x"}\n'
        said, ended, commands, more = self.run_main(answer, scenes="row,title", now=True)
        self.assertEqual((said, ended, len(commands)), ("STOPPED: not started: something is playing\n", 1, 1))
        sent = more[0]["input"].decode("utf-8"); space = {}
        exec(sent, space)
        self.assertEqual((space["DATA"]["scenes"], space["DATA"]["now"], space["DEVICE"]), (["row", "title"], True, 1))

    def test_the_pictures_are_fetched_and_their_folder_on_the_device_removed(self):
        answer = json.dumps({"shots": ["01-row.png"], "skipped": {"title": "not a film"}, "stopped": None, "folder": "/kodi/temp/walk-1"}).encode()
        said, ended, commands, _ = self.run_main(answer)
        self.assertIsNone(ended); self.assertRegex(said, r"^skipped title: not a film\n1 pictures in .*walk-\d{8}-\d{6}\n$")
        self.assertEqual((commands[1][0], commands[1][-2]), ("scp", "tv:/kodi/temp/walk-1/*.png")); self.assertEqual(commands[2][-1], "rm -r '/kodi/temp/walk-1'")

    def test_what_went_wrong_is_said_before_a_fetch_that_fails(self):
        answer = json.dumps({"shots": ["01-row.png"], "skipped": {}, "stopped": "something started to play: it was stopped, and the walk ends",
                             "folder": "/kodi/temp/walk-1"}).encode()
        said, ended, _, _ = self.run_main(answer, fetch=1)
        self.assertEqual(said, "STOPPED: something started to play: it was stopped, and the walk ends\n")
        self.assertEqual(ended, "The pictures could not be fetched: they are still on tv in /kodi/temp/walk-1")

    def test_no_result_and_no_earlier_pictures_end_it_plainly(self):
        self.assertEqual(self.run_main(b"")[1], "The walk on tv gave no result (exit code 0).")
        with tempfile.TemporaryDirectory() as empty:
            said, ended, commands, _ = self.run_main(b"{}", against=empty)
        self.assertEqual((ended, commands), ("No pictures of an earlier walk in " + empty, []))         # before anything is pressed


if __name__ == "__main__":
    unittest.main()
