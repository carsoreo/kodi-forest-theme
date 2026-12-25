"""What a new device gets: a whole install on a stand-in (standin.py) of the TV box, with the cut-down skin files of tests/fixtures."""
import apart        # first: the settings of this machine stay out of it
import hashlib, json, os, re, shutil, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "night")]
import forest_settings, standin
import test_tv_scripts
from test_tv_scripts import BASH

OWN = (ROOT / "joystick.xml").read_text("utf-8").replace("</b>", "</b>\n      <y>Stop</y>")           # the theme's, with a button of one's own: theirs
OURS = re.compile(r"/(kodi-theme|scripts|services|kodi-forest|kodi-backups|last-good|site-packages|screensaver\.forestbloom|script\.forest\.games|script\.forest\.settings|resource\.uisounds\.forest\.\w+|packages)/|/forest\.json(\.lock)?$|^/shim/|/plugin\.video\.fenlight/lists\.py$")


def tearDownModule():
    test_tv_scripts.tearDownModule(); test_tv_scripts._templates.clear()


def device(case, name, **how):
    """a stand-in with the fixtures' skin files, set up and without the theme"""
    root = Path(tempfile.mkdtemp(prefix="whole-%s-" % name)); case and case.addCleanup(shutil.rmtree, root, True)
    d = standin.make(root, name, test_tv_scripts.template("fixtures"), **how)
    if name == "deck": shutil.copytree(ROOT / "tests/fixtures/deck/1080i", Path(d["kodi"]) / "addons/skin.arctic.fuse.2/1080i", dirs_exist_ok=True)
    return root, {k: Path(v) for k, v in d.items() if isinstance(v, str)}


def go(root, name, *words, repository=ROOT):
    os.environ["FOREST_CUT"] = "1"
    code, out = standin.run(repository, name, root, BASH, *words)
    if code: raise AssertionError("%s %s: %d\n%s" % (name, words, code, out[-1500:]))
    return out


def seen(root):
    """{file: hash} of everything the theme did not bring itself: the skin, TMDb Helper, the menus and Kodi's settings, with the stand-in's
    own folder written as DEVICE. The Fen Light that standin.py makes is left out, and pictures: how they are packed depends on this computer's zlib"""
    here = root.as_posix(); out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or OURS.search("/" + rel) or "__pycache__" in rel or p.suffix in (".png", ".jpg", ".ttf", ".db"): continue
        out[rel] = (hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n").replace(here.encode(), b"DEVICE")
                                   .replace(here.replace("/", "%2F").replace(":", "%3A").encode(), b"DEVICE")).hexdigest())
    return out


@unittest.skipUnless(BASH, "bash not found")
class WholeInstall(unittest.TestCase):
    maxDiff = 3000

    def test_a_strangers_box(self):
        root, d = device(self, "tv", language="de_de", tabs={"Movies": "$LOCALIZE[20342]", "TV Shows": "Serien", "Browse": "Mehr"})
        shared = root / "userdata/system/forest.json"; self.assertFalse(shared.exists())
        go(root, "tv", "--set", "tabs", "Filme, Serien, Anime, Mehr"); go(root, "tv", "--set", "clock", "24"); go(root, "tv", "--set", "rows", "New Seasons")
        own = d["kodi"] / "userdata/keymaps/joystick.xml"; own.parent.mkdir(); own.write_text(OWN)
        out = go(root, "tv"); self.assertNotIn("written down in", out); self.assertNotIn("volume", shared.read_text("utf-8"))
        nodes = d["kodi"] / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"
        menu = json.loads((nodes / "skinvariables-shortcut-1101menu.json").read_text("utf-8"))
        self.assertEqual([t["label"] for t in menu], ["$LOCALIZE[20342]", "Serien", "Anime", "Mehr", "Music"])
        guids = {t["label"]: [r.get("guid", "") for r in t["widgets"]] for t in menu}
        self.assertEqual(guids["Mehr"][0], "guid-browse-menu")
        self.assertTrue(any("new-seasons" in g for g in guids["Serien"]))
        self.assertFalse([g for g in guids["$LOCALIZE[20342]"] if "guid-forest-" in g])
        self.assertIn("menu=fbg1moviewar", (nodes / ("skinvariables-shortcut-1101menu-customnode-%s.json" % standin.GENRES[0])).read_text("utf-8"))
        self.assertIn(">24hours<", (d["kodi"] / "userdata/guisettings.xml").read_text("utf-8"))
        self.assertEqual(own.read_text(), OWN)
        self.assertTrue(own.with_name("forest-joystick.xml").exists())

        steady = root / "userdata/system/.local/lib/python3.12/site-packages/usercustomize.py"; mine = steady.read_text("utf-8") + "\nprint('mine')\n"; ours = steady.read_bytes()
        steady.write_text(mine, "utf-8")
        self.assertIn("a usercustomize.py of your own", go(root, "tv"))
        self.assertEqual(steady.read_text("utf-8"), mine)
        steady.write_bytes(ours)

        # switched off: gone after the next install, and it stays gone; the Games button already at the next start of Kodi
        hubs = d["kodi"] / "addons/skin.arctic.fuse.2/1080i/Includes_Hubs.xml"
        self.assertIn("forest-bloom-games", hubs.read_text("utf-8"))
        on = root / "shim/on"
        self.assertIn("crash_record", os.listdir(on))
        for name in ("games_button", "stop_prompt", "steady_start", "crash_recorder", "weekly_check"): go(root, "tv", "--set", name, "off")
        go(root, "tv", "start")
        text = hubs.read_text("utf-8")
        self.assertNotIn("forest-bloom-games", text)
        self.assertIn("forest-night-startup", text)
        self.assertIn("forest-bloom-tabs5", text)
        ET.parse(hubs)
        go(root, "tv")
        for _ in range(2):
            self.assertFalse(steady.exists() or own.with_name("forest-joystick.xml").exists())
            self.assertEqual(own.read_text(), OWN)
            self.assertEqual(sorted(os.listdir(on)), [])
            self.assertNotIn("forest-bloom-games", hubs.read_text("utf-8"))
            go(root, "tv")
        for name in ("games_button", "steady_start"): go(root, "tv", "--set", name, "default")
        go(root, "tv"); self.assertTrue(steady.exists()); self.assertIn("forest-bloom-games", hubs.read_text("utf-8"))


class Documents(unittest.TestCase):
    def test_every_setting_is_in_the_document_with_its_default(self):
        text = (ROOT / "docs/settings.md").read_text("utf-8"); rows = dict(re.findall(r"^\| `(\w+)` \| (.*?) \|", text, re.M))
        self.assertEqual(rows, {n: forest_settings.shown(s[0]) for n, s in forest_settings.ALL.items()})


if __name__ == "__main__": unittest.main()
