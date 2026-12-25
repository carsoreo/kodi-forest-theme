"""The accent colour (night/accent.py): what is made of a choice, a wrong setting, the pictures, and Forest night in another
colour and back on a stand-in Kodi folder."""
import apart        # first: the settings of this machine stay out of it
import colorsys, contextlib, importlib.util, io, json, random, re, shutil, subprocess, sys, tempfile, types, unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "night"), str(ROOT / "tests")]
import accent as a
import forest_settings, install, on_device
import test_tv_scripts
from test_tv_scripts import BASH, SKIN, Box

PAGE = "#0F1110"
TABLE = json.loads((ROOT / "tests/accents.json").read_text("utf-8"))          # batocera-forest's tests have the same file

# not among the fixtures
RING_FILE = b'<includes><include name="Texture_SelectBox_Thin"><texture border="20" colordiffuse="$VAR[ColorHighlight]">x.png</texture></include></includes>\n'


def tearDownModule():
    test_tv_scripts.tearDownModule(); test_tv_scripts._templates.clear()


class Palette(unittest.TestCase):
    def good(self, choice):
        p = a.palette(choice)
        for what, one, two, least in (("text on the area", a.CREAM, p["area"], 4.5), ("area on the page", p["area"], PAGE, 3), ("area on a dialog", p["area"], a.CARD, 3),
                                      ("a list's second line on the area", "#D2D5D3", p["area"], 3), ("ring on the page", p["ring"], PAGE, 4.5),
                                      ("ring on a panel", p["ring"], "#232625", 4.5),
                                      ("words on a panel", p["saver"], "#232625", 4.5)):
            self.assertGreaterEqual(a.contrast(one, two), least, "%s: %s of %s" % (what, p, choice))
        return p

    def test_the_table_is_the_sister_projects(self): self.assertEqual({n: a.palette(n) for n in a.PRESETS}, TABLE)

    def test_presets_stay_as_they_are(self):
        for name, colour in a.PRESETS.items(): self.assertEqual(self.good(name)["area"], colour, name)

    def test_any_colour(self):
        r = random.Random(4)
        for v in ["#%06X" % r.randrange(1 << 24) for _ in range(120)] + [a.hexa(colorsys.hsv_to_rgb(h / 24, 1, 1))
                                                                         for h in range(24)] + ["#000000", "#FFFFFF", "#808080", "#010000"]:
            self.good(v)

    def test_every_green_written_elsewhere_is_one_of_these(self):
        """the scripts work in green, and what reads the choice falls back on it: change a green here and there, or nowhere"""
        area, ring, saver = (a.ROLES[r][1:] for r in ("area", "ring", "saver"))
        for file, colours in (("night/kodi-night.sh", (area, ring, saver)), ("kodi-polish.sh", (area, ring)), ("confirm_stop.py", (area,)),
                              ("script.forest.games/cover.py", (area,)),
                              ("screensaver.forestbloom/default.py", (saver,))):
            found = {c.upper() for c in re.findall(r"(?i)(?:ff|#)([0-9a-f]{6})(?![0-9a-f])", (ROOT / file).read_text("utf-8")) if a.oklch(a.channels("#" + c))[1] > .08}
            self.assertEqual(found - {"FAED8F", "FF616B", "FF5FD3", "FF1875"} - set(colours), set(), file); self.assertTrue(set(colours) <= found, file)
        for file in ("stop-prompt/resources/skins/Default/1080i/stop_prompt.xml", "screensaver.forestbloom/resources/skins/default/1080i/screensaver-forestbloom.xml"):
            for colour in (area, ring): self.assertNotIn(colour, (ROOT / file).read_text("utf-8").upper(), file)
        self.assertIn("(0x18, 0x75, 0x42)", (ROOT / "night/recolor_art.py").read_text("utf-8")); self.assertEqual(a.whole(a.ROLES["ring"]), (47, 168, 102))
        self.assertIn("(47, 168, 102, 255)", (ROOT / "info-graphics/make_info_graphics.py").read_text("utf-8"))


