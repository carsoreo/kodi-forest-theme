#!/usr/bin/env python3
"""What you have chosen, in one file: /userdata/system/forest.json on a Batocera box, for every project of Forest there, and
forest.json in the theme folder elsewhere. In the theme folder on the device:

    forest_settings.py                     every setting: what it is set to, what it means and what it can be
    forest_settings.py <setting> <value>   change one; "default" as the value takes it back

From the computer: python install.py tv --settings, and python install.py tv --set <setting> <value>.

    {"accent": "blue", "clock": "24", "kodi": {"volume": 100}}

The keys at the top are shared: each project of Forest reads them. What is under "kodi" is this theme's own. Only what differs
from the default is in the file. A value that is missing or makes no sense counts as the default and is never an error; a key
that nobody here knows stays as it is. What the shared keys mean is in tests/settings.json, the same file in every project.

For the scripts:
    forest_settings.py get <setting>       the value alone
    forest_settings.py region <kodi dir>   puts what belongs to Kodi and the skin there: clock, temperature, sounds, text, motion; Kodi closed
    forest_settings.py others <kodi dir>   the same for Kodi's English and for TMDb Helper's notice at the start; Kodi closed
    forest_settings.py migrate <theme dir> <scripts dir> <kodi dir> <tv|deck>    before an older installation is brought up to date by hand
Only the standard library: Kodi's add-ons and the box's services read it."""
import contextlib, glob, json, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BOX = os.environ.get("FOREST_ROOT", "") + "/userdata/system"          # the tests use a folder
PROCESS = os.environ.get("FOREST_KODI", "kodi.bin")                 # the tests look for one that is never there
OURS = "kodi"
ROW_LISTS = {"Surprise Me": ("surprise_me",), "Because You Watched": ("because_you_watched_movies", "because_you_watched_tvshows"), "Finish the Series": ("finish_series_movies",),
             "Released on This Day": ("tmdb_movies_on_this_day",), "Top 10 This Week": ("trakt_movies_top10_week", "trakt_tv_top10_week"),
             "Highest Rated": ("tmdb_movies_highest_rated", "tmdb_tv_highest_rated"),
             # each row and its lists in Fen Light, as kodi_home_rows.py adds them
             "Under 90 Minutes": ("tmdb_movies_under_90_minutes",), "My Shows This Week": ("this_week",), "New Seasons": ("new_seasons_tvshows",),
             "Binge-Worthy": ("tmdb_tv_binge_worthy",)}
ROWS = tuple(ROW_LISTS)
TILES = ("Movies", "TV Shows", "Anime", "Discover", "Search", "My Lists", "Favorites", "By Runtime", "People", "Year in Review", "Random")


# ---- the kinds of value: each gives the value as it is meant, or None when it makes no sense

def whole(value):
    """can it be written down? Half an emoji cannot"""
    try: value.encode("utf-8"); return True
    except UnicodeEncodeError: return False


def words(*allowed):
    def sense(value):
        if isinstance(value, int) and not isinstance(value, bool): value = str(value)           # 24 is meant as "24"
        if not isinstance(value, str) or not value.strip() or not whole(value): return None
        return next((o for o in allowed if o.lower() == value.strip().lower()), None) if allowed else value.strip()
    sense.can = ", ".join(allowed); return sense


def switch(value): return value if isinstance(value, bool) else None
switch.can = "on, off"


def number(low, high, *also):
    def sense(value):
        if isinstance(value, str): return next((o for o in also if o == value.strip().lower()), None)
        return value if isinstance(value, int) and not isinstance(value, bool) and low <= value <= high else None
    sense.can = "%d to %d%s" % (low, high, "".join(", " + o for o in also)); sense.number = True; return sense


def some(*allowed):
    """on, off, or a list of names"""
    def sense(value):
        if isinstance(value, bool): return value
        if not isinstance(value, (list, tuple)) or not value or not all(isinstance(v, str) for v in value): return None
        found = [next((o for o in allowed if o.lower() == v.strip().lower()), None) for v in value]
        return None if None in found else list(dict.fromkeys(found))
    sense.can = "on, off, or any of: " + ", ".join(allowed); sense.list = True; return sense


def names(count):
    def sense(value):
        return [v.strip() for v in value] if isinstance(value, (list, tuple)) and len(value) == count and all(isinstance(v, str) and v.strip() for v in value) else None
    sense.can = "%d names with commas between them" % count; sense.list = True; return sense


def text(value): return value.strip() if isinstance(value, str) and whole(value) and "\n" not in value and len(value) < 500 else None
text.can = "any text"


def place(value):
    """a file or folder on the device; "" for none"""
    return text(value) if isinstance(value, str) and (not value.strip() or re.match(r"(/|~/|\w+://)", value.strip())) else None
place.can = "a full path, or off"


def hours(value):
    if not isinstance(value, str): return None
    if value.strip().lower() == "off": return "off"
    m = re.fullmatch(r"\s*(\d{1,2})\s*-\s*(\d{1,2})\s*", value)
    return "%d-%d" % tuple(map(int, m.groups())) if m and max(map(int, m.groups())) < 24 and int(m[1]) != int(m[2]) else None
