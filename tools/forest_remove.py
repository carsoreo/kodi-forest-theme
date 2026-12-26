"""The part of install.py that takes the theme off a device: python install.py tv --remove. It is sent over ssh behind on_device.py.

First it works out what has to change, on copies in a temporary folder: that is all --remove --dry-run does. Then it keeps a copy of every file it
will change or delete, and only then changes them, each one whole. What it does is all in here and not left to the theme's scripts on the device, as
those can be older or half gone. Broken off, or run again, it goes on with what is left.

Files of the skin, TMDb Helper and Fen Light: the original that the scripts saved beside a file goes back, byte for byte (originals()).
Settings: a value goes back when it is still the theme's. Menus: what the theme added goes, what somebody changed or made stays.
What stays, and says so: forest.json, which other projects of Forest read too and which a later install finds again; files in the theme folder that
are not the theme's; whatever something that stays still points at; and every backup."""
import ast, collections, contextlib, glob, io, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time, types, zipfile
import xml.etree.ElementTree as ET
from urllib.parse import quote
import accent, forest_settings

SKIN, HELPER, FEN = "skin.arctic.fuse.2", "plugin.video.themoviedb.helper", "plugin.video.fenlight"
NAMES = {SKIN: "the skin", HELPER: "TMDb Helper", FEN: "Fen Light"}
# add-on: (what the scripts add to the name of a saved original, what is in every file they have changed)
SAVED = {SKIN: ("orig|pre-(?:player|polish|tabs5|games|episodes|ways|page|night|six)", rb"(?i)forest|kodi-theme|deck-tabs6|progress-nib\.png</texturebg><midtexture colordiffuse=|\.Season,S,\]"),          # the last two: changes that leave no name
         HELPER: ("pre-(?:polish|pages|guard)", rb"forest-bloom"), FEN: ("pre-forest", rb"forest-fenlight")}
MARKED = re.compile(rb"forest-(?:bloom|ways|room|page|night-startup|fenlight)|/kodi-theme/|deck-tabs6")
# files of the theme's own in there
ADDED = {SKIN: ("1080i/Custom_1188_Forest_FadeUp.xml", "1080i/Includes_Forest.xml", "1080i/Includes_Forest_Large.xml", "1080i/Includes_Forest_Less.xml",
                "fonts/ForestInter-Bold.ttf", "fonts/ForestInter-Regular.ttf", "fonts/ForestInter-Light.ttf", "colors/Forest bloom.xml", "colors/Forest night.xml"),
         HELPER: (".forest-old-pictures",), FEN: ("resources/lib/windows/forest_look.py", "resources/skins/Default/media/forest_look")}
WORDS = "language/resource.language.en_gb/strings.po"          # changed without a copy: these two lines
TOLD = ((b'msgid "Discover movies and TV shows on TMDb."', b'msgid "Discover movies and tvshows on TMDb."'),
        (b'msgid "Search for movies$COMMA TV shows$COMMA and more."', b'msgid "Search for movies$COMMA tvshows$COMMA and more."'))
SERVICES = ("hdmi_keepalive", "log_cap", "health_weekly", "crash_record")
# what the theme writes into its own folder on the device
MADE = ("VERSION", "health.json", "before.json", "settings-since", "region-was.json", "others-was.json", "genres-were.json", "later.json", "es-volume", "es-volume.tmp",
        "kodi-volume-on", "accent-used.json", "Forest night.xml", "forest.json.lock")
FOLDERS = ("night-art", "pre-night-art", "accent-art", "fenlight", "__pycache__")          # nothing in them is anybody else's
# the settings as they are without the theme: then forest_settings.py puts back what it has changed in Kodi's files
WITHOUT = {"clock": "auto", "temperature": "auto", "sounds": "off", "motion": "full", "text": "normal", "english": "auto", "trakt_notice": True, "genre_folders": False}
COLOURS = ("focuscolor.name", "gradientcolor.name", "watchedprogresscolor.name")           # what kodi-night.sh sets in the skin
OFF = ("furniture.enablecolourratings", "customrating.enablepremierestatusdates")
BUILT = "Shortcuts.RebuildDateTime"          # the skin builds its menus anew when this has changed


def read(path):
    try:
        with open(path, "rb") as f: return f.read()
    except OSError: return None


def inside(folder, names="*"): return sorted(p.replace(os.sep, "/") for p in glob.glob(glob.escape(folder) + "/" + names))
def text(path): return (read(path) or b"").decode("utf-8", "surrogateescape")
def load(path):
    try: return json.loads(text(path))
    except ValueError: return None


# ---- one line of a settings file of Kodi's or the skin's

def line(said, sid):
    m = re.search(r'[ \t]*<setting id="%s"[^>]*?(?:/>|(?<!/)>[^<]*</setting>)\r?\n?' % re.escape(sid), said, re.I); return m.group() if m else ""


def value(said, sid): return re.sub(r"<[^>]*>", "", line(said, sid)).strip()


def put(said, sid, new):
    """new: the whole line, "" for none"""
    old = line(said, sid)
    return said.replace(old, new, 1) if old else said.replace("</settings>", new + "</settings>") if new else said


