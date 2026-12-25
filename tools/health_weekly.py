"""TV: the health check once a week, on the box itself, without the computer. The Batocera service health_weekly starts
this every hour; it does nothing until a week has passed since the last check, and nothing while a video plays or
in Kodi's first two minutes.

It is the check of `python install.py tv --check`: the same questions (on_device.py) and the same lines
(health_check.py), held against what the installer left in health.json: the version, the patch marks and the hash of
every theme file. It only reads, at the lowest priority, and gives up after LIMIT seconds.

All well: nothing is written and nothing is shown. "Kodi: not running" is no problem here, and the errors in kodi.log
are left to --check: an evening of browsing leaves a few harmless ones. Something wrong: the lines are added to
health.log in kodi_notices.OUT and their number is left for kodi_notices.py, which shows "Health check: 2 problems"
once, at the next start of Kodi. What lies back, a crash, is told once: the next week only if there
was another one.

Other parts of the box can have a word in it: every executable file in OWN is run, and each line that it prints is a problem.

    health_weekly.py           the hourly call: a check when one is due
    health_weekly.py --now     a check now, whatever the day, with every line printed
"""
import json, os, re, signal, subprocess, sys, time
import forest_settings, health_check, kodi_notices, on_device        # beside this file, on the TV too

THEME = os.environ.get("KODI_THEME", "/userdata/system/kodi-theme")
OWN = os.environ.get("KODI_HEALTH_OWN", "/userdata/system/health.d")
WEEK, LIMIT, KEEP = 7 * 86400, 180, 400         # seconds between checks; seconds a check may take; lines the log keeps
STARTING = 120                                  # seconds after a start of Kodi in which its add-ons may not answer yet
QUIET = ("Kodi: not running", "Errors in kodi.log", "Games button: its add-on")       # the last one: a choice, and it would come back every week


def lines(theme):
    """every line of the health check; None where the installer left nothing to hold it against (an older install)"""
    try:
        with open(theme + "/health.json", encoding="utf-8") as f: left = json.load(f)
    except OSError: return None
    marks = {script: set(found) for script, found in left["marks"].items()}
    seen = on_device.look(dict(left["device"], paths=sorted(set().union(*left["files"].values())), tests=left["tests"],
                               marks=sorted(set().union(*marks.values()))))
    if not seen["settings"]["games_button"]: marks = {script: found for script, found in marks.items() if not script.endswith("kodi-tabs-games.sh")}      # switched off since
    night = bool(seen["has"].get("night"))       # Forest night can be switched off on the box: its graphics and marks are then not missed
    want = left["files"]["night" if night else "day"]
    if not night: marks = {script: found for script, found in marks.items() if not script.endswith("kodi-night.sh")}
    return health_check.report(seen, marks, {p: seen["hashes"][p] for p in sorted(want) if seen["hashes"][p] != want[p]}, left["version"])


def problems(found, since=0):
    """since: when the last check was. "last 2026-12-24 10:00" in a line says when it happened"""
    def told(text):
        try: days = [time.mktime(time.strptime(d, "%Y-%m-%d %H:%M")) for d in re.findall(r"last (\d{4}-\d\d-\d\d \d\d:\d\d)", text)]
        except (ValueError, OverflowError): return False
        return bool(days) and max(days) + 60 <= since          # the minute it happened in
    return [(level, text) for level, text in found if level != "OK" and not text.startswith(QUIET) and not told(text)]


def own(folder=None):
    """what the checks of the other parts say"""
    found, folder = [], folder or OWN
    try: names = sorted(os.listdir(folder))
    except OSError: return []
    for name in names:
        path = os.path.join(folder, name)
        if name.startswith(".") or not os.path.isfile(path) or not os.access(path, os.X_OK): continue
        try: said = subprocess.run([path], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30).stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired: said = "no answer after 30 s"
        except OSError as e: said = str(e)
        found += [("WARN", "%s: %s" % (os.path.splitext(name)[0], line.strip()[:200])) for line in said.splitlines()[:5] if line.strip()]
    return found


class TooLong(BaseException): pass      # not an Exception: on_device.py passes over those where it asks Kodi


def check(theme):
    """lines() within LIMIT seconds. A check that cannot be made is a problem too"""
    def late(*a): raise TooLong
    alarm = getattr(signal, "SIGALRM", None)        # not on Windows, where only the tests run this
    if alarm: signal.signal(alarm, late); signal.alarm(LIMIT)
    try: return lines(theme)
    except TooLong: return [("FAIL", "Health check: not finished after %d s" % LIMIT)]
    except Exception as e: return [("FAIL", "Health check: could not be made (%r)" % e)]
    finally:
        if alarm: signal.alarm(0)


def playing():
    """True while something plays in Kodi or Kodi is just starting, None when Kodi is open and does not say, else False"""
    if not on_device.running(): return False
    if time.time() - (on_device.started() or 0) < STARTING: return True
    players = on_device.rpc("Player.GetActivePlayers")
    return None if players is None else bool(players)


def main(now=False):
    stamp, notice, log = (kodi_notices.kept(n) for n in ("health-checked", "health-notice", "health.log"))
    try: since = os.path.getmtime(stamp)
    except OSError: since = 0
    late = time.time() - since - WEEK if since else WEEK          # seconds past the week
    if (late < 0 or not forest_settings.get("weekly_check")) and not now: return
    busy = playing()
    if busy: return print("Kodi is playing or just starting: no check now.") if now else None
    if busy is None and late < 86400 and not now: return        # no word from Kodi on a video: an hour later, for a day at most
    try: os.nice(19)
    except (AttributeError, OSError): pass
    found = check(THEME)
    if found is None: return print("No health.json in %s: install the theme again." % THEME) if now else None
    found = found + own()
    if now: health_check.show(found)
    wrong = problems(found, since)
    kodi_notices.save(stamp, time.strftime("%Y-%m-%d %H:%M\n"))
    if wrong:
        new = ["%s  %s" % (time.strftime("%Y-%m-%d %H:%M"), kodi_notices.words(len(wrong), "problem"))] + ["    %-4s  %s" % w for w in wrong]
        kodi_notices.save(log, "\n".join((on_device.read(log).splitlines() + new)[-KEEP:]) + "\n")
        kodi_notices.save(notice, "%d\n" % len(wrong))
    elif os.path.exists(notice): os.remove(notice)      # put right since: nothing left to say


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--now"]): sys.exit(__doc__)
    main(bool(sys.argv[1:]))