class Setting(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp)
        self.box, self.theme = self.tmp / "box", self.tmp / "theme"; self.theme.mkdir(); self.shared, self.own = self.box / "forest.json", self.theme / "forest.json"
        for of, name, path in ((a, "SHARED", self.shared), (a, "OWN", self.own), (forest_settings, "BOX", self.box)):
            p = mock.patch.object(of, name, path.as_posix()); p.start(); self.addCleanup(p.stop)

    def run_it(self, *words):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out): code = a.main(list(words))
        return code, out.getvalue()

    def test_the_shared_file_counts_first(self):
        self.box.mkdir()
        self.assertEqual(a.read(), (a.DEFAULT, "")); self.own.write_text('{"accent": "red"}'); self.assertEqual(a.read(), (a.PRESETS["red"], ""))
        self.shared.write_text('{"more": 1}'); self.assertEqual(a.read()[0], a.PRESETS["red"])           # there, but it says nothing of a colour
        self.shared.write_text('{"accent": "blue"}'); self.assertEqual(a.read(), (a.PRESETS["blue"], ""))

    def test_a_wrong_one_is_green_and_said(self):
        self.box.mkdir()
        for text in ("", "{", "[]", "3", '{"accent": null}', '{"accent": "grene"}', '{"accent": "#12345"}', "[" * 5000):
            for path in (self.own, self.shared):
                path.write_text(text); found, why = a.read(); self.assertEqual(found, a.DEFAULT, text[:20]); self.assertTrue(why, text[:20]); path.unlink()

    def test_the_command(self):
        self.own.write_text('{"more": 1}'); self.assertEqual(self.run_it("Blue")[0], 0); self.assertEqual(json.loads(self.own.read_text()), {"more": 1, "accent": "blue"})
        self.assertIn("#4894FF", self.run_it()[1]); self.assertIn("blue     #2C66B8  *", self.run_it("list")[1])
        self.assertEqual(self.run_it("#2a5fb0")[0], 0); self.assertEqual(a.read()[0], "#2A5FB0")
        code, said = self.run_it("grene"); self.assertEqual(code, 1); self.assertIn("There are: forest", said); self.assertEqual(a.read()[0], "#2A5FB0")
        self.box.mkdir(); self.shared.write_text('{"accent": "teal", "clock": "24"}'); self.assertEqual(self.run_it("red")[0], 0)      # on a box: the one file of all projects
        self.assertEqual(json.loads(self.shared.read_text()), {"accent": "red", "clock": "24"})
        self.assertEqual(json.loads(self.own.read_text()), {"more": 1})
        self.assertEqual(a.read()[0], a.PRESETS["red"])


