"""TV and Deck, Kodi closed, run once: adds lists of Fen Light as Home rows, where the installed build has them.
Movies: Surprise Me after My Watchlist; Finish the Series after Because You Watched; Released on This Day after Trending; Highest Rated and Under 90 Minutes at the
end. TV Shows: My Shows This Week and New Seasons after Up Next; Binge-Worthy after Trending; Highest Rated at the end.
Both: Because You Watched after Recommended for You; Top 10 This Week right after Trending. Anime: New Seasons after Up
Next.
A few names go into title case (RENAME), in every menu file. A row that is already there is left alone, so running it
again changes nothing. The rows it has seen are listed beside the menu file in *.forest-rows: one you deleted or moved
since then stays that way (put [] in that list to get them all back). A list the installed Fen Light lacks is left out.
The menu file from before the first run is kept beside it as *.before-home-rows. Settings (forest_settings.py): rows says which rows are
added, tabs what the tabs are called, and tidy_home whether the first run also does these two:
Up Next goes first wherever it is (Anime), and a Music tab with nothing behind it is taken out (the Deck): every row is Kodi's own music library and that library
holds no song. The menu file from before that is kept as *.before-music-tab; copy it back, Kodi closed, to undo.
Only the first run does this.
With the word choice and {"add": [...], "remove": [...]} after it (the settings page in Kodi) only the rows named there change: one to add comes into
each tab it belongs in that has none, also where you took it out before, and one to remove goes under whatever name you gave it.
KODI_DIR (holds addons/ and userdata/) can be set to work on another copy of Kodi's files."""
import glob, json, os, re, shutil, sqlite3, subprocess, sys, time
from urllib.parse import quote

HOMES = ("/userdata/system/.kodi", os.path.expanduser("~/.var/app/tv.kodi.Kodi/data"))        # the TV, the Deck
KODI = os.environ.get("KODI_DIR") or next((h for h in HOMES if os.path.isdir(h)), HOMES[0])
D = KODI + "/userdata"
# beside an open Kodi, from its settings page: the skin's settings are Kodi's then, and the page tells it to build its menus again
LIVE = bool(os.environ.get("FOREST_LIVE"))
assert LIVE or subprocess.run(["pgrep", "-x", "kodi.bin"], capture_output=True).returncode != 0, "Kodi is running"

THEME = os.environ.get("KODI_THEME") or ("/userdata/system/kodi-theme" if KODI == HOMES[0] else KODI + "/kodi-theme")      # as in browse_menu.py
ART = THEME + "/browse"
sys.path.insert(0, THEME); sys.dont_write_bytecode = True
import forest_settings
CHOICE = {"add": [], "remove": [], **json.loads(sys.argv[2])} if sys.argv[1:2] == ["choice"] else None
wanted, tidy = forest_settings.get("rows", THEME), forest_settings.get("tidy_home", THEME)
FEN = "plugin://plugin.video.fenlight/?mode=%s&name=%s&action=%s"
ROWS = {    # tab: (label, the row it goes after or None for the end, Fen Light's mode, its action)
    "Movies": (("Surprise Me", "My Watchlist", "build_surprise_me", "surprise_me"),
               ("Because You Watched", "Recommended for You", "build_movie_list", "because_you_watched_movies"),
               ("Finish the Series", "Because You Watched", "build_movie_list", "finish_series_movies"),
               ("Released on This Day", "Trending", "build_movie_list", "tmdb_movies_on_this_day"),
               ("Top 10 This Week", "Trending", "build_movie_list", "trakt_movies_top10_week"),
               ("Highest Rated", None, "build_movie_list", "tmdb_movies_highest_rated"),
               ("Under 90 Minutes", None, "build_movie_list", "tmdb_movies_under_90_minutes")),
    "TV Shows": (("My Shows This Week", "Up Next", "build_my_calendar", "this_week"),
                 ("New Seasons", "My Shows This Week", "build_tvshow_list", "new_seasons_tvshows"),
                 ("Because You Watched", "Recommended for You", "build_tvshow_list", "because_you_watched_tvshows"),
                 ("Binge-Worthy", "Trending", "build_tvshow_list", "tmdb_tv_binge_worthy"),
                 ("Top 10 This Week", "Trending", "build_tvshow_list", "trakt_tv_top10_week"),
                 ("Highest Rated", None, "build_tvshow_list", "tmdb_tv_highest_rated")),
    "Anime": (("New Seasons", "Up Next", "build_tvshow_list", "new_seasons_tvshows&is_anime_list=true"),),
}

# names in title case with the short words lower; in every menu file
RENAME = {"Recommended For You": "Recommended for You", "Because you watched": "Because You Watched"}

p = f"{D}/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2/skinvariables-shortcut-1101menu.json"
with open(p, encoding="utf8") as f: menu = json.load(f)
added = []
record = p + ".forest-rows"
seen = set()
if os.path.exists(record):
    with open(record, encoding="utf8") as f: seen = set(json.load(f))
