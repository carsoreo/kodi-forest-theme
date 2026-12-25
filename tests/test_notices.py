"""tools/kodi_notices.py and tools/health_weekly.py: which episodes count as new, when the lines after a start of Kodi
are shown and when not, and that the weekly check on the box keeps quiet until something is wrong.
Fen Light's databases are made here with its own tables (caches/base_cache.py there) and filled the way it fills them."""
import apart        # first: the settings of this machine stay out of it
import contextlib, io, os, pathlib, select, sqlite3, subprocess, sys, tempfile, time, unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools")]
import health_weekly
import kodi_notices as notices
import on_device

WATCHED = ("CREATE TABLE watched (db_type text not null, media_id text not null, season integer, episode integer, last_played text, title text, "
           "unique (db_type, media_id, season, episode))",
           "CREATE TABLE watched_status (db_type text not null, media_id text not null, status text, unique (db_type, media_id))")
TABLES = {"watched.db": WATCHED, "traktcache.db": WATCHED + ("CREATE TABLE trakt_data (id text unique, data text)",),
          "metacache.db": ("CREATE TABLE metadata (db_type text not null, tmdb_id text not null, imdb_id text, tvdb_id text, meta text, expires integer, "
                           "unique (db_type, tmdb_id))", "CREATE TABLE season_metadata (tmdb_id text not null unique, meta text, expires integer)")}
TODAY = "2026-12-20"


def episode(season, number, day): return {"id": 1, "name": "Episode", "air_date": day, "season_number": season, "episode_number": number, "runtime": None}


def page(last=None, coming=None, **more):
    """a show's page as Fen Light stores it, cut down: metadata.py there, tvshow_meta"""
    return dict({"tmdb_id": 1, "title": "Show", "cast": [{"name": "A", "role": "B"}], "rating": 7.5, "status": "Returning Series",
                 "season_data": [{"air_date": "2020-01-01", "episode_count": 10, "season_number": 1}],
                 "extra_info": {"status": "Returning Series", "next_episode_to_air": coming, "last_episode_to_air": last}}, **more)


class Kodi:
    """a Kodi folder with Fen Light's databases in it"""
    def __init__(self, case):
        folder = tempfile.TemporaryDirectory(); case.addCleanup(folder.cleanup)
        self.path = pathlib.Path(folder.name).as_posix()
        self.base = pathlib.Path(self.path, "userdata/addon_data/plugin.video.fenlight/databases"); self.base.mkdir(parents=True)
        for name, tables in TABLES.items():
            with self.db(name) as c:
                for table in tables: c.execute(table)

    @contextlib.contextmanager
    def db(self, name):
        with contextlib.closing(sqlite3.connect(self.base / name)) as c, c: yield c

    def watch(self, show, *episodes, db="traktcache.db"):
        with self.db(db) as c: c.executemany("INSERT INTO watched VALUES ('episode', ?, ?, ?, '2026-12-01', 'Show')", [(str(show), s, e) for s, e in episodes])

    def store(self, show, meta):
        with self.db("metacache.db") as c:
            c.execute("INSERT OR REPLACE INTO metadata VALUES ('tvshow', ?, 'tt1', '1', ?, 0)", (str(show), meta if isinstance(meta, str) else repr(meta)))

    def season(self, show, season, *days):
        """a season's page as Fen Light stores it, cut down: an episode for each day, numbered from 1"""
        meta = [{"mediatype": "episode", "title": "Episode", "premiered": day, "season": str(season), "episode": str(n)} for n, day in enumerate(days, 1)]
        with self.db("metacache.db") as c: c.execute("INSERT OR REPLACE INTO season_metadata VALUES (?, ?, 0)", ("%s_%s" % (show, season), repr(meta)))

    def new(self, since="2026-12-13", today=TODAY): return notices.new_episodes(self.path, since, today)


