"""The gamepad button on the TV's Home (kodi-tabs-games.sh): closes Kodi, with Batocera's games menu behind it. Closing
takes Kodi and the box about nine seconds, a frozen Home and then a black screen, so cover.py lies over both. Whatever
happens to the cover, Kodi closes."""
import os, select, shutil, subprocess, time
import xbmc
import xbmcgui

HERE = os.path.dirname(os.path.abspath(__file__))
PRESSED = "forest.games.pressed"      # on Home: a second press while the first one is at work does nothing


def cover(wait=1.5):
    """cover.py as a process of its own, in its own session, so it outlives Kodi; back once it lies over the screen"""
    python = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else shutil.which("python3") or shutil.which("python")
    if not python: raise OSError("no python3 found")      # sys.executable is no help in here: it is empty, or it is Kodi
    started = subprocess.Popen([python, "-I", os.path.join(HERE, "cover.py")], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True, cwd=os.path.abspath(os.sep))
    return bool(select.select([started.stdout], [], [], wait)[0]) and started.stdout.readline().strip() == b"up"


def main():
    home = xbmcgui.Window(10000); last = home.getProperty(PRESSED)
    if last and 0 <= time.time() - float(last) < 15: return
    home.setProperty(PRESSED, "%f" % time.time())
    try: cover()
    except Exception as e: xbmc.log("forest games: %s" % e, xbmc.LOGWARNING)
    xbmc.executebuiltin("Quit")


if __name__ == "__main__": main()
