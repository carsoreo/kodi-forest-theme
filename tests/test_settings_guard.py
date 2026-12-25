"""tools/kodi_settings_guard.py and its start script: a settings file that a crash cut short is replaced by the last
whole copy before Kodi starts, and nothing else is ever swapped for an older copy."""
import apart        # first: the settings of this machine stay out of it
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import kodi_settings_guard as guard
import test_tv_scripts
from test_tv_scripts import BASH, Box

tearDownModule = test_tv_scripts.tearDownModule   # the add-ons template a Box is built from

GOOD = b'<settings version="2">\n    <setting id="lookandfeel.skin">skin.arctic.fuse.2</setting>\n</settings>\n'
FACTORY = GOOD.replace(b'">skin.arctic.fuse.2', b'" default="true">skin.estuary')
CUT = GOOD[:60]   # what a crash during Kodi's write leaves


class Guard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.kodi = pathlib.Path(tmp.name); self.user = self.kodi / "userdata"; self.store = self.user / "last-good"
        self.gui = self.user / "guisettings.xml"; self.skin = self.user / "addon_data/skin.arctic.fuse.2/settings.xml"
        self.skin.parent.mkdir(parents=True)
        self.gui.write_bytes(GOOD); self.skin.write_bytes(b"<settings><setting id='a'>1</setting></settings>")

    def run_guard(self, **k):
        return guard.guard(str(self.kodi), **k)

    def test_whole_files_are_copied_and_nothing_is_reported(self):
        self.user.joinpath("favourites.xml").write_bytes(b"<favourites />")
        self.assertEqual(self.run_guard(), [])
        self.assertEqual(sorted(p.relative_to(self.store).as_posix() for p in self.store.rglob("*") if p.is_file()),
                         ["addon_data/skin.arctic.fuse.2/settings.xml", "checked", "favourites.xml", "guisettings.xml"])
        self.assertEqual(self.store.joinpath("guisettings.xml").read_bytes(), GOOD)

    def test_a_cut_or_empty_file_is_put_back_and_kept_aside(self):
        self.run_guard()
        for target in (self.gui, self.skin):
            for left in (CUT, b"", b"<settings><setting"):
                with self.subTest(file=target.name, left=left):
                    whole = target.read_bytes(); name = target.relative_to(self.user).as_posix()
                    target.write_bytes(left)
                    self.assertEqual(self.run_guard(), [(name, "was broken, put back from the copy")])
                    self.assertEqual(target.read_bytes(), whole)
                    self.assertEqual(self.store.joinpath(name + ".broken").read_bytes(), left)
        self.assertEqual(len(self.store.joinpath("restored.log").read_text("utf-8").splitlines()), 6)
        self.assertFalse(list(self.user.rglob("*.tmp")))

    def test_a_missing_file_stays_away_except_kodis_own_settings(self):
        self.run_guard()
        self.skin.unlink(); self.gui.unlink()
        self.assertEqual(self.run_guard(), [("guisettings.xml", "was broken, put back from the copy")])
        self.assertEqual(self.gui.read_bytes(), GOOD)
        self.assertFalse(self.skin.exists())

    def test_the_copy_follows_a_whole_file_only(self):
        self.run_guard()
        changed = GOOD.replace(b"</settings>", b'    <setting id="audiooutput.volumesteps">90</setting>\n</settings>')
        self.gui.write_bytes(changed); self.run_guard()
        self.assertEqual(self.store.joinpath("guisettings.xml").read_bytes(), changed)
        self.gui.write_bytes(CUT); self.run_guard()
        self.assertEqual((self.gui.read_bytes(), self.store.joinpath("guisettings.xml").read_bytes()), (changed, changed))

    def test_without_a_copy_a_broken_file_is_left_alone(self):
        self.gui.write_bytes(CUT)
        self.assertEqual(self.run_guard(), [])
        self.assertEqual(self.gui.read_bytes(), CUT)
        self.assertFalse(self.store.joinpath("guisettings.xml").exists())

    def test_a_file_kodi_can_read_is_never_swapped_for_an_older_copy(self):
        self.run_guard()
        odd = GOOD.replace(b"</settings>", b'    <setting id="x">a&#x1;b</setting>\n</settings>')    # Python's reader refuses it, Kodi's takes it
        self.gui.write_bytes(odd)
        self.assertEqual(self.run_guard(), [])
        self.assertEqual((self.gui.read_bytes(), self.store.joinpath("guisettings.xml").read_bytes()), (odd, odd))

    def test_factory_settings_do_not_replace_the_copy_and_restore_brings_it_back(self):
        self.run_guard()
        self.gui.write_bytes(FACTORY)       # Kodi started once without the guard and wrote its own
        said = self.run_guard()
        self.assertEqual([n for n, _ in said], ["guisettings.xml"]); self.assertIn("factory settings", said[0][1])
        self.assertEqual((self.gui.read_bytes(), self.store.joinpath("guisettings.xml").read_bytes()), (FACTORY, GOOD))
        self.assertEqual(self.run_guard(restore=True), [("guisettings.xml", "put back from the copy")])
        self.assertEqual(self.gui.read_bytes(), GOOD)
        self.assertEqual(self.store.joinpath("guisettings.xml.replaced").read_bytes(), FACTORY)

    def test_a_blanked_out_block_counts_as_broken_and_a_comment_at_the_end_does_not(self):
        self.run_guard()
        self.gui.write_bytes(GOOD[:30] + b"\0" * 40 + GOOD[70:])     # what a power cut can leave: the tail is there
        self.assertEqual(self.run_guard(), [("guisettings.xml", "was broken, put back from the copy")])
        odd = GOOD.replace(b"skin.arctic.fuse.2", b"a & b") + b"<!-- edited by hand -->\n"
        self.gui.write_bytes(odd)
        self.assertEqual(self.run_guard(), []); self.assertEqual(self.gui.read_bytes(), odd)

    def test_a_copy_that_cannot_be_written_leaves_the_broken_file_where_it_is(self):
        self.run_guard(); self.skin.write_bytes(b"<settings><sett")
        real = guard.shutil.copy2
        with mock.patch.object(guard.shutil, "copy2", lambda src, dst: (_ for _ in ()).throw(OSError("disk full")) if ".guard" in dst else real(src, dst)):
            said = self.run_guard()
        self.assertEqual(said, [("addon_data/skin.arctic.fuse.2/settings.xml", "could not be checked: disk full")])
        self.assertEqual(self.skin.read_bytes(), b"<settings><sett")      # still there, so the next pass repairs it
        self.assertEqual([n for n, _ in self.run_guard()], ["addon_data/skin.arctic.fuse.2/settings.xml"])
        self.assertIn(b"</settings>", self.skin.read_bytes())

    def test_a_pass_that_was_killed_between_its_two_moves_is_finished_by_the_next(self):
        self.run_guard()
        left = self.skin.with_name("settings.xml.guard"); whole = self.skin.read_bytes()
        self.skin.rename(left)                                  # the file is away and the copy stands beside it
        self.assertEqual(self.run_guard(), []); self.assertEqual(self.skin.read_bytes(), whole); self.assertFalse(left.exists())
        left.write_bytes(CUT)                                   # a leftover beside a file that is there: only removed
        self.run_guard(); self.assertEqual(self.skin.read_bytes(), whole); self.assertFalse(left.exists())
        left.write_bytes(CUT); self.skin.unlink()               # a broken leftover is never moved into place
        self.run_guard(); self.assertFalse(self.skin.exists()); self.assertFalse(left.exists())

    def test_each_pass_notes_when_it_ran(self):
        self.run_guard()
        self.assertRegex((self.store / "checked").read_text(), r"^20\d\d-\d\d-\d\d \d\d:\d\d:\d\d\n$")

    def test_one_odd_file_does_not_stop_the_repair_of_the_others(self):
        self.run_guard()
        odd = self.user / "addon_data/a.first/settings.xml"; odd.parent.mkdir()
        odd.write_bytes(b'<?xml version="1.0" encoding="no-such-encoding"?><settings></settings>')
        self.gui.write_bytes(CUT)
        self.assertEqual(self.run_guard(), [("guisettings.xml", "was broken, put back from the copy")])
        self.assertEqual(self.gui.read_bytes(), GOOD)

    def test_a_copy_of_each_day_is_kept_for_a_week(self):
        def write(day, text):       # Kodi writes the file on that day; the copy carries the file's date
            stamp = time.mktime((2026, 12, day, 12, 0, 0, 0, 0, -1))
            self.gui.write_bytes(GOOD.replace(b"</settings>", b"<!-- %s --></settings>" % text)); os.utime(self.gui, (stamp, stamp))
            self.run_guard()
        for day in range(1, 11):
            for change in (b"a", b"b"): write(day, b"%d%s" % (day, change))
        days = sorted(p.name for p in self.store.glob("guisettings.xml.2*"))
        self.assertEqual(days, ["guisettings.xml.2026-12-%02d" % d for d in range(4, 11)])
        self.assertIn(b"<!-- 10a -->", self.store.joinpath("guisettings.xml.2026-12-10").read_bytes())    # one of that day, and it is not the live copy
        self.assertIn(b"<!-- 10b -->", self.store.joinpath("guisettings.xml").read_bytes())

    def test_the_copy_of_a_removed_add_on_goes_too(self):
        self.run_guard()
        self.skin.unlink(); self.skin.parent.rmdir(); self.run_guard()
        self.assertFalse((self.store / "addon_data/skin.arctic.fuse.2").exists())

    @unittest.skipIf(os.name == "nt", "no file modes on Windows")
    def test_copies_are_no_more_readable_than_the_files(self):
        os.chmod(self.skin, 0o600); self.run_guard()
        self.assertEqual(os.stat(self.store / "addon_data/skin.arctic.fuse.2/settings.xml").st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.store).st_mode & 0o077, 0)

    def test_factory_settings_are_copied_when_they_are_all_there_ever_was(self):
        self.gui.write_bytes(FACTORY)
        self.assertEqual(self.run_guard(), [])
        self.assertEqual(self.store.joinpath("guisettings.xml").read_bytes(), FACTORY)