class Plan:
    """what will be done, and nothing of it done yet"""
    def __init__(self, d, here):
        self.d, self.here, self.kodi, self.theme, self.user = d, here, d["kodi"], d["theme"], d["kodi"] + "/userdata"
        self.write, self.gone, self.away, self.run = {}, [], [], []         # {file: (bytes, the file whose date and rights it gets)}, paths, folders to put to the copies, commands
        self.back, self.stuck = collections.Counter(), {}                    # {add-on: files that go back}, {add-on: files without an original}
        self.said, self.left, self.pins = [], [], []
        self.before = forest_settings.load(self.theme + "/before.json")         # on_device.py wrote it at the first install

    def drop(self, *paths): self.gone += [p for p in paths if os.path.lexists(p) and p not in self.gone]
    def after(self, path): return self.write[path][0] if path in self.write else None if path in self.gone else read(path)
    def set(self, path, data):
        if data != read(path): self.write[path] = (data, path)

    def anything(self): return bool(self.write or self.gone or self.away or self.run or self.pins)


# ---- the skin, TMDb Helper, Fen Light

def zipped(kodi, addon):
    """the zip that Kodi downloaded, if it is of the version that is installed: Kodi keeps the last ones"""
    version = lambda said: (re.search(rb'<addon\b[^>]*?\sversion="([^"]+)"', said or b"") or [b"", b""])[1]
    now = version(read("%s/addons/%s/addon.xml" % (kodi, addon)))
    try:
        found = zipfile.ZipFile("%s/addons/packages/%s-%s.zip" % (kodi, addon, now.decode()))
        if now and version(found.read(addon + "/addon.xml")) == now: return found
        found.close()
    except (OSError, KeyError, ValueError, zipfile.BadZipFile): pass


def nearest(now, originals):
    """of several originals the one that this file was made from: it has the fewest lines that the file lacks, and then the most that it has. When a newer
    skin was copied over the old one by hand, an original of the old version can still lie beside the new one"""
    lines = lambda data: collections.Counter(l.strip() for l in data.splitlines()); have = lines(now)
    return min(originals, key=lambda data: (sum((lines(data) - have).values()), -sum((lines(data) & have).values())))


def whole(path, data):
    if not data: return False
    if not path.endswith(".xml"): return True
    try: ET.fromstring(data); return True
    except (ET.ParseError, LookupError, ValueError): return False


def repainted(now, was, colours):
    """is this the original with nothing but colours changed, to the theme's?"""
    plain = lambda data: re.sub(rb"[0-9A-Fa-f]{8}|[0-9A-Fa-f]{6}", b"", data).replace("\u2022".encode(), "\u00b7".encode())
    return now != was and plain(now) == plain(was) and any(c in now.lower() and c not in was.lower() for c in colours)


def originals(plan, addon):
    """every file the scripts have changed becomes the add-on's own again. What tells that a file is changed is what is in it, not that an original
    lies beside it: after an update the file is the add-on's own already and the original is of the older version. Then the file stays"""
    root = "%s/addons/%s/" % (plan.kodi, addon); ends, mark = SAVED[addon]; mark = re.compile(mark); found = {}
    if not os.path.isdir(root) or addon == FEN and os.path.isdir(root + "resources/skins/Default/media/forest_info"): return          # a build with a Forest look of its own
    for folder, folders, names in os.walk(root):
        folders[:] = [f for f in folders if f != "__pycache__"]
        for name in names:
            path = os.path.join(folder, name).replace(os.sep, "/"); m = re.fullmatch(r"(.+?)\.(%s)(\.new)?" % ends, path)
            if m and not (m[2] == "orig" and not re.search(rb'name="(Image_Foreground|Background_Main_Overlay)"', read(path) or b"")):        # another .orig is not ours
                found.setdefault(m[1], []).append((path, m[3])); continue
            rel = path[len(root):]
            if rel in ADDED[addon] or any(rel.startswith(a + "/") for a in ADDED[addon]) or os.path.basename(rel).startswith("script-skinvariables-generator-"): continue
            if name.endswith((".xml", ".py")) and MARKED.search(read(path) or b""): found.setdefault(path, [])          # its original is gone
    colours = [c.encode() for c in ("0f1110", "171918", "232625", "9a9e9c")] + [p[r][1:].lower().encode() for p in [accent.ROLES, *accent.used(plan.theme)] for r in ("area", "ring", "saver")]
    theirs = {read(plan.theme + folder + "/browse/discover.jpg") for folder in ("", "/night-art", "/pre-night-art")} - {None}
    package = zipped(plan.kodi, addon)
    for path, saved in sorted(found.items(), key=lambda f: (f[0].endswith(".jpg"), f[0])):
        now, rel = read(path), path[len(root):]; own = {p: read(p) for p, half in saved if not half}
        own = {p: data for p, data in own.items() if whole(path, data) and not mark.search(data)}
        try: new = package.read(addon + "/" + rel) if package else None
        except (KeyError, zipfile.BadZipFile): new = None
        # two changes leave no mark: the colours of a file that the skin has made, and a picture: that one is the theme's, maybe of an older
        # version, while the add-on's other files are
        changed = now is not None and (mark.search(now) or any(repainted(now, data, colours) for data in own.values())
                                       or rel.endswith(".jpg") and now != new and (now in theirs or own and plan.back[addon]))
        if changed:
            # one original, or several that say the same: that one, with what somebody has changed in it before the theme. Else the add-on's own zip tells
            candidates = list(dict.fromkeys(own.values())); candidates = candidates if len(candidates) == 1 or new is None else [new]
            if not candidates: plan.stuck.setdefault(addon, []).append(path); continue          # what is saved beside it stays too: the scripts would need it
            best = nearest(now, candidates) if len(candidates) > 1 else candidates[0]
            if best != now: plan.write[path] = (best, next((p for p, data in own.items() if data == best), path)); plan.back[addon] += 1
        plan.drop(*(p for p, _ in saved))
    if package: package.close()
    if addon == SKIN and plan.back[SKIN]:
        said = read(root + WORDS) or b""; new = said
        for ours, was in TOLD: new = new.replace(ours, was)
        if new != said: plan.write = {root + WORDS: (new, root + WORDS), **plan.write}; plan.back[SKIN] += 1          # first: that the others are changed is what tells that this one is
    if not plan.stuck.get(addon): plan.drop(*(root + a for a in ADDED[addon]))


