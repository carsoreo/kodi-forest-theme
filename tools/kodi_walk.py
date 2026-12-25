"""Takes a picture of Kodi's main screens on a device, to look at before and after a change.

    python tools/kodi_walk.py tv                           the usual screens
    python tools/kodi_walk.py tv --scenes title,settings   only these
    python tools/kodi_walk.py tv --against <folder>        also: which screens changed since an earlier walk, with
                                                           a side-by-side sheet of each
    python tools/kodi_walk.py tv --scenes back --rounds 40
                                                           a stress test, no pictures: opens a list and leaves it, over and
                                                           over, for seven minutes at most
    python tools/kodi_walk.py tv --now                     do not wait for two minutes without a press on the device

Scenes: tabs, row, genres, options, title, settings, dialog (the usual ones), music (the Music tab's card),
seasons, episodes, films (each opens one add-on folder), back (the stress test). Use "deck" for the mobile device.
The pictures go to tests/upstream/scratch/walk-<time>/, which git ignores. It changes no setting in Kodi; the rules it
keeps are in tools/walk_on_device.py and CONTRIBUTING.md, "Testing on a device". It starts only when nobody has used
Kodi for two minutes: --now skips that wait, for when the last presses were this tool's own."""
import json, pathlib, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install


def sheet(old, new, to):
    """earlier | now, side by side. Needs Pillow, as the installer does"""
    from PIL import Image
    a, b = (Image.open(p).convert("RGB") for p in (old, new))
    both = Image.new("RGB", (a.width + b.width + 20, max(a.height, b.height)), "white")
    both.paste(a, (0, 0)); both.paste(b, (a.width + 20, 0)); both.save(to, quality=88)


NOTICE = 0.5        # percent of a picture: the clock alone moves less than this


def changed(old, new):
    """how much of a picture differs from the earlier one, in percent of its area"""
    from PIL import Image, ImageChops
    a, b = (Image.open(p).convert("L") for p in (old, new))
    if a.size != b.size: return 100.0
    return 100.0 * ImageChops.difference(a, b).point(lambda v: 255 if v > 24 else 0).histogram()[255] / (a.width * a.height)


def compare(before, out, shots):
    """the lines to print, and a sheet beside each picture that changed"""
    old = {bare(p.name): p for p in pathlib.Path(before).glob("[0-9][0-9]-*.png")}
    pairs = sorted(((changed(old[bare(n)], out / n), n) for n in shots if bare(n) in old), reverse=True)
    lines = ["%5.1f%%  %s" % (share, bare(n)[:-4]) for share, n in pairs if share >= NOTICE]
    for share, n in pairs:
        if share >= NOTICE: sheet(old[bare(n)], out / n, out / ("sheet-" + bare(n)[:-4] + ".jpg"))
    new = [bare(n)[:-4] for n in shots if bare(n) not in old]
    return (["%d of %d screens changed since %s%s" % (len(lines), len(pairs), before, ", each with a sheet-<name>.jpg (earlier | now):" if lines else "")] + lines
            + (["no earlier picture of: " + ", ".join(new)] if new else []))


def bare(name):
    """a picture's name without its number, which moves when a scene is skipped"""
    return name.split("-", 1)[1]


def main(device, scenes=None, against=None, now=False, limit=420, rounds=None):
    if against:         # before anything is pressed on the device
        if not any(pathlib.Path(against).glob("[0-9][0-9]-*.png")): sys.exit("No pictures of an earlier walk in " + against)
        try: import PIL
        except ImportError: sys.exit("--against needs Pillow: pip install pillow")
    install.settle(device); d = install.DEVICES[device]; name = time.strftime("walk-%Y%m%d-%H%M%S")
    data = dict(d, name=name, limit=limit, now=now, rounds=rounds and int(rounds), scenes=scenes.split(",") if scenes else None)
    code = "DATA = %r\n" % data + (ROOT / "tools/walk_on_device.py").read_text("utf-8")
    try: r = subprocess.run(install.SSH + [device, "python3 -"], input=code.encode("utf-8"), stdout=subprocess.PIPE, timeout=limit + 300)
    except subprocess.TimeoutExpired: sys.exit("No answer from %s in time. A walk ends by itself: wait ten minutes before the next one." % device)
    if r.returncode == 255: sys.exit("Cannot reach %s over ssh. Is it on and awake?" % device)
    try: seen = json.loads(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])       # the last line: a login may print before it
    except (IndexError, ValueError): sys.exit("The walk on %s gave no result (exit code %d)." % (device, r.returncode))
    # what went wrong first: the fetch below can fail too
    for line in seen.get("said", []): print(line)
    for scene, why in seen["skipped"].items(): print("skipped %s: %s" % (scene, why))
    if seen["stopped"]: print("STOPPED: " + seen["stopped"])
    if seen["shots"]:
        out = ROOT / "tests/upstream/scratch" / name; out.mkdir(parents=True)
        scp = ["scp", "-q", "-o", "BatchMode=yes", "-o", "LogLevel=ERROR"]
        try:
            subprocess.run(scp + ["%s:%s/*.png" % (device, seen["folder"]), str(out)], check=True)
            subprocess.run(install.SSH + [device, "rm -r '%s'" % seen["folder"]], check=True)       # its own folder, named by the time
        except subprocess.CalledProcessError: sys.exit("The pictures could not be fetched: they are still on %s in %s" % (device, seen["folder"]))
        print("%d pictures in %s" % (len(seen["shots"]), out))
        if against: print("\n".join(compare(against, out, seen["shots"])))
    if seen["stopped"]: sys.exit(1)


if __name__ == "__main__":
    args = sys.argv[1:]; options = {}
    while len(args) > 1:
        if args[-1] == "--now": options["now"] = True; args = args[:-1]
        elif len(args) >= 3 and args[-2] in ("--scenes", "--against", "--rounds"): options[args[-2][2:]] = args[-1]; args = args[:-2]
        else: break
    if len(args) != 1 or args[0] not in install.DEVICES: sys.exit(__doc__)
    main(args[0], **options)
