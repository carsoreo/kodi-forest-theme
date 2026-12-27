"""Puts the theme on a device, or looks at what is there. Needs Python 3 with Pillow, and ssh with a key: under the names "tv" and
"deck", or to the address you give.

    python install.py tv              install or update (closes Kodi; refuses while something plays)
    python install.py tv --dry-run    show what would be copied and run; changes nothing
    python install.py tv --check      health check; changes nothing
    python install.py tv --accent blue    install in another colour than green: forest, teal, blue, violet, rose, red, amber,
                                      slate, or your own as "#2A5FB0"
    python install.py tv --settings   every setting: what it is, what it means and what it can be
    python install.py tv --set clock 24    change one; "default" takes it back
    python install.py tv --remove     takes the whole theme off again; with --dry-run behind it, it only says what it would do

With --host root@192.168.1.20 at the end of any of these the device is asked there. Use "deck" for the mobile device. Running it again
is safe. docs/installation.md has the details."""
import base64, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "night")]
import accent, forest_settings, health_check

SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "LogLevel=ERROR"]
TV = "/userdata/system"
HOSTS = {}              # device: where ssh finds it, when that is not under its own name (--host)


def mobile(home):
    return {"device": "deck", "kodi": home + "/.var/app/tv.kodi.Kodi/data", "theme": home + "/.var/app/tv.kodi.Kodi/data/kodi-theme",
            "scripts": home + "/.local/share/kodi-forest", "backups": home + "/.local/share/kodi-forest/backups",
            "drives": [home, home + "/Videos/Movies"], "sd": home + "/Videos/Movies"}      # sd: the folder that may be on a memory card


DEVICES = {
    "tv": {"device": "tv", "kodi": TV + "/.kodi", "theme": TV + "/kodi-theme", "scripts": TV + "/scripts", "backups": TV + "/kodi-backups",
           "drives": ["/userdata"], "sd": None},
    "deck": mobile("/home/deck"),        # settle() asks the device where its home folder is
}
GRAPHICS = {"browse": "browse-art/out", "empty": "empty-art", "info": "info-graphics/out", "player": "player-art"}
# the patch scripts in the order they run; on the TV Batocera runs them at every start of Kodi, by name, from version 44 on as the folder lists them
PATCHES = {"tv": ["forest-bloom-kodi.sh", "kodi-film-page.sh", "kodi-player-theme.sh", "kodi-polish.sh", "kodi-tabs-five.sh", "kodi-tabs-games.sh",
                  "kodi-text-motion.sh", "tmdbh-small-fixes.sh", "tmdbh-trakt-pages-fix.sh"],
           "deck": ["deck/kodi-deck-skin/deck-kodi-tabs-six.sh", "deck/kodi-deck-skin/deck-kodi-player-theme.sh",
                    "deck/kodi-deck-skin/deck-kodi-polish.sh", "kodi-film-page.sh", "kodi-text-motion.sh", "tmdbh-small-fixes.sh",
                    "tmdbh-trakt-pages-fix.sh"]}


STEADY = "/.local/lib/python3.12/site-packages/usercustomize.py"      # Python runs it by itself: no frozen starts of Kodi
NIGHT = {"tv": "night/kodi-night.sh", "deck": "deck/kodi-deck-skin/kodi-night.sh"}


def tests(device):
    """parts that not every device can have: {name: (shell test on the device, what to say when it fails)}"""
    d = DEVICES[device]; menu = d["kodi"] + "/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2/skinvariables-shortcut-1101menu"
    out = {"night": ("[ -f %s/userdata/guisettings.xml.pre-night ]" % d["kodi"], None),
           "keymap": ("keymap", None), "second_map": ("second_map", None),       # is that place free, or the file there one of the theme's?
           "rows": ("[ -f %s.json ] && grep -rqs tmdb_movies_on_this_day %s/addons/plugin.video.fenlight --include=*.py" % (menu, d["kodi"]),
                    "Home rows left out: they need a set-up Home menu and a build of Fen Light that has these lists"),
           "fen_there": ("[ -f %s/fenlight/look.py ]" % d["theme"], None),
           "browse": ("browse", "Browse tab left out: it needs Fen Light and a Home tab named Browse")}      # a word alone: PARTS in on_device.py
    if device == "deck": return out
    enabled = "batocera-services list | grep -q '^%s;\\*'"
    return dict(out,
        home=("home", None), home_ours=("[ -f %s.json.forest-home ]" % menu, None), fen=("[ -f %s/addons/plugin.video.fenlight/addon.xml ]" % d["kodi"], None),
        fen_rows=("grep -rqs tmdb_movies_on_this_day %s/addons/plugin.video.fenlight --include=*.py" % d["kodi"], None),
        steady_place=("steady_place", "Steady start left out: there is a usercustomize.py of your own (docs/safeguards.md)"),
        genres=("genres", "genre menus left out: the Movies and TV Shows tabs have none (docs/installation.md)"),
        health_weekly=(enabled % "health_weekly", None),
        crash_record=(enabled % "crash_record", None))