# ---- settings and menus, worked out on copies

def first(plan):
    """the skin's settings from before the theme: noted at the first install, else in the backup of that one; "" when neither is there"""
    noted = plan.before.get("skin")
    if isinstance(noted, dict): return "<settings>\n%s</settings>" % "".join(map(str, noted.values()))
    path = "%s/addon_data/%s/settings.xml" % (plan.user, SKIN)
    for folder in installs(plan):
        said = text(plan.here.copy_of(folder, path))
        if said and not line(said, "ForestBloom"): return said
    return ""


def installs(plan): return inside(plan.d["backups"], "theme-2*")          # the backups, the oldest first


def kodi_settings(plan, kodi, theme):
    """Kodi's own, TMDb Helper's notice and the skin's switches"""
    gui, skin = kodi + "/userdata/guisettings.xml", "%s/userdata/addon_data/%s/settings.xml" % (kodi, SKIN); real = plan.user + "/guisettings.xml"
    for change in (forest_settings.region, forest_settings.others, forest_settings.skin): change(kodi, theme)
    said = text(gui); night = value(said, "lookandfeel.skincolors") == "Forest night" or os.path.exists(real + ".pre-night")
    if value(said, "lookandfeel.skincolors") in ("Forest night", "Forest bloom"):
        was = line(text(real + ".pre-night"), "lookandfeel.skincolors")
        said = put(said, "lookandfeel.skincolors", "" if "Forest " in was else was)          # no line: the skin's own colours
    # what somebody chose in Kodi that goes now. Without the line Kodi has its own
    if value(said, "screensaver.mode") == "screensaver.forestbloom": said = put(said, "screensaver.mode", "")
    if value(said, forest_settings.SOUNDS).startswith(forest_settings.UI): said = put(said, forest_settings.SOUNDS, "")
    noted = plan.before.get("kodi") if isinstance(plan.before.get("kodi"), dict) else {}
    if plan.d["device"] == "deck" and os.path.exists(plan.kodi + forest_settings.NODES + ".json.before-downloads"):          # the Downloads tab has switched them on       # the Downloads tab's
        for sid in ("filelists.allowfiledeletion", "videolibrary.updateonstartup", "videolibrary.backgroundupdate"):
            if value(said, sid) != "true": continue
            if not noted and sid.startswith("file"): plan.left.append("Kodi does not let you delete files and does not look for new videos at its start, as is usual. If you had it otherwise before the theme: Settings, Media")
            said = put(said, sid, noted.get(sid, '    <setting id="%s" default="true">false</setting>\n' % sid))
    save(gui, said)
    said = text(skin); was, bloom = first(plan) or text(plan.user + "/addon_data/%s/settings.xml.pre-night" % SKIN), line(said, "ForestBloom")
    ours = {"ff" + p["area"][1:].lower() for p in (accent.ROLES, accent.palette(accent.read()[0]), *accent.used(plan.theme))} | {"ff1f8a4f", "ff166a3c"}       # and of older versions
    for pre in ("", "defaultuser."):
        for sid in COLOURS:
            if value(said, pre + sid).lower() in ours: said = put(said, pre + sid, line(was, pre + sid) if value(was, pre + sid).lower() not in ours else "")
        # light text on the green, dark text without it
        if value(said, pre + "revertselectedtext") == ("true" if night else "false") and (was or night) and bloom:
            said = put(said, pre + "revertselectedtext", line(was, pre + "revertselectedtext"))
        for sid in ("ForestBloom", *(s for s, _ in forest_settings.SWITCHES.values())): said = put(said, pre + sid, "")
    for sid in OFF:
        if night and value(said, sid) == "false": said = put(said, sid, line(was, sid))
    save(skin, said)


def save(path, said):
    if os.path.exists(path):
        with open(path, "wb") as f: f.write(said.encode("utf-8", "surrogateescape"))


