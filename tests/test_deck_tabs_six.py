"""deck/kodi-deck-skin/deck-kodi-tabs-six.sh on a throw-away Kodi tree.

Always: trimmed fixtures in tests/fixtures/deck/1080i. When the gitignored copies of the real skin are there
(tests/upstream/deck = the Steam Deck's files, tests/upstream/tv = the TV's), the same checks run on those."""
import os, shutil, subprocess, sys, tempfile, unittest
import xml.etree.ElementTree as E
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "deck" / "kodi-deck-skin" / "deck-kodi-tabs-six.sh"
FIXTURES = ROOT / "tests" / "fixtures" / "deck" / "1080i"
DECK = ROOT / "tests" / "upstream" / "deck" / "skin.arctic.fuse.2" / "1080i"
TV = ROOT / "tests" / "upstream" / "tv" / "skin.arctic.fuse.2" / "1080i"
NAMES = ("Includes_Categories.xml", "Includes_Hubs.xml", "Includes_Background.xml")
MARK = b"deck-tabs6 v1"
ZOOM = b'effect="zoom" end="77" center="1648,60"'
WAIT = b" + !String.IsEqual(Container(3601).ListItem.Label,$LOCALIZE[31046])"
SKIN = "addons/skin.arctic.fuse.2/1080i"
SNAP = b'<animation effect="slide" end="0,165" time="0" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation><!-- deck-browse-desc-slide'
GLIDE = (b'<animation effect="slide" start="0" end="0,165" time="200" tween="cubic" easing="out" reversible="false" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>'
         b'<animation effect="slide" start="0,165" end="0" time="200" tween="cubic" easing="out" reversible="false" condition="!$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation><!-- deck-browse-desc-slide')


def find_bash():
    if os.name != "nt": return shutil.which("bash")
    for d in os.environ["PATH"].split(os.pathsep):       # not System32's bash.exe: that one is WSL and cannot see C:/ paths
        if "system32" not in d.lower() and os.path.isfile(os.path.join(d, "bash.exe")): return os.path.join(d, "bash.exe")


BASH = find_bash()


