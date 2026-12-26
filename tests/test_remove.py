"""python install.py tv --remove (tools/forest_remove.py): whole installs on the stand-in of both devices, and off again. What is there then has to be
what was there before, byte by byte. With the real skin the same (tests/upstream)."""
import apart        # first: the settings of this machine stay out of it
import contextlib, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / n) for n in ("tests", "tools", "night", "")]
import forest_remove, install, on_device, standin
import test_install, test_whole_install, test_tv_scripts
from test_tv_scripts import BASH, SKIN, UPSTREAM

SIDES = re.compile(r"(.+)\.(orig|pre-(?!deck)[a-z0-9]+)$")
MENU = "skinvariables-shortcut-1101menu.json"


def tearDownModule(): test_whole_install.tearDownModule()


def real():
    """the add-ons of tests/upstream/tv as their authors made them: of what a script has saved beside a file the one without anything of the theme"""
    if "real" not in test_tv_scripts._templates:
        out = Path(tempfile.mkdtemp(prefix="kodi-tv-real-")); mark = re.compile(forest_remove.SAVED[forest_remove.SKIN][1]); sides = {}
        for folder in (UPSTREAM, UPSTREAM.parent / "deck"):          # the same version of the skin: what one device has no clean copy of, the other has
            for p in folder.rglob("*"):
                if (m := SIDES.match(p.name)) and (folder == UPSTREAM or m[2] != "pre-six"): sides.setdefault(p.relative_to(folder).parent / m[1], []).append(p)
        for p in UPSTREAM.rglob("*"):
            if not p.is_file() or SIDES.match(p.name) or ".bak-" in p.name or "Forest" in p.name or "__pycache__" in p.parts or p.name.startswith(".forest"): continue
            clean = [s for s in sides.get(p.relative_to(UPSTREAM), ()) if not mark.search(s.read_bytes())]; to = out / p.relative_to(UPSTREAM); to.parent.mkdir(parents=True, exist_ok=True)
            data = min((s.read_bytes() for s in clean), key=len) if clean else p.read_bytes()
            if p.name == "strings.po":
                for ours, was in forest_remove.TOLD: data = data.replace(ours, was)
            if p.name == "script-skinvariables-generator-includes-.xml": data = b"<includes/>\n"          # the skin's copy of the menus, made anew when they change
            to.write_bytes(data)
        test_tv_scripts._templates["real"] = out
    return test_tv_scripts._templates["real"]


