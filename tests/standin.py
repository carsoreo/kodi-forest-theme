"""A whole device to install on: a throwaway folder laid out as the TV box or the mobile device, with the installer of any version of
this repository run on it for real. Only ssh is replaced: what would go to the device runs here.

    python tests/standin.py <repository folder> <tv|deck> <folder of the device> [install.py's own words, or "start"]

test_whole_install.py uses it. The version it runs is the one in the repository folder."""
import importlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GENRES = ("guid-00000001", "guid-00000002")
GUI = """<settings version="2">
    <setting id="lookandfeel.skin">skin.arctic.fuse.2</setting>
    <setting id="lookandfeel.skincolors">Forest bloom</setting>
    <setting id="locale.language">resource.language.%s</setting>
    <setting id="locale.use24hourclock" default="true">regional</setting>
    <setting id="locale.temperatureunit" default="true">regional</setting>
    <setting id="filelists.allowfiledeletion" default="true">false</setting>
    <setting id="videolibrary.updateonstartup" default="true">false</setting>
    <setting id="videolibrary.backgroundupdate" default="true">false</setting>
</settings>
"""
SKIN = '<settings version="2">\n    <setting id="focuscolor.name" type="string">fff3f1ea</setting>\n    <setting id="hubs.menustyle" type="string">Text</setting>\n    <setting id="Shortcuts.RebuildDateTime" type="string">1</setting>\n</settings>\n'
# in every Python of the device: Kodi is closed, and "bash" is the one that runs the scripts, not WSL's
SITE = '''import subprocess, time
run = subprocess.run
def standin(a, *b, **k):
    if a[0] in ("pgrep", "pkill"): return subprocess.CompletedProcess(a, 1, "" if k.get("text") else b"", "")
    return run([%r if a[0] == "bash" else a[0], *a[1:]], *b, **k)
subprocess.run = standin
time.time = lambda now=time.time: 1.7e9
import os
if os.environ.get("FOREST_BREAK"):          # the disk is full from this many files on: test_remove.py
    replace, left = os.replace, [int(os.environ["FOREST_BREAK"])]
    def full(*a, **k):
        left[0] -= 1
        if left[0] < 0: raise OSError("no room")
        return replace(*a, **k)
    os.replace = full
'''


def places(root, device):
    """the folders as they lie on that device, under this one"""
    root = Path(root).as_posix()
    if device == "tv":
        tv = root + "/userdata/system"
        return {"kodi": tv + "/.kodi", "theme": tv + "/kodi-theme", "scripts": tv + "/scripts", "backups": tv + "/kodi-backups", "drives": [], "sd": None}
    data = root + "/home/deck/.var/app/tv.kodi.Kodi/data"; library = root + "/home/deck/.local/share/kodi-forest"
    return {"kodi": data, "theme": data + "/kodi-theme", "scripts": library, "backups": library + "/backups", "drives": [], "sd": None}