class Pictures(unittest.TestCase):
    def test_a_picture_of_each_kind_of_line(self):
        """every way a PNG packs its lines, read back as Pillow reads it"""
        try: from PIL import Image
        except ImportError: self.skipTest("Pillow is not installed")
        seen = set()
        for name in ("season_50", "season_7", "bar_35", "ring_70", "rank_10", "badge"):
            path = ROOT / ("info-graphics/out/%s.png" % name); data = path.read_bytes(); width, height, flat = a.pixels(data)
            im = Image.open(path); self.assertEqual((width, height, flat), (*im.size, im.convert("RGBA").tobytes()), name)
            back = Image.open(io.BytesIO(a.png(width, height, flat))); back.load(); self.assertEqual(back.tobytes(), flat)
            import zlib
            at = data.index(b"IDAT") + 4
            packed = b"".join(data[m.end():m.end() + int.from_bytes(data[m.start() - 4:m.start()], "big")] for m in re.finditer(b"IDAT", data))
            lines = zlib.decompress(packed)
            seen |= {lines[i * (width * 4 + 1)] for i in range(height)}
        self.assertTrue({1, 2, 4} <= seen, seen)

    def test_the_accent_moves_and_the_grey_stays(self):
        data = (ROOT / "info-graphics/out/season_50.png").read_bytes()
        blue = a.palette("blue")
        _, _, was = a.pixels(data)
        w, h, now = a.pixels(a.painted(data, "#2A2D2B", a.ROLES["ring"], blue["ring"]))
        at = lambda flat, x: flat[(h // 2 * w + x) * 4:][:4]
        self.assertEqual(at(was, 30), bytes((47, 168, 102, 255)))
        self.assertEqual(at(now, 30), bytes(a.whole(blue["ring"])) + b"\xff")
        self.assertEqual(at(now, w - 30), at(was, w - 30))
        self.assertEqual(now[3::4], was[3::4])                       # the shape

    def test_what_is_no_such_picture_is_left_alone(self):
        for data in (b"", b"night art", b"\x89PNG\r\n\x1a\n", (ROOT / "empty-art/square.png").read_bytes(), (ROOT / "info-graphics/out/bar_5.png").read_bytes()[:200]):
            with self.assertRaises(ValueError): a.pixels(data)


@unittest.skipUnless(BASH, "no bash")
class OnTheDevice(unittest.TestCase):
    def setUp(self):
        self.box = Box("fixtures"); self.addCleanup(self.box.close); b = self.box
        shutil.copyfile(ROOT / "night/accent.py", b.theme / "accent.py"); (b.theme / "info").mkdir(); (b.theme / "night-art/info").mkdir()
        for n in ("season_50.png", "bar_5.png", "badge.png"):
            for folder in ("info", "night-art/info"): shutil.copyfile(ROOT / "info-graphics/out" / n, b.theme / folder / n)
        self.ring = b.addons / SKIN / "Includes_Textures_Native.xml"
        self.ring.write_bytes(RING_FILE)
        b.env["FOREST_ROOT"] = b.tmp.as_posix() + "/root"
        for r in b.start(): self.assertEqual(r.returncode, 0, r.stderr)
        r = b.night("apply"); self.assertEqual(r.returncode, 0, r.stderr); self.start()

    def start(self):
        for r in self.box.start(): self.assertEqual((r.returncode, r.stderr), (0, ""))
        return self.box.files()

    def choose(self, value):
        subprocess.run([sys.executable, str(self.box.theme / "accent.py"), value], check=True, env=self.box.env, capture_output=True); return self.start()

    def colours(self, files):
        """the colours in the skin and its settings"""
        found = set()
        for p, data in files.items():
            if p.endswith(".xml") and "skin.arctic.fuse.2" in p and "Forest bloom" not in p:
                found |= {c.upper().decode() for c in re.findall(rb"(?i)(?<![0-9a-f])[0-9a-f]{2}([0-9a-f]{6})(?![0-9a-f])", data)}
        return found

    def test_green_leaves_no_trace(self):
        files = self.box.files(); self.assertFalse([p for p in files if "accent-" in p or p.endswith("forest.json")])
        without = Box("fixtures"); self.addCleanup(without.close); (without.theme / "info").mkdir(); (without.theme / "night-art/info").mkdir()
        for n in ("season_50.png", "bar_5.png", "badge.png"):
            for folder in ("info", "night-art/info"): shutil.copyfile(ROOT / "info-graphics/out" / n, without.theme / folder / n)
        (without.addons / SKIN / "Includes_Textures_Native.xml").write_bytes(RING_FILE)
        without.start()
        without.night("apply")
        without.start()
        plain = without.files()
        at = lambda box: box.theme.as_posix().encode()
        # the same as in a theme that knows no other colour
        self.assertEqual({p for p in files if files[p].replace(at(self.box), b"T") != plain.get(p, b"").replace(at(without), b"T")}, {"kodi-theme/accent.py"})

    def test_there_and_back(self):
        green = self.box.files(); roles = {c[1:] for c in (a.ROLES[r] for r in ("area", "ring", "saver"))}
        blue = self.choose("blue"); p = a.palette("blue"); self.assertEqual(self.colours(blue) & roles, set()); self.assertIn(p["area"][1:], self.colours(blue))
        settings = self.box.settings.read_text(); self.assertEqual(settings.count(">ff2c66b8</setting>"), 6)
        t = self.ring.read_text("utf-8"); self.assertIn("ff2c66b8)\">ff4894ff<", t); self.assertEqual(t.count('<variable name="ColorRing">'), 1)
        for path in self.box.addons.rglob("*.xml"): ET.parse(path)
        _, _, flat = a.pixels(blue["kodi-theme/info/season_50.png"]); self.assertIn(bytes(a.whole(p["ring"])) + b"\xff", {flat[i:i + 4] for i in range(0, len(flat), 4)})
        self.assertEqual(blue["kodi-theme/info/badge.png"], green["kodi-theme/info/badge.png"])
        self.assertEqual(self.start(), blue)                                                        # a second start changes nothing
        red = self.choose("#d02020"); self.assertEqual(self.colours(red) & (roles | {p[r][1:] for r in ("area", "ring", "saver")}), set())
        again = self.choose("blue")
        trace = "kodi-theme/accent-used.json"
        self.assertEqual({k: v for k, v in again.items() if k != trace}, {k: v for k, v in blue.items() if k != trace})
        back = self.choose("forest"); self.assertEqual({k for k in set(back) | set(green) if back.get(k) != green.get(k)}, {trace, "kodi-theme/forest.json"})
        saved = {k: v for k, v in green.items() if ".pre-" in k or "pre-night-art" in k}; self.assertEqual({k: v for k, v in back.items() if k in saved}, saved)

    def test_a_run_cut_short_is_put_right(self):
        green = self.box.files(); blue = self.choose("blue"); name = "kodi/addons/" + SKIN + "Includes_OSD.xml"
        self.assertNotEqual(green[name], blue[name]); (self.box.tmp / name).write_bytes(green[name])          # as if it had ended before this file
        self.assertEqual(self.start(), blue)

    def test_a_skin_update_in_another_colour(self):
        self.choose("blue"); fresh = self.box.update(SKIN + "Includes_OSD.xml"); self.start()
        self.assertIn("ff2c66b8", self.box.text(SKIN + "Includes_OSD.xml").lower()); self.assertNotIn("187542", self.box.text(SKIN + "Includes_OSD.xml"))
        saved = self.box.file(SKIN + "Includes_OSD.xml.pre-night").read_text("utf-8").lower(); self.assertNotIn("2c66b8", saved); self.assertIn("new upstream version", saved)

    def test_revert_takes_it_all_away(self):
        self.choose("blue"); r = self.box.night("revert"); self.assertEqual((r.returncode, r.stderr), (0, "")); files = self.box.files()
        self.assertFalse([p for p in files if "accent-art" in p or "accent-used" in p])
        self.assertEqual([p for p, data in files.items() if p.endswith(".xml") and "Forest night" not in p and re.search(rb"(?i)2c66b8|4894ff", data)], [])

    def test_the_shared_file_and_a_wrong_one(self):
        shared = self.box.tmp / "root/userdata/system/forest.json"
        shared.parent.mkdir(parents=True)
        shared.write_text('{"accent": "teal"}')
        self.assertIn("0E7274", self.colours(self.start()))
        shared.write_text('{"accent": "grene"}')
        r = self.box.night("refresh")
        self.assertEqual(r.returncode, 0)
        self.assertIn("no colour: 'grene'; everything is green", r.stdout)
        self.assertIn("187542", self.colours(self.box.files()))

    def test_the_health_check_takes_the_painted_ones_for_whole(self):
        self.choose("blue"); theme = self.box.theme.as_posix(); path = theme + "/info/season_50.png"; made = on_device.painted(theme)
        sha = lambda p: install.hashlib.sha256(Path(p).read_bytes()).hexdigest()
        self.assertEqual(made[path], (sha(theme + "/night-art/info/season_50.png"), sha(path)))
        self.assertEqual(on_device.accent(theme)[1], "")
        self.assertIn("blue", on_device.accent(theme)[0])
        look = lambda: on_device.look({"kodi": self.box.kodi.as_posix(), "theme": theme, "paths": [path], "tests": {}, "marks": [], "drives": [], "sd": None})["hashes"][path]
        self.assertEqual(look(), sha(theme + "/night-art/info/season_50.png")); Path(path).write_bytes(b"broken"); self.assertEqual(look(), sha(path))


class WhoReadsIt(unittest.TestCase):
    """the windows outside the skin take the colour that is in the skin now"""
    def of(self, file, stubs):
        spec = importlib.util.spec_from_file_location("reads_" + Path(file).stem, ROOT / file); m = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, stubs): spec.loader.exec_module(m)
        return m

    def test_all_three(self):
        kodi = {n: types.ModuleType(n) for n in ("xbmc", "xbmcgui", "xbmcvfs", "xbmcaddon")}
        kodi["xbmcgui"].WindowXMLDialog = kodi["xbmc"].Monitor = object; kodi["xbmc"].Player = lambda: types.SimpleNamespace(isPlayingVideo=lambda: False)
        kodi["xbmcaddon"].Addon = lambda: types.SimpleNamespace(getAddonInfo=lambda _: "")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "accent-used.json")
            stop, saver, cover = self.of("confirm_stop.py", kodi), self.of("screensaver.forestbloom/default.py", kodi), self.of("script.forest.games/cover.py", {})
            stop.HERE, saver.ACCENT_FILE = tmp, str(path); ask = lambda: (stop.accent(), saver.accent(), cover.accent(str(path)))
            green = ("FF187542", "FF5FD39A", "#187542"); self.assertEqual(ask(), green)
            for text in ("", "[]", "{}", "[7]", '[{"area": 7, "saver": null}]', '[{"area": "red", "saver": "$INFO[x]"}]'):
                path.write_text(text)
                self.assertEqual(ask(), green, text)
            a.note(tmp, a.palette("blue")); self.assertEqual(ask(), ("FF2C66B8", "FF96C0FF", "#2C66B8"))