def night_art():
    """the Forest night graphics, made from the ones in this repository: {path in the theme folder: bytes}"""
    with tempfile.TemporaryDirectory() as tmp:
        src, out = pathlib.Path(tmp, "theme"), pathlib.Path(tmp, "night")
        for name, folder in GRAPHICS.items(): shutil.copytree(ROOT / folder, src / name)
        r = subprocess.run([sys.executable, str(ROOT / "night/recolor_art.py"), str(src), str(out)], capture_output=True, text=True)
        if r.returncode: sys.exit("The graphics could not be made (is Pillow installed? python -m pip install pillow):\n" + r.stderr[-400:])
        return {p.relative_to(out).as_posix(): p.read_bytes() for p in out.rglob("*") if p.is_file()}


# what a setting switches off: its name, and the part of tests() it belongs to
SWITCHES = {"home_menu": "home", "rows": "rows", "tiles": "browse", "genre_folders": "genres", "games_button": None, "stop_prompt": None, "steady_start": None,
            "weekly_check": None, "crash_recorder": None}


def chosen(has, now):
    """what is on the device, less what its settings switch off"""
    out = dict(has)
    for name, part in SWITCHES.items():
        on = bool(now.get(name, True))
        if not part: out[name] = on; continue
        out[part] = has.get(part) and on
        if part == "genres": out["genres_back"] = has.get(part) and not on      # its script puts the entries back
        if part == "home": out["home_back"] = has.get("home_ours") and not on
    out["fen_light"] = bool(now.get("fen_light"))          # this one is off until somebody wants it
    if out.get("home_back"): out.update(browse=False, rows=False, genres=False); return out          # there is no menu left for them
    if out.get("home") and has.get("fen"):          # the new Home brings its tab along, so its tiles and rows go in with it and not only the next time
        out["browse"], out["rows"] = bool(now.get("tiles", True)), bool(has.get("fen_rows")) and bool(now.get("rows", True))
    if now.get("tidy_home") and not out.get("home"): out["rows"] = has.get("rows")          # the same script tidies, and it adds no rows when they are off
    return out


def off(part, now): return any(p == part and not now.get(name, True) for name, p in SWITCHES.items())
def patched(script, has): return has.get("games_button", True) or pathlib.Path(script).name != "kodi-tabs-games.sh"