def make(root, device, skin, language="en_us", tabs=None):
    """a device that has Kodi, the skin and its menus set up, and not the theme. skin: a folder with the add-ons"""
    d = places(root, device); kodi = Path(d["kodi"]); shutil.copytree(skin, kodi / "addons", dirs_exist_ok=True); user = kodi / "userdata"
    (kodi / "addons/skin.arctic.fuse.2/fonts").mkdir(exist_ok=True)
    nodes = user / "addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"; nodes.mkdir(parents=True); (user / "Database").mkdir()
    (user / "addon_data/skin.arctic.fuse.2").mkdir(); (user / "addon_data/plugin.video.themoviedb.helper").mkdir()
    (user / "addon_data/skin.arctic.fuse.2/settings.xml").write_text(SKIN, newline="\n"); (user / "guisettings.xml").write_text(GUI % language, newline="\n")
    menu = json.loads((HERE / "fixtures/home-menu.json").read_text("utf-8"))
    for t in menu:
        t["label"] = (tabs or {}).get(t["label"], t["label"])
        t["widgets"] = [w for w in t["widgets"] if "forest" not in w.get("guid", "") and "fbbrowse" not in w.get("path", "")]       # as it was before the theme added to it
    (nodes / "skinvariables-shortcut-1101menu.json").write_text(json.dumps(menu, indent=4), "utf-8")
    genre = lambda n: {"label": n, "icon": n + ".png", "path": "plugin://plugin.video.themoviedb.helper/?info=trakt&genre=" + n}
    for g in GENRES:
        (nodes / ("skinvariables-shortcut-1101menu-customnode-%s.json" % g)).write_text(json.dumps([genre(n) for n in ("Action", "Holiday", "Suspense", "War", "Western")]))
    fen = kodi / "addons/plugin.video.fenlight"; shutil.rmtree(fen, ignore_errors=True); fen.mkdir(parents=True)        # a Fen Light that has every list the theme asks for
    code = "\n".join((HERE.parent / n).read_text("utf-8") for n in ("kodi_home_rows.py", "browse-art/browse_menu.py"))
    (fen / "lists.py").write_text("# " + " ".join(sorted(set(re.findall(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b", code)) | {"people", "discover", "search", "favorites", "main"})))
    if device == "deck":        # the installer keeps a mobile device up to date that has the theme's colour file
        (kodi / "addons/skin.arctic.fuse.2/colors").mkdir(exist_ok=True)
        shutil.copyfile(HERE.parent / "Forest bloom.xml", kodi / "addons/skin.arctic.fuse.2/colors/Forest bloom.xml")
    else:
        theme = Path(d["theme"]); theme.mkdir()
    shim = Path(root, "shim"); shim.mkdir()
    py = '#!/bin/sh\nexec "%s" "$@"\n' % Path(sys.executable).as_posix()
    services = '#!/bin/sh\nd="${0%/*}/on"; mkdir -p "$d"\ncase $1 in list) for f in "$d"/*; do [ -e "$f" ] && echo "${f##*/};*"; done;; enable) : > "$d/$2";; disable) rm -f "$d/$2";; esac\nexit 0\n'
    for name, body in (("python", py), ("python3", py), ("pgrep", "#!/bin/sh\nexit 1\n"), ("batocera-services", services)):
        (shim / name).write_bytes(body.encode())
        (shim / name).chmod(0o755)
    return d


def environment(root, bash):
    shim = Path(root, "shim"); (shim / "sitecustomize.py").write_text(SITE % bash)
    out = {k: v for k, v in os.environ.items() if k not in ("KODI_DIR", "KODI_THEME")}
    return dict(out, PATH=os.pathsep.join([str(shim), str(Path(bash).parent), os.environ["PATH"]]), PYTHONPATH=str(shim),
                FOREST_ROOT=Path(root).as_posix(), HOME=Path(root, "home/deck").as_posix(),
                USERPROFILE=str(Path(root, "home/deck")), FOREST_STANDIN=json.dumps({"bash": bash}), PYTHONIOENCODING="utf-8")


def run(repository, device, root, bash, *words):
    r = subprocess.run([sys.executable, str(Path(__file__)), str(repository), device, str(root), *words], env=environment(root, bash),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def main(repository, device, root, *words):
    """in a process of its own, as the versions of install.py have the same names"""
    sys.path[:0] = [repository]; os.chdir(root); install = importlib.import_module("install"); d = places(root, device); bash = json.loads(os.environ["FOREST_STANDIN"])["bash"]
    if words == ("start",):        # what Batocera does when Kodi starts, less the parts that need a running one
        for name in sorted(os.listdir(d["scripts"])):
            if name.endswith(".sh") and name not in ("kodi-notices.sh", "kodi-volume.sh", "aa-kodi-settings-guard.sh"):
                r = subprocess.run([bash, d["scripts"] + "/" + name, "gameStart", "kodi"],
                                   env=dict(os.environ, KODI_DIR=d["kodi"], KODI_THEME=d["theme"]), capture_output=True, text=True, encoding="utf-8")
                print(r.stdout + r.stderr, end="")
                if r.returncode: sys.exit("%s: %d" % (name, r.returncode))
        return
    install.DEVICES[device] = dict(install.DEVICES[device], **d)
    if device == "tv": install.TV = d["theme"].rsplit("/", 1)[0]
    if hasattr(install, "settle"): install.settle = lambda device: None
    art = {"%s/%s" % (name, p.name): b"night " + p.name.encode() for name, src in install.GRAPHICS.items() for p in (Path(repository) / src).glob("*.*")}
    art["player/ring-arc.png"] = b"ring"
    install.night_art = lambda: art
    if os.environ.get("FOREST_CUT"):        # the cut-down files of tests/fixtures do not have every place that is patched
        steps = install.steps; install.steps = lambda *a: [(n, c, [] if any(w in n for w in ("polish", "player", "six", "small", "night")) else m) for n, c, m in steps(*a)]
    ssh = subprocess.run
    def here(a, **k):
        if a[0] != "ssh": return ssh(a, **k)
        return ssh([sys.executable, "-"], input=k["input"], stdout=k["stdout"])
    install.subprocess.run = here
    if hasattr(install, "command"): install.command([device, *words])
    else: install.main(device, *words)


if __name__ == "__main__": main(*sys.argv[1:])
