"""The part of install.py that runs on the TV or the Steam Deck. install.py sends it over ssh with a DATA line in front.
look() only reads. install() closes Kodi, backs up, writes the files, runs the steps. Taking it all off is in forest_remove.py.
On the TV a copy also lies in the theme folder: the weekly health check there (health_weekly.py) and the lines after a
start of Kodi (kodi_notices.py) ask Kodi through it."""
import base64, codecs, collections, contextlib, glob, hashlib, json, os, re, shutil, socket, sqlite3, subprocess, sys, time
import xml.etree.ElementTree as ET
import forest_settings      # install.py sends it along; on the TV it lies beside this file

KODI, PORT = os.environ.get("FOREST_KODI", "kodi.bin"), int(os.environ.get("FOREST_KODI_PORT", 9090))          # the tests name one that is not there
ADDON = r"(?:plugin|script|service|skin|context|screensaver|weather|metadata|repository|resource|inputstream|pvr)\.(?!py\b)\w+(?:\.(?!py\b)\w+)*"


def ask(method, wait=5, **params):
    """Kodi's whole reply, or None when none comes. Kodi also sends its notices to every connection: they are passed
    over, so that one is never taken for the answer (and "no answer" never for "nothing is playing")"""
    try:
        with socket.create_connection(("127.0.0.1", PORT), 3) as s:
            s.settimeout(wait)
            s.sendall(json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode())
            text, decode, parse, end = "", codecs.getincrementaldecoder("utf-8")("ignore"), json.JSONDecoder(), time.time() + wait
            while time.time() < end:
                text = text.lstrip()
                try: reply, used = parse.raw_decode(text)
                except ValueError:
                    data = s.recv(65536)
                    if not data: return None
                    text += decode.decode(data); continue
                text = text[used:]
                if isinstance(reply, dict) and reply.get("id") == 1: return reply
    except Exception: return None


def rpc(method, wait=5, **params):
    """the result, or None when Kodi gives none: no reply, or an error"""
    return (ask(method, wait, **params) or {}).get("result")


def running(name=KODI):
    try: return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0
    except FileNotFoundError: return False


def busy():
    """why Kodi must not be closed now, or None"""
    if not running(): return None
    players = rpc("Player.GetActivePlayers")
    if players is None: return "Kodi is open but does not answer, so a playing video cannot be ruled out: close Kodi yourself first"
    if players: return "something is playing in Kodi"


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f: return f.read()
    except OSError: return ""


def addons_answer():
    """does Kodi's Python run? Kodi itself answers on a frozen start too (docs/troubleshooting.md), so an add-on is asked
    for a list that needs no network: Fen Light's own menu. True or False; None when that says nothing: Fen Light is
    not installed or is switched off, or Kodi answered with an error (an answer all the same, but not the list)"""
    details = rpc("Addons.GetAddonDetails", addonid="plugin.video.fenlight", properties=["enabled"])
    if not details or not details.get("addon", {}).get("enabled"): return None
    reply = ask("Files.GetDirectory", wait=12, directory="plugin://plugin.video.fenlight/?mode=navigator.main&action=MovieList", media="files")
    return False if reply is None else True if "result" in reply else None


def broken_skin_files(kodi):
    """the skin's files that are no longer valid XML: Kodi then draws that part wrong or not at all. A patch mark can
    still be in such a file, so the marks alone do not show it"""
    out = []
    for path in sorted(glob.glob(kodi + "/addons/skin.arctic.fuse.2/1080i/*.xml")):
        try: ET.parse(path)
        except Exception: out.append(os.path.basename(path))
    return out


def checked(kodi):
    """when the settings guard last ran, as (seconds since 1970, the device's own clock time as text), or (None, None).
    The number is for comparing on this device: the text read on the PC would be taken for the PC's time zone"""
    try: at = os.path.getmtime(kodi + "/userdata/last-good/checked")
    except OSError: return None, None
    return at, time.strftime("%Y-%m-%d %H:%M", time.localtime(at))


def started(name=KODI):
    """when the running Kodi was started, as seconds since 1970; None when it is not running or that cannot be read"""
    try:
        pid = subprocess.run(["pgrep", "-o", "-x", name], capture_output=True, text=True).stdout.split()[0]
        with open("/proc/%s/stat" % pid) as f: ticks = int(f.read().rsplit(")", 1)[1].split()[19])      # field 22: started, in ticks since boot
        with open("/proc/uptime") as f: up = float(f.read().split()[0])
        return time.time() - (up - ticks / os.sysconf("SC_CLK_TCK"))
    except (IndexError, ValueError, OSError): return None