def files(device, has, art):
    """every file the theme puts on the device: {path there: bytes}. VERSION is not in it: it is written when all is done"""
    d = DEVICES[device]; theme, scripts = d["theme"] + "/", d["scripts"] + "/"; out = {}
    def add(to, *paths):
        for p in paths: out[to + p.name] = p.read_bytes()
    def folder(to, src):
        for p in src.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts: out[to + p.relative_to(src).as_posix()] = p.read_bytes()
    add(theme, *(ROOT / n for n in ("Forest bloom.xml", "art-card-mask.png", "art-cover-mask.png", "shade.png", "confirm_stop.py", "tools/kodi_settings_guard.py",
                                    "tools/forest_settings.py", "tools/forest_start.py", "tools/forest_restart.py", "night/accent.py")))
    folder(d["kodi"] + "/addons/script.forest.settings/", ROOT / "script.forest.settings"); folder(d["kodi"] + "/addons/", ROOT / "sounds")
    add(theme + "fonts/", *(ROOT / "fonts").glob("*.ttf"), ROOT / "fonts/OFL.txt")
    folder(theme + "stop-prompt/", ROOT / "stop-prompt")
    # with Forest night on, the live graphics are its own; the originals then belong where its undo looks for them
    for name, src in GRAPHICS.items(): folder(theme + ("pre-night-art/" if has["night"] else "") + name + "/", ROOT / src)
    for name, data in art.items(): out[theme + "night-art/" + name] = data
    # for the settings page, when the prompt is switched on there
    out[theme + "joystick.xml"] = (ROOT / "joystick.xml").read_bytes().replace(DEVICES["tv"]["theme"].encode(), d["theme"].encode())
    # a controller map of your own stays, and wins where both name a button: Kodi reads the maps by name, the last one counts
    place = "joystick.xml" if has.get("keymap", True) else "forest-joystick.xml" if has.get("second_map", True) else None
    if has.get("stop_prompt", True) and place: out[d["kodi"] + "/userdata/keymaps/" + place] = out[theme + "joystick.xml"]
    if has.get("fen_light"):
        folder(theme + "fenlight/", ROOT / "fenlight")
        for name in ("known.py", "make_art.py"): out.pop(theme + "fenlight/" + name)          # for the computer only
    if device == "deck":
        # beside Kodi's own files too: the page runs them there, and Kodi's sandbox may not see the scripts folder
        add(theme, *(ROOT / n for n in ("deck/kodi-deck-skin/kodi-night.sh", "deck/kodi-deck-skin/deck-kodi-polish.sh", "kodi-text-motion.sh",
                                        "tmdbh-small-fixes.sh", "kodi_home_rows.py", "browse-art/browse_menu.py")))
        add(scripts, *(ROOT / "deck/kodi-deck-skin").glob("*.sh"),
            ROOT / "tmdbh-small-fixes.sh", ROOT / "tmdbh-trakt-pages-fix.sh", ROOT / "kodi-film-page.sh", ROOT / "kodi-text-motion.sh", ROOT / "kodi_home_rows.py", ROOT / "browse-art/browse_menu.py")
        return out
    add(theme, *(ROOT / n for n in ("night/kodi-night.sh", "home_menu.py", "genre_folders.py", "kodi_home_rows.py", "browse-art/browse_menu.py",
                                    "tools/kodi_notices.py",
                                    "tools/health_weekly.py", "tools/health_check.py", "tools/on_device.py", "tools/kodi_crash.py")))
    left = () if has.get("fen_light") else ("fenlight-look.sh",)
    add(scripts, *(p for p in ROOT.glob("*.sh") if p.name not in left), ROOT / "night/zz-kodi-night.sh")
    if has.get("steady_start", True) and has.get("steady_place", True): out[TV + STEADY] = (ROOT / "tools/usercustomize.py").read_bytes()
    add(TV + "/services/", ROOT / "health_weekly", ROOT / "crash_record")
    folder(d["kodi"] + "/addons/screensaver.forestbloom/", ROOT / "screensaver.forestbloom")
    folder(d["kodi"] + "/addons/script.forest.games/", ROOT / "script.forest.games")
    return out


def steps(device, has):
    """what runs on the device after the copying, in order: (name, command, marks it must leave)"""
    d = DEVICES[device]
    marks = lambda script: sorted(health_check.marks((ROOT / script).read_text("utf-8")))
    out = [(pathlib.Path(p).name, "bash %s/%s manual" % (d["scripts"], pathlib.Path(p).name), marks(p) if patched(p, has) else []) for p in PATCHES[device]]
    out.append(("forest_start.py", "python3 $KODI_THEME/forest_start.py $KODI_DIR $KODI_THEME", []))
    out.append(("kodi-night.sh", "bash %s/kodi-night.sh $KODI_DIR $KODI_THEME %s" % (
        d["scripts"] if device == "deck" else d["theme"], "refresh" if has["night"] else "apply"), marks(NIGHT[device])))
    fen = "python3 $KODI_THEME/fenlight/look.py "
    if has.get("fen_light"): out.append(("fenlight/look.py", fen + "apply || true", []))          # what it says is printed; the theme does not wait for it
    elif has.get("fen_there"): out.append(("fenlight/look.py", fen + "undo && rm -rf $KODI_THEME/fenlight %s/fenlight-look.sh || true" % d["scripts"], []))
    run = lambda name, *needs: out.extend([(name, "cd %s && python3 %s" % (d["scripts"] if device == "deck" else d["theme"], name), [])] if all(has[n] for n in needs) else [])
    if device == "tv" and (has["genres"] or has.get("genres_back")): run("genre_folders.py")
    if has.get("home") or has.get("home_back"): out.append(("home_menu.py", "cd %s && python3 home_menu.py" % d["theme"], []))
    run("browse_menu.py", "browse")
    run("kodi_home_rows.py", "rows")
    if device == "tv":
        for name, ready in (("health_weekly", has.get("weekly_check", True)), ("crash_record", has.get("crash_recorder", True))):
            if not ready and has[name]:
                out.append(("service %s off" % name, "batocera-services stop %s; batocera-services disable %s" % (name, name), []))
            if ready and not has[name]: out.append(("service " + name, "batocera-services enable %s && batocera-services start %s" % (name, name), []))
    return out