class Device:
    """the stand-in, with what a device in use has besides"""
    def __init__(self, case, name, upstream=False, hands=False):
        self.root, d = test_whole_install.device(case, name); self.name, self.d = name, d; self.kodi, self.theme = d["kodi"], d["theme"]; self.user = self.kodi / "userdata"; skin = self.kodi / "addons/skin.arctic.fuse.2"
        if upstream: shutil.rmtree(self.kodi / "addons/plugin.video.themoviedb.helper"); shutil.rmtree(skin); shutil.copytree(real(), self.kodi / "addons", dirs_exist_ok=True); (skin / "fonts").mkdir(exist_ok=True); shutil.copy(ROOT / "Forest bloom.xml", skin / "colors")
        else:
            helper = self.kodi / "addons/plugin.video.themoviedb.helper"; icons = helper / "resources/icons/trakt"; icons.mkdir(parents=True); (icons / "a.png").write_bytes(ICON); (helper / "fanart.jpg").write_bytes(b"blue logo")
        self.bloom = skin / "colors/Forest bloom.xml"
        self.nodes = self.user / "addon_data/script.skinvariables/nodes/skin.arctic.fuse.2"; self.menu = self.nodes / MENU
        self.gui, self.skin = self.user / "guisettings.xml", self.user / "addon_data/skin.arctic.fuse.2/settings.xml"
        for p in self.nodes.glob("*.json"): p.write_text(json.dumps(json.loads(p.read_text("utf-8")), indent=4), "utf-8", newline="\n")          # as the skin's add-on writes them
        self.gui.write_text(self.gui.read_text("utf-8").replace('skincolors">Forest bloom<', 'skincolors" default="true">SKINDEFAULT<'), "utf-8", newline="\n")
        self.skin.write_text(self.skin.read_text("utf-8").replace("</settings>", '    <setting id="revertselectedtext" type="bool">true</setting>\n    <setting id="furniture.enablecolourratings" type="bool">true</setting>\n</settings>'),
                             "utf-8", newline="\n")
        db = self.user / "Database"
        with contextlib.closing(sqlite3.connect(db / "Addons33.db")) as c, c:
            c.execute("create table installed (id integer primary key, addonID text unique, enabled bool, installDate text, disabledReason integer not null default 0)")
            c.execute("create table update_rules (id integer primary key, addonID text, updateRule integer)")
            c.executemany("insert into installed (addonID, enabled) values (?, 1)", [("skin.arctic.fuse.2",), ("plugin.video.themoviedb.helper",)])
            c.execute("insert into update_rules (addonID, updateRule) values ('plugin.video.themoviedb.helper', 1)")          # switched off by whoever uses it
        with contextlib.closing(sqlite3.connect(db / "Textures13.db")) as c, c:
            c.execute("create table texture (id integer primary key, url text, cachedurl text)"); c.execute("create table sizes (idtexture integer, size integer)")
        if name == "deck":          # the stand-in brings things of the theme's: its colour file, its add-on, and a file of the skin that was changed by hand
            if not hands: shutil.copy(ROOT / "tests/fixtures/tv/addons" / SKIN / "Includes_Background.xml", skin / "1080i")
            shutil.rmtree(self.kodi / "addons/context.deck.download/", True)
        self.note()
        if name == "deck": (self.kodi / "addons/context.deck.download").mkdir()

    def note(self):
        """how it is now is how it has to be in the end"""
        self.was = self.files()
        self.was.pop(self.bloom.relative_to(self.root).as_posix(), None)

    def files(self):
        """everything, less the copies in the backups and what only the stand-in has"""
        backups = self.d["backups"].relative_to(self.root).as_posix() + "/"
        return {n: p.read_bytes().replace(b"\r\n", b"\n") for p in self.root.rglob("*") if p.is_file() for n in [p.relative_to(self.root).as_posix()]
                if not n.startswith((backups, "shim/")) and "__pycache__" not in n and not n.endswith((".db", "last-good/checked"))}

    def go(self, *words): return test_whole_install.go(self.root, self.name, *words)
    def on(self, *words): self.go(*words); self.go(*words); self.name != "tv" or self.go("start")
    def rows(self, table, what="addonID"):
        with contextlib.closing(sqlite3.connect(self.user / "Database/Addons33.db")) as c: return sorted(r[0] for r in c.execute("select %s from %s" % (what, table)))
    def text(self, path): return path.read_text("utf-8")
    def fields(self, path): return dict(re.findall(r'id="([^"]+)"[^>]*>([^<]*)<', self.text(path)))
    def copy_back(self):
        """as the last line of the command says"""
        folder = Path(on_device.copy_of(self.newest().as_posix(), self.root.as_posix())); shutil.copytree(folder, self.root, dirs_exist_ok=True)
    def newest(self): return max(self.d["backups"].glob("removed-*"), key=lambda p: p.name)
    def edit(self, path, change): said = json.loads(self.text(path)); change(said); path.write_text(json.dumps(said, indent=4), "utf-8", newline="\n")


# a small picture in red, as TMDb Helper's are
def icon():
    import struct, zlib
    part = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + b"".join(b"\xee\x22\x22" if 8 < x < 24 and 8 < y < 24 else b"\x20\x20\x20" for x in range(32)) for y in range(32))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 32, 32, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")
ICON = icon()