# the patches that go into more than one file: start of the mark -> the files that must all have it (test_install.py holds
# this against what the scripts do). A file that is not there is not asked for
IN_EACH = {"forest-bloom-tabs5 ": ("Includes_Categories.xml", "Includes_Hubs.xml"),
           "forest-bloom-games ": ("Includes_Hubs.xml", "Includes_Expressions.xml", "Custom_1163_Dialog_CustomMenu.xml"),
           "osd-back ": ("DialogSeekBar.xml", "Custom_1152_OSD_VideoInfoOverlay.xml"),
           "forest-bloom-player lists ": ("Includes_OSD.xml", "Custom_1146_OSD_AudioStreams.xml", "Custom_1147_OSD_SubtitleStreams.xml"),
           "forest-bloom-polish: let go": ("MyVideoNav.xml", "MyMusicNav.xml"),
           "forest-bloom-polish: short menu": ("Includes_DialogContextMenu.xml", "DialogContextMenu.xml"),
           "forest-page ": ("DialogVideoInfo.xml", "Includes_DialogInfo.xml", "Includes_Spotlight.xml", "Includes_Info.xml"),
           "forest-ways ": ("Includes.xml", "Includes_Font.xml", "Font.xml"),
           "forest-bloom-tmdbh-pages ": ("datatype.py", "datasync.py"),
           "deck-tabs6 ": ("Includes_Categories.xml", "Includes_Hubs.xml")}


def marks_found(kodi, marks):
    """the marks that are in the skin or in TMDb Helper, in every file they belong in"""
    found, lacks = set(), set()
    each = {m: files for m in marks for start, files in IN_EACH.items() if m.startswith(start)}
    for path in glob.glob(kodi + "/addons/skin.arctic.fuse.2/1080i/*.xml") + glob.glob(kodi + "/addons/plugin.video.themoviedb.helper/resources/**/*.py", recursive=True):
        text = read(path); found |= {m for m in marks if m in text}
        lacks |= {m for m, files in each.items() if os.path.basename(path) in files and m not in text}
    return found - lacks


def log_errors(text):
    """errors per add-on in kodi.log, which starts anew with Kodi. Only names and counts: the lines can hold links with keys"""
    count = collections.Counter()
    for entry in re.split(r"\n(?=\d{4}-\d\d-\d\d \d\d:\d\d)", text):
        if re.match(r"\ufeff?\S+ \S+ T:\d+ +(error|critical|fatal) <", entry):
            m = re.search("addons/(%s)" % ADDON, entry) or re.search(r"\b(%s)" % ADDON, entry)
            count[m.group(1) if m else "Kodi"] += 1
    return dict(count.most_common())


# the add-ons the theme patches or depends on at one version. Kodi must not update them by itself, also not with its
# settings back at factory values, where add-on updates are on
PINNED = ("plugin.video.themoviedb.helper", "script.skinvariables", "script.module.jurialmunkey", "skin.arctic.fuse.2", "plugin.video.fenlight")


def addons_db(kodi):
    """Kodi's add-on database: the newest one that has the table, as an older Kodi's or an empty one can lie beside it"""
    found = sorted(((int(m.group(1)), p) for p in glob.glob(kodi + "/userdata/Database/Addons*.db") for m in [re.search(r"Addons(\d+)\.db$", p)] if m), reverse=True)
    for _, path in found:
        try:
            with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % path, uri=True)) as c:
                if c.execute("select 1 from sqlite_master where name = 'update_rules'").fetchone(): return path
        except sqlite3.Error: pass


def unpinned(kodi):
    """the PINNED add-ons that are installed and that Kodi may still update by itself; None when that cannot be read"""
    db = addons_db(kodi)
    if not db: return None
    try:
        with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % db, uri=True)) as c:
            ruled = {r[0] for r in c.execute("select addonID from update_rules")}      # any rule stops the auto-update (Kodi's AddonUpdateRules)
            there = {r[0] for r in c.execute("select addonID from installed")}
    except sqlite3.Error: return None
    return [a for a in PINNED if a in there and a not in ruled]