def health(device, has, art, version):
    """what the weekly check on the TV box holds the box against (tools/health_weekly.py): the version, the tests, each
    script's marks, and the hash of every theme file with Forest night on and with it off, as it can be switched there"""
    marks = {p: sorted(health_check.marks((ROOT / p).read_text("utf-8"))) for p in PATCHES[device] + [NIGHT[device]] if patched(p, has)}
    hashes = lambda wanted: {p: hashlib.sha256(data).hexdigest() for p, data in sorted(wanted.items())}
    live = {DEVICES[device]["theme"] + "/" + name: data for name, data in art.items()}
    return {"version": version, "tests": {k: v[0] for k, v in tests(device).items()}, "marks": marks,
            "files": {"night": hashes(dict(files(device, dict(has, night=True), art), **live)), "day": hashes(files(device, dict(has, night=False), art))}}


def remote(device, capture=True, **data):
    """runs tools/on_device.py on the device with this data. It goes over ssh as bytes, so line endings stay as they are"""
    along = {n: (ROOT / p).read_text("utf-8") for n, p in (("accent", "night/accent.py"), ("forest_settings", "tools/forest_settings.py"),
                                                          *([("forest_remove", "tools/forest_remove.py")] if data["do"] == "remove" else []))}       # the device may not have them yet
    code = ("import sys, types\nDATA = %r\nfor name, text in %r.items():\n    module = sys.modules[name] = types.ModuleType(name); module.__file__ = DATA['theme'] + '/' + name + '.py'\n"
            "    exec(text, module.__dict__)\n" % (dict(DEVICES[device], **data), along) + (ROOT / "tools/on_device.py").read_text("utf-8"))
    r = subprocess.run(SSH + [HOSTS.get(device, device), "python3 -"], input=code.encode("utf-8"), stdout=subprocess.PIPE if capture else None)
    if r.returncode == 255: sys.exit("Cannot reach %s over ssh, or the connection broke. Is it on and awake?%s" % (
        HOSTS.get(device, device), {"install": " If it broke during the install, some files are new and some are not: run the same command again.",
                                                "remove": " If it broke while removing, run the same command again."}.get(data["do"], "")))
    if r.returncode: sys.exit(r.returncode)
    return json.loads(r.stdout.strip().splitlines()[-1]) if capture else None      # the last line: a login may greet first


def settle(device):
    """the mobile device's folders are in the home folder of whoever uses it"""
    home = remote(device, do="home") if device == "deck" else None
    if home: DEVICES[device] = mobile(home)


def change(device, name, value):
    """one setting, without an install"""
    settle(device); remote(device, capture=False, do="set", set={name: value})
    late = forest_settings.ALL[name][3] == "start" and device == "deck"
    print("%s: %s, %s" % (name, forest_settings.shown(value), "after the next install" if late else forest_settings.when(name)))