first = not seen and not os.path.exists(p + ".before-home-rows")
if not os.path.exists(record) and not first:      # set up by this script from before it kept that list: every row but the newer ones has been there
    seen = {"%s: %s" % (tab, row[3]) for tab in ROWS for row in ROWS[tab] if row[0] in ("Released on This Day", "Highest Rated", "Under 90 Minutes", "Binge-Worthy")}
code = [open(f, encoding="utf8", errors="replace").read() for f in glob.glob(KODI + "/addons/plugin.video.fenlight/**/*.py", recursive=True)]
for tab, name in zip(menu, forest_settings.named(menu, THEME)):
    rows = tab.get("widgets", [])
    # Up Next leads the tab, as on TV Shows (the skin puts Anime's last)
    at = next((i for i, r in enumerate(rows) if "mode=build_next_episode" in r.get("path", "")), 0)
    if at and first and tidy: rows.insert(0, rows.pop(at)); added.append("%s: Up Next moved first" % tab["label"])
    for label, after, mode, action in ROWS.get(name, ()):
        key = "%s: %s" % (name, action)
        if CHOICE and label in CHOICE["remove"]:
            for r in [r for r in rows if "action=" + action in r.get("path", "")]: rows.remove(r); added.append("%s: %s taken out" % (tab["label"], label))
            seen.add(key); continue         # noted, so that an install does not bring it back
        if CHOICE and label not in CHOICE["add"]: continue
        if not CHOICE and wanted is not True and label not in (wanted or ()): continue       # not in the list of what it has added, so it can still come
        if key in seen and not CHOICE or (code and not any(action.split("&")[0] in text for text in code)): continue
        seen.add(key)
        if any(action in r.get("path", "") for r in rows): continue
        row = {"label": label, "path": FEN % (mode, label.replace(" ", "+"), action), "target": "videos", "guid": "guid-forest-" + re.sub("[^a-z0-9]+", "-", action),
               "widget_limit": "20", "widget_style": "Landscape" if mode in ("build_my_calendar", "build_surprise_me") else "Poster"}
        if mode == "build_surprise_me": row["path"] += "&picture=" + quote(ART + "/surprise.jpg", safe="")
        at = next((i + 1 for i, r in enumerate(rows) if RENAME.get(r.get("label"), r.get("label")) == after), len(rows))
        rows.insert(at, row); tab["widgets"] = rows; added.append("%s: %s" % (tab["label"], label))

def renamed(node):
    """renames every label in RENAME, at any depth; True when one changed"""
    hit = False
    for item in node if isinstance(node, list) else [node]:
        if not isinstance(item, dict): continue
        if item.get("label") in RENAME: item["label"] = RENAME[item["label"]]; hit = True
        for v in item.values():
            if isinstance(v, (list, dict)) and renamed(v): hit = True
    return hit

if renamed(menu): added.append("names in title case")
others = []      # the other menu files that had a name to change: (path, contents)
for q in sorted(glob.glob(os.path.dirname(p) + "/skinvariables-shortcut-*.json")):
    if os.path.basename(q) == os.path.basename(p): continue
    other = json.load(open(q, encoding="utf8"))
    if renamed(other): others.append((q, other)); added.append("names in title case: " + os.path.basename(q))

def songs():
    count = 0
    for db in glob.glob(f"{D}/Database/MyMusic*.db"):
        try:
            con = sqlite3.connect(db); count += con.execute("SELECT COUNT(*) FROM song").fetchone()[0]; con.close()
        except sqlite3.Error: return 1      # a library that cannot be read is not called empty
    return count

library = lambda path: str(path).startswith("musicdb://")
empty = [t for t in menu if first and tidy and library(t.get("path")) and all(library(r.get("path")) for r in t.get("widgets", [])) and not songs()]
if added or empty:
    s_path = f"{D}/addon_data/skin.arctic.fuse.2/settings.xml"
    with open(s_path, encoding="utf8") as f: s = f.read()          # read first: without it nothing is changed
    for name, changed in ((".before-home-rows", added), (".before-music-tab", empty)):
        if changed and not os.path.exists(p + name): shutil.copy(p, p + name + ".new"); os.replace(p + name + ".new", p + name)
    menu = [t for t in menu if t not in empty]
    forest_settings.save_menu(p, menu)
    for q, other in others:
        if not os.path.exists(q + ".before-home-rows"): shutil.copy(q, q + ".before-home-rows.new"); os.replace(q + ".before-home-rows.new", q + ".before-home-rows")
        forest_settings.save_menu(q, other)
    if LIVE: print("live: string Shortcuts.RebuildDateTime %d" % time.time())
    else: forest_settings.save(s_path, forest_settings.menus_anew(s))
forest_settings.save_menu(record, sorted(seen))      # last: a run that broke off is done again
print("added:", added or "nothing (already there)")
if empty: print("removed the empty tab:", [t["label"] for t in empty])
