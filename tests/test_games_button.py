"""The Games button of the TV (script.forest.games): Kodi closes whatever happens to the cover, and the cover goes when the
games menu is there, or after a time limit. How it looks was filmed on the TV; PyQt5 is not needed here."""
import apart        # first: the settings of this machine stay out of it
import importlib.util, os, pathlib, subprocess, sys, tempfile, time, types, unittest
import xml.etree.ElementTree as ET
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
ADDON = ROOT / "script.forest.games"


def load(name, file, **modules):
    spec = importlib.util.spec_from_file_location(name, ADDON / file); module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, modules), mock.patch.object(sys, "dont_write_bytecode", True): spec.loader.exec_module(module)
    return module


cover = load("forest_games_cover", "cover.py")


class Calm(unittest.TestCase):
    def test_with_less_motion_it_neither_waits_nor_slides(self):
        with tempfile.TemporaryDirectory() as theme:
            for text, want in ((None, False), ('{"motion": "less"}', True), ("{", False)):
                if text is not None: pathlib.Path(theme, "forest.json").write_text(text)
                with mock.patch.dict(sys.modules), mock.patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]): self.assertIs(cover.calm(theme), want, text)


class Button(unittest.TestCase):
    """default.py with a stand-in Kodi"""

    def setUp(self):
        self.did, self.logged, self.home = [], [], {}; home = self.home
        class Home:
            def __init__(self, window_id): assert window_id == 10000
            def getProperty(self, key): return home.get(key, "")
            def setProperty(self, key, value): home[key] = value
        xbmc = types.SimpleNamespace(executebuiltin=self.did.append, log=lambda text, level=0: self.logged.append(text), LOGWARNING=2)
        self.button = load("forest_games_button", "default.py", xbmc=xbmc, xbmcgui=types.SimpleNamespace(Window=Home))

    def test_the_cover_comes_before_kodi_closes(self):
        with mock.patch.object(self.button, "cover", lambda: self.did.append("cover")): self.button.main()
        self.assertEqual(self.did, ["cover", "Quit"])

    def test_kodi_closes_without_the_cover_too(self):
        with mock.patch.object(self.button, "cover", side_effect=OSError("no python3 found")): self.button.main()
        self.assertEqual(self.did, ["Quit"]); self.assertIn("no python3 found", self.logged[0])

    def test_a_second_press_does_nothing_until_kodi_should_long_be_closed(self):
        with mock.patch.object(self.button, "cover"):
            self.button.main(); self.button.main(); self.assertEqual(self.did, ["Quit"])
            self.home["forest.games.pressed"] = "%f" % (time.time() - 16); self.button.main(); self.assertEqual(self.did, ["Quit"] * 2)

    def test_the_cover_is_a_process_of_its_own(self):
        for there, found, python in ((True, None, "/usr/bin/python3"), (False, "/opt/python3", "/opt/python3")):
            with mock.patch.object(self.button.os.path, "exists", return_value=there), mock.patch.object(self.button.shutil, "which", return_value=found), \
                 mock.patch.object(self.button.select, "select", return_value=([], [], [])), mock.patch.object(self.button.subprocess, "Popen") as popen: self.assertFalse(self.button.cover())
            (command,), how = popen.call_args
            self.assertEqual(command, [python, "-I", str(ADDON / "cover.py")]); self.assertTrue(how["start_new_session"] and how["close_fds"])
        with mock.patch.object(self.button.os.path, "exists", return_value=False), mock.patch.object(self.button.shutil, "which", return_value=None), self.assertRaises(OSError):
            self.button.cover()

    @unittest.skipIf(os.name == "nt", "select() on a pipe")
    def test_waits_for_the_cover_but_not_long(self):
        for code, up in (("print('up', flush=True); import time; time.sleep(5)", True), ("raise SystemExit(1)", False), ("import time; time.sleep(5)", False)):
            real = subprocess.Popen; started = []
            def popen(command, **how): started.append(real([sys.executable, "-c", code], **how)); return started[-1]
            before = time.time()
            with mock.patch.object(self.button.subprocess, "Popen", popen): self.assertIs(self.button.cover(wait=1), up)
            self.assertLess(time.time() - before, 2); started[0].kill(); started[0].wait(); started[0].stdout.close()