def main(device, mode=None, colour=None):
    settle(device)
    version = (ROOT / "VERSION").read_text("utf-8").strip()
    art = night_art(); parts = tests(device)
    # asked for both cases, as only the answer says whether Forest night is on
    both = [files(device, dict(dict.fromkeys(parts, night), fen_light=True), art) for night in (True, False)]
    live = {DEVICES[device]["theme"] + "/" + name: data for name, data in art.items()}
    marks = {p: health_check.marks((ROOT / p).read_text("utf-8")) for p in PATCHES[device] + [NIGHT[device]]}
    seen = remote(device, do="look",
                  paths=sorted({*both[0], *both[1], *live, *((TV + STEADY,) if device == "tv" else ()),
                                DEVICES[device]["kodi"] + "/userdata/keymaps/forest-joystick.xml"}), tests={k: v[0] for k, v in parts.items()},
                  marks=sorted(set().union(*marks.values())),
                  removable={**{DEVICES[device]["kodi"] + "/userdata/keymaps/" + n: "keymap" for n in ("joystick.xml", "forest-joystick.xml")},
                             **({TV + STEADY: "starter"} if device == "tv" else {})})
    now = seen.get("settings", {}); has = chosen(seen["has"], now); want = files(device, has, art)
    marks = {p: found for p, found in marks.items() if patched(p, has)}
    differs = lambda wanted: {p: seen["hashes"][p] for p, data in sorted(wanted.items()) if seen["hashes"][p] != hashlib.sha256(data).hexdigest()}
    if mode == "--check":
        sys.exit(health_check.show(health_check.report(seen, marks, differs(dict(want, **(live if has["night"] else {}))), version)))
    changed, todo = differs(want), steps(device, has)
    for name, (_, note) in parts.items():
        if note and not has[name] and not off(name, now): print("note: " + note)
    kodi = DEVICES[device]["kodi"] + "/userdata/keymaps/"; remove = {}
    if not has["stop_prompt"]: remove.update({kodi + n: "keymap" for n in ("joystick.xml", "forest-joystick.xml")})
    if device == "tv" and not has["steady_start"]: remove[TV + STEADY] = "starter"
    if mode == "--dry-run":
        print("%s has version %s, this is %s" % (device, seen["version"] or "unknown (not installed with install.py)", version))
        for p, old in changed.items(): print("would %s %s" % ("replace" if old else "add", p))
        if seen.get("kept"):
            print("would write down what this device does now, so that it goes on: " + ", ".join("%s %s" % (k, forest_settings.shown(v)) for k, v in seen["kept"].items()))
        for p in seen.get("removable", []):
            if p in remove: print("would remove %s (switched off)" % p)
        print("%d files differ, %d are the same" % (len(changed), len(want) - len(changed)))
        for name, command, need in todo:
            gone = sorted(set(need) - set(seen["marks"]))
            print("would run %s%s" % (command, "   <- its patch is not in yet: " + ", ".join(gone) if gone else ""))
        print("would refuse now: %s" % seen["busy"] if seen["busy"] else "would close Kodi first" if seen["running"] else "Kodi is closed")
        return print("Dry run: nothing was changed.")
    remote(device, capture=False, do="install", version=version, steps=todo, others=health_check.OTHERS, made_for=health_check.MADE_FOR,
           health=health(device, has, art, version) if device == "tv" else None, set={"accent": accent.name(colour)} if colour else {}, remove=remove,
           files={p: (base64.b64encode(want[p]).decode(), 0o755 if p.endswith(".sh") or "/services/" in p else 0o644) for p in changed})


MADE_ART = ("player/ring-track.png", "player/ring-arc.png", "forest-bloom-flat.jpg")          # by night/recolor_art.py, beside the ones it paints


def names(device):
    """every file that the theme can have put on the device, whatever is switched on there. Two are known by their content and not by their name
    (on_device.py): controller maps and usercustomize.py"""
    parts = dict.fromkeys(tests(device), True); d = DEVICES[device]
    both = [files(device, dict(parts, night=night, fen_light=True), {}) for night in (True, False)]
    return sorted({p for p in {*both[0], *both[1], *(d["theme"] + "/" + n for n in MADE_ART)} if "/keymaps/" not in p and not p.endswith("/usercustomize.py")})


def remove(device, dry):
    """takes the theme off. What it knows about the device is what tools/forest_remove.py finds there"""
    settle(device); programs = ("genre_folders.py", "home_menu.py", "kodi_home_rows.py", "browse-art/browse_menu.py")
    remote(device, capture=False, do="remove", dry=dry, ours=names(device), programs={pathlib.Path(p).name: (ROOT / p).read_text("utf-8") for p in programs})


def command(args):
    args = list(args); device = args.pop(0) if args else None
    if device not in DEVICES: sys.exit(__doc__)
    if len(args) > 1 and args[-2] == "--host":
        if not re.fullmatch(r"[\w.@:%\[\]-]+", args[-1]) or args[-1].startswith("-"): sys.exit("no address: " + args[-1])
        HOSTS[device] = args[-1]; args = args[:-2]
    if args in ([], ["--dry-run"], ["--check"]): return main(device, *args)
    if args in (["--remove"], ["--remove", "--dry-run"], ["--dry-run", "--remove"]): return remove(device, len(args) == 2)
    if args == ["--settings"]: settle(device); return remote(device, capture=False, do="settings")
    if len(args) == 2 and args[0] == "--accent" and accent.colour(args[1]): return main(device, colour=accent.colour(args[1]))
    if len(args) != 3 or args[0] != "--set": sys.exit(__doc__)
    value, wrong = forest_settings.check(*args[1:]); where = forest_settings.ALL.get(args[1], (None, None, "both"))[2]
    if wrong: sys.exit(wrong)
    if where not in ("both", device): sys.exit("%s is a setting of the %s" % (args[1], "TV" if where == "tv" else "mobile device"))
    change(device, args[1], value)


if __name__ == "__main__": command(sys.argv[1:])
