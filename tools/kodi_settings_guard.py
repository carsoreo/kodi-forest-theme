"""Keeps a copy of Kodi's settings files while they are whole, and puts the copy back when one is broken.

    python3 kodi_settings_guard.py <Kodi folder>             the TV runs this before every start of Kodi, the installer on both devices
    python3 kodi_settings_guard.py <Kodi folder> --restore   put the copy of guisettings.xml back although the file is whole

Kodi rewrites these files in place. A crash during the write cuts the file short, and Kodi then starts as if the file
was never there. For guisettings.xml that means factory settings: the stock skin, and add-on updates switched on.
Covered: every .xml in userdata and each add-on's settings.xml. The copies are in userdata/last-good;
a broken file is kept there as <name>.broken, and restored.log lists what was put back. Of guisettings.xml the copy of
each of the last seven days it changed is kept too, as guisettings.xml.<date>, for a file that is whole but wrong.
Run it with Kodi closed: Kodi writes its own version of these files when it closes."""
import glob, os, re, shutil, sys, time
import xml.etree.ElementTree as ET

GUI = "guisettings.xml"
FACTORY = b'id="lookandfeel.skin" default="true"'      # Kodi marks a value it made up itself


def read(path):
    try:
        with open(path, "rb") as f: return f.read()
    except OSError: return None


def whole(path):
    """False for a file that is cut short, empty, blanked out or not there"""
    data = (read(path) or b"").strip()
    try: ET.fromstring(data); return True
    except Exception:       # ParseError, or LookupError for an encoding this reader does not know
        # Kodi's reader takes more than this one (a control character in a text setting), and a file it can read must
        # not be swapped for an older copy. So: whole if it has no blanked-out block (what a power cut leaves) and
        # still ends with the closing tag of its first element (what a cut-short file does not)
        first = re.search(rb"<([A-Za-z_][\w.-]*)", re.sub(rb"<\?.*?\?>|<!--.*?-->", b"", data, flags=re.S))
        tail = re.sub(rb"(\s|<!--.*?-->)+$", b"", data, flags=re.S)
        return b"\0" not in data and bool(first) and tail.endswith(b"</" + first.group(1) + b">")


def put(src, dst):
    """whole or not at all, and never more readable than the file it copies: these files hold sign-ins"""
    mask = os.umask(0o077)
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst + ".tmp"); os.replace(dst + ".tmp", dst)
    finally: os.umask(mask)


def keep_day(copy):
    """before the copy of guisettings.xml is replaced: keeps it under the day it is from, once a day, seven of them"""
    day = copy + time.strftime(".%Y-%m-%d", time.localtime(os.path.getmtime(copy)))
    if not os.path.exists(day): put(copy, day)
    for old in sorted(glob.glob(copy + ".2[0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]"))[:-7]: os.remove(old)


def guard(kodi, restore=False):
    """one pass over the files; returns [(file, what happened)] for all that was more than a plain copy"""
    user = os.path.join(kodi, "userdata"); store = os.path.join(user, "last-good"); done = []
    # a pass that was killed between its two moves left the file away and the copy beside it as <name>.guard
    for left in glob.glob(os.path.join(user, "*.xml.guard")) + glob.glob(os.path.join(user, "addon_data", "*", "settings.xml.guard")):
        try:
            if not os.path.exists(left[:-6]) and whole(left): os.replace(left, left[:-6])
            else: os.remove(left)
        except OSError: pass
    found = glob.glob(os.path.join(user, "*.xml")) + glob.glob(os.path.join(user, "addon_data", "*", "settings.xml"))
    names = {os.path.relpath(p, user).replace(os.sep, "/") for p in found} - {GUI}
    for name in [GUI] + sorted(names):       # the one that matters most first, and no file's trouble stops the others
        path, copy = os.path.join(user, name), os.path.join(store, name)
        try:
            ok, kept = whole(path), whole(copy)
            if ok and not (restore and name == GUI and kept):
                if name == GUI and kept and FACTORY in read(path) and FACTORY not in read(copy):
                    done.append((name, "holds factory settings; the copy from before is kept (--restore puts it back)"))
                elif read(path) != read(copy):
                    if name == GUI and kept: keep_day(copy)
                    put(path, copy)
            # a file that is gone was removed on purpose, except this one: without it Kodi starts with factory settings
            elif kept and (os.path.exists(path) or name == GUI):
                put(copy, path + ".guard")       # first, so that a full disk leaves the file as it is
                if os.path.exists(path): os.replace(path, copy + (".replaced" if ok else ".broken"))      # a move: needs no free space
                os.replace(path + ".guard", path)
                done.append((name, "put back from the copy" if ok else "was broken, put back from the copy"))
        except Exception as e: done.append((name, "could not be checked: %s" % e))
    # the copy of an add-on that is gone goes too: it holds that add-on's sign-in
    for folder in glob.glob(os.path.join(store, "addon_data", "*")):
        if not os.path.isdir(os.path.join(user, "addon_data", os.path.basename(folder))): shutil.rmtree(folder, ignore_errors=True)
    try:        # when the files were last looked at: the health check tells a guard that no longer runs by it
        os.makedirs(store, mode=0o700, exist_ok=True)
        with open(os.path.join(store, "checked.new"), "w") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
        os.replace(os.path.join(store, "checked.new"), os.path.join(store, "checked"))
    except OSError: pass
    back = [(n, what) for n, what in done if "put back" in what]
    if back:
        with open(os.path.join(store, "restored.log"), "a", encoding="utf-8") as f:
            f.writelines("%s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M"), n, what) for n, what in back)
    return done


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--restore"]) or not os.path.isdir(os.path.join(sys.argv[1], "userdata")): sys.exit(__doc__)
    for name, what in guard(sys.argv[1], "--restore" in sys.argv): print("kodi-settings-guard: %s %s" % (name, what))