hours.can = "two hours of the day such as 23-7, or off"


def ids(value):
    if not isinstance(value, str): return None
    parts = [p.strip() for p in value.split(",")]
    return "auto" if parts == ["auto"] else ",".join(parts) if len(parts) == 2 and all(re.fullmatch(r"guid-\w+", p) for p in parts) else None
ids.can = "auto, or two ids: movies, TV shows"


def colour(value):
    try: import accent
    except ImportError: return value.strip() if isinstance(value, str) and re.fullmatch(r"\s*(#?[0-9A-Fa-f]{3,6}|[a-z]+)\s*", value) else None
    found = accent.colour(value); return found and accent.name(found)
colour.can = "forest, teal, blue, violet, rose, red, amber, slate, or a colour such as #2A5FB0"


def one(value):
    """a word of letters, digits and dashes: a language, a socket"""
    found = words()(value); return found if found and re.fullmatch(r"[\w-]{1,40}", found) else None
one.can = ""


# setting: (default, kind, on which device, from when: "start" of Kodi or the next "install", what it means). The shared ones first
SHARED = {
    "accent": ("forest", colour, "both", "start", "The accent colour"),
    "text": ("normal", words("normal", "large"), "both", "start", "large: what has to be read is about a fifth larger. Subtitles stay as they are"),
    "motion": ("full", words("full", "less"), "both", "start", "less: nothing slides, zooms or turns; a change is a short fade or comes at once"),
    "sounds": ("off", words("off", "mist", "wood", "dew", "felt", "reed", "chip"), "both", "start", "Sounds of the menus. off: as Kodi was before. Never while something plays"),
    "clock": ("auto", words("auto", "12", "24"), "both", "start", "12 or 24 hours. auto: as Kodi's region has it"),
    "date": ("auto", words("auto", "month first", "day first"), "both", "start", "December 24 or 24 December. auto: as \"dates\" says"),
    "temperature": ("auto", words("auto", "F", "C"), "both", "start", "F or C. auto: as Kodi's region has it"),
    "language": ("auto", words(), "tv", "start", "A language such as de, for the other Forest projects on the box. The theme's own words are English only so far"),
}
OWN = {
    "volume": ("keep", number(0, 100, "keep"), "tv", "start", "The box's volume while Kodi runs. keep: as it is"),
    "games_button": (True, switch, "tv", "start", "The gamepad beside the Home tabs that goes to the games menu"),
    "stop_prompt": (True, switch, "both", "install", "B asks before a video stops. off: it stops at once"),
    "dates": ("auto", words("auto", "month-first", "day-first"), "both", "start", "The same for this theme alone, where \"date\" is auto. auto: as Kodi's region has it"),
    "home_menu": (True, switch, "tv", "install", "A Home with tabs from Kodi's library, where nobody has set one up"),
    "english": ("american", words("american", "auto"), "both", "start",
        "Kodi's own words: Favorites, not Favourites, where its region is the USA and its English (US) is there. auto: as Kodi has it"),
    "suggestions": (False, switch, "both", "start", "The search lists what others type. Each letter goes to Google for it"),
    "trakt_notice": (False, switch, "both", "start", "\"Trakt authorized in 0.5s\" at each start of Kodi. Messages about errors stay as they are"),
    "tabs": (["Movies", "TV Shows", "Anime", "Browse"], names(4), "both", "install", "What these four Home tabs are called in your Kodi; - for one you do not have"),
    "rows": (True, some(*ROWS), "both", "install", "The Home rows the installer adds. One that is there stays"),
    "tiles": (True, some(*TILES), "both", "install", "The tiles the installer adds to the Browse tab. One that is there stays"),
    "tidy_home": (False, switch, "both", "install", "At the first install: Up Next first in its tab, an empty Music tab out"),
    "genre_folders": (True, switch, "tv", "install", "TMDb lists for the genres Trakt has few titles for"),
    "genre_menus": ("auto", ids, "tv", "install", "Which menus those genres are in. auto: those of your Movies and TV Shows tabs"),
    "fen_light": (False, switch, "both", "install", "The Forest look for Fen Light's own windows, put into the copy you have installed (docs/fen-light.md)"),
    "episode_notice": (True, switch, "tv", "start", "\"3 new episodes\" after a start of Kodi"),
    "weekly_check": (True, switch, "tv", "install", "The health check once a week, and its notice"),
    "crash_recorder": (True, switch, "tv", "install", "Keeps what Kodi was doing when it crashed"),
    "steady_start": (True, switch, "tv", "install", "Keeps add-ons that start together from freezing Kodi"),
    "photos": ("", place, "tv", "start", "Screensaver: the folder with your photos. off: the time on a plain ground"),
    "photo_seconds": (30, number(10, 3600), "tv", "start", "Screensaver: how long a photo stays"),
    "photo_captions": (True, switch, "tv", "start", "Screensaver: the title or month from a photo's file name"),
    "night_hours": ("23-7", hours, "tv", "start", "Screensaver: when the photos are darker"),
    "weather": (True, switch, "tv", "start", "Screensaver: the weather beside the date"),
    "line_file": ("", place, "tv", "start", "Screensaver: a file with a line of your own under the weather, as Name|more about it"),
    "line_title": ("", text, "tv", "start", "Screensaver: what stands before that line"),
}
ALL = {**SHARED, **OWN}
# two of batocera-forest's, under its own key: the settings page in Kodi changes them where that is on the box, and nothing here reads them
GAMES = {
    "letters": ("random", words("random", "neon", "hop", "reels", "snake", "fill"), "tv", "start", "How Starting and Closing are written"),
    "season_letters": (True, switch, "tv", "start", "Snow, fireworks or a pumpkin among the random letters on some days of the year"),
}
KNOWN = {**ALL, **GAMES}