@unittest.skipUnless(BASH, "bash not found")
class Case(unittest.TestCase):
    maxDiff = 3000; upstream = False
    def device(self, name="tv"): return Device(self, name, self.upstream)

    def same(self, device, but=()):
        """as before, but for the settings of the theme, which stay"""
        now = {n: data for n, data in device.files().items() if not re.search(r"(^|/)forest\.json(\.lock)?$", n) or n in device.was}; was = device.was
        self.assertEqual({n: "new" if n not in was else "gone" if n not in now else "changed" for n in {*now, *was} if now.get(n) != was.get(n)}, dict(but))


class Both(Case):
    def test_there_and_back(self):
        for name in ("tv", "deck"):
            with self.subTest(device=name):
                d = self.device(name); d.on(); on = d.files()
                self.assertGreater(sum(on.get(n) != data for n, data in d.was.items()), 25 if name == "tv" else 15, "the theme is on")
                self.assertGreater(len(on), len(d.was) + 100)
                said = d.go("--remove", "--dry-run"); self.assertEqual(d.files(), on, "a dry run changes nothing"); self.assertIn("Dry run: nothing was changed.", said); self.assertFalse([*d.d["backups"].glob("removed-*")])
                out = d.go("--remove"); self.assertIn("Removed.", out); self.same(d); self.assertNotIn("still have the theme's changes", out)
                self.assertEqual([line.replace("would ", "", 1) for line in said.splitlines() if line.startswith("would ") and "refuse" not in line and "close Kodi" not in line],
                                 [line for line in out.splitlines() if line.startswith(("put back", "take ", "remove", "service", "move", "switch"))], "the dry run says what is done")
                self.assertEqual(d.rows("installed"), ["plugin.video.themoviedb.helper", "skin.arctic.fuse.2"]); self.assertEqual(d.rows("update_rules"), ["plugin.video.themoviedb.helper"])
                self.assertEqual(os.listdir(d.root / "shim/on") if name == "tv" else [], [])
                self.assertFalse(d.theme.exists() and not any(d.theme.iterdir()))
                kept = {p.relative_to(d.newest()).as_posix() for p in d.newest().rglob("*") if p.is_file()}
                self.assertTrue(any(k.endswith("kodi-theme/confirm_stop.py") for k in kept)); self.assertTrue(any(k.endswith("1080i/Includes_Info.xml") for k in kept)); self.assertTrue(any("last-good" in k for k in kept))
                there, again = d.files(), d.go("--remove"); self.assertIn("nothing to remove", again); self.assertEqual(d.files(), there); self.assertEqual(len([*d.d["backups"].glob("removed-*")]), 1)
                d.copy_back(); now = d.files(); self.assertEqual({n for n in {*on, *now} if on.get(n) != now.get(n)}, set(), "the copies are all of it")

    def test_every_setting_changed(self):
        change = {"clock": "24", "temperature": "C", "text": "large", "motion": "less", "sounds": "mist", "accent": "blue", "suggestions": "on", "trakt_notice": "off", "english": "american",
                  "date": "day first", "tidy_home": "on"}
        for name in ("tv", "deck"):
            with self.subTest(device=name):
                d = self.device(name); helper = d.user / "addon_data/plugin.video.themoviedb.helper/settings.xml"
                helper.write_text('<settings version="2">\n    <setting id="startup_notifications" default="true">true</setting>\n    <setting id="x">1</setting>\n</settings>\n', newline="\n")
                d.gui.write_text(d.text(d.gui).replace(">resource.language.en_us<", ">resource.language.en_gb<").replace("</settings>", '    <setting id="locale.country" default="true">USA (12h)</setting>\n    '
                    '<setting id="audiooutput.guisoundmode">0</setting>\n    <setting id="audiooutput.guisoundvolume" default="true">100</setting>\n    <setting id="lookandfeel.soundskin" />\n</settings>'), "utf-8", newline="\n")
                us = d.kodi / "addons/resource.language.en_us/addon.xml"; us.parent.mkdir(); us.write_text("<addon/>"); d.note(); d.go()
                for setting, value in change.items(): d.go("--set", setting, value)
                d.on(); now = {**d.fields(d.gui), **d.fields(d.skin)}
                self.assertEqual([now[n] for n in ("lookandfeel.soundskin", "locale.use24hourclock", "locale.temperatureunit", "locale.language", "Forest.Large", "focuscolor.name")],
                                 ["resource.uisounds.forest.mist", "24hours", "c", "resource.language.en_us", "true", "ff2c66b8"])
                self.assertIn('effectslowdown="0.00001"', d.text(d.kodi / "addons/skin.arctic.fuse.2/addon.xml")); self.assertIn(">false<", d.text(helper))
                d.go("--remove"); self.same(d)

    def test_an_installation_from_before_the_settings(self):
        """its first install put Up Next first and took an empty Music tab out"""
        for name in ("tv", "deck"):
            with self.subTest(device=name):
                d = self.device(name); d.theme.mkdir(exist_ok=True); (d.theme / "VERSION").write_text("1.8.0\n"); labels = lambda: [t["label"] for t in json.loads(d.text(d.menu))]
                self.assertIn("Music", labels()); d.on(); self.assertNotIn("Music", labels()); d.go("--remove"); self.same(d)


