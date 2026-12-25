"""What keeps the patch scripts from spoiling a file: one at a time, no cut-short file saved as the original, and a line
when the skin no longer has the place a patch goes. The tests that need a lock run where flock is (Linux, the TV)."""
import apart        # first: the settings of this machine stay out of it
import pathlib
import re
import shutil
import subprocess
import sys
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import health_check
import on_device
import test_tv_scripts
from test_tv_scripts import BASH, PATCHES, SKIN, START, Box

LOCKING = [*(ROOT / n for n in PATCHES), ROOT / "night/kodi-night.sh", *ROOT.glob("deck/kodi-deck-skin/*.sh")]


def tearDownModule():
    test_tv_scripts.tearDownModule()


@unittest.skipUnless(BASH, "bash not found")
class Case(unittest.TestCase):
    def box(self):
        box = Box("fixtures"); self.addCleanup(box.close)
        (box.tmp / "tmp").mkdir(); box.env["TMPDIR"] = (box.tmp / "tmp").as_posix()      # where a script notes that it waited
        return box

    def shim(self, box, name, body):
        p = box.tmp / "shim" / name
        p.write_bytes(("#!/bin/sh\n" + body + "\n").encode()); p.chmod(0o755)

    def files(self, box):
        """the add-ons and the settings, without the folder's own name in them"""
        return {n: data.replace(box.tmp.as_posix().encode(), b"BOX") for n, data in box.files().items() if n.startswith("kodi/")}

    def same(self, expected, got):
        self.assertEqual(sorted(expected), sorted(got))
        self.assertEqual([n for n in expected if expected[n] != got[n]], [])


class NotBeforeAGame(Case):
    def test_a_game_waits_for_none_of_them(self):
        """Batocera runs every script before each game too, one after the other: together they took 0.9 s"""
        import time
        for script in (*PATCHES, "night/zz-kodi-night.sh", "aa-kodi-settings-guard.sh"):
            for event in ("gameStart", "gameStop"):
                with self.subTest(script=script, event=event):
                    box = self.box()
                    self.shim(box, "python", "echo ran >> %s/ran" % box.env["KODI_DIR"].replace("\\", "/"))
                    self.shim(box, "python3", "echo ran >> %s/ran" % box.env["KODI_DIR"].replace("\\", "/"))
                    before = self.files(box)
                    r = subprocess.run([BASH, (ROOT / script).as_posix(), event, "snes", "libretro", "snes9x", "/x.sfc"], env=box.env, capture_output=True, text=True, timeout=30)
                    self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", "")); self.same(before, self.files(box))


