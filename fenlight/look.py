#!/usr/bin/env python3
"""The Forest look for the add-on Fen Light, put into the copy that is installed on this device. Not by the authors of Fen Light,
and nothing of theirs comes along: this changes a few places of their files, and puts in windows of its own (windows.py).

    look.py apply      puts it in. Again: puts the chosen accent colour in, or what is new; else it changes nothing
    look.py undo       puts every file back as it was, byte for byte
    look.py state      one line on how it stands

It knows the files it was made for by their content (made_for.json). A window whose files are others is left as it is, whole.
Each original lies beside its file as *.pre-forest. An update of the add-on takes both away: then apply it again.
The setting fen_light (docs/fen-light.md) has the installer do all this. Kodi must be closed. Only the standard library."""
import hashlib, json, os, re, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__)); THEME = os.path.dirname(HERE)
sys.path[:0] = [HERE, THEME]; sys.dont_write_bytecode = True
import shades, windows

KODI = os.environ.get("KODI_DIR", "/userdata/system/.kodi")
MARK, OURS, KEPT = windows.MARK, "forest-fenlight", ".pre-forest"
SKIN, LIB = "resources/skins/Default/", "resources/lib/"
HOOK, MODULE, MEDIA = LIB + "windows/base_window.py", LIB + "windows/forest_look.py", SKIN + "media/forest_look"


class Other(Exception):
    """a file is not as it was when this was made"""


# ---- the edits: each takes the original text and gives the new one

def after(text, anchor, line):
    """puts a line in after the one line that has the anchor in it, indented as that one is"""
    found = [l for l in text.splitlines(True) if anchor in l]
    if len(found) != 1 or text.count(found[0]) != 1: raise Other(anchor)
    old = found[0]; end = old[len(old.rstrip("\r\n")):]
    return text.replace(old, old + old[:len(old) - len(old.lstrip())] + line + end)


def hook(text): return after(text, "function = manual_function_import(", "from windows import forest_look; function = forest_look.dress(function)  # " + MARK)
def title_page(text): return windows.page()
def next_episode(text): return windows.card()


def episode_lists(text):
    """"S1 E4 · Name", as everywhere in the theme, and no second number from Kodi's own way to sort episodes"""
    text, once = re.subn(r"'%sx%s - ' % \([^()]*\)", lambda m: r"'S%s E%s \u00b7 ' % (season, episode)", text)
    if once != 1 or text.count("setLabel(display)") != 2 or len(re.findall(SORTED, text)) != 1: raise Other("episodes.py")
    text = text.replace("setLabel(display)", r"setLabel('S%s E%s \u00b7 %s' % (season, episode, display))", 1)
    text = re.sub(SORTED, lambda m: "kodi_utils.xbmcplugin.addSortMethod(handle, 24, '%L')", text)
    return text + ("" if text.endswith("\n") else "\n") + "# " + MARK + ": episode numbers as S1 E4\n"


SORTED = r"kodi_utils\.set_sort\w+\(handle, 'episodes'\)"


# window: {file: edit}. All files of a window, or none
DIALOGS = {"color": "colour picker", "confirm": "question", "ok": "notice", "select": "choices", "progress": "progress", "people": "person page",
           "textviewer": "text", "textviewer_media": "text beside a poster",
           "imageviewer": "picture", "thumbviewer": "pictures", "discover": "Discover", "settings_manager": "settings", "settings_manager_folders": "folder settings"}
PARTS = {"title page": {HOOK: hook, SKIN + "1080i/extras.xml": title_page},
         "next-episode card": {HOOK: hook, SKIN + "1080i/playback_notifications.xml": next_episode},
         "episode lists": {LIB + "indexers/episodes.py": episode_lists},
         **{name: {SKIN + "1080i/%s.xml" % file: shades.recolour} for file, name in DIALOGS.items()}}


# ---- files

def read(path):
    try:
        with open(path, "rb") as f: return f.read()
    except OSError: return None


