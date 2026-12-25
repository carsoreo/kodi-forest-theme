"""TV: the short lines that follow a start of Kodi. kodi-notices.sh starts this in the background each time Kodi starts.
It is no add-on and runs outside Kodi, so Kodi's start waits for nothing here. About 45 seconds after Kodi answers,
with Home filled and nothing playing, it shows through Kodi's own notice:

    Up Next: 3 new episodes         episodes that aired since the last count (a week back at most), not watched, of a
                                    show being watched: one with a watched episode in that season or the one before
                                    it, and not dropped. A show the viewer is many seasons behind on does not count
    Health check: 2 problems        what tools/health_weekly.py found on its weekly pass; shown once

The episodes are counted from Fen Light's databases as they lie on the box: the watched list, each show's TMDb page
as the Home rows last stored it (its last and its next episode, with their dates), and the pages of its seasons where
Fen Light has stored them (every episode with its date: a season released in one day then counts in full, and with the
show's page alone at most two episodes of it do). Nothing is asked of Trakt or TMDb.
Without those files, or with nothing new, nothing is shown. A start with a video playing is passed over:
the lines then wait for the next start.

    kodi_notices.py                  the pass after a start of Kodi
    kodi_notices.py --episodes 3     show the new episodes line now, with this number (to see it; nothing is noted)
    kodi_notices.py --problems 2     the same for the health check's line

The mobile device has no start hook, so it shows no such lines.
"""
import ast, contextlib, datetime, os, re, sqlite3, subprocess, sys, time
import on_device        # beside this file, on the TV too: how Kodi is asked
try: import forest_settings      # episode_notice: does the first line come?
except ImportError: forest_settings = None

KODI = os.environ.get("KODI_DIR", "/userdata/system/.kodi")
OUT = os.environ.get("FOREST_ROOT", "") + "/userdata/system/logs/kodi-notices"      # the day of the last count, and what health_weekly.py leaves
SETTLE, DAYS = 45, 7                            # seconds from Kodi's first answer to the lines; days a count looks back


def kept(name): return OUT + "/" + name
def words(count, one): return "%d %s%s" % (count, one, "" if count == 1 else "s")


def save(path, text):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f: f.write(text)
    os.replace(path + ".new", path)      # whole or not at all


def show(title, message):
    """one notice in Kodi; True when Kodi took it"""
    return on_device.rpc("GUI.ShowNotification", title=title, message=message, image="info", displaytime=8000) == "OK"


def wanted(): return forest_settings is None or forest_settings.get("episode_notice")


def pid():
    """the running Kodi's process id, or None"""
    try: found = subprocess.run(["pgrep", "-o", "-x", on_device.KODI], capture_output=True, text=True).stdout.split()
    except OSError: found = []
    return found[0] if found else None


def stored(path, query, args=()):
    """rows of one of Fen Light's databases, opened for reading only; none when it is not there. One that is there and
    cannot be read (Kodi is writing it) is an sqlite3.Error: no count is better than a wrong one that is then noted"""
    if not os.path.exists(path): return []
    with contextlib.closing(sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5)) as c: return c.execute(query, args).fetchall()


def literal(text):
    """what Fen Light stored with repr(); None when it is not plain data"""
    try: return ast.literal_eval(text)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError): return None


def aired(page, since, today):
    """the (season, episode) pairs on a show's stored page that aired after `since`, up to `today` (YYYY-MM-DD).
    The page's next episode counts too: the page can be from before it aired"""
    info = page.get("extra_info") if isinstance(page, dict) else None
    found = set()
    for key in ("last_episode_to_air", "next_episode_to_air"):
        try:
            episode = info[key]
            if since < episode["air_date"] <= today and episode["season_number"] > 0: found.add((int(episode["season_number"]), int(episode["episode_number"])))
        except (TypeError, KeyError, ValueError): pass
    return found


def in_seasons(rows, since, today):
    """rows of Fen Light's stored season pages (key "<TMDb id>_<season>", its episodes) -> {TMDb id: {(season, episode)}}
    for the episodes that aired after `since`, up to `today`"""
    found = {}
    for key, text in rows:
        for episode in literal(text) or ():
            try:
                if since < episode["premiered"] <= today and int(episode["season"]) > 0:
                    found.setdefault(str(key).rpartition("_")[0], set()).add((int(episode["season"]), int(episode["episode"])))
            except (TypeError, KeyError, ValueError): pass
    return found