def table(program, *names):
    """lists that are written down in one of the theme's programs"""
    found = {n.targets[0].id: n.value for n in ast.parse(program).body if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
    return [ast.literal_eval(found[n]) for n in names]


def rows_of(tab): return tab["widgets"] if isinstance(tab.get("widgets"), list) and all(isinstance(r, dict) for r in tab["widgets"]) else []


def added_row(row):
    """a Home row as kodi_home_rows.py writes it. One with another name, look or length is somebody's own by now"""
    m = re.fullmatch(r"plugin://plugin\.video\.fenlight/\?mode=\w+&name=([^&]*)&action=([^&]+(?:&is_anime_list=true)?)(&picture=.*)?", str(row.get("path")))
    return bool(m and row.get("guid") == "guid-forest-" + re.sub("[^a-z0-9]+", "-", m[2]) and row.get("label") == m[1].replace("+", " ")
                and row.get("widget_limit") == "20" and row.get("widget_style") in ("Landscape", "Poster"))


def names_back(node, was, rename):
    """the names that kodi_home_rows.py wrote in title case, as they were"""
    known = {}
    def walk(x, do):
        for item in x if isinstance(x, list) else [x]:
            if isinstance(item, dict):
                do(item)
                for v in item.values():
                    if isinstance(v, (list, dict)): walk(v, do)
    walk(was, lambda i: known.setdefault(str(i.get("guid") or i.get("path")), i.get("label")))
    def undo(i):
        old = known.get(str(i.get("guid") or i.get("path")))
        if old in rename and rename[old] == i.get("label"): i["label"] = old
    walk(node, undo)


def menus(plan, kodi, theme):
    """the Home menus: the theme's rows, tiles and tabs go. Nobody is left without a Home: the one the theme made goes only while it is as it was
    made, and the skin's own comes back with it"""
    main = kodi + forest_settings.NODES + ".json"; folder = os.path.dirname(main); programs = plan.d["programs"]
    if not os.path.isdir(folder): return
    genres(plan, kodi, theme, folder)
    for path in inside(folder, "*.json.before-home-rows"):
        there, was = load(path[:-len(".before-home-rows")]), load(path)
        if path != main + ".before-home-rows" and there and was: names_back(there, was, *table(programs["kodi_home_rows.py"], "RENAME")); forest_settings.save_menu(path[:-len(".before-home-rows")], there)
    menu = load(main); skin = "%s/userdata/addon_data/%s/settings.xml" % (kodi, SKIN); said = text(skin); known = first(plan); built = line(known, BUILT) if known else None
    if isinstance(menu, list) and all(isinstance(t, dict) for t in menu):
        had = json.dumps(menu); sections, older = table(programs["browse_menu.py"], "SECTIONS", "WAS"); mine = []
        for tab in menu:
            for row in list(rows_of(tab)):
                tiles = re.search(r"menu=(fbbrowse\w*)", str(row.get("path")))
                if tiles:
                    path = "%s/skinvariables-shortcut-%s.json" % (folder, tiles[1]); there = load(path) or []
                    own = [t for t in there if not tile(t, plan.theme, sections, older)]
                    if own and own != there: forest_settings.save_menu(path, own)
                    if own: plan.left.append("%s of your own in the tab %s" % (count(own, "tile"), tab.get("label")))
                    else: tab["widgets"].remove(row)
                elif added_row(row): tab["widgets"].remove(row)
                elif "&picture=" in str(row.get("path")) and str(row.get("guid")).startswith("guid-forest-"): row["path"] = row["path"].split("&picture=")[0]       # the picture goes
            if tab.get("guid") in ("guid-downloads001", "guid-home-tab-browse") and not rows_of(tab): mine.append(tab)
        base = next((b for b in (load(main + s) for s in (".before-music-tab", ".before-home-rows")) if isinstance(b, list)), [])
        names_back(menu, base, *table(programs["kodi_home_rows.py"], "RENAME")); order_back(menu, base)
        if os.path.exists(main + ".before-music-tab"): music_back(menu, base)
        kept = [t for t in menu if t not in mine]
        if taken_out(plan, main, kept, menu):
            home = forest_settings.load(main + ".forest-home"); os.remove(main); menu = None
            for sid, set_ in (("hub.home.replacewindow", "1101"), ("hubs.menustyle", "Text")):
                if value(said, sid) == set_: said = put(said, sid, home.get(sid) or "")
            built = home.get(BUILT) or ""
        elif kept or not menu:
            menu = kept
            if json.dumps(menu) != had: forest_settings.save_menu(main, menu)
        if menu is None: plan.said.append("the Home with tabs that the theme made: the skin has its own again")
        elif os.path.exists(main + ".forest-home"): plan.left.append("the Home with tabs, as you have changed it")
    # what is not asked for any more, and what the scripts wrote down about it
    kept = "".join(text(p) for p in inside(folder, "*.json"))
    for path in inside(folder):
        name = os.path.basename(path); m = re.fullmatch(r"skinvariables-shortcut-(fbbrowse\w*|fbg\d+(?:movie|tv)\w*)\.json", name)
        if m and "menu=%s&" % m[1] not in kept or re.search(r"\.(?:before-(?:home-rows|music-tab|downloads)|forest-(?:rows|home|genres|tiles))(?:\.new)?$", name): os.remove(path)
    real = os.path.dirname(plan.kodi + forest_settings.NODES)
    if any(load(p) != load(real + "/" + os.path.basename(p)) for p in inside(folder, "*.json")) or not os.path.exists(main) and os.path.exists(real + "/" + os.path.basename(main)):
        # another value than at the last building is what counts. The old one, where it is known; but not where it is back already, by a run that broke off
        said = forest_settings.menus_anew(said) if built is None or built.strip() == line(said, BUILT).strip() else put(said, BUILT, built)
    save(skin, said)


def genres(plan, kodi, theme, folder):
    """the genre folders, with the script that made them"""
    were = forest_settings.load(theme + "/genres-were.json")
    names = {*were, *(os.path.basename(p)[:-len(".forest-genres")] for p in inside(folder, "*.forest-genres"))}
    for name in names - {*were}:          # from before the theme kept how they were: the first backup in which none of ours is
        old = next((o for o in (load(plan.here.copy_of(f, os.path.dirname(plan.kodi + forest_settings.NODES) + "/" + name)) for f in installs(plan)) if isinstance(o, list) and "menu=fbg" not in json.dumps(o)), None)
        if old: were[name] = {i["label"]: [n, i] for n, i in enumerate(old) if isinstance(i, dict) and "label" in i}; forest_settings.write(theme + "/genres-were.json", were)
    there = {n: folder + "/" + n for n in names if os.path.exists(folder + "/" + n)}; find, out, path = forest_settings.genre_files, io.StringIO(), list(sys.path)
    known = {n: os.environ.get(n) for n in ("KODI_DIR", "KODI_THEME")}; os.environ.update(KODI_DIR=kodi, KODI_THEME=theme); forest_settings.genre_files = lambda *a: there
    try:
        with contextlib.redirect_stdout(out): exec(compile(plan.d["programs"]["genre_folders.py"], "genre_folders.py", "exec"), {"__name__": "__main__"})
    except SystemExit: pass
    except Exception as e: plan.left.append("the genre menus: %s: %s" % (type(e).__name__, e))          # a menu that is not as the script knows it
    finally:
        forest_settings.genre_files, sys.path[:] = find, path
        for n, v in known.items(): os.environ.pop(n) if v is None else os.environ.update({n: v})
    if "some genre folders stay" in out.getvalue(): plan.left.append("some genre folders of TMDb lists, from before the theme kept how they were. They work without it; change them in the skin")


def tile(t, theme, sections, older):
    """a Browse tile as browse_menu.py writes it, now or once"""
    for label, query, art, plot in sections:
        if t.get("guid") == "guid-bm-" + art:
            return (t.get("label") in (label, "What Fits Tonight") and t.get("plot") in (plot, older.get(art)) and t.get("icon") == "%s/browse/%s.jpg" % (theme, art)
                    and str(t.get("path")).startswith("plugin://plugin.video.fenlight/?") and str(t.get("path")).endswith(query.split("&", 1)[1]))
    return False


def order_back(menu, base):
    """Up Next back to its place, where the first install has put it first and the rows are the same since"""
    of = lambda row: json.dumps([row.get("guid"), row.get("path")]); was = {t.get("guid") or t.get("label"): [of(r) for r in rows_of(t)] for t in base if isinstance(t, dict)}
    for tab in menu:
        now, then = rows_of(tab), was.get(tab.get("guid") or tab.get("label"), [])
        then = [r for r in then if r in map(of, now)]
        if len(now) > 1 and "mode=build_next_episode" in str(now[0].get("path")) and len(then) == len(now) and then[0] != of(now[0]) and [r for r in then if r != of(now[0])] == [*map(of, now[1:])]:
            now.insert(then.index(of(now[0])), now.pop(0))


def music_back(menu, base):
    """the empty Music tab that the first install took out"""
    library = lambda node: str(node.get("path")).startswith("musicdb://")
    for at, tab in enumerate(base):
        if library(tab) and all(map(library, rows_of(tab))) and not any(t.get("guid") == tab.get("guid") or t.get("label") == tab.get("label") for t in menu): menu.insert(at, tab)


def taken_out(plan, main, kept, menu):
    """is this the ready Home of home_menu.py, as that made it?"""
    if not os.path.exists(main + ".forest-home"): return False
    program = types.ModuleType("home_menu"); path = list(sys.path)
    try: exec(plan.d["programs"]["home_menu.py"], program.__dict__)
    finally: sys.path[:] = path
    return any(m in [program.menu(fen, older) for fen in (True, False) for older in (True, False)] for m in (kept, menu))


def on_copies(plan):
    """runs kodi_settings() and menus() on copies of the files, and takes over what came of it"""
    nodes, settings = "/userdata/addon_data/script.skinvariables/nodes/" + SKIN, ["/userdata/guisettings.xml", *("/userdata/addon_data/%s/settings.xml" % a for a in (SKIN, HELPER))]
    real = {n: getattr(forest_settings, n) for n in ("get", "kodi_open")}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = tmp.replace(os.sep, "/"); kodi, theme = tmp + "/kodi", tmp + "/theme"; os.makedirs(theme)
        for rel in (*settings, "/addons/%s/addon.xml" % SKIN):
            if os.path.exists(plan.kodi + rel): os.makedirs(os.path.dirname(kodi + rel), exist_ok=True); shutil.copy(plan.kodi + rel, kodi + rel)
        if os.path.isdir(plan.kodi + nodes): os.makedirs(kodi + nodes)
        for path in inside(plan.kodi + nodes):
            if os.path.isfile(path): shutil.copy(path, kodi + nodes)
        for name in ("region-was.json", "others-was.json", "genres-were.json"):
            if os.path.exists(plan.theme + "/" + name): shutil.copy(plan.theme + "/" + name, theme)
        forest_settings.get = lambda name, theme=None: WITHOUT[name] if name in WITHOUT else real["get"](name, plan.theme)
        forest_settings.kodi_open = lambda: False
        try: kodi_settings(plan, kodi, theme); menus(plan, kodi, theme)
        finally:
            for n, f in real.items(): setattr(forest_settings, n, f)
        for rel in (*settings, "/addons/%s/addon.xml" % SKIN):
            if os.path.exists(kodi + rel): plan.set(plan.kodi + rel, read(kodi + rel))
        for path in sorted(p for p in {*map(os.path.basename, inside(plan.kodi + nodes) + inside(kodi + nodes))}):
            old, new = plan.kodi + nodes + "/" + path, kodi + nodes + "/" + path
            if os.path.isdir(old): continue
            if not os.path.exists(new): plan.drop(old)
            elif read(new) != read(old) and load(new) != load(old): plan.write[old] = (as_saved(plan, old, load(new), read(new)), old)
    for path in (plan.kodi + settings[0], plan.kodi + settings[1]): plan.drop(path + ".pre-night", path + ".pre-night.new")


def as_saved(plan, path, now, data):
    """a menu that says the same as a copy from before the theme gets the bytes of that copy"""
    copies = [path + s for s in (".before-downloads", ".before-music-tab", ".before-home-rows")] + [plan.here.copy_of(f, path) for f in installs(plan)]
    return next((read(c) for c in copies if os.path.exists(c) and load(c) == now), data)


# ---- the theme's own files

def keymaps(plan):
    for path in inside(plan.user, "keymaps/*.xml"):
        if plan.here.our_map(plan.d, path): plan.drop(path); continue
        # somebody's own, with the theme's button in it: without the prompt that button would do nothing, so it stops the video as in Kodi
        said = read(path); new = re.sub(rb"RunScript\(\s*[^()]*/confirm_stop\.py[^()]*\)", b"Stop", said)
        if new != said: plan.write[path] = (new, path); plan.said.append("in your own controller map %s the button that asked before stopping stops at once, as in Kodi" % os.path.basename(path))


def own_files(plan):
    d, theme = plan.d, plan.theme + "/"; ours = [p for p in d["ours"] if not p.startswith(theme)]; box = d["device"] == "tv"
    for name in sorted({p.split("/addons/")[1].split("/")[0] for p in ours if p.startswith(plan.kodi + "/addons/")}): plan.drop("%s/addons/%s" % (plan.kodi, name), "%s/addon_data/%s" % (plan.user, name))
    plan.drop(*sorted(p for p in ours if not p.startswith(plan.kodi + "/")))          # scripts and services
    if os.path.isdir(plan.user + "/last-good"): plan.away.append(plan.user + "/last-good")          # copies of the settings, with sign-ins in them: they would grow old there
    if box:
        system = os.path.dirname(plan.theme); on = subprocess.run(["bash", "-c", "batocera-services list"], capture_output=True, text=True).stdout
        plan.run += [("service %s off" % s, "batocera-services stop %s; batocera-services disable %s" % (s, s)) for s in SERVICES if re.search(r"(?m)^%s;\*" % s, on)]
        if os.path.exists(theme + "kodi-volume-on") and os.path.exists(d["scripts"] + "/kodi-volume.sh"):
            plan.run.append(("the box has its own volume again", "bash %s/kodi-volume.sh gameStop kodi" % d["scripts"]))          # it was cut off while Kodi had another
        starter = system + "/.local/lib/python3.12/site-packages/usercustomize.py"
        if plan.here.our_starter(starter): plan.drop(starter, *inside(os.path.dirname(starter), "__pycache__/usercustomize.*.pyc"))
        elif os.path.exists(starter): plan.left.append(starter + ": it is not the theme's")
        plan.away += [p for p in (system + "/logs/kodi-stall", system + "/logs/kodi-notices") if os.path.isdir(p)]
        if os.path.isdir(system + "/kodi-crashes"): plan.left.append(system + "/kodi-crashes: what was kept of crashes of Kodi")
    for name in ("crop_v2_readable", "crop_readable"):          # the title logos that were made light. The add-on does not know these folders
        if os.path.isdir("%s/addon_data/%s/%s" % (plan.user, HELPER, name)): plan.away.append("%s/addon_data/%s/%s" % (plan.user, HELPER, name))
    # the theme folder last. A file that something names which stays, stays too
    names = [p for p in d["ours"] if p.startswith(theme)] + [theme + n for n in MADE]; stays = still_named(plan, names)
    if stays: plan.left.append("%s in %s that something names which stays: %s" % (count(stays, "file"), plan.theme, ", ".join(p[len(theme):] for p in stays[:4]) + (", ..." if stays[4:] else "")))
    folders = [theme + f for f in FOLDERS if not any(p.startswith(theme + f + "/") for p in stays)]
    plan.drop(*(p for p in names if p not in stays and not any(p.startswith(f + "/") for f in folders)), *folders)
    others = sorted(p[len(theme):] for p in (os.path.join(f, n).replace(os.sep, "/") for f, _, ns in os.walk(plan.theme) for n in ns)
                    if p not in stays and p not in plan.gone and not any(p.startswith(g + "/") for g in plan.gone) and p != theme + "forest.json")
    if others: plan.left.append("in %s, not the theme's: %s" % (plan.theme, ", ".join(others[:8]) + (" and %d more" % len(others[8:]) if others[8:] else "")))
    said = forest_settings.places(plan.theme); said = [p for p in said if os.path.exists(p)]
    if said: plan.left.append("%s: your settings%s" % (" and ".join(said), ". Other projects of Forest read that file too" if box else ", for another install"))
    for path in inside(d["scripts"], "*.sh"):
        if path not in plan.gone and (plan.theme + "/").encode() in (read(path) or b""): plan.left.append(path + ": not of this version of the theme, but it names its folder")


def still_named(plan, names):
    """the theme's files that a menu, a picture's place or a file without an original points at"""
    nodes = os.path.dirname(plan.kodi + forest_settings.NODES)
    left = [*inside(nodes, "*.json"), *(p for paths in plan.stuck.values() for p in paths), *inside(plan.user, "*.xml"), *inside(plan.user, "keymaps/*.xml"),
            "%s/addon_data/%s/settings.xml" % (plan.user, SKIN)]
    said = b"\n".join(plan.after(p) or b"" for p in left).decode("utf-8", "replace")
    forms = lambda p: (p, p.replace(plan.kodi + "/", "special://home/"))
    # a file of the skin that keeps the theme's changes puts some of these names together from parts
    parts = tuple(plan.theme + "/" + f + "/" for f in ("info", "player", "empty")) if plan.stuck.get(SKIN) else ()
    return sorted(p for p in names if parts and p.startswith(parts) or any(f in said or quote(f, safe="") in said or quote(f, safe="/") in said for f in forms(p)))


# ---- Kodi's databases

@contextlib.contextmanager
def database(path):
    with contextlib.closing(sqlite3.connect(path, timeout=5)) as c, c: yield c


def switched(plan):
    """auto-update of the add-ons the theme patches: on again where the installer has switched it off, and that is known since 1.9.0"""
    path = plan.here.addons_db(plan.kodi); noted = plan.before.get("pinned") if isinstance(plan.before.get("pinned"), list) else []
    if not path: return
    with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % path, uri=True)) as c: off = [r[0] for r in c.execute("select addonID from update_rules where updateRule = 1")]
    plan.pins = [a for a in plan.here.PINNED if a in off and a in noted]; other = [a for a in plan.here.PINNED if a in off and a not in noted]
    if other and os.path.isdir(plan.theme): plan.left.append("auto-update is off for %s: whether the installer or you did that is not known. The switch is on the add-on's page" % ", ".join(other))