class Installer(unittest.TestCase):
    def run_it(self, *words, device="tv"):
        sent = []; has = dict.fromkeys(install.tests(device), True)
        def remote(name, capture=True, **data):
            sent.append(data)
            if data["do"] == "look": return {"has": has, "hashes": dict.fromkeys(data["paths"]), "version": None, "marks": [], "busy": None, "running": False}
        with mock.patch.object(install, "remote", remote), mock.patch.object(install, "night_art", lambda: {}), contextlib.redirect_stdout(io.StringIO()):
            install.main(device, *words)
        return sent[-1]

    def test_the_choice_goes_along_only_when_it_is_made(self):
        """as a setting, not as a file: forest.json holds others too, and those of other projects"""
        for device, d in install.DEVICES.items():
            for words, want in (((), {}), ((None, "#2C66B8"), {"accent": "blue"})):
                sent = self.run_it(*words, device=device)
                self.assertNotIn(d["theme"] + "/forest.json", sent["files"])
                self.assertIn(d["theme"] + "/accent.py", sent["files"])
                self.assertEqual(sent["set"], want)

    def test_both_readers_agree_where_the_choice_is(self):
        """accent.py, which every project has, and forest_settings.py"""
        with tempfile.TemporaryDirectory() as tmp:
            box, theme = Path(tmp, "box"), Path(tmp, "theme"); box.mkdir(); theme.mkdir(); (theme / "forest.json").write_text('{"accent": "red"}')
            for text in (None, "[]", "{}", '{"more": 1}', '{"accent": "blue"}', '{"accent": "#2c66b8"}', '{"accent": 7}', '{"accent": "grene"}'):
                (box / "forest.json").unlink(missing_ok=True); text is None or (box / "forest.json").write_text(text)
                with mock.patch.object(a, "SHARED", str(box / "forest.json")), mock.patch.object(a, "OWN", str(theme / "forest.json")), mock.patch.object(forest_settings, "BOX", str(box)):
                    if text != "[]": self.assertEqual(a.name(a.read()[0]), forest_settings.get("accent", str(theme)), text)
                    forest_settings.put("accent", "violet", str(theme)); self.assertEqual(a.name(a.read()[0]), "violet", text)


if __name__ == "__main__": unittest.main()
