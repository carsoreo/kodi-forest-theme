"""Kodi: ask before stopping a video. Mapped to the controller's B button in fullscreen video
(keymaps/joystick.xml); Kodi's default there is an instant Stop. "Continue Watching" has focus, so a double tap
(or Back) can't stop playback by accident.
The question is stop-prompt/.../stop_prompt.xml, a card in the Forest night look."""
import json
import os
import re
import sys
import xbmc
import xbmcgui

HERE = os.path.dirname(os.path.abspath(__file__))
DO = {11: "PlayerControl(Stop)"}


def accent():
    """the focus colour: the accent that is in the skin (night/accent.py), green when it was never another one"""
    try:
        with open(os.path.join(HERE, "accent-used.json"), encoding="utf-8") as f: found = json.load(f)[0]["area"]
        if re.match("#[0-9A-F]{6}$", found): return "FF" + found[1:]
    except (OSError, ValueError, LookupError, TypeError): pass
    return "FF187542"


PICTURES = ("forest-white.png", "forest-circle.png")      # without them the card has no buttons to see


def drawable():
    return all(os.path.exists(os.path.join(HERE, "stop-prompt/resources/skins/Default/media", n)) for n in PICTURES)


class StopPrompt(xbmcgui.WindowXMLDialog):
    choice = None

    def onInit(self):
        self.setFocusId(10)

    def onClick(self, control_id):
        self.choice = control_id
        self.close()

    def onAction(self, action):
        if action.getId() in (9, 10, 13, 92):       # back, previous menu, stop, nav back (B on a pad): keep watching
            self.close()


def ask():
    """the control picked: 10 keep watching, 11 stop; None for Back"""
    try:
        if not drawable(): raise OSError("its pictures are not there")
        prompt = StopPrompt("stop_prompt.xml", os.path.join(HERE, "stop-prompt"), "Default", "1080i")
        prompt.setProperty("accent", accent())
        prompt.doModal()
        choice = prompt.choice
        del prompt
        return choice
    except Exception as e:      # the window could not load: the plain question still keeps a slip from stopping the film
        xbmc.log("confirm_stop: %s" % e, xbmc.LOGWARNING)
        return 11 if xbmcgui.Dialog().yesno("Stop playback?", "", nolabel="Continue Watching", yeslabel="Stop",
                                            defaultbutton=xbmcgui.DLG_YESNO_NO_BTN) else None


def wanted():
    """is there to be a question? The setting can be switched off in Kodi while the controller map still leads here"""
    try:
        if HERE not in sys.path: sys.path.insert(0, HERE)
        sys.dont_write_bytecode = True; import forest_settings
        return forest_settings.get("stop_prompt", HERE)
    except Exception: return True


def playing():
    try: return xbmc.Player().getPlayingFile()
    except RuntimeError: return None        # nothing plays


if __name__ == "__main__" and xbmc.Player().isPlayingVideo():
    file = playing(); choice = ask() if wanted() else 11
    if choice in DO and playing() == file: xbmc.executebuiltin(DO[choice])      # the next episode may have started meanwhile: it was not asked about