class NewEpisodes(unittest.TestCase):
    def test_what_the_lines_say(self):
        self.assertEqual([notices.words(n, "new episode") for n in (1, 3, 12)], ["1 new episode", "3 new episodes", "12 new episodes"])
        self.assertEqual([notices.words(n, "problem") for n in (1, 2)], ["1 problem", "2 problems"])

    def test_an_episode_that_aired_since_the_last_count_and_is_not_watched(self):
        kodi = Kodi(self)
        kodi.watch(1, (2, 3), (2, 4)); kodi.store(1, page(last=episode(2, 5, "2026-12-18"), coming=episode(2, 6, "2026-12-25")))
        kodi.watch(2, (1, 1)); kodi.store(2, page(last=episode(1, 2, "2026-12-20")))                   # today counts
        kodi.watch(3, (4, 8)); kodi.store(3, page(last=episode(5, 1, "2026-12-15")))                   # the first of the next season
        self.assertEqual(kodi.new(), 3)
        self.assertEqual(kodi.new(since="2026-12-18"), 1)       # counted on the 18th: only what came after it
        self.assertEqual(kodi.new(since=TODAY), 0)

    def test_a_season_released_in_one_day_counts_in_full_where_its_page_is_stored(self):
        kodi = Kodi(self)
        kodi.watch(1, (1, 8)); kodi.store(1, page(last=episode(2, 6, "2026-12-18")))
        self.assertEqual(kodi.new(), 1)                         # the show's page alone names one episode
        kodi.season(1, 2, *["2026-12-18"] * 6)
        self.assertEqual(kodi.new(), 6)
        kodi.watch(1, (2, 1), (2, 2))
        self.assertEqual(kodi.new(), 4)                         # not the two watched since
        self.assertEqual(kodi.new(since="2026-12-18"), 0)
        kodi.watch(7, (3, 2)); kodi.season(7, 3, "2026-12-01", "2026-12-08", "2026-12-15", "2027-01-05")     # weekly, with no page of the show stored
        self.assertEqual(kodi.new(), 5)                         # the one of the 15th; not the older one, not the one to come
        kodi.season(9, 1, "2026-12-18", "2026-12-18")           # a show never watched
        kodi.watch(8, (1, 1)); kodi.season(8, 4, "2026-12-18")  # three seasons behind
        with kodi.db("metacache.db") as c: c.execute("INSERT INTO season_metadata VALUES ('5_1', 'not a list', 0)")
        self.assertEqual(kodi.new(), 5)

    def test_a_fen_light_without_season_pages_still_counts(self):
        kodi = Kodi(self)
        with kodi.db("metacache.db") as c: c.execute("DROP TABLE season_metadata")
        kodi.watch(1, (2, 4)); kodi.store(1, page(last=episode(2, 5, "2026-12-18")))
        self.assertEqual(kodi.new(), 1)

    def test_a_page_stored_before_its_next_episode_aired_counts_that_one(self):
        kodi = Kodi(self)
        kodi.watch(1, (1, 4)); kodi.store(1, page(last=episode(1, 5, "2026-12-10"), coming=episode(1, 6, "2026-12-17")))
        self.assertEqual(kodi.new(), 1)
        kodi.store(1, page(last=episode(1, 6, "2026-12-17"), coming=episode(1, 7, "2026-12-24")))     # the row read it anew: the same one
        self.assertEqual(kodi.new(), 1)

    def test_what_does_not_count(self):
        new = episode(3, 2, "2026-12-18")
        for name, watched, meta, more in (
                ("watched already", [(3, 1), (3, 2)], page(last=new), None),
                ("a show never started", [], page(last=new), None),
                ("many seasons behind", [(1, 1), (1, 2)], page(last=new), None),
                ("aired before the last count", [(3, 1)], page(last=episode(3, 2, "2026-12-13")), None),
                ("not aired yet", [(3, 1)], page(coming=episode(3, 2, "2026-12-21")), None),
                ("a special", [(3, 1)], page(last=episode(0, 7, "2026-12-18")), None),
                ("an ended show's old page", [(3, 1)], page(last=episode(3, 2, "2019-05-01")), None),
                ("no date", [(3, 1)], page(last=episode(3, 2, None)), None),
                ("dropped on Trakt", [(3, 1)], page(last=new), ("traktcache.db", "INSERT INTO trakt_data VALUES ('trakt_hidden_items_dropped', '[7, 1]')")),
                ("dropped in Fen Light", [(3, 1)], page(last=new), ("watched.db", "INSERT INTO watched_status VALUES ('hidden_progress_items', 'hidden', '[1]')"))):
            with self.subTest(name):
                kodi = Kodi(self); kodi.watch(1, *watched); kodi.store(1, meta)
                if more:
                    with kodi.db(more[0]) as c: c.execute(more[1])
                self.assertEqual(kodi.new(), 0)

    def test_watched_without_trakt_is_read_too(self):
        kodi = Kodi(self)
        kodi.watch(1, (1, 1), db="watched.db"); kodi.store(1, page(last=episode(1, 2, "2026-12-18")))
        self.assertEqual(kodi.new(), 1)
        kodi.watch(1, (1, 2)); self.assertEqual(kodi.new(), 0)       # and watched on either list is watched

    def test_nothing_on_file_or_something_else_in_it_is_no_count_and_no_error(self):
        with tempfile.TemporaryDirectory() as empty: self.assertEqual(notices.new_episodes(empty, "2026-12-13", TODAY), 0)
        kodi = Kodi(self); kodi.watch(1, (1, 1)); kodi.watch(2, (1, 1)); kodi.watch(3, (1, 1)); kodi.watch("x", (1, 1))
        self.assertEqual(kodi.new(), 0)                                             # no page stored for any of them
        kodi.store(1, "{'extra_info': __import__('os').getcwd(), 'x': {'air_date': '2026-12-18'}}")     # read as data, never run
        kodi.store(2, "{'extra_info': {'last_episode_to_air': 'soon', 'next_episode_to_air': {'air_date': '2026-12-18'}}}")
        kodi.store(3, "[1, {'air_date': '2026-12-18'}]")
        self.assertEqual(kodi.new(), 0)
        self.assertFalse([p.name for p in kodi.base.iterdir() if p.name not in TABLES], "reading leaves no file behind")

    def test_a_dropped_list_that_is_something_else_drops_nothing(self):
        for text in ("7", "None", "{'a': 1}", "[", "'1'"):
            with self.subTest(text=text):
                kodi = Kodi(self); kodi.watch(1, (1, 1)); kodi.store(1, page(last=episode(1, 2, "2026-12-18")))
                with kodi.db("traktcache.db") as c: c.execute("INSERT INTO trakt_data VALUES ('trakt_hidden_items_dropped', ?)", (text,))
                self.assertEqual(kodi.new(), 1)

    def test_a_database_that_is_there_and_cannot_be_read_is_no_count_at_all(self):
        """a count of none would be noted as today's, and what aired would never be said"""
        kodi = Kodi(self); kodi.watch(1, (1, 1)); kodi.store(1, page(last=episode(1, 2, "2026-12-18")))
        (kodi.base / "metacache.db").write_bytes(b"not a database")
        with self.assertRaises(sqlite3.Error): kodi.new()
        w = World(self); w.kodi = kodi; w.found("1\n")
        self.assertEqual(w.start(), [(50, "Health check", "1 problem")]); self.assertIsNone(w.kept("episodes-counted"))

    def test_only_pages_that_name_one_of_the_days_are_read_in(self):
        kodi = Kodi(self); kodi.watch(1, (1, 1)); kodi.watch(2, (1, 1))
        kodi.store(1, page(last=episode(1, 2, "2026-12-18"))); kodi.store(2, page(last=episode(1, 2, "2025-03-01")))
        with mock.patch.object(notices, "literal", side_effect=notices.literal) as read: self.assertEqual(kodi.new(), 1)
        self.assertEqual(read.call_count, 1)        # one page of the two

    def test_the_count_starts_after_the_last_one_a_week_back_at_most(self):
        for last, start in (("2026-12-19", "2026-12-19"), ("2026-12-14", "2026-12-14"), ("2026-12-13", "2026-12-13"), ("2026-12-01", "2026-12-13"),
                            ("", "2026-12-13"), ("2026-12-2", "2026-12-13"), ("tomorrow", "2026-12-13"), ("2026-12-25", "2026-12-13"), (TODAY, TODAY)):
            with self.subTest(last=last): self.assertEqual(notices.since(last, TODAY), start)