def clean_databases(plan):
    path = plan.here.addons_db(plan.kodi)
    if path:
        with database(path) as c:
            c.executemany("delete from update_rules where addonID = ? and updateRule = 1", [(a,) for a in plan.pins])
            c.executemany("delete from installed where addonID = ?", [(os.path.basename(p),) for p in plan.gone if os.path.dirname(p) == plan.kodi + "/addons"])
    path = plan.user + "/Database/Textures13.db"          # Kodi shows its own copy of a picture, by the picture's place
    if not os.path.exists(path): return
    with database(path) as c:
        like = ("%%%s%%" % os.path.basename(plan.theme), "%plugin.video.themoviedb.helper%/icons/trakt/%", "%plugin.video.themoviedb.helper%/fanart.jpg")
        for n, cached in c.execute("select id, cachedurl from texture where url like ? or url like ? or url like ?", like).fetchall():
            c.execute("delete from sizes where idtexture = ?", (n,)); c.execute("delete from texture where id = ?", (n,))
            if cached and os.path.isfile(plan.user + "/Thumbnails/" + cached): os.remove(plan.user + "/Thumbnails/" + cached)


# ---- doing it

def keep(plan, folder):
    """a copy of everything that will be changed or deleted"""
    db = plan.here.addons_db(plan.kodi)
    for path in [*plan.write, *plan.gone, *([db] if db else [])]:
        if not os.path.lexists(path): continue
        to = plan.here.copy_of(folder, path); os.makedirs(os.path.dirname(to), exist_ok=True)
        if os.path.isdir(path) and not os.path.islink(path): shutil.copytree(path, to, symlinks=True, dirs_exist_ok=True)
        else: shutil.copy2(path, to, follow_symlinks=False)