# ---- the file

def load(path): return read(path) or {}


def read(path):
    """what the file says, or None when it is not there or cannot be read"""
    try:
        with open(path, encoding="utf-8") as f: found = json.loads(f.read(1 << 20))
        return found if isinstance(found, dict) else None
    except (OSError, ValueError, RecursionError): return None


def write(path, data):
    """whole, then moved over the old one: a power cut leaves the old file or the new one"""
    os.makedirs(os.path.dirname(path), exist_ok=True); said = json.dumps(data, indent=1, ensure_ascii=False)
    if not whole(said): said = json.dumps(data, indent=1)          # somebody's half an emoji stays what it is
    new = "%s.%d.new" % (path, os.getpid())                          # two programs at the same moment do not share it
    try:
        with open(new, "w", encoding="utf-8") as f: f.write(said + "\n"); f.flush(); os.fsync(f.fileno())
        if os.path.exists(path): shutil.copymode(path, new)
        os.replace(new, path)
    except OSError:
        if os.path.exists(new): os.remove(new)          # a full disk
        raise


WAIT = 2        # seconds


@contextlib.contextmanager
def lock(path):
    """one program at a time, from reading the file to moving the new one into its place. Every project of Forest takes this lock on
    forest.json.lock, a file of its own that is never deleted or replaced. After WAIT seconds, or where there are no locks, it goes on without"""
    f = None
    try:
        import fcntl
        os.makedirs(os.path.dirname(path), exist_ok=True); f = open(path + ".lock", "a"); end = time.monotonic() + WAIT
        while True:
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError:
                if time.monotonic() > end: break
                time.sleep(.02)
    except (ImportError, OSError): pass         # Windows, a drive without locks, a full disk
    try: yield
    finally:
        if f: f.close()


def rescue(path):
    """what can still be read of a damaged file: a comma too many or too few, a mark at its start, an end that is missing"""
    try:
        with open(path, "rb") as f: data = f.read(1 << 20)
    except OSError: return {}
    text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
    text = re.sub(r'("(?:\\.|[^"\\])*")|,(?=[\s,]*[}\]])', lambda m: m.group(1) or "", text).lstrip(); out, decode = {}, json.JSONDecoder().raw_decode
    if not text.startswith("{"): return {}
    at = 1
    try:
        while True:
            at = re.compile(r"[\s,]*").match(text, at).end()
            if text[at:at + 1] != '"': return out
            name, at = decode(text, at); at = re.compile(r"\s*:\s*").match(text, at).end(); out[name], at = decode(text, at)
    except (ValueError, AttributeError, RecursionError): return out         # the rest cannot be told


