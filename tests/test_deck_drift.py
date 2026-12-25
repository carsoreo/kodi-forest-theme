"""The Steam Deck runs copies of the TV's scripts. A fix made to one side only is a bug on the other device, so the
copies must equal the TV originals after the substitutions listed here, and nothing else may differ.
Also: the skin and menu snapshots kept beside the Deck scripts must at least be readable.
After changing a TV script, `python tests/test_deck_drift.py --write` rewrites the three Deck copies from it."""
import apart        # first: the settings of this machine stay out of it
import difflib, json, re, shutil, sys, unittest
import xml.etree.ElementTree as E
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIN = ROOT / "deck" / "kodi-deck-skin"
DECK_DATA = "$HOME/.var/app/tv.kodi.Kodi/data"
# TV text -> Deck text, in this order
SUBSTITUTIONS = (("/userdata/system/kodi-theme", "${KODI_DIR:-" + DECK_DATA + "}/kodi-theme"),      # the theme folder sits inside Kodi's data on the Deck
                 ("/userdata/system/.kodi", DECK_DATA))                                               # Batocera's Kodi folder -> the Flatpak's
PYTHON = (re.compile(r"\bpython (?=-)"), "python3 ")                                                 # SteamOS has no "python" command
# intentional Deck-only differences, per script: (TV line, Deck line)
# the Deck's larger text: row names reach further, so the now-playing label is shorter
ALLOWED = {"kodi-polish.sh": (("NOW_W=400", "NOW_W=280"), ("PLOT_W=900", "PLOT_W=720"),)}


def as_deck(text, name):
    for old, new in SUBSTITUTIONS: text = text.replace(old, new)
    text = PYTHON[0].sub(PYTHON[1], text)
    for old, new in ALLOWED.get(name, ()):
        assert text.count(old + "\n") == 1, "%s: the allowed difference %r is not in the TV script once" % (name, old)
        text = text.replace(old + "\n", new + "\n")
    return text


class Drift(unittest.TestCase):
    def same(self, expected, deck_path, hint):
        actual = deck_path.read_text(encoding="utf-8")
        if expected != actual:
            diff = "".join(difflib.unified_diff(expected.splitlines(True), actual.splitlines(True), "TV script as it should read on the Deck",
                                                str(deck_path.relative_to(ROOT)), n=0))
            self.fail("%s\n%s" % (hint, diff))

    def test_night_script_is_the_same_file(self):
        self.same((ROOT / "night" / "kodi-night.sh").read_text(encoding="utf-8"), SKIN / "kodi-night.sh",
                  "night/kodi-night.sh and its Deck copy differ: copy the newer one over the other")

    def test_polish_and_player_scripts_match_the_tv_ones(self):
        for name in ("kodi-polish.sh", "kodi-player-theme.sh"):
            with self.subTest(script=name):
                self.same(as_deck((ROOT / name).read_text(encoding="utf-8"), name), SKIN / ("deck-" + name),
                          "%s and deck/kodi-deck-skin/deck-%s differ beyond the substitutions in this test: port the change to the other one" % (name, name))


class Snapshots(unittest.TestCase):
    def test_skin_snapshots_are_well_formed(self):
        # the three hand-edited skin files tabs-six starts from (reference copies; no script installs them)
        for name in ("Includes_Background.xml", "Includes_Categories.xml", "Includes_Hubs.xml"):
            with self.subTest(file=name):
                self.assertEqual(E.parse(SKIN / name).getroot().tag, "includes")
                self.assertNotIn("deck-tabs6", (SKIN / name).read_text(encoding="utf-8"), "this snapshot is the file before deck-kodi-tabs-six.sh")

    def test_menu_snapshots_are_json(self):
        for path in SKIN.glob("*.json"):
            with self.subTest(file=path.name): self.assertIsInstance(json.loads(path.read_text(encoding="utf-8")), list)


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        shutil.copyfile(ROOT / "night" / "kodi-night.sh", SKIN / "kodi-night.sh")
        for name in ("kodi-polish.sh", "kodi-player-theme.sh"):
            (SKIN / ("deck-" + name)).write_text(as_deck((ROOT / name).read_text(encoding="utf-8"), name), encoding="utf-8", newline="\n")
        sys.exit("Deck copies rewritten")
    unittest.main()
