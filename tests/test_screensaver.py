"""The photo frame: what it reads from the names of the photos, and in which order it shows them."""
import apart        # first: the settings of this machine stay out of it
import importlib.util
import random
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import forest_settings


def load():
    """default.py with a stand-in for Kodi"""
    kodi = {n: types.ModuleType(n) for n in ("xbmc", "xbmcaddon", "xbmcgui", "xbmcvfs")}
    kodi["xbmc"].Monitor = object
    kodi["xbmcgui"].WindowXMLDialog = object
    kodi["xbmcaddon"].Addon = lambda: types.SimpleNamespace(getAddonInfo=lambda _: "")
    old = {n: sys.modules.get(n) for n in kodi}
    sys.modules.update(kodi)
    try:
        spec = importlib.util.spec_from_file_location("saver", ROOT / "screensaver.forestbloom/default.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for n, m in old.items():
            if m is None:
                del sys.modules[n]
            else:
                sys.modules[n] = m


S = load()
S_DEFAULTS = {"photos": "", "photo_seconds": 30, "photo_captions": True, "night_hours": "23-7", "weather": True, "line_file": "", "line_title": "", "day_first": False}


class Captions(unittest.TestCase):
    def test_names(self):
        for name, want in (("Prints_02 - Old Harbour.jpg", "Old Harbour"), ("Shop Uploads_24 - Red-hulled Boat.jpg", "Red-hulled Boat"),
                           ("5-4-2026_DSC01234-Enhanced-NR.jpg", "May 2026"), ("12-26-2024_DSC05678.jpg", "December 2024"), ("13-1-2024_x.jpg", ""),
                           ("DSC01234.jpg", ""), ("", "")):
            self.assertEqual(S.caption(name), want, name)
        self.assertEqual(S.caption("5-4-2026_IMG_1.jpg", day_first=True), "April 2026")


class Photos(unittest.TestCase):
    def test_every_photo_once_and_never_twice_in_a_row(self):
        random.seed(3)
        for count in (2, 3, 24):
            names = [str(n) for n in range(count)]
            order = S.Order(lambda: names)
            seen = [order.next() for _ in range(count * 20)]
            for i in range(0, len(seen), count):
                self.assertEqual(sorted(seen[i:i + count]), sorted(names))
            self.assertTrue(all(a != b for a, b in zip(seen, seen[1:])))

    def test_one_or_none(self):
        self.assertIsNone(S.Order(list).next())
        one = S.Order(lambda: ["a"])
        self.assertEqual([one.next(), one.next()], ["a", "a"])


class Night(unittest.TestCase):
    def test_hours(self):
        self.assertEqual([h for h in range(24) if S.is_night(h)], [0, 1, 2, 3, 4, 5, 6, 23])
        self.assertEqual([h for h in range(24) if S.is_night(h, "1-4")], [1, 2, 3])
        self.assertEqual([h for h in range(24) if S.is_night(h, "off")], [])


class Chosen(unittest.TestCase):
    def settings(self, theme):
        S.THEME = str(theme); S.xbmcvfs.translatePath = lambda p: str(theme) + "/kodi/"; S.xbmc.log, S.xbmc.LOGWARNING = lambda *a: self.fail(a), 2
        return S.settings()

    def test_nothing_chosen_and_everything(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(forest_settings, "BOX", tmp + "/none"):
            Path(tmp, "kodi/userdata").mkdir(parents=True); gui = Path(tmp, "kodi/userdata/guisettings.xml")
            gui.write_text('<settings><setting id="locale.language">resource.language.en_us</setting></settings>'); self.assertEqual(self.settings(tmp), S_DEFAULTS)
            gui.write_text('<settings><setting id="locale.language">resource.language.de_de</setting></settings>')
            self.assertEqual(self.settings(tmp), dict(S_DEFAULTS, day_first=True))
            Path(tmp, "forest.json").write_text('{"kodi": {"photos": "/my photos", "photo_seconds": 60, "weather": false, "dates": "month-first", "night_hours": "25-3"}}')
            self.assertEqual(self.settings(tmp), dict(S_DEFAULTS, photos="/my photos/", photo_seconds=60, weather=False))

    def test_the_line_of_your_own(self):
        """as it stood in the skin file before 1.9.0, with the same colours"""
        dot = "[COLOR FF9A9E9C]  \u00b7  [/COLOR]"
        self.assertEqual(S.own_line("Word of the day", "Forest", "Many trees", "FF5FD39A"),
                         "[COLOR FF5FD39A]Word of the day[/COLOR]" + dot + "Forest[COLOR FFC0C3C1]  \u00b7  Many trees[/COLOR]")
        self.assertEqual([S.own_line("", "Forest", "", "x"), S.own_line("Word", "", "more", "x")], ["Forest", ""])
        self.assertEqual(S.read_line(""), ("", ""))

    def test_no_folder_no_photos(self): self.assertEqual(S.photos(""), [])


class Pictures(unittest.TestCase):
    """the two picture controls take turns; the one that gets a new photo is never the one that is seen"""
    def setUp(self):
        self.names, self.gone, self.log, self.props = ["5-4-2026_a.jpg", "b.jpg", "c.jpg"], set(), [], {}
        S.xbmcvfs.exists = lambda path: path.rsplit("/", 1)[1] not in self.gone
        S.xbmcvfs.listdir = lambda path: ([], self.names + ["notes.txt"])
        self.frame = S.Frame()
        self.frame.setProperty, self.frame.clearProperty = self.props.__setitem__, lambda k: self.props.pop(k, None)
        self.frame.getControl = lambda n: types.SimpleNamespace(setImage=lambda path, cache: self.log.append((n, path, dict(self.props))))
        self.frame.chosen = dict(S_DEFAULTS, photos="/photos/")
        self.frame.order = S.Order(lambda: S.photos("/photos/"))

    def test_turns(self):
        self.frame.photo(first=True)
        self.assertEqual((self.log[0][0], self.props["run_lower"], self.props.get("upper")), (S.LOWER, "1", None))
        ways = {"lower": self.props["way_lower"], "upper": None}
        for _ in range(9):
            hidden = "lower" if self.props.get("upper") else "upper"
            self.frame.photo()
            control, _, then = self.log[-1]
            self.assertEqual(control, S.LOWER if hidden == "lower" else S.UPPER)
            self.assertNotIn("run_" + hidden, then, "nothing is under way on the control that gets the photo")
            self.assertEqual(self.props["run_" + hidden], "1")
            self.assertNotEqual(self.props["way_" + hidden], ways[hidden])
            ways[hidden] = self.props["way_" + hidden]
            self.assertNotIn("caption_on", self.props)
            self.frame.tell()
            self.assertEqual("caption_on" in self.props, self.frame.name.startswith("5-4"))

    def test_photos_that_are_gone(self):
        self.gone = {"b.jpg", "c.jpg"}
        for n in range(6):
            self.frame.photo(first=not n)
        self.assertTrue(all(path.endswith("a.jpg") for _, path, _ in self.log))
        self.gone.add("5-4-2026_a.jpg")
        shown = len(self.log)
        self.frame.photo()
        self.assertEqual(len(self.log), shown)
        self.names, self.gone = ["new.jpg"], set()
        for _ in range(4):
            self.frame.photo()
        self.assertTrue(self.log[-1][1].endswith("new.jpg"))

    def test_no_photos(self):
        self.names = []
        self.frame.photo(first=True)
        self.frame.tell()
        self.assertEqual((self.log, self.props), ([], {}))


class Weather(unittest.TestCase):
    def read(self, text, age=60, gone=False):
        class File:
            def __init__(self, _):
                if gone:
                    raise OSError
            def read(self): return text
            def close(self): pass
        S.xbmcvfs.File, S.xbmcvfs.Stat = File, lambda _: types.SimpleNamespace(st_mtime=lambda: 1000)
        return S.read_weather(1000 + age)

    def test_file(self):
        dot = "[COLOR FF9A9E9C]  \u00b7  [/COLOR]"
        text = "65\u00b0F  \u00b7  Rain  \u00b7  Lisbon\nTomorrow 68\u00b0F, Rain"
        self.assertEqual(self.read(text), (dot.join(("65\u00b0F", "Rain", "Lisbon")), "Tomorrow 68\u00b0F, Rain"))
        self.assertEqual(self.read("65\u00b0F"), ("65\u00b0F", ""))

    def test_too_old_empty_or_gone(self):
        self.assertEqual([self.read("65", age=3 * 3600), self.read("65", age=-5), self.read(""), self.read("65", gone=True)], [("", "")] * 4)


class Text(unittest.TestCase):
    """no text may stand on one spot for hours"""
    def test_all_text_is_in_the_group_that_moves(self):
        root = ET.parse(ROOT / "screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml").getroot()
        group = root.find(".//control[@id='%d']" % S.OVERLAY)
        labels = root.findall(".//control[@type='label']")
        self.assertGreaterEqual(len(labels), 5)
        self.assertEqual(labels, group.findall("control[@type='label']"))
        for label in labels:       # and on the screen wherever the group wanders
            right = S.HOME_X + S.DRIFT + int(label.findtext("left", "0")) + int(label.findtext("width"))
            self.assertLessEqual(right, 1920)


if __name__ == "__main__":
    unittest.main()
