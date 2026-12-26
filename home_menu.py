"""TV: a Home with tabs, for a skin whose Home nobody has set up: Movies and TV Shows, filled from Kodi's own library, so it needs no account.
With Fen Light on the box, some rows of that add-on too, and the Browse tab. Run with Kodi closed; the installer does that.

    python3 home_menu.py            put it in where the place is free, or take it out when the setting home_menu is off

It only counts as free when there is no menu for this Home, the skin's settings for its Home were never touched, it has no logins of its own, and
its other menus are the ones it comes with (forest_settings.home_is_free). The names of tabs and rows are the skin's own, in Kodi's language, and so are the lists.
What stood in the skin's settings is kept beside the menu (*.forest-home), and off puts it back. KODI_DIR and KODI_THEME as in the other scripts."""
import glob, json, os, re, shutil, sys, time

KODI = os.environ.get("KODI_DIR") or "/userdata/system/.kodi"; THEME = os.environ.get("KODI_THEME") or "/userdata/system/kodi-theme"
sys.path.insert(0, THEME); sys.dont_write_bytecode = True
import forest_settings

MENU = KODI + forest_settings.NODES + ".json"; RECORD = MENU + ".forest-home"
SETTINGS = KODI + "/userdata/addon_data/skin.arctic.fuse.2/settings.xml"
ASKS = {"hub.home.replacewindow": "1101", "hubs.menustyle": "Text"}          # this Home instead of the skin's, and its tabs by name
BUILT = "Shortcuts.RebuildDateTime"                                           # the skin builds its menus again when this has changed
LISTS, FEN = "special://skin/extras/playlists/%s.xsp", "plugin://plugin.video.fenlight/?mode=%s&action=%s&name=%s"


def words(number): return "$LOCALIZE[%d]" % number


def row(label, path, style="Poster"):
    return {"label": label, "path": path, "target": "videos",
            "guid": "guid-home-" + re.sub(r"[^a-z0-9]+", "-", re.split(r"action=|/", path)[-1].split("&")[0].lower()).strip("-"), "widget_limit": "20", "widget_style": style}


def fen(mode, action, name): return row(name, FEN % (mode, action, name.replace(" ", "+")))


def tab(label, icon, name, rows, path=None):
    out = {"label": label, "icon": "special://skin/extras/icons/%s.png" % icon, "target": "videos", "submenu": [], "widgets": rows, "guid": "guid-home-tab-" + name}
    if rows: out.update(path=path or rows[0]["path"], use_as_widget="True")
    return out


def menu(with_fen, older=False):
    """older: as 1.9.1 and before made it, for forest_remove.py. There a tab opened its first row, and that is empty until somebody has begun a film"""
    films = [row(words(31404), LISTS % "InProgressMovies", "Landscape"), row(words(31398), LISTS % "NewMovies"),
             row(words(31406), LISTS % "TopRatedMovies"), row(words(31408), LISTS % "RandomMovies")]
    shows = [row(words(31403), "library://video/tvshows/inprogressshows.xml", "Landscape"), row(words(31400), LISTS % "NewEpisodes", "Landscape"),
             row(words(31407), LISTS % "TopRatedTvShows"), row(words(31409), LISTS % "RandomTvShows")]
    if with_fen:
        films[1:1] = [fen("build_movie_list", "tmdb_movies_popular", "Popular"), fen("build_movie_list", "tmdb_movies_in_theaters", "In Theaters")]
        shows[1:1] = [fen("build_tvshow_list", "tmdb_tv_popular", "Popular"), fen("build_tvshow_list", "tmdb_tv_airing_today", "Airing Today")]
    all_films, all_shows = (None, None) if older else ("videodb://movies/titles/", "videodb://tvshows/titles/")
    return [tab(words(20342), "film", "movies", films, all_films), tab(words(20343), "tv", "shows", shows, all_shows)] + ([tab("Browse", "binoculars", "browse", [])] if with_fen else [])


def write(path, text):
    """whole or not at all: a kill or a power cut must not leave half a file"""
    with open(path + ".new", "w", encoding="utf-8", newline="") as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)


def read(path):
    with open(path, encoding="utf-8", newline="") as f: return f.read()


def line(name): return re.compile(r'[ \t]*<setting id="%s"[^>]*?(?:/>|>[^<]*</setting>)\r?\n?' % re.escape(name), re.I)


def put(text, name, value):
    new = '    <setting id="%s" type="string">%s</setting>\n' % (name, value); found = line(name).search(text)
    return text[:found.start()] + new + text[found.end():] if found else text.replace("</settings>", new + "</settings>")


def put_in():
    text = read(SETTINGS)
    was = json.loads(read(RECORD)) if os.path.exists(RECORD) else {n: (m.group() if (m := line(n).search(text)) else None) for n in (*ASKS, BUILT)}
    for name, value in ASKS.items(): text = put(text, name, value)
    os.makedirs(os.path.dirname(MENU), exist_ok=True)
    # the record first, with what was there before; then the menu, the settings, and "done". Broken off in between, the next run does it again
    write(RECORD, json.dumps(was, indent=1) + "\n")
    write(MENU, json.dumps(menu(forest_settings.has_fen(KODI)), indent=4) + "\n")
    write(SETTINGS, put(text, BUILT, str(int(time.time()))))
    write(RECORD, json.dumps(dict(was, done=True), indent=1) + "\n")
    print("Home: tabs for movies and TV shows, from Kodi's library%s. --set home_menu off takes it out again" % (" and Fen Light" if forest_settings.has_fen(KODI) else ""))


def take_out():
    was, text = json.loads(read(RECORD)), read(SETTINGS)
    for name, value in ASKS.items():
        found = line(name).search(text)
        if not found or ">%s<" % value not in found.group(): continue          # chosen anew since: that stays
        text = text[:found.start()] + (was.get(name) or "") + text[found.end():]
    write(SETTINGS, put(text, BUILT, str(int(time.time()))))
    folder = os.path.dirname(MENU); kept = folder + time.strftime("/taken-out-%Y%m%d-%H%M%S"); os.makedirs(kept, exist_ok=True)
    # the menu, what the theme's other scripts wrote down about it, and the Browse tab's tiles: there was none of it before
    for path in glob.glob(glob.escape(KODI + forest_settings.NODES) + "*") + glob.glob(glob.escape(folder) + "/skinvariables-shortcut-fbbrowse*") + glob.glob(glob.escape(folder) + "/fbbrowse.*"):
        if os.path.exists(path) and os.path.basename(path) != os.path.basename(RECORD): os.replace(path, kept + "/" + os.path.basename(path))
    os.remove(RECORD); print("Home: the skin's own again. The menu that was there, with what you changed in it, is kept in " + kept)


if __name__ == "__main__":
    on, ours = forest_settings.get("home_menu", THEME), os.path.exists(RECORD)
    if not on and ours: take_out()
    elif on and (forest_settings.home_half(KODI) or not ours and forest_settings.home_is_free(KODI)):
        put_in() if os.path.exists(SETTINGS) else print("Home: the skin has no settings yet: start Kodi once")