def set_aside(path):
    """a damaged file is kept under a name that is free: an earlier one can hold more"""
    with open(path, "rb") as f: data = f.read()
    for n in range(1, 100):
        kept = path + ".broken" + (str(n) if n > 1 else "")
        try:
            with open(kept, "xb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
            return shutil.copymode(path, kept)
        except FileExistsError:
            with open(kept, "rb") as f:
                if f.read() == data: return


def places(theme=None):
    """the files that count, the first one first; it is also the one that is written"""
    own = (theme or HERE) + "/forest.json"
    return [BOX + "/forest.json", own] if os.path.isdir(BOX) else [own]


def part(said, name):
    found = said if name in SHARED else said.get(section(name)); return found if isinstance(found, dict) else {}


def section(name): return "games" if name in GAMES else OURS


def get(name, theme=None):
    """what counts"""
    for path in places(theme):
        said = part(load(path), name)
        if name == "accent" and os.path.exists(path) and read(path) is None: break        # as accent.py, which paints: a file it cannot read is no choice
        if name in said:
            found = KNOWN[name][1](said[name]); return KNOWN[name][0] if found is None else found
    return KNOWN[name][0]


def put(name, value, theme=None): put_all({name: value}, theme)


def put_all(values, theme=None, only_new=False):
    """writes them down in one go and leaves all others as they are. The default is not written: a better one of a later version then
    counts. A file that cannot be read is kept beside the new one, and what can be told of it goes along. only_new: what is set already
    stays. Returns what was written"""
    files = places(theme)
    with lock(files[0]):
        if only_new: values = {n: v for n, v in values.items() if not any(n in part(rescue(p) if damaged(p) else load(p), n) for p in files)}
        for _ in range(3):          # a program that does not know the lock can write at the same moment: then once more, with what it wrote
            if change(files, values): return values
    raise OSError("%s does not keep what is written" % files[0])


def damaged(path): return os.path.exists(path) and read(path) is None


def change(files, values):
    """reads, changes and writes once. False when something else is in a file afterwards"""
    broken = [damaged(p) for p in files]; said = [rescue(p) if b else load(p) for p, b in zip(files, broken)]; changed = [False] * len(files)
    for name, value in values.items():
        for at, mine in enumerate([part(s, name) for s in said]):
            if at or value == KNOWN[name][0]:         # an older place of the same choice goes too: it would count again after "default"
                if name not in mine: continue
                del mine[name]
            else: mine[name] = value
            if name not in SHARED:
                if mine: said[at][section(name)] = mine
                else: said[at].pop(section(name), None)
            changed[at] = True
    if changed[0] and broken[0]:            # with the damaged one there, the accent of an older place did not count: nor does it now
        for at in range(1, len(files)): changed[at] |= said[at].pop("accent", None) is not None
    for at, path in enumerate(files):
        if not changed[at]: continue
        if broken[at] and os.path.getsize(path): set_aside(path)
        write(path, said[at])
        if json.dumps(read(path)) != json.dumps(said[at]): return False
    return True


def meant(name, typed):
    """a value from the command line, or None"""
    kind, low = ALL[name][1], typed.strip().lower()
    if low == "default": return ALL[name][0]
    if kind is switch or hasattr(kind, "list"):
        flag = {"on": True, "yes": True, "true": True, "off": False, "no": False, "false": False}.get(low)
        if flag is not None: return kind(flag)
        return kind(typed.split(",")) if hasattr(kind, "list") else None
    if hasattr(kind, "number") and re.fullmatch(r"\d+", low): return kind(int(low))
    if kind in (place, text) and low in ("off", "none", ""): return ""
    return kind(typed)


# ---- an installation from before there were settings: what it did then, it goes on doing

STAMP = "/settings-since"               # in the theme folder, once the values below are in or were not needed
WAS = {"tv": {"volume": 100, "dates": "month-first", "tidy_home": True, "photos": "/userdata/screensaver/slides/",
              "line_file": "/userdata/screensaver/line.txt", "line_title": "Word of the day"},
       "deck": {"dates": "month-first", "tidy_home": True}}
GENRES = "guid-00000001,guid-00000002"      # the two menus genre_folders.py knew then


def before(d):
    """the values an installation from before there were settings needs so that nothing changes on it; {} for a new one, and once they
    are in. Its version number does not count: what tells it is that the theme is there and this file is not"""
    if any(os.path.exists(d["theme"] + n) for n in (STAMP, "/forest_settings.py")): return {}
    if not any(os.path.exists(p) for p in (d["theme"] + "/VERSION", d["theme"] + "/confirm_stop.py", d.get("scripts", "") + "/kodi-polish.sh",
                                           d.get("scripts", "") + "/deck-kodi-polish.sh")):
        return {}
    device = "deck" if d.get("device") == "deck" else "tv"; out = dict(WAS[device])
    if device == "tv":          # it knew these two menus only, and did nothing without both
        if len(genre_files(d["kodi"], d["theme"], GENRES)) == 2: out["genre_menus"] = GENRES
        else: out["genre_folders"] = False
    # it knew a tab by its English name only: one that is found now and was not then stays without the theme's rows and tiles
    menu = home_menu(d["kodi"]); usual = OWN["tabs"][0]; now = {n for t, n in zip(menu, named(menu, yours=usual)) if n and t.get("label") != n}
    if now: out["tabs"] = [NONE if n in now else n for n in usual]
    return out


def values(d):
    """{setting: what counts}, as it is once migrate() has run"""
    first = before(d); out = {}
    for name in ALL:
        said = any(name in part(load(p), name) for p in places(d["theme"]))
        out[name] = first[name] if name in first and not said else get(name, d["theme"])
    return out


def migrate(d):
    """writes them down, once and in one go; what is set already stays. Returns what was written"""
    new = before(d); new = put_all(new, d["theme"], only_new=True) if new else {}
    if any(get(name, d["theme"]) != value for name, value in new.items()): raise OSError("%s does not keep what is written" % places(d["theme"])[0])
    if not os.path.exists(d["theme"] + STAMP):          # last: without it, the next run does it again
        os.makedirs(d["theme"], exist_ok=True); mark = "%s%s.%d.new" % (d["theme"], STAMP, os.getpid())
        with open(mark, "w") as f: f.write("the ways of an older installation are written down\n" if new else "new here\n"); f.flush(); os.fsync(f.fileno())
        os.replace(mark, d["theme"] + STAMP)
    return new


# ---- the Home menus, as the skin's shortcut add-on keeps them

NODES = "/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2/skinvariables-shortcut-1101menu"
KODIS = {"Movies": ("$LOCALIZE[20342]", "$LOCALIZE[342]"), "TV Shows": ("$LOCALIZE[20343]",)}      # Kodi's own words, in any language


NONE = "-"          # in "tabs": there is no such tab


def named(menu, theme=None, yours=None):
    """which of the theme's four tabs each tab of this menu is, or None: the ones with the names in "tabs". Where no tab
    has that name, one that has Kodi's own word for it, in any language"""
    labels = [t.get("label") if isinstance(t, dict) else None for t in menu]; out = [None] * len(labels)
    for ours, name in zip(OWN["tabs"][0], yours or get("tabs", theme)):
        if name == NONE: continue
        found = [i for i, l in enumerate(labels) if l == name] or [i for i, l in enumerate(labels) if l in KODIS.get(ours, ())]
        for i in found: out[i] = ours
    return out


def home_menu(kodi):
    try:
        with open(kodi + NODES + ".json", encoding="utf-8") as f: found = json.load(f)
        return [t for t in found if isinstance(t, dict)] if isinstance(found, list) else []
    except (OSError, ValueError): return []


def has_fen(kodi): return os.path.exists(kodi + "/addons/plugin.video.fenlight/addon.xml")


def home_is_free(kodi):
    """has nobody set up a Home yet? No menu for the theme's one, the skin's choices for its Home never made, no logins of the skin's own (each has
    menus of its own), and its menus still as the skin brings them: a side menu that somebody has changed is a Home too"""
    folder, brought = os.path.dirname(kodi + NODES), kodi + "/addons/skin.arctic.fuse.2/shortcuts/prebuilt/"
    if os.path.lexists(kodi + NODES + ".json") or glob.glob(glob.escape(folder) + "-*"): return False
    try:
        with open(kodi + "/userdata/addon_data/skin.arctic.fuse.2/settings.xml", encoding="utf-8") as f: said = f.read()
    except (OSError, ValueError): return False
    if "</settings>" not in said: return False
    chosen = {n.lower(): v.strip() for n, v in re.findall(r'<setting id="([^"]+)"[^>/]*>([^<]*)</setting>', said)}
    if any(chosen.get(n) for n in ("hub.home.replacewindow", "hubs.menustyle", "skinvariables.skinuser")) or chosen.get("hub.home.enabledetailedinformation") == "true" \
        or chosen.get("hub.home.spotlight.path", "") not in ("", "special://skin/extras/playlists/RandomMovies.xsp"): return False          # the skin fills that one in itself
    def plain(path):
        """a menu without the marks the skin gives each entry, and in one order"""
        def bare(x): return {k: bare(v) for k, v in x.items() if not k.endswith("guid")} if isinstance(x, dict) else [bare(v) for v in x] if isinstance(x, list) else x
        try:
            with open(path, encoding="utf-8") as f: return json.dumps(bare(json.load(f)), sort_keys=True)
        except (OSError, ValueError): return None
    for name in os.listdir(folder) if os.path.isdir(folder) else ():
        if not re.fullmatch(r"skinvariables-shortcut-(sidemenu|homemenu|\d+(menu|widgets)|homewidgets).*\.json", name): continue          # search and power menus are no Home
        mine = plain(folder + "/" + name); own = [plain(brought + kind + "/" + name) for kind in (os.listdir(brought) if os.path.isdir(brought) else ())]
        if mine is None or mine not in own: return False
    return True


def home_half(kodi):
    """was the ready Home broken off half way? home_menu.py says in its record when all of it is in"""
    try:
        with open(kodi + NODES + ".json.forest-home", encoding="utf-8") as f: return not json.load(f).get("done")
    except FileNotFoundError: return False
    except (OSError, ValueError, AttributeError): return False


def genre_files(kodi, theme=None, said=None):
    """{"movie": file, "tv": file} of the genre menus that are there. A tab's own id is in its menu's file name"""
    said = said or get("genre_menus", theme); path = kodi + NODES + "-customnode-%s.json"
    if said != "auto": found = zip(("movie", "tv"), said.split(","))
    else:
        guid = {}; menu = home_menu(kodi)
        for name, t in zip(named(menu, theme), menu): guid.setdefault(name, str(t.get("guid", "")))
        found = [(kind, guid[name]) for kind, name in (("movie", "Movies"), ("tv", "TV Shows")) if re.fullmatch(r"[\w-]+", guid.get(name, ""))]
    return {kind: path % g for kind, g in found if os.path.exists(path % g)}


# ---- what they mean in Kodi

def of_kodi(kodi, sid):
    """a value from Kodi's own settings, "" when it is not there"""
    try:
        with open(kodi + "/userdata/guisettings.xml", encoding="utf-8", errors="replace") as f: m = re.search(r'<setting id="%s"[^>]*>([^<]*)<' % re.escape(sid), f.read())
        return m.group(1).strip() if m else ""
    except OSError: return ""


def month_first(kodi, theme=None):
    """is it December 24, not 24 December?"""
    said = get("date", theme)
    if said == "auto": said = get("dates", theme)
    if said != "auto": return said.startswith("month")
    language = of_kodi(kodi, "locale.language").lower()
    return language.endswith("en_us") or language in ("", "resource.language.en_gb") and of_kodi(kodi, "locale.country").upper().startswith("USA")


def kodi_open():
    try: return subprocess.run(["pgrep", "-x", PROCESS], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError: return False


def save(path, text):
    """a file of Kodi's or the skin's: whole, then moved over the old one. Two programs at the same moment do not share the new one"""
    new = "%s.%d.new" % (path, os.getpid())
    try:
        with open(new, "w", encoding="utf-8", newline="") as f: f.write(text); f.flush(); os.fsync(f.fileno())
        shutil.copymode(path, new); os.replace(new, path)
    except OSError:
        if os.path.exists(new): os.remove(new)
        raise


def save_menu(path, data):
    """one of the skin's menu files, in one go: a run that breaks off never leaves half of one"""
    with open(str(path) + ".new", "w", encoding="utf-8") as f: json.dump(data, f, indent=4); f.flush(); os.fsync(f.fileno())
    os.replace(str(path) + ".new", path)


def menus_anew(text):
    """the skin's settings with a new time for its menus: it builds them again at the next start. A skin that never did has no such line"""
    line = '<setting id="Shortcuts.RebuildDateTime" type="string">'; now = line + str(int(time.time()))
    return re.sub(re.escape(line) + "[^<]*", now, text) if line in text else text.replace("</settings>", "    " + now + "</setting>\n</settings>")


REGION = {"clock": ("locale.use24hourclock", {"12": "12hours", "24": "24hours"}), "temperature": ("locale.temperatureunit", {"F": "f", "C": "c"})}
TIMES = "locale.timeformat"
UI = "resource.uisounds.forest."            # and the style: the add-ons in sounds/
MODE, LEVEL, SOUNDS = "audiooutput.guisoundmode", "audiooutput.guisoundvolume", "lookandfeel.soundskin"
KODIS_OWN = {MODE: "1", LEVEL: "100", SOUNDS: "resource.uisounds.kodi"}         # what Kodi does where its file has no such line


def sounds(said, now, was):
    """what the setting "sounds" means for Kodi's three: ({id: the new value}, the record to keep, the style somebody has picked in Kodi's own
    settings, or None). now: {id: its value}; was: the record, {} when there is none. In it are the three as they were before the first
    change, once; the style we set last; and in "since" the ones we set that Kodi has not been seen to have kept: it writes its settings when it
    closes, and one that was cut off comes back with older ones. What you set in Kodi yourself stays: the volume, silence, other sounds"""
    before, style = was.get("before", {}), was.get("style"); ours = now[SOUNDS][len(UI):] if now[SOUNDS].startswith(UI) else None
    # Kodi's file may still have the last one
    if said == "off":
        return {k: v for k, v in before.items() if now[k] == {MODE: "1", LEVEL: "50"}.get(k) or k == SOUNDS and ours}, dict(was, style="off",
                since=[*was.get("since", []), *([style] if style != "off" else [])]) if was else {}, None
    def on(record):
        return {**{k: v for k, v in ((MODE, "1"), (LEVEL, "50")) if now[k] == record["before"][k]},
                SOUNDS: UI + said}, dict(record, style=said, since=[*record.get("since", []), said]), None
    if not was: return {MODE: "1", LEVEL: "50", SOUNDS: UI + said}, {"before": dict(now), "style": said, "since": [said]}, None
    if style == "off": return on(was)
    if style != said: return {**({MODE: "1"} if now[MODE] == "0" else {}), SOUNDS: UI + said}, dict(was, style=said, since=[*was.get("since", []), style, said]), None
    if ours == said: return {}, dict(was, since=[]), None
    # Kodi was cut off before it kept ours; or you took other sounds
    if ours is None: return on(was) if was.get("since") and now[SOUNDS] == before.get(SOUNDS) else ({}, dict(was, since=[]), None)
    if ours in was.get("since", []): return {SOUNDS: UI + said}, was, None
    return {}, dict(was, style=ours, since=[]), ours if ours in KNOWN["sounds"][1].can.split(", ") else None


def region(kodi, theme=None):
    """clock, temperature and sounds are Kodi's own settings, so that every screen follows. "auto" leaves them alone, and puts back what was
    there before this changed it (region-was.json). Not while Kodi is open: it writes its settings when it closes. Returns the lines to say"""
    if kodi_open(): return []
    path, record = kodi + "/userdata/guisettings.xml", (theme or HERE) + "/region-was.json"; was = load(record); known = dict(was); lines = []
    try:
        with open(path, encoding="utf-8", newline="") as f: old = new = f.read()
    except OSError: return []
    def line(sid): m = re.search(r'[ \t]*<setting id="%s"[^>]*?(?:/>|(?<!/)>[^<]*</setting>)\r?\n?' % re.escape(sid), new); return m.group() if m else ""
    def within(there): return re.sub(r"<[^>]*>", "", there).strip()
    def put_line(there, back): return new.replace(there, back, 1) if there else new.replace("</settings>", back + "</settings>")
    for name, (sid, how) in REGION.items():
        said = get(name, theme); there = line(sid)
        if said == "auto":
            if name not in was: continue
            back = was.pop(name)
            if within(there) not in how.values() or within(there) == within(back): continue          # it is back already, or you chose another since
        else:
            if within(there) == how[said]: continue
            was.setdefault(name, there); back = plain(sid, how[said])
        new = put_line(there, back); lines.append("%s: %s" % (name, said))
    said = get("sounds", theme); lies = {sid: line(sid) for sid in KODIS_OWN}
    # an empty name of sounds is a choice too: none at all
    change, kept, picked = sounds(said, {sid: within(there) or ("" if there and sid == SOUNDS else KODIS_OWN[sid]) for sid, there in lies.items()}, was.get("sounds") or {})
    for sid, value in change.items():
        raw = (was.get("sounds") or {}).get("lines", {}).get(sid) if said == "off" else None         # as the line stood, "" for none
        new = put_line(line(sid), plain(sid, value) if raw is None else raw)
    if change: lines.append("sounds: %s" % said)
    if kept and "lines" not in kept and UI not in lies[SOUNDS]: kept["lines"] = lies          # not when ours came into the file before this saw it
    if kept and said != "off": was["sounds"] = kept
    else: was.pop("sounds", None)
    if picked: put("sounds", picked, theme)
    if new != old:
        if {**known, **was} != known: write(record, {**known, **was})          # first: what was there must not be lost
        save(path, new)
    if was and was != known: write(record, was)
    if not was and known: os.remove(record)          # last: with Kodi's file as it was, there is nothing more to put back
    return lines if new != old else []


def plain(sid, value): return '    <setting id="%s">%s</setting>\n' % (sid, value)


def region_live(ask, theme=None):
    """the same in the Kodi that is open, for the settings page. ask: one call of Kodi's JSON-RPC, method and parameters, that gives the result.
    The record stays, also when all is back: Kodi keeps this only when it closes. region() takes it away once Kodi's file is right"""
    record = (theme or HERE) + "/region-was.json"; was = load(record); known = json.dumps(was, sort_keys=True)
    def now(sid): return str((ask("Settings.GetSettingValue", setting=sid) or {}).get("value", ""))
    change = {}
    for name, (sid, how) in REGION.items():
        said = get(name, theme); there = now(sid)
        if said == "auto":
            back = re.sub(r"<[^>]*>", "", was[name]).strip() or "regional" if name in was else there
            if there in how.values() and there != back: change[sid] = back
        elif there != how[said]: was.setdefault(name, plain(sid, there)); change[sid] = how[said]
    if REGION["clock"][0] in change and now(TIMES) == "regional": change[TIMES] = "regional"          # after the clock: Kodi writes its own form of the time over it
    more, kept, picked = sounds(get("sounds", theme), {sid: now(sid) for sid in KODIS_OWN}, was.get("sounds") or {})
    if kept: was["sounds"] = kept if more or picked else was.get("sounds", kept)          # that Kodi has it now does not say that it has kept it
    if picked: put("sounds", picked, theme); kept["since"] = [picked]
    if was and json.dumps(was, sort_keys=True) != known: write(record, was)
    # in this order: the sounds are loaded with the last one
    return all([bool(ask("Settings.SetSettingValue", setting=sid, value=int(value) if sid in (MODE, LEVEL) else value)) for sid, value in {**change, **more}.items()])


SKIN = "skin.arctic.fuse.2"
SWITCHES = {"text": ("Forest.Large", "large"), "motion": ("Forest.Less", "less")}       # the skin's switches that kodi-text-motion.sh builds on
STILL = "0.00001"           # not 0: Kodi takes that for "nothing said" and moves as ever. This makes less than a millisecond of every time the skin has
SLOW = re.compile(r'(\beffectslowdown=")([^"]*)(")')          # in the skin's addon.xml: Kodi multiplies the length of every animation with it


def pace(kodi, theme=None):
    """motion "less": every animation of the skin, and of the windows add-ons bring, takes no time. The skin says so in one word, which Kodi
    reads when it starts. What stood there is kept in region-was.json. Returns whether it changed"""
    path, record = kodi + "/addons/%s/addon.xml" % SKIN, (theme or HERE) + "/region-was.json"; less = get("motion", theme) == "less"
    try:
        with open(path, encoding="utf-8", newline="") as f: old = f.read()
    except OSError: return False
    found = SLOW.search(old); was = load(record)
    if not found: return False
    still = found[2] in (STILL, "0"); value = STILL if less else was.get("pace") or "1" if still else found[2]
    if less and not still: was["pace"] = found[2]; write(record, was)         # first: what was there must not be lost
    if value != found[2]: save(path, SLOW.sub(lambda m: m[1] + value + m[3], old, count=1))
    if not less and "pace" in was:
        del was["pace"]
        if was: write(record, was)
        else: os.remove(record)
    return value != found[2]


def skin(kodi, theme=None):
    """text and motion in the skin, Kodi closed. A switch the skin never had is not written while it would be off"""
    if kodi_open(): return []
    lines = ["motion: %s" % get("motion", theme)] if pace(kodi, theme) else []; path = kodi + "/userdata/addon_data/%s/settings.xml" % SKIN
    try:
        with open(path, encoding="utf-8", newline="") as f: old = new = f.read()
    except OSError: return lines
    for name, (switch_, on) in SWITCHES.items():
        value = str(get(name, theme) == on).lower(); m = re.search(r'(<setting id="%s"[^>]*?)(?:/>|>([^<]*)</setting>)' % re.escape(switch_), new, re.I)
        if m and (m[2] or "").strip() == value or not m and value == "false": continue
        new = (new.replace(m[0], "%s>%s</setting>" % (m[1].rstrip(), value), 1) if m
               else new.replace("</settings>", '    <setting id="%s" type="bool">%s</setting>\n</settings>' % (switch_, value)))
        lines.append("%s: %s" % (name, get(name, theme)))
    if new != old: save(path, new)
    return lines


def american(kodi, old):
    """does only the spelling change with Kodi's English (US)? It knows the regions of the USA alone: dates, clock and units would move with another"""
    said = lambda sid, usual: (re.search(r'<setting id="%s"[^>]*>([^<]+)</setting>' % re.escape(sid), old) or [0, usual])[1]
    return (said("locale.country", "USA (12h)")
            .startswith("USA") and said("locale.language", "resource.language.en_gb") in ENGLISH and os.path.exists(kodi + "/addons/" + ENGLISH[1] + "/addon.xml"))


# setting: the file it lies in, the line there, its value when the setting asks for it, and whether it does
ENGLISH = ("resource.language.en_gb", "resource.language.en_us")
OTHERS = {"english": ("/userdata/guisettings.xml", "locale.language", ENGLISH[1], lambda said, kodi, old: said == "american" and american(kodi, old)),
          "trakt_notice": ("/userdata/addon_data/plugin.video.themoviedb.helper/settings.xml", "startup_notifications", "false", lambda said, kodi, old: not said)}


def others(kodi, theme=None):
    """what lies in a settings file of Kodi's or of another add-on. What stood there is kept in others-was.json, and goes back when the
    setting does, unless somebody has changed it in Kodi since. Not while Kodi is open. Returns the lines to say"""
    if kodi_open(): return []
    record = (theme or HERE) + "/others-was.json"; was = load(record); lines = []
    for name, (path, sid, value, wanted) in OTHERS.items():
        try:
            with open(kodi + path, encoding="utf-8", newline="") as f: old = f.read()
        except OSError: continue
        m = re.search(r'[ \t]*<setting id="%s"[^>]*?(?:/>|>([^<]*)</setting>)\r?\n?' % re.escape(sid), old); there = m.group() if m else ""; now = m and m.group(1)
        on = wanted(get(name, theme), kodi, old)
        if on and now != value:
            was[name] = there; write(record, was)         # first: what was there must not be lost
            line = '    <setting id="%s">%s</setting>\n' % (sid, value)
        elif not on and name in was:
            back = was.pop(name); line = back if now == value else there
        else: continue
        new = old.replace(there, line, 1) if there else old.replace("</settings>", line + "</settings>")
        lines.append("%s: %s" % (name, shown(get(name, theme)) if on else "as it was"))
        if new != old: save(kodi + path, new)
        if not on: write(record, was) if was else os.remove(record)
    return lines


# ---- the command

def shown(value): return {True: "on", False: "off"}[value] if isinstance(value, bool) else ", ".join(value) if isinstance(value, list) else str(value) or "off"


def listing(now, device=None):
    """every setting of this device, one line each; * is one that is not at its default"""
    out = []
    for name, (default, kind, where, _, about) in ALL.items():
        if device and where not in ("both", device): continue
        out.append("%s %-17s %s" % (" " if now[name] == default else "*", name, shown(now[name])))
        out.append("%21s%s%s%s" % ("", about, " (%s)" % kind.can if kind.can else "", "" if now[name] == default else ". Default: " + shown(default)))
    return "\n".join(out)


def when(name):
    return {"start": "from the next start of Kodi", "install": "after the next install"}[ALL[name][3]]


def check(name, typed):
    """(the value, "") or (None, why not)"""
    if name not in ALL: return None, "no setting %.40r. There are: %s" % (name, ", ".join(ALL))
    value = meant(name, typed)
    return (value, "") if value is not None else (None, "%s cannot be %.60r%s" % (name, typed, ": " + ALL[name][1].can if ALL[name][1].can else ""))


def main(argv):
    if not argv: print(listing({name: get(name) for name in ALL})); return 0
    if len(argv) == 5 and argv[0] == "migrate":
        for name, value in migrate(dict(zip(("theme", "scripts", "kodi", "device"), argv[1:]))).items(): print("%s: %s" % (name, shown(value)))
        return 0
    if len(argv) != 2 or argv[0].startswith("-"): print(__doc__); return 2
    if argv[0] == "region": print("".join("region: %s\n" % l for l in dict.fromkeys(region(argv[1]) + skin(argv[1]))), end=""); return 0
    if argv[0] == "others": print("".join("%s\n" % l for l in others(argv[1])), end=""); return 0
    if argv[0] == "get":
        if argv[1] not in ALL: return 1
        print(shown(get(argv[1]))); return 0
    value, wrong = check(*argv)
    if wrong: print(wrong, file=sys.stderr); return 1
    try: put(argv[0], value)
    except OSError as e: print("not saved: %s" % e, file=sys.stderr); return 1
    print("%s: %s, %s" % (argv[0], shown(value), when(argv[0]))); return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