@unittest.skipUnless(shutil.which("flock"), "flock not found")
class OneAtATime(Case):
    def start(self, box, *scripts, event="gameStart"):
        """the scripts one after the other, in the background"""
        line = " ; ".join('"%s" "%s" %s kodi' % (BASH, (ROOT / s).as_posix(), event) for s in scripts)
        return subprocess.Popen([BASH, "-c", line], env=box.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def slow(self, box):      # python takes a little longer, so two scripts are sure to meet
        self.shim(box, "python", 'sleep 0.2; exec "%s" "$@"' % sys.executable)

    def test_a_script_started_twice_at_once(self):
        for script in PATCHES:
            with self.subTest(script=script):
                one = self.box(); one.run(script)
                two = self.box(); self.slow(two)
                runs = [self.start(two, script), self.start(two, script, event="manual")]
                for r in runs: self.assertNotIn("nothing done", r.communicate(timeout=60)[0])
                self.same(self.files(one), self.files(two))

    def test_the_installers_steps_beside_a_start_of_kodi(self):
        one = self.box(); one.start()
        two = self.box(); self.slow(two)
        runs = [self.start(two, *START), self.start(two, *START, event="manual")]
        for r in runs: r.communicate(timeout=120)
        self.same(self.files(one), self.files(two))

    def hold(self, box):
        p = subprocess.Popen([BASH, "-c", 'exec 9<"$1"; flock 9; echo held; exec sleep 60', "-", str(box.addons)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close); self.addCleanup(p.wait); self.addCleanup(p.kill)
        self.assertEqual(p.stdout.readline(), "held\n")
        return p

    def test_a_busy_lock_changes_nothing_and_a_start_waits_once(self):
        box = self.box(); holder = self.hold(box); before = box.files()
        waits = box.tmp / "waits"
        self.shim(box, "timeout", 'echo "$1" >> "%s"; shift; exec "%s" 0.2 "$@"' % (waits, shutil.which("timeout")))
        box.night("apply")
        for r in box.start()[:6]: self.assertIn("another script is changing these files, nothing done", r.stdout)
        asked = waits.read_text().split(); waits.unlink(); (box.tmp / "tmp/forest-lock-busy").unlink()
        self.same(before, box.files())
        self.assertEqual((asked[0], set(asked[1:])), ("10", {"1"}))
        holder.kill(); holder.wait()      # a killed script leaves no lock
        self.assertNotIn("nothing done", box.run("kodi-tabs-games.sh").stdout)
        self.assertIn("forest-bloom-games v2", box.text(SKIN + "Includes_Hubs.xml"))

    def test_a_script_started_by_one_that_has_the_lock_does_not_wait(self):
        box = self.box(); began = time.monotonic()
        r = subprocess.run([BASH, "-c", 'exec 9<"$1"; flock 9; "$2" "$3" manual', "-", str(box.addons), BASH, str(ROOT / "kodi-tabs-games.sh")],
                           env=box.env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, "")); self.assertLess(time.monotonic() - began, 10)
        self.assertIn("forest-bloom-games v2", box.text(SKIN + "Includes_Hubs.xml"))

    def test_a_drive_that_knows_no_locks_is_patched_all_the_same(self):
        box = self.box(); self.shim(box, "flock", 'echo "flock: 9: No locks available" >&2; exit 1')
        box.run("kodi-tabs-games.sh")
        self.assertIn("forest-bloom-games v2", box.text(SKIN + "Includes_Hubs.xml"))


class LockText(unittest.TestCase):
    def test_every_patch_script_has_the_same_lock(self):
        copies = set()
        for path in LOCKING:
            text = path.read_text(encoding="utf-8")
            with self.subTest(script=path.name):
                copies.add(re.search(r"^lock\(\) \{\n.*?^\}\n", text, re.M | re.S).group())
                self.assertRegex(text, r'(?m)^(?:\[ ! -d "\$D" \] \|\| )?lock "[^"]+" \|\| exit 1$')
                shell = re.sub(r"<<'(\w+)'[^\n]*\n.*?^\1$", "", text, flags=re.S | re.M)
                for line in shell.splitlines():      # a program that goes on after the script would keep the lock
                    if re.search(r"[^&>]&\s*$", line) and not line.startswith("#"): self.assertIn("9<&-", line)
        self.assertEqual(len(copies), 1)


class Copies(unittest.TestCase):
    """each script brings its own copy of a few functions, so that none depends on another. The copies say the same"""
    SAME = {"whole": r"^whole\(\) \{.*\}$", "parses": r"^parses\(\) \{(?:.*\n)+?.*\"\$@\"; \}$",
            "save": r"^def save\(path, text, newline=None\).*\n(?:    .*\n)+", "keep": r"^def (?:keep|copy_whole)(\(src, dst\):  .*\n(?:    .*\n)+)"}

    def test_every_copy_is_the_same(self):
        for name, pattern in self.SAME.items():
            found = {path.name: re.findall(pattern, path.read_text(encoding="utf-8"), re.M) for path in ROOT.rglob("*.sh") if "upstream" not in path.parts}
            copies = [c.replace("python3 -c", "python -c").replace("    import os, shutil\n", "") for some in found.values() for c in some]; self.assertGreater(len(copies), 3, name)
            self.assertEqual(len(set(copies)), 1, "%s in %s" % (name, sorted(n for n, some in found.items() if some)))


class CutShort(Case):
    def test_a_file_that_was_cut_short_is_not_saved_as_the_original(self):
        for script, files in PATCHES.items():
            for rel, suffix, mark, _ in files:
                with self.subTest(script=script, file=rel):
                    box = self.box(); path = box.file(rel); saved = pathlib.Path(str(path) + suffix)
                    cut = path.read_bytes().rstrip()[:-3] if path.suffix == ".xml" else path.read_bytes() + b"\ndef cut(\n"
                    path.write_bytes(cut); saved.write_bytes(b"the good copy")
                    r = box.run(script)
                    self.assertEqual((path.read_bytes(), saved.read_bytes()), (cut, b"the good copy"))
                    if not rel.endswith("images.py"): self.assertRegex(r.stdout + r.stderr, re.escape(path.name) + r".* is not valid (XML|Python), left as it is")
                    if script in test_tv_scripts.ALL_OR_NOTHING:
                        for other, end, no, _ in files: self.assertNotIn(no, box.text(other))

    def test_forest_night_leaves_it_too(self):
        box = self.box(); path = box.file(SKIN + "Includes_OSD.xml")
        cut = path.read_bytes().rstrip()[:-3]; path.write_bytes(cut)
        self.assertIn("Includes_OSD.xml is not valid XML, left as it is", box.night("apply").stdout)
        self.assertEqual(path.read_bytes(), cut); self.assertFalse(pathlib.Path(str(path) + ".pre-night").exists())

    def test_a_whole_original_still_replaces_a_cut_file_with_an_older_patch(self):
        box = self.box(); script = "kodi-tabs-games.sh"; path = box.file(SKIN + "Includes_Hubs.xml")
        box.run(script); done = path.read_bytes()
        path.write_bytes(done.replace(b"forest-bloom-games v2", b"forest-bloom-games v1").rstrip()[:-3])
        box.run(script)
        self.assertEqual(path.read_bytes(), done)


class OneStep(Case):
    def test_a_kill_after_the_first_change_leaves_no_bar_half_yellow(self):
        whole = self.box(); whole.run("kodi-player-theme.sh")
        box = self.box()
        self.shim(box, "sed", '/usr/bin/sed "$@"; r=$?\ncase "$*" in -i*Includes_OSD.xml) kill -9 $PPID;; esac\nexit $r')
        box.run("kodi-player-theme.sh")
        self.assertNotIn("osd-back v9", box.text(SKIN + "DialogSeekBar.xml"))      # it was killed there
        (box.tmp / "shim/sed").unlink(); box.run("kodi-player-theme.sh")
        self.assertEqual(self.files(box)["kodi/addons/" + SKIN + "Includes_OSD.xml"], self.files(whole)["kodi/addons/" + SKIN + "Includes_OSD.xml"])


class Reported(Case):
    def test_a_missing_place_is_reported(self):
        for script, name, change, line in (
                ("forest-bloom-kodi.sh", "Includes_Images.xml", ("Image_Foreground", "Image_Front"), "home artwork variable not found (skin changed)"),
                ("kodi-player-theme.sh", "DialogSeekBar.xml", ("Animation_OSD_Seekbar_Slide", "Animation_OSD_Slide"), "the seek bar's slide not found (skin changed)"),
                ("kodi-polish.sh", "Includes_Widgets.xml", ("fallback/no-results-", "fallback/none-"), "the empty row's picture not found (skin changed)"),
                ("kodi-polish.sh", "Includes_Labels.xml", ("ListItem.Season,,x", "ListItem.Season,, x"), "the episode numbers in lists not found (skin changed)")):
            with self.subTest(line=line):
                box = self.box()
                if name == "Includes_Labels.xml":
                    box.file(SKIN + name).write_text('<includes>\n<variable name="Label_Title"><value>$INFO[ListItem.Season,,x]$INFO[ListItem.Episode,,. ]</value></variable>\n</includes>\n',
                                                     encoding="utf-8")
                for _ in range(2): self.assertNotIn(line, box.run(script).stdout)      # patched, and run again
                box = self.box()
                if name == "Includes_Labels.xml":
                    box.file(SKIN + name).write_text('<includes>\n<variable name="Label_Title"><value>$INFO[ListItem.Season,,x]$INFO[ListItem.Episode,,. ]</value></variable>\n</includes>\n',
                                                     encoding="utf-8")
                box.edit(SKIN + name, *change)
                self.assertIn(line, box.run(script).stdout)

    def test_a_mark_must_be_in_every_file_of_its_patch(self):
        box = self.box(); box.start(); kodi = box.kodi.as_posix()
        marks = {m for s in PATCHES for m in health_check.marks((ROOT / s).read_text("utf-8"))} - {"forest-bloom-polish: numbers"}
        marks = on_device.marks_found(kodi, marks)      # the fixtures do not hold the place of every small one
        several = 0
        for mark in marks:
            files = [p for p in box.addons.rglob("*") if p.suffix in (".xml", ".py") and mark in p.read_text("utf-8", "replace")]
            if len(files) < 2: continue
            several += 1
            for p in files:
                with self.subTest(mark=mark, file=p.name):
                    was = p.read_bytes(); p.write_bytes(was.replace(mark.encode(), b"gone"))
                    self.assertNotIn(mark, on_device.marks_found(kodi, marks)); p.write_bytes(was)
        self.assertEqual(several, 6)

    def test_the_mobile_devices_tabs_too(self):
        box = self.box(); mark = "deck-tabs6 v1"
        for n in ("Includes_Categories.xml", "Includes_Hubs.xml"):
            self.assertEqual(on_device.marks_found(box.kodi.as_posix(), [mark]), set())
            box.file(SKIN + n).write_text("<includes><!-- %s --></includes>" % mark, encoding="utf-8")
        self.assertEqual(on_device.marks_found(box.kodi.as_posix(), [mark]), {mark})


class Volume(Case):
    def test_a_stuck_sound_system_does_not_hold_up_the_start(self):
        for line in (ROOT / "kodi-volume.sh").read_text(encoding="utf-8").splitlines():
            if "batocera-audio " in line: self.assertIn("timeout 5 batocera-audio ", line)
        box = self.box(); self.shim(box, "batocera-audio", "exec sleep 40"); began = time.monotonic()
        box.run("kodi-volume.sh", "gameStart", "kodi")
        self.assertLess(time.monotonic() - began, 30)

    def test_the_games_never_get_kodis_level(self):
        """a Kodi that was cut off leaves the sound at Kodi's level: that is not the menu's own"""
        box = self.box(); now = box.theme / "now"; save = box.theme / "es-volume"
        self.shim(box, "batocera-audio", 'case $1 in getSystemVolume) cat "$KODI_THEME/now";; setSystemVolume) echo $2 > "$KODI_THEME/now";; esac')
        self.shim(box, "batocera-settings-get", "echo 76"); script = box.tmp / "volume.sh"
        text = (ROOT / "kodi-volume.sh").read_text(encoding="utf-8")
        for name in ("SAVE", "KODI_ON"): text = re.sub(r"(?m)^%s=.*$" % name, '%s="$KODI_THEME/%s"' % (name, "es-volume" if name == "SAVE" else "on"), text)
        script.write_bytes(text.encode()); shutil.copyfile(ROOT / "tools/forest_settings.py", box.theme / "forest_settings.py")
        choose = lambda level: (box.theme / "forest.json").write_text('{"kodi": {"volume": %s}}' % level); choose(100)
        def run(*events):
            for e in events: subprocess.run([BASH, script.as_posix(), *(e.split() if " " in e else (e, "kodi"))], env=box.env, check=True)
            return now.read_text().strip()
        now.write_text("50\n"); self.assertEqual(run("gameStart"), "100"); self.assertEqual(run("gameStop"), "50")
        now.write_text("50\n"); self.assertEqual(run("gameStart", "gameStart", "gameStop"), "50")
        now.write_text("50\n"); self.assertEqual(run("gameStart", "gameStart snes"), "50")            # Kodi was cut off, then a game
        # restarted with Kodi open: the box comes up at Kodi's level
        now.write_text("50\n"); run("gameStart"); now.write_text("100\n"); self.assertEqual(run("gameStart", "gameStop"), "50")
        self.assertIn("\nKODI_ON=/userdata/", (ROOT / "kodi-volume.sh").read_text(encoding="utf-8"))
        now.write_text("60\n"); self.assertEqual(run("gameStart snes", "gameStop snes"), "60")        # no business of ours
        now.write_text("100\n"); self.assertEqual(run("gameStart", "gameStop"), "100")                # your own 100 stays
        save.unlink(); self.assertEqual(run("gameStop"), "76")
        # without a level of its own Kodi leaves the box's alone, and gives back the one from before that was chosen
        now.write_text("50\n")
        run("gameStart")
        choose('"keep"')
        self.assertEqual(run("gameStop"), "50")
        now.write_text("35\n")
        self.assertEqual(run("gameStart", "gameStop"), "35")
        choose(80)
        run("gameStart")
        self.assertEqual(now.read_text().strip(), "80")
        choose('"keep"')
        self.assertEqual(run("gameStart"), "35")
        choose('"$(reboot)"')
        self.assertEqual(run("gameStart", "gameStop"), "35")


if __name__ == "__main__":
    unittest.main()