class World:
    """Kodi as kodi_notices.py sees it after a start: (pid, opens at, closes at or None) for each Kodi, a clock, what is shown"""
    def __init__(self, case, kodis=(("100", 5, None),), players=(), answers=True, takes=True, listens=0):
        self.listens = listens                      # seconds after opening until a Kodi answers
        self.now, self.kodis, self.players, self.answers, self.takes, self.shown = 0.0, kodis, list(players), answers, takes, []
        folder = tempfile.TemporaryDirectory(); case.addCleanup(folder.cleanup); self.out = pathlib.Path(folder.name)
        self.kodi = Kodi(case)

    def pid(self): return next((k[0] for k in self.kodis if k[1] <= self.now and (k[2] is None or self.now < k[2])), None)

    def rpc(self, method, wait=5, **params):
        if not self.pid() or not self.answers or self.now < next(k[1] for k in self.kodis if k[0] == self.pid()) + self.listens: return None
        if method == "JSONRPC.Ping": return "pong"
        if method == "Player.GetActivePlayers": return self.players
        if method == "GUI.ShowNotification":
            if self.takes: self.shown.append((round(self.now), params["title"], params["message"]))
            return "OK" if self.takes else None

    def start(self, today=TODAY):
        clock = mock.Mock(time=lambda: self.now, sleep=lambda s: setattr(self, "now", self.now + s), strftime=lambda *a: today)
        with mock.patch.multiple(notices, time=clock, pid=self.pid, OUT=(self.out / "kept").as_posix(), KODI=self.kodi.path), mock.patch.object(on_device, "rpc", self.rpc):
            self.now = 0.0; self.shown = []; notices.after_start()
        return self.shown

    def kept(self, name): return self.out.joinpath("kept", name).read_text().strip() if self.out.joinpath("kept", name).exists() else None
    def found(self, count): self.out.joinpath("kept").mkdir(exist_ok=True); self.out.joinpath("kept/health-notice").write_text(count)      # as health_weekly.py leaves it