def pin(kodi):
    """switches off auto-update per add-on, as the switch on the add-on's own page does (rule 1). Kodi must be closed.
    Returns the add-ons it was switched off for, or None when the database could not be read or written"""
    new = unpinned(kodi)
    try:
        if new:
            with contextlib.closing(sqlite3.connect(addons_db(kodi), timeout=5)) as c, c:
                c.executemany("insert into update_rules (addonID, updateRule) values (?, 1)", [(a,) for a in new])
    except sqlite3.Error: return None
    return new


GAMES = "script.forest.games"      # the way to the games menu, on the TV only
# every add-on the theme copies in and that has to be on
ADDONS = (GAMES, "script.forest.settings", "screensaver.forestbloom", *("resource.uisounds.forest." + s for s in ("mist", "wood", "dew", "felt", "reed", "chip")))


def enable(kodi, addon=GAMES):
    """an add-on copied in by hand is off when Kodi first finds it, and Kodi asks nobody. With Kodi closed, this puts it in
    the database as on, before Kodi has seen it. One that Kodi has put there as off without a reason (0) is switched on too:
    that is how it notes a new one. Any other reason stays, as 1 is somebody who switched it off. Returns
    whether it was switched on now, or None when the database could not be read or written"""
    if not os.path.exists("%s/addons/%s/addon.xml" % (kodi, addon)): return False
    db = addons_db(kodi)
    if not db: return None
    try:
        with contextlib.closing(sqlite3.connect(db, timeout=5)) as c, c:
            known = c.execute("select enabled, disabledReason from installed where addonID = ?", (addon,)).fetchone()
            if known == (0, 0): c.execute("update installed set enabled = 1 where addonID = ?", (addon,)); return True
            if known: return False
            c.execute("insert into installed (addonID, enabled, installDate) values (?, 1, ?)", (addon, time.strftime("%Y-%m-%d %H:%M:%S")))
    except sqlite3.Error: return None
    return True


def games_off(kodi):
    """whether the Games button's add-on is there but switched off in Kodi; None where it is not installed or that cannot be read"""
    db = addons_db(kodi)
    if not db or not os.path.exists("%s/addons/%s/addon.xml" % (kodi, GAMES)): return None
    try:
        with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % db, uri=True)) as c:
            return c.execute("select enabled from installed where addonID = ?", (GAMES,)).fetchone() != (1,)
    except sqlite3.Error: return None


ROOT = os.environ.get("FOREST_ROOT", "")           # the tests use a folder
STEADY = ROOT + "/userdata/system/.local/lib/python3.12/site-packages/usercustomize.py"      # tools/usercustomize.py, on the TV only
STEADY_RAN = "/var/run/forest-steady-start"                   # the line it leaves: Kodi's process id and how it went


def steady():
    """did Steady start run in the Kodi that is open? "all made", what went wrong, or "" when it did not run. None when
    there is nothing to say: no such file, another Python than 3.12, or Kodi closed or open for less than half a minute"""
    if not os.path.exists(STEADY) or sys.version_info[:2] != (3, 12): return None
    pid = (subprocess.run(["pgrep", "-o", "-x", KODI], capture_output=True, text=True).stdout.split() or [None])[0]
    if not pid: return None
    ran, _, how = read(STEADY_RAN).strip().partition(" ")
    if ran == pid: return how
    return None if time.time() - (started() or 0) < 30 else ""


CRASHES = ROOT + "/userdata/system/kodi-crashes"                     # tools/kodi_crash.py writes there, on the TV only
CORE_PATTERN = "/proc/sys/kernel/core_pattern"                # names kodi_crash.py while it is on