class When(unittest.TestCase):
    """when the cover goes; times in seconds since it lay over the screen"""

    def first(self, ask, states, step=0.05, until=40):
        now = 0.0
        while now < until:
            if ask(now, *states(now)): return now
            now += step
        return None

    def test_to_the_games_menu(self):
        # as measured on the TV: Kodi and its starter are gone after 9.3 s, the menu's window is there 0.1 s later
        self.assertAlmostEqual(self.first(cover.Wait(0).over, lambda t: (t < 9.3, t >= 9.4)), 9.4 + cover.SETTLE, delta=.11)

    def test_a_menu_that_shows_no_window_does_not_keep_it(self):
        self.assertAlmostEqual(self.first(cover.Wait(0).over, lambda t: (t < 9, False)), 9 + cover.LATE, delta=.11)

    def test_a_kodi_that_does_not_close_gets_its_screen_back(self):
        self.assertAlmostEqual(self.first(cover.Wait(0).over, lambda t: (True, True)), cover.STUCK, delta=.11)

    def test_a_short_gap_between_two_programs_is_not_the_end(self):
        self.assertGreater(self.first(cover.Wait(0).over, lambda t: (t < 3 or 3.1 < t < 6.5, True)), 6.5)

    def test_the_limits_are_in_order(self):
        self.assertLess(5 + cover.STUCK + cover.LATE, cover.LIMIT)

    def test_the_line_only_grows_and_never_claims_to_be_done(self):
        line = [cover.filled(t / 10) for t in range(300)]
        self.assertEqual(line[0], 0); self.assertEqual(line, sorted(line)); self.assertLess(line[-1], .96)

    def test_the_moves(self):
        self.assertEqual([cover.ease(x) for x in (-1, 0, 1, 2)], [0, 0, 1, 1]); self.assertGreater(cover.ease(.5), .8)
        self.assertEqual([cover.beat(h) for h in (60, 59.94, 120, 0, -1, 1000)], [16, 16, 8, 16, 16, 16])      # one picture per picture of the screen
        self.assertLessEqual(cover.FADE, .2); self.assertLessEqual(cover.SLIDE, .3)


class Processes(unittest.TestCase):
    def test_kodi_or_its_starter_in_the_process_list(self):
        for command, there in (([b"/usr/lib/kodi/kodi.bin", b"--standalone"], True), ([b"/usr/bin/python", b"/usr/bin/emulatorlauncher", b"-system", b"kodi"], True),
                               ([b"/usr/bin/emulationstation"], False), ([b"grep", b"-c", b"kodi.bin"], False), ([b"python3", b"/x/cover.py", b"kodi"], False), ([], False)):
            with tempfile.TemporaryDirectory() as proc:
                (pathlib.Path(proc) / "12").mkdir()
                (pathlib.Path(proc) / "12/cmdline").write_bytes(b"\0".join(command))
                (pathlib.Path(proc) / "13").mkdir()
                (pathlib.Path(proc) / "self").mkdir()
                self.assertIs(cover.busy(proc), there, command)


class Say(unittest.TestCase):
    def test_nobody_listens_any_more(self):
        read, write = os.pipe(); os.close(read)
        with open(write, "w") as pipe, mock.patch.object(cover.sys, "stdout", pipe):
            cover.say("up"); self.assertIsNone(cover.sys.stdout); cover.sys.stdout = pipe
            try: pipe.close()
            except OSError: pass


class Files(unittest.TestCase):
    def test_the_add_on_names_its_script_and_holds_nothing_else(self):
        root = ET.parse(ADDON / "addon.xml").getroot(); self.assertEqual(root.get("id"), "script.forest.games")
        self.assertEqual([e.get("library") for e in root.iter("extension") if e.get("library")], ["default.py"])
        self.assertEqual(sorted(p.name for p in ADDON.rglob("*") if p.is_file() and "__pycache__" not in p.parts), ["addon.xml", "cover.py", "default.py"])

    def test_without_pyqt5_it_ends_at_once_and_says_nothing(self):
        done = subprocess.run([sys.executable, "-I", "-c",
                              "import sys, runpy; sys.modules['PyQt5'] = None; sys.argv = ['cover.py']; runpy.run_path(%r, run_name='__main__')" % str(ADDON / "cover.py")],
                              capture_output=True, text=True, timeout=20)
        self.assertNotIn("up", done.stdout)


if __name__ == "__main__": unittest.main()