class AfterAStart(unittest.TestCase):
    def world(self, **how):
        w = World(self, **how)
        w.kodi.watch(1, (1, 1)); w.kodi.store(1, page(last=episode(1, 2, "2026-12-18")))
        w.kodi.watch(2, (1, 1)); w.kodi.store(2, page(last=episode(1, 3, "2026-12-19")))
        w.kodi.watch(3, (2, 9)); w.kodi.store(3, page(last=episode(2, 10, "2026-12-20")))
        return w

    def test_the_lines_come_once_home_has_filled_and_once_a_start(self):
        w = self.world(); w.found("2\n")
        self.assertEqual(w.start(), [(50, "Up Next", "3 new episodes"), (50, "Health check", "2 problems")])
        self.assertEqual((w.kept("episodes-counted"), w.kept("health-notice")), (TODAY, None))
        self.assertEqual(w.start(), [])                              # the same day again: counted, and the check's line was shown
        w.kodi.store(1, page(last=episode(1, 3, "2026-12-21")))
        self.assertEqual(w.start(today="2026-12-21"), [(50, "Up Next", "1 new episode")])
        self.assertEqual([p.name for p in w.out.joinpath("kept").iterdir()], ["episodes-counted"])

    def test_nothing_new_and_nothing_wrong_shows_nothing(self):
        w = World(self)
        self.assertEqual(w.start(), []); self.assertEqual(w.kept("episodes-counted"), TODAY)
        for found in ("0\n", "", "many\n"):
            w.found(found)
            self.assertEqual(w.start(), [])

    def test_a_start_with_a_video_playing_or_no_word_on_one_is_passed_over_and_counted_at_the_next(self):
        for how in ({"players": [{"playerid": 1}]}, {"answers": False}, {"kodis": ()}, {"kodis": (("100", 5, 30), ("200", 34, None))}, {"kodis": (("100", 5, 30),)}):
            with self.subTest(how=how):
                w = self.world(**how); w.found("1\n")
                self.assertEqual(w.start(), [])
                self.assertEqual((w.kept("episodes-counted"), w.kept("health-notice")), (None, "1"))
                w.players, w.answers, w.kodis = [], True, (("300", 5, None),)
                self.assertEqual([line[1:] for line in w.start()], [("Up Next", "3 new episodes"), ("Health check", "1 problem")])

    def test_a_kodi_that_closed_before_it_answered_leaves_the_one_opened_after_it_to_its_own_start(self):
        w = self.world(kodis=(("100", 5, 8), ("200", 20, None)), listens=6)
        self.assertEqual(w.start(), []); self.assertIsNone(w.kept("episodes-counted"))
        w.kodis = (("200", 0, None),)                       # the second Kodi's own pass
        self.assertEqual(w.start(), [(51, "Up Next", "3 new episodes")])

    def test_a_line_kodi_did_not_take_is_kept_for_the_next_start(self):
        w = self.world(takes=False); w.found("2\n")
        self.assertEqual(w.start(), []); self.assertEqual((w.kept("episodes-counted"), w.kept("health-notice")), (None, "2"))

    def test_databases_that_cannot_be_counted_do_not_cost_the_other_line(self):
        w = self.world(); w.found("2\n")
        with mock.patch.object(notices, "new_episodes", side_effect=RuntimeError("?")): self.assertEqual(w.start(), [(50, "Health check", "2 problems")])
        self.assertIsNone(w.kept("episodes-counted"))

    def test_a_line_can_be_shown_with_a_number_of_ones_own_and_notes_nothing(self):
        w = World(self, kodis=(("100", 0, None),))
        with mock.patch.multiple(notices, OUT=w.out.as_posix()), mock.patch.object(on_device, "rpc", w.rpc), contextlib.redirect_stdout(io.StringIO()) as said:
            notices.main(["--episodes", "3"]); notices.main(["--problems", "1"])
            for wrong in (["--episodes"], ["--episodes", "0"], ["--episodes", "three"], ["--more", "3"], ["--problems", "2", "3"]):
                with self.subTest(wrong=wrong), self.assertRaises(SystemExit): notices.main(wrong)
            w.takes = False
            with self.assertRaisesRegex(SystemExit, "did not take"): notices.main(["--problems", "2"])
        self.assertEqual(w.shown, [(0, "Up Next", "3 new episodes"), (0, "Health check", "1 problem")])
        self.assertIn("shown: Up Next: 3 new episodes", said.getvalue()); self.assertEqual(list(w.out.iterdir()), [])       # nothing noted

    def test_the_notice_is_asked_of_kodi_the_way_kodi_takes_it(self):
        with mock.patch.object(on_device, "rpc", return_value="OK") as rpc: self.assertTrue(notices.show("Up Next", "3 new episodes"))
        rpc.assert_called_once_with("GUI.ShowNotification", title="Up Next", message="3 new episodes", image="info", displaytime=8000)

    def test_the_hook_only_acts_on_a_start_of_kodi_and_does_not_wait(self):
        hook = (ROOT / "kodi-notices.sh").read_text(encoding="utf8")
        self.assertIn('[ "$1" = "gameStart" ] && [ "$2" = "kodi" ] || exit 0', hook)
        self.assertRegex(hook, r'setsid nohup python3 "\$THEME/kodi_notices.py" >/dev/null 2>&1 &\nexit 0\n$')
        for name in ("kodi-notices.sh", "health_weekly"): self.assertFalse([b for b in (ROOT / name).read_bytes() if b < 9 or b == 13], name)


