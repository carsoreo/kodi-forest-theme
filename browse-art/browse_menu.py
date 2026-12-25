"""Writes the Kodi (Arctic Fuse 2) Browse tab: a skinvariables menu of Fen Light's sections with the tile art from
make_art.py, shown as one Landscape row. Run on the TV or the Deck, Kodi closed: python3 browse_menu.py.
A tile you changed or deleted stays that way (one that still has this script's old wording gets the new): only sections that were never added
(listed in fbbrowse.forest-tiles) are. The same goes for the row itself. A section the installed Fen Light lacks is left out, and one you did not choose (the setting "tiles").
skinvariables caches a menu by name, so a changed menu gets a new name (MENU).
KODI_DIR (holds addons/ and userdata/) and KODI_THEME can be set to work on another copy of Kodi's files."""
import json, os, re, sys, time
from pathlib import Path

TV, DECK = "/userdata/system/.kodi", os.path.expanduser("~/.var/app/tv.kodi.Kodi/data")
KODI = os.environ.get("KODI_DIR") or (TV if os.path.isdir(TV) else DECK)
D = Path(KODI + "/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2")
THEME = os.environ.get("KODI_THEME") or ("/userdata/system/kodi-theme" if KODI == TV else KODI + "/kodi-theme")
ART = THEME + "/browse"
sys.path.insert(0, THEME); sys.dont_write_bytecode = True
import forest_settings
wanted = forest_settings.get("tiles", THEME)          # on, off or a list of labels
if not wanted: print("the Browse tab's tiles are switched off: left as they are"); sys.exit()
F = "plugin://plugin.video.fenlight/?"
SECTIONS = [  # label, Fen query, art, one-line description shown above the row
    ("Movies", "name=Movies&mode=navigator.main&action=MovieList", "movies", "Trending, popular, genres, years"),
    ("TV Shows", "name=TV+Shows&mode=navigator.main&action=TVShowList", "tv", "Trending, popular, networks, genres"),
    ("Anime", "name=Anime&mode=navigator.main&action=AnimeList", "anime", "Trending, popular, premieres, genres"),
    ("Discover", "name=Discover&mode=navigator.discover", "discover", "Filter by genre, year, rating, language"),
    ("Search", "name=Search&mode=navigator.search", "search", "Movies, shows, anime, people"),
    ("My Lists", "name=My+Lists&mode=navigator.my_content", "lists", "Trakt watchlist, collection, lists"),
    ("Favorites", "name=Favorites&mode=navigator.favorites", "favorites", "Movies and shows"),
    ("By Runtime", "name=By+Runtime&mode=navigator.fits_tonight", "tonight", "Next Episodes and Trakt Watchlist"),
    ("People", "name=People&mode=navigator.people", "people", "Actors and directors"),
    ("Year in Review", "name=Year+in+Review&mode=navigator.year_in_review", "year", "Hours, genres, directors, actors"),
    ("Random", "name=Random+Lists&mode=navigator.random_lists", "random", "Random movies and shows"),
]

WAS = {  # art -> the description of an older version: a tile that still has it gets the new one
    "movies": "Trending, popular, in theaters, genres, years and collections.",
    "tv": "Trending, popular, airing today, networks, genres and years.",
    "anime": "Trending, popular, airing now, premieres and anime genres.",
    "discover": "Build your own list: pick genres, years, ratings and languages.",
    "search": "Find a movie, show, anime or person by name.",
    "lists": "Your Trakt watchlist, collection and saved lists.",
    "favorites": "Movies and shows you marked as favorites.",
    "tonight": "Next Episodes and your Trakt watchlist, cut to the time you have.",
    "people": "Popular actors and directors, and everything they made.",
    "random": "Can't decide? A random pick from Fen's lists.",
}

home = D / "skinvariables-shortcut-1101menu.json"
menu = json.loads(home.read_text(encoding="utf-8"))
ours = lambda tab: next((r for r in tab.get("widgets", []) if "menu=fbbrowse" in r.get("path", "")), None)      # one you pointed at something else is yours
# the tab can have another name by now
tab = next((t for t in menu if ours(t)), None) or next((t for t, name in zip(menu, forest_settings.named(menu, THEME)) if name == "Browse"), None)
if not tab: print("no Browse tab: add a Home tab named Browse in the skin first"); sys.exit()
rows, row = tab.setdefault("widgets", []), ours(tab)
if not row and list(D.glob("skinvariables-shortcut-fbbrowse*.json")): print("the Browse row was deleted: left that way"); sys.exit()
old = row and D / ("skinvariables-shortcut-%s.json" % re.search(r"menu=(fbbrowse\w*)", row["path"])[1])
tiles, seen, record = [], [], D / "fbbrowse.forest-tiles"
if old and old.is_file():
    tiles = json.loads(old.read_text(encoding="utf-8"))
    # without the list, the tiles are from this script before it kept one: every section but the newer two has been there
    seen = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else [s[2] for s in SECTIONS if s[2] not in ("tonight", "year")]

code = [p.read_text(encoding="utf-8", errors="replace") for p in Path(KODI + "/addons/plugin.video.fenlight").rglob("*.py")]
new = [s for s in SECTIONS if s[2] not in seen and (wanted is True or s[0] in wanted) and (not code or any(re.search(r"mode=navigator\.(\w+)", s[1])[1] in text for text in code))]
reworded = [t for t in tiles if any(t.get("guid") == f"guid-bm-{art}" and t.get("plot") == plot for art, plot in WAS.items())]
if not new and not reworded: print("nothing to change"); sys.exit()
for t in reworded:
    label, query, art, t["plot"] = next(s for s in SECTIONS if t["guid"] == f"guid-bm-{s[2]}")
    if t.get("label") == "What Fits Tonight": t["label"] = label
    if t.get("path") == F + "name=What+Fits+Tonight&mode=navigator.fits_tonight": t["path"] = F + query
for label, query, art, plot in new:
    seen.append(art)
    if any(t.get("guid") == f"guid-bm-{art}" for t in tiles): continue
    before = [f"guid-bm-{s[2]}" for s in SECTIONS[:[s[2] for s in SECTIONS].index(art)]]
    at = max((i + 1 for i, t in enumerate(tiles) if t.get("guid") in before), default=len(tiles))
    tiles.insert(at, {"label": label, "plot": plot, "path": F + query, "icon": f"{ART}/{art}.jpg", "target": "videos", "guid": f"guid-bm-{art}"})
MENU = f"fbbrowse4_{len(seen)}"      # seen only grows, so this is a new name each time

# the skin rebuilds its menus on start when this value has changed
p = Path(KODI + "/userdata/addon_data/skin.arctic.fuse.2/settings.xml"); s = p.read_text(encoding="utf-8")
if os.environ.get("FOREST_LIVE"): print("live: string Shortcuts.RebuildDateTime %d" % time.time())         # beside an open Kodi: its settings page says it there
else: forest_settings.save(p, forest_settings.menus_anew(s))
forest_settings.save_menu(D / f"skinvariables-shortcut-{MENU}.json", tiles)
if not row:
    row = {"label": "Browse", "target": "videos", "guid": "guid-browse-menu", "widget_limit": "30", "widget_style": "Landscape"}
    rows.insert(0, row)
row["path"] = f"plugin://script.skinvariables/?info=get_shortcuts_node&menu={MENU}&skin=skin.arctic.fuse.2"
forest_settings.save_menu(home, menu)
forest_settings.save_menu(record, seen)
print(f"{len(tiles)} sections -> {MENU}")