def allowed(plan, path):
    """may this be deleted? Only what is under a folder the theme writes to, and never such a folder itself"""
    system = os.path.dirname(plan.theme); roots = [plan.kodi + "/addons", plan.user, plan.theme, plan.d["scripts"], system + "/services", system + "/.local"]
    parts = path.split("/"); full = all(r.startswith("/") or r[1:3] == ":/" for r in (plan.kodi, plan.theme, plan.d["scripts"])) and len(plan.kodi) > 3 and len(system) > 3
    return full and "." not in parts and ".." not in parts and any(path.startswith(r + "/") and path[len(r):].strip("/") for r in roots)


def delete(plan, path):
    if not allowed(plan, path): raise OSError("not the theme's: " + path)
    if os.path.isdir(path) and not os.path.islink(path): shutil.rmtree(path)
    elif os.path.lexists(path): os.remove(path)


def write(path, data, like):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
    (shutil.copymode if like == path else shutil.copystat)(like, path + ".new"); os.replace(path + ".new", path)


def empty(folder, *more):
    for f in (folder, *more):
        with contextlib.suppress(OSError): os.rmdir(f)          # not empty: something of somebody's is in it


def do(plan, folder):
    """in this order: nothing of the theme starts any more; the add-ons' files and the settings; then the menus, so that the skin never asks for a Home that is
    gone; then what is deleted, the theme's folder last, as it holds what was before"""
    for _, command in plan.run: subprocess.run(["bash", "-c", command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    mine = lambda p: p.startswith(plan.theme + "/"); version = plan.theme + "/VERSION"
    hooks = [p for p in plan.gone if not p.startswith((plan.kodi + "/", plan.theme + "/"))]
    if version in plan.gone: delete(plan, version)          # it names a complete install only
    for path in hooks: delete(plan, path)
    menu = os.path.dirname(plan.kodi + forest_settings.NODES)
    for path in sorted(plan.write, key=lambda p: p.startswith(menu)): write(path, *plan.write[path])          # sorted() leaves the rest in its order
    for path in plan.gone:
        if path not in hooks and not mine(path): delete(plan, path)
    try: clean_databases(plan)
    except sqlite3.Error as e: print("note: Kodi's databases were not cleaned (%s). Kodi drops add-ons that are gone by itself" % e, flush=True)
    for path in plan.away:
        to = plan.here.copy_of(folder, path)
        if not os.path.exists(to): os.makedirs(os.path.dirname(to), exist_ok=True); shutil.move(path, to)
    for path in plan.gone:
        if mine(path): delete(plan, path)
    ours = [p[len(plan.theme) + 1:].split("/")[:-1] for p in plan.d["ours"] if mine(p)]
    empty(*(plan.theme + "/" + f for f in sorted({"/".join(f[:n]) for f in ours for n in range(1, len(f) + 1)}, key=len, reverse=True)), plan.theme)          # those between them too
    if plan.d["device"] == "tv":          # a new box has none of these
        system = os.path.dirname(plan.theme); lib = system + "/.local/lib/python3.12"
        empty(lib + "/site-packages/__pycache__", lib + "/site-packages", lib, system + "/.local/lib", system + "/.local", system + "/scripts", system + "/services")
    for name in ("log_tagger", "log_library", "timer_report"): empty("%s/addon_data/%s/%s" % (plan.user, HELPER, name))


def count(things, name): n = things if isinstance(things, int) else len(things); return "%d %s%s" % (n, name, "" if n == 1 else "s")


def show(plan, would=""):
    say = lambda words: print(would + words, flush=True)
    for addon, n in plan.back.items():
        if n: say("put back %s of %s" % (count(n, "file"), NAMES[addon]))
    settings = [p for p in plan.write if p.endswith("settings.xml")]; menu = [p for p in plan.write if "/script.skinvariables/" in p]
    if settings: say("put back the settings that the theme had changed, in %s" % ", ".join(p[len(plan.user) + 1:] for p in settings))
    if menu: say("take the theme's part out of %s of the skin" % count(menu, "menu"))
    for words in plan.said: say(words)
    if plan.pins: say("switch auto-update on again for: " + ", ".join(plan.pins))
    addons = [os.path.basename(p) for p in plan.gone if os.path.dirname(p) == plan.kodi + "/addons"]; system = [p for p in plan.gone if not p.startswith((plan.kodi + "/", plan.theme + "/"))]
    if addons: say("remove the add-ons: " + ", ".join(addons))
    if system: say("remove %d scripts and services: %s" % (len(system), ", ".join(os.path.basename(p) for p in system)))
    for name, _ in plan.run: say(name)
    if any(p.startswith(plan.theme + "/") for p in plan.gone): say("remove the theme's files in " + plan.theme)
    for path in plan.away: say("move to the copies: " + path)
    for words in plan.left: print("left: " + words, flush=True)
    for addon, paths in plan.stuck.items():
        print("left: %s of %s still have the theme's changes, as their originals are not there: %s. For the add-on's own files: in Kodi, Add-ons, My add-ons, %s, Versions, and choose "
              "the version again" % (count(paths, "file"), NAMES[addon], ", ".join(os.path.basename(p) for p in paths[:6]) + (", ..." if paths[6:] else ""), {SKIN: "Arctic Fuse 2"}.get(addon, NAMES[addon])), flush=True)


@contextlib.contextmanager
def alone(folder):
    """one program at a time, with the lock of the shell scripts"""
    f = None
    try:
        import fcntl
        f = os.open(folder, os.O_RDONLY); end = time.time() + 10
        while True:
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError:
                if time.time() > end: sys.exit("Not removed: another script is changing Kodi's add-ons just now. Nothing was changed; try again.")
                time.sleep(.5)
    except (ImportError, OSError): pass          # no locks here
    try: yield
    finally:
        if f is not None: os.close(f)


def make(d, here):
    plan = Plan(d, here)
    for addon in SAVED: originals(plan, addon)
    on_copies(plan); keymaps(plan); switched(plan); own_files(plan)
    return plan


def main(d, here):
    dry = d["dry"]; why = here.busy()
    if why and not dry: sys.exit("Not removed: %s. Nothing was changed." % why)
    if dry:
        plan = make(d, here)
        if not plan.anything(): print("The theme is not on this device: nothing to remove.")
        show(plan, "would ")
        print("would refuse now: %s" % why if why else "would close Kodi first" if here.running() else "Kodi is closed"); print("Dry run: nothing was changed."); return
    here.close()
    with alone(d["kodi"] + "/addons"):
        guard = d["theme"] + "/kodi_settings_guard.py"          # a hung Kodi is stopped hard, and that can cut a settings file short
        if os.path.exists(guard): print(subprocess.run([sys.executable, "-B", guard, d["kodi"]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace").stdout, end="", flush=True)
        plan = make(d, here)
        if not plan.anything(): print("The theme is not on this device: nothing to remove."); show(plan); return
        folder = here.new_backup(d, "removed")
        try: keep(plan, folder)
        except OSError as e: sys.exit("Not removed: the copies could not be made (%s). Nothing was changed." % e)
        print("backup:", folder, flush=True)
        if here.running(): sys.exit("Not removed: Kodi was opened meanwhile. Nothing was changed.")
        try: do(plan, folder)
        except OSError as e: sys.exit("STOPPED while removing: %s. Run it again. What was there is in %s" % (e, folder))
        show(plan)
    broken = here.broken_skin_files(d["kodi"])
    if broken: print("note: these skin files are not valid XML: %s (docs/troubleshooting.md, A skin file is not valid)" % ", ".join(broken))
    print("Removed. Start Kodi again. What was there is in %s. To have the theme back: %s (docs/installation.md)" % (folder, "install it again" if d["device"] == "tv" else "put that back"))
