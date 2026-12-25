"""confirm_stop.py outside Kodi: which film the answer is for, and what happens when the card cannot be drawn."""
import apart        # first: the settings of this machine stay out of it
import re, runpy, sys, tempfile, types, unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
CARD = ROOT / "stop-prompt/resources/skins/Default/1080i/stop_prompt.xml"
MEDIA = ROOT / "stop-prompt/resources/skins/Default/media"


class StopPrompt(unittest.TestCase):
    def ask(self, pick, plays=("ep1", "ep1"), pictures=True, yes=False, stops=False):
        """the built-ins that ran, and which question was asked. plays: what plays at the press of B, and at the answer"""
        ran, asked, props = [], [], {}; files = list(plays); tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        script = ROOT / "confirm_stop.py"
        if not pictures: script = tmp / script.name; script.write_bytes((ROOT / script.name).read_bytes())          # an installation that lost them
        def playing():
            now = files.pop(0) if files else None
            if now is None: raise RuntimeError("Kodi is not playing any media file")
            return now
        class Card:
            def __init__(self, *a): pass
            def setProperty(self, k, v): props[k] = v
            def doModal(self): asked.append("card"); self.onClick(pick) if pick else None
            def close(self): pass
        gui = types.ModuleType("xbmcgui"); gui.WindowXMLDialog, gui.DLG_YESNO_NO_BTN = Card, 0
        gui.Dialog = lambda: types.SimpleNamespace(yesno=lambda *a, **k: asked.append("plain") or yes)
        kodi = types.ModuleType("xbmc"); kodi.executebuiltin, kodi.log, kodi.LOGWARNING = ran.append, lambda *a: None, 2
        kodi.Player = lambda: types.SimpleNamespace(isPlayingVideo=lambda: True, getPlayingFile=playing)
        vfs = types.ModuleType("xbmcvfs"); vfs.translatePath = lambda p: p.replace("special://home", tmp.as_posix())
        with mock.patch.dict(sys.modules, {"xbmc": kodi, "xbmcgui": gui, "xbmcvfs": vfs}): runpy.run_path(str(script), run_name="__main__")
        self.assertEqual(files, [] if stops or pick not in (None, 10) or not pictures and yes else list(plays)[1:]); return ran, asked, props

    def test_each_answer(self):
        self.assertEqual(self.ask(11), (["PlayerControl(Stop)"], ["card"], {"accent": "FF187542"}))
        for keep in (10, None): self.assertEqual(self.ask(keep)[0], [])

    def test_switched_off_it_stops_at_once(self):
        """also while the controller map still leads here: the settings page only writes the choice down"""
        off = types.SimpleNamespace(get=lambda name, theme: False)
        with mock.patch.dict(sys.modules, forest_settings=off): ran, asked, _ = self.ask(None, plays=("ep1", "ep1"), stops=True)
        self.assertEqual((ran, asked), (["PlayerControl(Stop)"], []))

    def test_the_answer_is_for_the_film_it_was_asked_about(self):
        for plays in (("ep1", "ep2"), ("ep1", None)):
            self.assertEqual(self.ask(11, plays)[0], [], plays)

    def test_without_the_pictures_the_plain_question_comes(self):
        """without them Stop and Continue Watching look the same"""
        self.assertEqual(self.ask(None, pictures=False, yes=True)[:2], (["PlayerControl(Stop)"], ["plain"])); self.assertEqual(self.ask(None, pictures=False)[:2], ([], ["plain"]))

    def test_it_fades_in(self):
        """Kodi plays the first animation of a control for the opening and passes a second one over: with the rise before it the fade was never seen, the screen went dark in one picture"""
        window = ET.parse(CARD).getroot(); self.assertEqual([(a.get("effect"), a.get("start"), a.get("end"), a.get("time")) for a in window.findall("animation") if a.text == "WindowOpen"], [("fade", "0", "100", "200")])
        for e in window.iter():
            for kind in ("WindowOpen", "WindowClose"): self.assertLessEqual(sum(a.text == kind for a in e.findall("animation")), 1)
        scrim, card = window.find("controls").findall("control"); self.assertEqual((scrim.findtext("width"), scrim.find("animation")), ("1920", None))          # the scrim stays where it is
        self.assertEqual([a.get("effect") for a in card.findall("animation")], ["slide"]); self.assertEqual(len([b for b in card.iter("control") if b.get("type") == "button"]), 2)

    def test_every_picture_of_the_card_is_looked_for(self):
        used = {t.text for t in ET.parse(CARD).iter() if t.tag.startswith("texture")}
        self.assertEqual(used, {p.name for p in MEDIA.iterdir()}, "its own, so it needs no other add-on")
        self.assertEqual(used, set(re.findall(r'"([^"]+)"', re.search(r"^PICTURES = \((.*?)\)", (ROOT / "confirm_stop.py").read_text("utf-8"), re.M).group(1))))


if __name__ == "__main__": unittest.main()