def write(path, data, like=None):
    """whole or not at all"""
    with open(path + ".new", "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    if like: shutil.copystat(like, path + ".new")
    os.replace(path + ".new", path)


def plain(data):
    """what a file says, however its lines end and whatever fonts Fen Light has chosen for the skin: it writes those into its windows itself"""
    return re.sub(rb"<font>[^<]*</font>(?= <!-- FENLIGHT_)", b"<font></font>", data.replace(b"\r\n", b"\n"))


def digest(data): return hashlib.sha256(plain(data)).hexdigest()


class Copy:
    """the installed add-on"""
    def __init__(self, kodi, known=None):
        self.root = kodi + "/addons/plugin.video.fenlight/"
        if known is None:
            with open(HERE + "/made_for.json", encoding="utf-8") as f: known = json.load(f)
        self.made_for, self.known = known["version"], known["files"]
        m = re.search(rb'<addon\b[^>]*?\sversion="([^"]+)"', read(self.root + "addon.xml") or b""); self.version = m[1].decode("utf-8", "replace") if m else None

    def private(self):
        """a build that has a Forest look in it already"""
        return os.path.isdir(self.root + SKIN + "media/forest_info") or b"forest-bloom" in (read(self.root + SKIN + "1080i/extras.xml") or b"")

    def ours(self, rel): return OURS.encode() in (read(self.root + rel) or b"")

    def original(self, rel):
        """the add-on's own file, or None when it is not the one this was made for"""
        data = read(self.root + rel + (KEPT if self.ours(rel) else ""))
        return data if data is not None and digest(data) == self.known.get(rel) else None

    def why(self):
        return "made for Fen Light %s, yours is %s" % (self.made_for, self.version if self.version != self.made_for else "a changed " + self.version)


def tint(text):
    """the theme's greens in the chosen accent"""
    try: import accent
    except ImportError: return text
    return accent.tint(text, accent.palette(accent.read()[0]))


def made(copy):
    """({file: (original, new)}, the windows they are for, the windows that stay as they are)"""
    files, fits, stay = {}, [], []
    for part, edits in PARTS.items():
        try:
            mine = {}
            for rel, edit in edits.items():
                old = copy.original(rel)
                if old is None: raise Other(rel)
                new = tint(edit(old.decode("utf-8")).replace("%THEME%", THEME))
                if rel.endswith(".py"): compile(new, rel, "exec")
                else: ET.fromstring(new.encode("utf-8"))
                mine[rel] = (old, new.encode("utf-8"))
        except (Other, SyntaxError, ValueError, ET.ParseError): stay.append(part); continue
        files.update(mine); fits.append(part)
    return files, fits, stay


def extras():
    """our own files that come beside theirs: {file: bytes}"""
    out = {MODULE: read(HERE + "/forest_look.py")}
    for name in sorted(os.listdir(HERE + "/art")):
        if name.endswith(".png"): out[MEDIA + "/" + name] = read(HERE + "/art/" + name)
    return out


# ---- the commands

def several(parts): return "all %d parts" % len(parts) if len(parts) == len(PARTS) else ", ".join(parts[:4]) + (" and %d more" % (len(parts) - 4) if len(parts) > 4 else "")


def back(copy, rel):
    """one original back in its place; False when it is not there any more"""
    path = copy.root + rel
    if not copy.ours(rel): return True
    if not os.path.exists(path + KEPT): return False
    os.replace(path + KEPT, path); return True


def clear(copy):
    """our own files out of the add-on"""
    if os.path.exists(copy.root + MODULE): os.remove(copy.root + MODULE)
    shutil.rmtree(copy.root + MEDIA, ignore_errors=True)


def lost(copy): return sorted({rel for edits in PARTS.values() for rel in edits if copy.ours(rel) and not os.path.exists(copy.root + rel + KEPT)})
def no_original(names): return "No saved original of %s: install Fen Light again to be rid of the Forest look" % ", ".join(names)


def apply(copy):
    gone = lost(copy)
    if gone: return [no_original(gone)], 1
    files, fits, stay = made(copy); count = 0
    try:
        # a window that fitted once and does not now (one of its files is another since): back to its own, whole
        for rel in sorted({rel for part in stay for rel in PARTS[part]} - set(files), key=lambda rel: rel == HOOK): back(copy, rel)
        if HOOK not in files: clear(copy)
        if HOOK in files:
            for rel, data in extras().items():          # first: the line in base_window.py asks for one of them
                if read(copy.root + rel) != data: os.makedirs(os.path.dirname(copy.root + rel), exist_ok=True); write(copy.root + rel, data); count += 1
        for rel, (old, new) in files.items():
            path = copy.root + rel; now = read(path)
            if plain(now) == plain(new): continue
            if not copy.ours(rel): write(path + KEPT, old, like=path)
            write(path, new, like=path + KEPT); os.utime(path); count += 1
    except OSError as e:
        return ["STOPPED: %s" % e] + undo(copy)[0], 1
    said = ["Forest look for Fen Light: %s%s" % (several(fits), "" if count else " (nothing new)")] if fits else []
    return said + (["%s: %s left as it was" % (copy.why(), several(stay))] if stay else []), 0


def undo(copy):
    """every original back in its place, then our own files away. Without an original it says so"""
    count = 0; gone = lost(copy)
    if gone: return [no_original(gone)], 1
    for folder, _, names in os.walk(copy.root):
        for name in names:
            if name.endswith(KEPT + ".new"): os.remove(os.path.join(folder, name))          # what a power cut left half written
            if not name.endswith(KEPT): continue
            path = os.path.join(folder, name)[:-len(KEPT)]
            if os.path.exists(path + ".new"): os.remove(path + ".new")
            if OURS.encode() in (read(path) or OURS.encode()): os.replace(path + KEPT, path); count += 1
            else: os.remove(path + KEPT)          # an update has put a new file there: the old one belongs to the old version
    if os.path.exists(copy.root + MODULE + ".new"): os.remove(copy.root + MODULE + ".new")
    count += os.path.exists(copy.root + MODULE); clear(copy)
    return ["Fen Light is as it was" if count else "Fen Light has no Forest look: nothing to undo"], 0


def state(copy):
    """(OK or WARN, one line)"""
    gone = lost(copy)
    if gone: return "WARN", no_original(gone)
    files, fits, stay = made(copy); on = [p for p in PARTS if all(copy.ours(rel) for rel in PARTS[p])]
    gone = [p for p in fits if p not in on]
    if gone: return "WARN", "the look is not in %s: Fen Light was updated or installed again. Run the installer again" % several(gone)
    if stay: return "WARN", "%s: %s without it" % (copy.why(), several(stay))
    return "OK", several(on)


def busy():
    try: return subprocess.run(["pgrep", "-x", "kodi.bin"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError: return False


def locked(folder):
    """one script at a time, with the lock of the shell scripts (kodi-polish.sh). False: another one is at it"""
    try: import fcntl
    except ImportError: return True
    global LOCK; LOCK = os.open(folder, os.O_RDONLY)
    for _ in range(20):
        try: fcntl.flock(LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB); return True
        except OSError: time.sleep(.5)
    return False


def main(argv):
    if len(argv) != 1 or argv[0] not in ("apply", "undo", "state"): print(__doc__); return 2
    copy = Copy(KODI); do = argv[0]
    ok = "OK " if do == "state" else ""
    if not copy.version: said, code = [ok + "Fen Light is not installed: nothing done"], 0
    elif copy.private(): said, code = [ok + "This Fen Light is a build with the Forest look in it already: nothing done"], 0
    elif do == "state": said, code = [" ".join(state(copy))], 0
    elif busy(): said, code = ["Kodi is open: nothing done. Close it first"], 1
    elif not locked(KODI + "/addons"): said, code = ["another script is changing these files: nothing done"], 1
    else: said, code = (apply if do == "apply" else undo)(copy)
    print("\n".join(said)); return code


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