class Homes(Case):
    def test_a_skin_that_had_no_home_has_its_own_again(self):
        d = self.device(); shutil.rmtree(d.nodes); d.nodes.mkdir()
        d.skin.write_text(re.sub('.*(hubs.menustyle|Shortcuts.RebuildDateTime).*\n', "", d.text(d.skin)), "utf-8", newline="\n"); d.note()
        d.on(); self.assertTrue(d.menu.exists()); self.assertEqual(d.fields(d.skin)["hub.home.replacewindow"], "1101")
        self.assertIn("the skin has its own again", d.go("--remove")); self.same(d)
        # a Home that somebody has added a row to is theirs: it stays, with the settings that show it
        d.on(); own = {"label": "Mine", "path": "library://video/movies/", "target": "videos", "guid": "guid-mine"}; d.edit(d.menu, lambda m: m[0]["widgets"].append(own))
        self.assertIn("the Home with tabs, as you have changed it", d.go("--remove")); menu = json.loads(d.text(d.menu)); now = d.fields(d.skin)
        self.assertEqual((now["hub.home.replacewindow"], now["hubs.menustyle"]), ("1101", "Text")); self.assertEqual(menu[0]["widgets"][-1], own)
        self.assertEqual([t["label"] for t in menu], ["$LOCALIZE[20342]", "$LOCALIZE[20343]"]); self.assertNotIn("kodi-theme", d.text(d.menu)); self.assertNotIn("guid-forest-", d.text(d.menu))

    def test_what_was_changed_since_stays(self):
        d = self.device(); d.on(); own = d.user / "keymaps/joystick.xml"; own.write_bytes(own.read_bytes().replace(b"</b>", b"</b>\n      <y>Stop</y>"))
        (d.d["scripts"] / "mine.sh").write_text("#!/bin/bash\n"); (d.theme / "browse/mine.jpg").write_bytes(b"mine"); (d.theme / "notes.txt").write_text("x")
        d.gui.write_text(d.text(d.gui).replace(">Forest night<", ">Mine<"), "utf-8", newline="\n"); d.skin.write_text(re.sub('(id="focuscolor.name"[^>]*>)[^<]*', r"\g<1>ff123456", d.text(d.skin)), "utf-8", newline="\n")
        def change(menu):
            films = next(t for t in menu if t["label"] == "Movies")["widgets"]; mine = [r for r in films if r["guid"].startswith("guid-forest-")]
            mine[0]["label"] = "Something"; mine[1]["widget_limit"] = "50"; films.insert(0, films.pop(films.index(mine[2])))          # another name, another length; the third only moved
            menu.append({"label": "Mine", "guid": "guid-m", "widgets": []})
        d.edit(d.menu, change); tiles = next(d.nodes.glob("*fbbrowse4_*.json"))
        d.edit(tiles, lambda t: (t.insert(0, {"label": "Own", "path": "x://", "icon": d.theme.as_posix() + "/browse/people.jpg", "guid": "guid-o"}), t[2].update(label="Series")))
        genre = next(p for p in d.nodes.glob("*customnode*.json") if "fbg1moviewar" in d.text(p)); d.edit(genre, lambda g: g.append({"label": "Own", "path": "x://"}))
        out = d.go("--remove"); menu = json.loads(d.text(d.menu)); text = d.text(d.menu)
        self.assertEqual(d.fields(d.gui)["lookandfeel.skincolors"], "Mine"); self.assertEqual(d.fields(d.skin)["focuscolor.name"], "ff123456"); self.assertNotIn("ForestBloom", d.text(d.skin))
        self.assertIn("<b>Stop</b>", own.read_text()); self.assertIn("<y>Stop</y>", own.read_text()); self.assertTrue((d.d["scripts"] / "mine.sh").exists())
        self.assertEqual(sorted(p.name for p in d.theme.rglob("*") if p.is_file()), ["mine.jpg", "notes.txt", "people.jpg", "tv.jpg"])
        self.assertIn("something names which stays: browse/people.jpg, browse/tv.jpg", out)
        self.assertEqual([r["label"] for t in menu for r in t["widgets"] if r["guid"].startswith("guid-forest-")], ["Something", "Because You Watched"]); self.assertEqual(menu[-1]["label"], "Mine"); self.assertNotIn("picture=", text)
        self.assertEqual([t["label"] for t in json.loads(d.text(tiles))], ["Own", "Series"]); self.assertIn("menu=" + tiles.stem.split("shortcut-")[1], text)
        left = json.loads(d.text(genre)); self.assertEqual(left[-1]["label"], "Own"); self.assertNotIn("menu=fbg", d.text(genre)); self.assertIn("Suspense", [g["label"] for g in left])
        there = d.files(); d.go("--remove"); self.assertEqual(d.files(), there)

    def test_what_the_mobile_device_had_begun(self):
        d = self.device("deck"); d.on()
        logos = d.user / "addon_data/plugin.video.themoviedb.helper/crop_v2_readable"; logos.mkdir(); (logos / "a.png").write_bytes(b"x")
        d.go("--remove"); self.same(d)

    def test_no_empty_folder_stays(self):
        d = self.device(); d.on(); system = d.theme.parent; made = [system / p for p in (".local", "scripts", "services")]
        self.assertTrue(all(p.is_dir() for p in made)); d.go("--remove")
        for p in made: self.assertFalse(p.is_dir() and not any(q.is_file() for q in p.rglob("*")), p.name)

    def test_a_starter_of_your_own_stays(self):
        d = self.device(); d.on(); steady = d.theme.parent / ".local/lib/python3.12/site-packages/usercustomize.py"; steady.write_text(steady.read_text("utf-8") + "\n# mine\n", "utf-8")
        self.assertIn("it is not the theme's", d.go("--remove")); self.assertTrue(steady.exists())


