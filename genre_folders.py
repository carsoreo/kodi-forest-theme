"""Kodi (Arctic Fuse 2) Up-menu genres that Trakt has too little data for get a folder of TMDb lists instead.

Trakt's Popular/Trending lists only cover the current top titles, so niche genres (Short, Western, Holiday...)
come back empty or with a handful of items. For those, the genre opens a skinvariables menu of three TMDb Helper
discover lists: Popular, Top Rated and New Releases (last 12 months). Genres with healthy Trakt lists are untouched.
Run on the box: python genre_folders.py, then rebuild the AF2 menus. A genre you point elsewhere or put back afterwards
stays that way: the ones that were done are listed beside the menu file in *.forest-genres.
How they were is kept in genres-were.json in the theme folder: with the setting genre_folders off, the next install puts them back.
KODI_DIR (holds addons/ and userdata/) can be set to work on another copy of Kodi's files.
skinvariables caches a menu by name, so bump VERSION whenever the lists change.
"""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote

KODI = os.environ.get("KODI_DIR") or "/userdata/system/.kodi"
THEME = os.environ.get("KODI_THEME") or "/userdata/system/kodi-theme"
sys.path.insert(0, THEME)
sys.dont_write_bytecode = True
import forest_settings
from forest_settings import save_menu as save
D = Path(KODI) / "userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"
VERSION = 1
SKIN = "skin.arctic.fuse.2"
DISCOVER = "plugin://plugin.video.themoviedb.helper/?info=discover&sort_by={sort}&tmdb_type={kind}&{filt}"

# label in the Up menu -> (new label, TMDb filter). Filters use TMDb ids (with_id=True) or a keyword name.
WEAK = {
    "movie": {
        "Anime": ("Anime", "with_id=True&with_genres=16&with_original_language=ja"),
        "Documentary": ("Documentary", "with_id=True&with_genres=99"),
        "History": ("History", "with_id=True&with_genres=36"),
        "Holiday": ("Holiday", "with_id=True&with_keywords=207317"),
        "Music": ("Music", "with_id=True&with_genres=10402"),
        "Musical": ("Musical", "with_id=True&with_keywords=4344"),
        "Short": ("Short", "with_keywords=short film"),
        "Sporting Event": ("Sports", "with_id=True&with_keywords=6075"),
        "Superhero": ("Superhero", "with_id=True&with_keywords=9715"),
        "War": ("War", "with_id=True&with_genres=10752"),
        "Western": ("Western", "with_id=True&with_genres=37"),
    },
    "tv": {
        "Kids": ("Kids", "with_id=True&with_genres=10762"),
        "History": ("History", "with_keywords=history"),
        "Horror": ("Horror", "with_id=True&with_keywords=315058"),
        "Superhero": ("Superhero", "with_id=True&with_keywords=9715"),
        "War": ("War", "with_id=True&with_genres=10768"),
        "Western": ("Western", "with_id=True&with_genres=37"),
    },
}
DROP = {"movie": {"Suspense"}, "tv": set()}  # no TMDb equivalent; Thriller covers it


NAMES = {old: new for kind in WEAK.values() for old, (new, _) in kind.items()}


def lists(kind, filt, icon):
    date = "primary_release_date" if kind == "movie" else "first_air_date"
    votes = 50 if kind == "movie" else 20
    specs = [
        ("Popular", "popularity.desc", f"vote_count.gte={votes}"),
        ("Top Rated", "vote_average.desc", f"vote_count.gte={votes * 6}"),
        ("New Releases", "popularity.desc", f"{date}.gte=t-365&{date}.lte=t"),
    ]
    return [{"label": label, "icon": icon, "target": "videos", "guid": f"guid-fbg-{kind}-{i}",
             "path": quote(DISCOVER.format(sort=sort, kind=kind, filt=f"{filt}&{extra}"), safe=":/?&=.,")}
            for i, (label, sort, extra) in enumerate(specs)]


menus = forest_settings.genre_files(KODI, THEME)      # the Up menus of the Movies and TV Shows tabs
WERE = Path(THEME) / "genres-were.json"               # {menu file: {label: [its place, the entry]}}
were = forest_settings.load(str(WERE))
ours = lambda item: "menu=fbg" in item.get("path", "")
if not forest_settings.get("genre_folders", THEME):
    for path in map(Path, menus.values()):
        items, known, record = json.loads(path.read_text()), were.pop(path.name, {}), Path(str(path) + ".forest-genres")
        back = [next((old for _, old in known.values()
                      if ours(item) and f"menu=fbg{VERSION}" in item["path"] and item["label"] in (old["label"], NAMES.get(old["label"]))), item) for item in items]
        there = {item["label"] for item in back}
        for place, old in sorted(known.values(), key=lambda k: k[0]):
            if old["label"] in {*DROP["movie"], *DROP["tv"]} - there:
                back.insert(place, old)
        if back != items:
            again = {old["label"] for _, old in known.values() if old in back and old not in items}
            if record.exists():     # first: a run that breaks off after the menu would leave them noted as done
                save(record, sorted({*json.loads(record.read_text())} - again))          # switching it on does these again, and none you changed
            save(path, back)
            print("genre folders off:", path.name)
        if any(map(ours, back)):
            print("some genre folders stay: they are from before the theme kept how they were. Change them in the skin")
    if were:
        save(WERE, were)
    else:
        WERE.unlink(missing_ok=True)
    sys.exit()
if not menus:
    print("no genre menus found: left as they are")
for kind, path in menus.items():
    path = Path(path)
    items = json.loads(path.read_text())
    record = Path(str(path) + ".forest-genres")
    # without the list, the genres are from this script before it kept one: every one has been done
    done = set(json.loads(record.read_text())) if record.exists() else {*WEAK[kind], *DROP[kind]} if any(map(ours, items)) else set()
    out, known = [], were.setdefault(path.name, {})
    for place, item in enumerate(items):
        if not ours(item) and item["label"] in {*WEAK[kind], *DROP[kind]} - done:
            known[item["label"]] = [place, item]
        if item["label"] in DROP[kind] - done:
            continue
        new = WEAK[kind].get(item["label"])
        if new and (ours(item) or item["label"] not in done):
            label, filt = new
            slug = re.sub(r"[^a-z]+", "", label.lower())
            menu = f"fbg{VERSION}{kind}{slug}"
            save(D / f"skinvariables-shortcut-{menu}.json", lists(kind, filt, item.get("icon", "")))
            item = dict(item, label=label, path=f"plugin://script.skinvariables/?info=get_shortcuts_node&menu={menu}&skin={SKIN}")
        out.append(item)
    if were[path.name] and forest_settings.load(str(WERE)) != were:
        save(WERE, were)            # first: how they were must not be lost
    save(path, out)
    save(record, sorted(done | {*WEAK[kind], *DROP[kind]}))
    print(kind, len(items), "->", len(out), "genres;", len(WEAK[kind]), "use TMDb folders")