def crashes(d):
    """{"on": is the crash recorder on, "kept": [[when, what crashed]], oldest first, "days": since the newest, "closing": when
    Kodi last crashed while it closed, or None}. None where it is not installed"""
    if not os.path.exists(d["theme"] + "/kodi_crash.py"): return None
    kept, closing, newest = [], None, None
    for folder in sorted(glob.glob(CRASHES + "/2*")):
        day = os.path.basename(folder); when = "%s %s:%s" % (day[:10], day[11:13], day[13:15])
        if day.endswith("-closing"): closing = when; continue
        text = read(folder + "/crash.txt").splitlines() + [""]
        line = next(((l.split() or [""])[-1] for i, l in enumerate(text) if i and text[i - 1].startswith("Thread that crashed")), "")      # the function on top
        kept.append([when, line]); newest = os.path.getmtime(folder)
    return {"on": "/kodi_crash.py " in read(CORE_PATTERN), "kept": kept, "closing": closing,
            "days": None if newest is None else int((time.time() - newest) // 86400)}


WEEKLY = ROOT + "/userdata/system/logs/kodi-notices"                 # tools/health_weekly.py keeps its last check there, on the TV only


def painted(theme):
    """the pictures kodi-night.sh painted in another accent than green (night/accent.py): {path: (the hash of the green one it
    was made from, its own)}. One that is still as it was painted answers with the green one's: nothing is wrong with it"""
    try: made = json.loads(read(theme + "/accent-art/made.json"))["from"]; return {theme + rel: (green, own) for rel, (green, own) in made.items()}
    except (ValueError, LookupError, TypeError, AttributeError): return {}


def accent(theme):
    """[what is set, what is wrong with it] as accent.py says it; None without it"""
    if not os.path.exists(theme + "/accent.py"): return None
    r = subprocess.run([sys.executable, "-B", theme + "/accent.py", "show"], capture_output=True, encoding="utf-8", errors="replace")
    lines = r.stdout.strip().splitlines() or ["cannot be read"]
    return [lines[0], next((l for l in lines if l.endswith("everything is green")), "")]


def fen_look(d, on):
    """[OK or WARN, how the Forest look of Fen Light's own windows stands], as fenlight/look.py says it. None where nobody asked for it"""
    if os.path.isdir(d["kodi"] + "/addons/plugin.video.fenlight/resources/skins/Default/media/forest_info"):
        return ["OK", "this build of it has the Forest look already, nothing to do"]
    if not on: return None
    script = d["theme"] + "/fenlight/look.py"
    if not os.path.exists(script): return ["WARN", "not put in yet: run the installer"]
    r = subprocess.run([sys.executable, "-B", script, "state"], capture_output=True, encoding="utf-8", errors="replace", env=dict(os.environ, KODI_DIR=d["kodi"]))
    level, _, text = r.stdout.strip().partition(" ")
    return [level, text] if level in ("OK", "WARN") and not r.returncode else ["WARN", "cannot be read"]


def card(folder):
    """is the memory card there that this folder is on? None when it is on no card. A link to a card that is out still says where it goes"""
    real = os.path.realpath(folder) if folder else ""
    if not real.startswith(("/run/media/", "/media/")): return None
    parts = real.split("/"); return any(os.path.ismount("/".join(parts[:n])) for n in range(3, len(parts) + 1))


def browse(d, now):
    """is there a Browse tab, under the name you gave it, or a row of that name?"""
    menu = forest_settings.home_menu(d["kodi"]); rows = [r for t in menu for r in (t.get("widgets") if isinstance(t.get("widgets"), list) else ())]
    return "Browse" in forest_settings.named(menu, yours=now["tabs"]) or any(isinstance(r, dict) and r.get("label") == "Browse" for r in rows)


# every controller map the theme has shipped, with the TV's path to its script in it (test_install.py holds the present one against this)
KEYMAPS = ("a18f810d063861f2879ca33f84c773dd23815b2b4a0cc60e0c7dd343da9db696", "419250f03f0bcd1c527d3dbdc7b5ac6a8869f288887de12c69b9341154bfefcd")


def our_map(d, path):
    """is this controller map one of the theme's, byte for byte? One that somebody has added a button to is theirs"""
    try:
        with open(path, "rb") as f: return hashlib.sha256(f.read().replace(d["theme"].encode(), b"/userdata/system/kodi-theme")).hexdigest() in KEYMAPS
    except OSError: return False


# every usercustomize.py the theme has shipped
STARTERS = ("08ebb3336094c9609e7b87574f66e37f5579f4fe337d6255e909db81db382a07", "89201fdeb0224c5af5752f15e623abae28303701ad41549a24dfa98826a27807",
            "d9d701bd6f9a5393ee41f1e92941c60e5ee308a0495b9eae00b0772c5c2bfe20")


def our_starter(path):
    """is this usercustomize.py the theme's, byte for byte? Python has one place for it, so somebody else's can lie there"""
    try:
        with open(path, "rb") as f: return hashlib.sha256(f.read()).hexdigest() in STARTERS
    except OSError: return False


def steady_place(d, now):
    path = os.path.dirname(d["theme"]) + "/.local/lib/python3.12/site-packages/usercustomize.py"; return not os.path.lexists(path) or our_starter(path)


def ours(d, path, what): return our_map(d, path) if what == "keymap" else our_starter(path)


def place_free(name):
    def test(d, now): path = d["kodi"] + "/userdata/keymaps/" + name; return not os.path.lexists(path) or our_map(d, path)
    return test


# the tests of install.py that need more than a line of shell
PARTS = {"home": lambda d, now: forest_settings.home_is_free(d["kodi"]) or forest_settings.home_half(d["kodi"]), "browse": browse,
         "steady_place": steady_place, "keymap": place_free("joystick.xml"), "second_map": place_free("forest-joystick.xml"),
         "genres": lambda d, now: bool(forest_settings.genre_files(d["kodi"], d["theme"], now["genre_menus"]))}


def look(d):
    now = forest_settings.values(d)
    colours = painted(d["theme"])
    def digest(path):
        try:
            with open(path, "rb") as f: found = hashlib.sha256(f.read()).hexdigest()
        except OSError: return None
        green, own = colours.get(path, (None, None))
        return green if found == own else found
    def version(addon):
        m = re.search(r'<addon\b[^>]*?\sversion="([^"]+)"', read("%s/addons/%s/addon.xml" % (d["kodi"], addon)))
        return m and m.group(1)
    updates = re.search(r'id="general.addonupdates"[^>]*>(\d)', read(d["kodi"] + "/userdata/guisettings.xml"))
    return {"hashes": {p: digest(p) for p in d["paths"]},
            "settings": now, "kept": forest_settings.before(d), "removable": sorted(p for p, what in d.get("removable", {}).items() if ours(d, p, what)),
            "has": {k: PARTS[test](d, now) if test in PARTS else subprocess.run(["bash", "-c", test], capture_output=True).returncode == 0 for k, test in d["tests"].items()},
            "running": running(), "answers": rpc("JSONRPC.Ping") == "pong", "busy": busy(),
            "addons_answer": addons_answer() if running() else None, "broken": broken_skin_files(d["kodi"]),
            "checked": checked(d["kodi"]), "started": started(),
            "guard_hook": os.path.exists(d.get("scripts", "") + "/aa-kodi-settings-guard.sh"),
            "marks": sorted(marks_found(d["kodi"], d["marks"])), "version": read(d["theme"] + "/VERSION").strip() or None,
            "addons": {a: version(a) for a in ("plugin.video.fenlight", "plugin.video.themoviedb.helper")},
            "fen_used": "plugin.video.fenlight" in read(d["kodi"] + forest_settings.NODES + ".json"),
            "free_gb": {p: shutil.disk_usage(p).free // 10**9 if os.path.isdir(p) else None for p in d["drives"]},
            "sd": card(d["sd"]), "updates": updates and updates.group(1),
            "errors": log_errors(read(d["kodi"] + "/temp/kodi.log")),
            "unpinned": unpinned(d["kodi"]), "copy": os.path.exists(d["kodi"] + "/userdata/last-good/guisettings.xml"),
            "restored": (read(d["kodi"] + "/userdata/last-good/restored.log").strip().splitlines() or [None])[-1],
            "steady": steady() if steady_place(d, now) else None, "crashes": crashes(d) if now["crash_recorder"] else None,
            "games_off": games_off(d["kodi"]) if now["games_button"] else None,
            "accent": accent(d["theme"]), "fen_look": fen_look(d, now["fen_light"])}


def close():
    if not running(): return
    rpc("Application.Quit")
    for signal in (None, "-TERM", "-KILL"):     # Kodi on the Deck can hang at its very last step of exiting
        if signal: subprocess.run(["pkill", signal, "-x", KODI])
        for _ in range(30):
            if not running(): return
            time.sleep(1)
    sys.exit("Kodi did not close: nothing was changed.")


def write(path, data, mode):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "wb") as f: f.write(data)
    os.chmod(path + ".new", mode); os.replace(path + ".new", path)      # whole or not at all


def settings_guard(d, backup):
    r = subprocess.run([sys.executable, d["theme"] + "/kodi_settings_guard.py", d["kodi"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding="utf-8", errors="replace")
    if r.stdout.strip(): print("    " + r.stdout.strip().replace("\n", "\n    "), flush=True)
    if r.returncode: sys.exit("STOPPED at the settings check (exit code %d). Replaced files are in %s" % (r.returncode, backup))


def copy_of(folder, path): return folder + "/" + path.replace(":", "").lstrip("/")          # where a backup has this file


def new_backup(d, name):
    folder = d["backups"] + time.strftime("/%s-%%Y-%%m-%%d-%%H%%M%%S" % name)
    while os.path.exists(folder): folder += "-2"        # two in one second
    os.makedirs(folder, mode=0o700); return folder


# settings that the steps change and keep no copy of
CHANGED = {"skin": ("revertselectedtext", "defaultuser.revertselectedtext", "focuscolor.name", "gradientcolor.name", "watchedprogresscolor.name", "defaultuser.focuscolor.name",
                    "defaultuser.gradientcolor.name", "defaultuser.watchedprogresscolor.name", "furniture.enablecolourratings", "customrating.enablepremierestatusdates", "Shortcuts.RebuildDateTime"),
           "kodi": ("filelists.allowfiledeletion", "videolibrary.updateonstartup", "videolibrary.backgroundupdate")}


def note_before(d, skin):
    """writes them down for --remove (forest_remove.py), each as the line it is or "". Only on a device without the theme: later they are the theme's"""
    path = d["theme"] + "/before.json"
    if 'id="ForestBloom"' in skin or os.path.exists(path): return
    line = lambda said, sid: (re.search(r'[ \t]*<setting id="%s"[^>]*?(?:/>|(?<!/)>[^<]*</setting>)\r?\n?' % re.escape(sid), said, re.I) or [""])[0]
    gui = read(d["kodi"] + "/userdata/guisettings.xml")
    write(path, json.dumps({name: {sid: line(said, sid) for sid in CHANGED[name]} for name, said in (("skin", skin), ("kodi", gui))}, indent=1).encode(), 0o600)


def note_pins(d, new):
    path = d["theme"] + "/before.json"; said = forest_settings.load(path)
    if new: write(path, json.dumps(dict(said, pinned=sorted({*said.get("pinned", []), *new})), indent=1).encode(), 0o600)


def install(d):
    settings = d["kodi"] + "/userdata/addon_data/skin.arctic.fuse.2/settings.xml"
    if not os.path.exists(settings): sys.exit("Arctic Fuse 2 has no settings yet: start Kodi with it once, then install. Nothing was changed.")
    why = busy()
    if why: sys.exit("Not installed: %s. Nothing was changed." % why)
    close()
    # the menu scripts keep no copy of what they change, so the skin's menu files go into the backup too
    backup = new_backup(d, "theme")
    menus = glob.glob(d["kodi"] + "/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2/*.json")
    # what a setting has switched off: a file goes only if it is the theme's own
    gone = [p for p, what in d.get("remove", {}).items() if ours(d, p, what)]
    for path in [p for p in d["files"] if os.path.exists(p)] + menus + [settings] + gone + [p for p in forest_settings.places(d["theme"]) if os.path.exists(p)]:
        copy = copy_of(backup, path)
        os.makedirs(os.path.dirname(copy), exist_ok=True); shutil.copy2(path, copy)
    print("backup:", backup, flush=True)
    # before any file is copied: an installation from before there were settings goes on as it is
    try: kept = forest_settings.migrate(d)
    except OSError as e: sys.exit("STOPPED: the settings could not be written down (%s). Nothing of the theme was changed." % e)
    if kept:
        print("written down in %s, as this device has it now: %s"
              % (forest_settings.places(d["theme"])[0], ", ".join("%s %s" % (k, forest_settings.shown(v)) for k, v in kept.items())), flush=True)
    for name, value in d.get("set", {}).items(): forest_settings.put(name, value, d["theme"]); print("%s: %s" % (name, forest_settings.shown(value)), flush=True)
    for path in gone: os.remove(path); print("switched off, removed:", path, flush=True)
    version = d["theme"] + "/VERSION"       # gone until all is done, so it only names a complete install
    if os.path.exists(version): os.remove(version)
    try:
        for path, (data, mode) in d["files"].items(): write(path, base64.b64decode(data), mode)
    except OSError as e: sys.exit("STOPPED while copying: %s. Some files are new and some are not: run the install again. Replaced files are in %s" % (e, backup))
    print("copied: %d files" % len(d["files"]), flush=True)
    settings_guard(d, backup)      # a hung Kodi is stopped hard (close), and that can cut a settings file short like a crash does
    # the skin switch the theme hangs on; Kodi has no screen for it
    with open(settings, encoding="utf-8", newline="") as f: old = f.read()
    note_before(d, old)
    new = re.sub(r'(<setting id="ForestBloom" type="bool">)[^<]*', r"\g<1>true", old)
    if 'id="ForestBloom"' not in old: new = old.replace("</settings>", '    <setting id="ForestBloom" type="bool">true</setting>\n</settings>')
    if new != old: write(settings, new.encode("utf-8"), 0o644); print("skin switch ForestBloom: on", flush=True)
    for name, command, marks in d["steps"]:
        print("run:", name, flush=True)
        r = subprocess.run(["bash", "-c", command], env=dict(os.environ, KODI_DIR=d["kodi"], KODI_THEME=d["theme"]),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        if r.stdout.strip(): print("    " + r.stdout.strip().replace("\n", "\n    "), flush=True)
        # the patch scripts end with 0 even when they leave a file alone, so their marks decide
        missing = sorted(set(marks) - marks_found(d["kodi"], marks)) if marks else []      # no marks: nothing to read the files for
        # TMDb Helper's own code is another matter: one with other code is no reason to leave the theme half done
        helper = re.search(r'<addon\b[^>]*?\sversion="([^"]+)"', read(d["kodi"] + "/addons/plugin.video.themoviedb.helper/addon.xml"))
        others = d.get("others", {}) if helper and not helper[1].startswith(d.get("made_for", "")) else {}
        extra = [m for m in missing if m in others]
        missing = [m for m in missing if m not in others]
        if extra: print("    note: left out, as this version of TMDb Helper has other code: " + ", ".join(others[m] for m in extra), flush=True)
        if r.returncode or missing:
            sys.exit("STOPPED at %s: %s. The steps after it did not run. Replaced files are in %s" % (
                name, "exit code %d" % r.returncode if r.returncode else "its patch is not in the skin (%s)" % ", ".join(missing), backup))
    settings_guard(d, backup)      # again: the copies now hold what the steps set
    pinned = pin(d["kodi"])
    note_pins(d, pinned)
    if pinned: print("auto-update off for: " + ", ".join(pinned), flush=True)
    if pinned is None:
        print("note: auto-update of the patched add-ons could not be switched off (Kodi's add-on database was not found or is in use); the health check shows it", flush=True)
    enabled = {a: enable(d["kodi"], a) for a in ADDONS}; new, failed = ([a for a, on in enabled.items() if on is wanted] for wanted in (True, None))
    if new: print("switched on: " + ", ".join(new), flush=True)
    if failed:
        print("note: %s could not be switched on (Kodi's add-on database was not found or is in use); switch it on in Kodi: Add-ons, My add-ons" % ", ".join(failed), flush=True)
    # last, so that the copies and the switches above are in place whatever this finds; VERSION stays away
    broken = broken_skin_files(d["kodi"])
    if broken:
        sys.exit("STOPPED after the steps: these skin files are not valid XML: %s. Put the skin's own files back (docs/troubleshooting.md, A skin file is not valid). Replaced files are in %s"
                 % (", ".join(broken), backup))
    if d.get("health"):     # for the weekly check on the box (health_weekly.py): what this install put there
        left = dict(d["health"], device={k: d[k] for k in ("device", "kodi", "theme", "scripts", "drives", "sd") if k in d})
        write(d["theme"] + "/health.json", json.dumps(left, sort_keys=True).encode(), 0o644)
        for name in ("health-notice", "health-checked"):      # what an earlier check found is not said after this install; the next check comes within the hour
            if os.path.exists(WEEKLY + "/" + name): os.remove(WEEKLY + "/" + name)
    write(version, (d["version"] + "\n").encode(), 0o644)
    print("Installed %s. Start Kodi again. What you like otherwise, menu sounds too, is in Kodi: Settings, Forest" % d["version"])


if "DATA" in globals():
    if DATA["do"] == "look": print(json.dumps(look(DATA)))
    elif DATA["do"] == "home": print(json.dumps(os.path.expanduser("~")))
    elif DATA["do"] == "settings": print(forest_settings.listing(forest_settings.values(DATA), DATA["device"]))
    elif DATA["do"] == "set":
        forest_settings.migrate(DATA)
        for name, value in DATA["set"].items(): forest_settings.put(name, value, DATA["theme"])
    elif DATA["do"] == "remove": import forest_remove; forest_remove.main(DATA, sys.modules[__name__])
    else: install(DATA)