def count(watched, pages, since, today, seasons=None):
    """watched: {TMDb id: {(season, episode)}}. pages: {TMDb id: the show's stored page}. seasons: what in_seasons() found"""
    total, seasons = 0, seasons or {}
    for show_id in set(pages) | set(seasons):
        seen = watched.get(show_id) or set()
        newest = max([season for season, _ in seen if season > 0], default=0)
        if newest: total += len([e for e in aired(pages.get(show_id), since, today) | seasons.get(show_id, set()) if e not in seen and newest <= e[0] <= newest + 1])
    return total


def new_episodes(kodi, since, today):
    """the count from Fen Light's databases. Watched with Trakt or without: both lists are read"""
    base = kodi + "/userdata/addon_data/plugin.video.fenlight/databases/"
    dropped, watched, pages = set(), {}, {}
    for name, query in (("watched.db", "select status from watched_status where db_type = 'hidden_progress_items'"),
                        ("traktcache.db", "select data from trakt_data where id = 'trakt_hidden_items_dropped'")):
        for (text,) in stored(base + name, query):
            found = literal(text)
            if isinstance(found, (list, tuple, set)): dropped |= {str(i) for i in found}
    for name in ("watched.db", "traktcache.db"):
        for show_id, season, episode in stored(base + name, "select media_id, season, episode from watched where db_type = 'episode'"):
            try:
                if str(show_id) not in dropped: watched.setdefault(str(show_id), set()).add((int(season), int(episode)))
            except (TypeError, ValueError): pass
    day = datetime.date.fromisoformat(today)
    days = ["'air_date': '%s'" % (day - datetime.timedelta(days=n)) for n in range(DAYS + 1)]
    ids, rows = sorted(watched), []
    for at in range(0, len(ids), 500):
        some = ids[at:at + 500]
        for show_id, text in stored(base + "metacache.db", "select tmdb_id, meta from metadata where db_type = 'tvshow' and tmdb_id in (%s)" % ",".join("?" * len(some)), some):
            if isinstance(text, str) and any(d in text for d in days): pages[str(show_id)] = literal(text)      # only a page that names one of these days is read in
    for d in days:      # the season pages that name one of these days: a few rows of a table of hundreds
        try:
            rows += [r for r in stored(base + "metacache.db", "select tmdb_id, meta from season_metadata where meta like ?",
                                       ("%" + d.replace("air_date", "premiered") + "%",)) if r[0].rpartition("_")[0] in watched]
        except sqlite3.OperationalError as err:
            if "no such table" not in str(err): raise      # locked: no count this time
            break                                           # a Fen Light without that table
    return count(watched, pages, since, today, in_seasons(rows, since, today))


def since(last, today):
    """the day the count starts after: the day of the last count, a week back at most"""
    floor = str(datetime.date.fromisoformat(today) - datetime.timedelta(days=DAYS))
    return last if re.fullmatch(r"\d{4}-\d\d-\d\d", last) and floor < last <= today else floor


def after_start():
    mine = None
    for _ in range(90):                 # Kodi takes about 12 seconds to come up
        now = pid()
        if mine and now != mine: return     # the Kodi this was started for is gone: one opened since has its own
        mine = now
        if mine and on_device.rpc("JSONRPC.Ping") == "pong": break
        time.sleep(1)
    else: return
    time.sleep(SETTLE)                  # Home has filled
    if pid() != mine or on_device.rpc("Player.GetActivePlayers") != []: return      # another Kodi, a video, no word on one: at the next start
    today = time.strftime("%Y-%m-%d")
    try: new = new_episodes(KODI, since(on_device.read(kept("episodes-counted")).strip(), today), today)
    except Exception: new = None        # whatever those files hold, the other line still comes; the count waits for the next start
    if new is not None and (not new or not wanted() or show("Up Next", words(new, "new episode"))): save(kept("episodes-counted"), today + "\n")
    found = on_device.read(kept("health-notice")).strip()
    if found.isdigit() and int(found) and show("Health check", words(int(found), "problem")): os.remove(kept("health-notice"))


def main(args):
    if not args: return after_start()
    lines = {"--episodes": ("Up Next", "new episode"), "--problems": ("Health check", "problem")}
    if len(args) != 2 or args[0] not in lines or not args[1].isdigit() or not int(args[1]): sys.exit(__doc__)
    title, one = lines[args[0]]
    if not show(title, words(int(args[1]), one)): sys.exit("Kodi did not take the notice: is it open?")
    print("shown: %s: %s" % (title, words(int(args[1]), one)))


if __name__ == "__main__":
    main(sys.argv[1:])
