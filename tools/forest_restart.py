#!/usr/bin/env python3
"""Opens Kodi again after its settings page has closed it. Kodi can start itself anew where the program "kodi" started it and looks at how it
ended: on a computer, on a mobile device. Batocera starts Kodi another way, and only a start from its games menu runs the theme's scripts, so
there this waits outside Kodi until the menu is back and opens Kodi from it.

    forest_restart.py <Kodi's process id> entry        started by the page, in a session of its own

It gives up after a minute: Kodi then stays closed, with the games
menu on the screen."""
import os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.environ.get("FOREST_ROOT", "")
ENTRY = "/userdata/roms/kodi/Kodi.kodi"         # an entry of the games menu that opens Kodi; batocera-phone-remote brings one
MENU = "http://127.0.0.1:%s" % os.environ.get("FOREST_MENU_PORT", 1234)            # EmulationStation answers there
LIMIT = 60


def parent(pid, proc="/proc"):
    """the words of the program that started this one"""
    try:
        with open("%s/%s/stat" % (proc, pid)) as f: up = f.read().rsplit(")", 1)[1].split()[1]
        with open("%s/%s/cmdline" % (proc, up), "rb") as f: return [w.decode("utf-8", "replace") for w in f.read().split(b"\0") if w]
    except (OSError, IndexError): return []


def way(pid, theme=HERE, proc="/proc"):
    """how Kodi can be opened again: "self", "entry", or None"""
    if any(os.path.basename(w) == "kodi" for w in parent(pid, proc)[:2]): return "self"
    if not os.path.isdir(ROOT + "/userdata/system"): return None
    return "entry" if os.path.exists(ROOT + ENTRY) else None


def ask(path, body=None):
    question = urllib.request.Request(MENU + path, None if body is None else body.encode(), {"Content-Type": "text/plain"})
    with urllib.request.urlopen(question, timeout=5) as answer: return answer.read()


def gone(pid): return not os.path.exists("/proc/%s" % pid)


def by_entry(end):
    while time.time() < end:
        try:
            if b"NO GAME" in ask("/runningGame"): time.sleep(1); ask("/launch", ENTRY); return True
        except OSError: pass            # it does not answer yet
        time.sleep(1)
    return False


def main(pid, how):
    end = time.time() + LIMIT
    while not gone(pid):
        if time.time() > end: return 1
        time.sleep(.5)
    return 0 if by_entry(end) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or sys.argv[2] != "entry": print(__doc__); sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