class Begin(unittest.TestCase):
    def test_it_does_not_begin_while_something_plays(self):
        never = mock.Mock(side_effect=AssertionError("not while something plays"))
        with mock.patch.object(on_device, "busy", lambda: "something is playing in Kodi"), mock.patch.object(on_device, "close", never), mock.patch.object(forest_remove, "make", never), \
                mock.patch.object(forest_remove, "do", never), self.assertRaises(SystemExit) as why: forest_remove.main({"dry": False}, on_device)
        self.assertEqual(str(why.exception), "Not removed: something is playing in Kodi. Nothing was changed.")

    def test_what_may_be_deleted(self):
        tv = {"kodi": "/userdata/system/.kodi", "theme": "/userdata/system/kodi-theme", "scripts": "/userdata/system/scripts"}
        ask = lambda path, **d: forest_remove.allowed(mock.Mock(d={**tv, **d}, kodi={**tv, **d}["kodi"], theme={**tv, **d}["theme"], user={**tv, **d}["kodi"] + "/userdata"), path)
        for path in ("/userdata/system/.kodi/addons/script.forest.games", "/userdata/system/kodi-theme/browse/tv.jpg", "/userdata/system/scripts/kodi-polish.sh", "/userdata/system/services/log_cap"):
            with self.subTest(path=path): self.assertTrue(ask(path))
        for path in ("", "/", "/userdata", "/userdata/system", "/userdata/system/.kodi", "/userdata/system/.kodi/addons", "/userdata/system/.kodi/addons/", "/userdata/system/.kodi/userdata", "/userdata/system/kodi-theme",
                     "/userdata/system/kodi-theme/", "/userdata/system/kodi-theme/../x", "/userdata/system/kodi-theme/.", "/userdata/system/scripts", "/userdata/roms/x", "kodi-theme/x"):
            with self.subTest(path=path): self.assertFalse(ask(path))
        for d in ({"kodi": ""}, {"theme": "/kodi-theme"}, {"theme": ""}, {"scripts": ""}, {"kodi": "/"}):
            with self.subTest(d=d): self.assertFalse(ask("/addons/x", **d)); self.assertFalse(ask("/userdata/x", **d)); self.assertFalse(ask("/services/x", **d))