@unittest.skipUnless(BASH, "bash is needed to run the script")
class TabsSix(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="tabs-six-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.kodi = self.tmp / "kodi"
        self.skin = self.kodi / SKIN
        self.skin.mkdir(parents=True)
        # the script calls python3, which Windows does not have: a stand-in that runs this interpreter
        shim = self.tmp / "bin"
        shim.mkdir()
        (shim / "python3").write_text('#!/bin/sh\nexec "%s" "$@"\n' % Path(sys.executable).as_posix(), newline="\n")
        os.chmod(shim / "python3", 0o755)
        self.env = dict(os.environ, PATH=str(shim) + os.pathsep + os.environ["PATH"], KODI_DIR=self.kodi.as_posix(),
                        HOME=(self.tmp / "nobody").as_posix())

    def put(self, source, suffix=""):
        for n in NAMES: shutil.copyfile(Path(source) / (n + suffix), self.skin / n)
        return self.snapshot()

    def snapshot(self):
        return {p.name: p.read_bytes() for p in sorted(self.skin.iterdir())}

    def run_script(self, *args, env=None):
        r = subprocess.run([BASH, SCRIPT.as_posix(), *(args or ("manual",))], env=env or self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for p in self.skin.iterdir(): E.parse(p)          # whatever happened, every file is still valid XML
        return r.stdout + r.stderr

    def check_applied(self, before):
        out = self.run_script()
        self.assertIn("tabs-six: applied", out)
        after = self.snapshot()
        for n in NAMES:
            self.assertEqual(after[n + ".pre-six"], before[n], "backup of %s is not the file as it was" % n)
            self.assertNotEqual(after[n], before[n])
        self.assertIn(MARK, after[NAMES[0]])
        self.assertIn(MARK, after[NAMES[1]])
        self.assertEqual(after[NAMES[2]].count(ZOOM), 2)
        self.assertEqual(after[NAMES[0]].count(b'<param name="pos">'), 11 + before[NAMES[0]].count(b'<param name="pos">') - 7)   # 7 label slots became 11
        self.assertIn("already applied", self.run_script())
        self.assertEqual(self.snapshot(), after, "the second run changed something")
        return after

    # ---- trimmed fixtures: always run ----

    def test_applies_keeps_backups_and_second_run_is_a_no_op(self):
        after = self.check_applied(self.put(FIXTURES))
        self.assertIn(b'<param name="list_w">1200</param>', after[NAMES[1]])
        self.assertIn(b"<movement>$PARAM[list_move]</movement>", after[NAMES[0]])
        self.assertEqual(after[NAMES[2]].count(WAIT), 1)      # no "No Results" as the Browse title while its tiles load

    def test_crlf_files_stay_crlf(self):
        for n in NAMES: (self.skin / n).write_bytes((FIXTURES / n).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        after = self.check_applied(self.snapshot())
        for n in NAMES: self.assertNotIn(b"\n", after[n].replace(b"\r\n", b""), n)

    def test_does_nothing_without_the_manual_argument(self):
        before = self.put(FIXTURES)
        subprocess.run([BASH, SCRIPT.as_posix()], env=self.env, check=True)
        self.assertEqual(self.snapshot(), before)

    def test_default_folder_is_the_flatpak_one_under_home(self):
        home = self.tmp / "home"
        self.skin = home / ".var/app/tv.kodi.Kodi/data" / SKIN
        self.skin.mkdir(parents=True)
        before = self.put(FIXTURES)
        env = {k: v for k, v in self.env.items() if k != "KODI_DIR"}
        self.assertIn("tabs-six: applied", self.run_script(env=dict(env, HOME=home.as_posix())))
        self.assertNotEqual(self.snapshot()[NAMES[0]], before[NAMES[0]])

    def test_missing_anchor_changes_nothing_and_exits_0(self):
        for name, old in ((NAMES[0], b"<movement>3</movement>"), (NAMES[0], b'<param name="pos">3</param>'),
                          (NAMES[1], b'content="Categories_Selector" condition'), (NAMES[2], b"forest-bloom-art-card v5")):
            with self.subTest(file=name, anchor=old):
                self.put(FIXTURES)
                for p in self.skin.glob("*.pre-six"): p.unlink()
                data = (self.skin / name).read_bytes()
                self.assertIn(old, data)
                (self.skin / name).write_bytes(data.replace(old, b"skin-changed"))
                before = self.snapshot()
                self.assertIn("nothing changed", self.run_script())
                self.assertEqual(self.snapshot(), before, "a file was written or a backup made although the patch did not apply")

    def test_missing_skin_exits_0(self):
        self.assertIn("nothing changed", self.run_script())

    def test_older_marker_is_not_backed_up_over_the_original(self):
        self.check_applied(self.put(FIXTURES))
        p = self.skin / NAMES[0]
        p.write_bytes(p.read_bytes().replace(MARK, b"deck-tabs6 v0"))
        before = self.snapshot()
        self.assertIn("older version", self.run_script())
        self.assertEqual(self.snapshot(), before)

    def test_file_put_back_by_another_script_is_patched_again_alone(self):
        # kodi-night.sh revert moves its saved Includes_Hubs.xml back; if that copy predates this patch the row loses its six slots
        before = self.put(FIXTURES)
        after = self.check_applied(before)
        older = before[NAMES[1]].replace(b"</includes>", b"<!-- put back by another script -->\n</includes>")
        (self.skin / NAMES[1]).write_bytes(older)
        self.assertIn("applied (Includes_Hubs.xml)", self.run_script())
        again = self.snapshot()
        self.assertIn(MARK, again[NAMES[1]])
        self.assertEqual(again[NAMES[1] + ".pre-six"], older)
        for n in (NAMES[0], NAMES[2]):
            self.assertEqual(again[n], after[n])
            self.assertEqual(again[n + ".pre-six"], before[n], "the original backup of %s was overwritten" % n)

    def test_the_browse_words_glide_with_the_skin_title(self):
        # the hand-edited Deck files kept beside the script: the title and the description jumped 165 px at once
        self.check_applied(self.put(ROOT / "deck" / "kodi-deck-skin"))
        bg = self.snapshot()[NAMES[2]]
        self.assertNotIn(b'time="0" condition="$EXP[Exp_HomeMenu_HasFocus]"', bg)
        title = bg[bg.index(b"<!-- forest-bloom-browse-title"):]
        self.assertIn(GLIDE.split(b"<!--")[0], title[:title.index(b"</control>")])

    # ---- the real skin files, when present ----

    @unittest.skipUnless(DECK.is_dir(), "tests/upstream/deck is not there")
    def test_real_deck_inputs(self):
        self.check_applied(self.put(DECK, ".pre-six"))

    @unittest.skipUnless(DECK.is_dir(), "tests/upstream/deck is not there")
    def test_real_deck_as_deployed_only_gets_the_new_curve(self):
        # the Deck today: tabs-six with the first (ease-out) curve, then Forest night and hand edits on top
        before = self.put(DECK)
        self.assertRegex(self.run_script(), r"applied \(Includes_Background\.xml\)|already applied")   # the copy may be from before or after the upgrade
        after = self.snapshot()
        expected = before[NAMES[2]].replace(b'tween="cubic" easing="out" condition="Window.IsVisible(home)', b'tween="cubic" easing="inout" condition="Window.IsVisible(home)')
        if b"<top>185</top>" not in expected.split(b"deck-browse-desc-slide")[1][:200]:      # the Browse description moves 20 down, its slide 20 less
            expected = expected.replace(b'end="0,185" time="0" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation><!-- deck-browse-desc-slide',
                                        b'end="0,165" time="0" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation><!-- deck-browse-desc-slide')
            a, b = expected.split(b"deck-browse-desc-slide", 1)
            expected = a + b"deck-browse-desc-slide" + b.replace(b"<top>165</top>", b"<top>185</top>", 1)
        expected = expected.replace(SNAP, GLIDE)      # ...and it glides with the skin's title instead of jumping
        card = b"[Window.IsVisible(videos) + String.Contains(Container.Viewmode,Row)]] + Skin.HasSetting(ForestBloom)"      # hidden behind Kodi's info dialog
        if card + b" + !Window.IsVisible(movieinformation)" not in expected: expected = expected.replace(card, card + b" + !Window.IsVisible(movieinformation)")
        if WAIT not in expected and b"<label>$INFO[Container(3601).ListItem.Label]</label>" in expected:      # an older copy has no Browse title
            a, b = expected.split(b"<label>$INFO[Container(3601).ListItem.Label]</label>", 1)
            expected = a + b"<label>$INFO[Container(3601).ListItem.Label]</label>" + b.replace(b"</visible>", WAIT + b"</visible>", 1)
        self.assertEqual(after[NAMES[2]], expected)
        for n in set(before) - {NAMES[2]}:
            self.assertEqual(after[n], before[n], n + " changed (the backups too must stay as they were)")
        self.assertIn("already applied", self.run_script())
        self.assertEqual(self.snapshot(), after)

    @unittest.skipUnless(DECK.is_dir(), "tests/upstream/deck is not there")
    def test_real_deck_without_the_hand_made_touch_edits(self):
        # *.pre-deck: Categories and Hubs as the skin ships them, Background after the Forest bloom script
        self.check_applied(self.put(DECK, ".pre-deck"))

    @unittest.skipUnless(TV.is_dir(), "tests/upstream/tv is not there")
    def test_real_skin_before_forest_bloom_is_left_alone(self):
        # run order: the Forest bloom script first, its artwork card is an anchor
        for n, suffix in zip(NAMES, (".pre-tabs5", ".pre-tabs5", ".orig")): shutil.copyfile(TV / (n + suffix), self.skin / n)
        before = self.snapshot()
        self.assertIn("card not found", self.run_script())
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
