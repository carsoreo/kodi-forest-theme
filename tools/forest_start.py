#!/usr/bin/env python3
"""What the settings page in Kodi (script.forest.settings) leaves to do before Kodi's next start, done on the device itself, without a
computer. Everything it runs is in the theme folder already; install.py runs the same.

    forest_start.py <kodi dir> <theme dir>                  Kodi closed: on the TV at each start of Kodi (zz-kodi-night.sh)
    forest_start.py <kodi dir> <theme dir> live <setting>...    Kodi open: from the page, on a device where nothing runs before Kodi
                                                            starts. Only files that Kodi reads at its start are changed. A line
                                                            "live: ..." says what the page has to set in Kodi itself

What has to wait is in later.json in the theme folder: {"do": the settings, "add" and "remove": rows of Home}. It goes once all of it is done.
On a device where nothing runs before Kodi starts it waits for the page to be left while nothing plays."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import forest_settings

ROWS = "kodi_home_rows.py choice"
MENUS = {"genre_folders": ("genre_folders.py",), "tabs": ("genre_folders.py", "browse_menu.py", "kodi_home_rows.py"), "rows": (ROWS,)}      # these change the skin's menus
POLISH = ("deck-kodi-polish.sh", "kodi-text-motion.sh", "tmdbh-small-fixes.sh", "kodi-night.sh")
LOOK = {"accent": ("kodi-night.sh",), "date": POLISH, "suggestions": POLISH}          # on the TV its start scripts do these every time
LATER = "/later.json"
ALL = (*MENUS, *LOOK, *forest_settings.SWITCHES)


def rows(theme):
    """{"add": rows of Home that are to come, "remove": those that are to go}"""
    found = forest_settings.load(theme + LATER); return {k: [n for n in forest_settings.ROWS if n in found[k]] if isinstance(found.get(k), list) else [] for k in ("add", "remove")}


def waiting(theme):
    found = forest_settings.load(theme + LATER).get("do"); return [n for n in ALL if n in found] if isinstance(found, list) else []


def leave(names, theme, add=(), remove=()):
    """for the next start, with what waits already: a row to come that is to go now is as Home has it, and the other way round"""
    now = rows(theme)
    add, remove = ([n for n in now[a] if n not in new_b] + [n for n in new_a if n not in now[a] + now[b]] for a, b, new_a,
                   new_b in (("add", "remove", add, remove), ("remove", "add", remove, add)))
    names = [n for n in ALL if n in {*waiting(theme), *names} and (n != "rows" or add or remove)]
    if names: forest_settings.write(theme + LATER, {"do": names, "add": add, "remove": remove})
    elif os.path.exists(theme + LATER): os.remove(theme + LATER)


def jobs(names, live):
    """what to run for these settings, each once and in this order. """
    found = [j for n in ("genre_folders", "tabs", "rows") if n in names for j in MENUS[n]] + [j for n in ("date", "suggestions", "accent") if n in names and live for j in LOOK[n]]
    return [j for n, j in enumerate(found) if j not in found[n + 1:]] if live else list(dict.fromkeys(found))


def run(job, kodi, theme, live):
    """(did it go well, what it said)"""
    name, *more = job.split(); more += [json.dumps(rows(theme))] if job == ROWS else []; path = theme + "/" + name
    if not os.path.exists(path): return True, ""          # not on this device: genre folders are the TV's
    env = dict(os.environ, KODI_DIR=kodi, KODI_THEME=theme, **({"FOREST_LIVE": "1"} if live else {}))
    with tempfile.TemporaryDirectory() as shim:
        python = shutil.which("python3") or shutil.which("python") or sys.executable
        for n in ("python", "python3"):          # as the scripts call it, whatever this device names it
            if not shutil.which(n) and os.name != "nt": os.symlink(python, shim + "/" + n)
        env["PATH"] = shim + os.pathsep + env.get("PATH", "/usr/bin:/bin")
        command = [python, path, *more] if name.endswith(".py") else ["bash", path, *((kodi, theme, "refresh") if name == "kodi-night.sh" else ("manual",))]
        try:
            r = subprocess.run(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
                               errors="replace", timeout=90, cwd=theme)
        except (OSError, subprocess.SubprocessError) as e: return False, str(e)
    return r.returncode == 0, r.stdout


def main(kodi, theme, *words):
    live = words[:1] == ("live",); names = list(dict.fromkeys([*words[1:], *waiting(theme)])) if live else waiting(theme); good = True; was = forest_settings.load(theme + LATER)
    if live and {"text", "motion"} & {*names}:
        forest_settings.pace(kodi, theme)
        print("".join("live: bool %s %s\n" % (switch, str(forest_settings.get(n, theme) == on).lower()) for n, (switch, on) in forest_settings.SWITCHES.items()), end="")
    if not live:
        print("".join("settings: %s\n" % l
                      for l in dict.fromkeys(forest_settings.region(kodi, theme) + forest_settings.others(kodi, theme) + forest_settings.skin(kodi, theme))), end="")
    for job in jobs(names, live):
        done, said = run(job, kodi, theme, live); good &= done; print(said.strip() or job)
        if not done: print("%s: did not work" % job)
    if live:
        if not good: leave(names, theme)
        elif os.path.exists(theme + LATER) and forest_settings.load(theme + LATER) == was: os.remove(theme + LATER)          # not what came in meanwhile
        if good: print("live: done")
    elif names:          # also when one failed: it would fail at every start
        rebuild(kodi); os.remove(theme + LATER)
    return 0 if good else 1


def rebuild(kodi):
    """the skin makes its menus anew when this value has changed; the genre folders' script leaves that to whoever runs it"""
    path = kodi + "/userdata/addon_data/%s/settings.xml" % forest_settings.SKIN
    try:
        with open(path, encoding="utf-8", newline="") as f: old = f.read()
    except OSError: return
    new = forest_settings.menus_anew(old)
    if new != old: forest_settings.save(path, new)


if __name__ == "__main__":
    if len(sys.argv) < 3: print(__doc__); sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