class Originals(Case):
    def newer(self, d, name):
        """an update has put a new file there; what was saved of the old one still lies beside it"""
        p = d.kodi / "addons" / (SKIN + name); old = d.was[p.relative_to(d.root).as_posix()]; new = old.replace(b"</includes>", b"<!-- the next version -->\n</includes>"); self.assertNotEqual(new, old)
        p.write_bytes(new); return p, new

    def test_after_an_update_of_the_skin_its_new_files_stay(self):
        d = self.device(); d.on(); not_yet = [self.newer(d, n) for n in ("Includes_Info.xml", "Includes_Hubs.xml", "Includes_OSD.xml")]
        d.go("--remove"); self.same(d, {p.relative_to(d.root).as_posix(): "changed" for p, _ in not_yet})
        for p, new in not_yet: self.assertEqual(p.read_bytes(), new)

    def test_the_original_of_the_right_version_goes_back(self):
        """the scripts have been over the new file already, and an original of the old one is still there"""
        d = self.device(); d.on(); p, new = self.newer(d, "Includes_Images.xml"); d.go("start"); old = p.with_name(p.name + ".pre-games"); old.write_bytes(d.was[p.relative_to(d.root).as_posix()])
        self.assertIn(b"kodi-theme", p.read_bytes()); d.go("--remove"); self.assertEqual(p.read_bytes(), new); self.assertFalse(old.exists())

    def test_a_copy_that_was_saved_half_way_is_no_original(self):
        """a script saves what it finds: the player's bar and the first way to write episodes leave no name of the theme's"""
        d = self.device(); d.on(); own = lambda name: d.kodi / "addons" / (SKIN + name); was = lambda name: d.was[own(name).relative_to(d.root).as_posix()]
        bar = was("Includes_OSD.xml").replace(b'progress-nib.png</texturebg>', b'progress-nib.png</texturebg><midtexture colordiffuse="fffaed8f" border="12,0,12,0">progress/progress-nib.png</midtexture>')
        self.assertNotEqual(bar, was("Includes_OSD.xml")); own("Includes_OSD.xml.pre-episodes").write_bytes(bar)
        half = was("Includes_Info.xml").replace(b"</includes>", b"<x>$INFO[ListItem.Season,S,]</x></includes>")
        for side in own("").glob("Includes_Info.xml.*"): side.write_bytes(half)
        out = d.go("--remove"); self.assertEqual(own("Includes_OSD.xml").read_bytes(), was("Includes_OSD.xml")); self.assertIn("as their originals are not there: Includes_Info.xml", out)
        self.assertTrue((d.theme / "info").is_dir(), "that file may name them")

    def test_the_nearest_of_several(self):
        old, new = b"a\nb\nc", b"a\nb\nc\nnew"
        for both in ([old, new], [new, old]): self.assertEqual(forest_remove.nearest(b"a\nforest\nb\nc\nnew", both), new)

    def test_without_an_original_it_says_how_to_get_the_skins_own(self):
        d = self.device(); d.on(); p = d.kodi / "addons" / (SKIN + "Includes_Info.xml"); was = d.was[p.relative_to(d.root).as_posix()]
        for side in p.parent.glob(p.name + ".*"): side.unlink()
        now, addon = p.read_bytes(), "skin.arctic.fuse.2"; there = d.files(); packages = d.kodi / "addons/packages"; packages.mkdir()
        def pack(version):
            with zipfile.ZipFile(packages / (addon + "-0.0.1.zip"), "w") as z: z.writestr(addon + "/addon.xml", '<addon id="%s" version="%s"/>' % (addon, version)); z.writestr(addon + "/1080i/Includes_Info.xml", was)
        pack("0.0.2"); self.assertIn("1 file of the skin still have", d.go("--remove", "--dry-run"))          # a zip of another version is of no use
        pack("0.0.1"); self.assertNotIn("still have", d.go("--remove", "--dry-run")); shutil.rmtree(packages); self.assertEqual(d.files(), there)
        out = d.go("--remove"); self.assertIn("Includes_Info.xml", out); self.assertIn("choose the version again", out); self.assertEqual(p.read_bytes(), now)
        # what it still names is there: the fonts, the pictures
        self.assertTrue((d.kodi / "addons/skin.arctic.fuse.2/fonts/ForestInter-Bold.ttf").exists())
        packages.mkdir(); pack("0.0.1"); d.go("--remove"); shutil.rmtree(packages); self.same(d)          # it came later: the second run ends it

    def test_an_original_that_was_cut_short_is_not_put_back(self):
        d = self.device(); d.on(); p = d.kodi / "addons" / (SKIN + "Includes_Info.xml")
        for side in p.parent.glob(p.name + ".*"): side.write_bytes(side.read_bytes()[:200])
        now = p.read_bytes(); self.assertIn("still have the theme's changes", d.go("--remove")); self.assertEqual(p.read_bytes(), now)

    def test_a_skin_changed_by_hand_before_the_installer(self):
        """as on the mobile device the installer was made for: no script has an original of that file"""
        d = Device(self, "deck", hands=True); d.on(); out = d.go("--remove"); self.assertIn("as their originals are not there: Includes_Background.xml", out)
        self.assertTrue(d.bloom.exists()); self.assertNotIn("ForestBloom", d.text(d.skin))

    def test_fen_light_is_as_it_was(self):
        d = self.device(); root = d.kodi / "addons/plugin.video.fenlight/resources"; own = {"skins/Default/1080i/extras.xml": b"<window>own</window>\n", "lib/indexers/episodes.py": b"own = 1\n"}
        for rel, data in own.items(): (root / rel).parent.mkdir(parents=True, exist_ok=True); (root / rel).write_bytes(data)
        d.note(); d.on()
        for rel, data in own.items(): (root / (rel + ".pre-forest")).write_bytes(data); (root / rel).write_bytes(b"<window><!-- forest-fenlight --></window>" if rel.endswith("xml") else b"# forest-fenlight\n")
        (root / "lib/windows").mkdir(); (root / "lib/windows/forest_look.py").write_text("x = 1"); (root / "skins/Default/media/forest_look").mkdir(parents=True); (root / "skins/Default/media/forest_look/a.png").write_bytes(b"x")
        self.assertIn("put back 2 files of Fen Light", d.go("--remove")); self.same(d)
        # a build that has a Forest look of its own is not touched
        (root / "skins/Default/media/forest_info").mkdir(); (root / "lib/windows").mkdir(exist_ok=True); (root / "lib/windows/forest_look.py").write_text("its own"); d.note(); d.on(); d.go("--remove"); self.same(d)