OK = [("OK", "Kodi: running and answering"), ("OK", "Theme files: all match the repo")]
USUAL = [("WARN", "Kodi: not running"), ("WARN", "Errors in kodi.log since Kodi started: plugin.video.youtube 2"), ("OK", "Theme files: all match the repo")]
WRONG = [("WARN", "Kodi: not running"), ("FAIL", "Patch kodi-polish.sh: missing forest-bloom-polish v9"), ("OK", "Skin files: all valid XML"),
         ("WARN", "Free space on /userdata: 8 GB")]


@unittest.skipUnless(sys.platform == "linux", "/proc")
class Launcher(unittest.TestCase):
    def test_what_stays_does_not_hold_the_launchers_pipes(self):
        """Batocera 44 starts Kodi only when every copy of its pipe is closed"""
        for name in ("kodi-notices",):
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                ran = pathlib.Path(d, "ran")
                pathlib.Path(d, name.replace("-", "_") + ".py").write_text("import time\nopen(%r, 'w').close(); time.sleep(4)\n" % str(ran))
                r, w = os.pipe()
                try:
                    subprocess.run(["bash", str(ROOT / (name + ".sh")), "gameStart", "kodi"], env={**os.environ, "KODI_THEME": d}, pass_fds=(w,),
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                finally: os.close(w)
                self.assertTrue(select.select([r], [], [], 2)[0], "still held"); self.assertEqual(os.read(r, 1), b""); os.close(r)
                end = time.time() + 3
                while not ran.exists() and time.time() < end: time.sleep(.05)
                self.assertTrue(ran.exists())


class Weekly(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.out = pathlib.Path(folder.name)
        self.found, self.playing, self.checks = OK, False, 0
        def check(theme): self.checks += 1; return self.found
        for patch in (mock.patch.object(notices, "OUT", self.out.as_posix()), mock.patch.object(health_weekly, "check", check),
                      mock.patch.object(health_weekly, "OWN", "/no/such/folder"),
                      mock.patch.object(health_weekly.os, "nice", create=True),       # or the rest of the tests run at the lowest priority
                      mock.patch.object(health_weekly, "playing", lambda: self.playing)):
            patch.start(); self.addCleanup(patch.stop)

    def kept(self): return sorted(p.name for p in self.out.iterdir())
    def days_ago(self, days): at = time.time() - days * 86400; os.utime(self.out / "health-checked", (at, at))

    def test_all_well_writes_and_shows_nothing(self):
        for self.found in (OK, USUAL):       # Kodi closed, and the few errors any evening leaves in its log
            health_weekly.main(); self.assertEqual(self.kept(), ["health-checked"]); self.days_ago(8)
        self.assertEqual(self.checks, 2)

    def test_something_wrong_goes_to_the_log_and_is_left_for_the_next_start_of_kodi(self):
        self.found = WRONG
        with mock.patch.object(health_weekly.time, "strftime", lambda f: "2026-12-20 04:10" + f[len("%Y-%m-%d %H:%M"):]): health_weekly.main()
        self.assertEqual(self.kept(), ["health-checked", "health-notice", "health.log"])
        self.assertEqual(self.out.joinpath("health-notice").read_text(), "2\n")
        self.assertEqual(self.out.joinpath("health.log").read_text(),
                         "2026-12-20 04:10  2 problems\n    FAIL  Patch kodi-polish.sh: missing forest-bloom-polish v9\n    WARN  Free space on /userdata: 8 GB\n")
        self.days_ago(8); self.found = OK; health_weekly.main()
        self.assertEqual(self.kept(), ["health-checked", "health.log"])       # put right since: nothing left to say; the log keeps what was

    def test_once_a_week(self):
        health_weekly.main(); health_weekly.main(); self.assertEqual(self.checks, 1)
        self.days_ago(6.9); health_weekly.main(); self.assertEqual(self.checks, 1)
        self.days_ago(7.1); health_weekly.main(); health_weekly.main(); self.assertEqual(self.checks, 2)

    def test_never_while_a_video_plays_and_without_word_from_kodi_a_day_later_at_most(self):
        health_weekly.main(); self.days_ago(7.5)
        self.playing = True; health_weekly.main()
        self.playing = None; health_weekly.main(); self.assertEqual(self.checks, 1)
        self.days_ago(8.1); health_weekly.main(); self.assertEqual(self.checks, 2)
        self.days_ago(30); self.playing = True
        with contextlib.redirect_stdout(io.StringIO()) as said: health_weekly.main(); health_weekly.main(now=True)
        self.assertEqual(self.checks, 2); self.assertIn("no check now", said.getvalue())

    def test_now_checks_whatever_the_day_and_prints_every_line(self):
        health_weekly.main(); self.found = WRONG
        with contextlib.redirect_stdout(io.StringIO()) as said: health_weekly.main(now=True)
        self.assertEqual(self.checks, 2); self.assertIn("OK    Skin files: all valid XML", said.getvalue()); self.assertIn("WARN  Kodi: not running", said.getvalue())
        self.assertEqual(self.out.joinpath("health-notice").read_text(), "2\n")

    def test_what_lies_back_is_told_once(self):
        """a crash that the last check told of is no news a week later; another one is"""
        day = lambda ago: time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - ago * 86400))
        crash = lambda ago: [("WARN", "Crashes of Kodi kept: 1, last %s in PyList_New+0x25 (/x)" % day(ago))]
        self.found = crash(2); health_weekly.main(); self.assertIn("health-notice", self.kept()); self.days_ago(7.5)
        self.found = crash(9.5); health_weekly.main(); self.assertNotIn("health-notice", self.kept()); self.days_ago(7.5)
        self.found = crash(1); health_weekly.main(); self.assertEqual((self.out / "health-notice").read_text(), "1\n")

    @unittest.skipIf(os.name == "nt", "programs without an ending need Linux")
    def test_other_parts_have_a_word_in_it(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(health_weekly, "OWN", d):
            for name, text, mode in (("remote.sh", "echo 'not running'; echo", 0o755), ("fine", "exit 0", 0o755), ("notes.txt", "echo no", 0o644),
                                     ("gone", "no such thing", 0o755)):
                pathlib.Path(d, name).write_text(("#!/bin/sh\n" if name != "gone" else "#!/no/where\n") + text + "\n"); os.chmod(os.path.join(d, name), mode)
            said = health_weekly.own(); self.assertEqual([t.split(":")[0] for _, t in said], ["gone", "remote"]); self.assertEqual(said[1], ("WARN", "remote: not running"))
            self.found = OK; health_weekly.main(); self.assertEqual((self.out / "health-notice").read_text(), "2\n")
        self.assertEqual(health_weekly.own("/no/such/folder"), [])

    def test_an_install_from_before_the_weekly_check_is_left_alone(self):
        self.found = None; health_weekly.main(); self.assertEqual(self.kept(), [])
        with contextlib.redirect_stdout(io.StringIO()) as said: health_weekly.main(now=True)
        self.assertIn("install the theme again", said.getvalue())

    def test_the_log_keeps_its_last_lines(self):
        self.found = WRONG
        for _ in range(health_weekly.KEEP // 3 + 5): health_weekly.main(); self.days_ago(8)
        lines = self.out.joinpath("health.log").read_text().splitlines()
        self.assertEqual(len(lines), health_weekly.KEEP); self.assertTrue(lines[-1].startswith("    WARN  Free space"))


class WeeklyCheck(unittest.TestCase):
    def test_a_check_that_cannot_be_made_or_takes_too_long_is_a_problem_and_no_crash(self):
        with tempfile.TemporaryDirectory() as theme:
            self.assertIsNone(health_weekly.check(theme))                         # nothing left by the installer
            pathlib.Path(theme, "health.json").write_text('{"version": "1.5.22", "marks"')
            found = health_weekly.check(theme)
            self.assertEqual(len(found), 1); self.assertRegex(found[0][1], "^Health check: could not be made")
            with mock.patch.object(health_weekly, "lines", side_effect=health_weekly.TooLong):
                self.assertEqual(health_weekly.check(theme), [("FAIL", "Health check: not finished after 180 s")])
            self.assertFalse(issubclass(health_weekly.TooLong, Exception))      # or on_device.ask() would take it for "Kodi does not answer" and go on

    @unittest.skipUnless(hasattr(health_weekly.signal, "SIGALRM"), "no alarm signal on Windows")
    def test_the_time_limit_ends_a_check_that_hangs_where_kodi_is_asked(self):
        def hangs(theme):
            try: time.sleep(20)
            except Exception: pass      # as on_device.ask() does around its wait for Kodi
            time.sleep(20)
        began = time.time()
        with mock.patch.object(health_weekly, "lines", hangs), mock.patch.object(health_weekly, "LIMIT", 1):
            self.assertEqual(health_weekly.check("x"), [("FAIL", "Health check: not finished after 1 s")])
        self.assertLess(time.time() - began, 5)

    def test_whether_something_plays(self):
        long_ago, now = time.time() - 3600, time.time() - 30
        for running, started, players, said in ((False, None, None, False), (True, long_ago, [], False), (True, long_ago, [{"playerid": 1}], True), (True, long_ago, None, None),
                                                (True, now, [], True),          # Kodi is just starting: its add-ons may not answer yet, and that would read as a frozen start
                                                (True, None, [], False)):       # when it started cannot be read: that holds nothing up
            with mock.patch.object(on_device, "running", lambda name="kodi.bin": running), mock.patch.object(on_device, "rpc", lambda *a, **k: players), \
                 mock.patch.object(on_device, "started", lambda name="kodi.bin": started):
                self.assertIs(health_weekly.playing(), said, (running, started, players))

    def test_only_what_is_wrong_counts(self):
        self.assertEqual(health_weekly.problems(USUAL), [])
        self.assertEqual([level for level, _ in health_weekly.problems(WRONG)], ["FAIL", "WARN"])
        self.assertEqual(health_weekly.problems([("FAIL", "Kodi: running but not answering")]), [("FAIL", "Kodi: running but not answering")])


if __name__ == "__main__":
    unittest.main()