@unittest.skipUnless(BASH, "bash not found")
class StartScript(unittest.TestCase):
    def setUp(self):
        self.box = Box("fixtures"); self.addCleanup(self.box.close)
        self.box.theme.joinpath("kodi_settings_guard.py").write_bytes((ROOT / "tools/kodi_settings_guard.py").read_bytes())
        self.copy = self.box.gui.parent / "last-good/guisettings.xml"

    def run_script(self, *args):
        r = self.box.run("aa-kodi-settings-guard.sh", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def test_a_start_copies_then_repairs(self):
        whole = self.box.gui.read_bytes()
        self.assertEqual(self.run_script(), "")
        self.assertEqual(self.copy.read_bytes(), whole)
        self.box.gui.write_bytes(whole[:40])
        self.assertIn("guisettings.xml was broken, put back from the copy", self.run_script("manual"))
        self.assertEqual(self.box.gui.read_bytes(), whole)

    def test_closing_kodi_brings_the_copies_up_to_date(self):
        self.run_script()
        changed = self.box.gui.read_bytes().replace(b"</settings>", b'    <setting id="general.addonupdates">2</setting>\n</settings>')
        self.box.gui.write_bytes(changed)
        self.run_script("gameStop", "kodi")
        self.assertEqual(self.copy.read_bytes(), changed)

    def test_nothing_happens_under_a_running_kodi(self):
        (self.box.tmp / "shim/pgrep").write_bytes(b"#!/bin/sh\nexit 0\n")
        self.run_script()
        self.assertFalse(self.copy.exists())

    def test_other_events_and_a_missing_guard_do_nothing(self):
        self.run_script("screensaverStart")
        self.assertFalse(self.copy.exists())
        self.box.theme.joinpath("kodi_settings_guard.py").unlink()
        self.assertEqual(self.run_script(), "")
        self.assertFalse(self.copy.exists())


if __name__ == "__main__":
    unittest.main()