class Halfway(Case):
    def test_only_a_part_of_the_theme_is_there(self):
        full = self.device(); full.go()
        for script in ("kodi-player-theme.sh", "kodi-polish.sh", "tmdbh-small-fixes.sh", "forest-bloom-kodi.sh", "kodi-text-motion.sh"):
            with self.subTest(script=script):
                d = self.device(); shutil.copytree(full.theme, d.theme, dirs_exist_ok=True); env = dict(standin.environment(d.root, BASH), KODI_DIR=d.kodi.as_posix(), KODI_THEME=d.theme.as_posix())
                r = subprocess.run([BASH, (ROOT / script).as_posix(), "manual"], env=env, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr)
                # this one changes a setting that only the installer writes down before
                d.go("--remove"); self.same(d, {d.skin.relative_to(d.root).as_posix(): "changed"} if script == "forest-bloom-kodi.sh" else {})

    def test_a_device_that_never_had_it(self):
        d = self.device(); self.assertIn("nothing to remove", d.go("--remove")); self.same(d); self.assertFalse(d.d["backups"].exists())

    def test_broken_off_and_run_again(self):
        broke = 0
        for files in (0, 8, 14, 22, 30):
            with self.subTest(files=files):
                d = self.device(); d.on(); there = d.files(); os.environ["FOREST_BREAK"] = str(files)
                try: code, out = standin.run(ROOT, "tv", d.root, BASH, "--remove")
                finally: del os.environ["FOREST_BREAK"]
                self.assertNotEqual(code, 0)
                if "STOPPED while removing" in out: broke += 1; self.assertIn("Run it again", out)
                else: now = d.files(); self.assertEqual({n for n in {*now, *there} if now.get(n) != there.get(n) and "/last-good/" not in n}, set(), "before the copies are made nothing is changed")
                d.go("--remove"); self.same(d)
        self.assertGreater(broke, 2)


class Files(unittest.TestCase):
    def test_every_file_of_an_install_is_known(self):
        """whatever is switched on: a file that the installer brings and --remove does not know would stay behind"""
        for name, d in install.DEVICES.items():
            known = install.names(name)
            for night in (True, False):
                for p in install.files(name, test_install.has(name, night=night), test_install.ART):
                    if "/keymaps/" in p or p.endswith("/usercustomize.py") or any(p.startswith("%s/%s/" % (d["theme"], f)) for f in forest_remove.FOLDERS): continue
                    self.assertIn(p, known)
            self.assertLessEqual({d["theme"] + "/" + n for n in test_install.ART}, set(known)); self.assertFalse([p for p in known if p.endswith("forest.json")])

    def test_every_name_of_a_saved_original_is_known(self):
        found = {side for p in ROOT.rglob("*.sh") if "upstream" not in p.parts for side in re.findall(r"\.(pre-[a-z0-9]+|orig)\b(?!-)", p.read_text("utf-8"))}
        self.assertGreater(len(found), 9); self.assertEqual({s for s in found if not any(re.fullmatch(ends, s) for ends, _ in forest_remove.SAVED.values())}, set())


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class RealSkin(Case):
    upstream = True
    test_there_and_back, test_every_setting_changed = Both.test_there_and_back, Both.test_every_setting_changed


if __name__ == "__main__": unittest.main()
