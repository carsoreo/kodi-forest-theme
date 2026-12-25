"""What the theme changes in TMDb Helper (tmdbh-small-fixes.sh, tmdbh-trakt-pages-fix.sh), run on a throwaway Kodi folder.
Licence: GPL 3.0, as TMDb Helper by jurialmunkey, of whose code there are pieces in here (licences/GPL-3.0.txt, NOTICE.md)."""
import apart        # first: the settings of this machine stay out of it
import io
import shutil
import sqlite3
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import test_tv_scripts
from test_tv_scripts import BASH, TMDBH, UPSTREAM, Base

ROOT = Path(__file__).resolve().parents[1]
MINE = "tmdbh-small-fixes.sh"


def tearDownModule(): test_tv_scripts.tearDownModule()


class Cases:
    def test_the_folders_it_lists_are_there(self):
        box = self.box()
        data = box.kodi / "userdata/addon_data/plugin.video.themoviedb.helper"
        self.ok(box.run("tmdbh-small-fixes.sh"))
        self.assertEqual(sorted(p.name for p in data.iterdir()), ["log_library", "log_tagger", "timer_report"])
        self.ok(box.run("tmdbh-small-fixes.sh"))
        shutil.rmtree(data)
        self.ok(box.run("tmdbh-small-fixes.sh"))
        self.assertFalse(data.exists())          # TMDb Helper not set up: nothing is created for it

    def test_its_icons_get_the_themes_colors(self):
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.skipTest("Pillow is not installed")
        box = self.box()
        addon = "plugin.video.themoviedb.helper/"
        folder = box.file(addon + "resources/icons/trakt")
        folder.mkdir(parents=True, exist_ok=True)
        plain = Image.linear_gradient("L").resize((64, 64)).point(lambda v: 38 + v // 20).convert("RGBA")      # the grey tile
        draw = ImageDraw.Draw(plain)
        draw.polygon([(10, 40), (32, 8), (54, 40)], fill=(238, 34, 34, 255))
        draw.rectangle((10, 46, 54, 54), fill="white")
        plain.save(folder / "trend.png")
        plain.convert("RGB").save(folder / "popular.png", optimize=True)
        plain.convert("RGB").quantize(32).save(folder / "play.png")                 # 15 colors: PNG packs it at 4 bits a pixel
        fine = Image.linear_gradient("L").resize((64, 64)).point(lambda v: 38 + v // 12).convert("RGB")      # more than 16 colors: a byte a pixel, like the add-on's own
        draw = ImageDraw.Draw(fine)
        draw.polygon([(10, 40), (32, 8), (54, 40)], fill=(238, 34, 34))
        draw.rectangle((10, 46, 54, 54), fill="white")
        fine.quantize(32, dither=Image.Dither.NONE).save(folder / "list.png")
        beside = Image.linear_gradient("L").resize((64, 64)).point(lambda v: 38 + v // 20).convert("RGB")       # its name beside the drawing
        draw = ImageDraw.Draw(beside)
        draw.polygon([(12, 40), (21, 8), (30, 40)], fill=(238, 34, 34))
        draw.rectangle((42, 20, 52, 46), fill="white")                               # and it reaches lower than the drawing
        beside.save(folder / "groups.png")
        # the same with a list of colors, a byte a pixel: the add-on's own are that kind
        listed = Image.linear_gradient("L").resize((64, 64)).point(lambda v: 38 + v // 12).convert("RGB")
        draw = ImageDraw.Draw(listed)
        draw.polygon([(12, 40), (21, 8), (30, 40)], fill=(238, 34, 34))
        draw.rectangle((42, 20, 52, 46), fill="white")
        listed.quantize(32, dither=Image.Dither.NONE).save(folder / "next.png")
        close = beside.copy()                                                        # a name closer than ten to the drawing: no clear tile to run on from
        ImageDraw.Draw(close).rectangle((36, 20, 52, 46), fill="white")
        close.save(folder / "tight.png")
        edge = beside.copy()                                                         # a name that runs to the picture's edge: no tile to fill it from
        ImageDraw.Draw(edge).rectangle((42, 20, 62, 46), fill="white")
        edge.save(folder / "wide.png")
        whole = Image.linear_gradient("L").resize((64, 64)).point(lambda v: 38 + v // 20).convert("RGB")        # white that is part of the drawing
        draw = ImageDraw.Draw(whole)
        draw.polygon([(10, 40), (32, 8), (54, 40)], fill=(238, 34, 34))
        draw.rectangle((10, 41, 54, 50), fill="white")
        whole.save(folder / "flag.png")
        clear = plain.copy()                                                         # a see-through corner: a move would cut it
        clear.putpixel((0, 63), (0, 0, 0, 0))
        clear.save(folder / "round.png")
        # rows with many filters
        noise = Image.frombytes("RGBA", (40, 40), bytes((x * x * y // 99 + y * 3 + x * 2 if y < 30 else x * 91 + y) % 256 for y in range(40) for x in range(160)))
        noise.save(folder / "noise.png")
        (folder / "odd.png").write_bytes(b"not a picture")
        box.file(addon + "fanart.jpg").write_bytes(b"blue logo")
        (box.theme / "browse/discover.jpg").write_bytes(b"discover tile")
        db = box.kodi / "userdata/Database/Textures13.db"
        db.parent.mkdir(parents=True, exist_ok=True)
        (box.kodi / "userdata/Thumbnails/a").mkdir(parents=True)
        con = sqlite3.connect(db)
        con.execute("create table texture (id integer primary key, url text, cachedurl text)")
        con.execute("create table sizes (idtexture integer, size integer)")
        for n, url in enumerate(("resources/icons/trakt/trend.png", "fanart.jpg", "resources/poster.png")):
            con.execute("insert into texture values (?, ?, ?)", (n, "/addons/" + addon + url, "a/%d.jpg" % n))
            con.execute("insert into sizes values (?, 1)", (n,))
            (box.kodi / ("userdata/Thumbnails/a/%d.jpg" % n)).write_bytes(b"cached")
        con.commit()
        con.close()
        r = box.run("tmdbh-small-fixes.sh")
        self.ok(r)
        self.assertIn("odd.png keeps its own colors", r.stdout)
        self.assertEqual((folder / "odd.png").read_bytes(), b"not a picture")
        self.assertEqual([(folder / n).read_bytes()[24] for n in ("play.png", "list.png", "next.png")], [4, 8, 8])
        self.assertEqual((folder / "next.png").read_bytes()[25], 3)                 # still a list of colors
        im = Image.open(folder / "play.png").convert("RGB")
        for spot, want in (((32, 30), (243, 241, 234)), ((32, 50), (154, 158, 156)), ((2, 2), (29, 29, 29))):         # packed pixels: the colors only, its word stays
            self.assertLess(max(abs(a - b) for a, b in zip(im.getpixel(spot), want)), 10, ("play.png", spot, im.getpixel(spot)))
        for name in ("trend.png", "popular.png", "list.png"):
            im = Image.open(folder / name).convert("RGB")
            self.assertEqual(im.size, (64, 64))
            # the drawing cream and 8 lower, in the middle; no word under it, in its old place or its new one; the tile dark
            for spot, want in (((32, 38), (243, 241, 234)), ((32, 12), (29, 29, 29)), ((32, 50), (31, 31, 31)), ((32, 58), (31, 31, 31)), ((2, 2), (29, 29, 29))):
                self.assertLess(max(abs(a - b) for a, b in zip(im.getpixel(spot), want)), 10, (name, spot, im.getpixel(spot)))
        # a name beside the drawing goes too, and the drawing moves 11 right, to the middle; one that runs to the edge
        # stays. White that touches the drawing stays; nothing moves. Where a move would cut a see-through corner the
        # word goes and the drawing stays where it was
        for name, spots in (("groups.png", (((32, 30), (243, 241, 234)), ((55, 25), (30, 30, 30)), ((60, 44), (31, 31, 31)), ((14, 30), (30, 30, 30)), ((20, 44), (30, 30, 30)))),
                            ("next.png", (((32, 30), (243, 241, 234)), ((55, 25), (30, 30, 30)), ((60, 44), (31, 31, 31)), ((14, 30), (30, 30, 30)))),
                            ("tight.png", (((21, 30), (243, 241, 234)), ((45, 25), (154, 158, 156)), ((32, 30), (30, 30, 30)))),
                            ("wide.png", (((21, 30), (243, 241, 234)), ((50, 25), (154, 158, 156)), ((60, 44), (154, 158, 156)), ((32, 30), (30, 30, 30)))),
                            ("flag.png", (((32, 30), (243, 241, 234)), ((32, 45), (154, 158, 156)), ((32, 56), (31, 31, 31)))),
                            ("round.png", (((32, 30), (243, 241, 234)), ((32, 44), (31, 31, 31)), ((32, 50), (31, 31, 31))))):
            im = Image.open(folder / name).convert("RGB")
            for spot, want in spots:
                self.assertLess(max(abs(a - b) for a, b in zip(im.getpixel(spot), want)), 10, (name, spot, im.getpixel(spot)))
        self.assertEqual(Image.open(folder / "round.png").getpixel((0, 63))[3], 0)
        self.assertEqual(Image.open(folder / "noise.png").getchannel("A").tobytes(), noise.getchannel("A").tobytes())      # read and written without a slip
        self.assertEqual(box.file(addon + "fanart.jpg").read_bytes(), b"discover tile")
        self.assertEqual(box.file(addon + "fanart.jpg.pre-polish").read_bytes(), b"blue logo")
        con = sqlite3.connect(db)
        self.assertEqual(con.execute("select id from texture").fetchall() + con.execute("select idtexture from sizes").fetchall(), [(2,), (2,)])
        con.close()
        self.assertEqual([p.name for p in (box.kodi / "userdata/Thumbnails/a").iterdir()], ["2.jpg"])      # Kodi's own copies of the old pictures are gone
        once = box.files()
        self.ok(box.run("tmdbh-small-fixes.sh"))
        self.assertSameFiles(once, box.files())
        now = (folder / "trend.png").read_bytes()
        (folder / "trend.png").write_bytes(now.replace(b"icon v3", b"icon v2"))     # drawn by the version before: once more, from the add-on's own picture
        self.ok(box.run("tmdbh-small-fixes.sh"))
        self.assertEqual((folder / "trend.png").read_bytes(), now)
        self.assertEqual(Image.open(folder / "trend.png.pre-polish").convert("RGB").getpixel((32, 30)), (238, 34, 34))
        older = now.replace(b"icon v3", b"icon v2")
        for saved in (older, None):                                                 # the saved picture is one of ours too, or gone: nothing to start from
            (folder / "trend.png").write_bytes(older)
            (folder / "trend.png.pre-polish").write_bytes(saved) if saved else (folder / "trend.png.pre-polish").unlink()
            r = box.run("tmdbh-small-fixes.sh")
            self.ok(r)
            self.assertIn("trend.png stays as an older version drew it", r.stdout)
            self.assertEqual((folder / "trend.png").read_bytes(), older)
        box.file(addon + "fanart.jpg").write_bytes(b"blue logo")      # an add-on update, and Kodi holds its own list of pictures just then
        con = sqlite3.connect(db)
        con.execute("insert into texture values (1, ?, 'a/1.jpg')", ("/addons/" + addon + "fanart.jpg",))
        con.commit()
        con.execute("begin exclusive")
        box.run("tmdbh-small-fixes.sh")
        con.close()
        waiting = box.files(); box.env["FOREST_LIVE"] = "1"; r = box.run("tmdbh-small-fixes.sh"); del box.env["FOREST_LIVE"]; con = sqlite3.connect(db)
        self.assertIn("live: textures", r.stdout.splitlines())
        self.assertEqual(con.execute("select id from texture order by id").fetchall(), [(1,), (2,)], "Kodi's list is Kodi's while it is open: its settings page asks it")
        con.close()
        for name, data in waiting.items(): (box.tmp / name).write_bytes(data)
        self.ok(box.run("tmdbh-small-fixes.sh"))
        con = sqlite3.connect(db)
        self.assertEqual(con.execute("select id from texture").fetchall(), [(2,)])      # the next run drops the old copy
        con.close()

    def test_before_or_after_the_scripts_of_the_skin(self):
        """from Batocera 44 on the scripts run as the folder lists them, not by name"""
        one, two = self.box(), self.box(); scripts = [s for s in test_tv_scripts.START if s != MINE]
        for r in [one.run(s) for s in (MINE, *scripts)] + [two.run(s) for s in (*scripts, MINE)]: self.ok(r)
        plain = lambda box: {n: data.replace(box.tmp.as_posix().encode(), b"BOX") for n, data in box.files().items()}
        self.assertSameFiles(plain(one), plain(two))

    def test_what_kodi_polish_left_there_is_up_to_date(self):
        """these changes were in kodi-polish.sh, with the same marks and the same names for the originals"""
        text = (ROOT / MINE).read_text("utf-8")
        for mark in ("isinstance(base_v, dict) else ())  # forest-bloom-polish", "forest-bloom-polish: dark logos", "forest-bloom-polish: picture first",
                     "forest-bloom-polish: icon v3"): self.assertIn(mark, text)
        self.assertNotRegex(text, r"\.pre-(?!polish)")
        box = self.box(); before = box.files(); self.ok(box.run("kodi-polish.sh")); once = box.files()
        self.assertEqual([n for n in once if "themoviedb" in n and once[n] != before.get(n)], [], "nothing of TMDb Helper is left there")


@unittest.skipUnless(BASH, "bash not found")
class Fixture(Cases, Base):
    layer = "fixtures"

    def test_the_patched_code_runs(self):
        box = self.box()
        box.start()
        stats = self.load(box, TMDBH + "query/database/trakt_stats.py", "fb_trakt_stats")
        self.assertEqual(stats.flatten({"movies": {"plays": 3}, "ratings": 5}), [{"name": "plays", "type": "movies", "stat": 3}])
        sync = self.load(box, TMDBH + "api/trakt/sync/datasync.py", "fb_datasync").SyncData()
        self.assertFalse(sync.is_inprogress_show(1, None, 3))
        self.assertTrue(sync.is_inprogress_show(1, 5, None))

        class Reply:
            def __init__(self, body, pages): self.body, self.headers = body, {"X-Pagination-Page-Count": str(pages)}
            def json(self): return self.body

        class Api:
            headers, asked = {}, []
            def __init__(self, pages): self.pages = pages
            def get_request_url(self, *args, **kwargs): return ("/".join(args), kwargs.get("page"), kwargs.get("limit"))
            def get_api_request(self, path, headers=None):
                self.asked.append(path)
                pages = self.pages.get(path[0])
                return Reply(pages[(path[1] or 1) - 1], len(pages)) if pages and (path[1] or 1) <= len(pages) else None

        show = {"ids": {"trakt": 7}}
        def play(season, number, at):
            return {"show": show, "episode": {"season": season, "number": number}, "watched_at": at}
        pages = {"sync/watched/movies": [[1, 2], [3]], "sync/watched/shows": [[{"show": show}]], "users/settings": [{"user": "x"}],
                 "sync/history/episodes": [[play(2, 1, "b"), play(1, 3, "a")], [play(2, 1, "c")]]}
        reader = self.load(box, TMDBH + "api/trakt/sync/datatype.py", "fb_datatype").SyncDataType(Api(pages))
        self.assertEqual(reader.get_response_sync("sync", "watched", "movies"), [1, 2, 3])
        self.assertEqual(reader.get_response_sync("users", "settings"), {"user": "x"})
        self.assertEqual(reader.get_response_sync("sync", "watched", "movies", limit=2), [1, 2])          # caller's own paging: one request
        self.assertEqual(reader.get_response_sync("sync", "watched", "shows"), [{"show": show, "seasons": [
            {"number": 1, "episodes": [{"number": 3, "plays": 1, "last_watched_at": "a"}]},
            {"number": 2, "episodes": [{"number": 1, "plays": 2, "last_watched_at": "c"}]}]}])
        del pages["sync/history/episodes"]
        pages["sync/watched/shows"] = [[{"show": show}]]
        self.assertIsNone(reader.get_response_sync("sync", "watched", "shows"))          # history failed: keep what is cached
        reader.trakt_api.get_api_request = lambda path, headers=None: Reply([1, 2], 2) if path[1] == 1 else None
        self.assertIsNone(reader.get_response_sync("sync", "watched", "movies"))          # a failed page: no half list

    def test_only_a_logo_too_dark_to_see_is_painted_light(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")
        box = self.box()
        box.run("tmdbh-small-fixes.sh")
        with mock.patch.dict(sys.modules, xbmcvfs=mock.Mock()):
            images = self.load(box, TMDBH + "monitor/images.py", "fb_images")
        self.assertIn("crop_v2_readable", images.ImageFunctions().save_path)
        def logo(color, mode="RGBA"):
            img = Image.new("RGBA", (40, 20), (255, 255, 255, 0))      # white, but see-through: must not count as bright
            img.paste(color + (255,), (0, 0, 20, 20))
            return images._readable_logo(img.convert(mode)).convert("RGBA")
        for mode in ("RGBA", "LA"):
            self.assertEqual(logo((6, 4, 5), mode).getpixel((5, 5)), (243, 241, 234, 255), mode)
            self.assertEqual(logo((6, 4, 5), mode).getpixel((30, 5))[3], 0, mode)      # still see-through around it
        self.assertEqual(logo((200, 0, 0)).getpixel((5, 5)), (200, 0, 0, 255))         # dark red, but readable
        # the copy gets its name only once it is complete: another thread shows it as soon as that name exists
        done = []
        images.xbmcvfs = mock.Mock(rename=lambda part, name: done.append((part, name)))
        images.xbmcvfs.File = lambda name, mode: done.append(name) or io.BytesIO()
        images._saveimage(Image.new("RGBA", (4, 4)), "logo.png")
        part = done[0]
        self.assertNotEqual(part, "logo.png")
        self.assertEqual(done[1:], [(part, "logo.png")])
        with ThreadPoolExecutor(1) as other:                                           # nor do two threads share a half-downloaded one
            self.assertNotEqual(images._openimage("a", "", "logo.png"), other.submit(images._openimage, "a", "", "logo.png").result())

    def test_the_logo_code_of_6_22(self):
        box = self.box(); path = box.kodi / "addons" / TMDBH / "monitor/images.py"; old = path.read_text("utf-8")
        new = (old.replace("def _saveimage(image, targetfile):", "def _saveimage(image, targetfile, image_format='PNG', **kwargs):")
               .replace("image.save(f, 'PNG')", "image.save(f, image_format, **kwargs)"))
        new = new.replace("def _openimage(", "def _saveimage_png(image, targetfile):\n    _saveimage(image, targetfile, image_format='PNG', compress_level=1)\n\n\ndef _openimage(")
        new = new.replace("_saveimage(img, destination)", "_saveimage_png(img, destination)").replace("'crop_v2'", "'crop'").replace("f'temp_{filename}'", "filename")
        path.write_text(new, "utf-8", newline="\n")
        self.assertNotIn("logo code not found", self.ok(box.run("tmdbh-small-fixes.sh")).stdout)
        with mock.patch.dict(sys.modules, xbmcvfs=mock.Mock()): images = self.load(box, TMDBH + "monitor/images.py", "fb_images_622")
        self.assertIn("crop_readable", images.ImageFunctions().save_path); self.assertIn("_saveimage_png(_readable_logo(img), destination)", path.read_text("utf-8"))
        done, picture = [], mock.Mock()
        images.xbmcvfs = mock.Mock(rename=lambda part, name: done.append((part, name))); images.xbmcvfs.File = lambda name, mode: done.append(name) or io.BytesIO()
        images._saveimage_png(picture, "logo.png")
        self.assertEqual(done[1:], [(done[0], "logo.png")]); self.assertNotEqual(done[0], "logo.png"); self.assertEqual(picture.save.call_args.kwargs, {"compress_level": 1})


@unittest.skipUnless(UPSTREAM.is_dir(), "tests/upstream/tv (the real add-on files) is not here")
class Upstream(Cases, Base):
    layer = "upstream"

    def test_the_picture_comes_with_its_words(self):
        """Home learns the picture before TMDb Helper starts on the blurred copy: its own code, run with stand-ins"""
        rel = TMDBH + "monitor/imgmon.py"; box = self.box(); own = box.text(rel)
        self.ok(box.run("tmdbh-small-fixes.sh")); t = box.text(rel)
        self.assertEqual(box.text(rel + ".pre-polish"), own)
        told, blur, moved, source = [], [True], [False], ["fanart"]
        class Item:                                                   # what the monitor gets from its other parents
            baseitem_properties = {}
            def get_property(self, k, set_property=None, clear_property=False, use_current_window=False):
                if set_property is not None or clear_property: told.append((k, set_property)); return
                return {"Blur.SourceImage": source[0]}.get(k, "")
            def is_same_item(self, update=False): return not (update or moved[0])
            def setup_current_container(self): pass
            setup_current_item = setup_current_container
            def is_same_base_window(self, update=True): return False
            is_same_window = is_same_base_window
        class Pictures:
            def get_artwork(self, source="", build_fallback=False, built_artwork=None): return source and "wide.jpg"
            def get_image_manipulations(self, **kw):
                told.append("work"); return {"blurimage": "blurred.jpg", "blurimage.original": "wide.jpg"}
        def cond(c): return {"Skin.HasSetting(TMDbHelper.EnableBlur)": blur[0]}.get(c, False)
        lib = "tmdbhelper.lib."
        stand_ins = {lib + "monitor.images": mock.Mock(ImageManipulations=Pictures), lib + "monitor.listitemgetter": mock.Mock(ListItemInfoGetter=Item),
                     lib + "monitor.poller": mock.Mock(Poller=type("Poller", (), {}), POLL_MIN_INCREMENT=1),
                     lib + "addon.thread": mock.Mock(SafeThread=type("SafeThread", (), {"__init__": lambda self: None})),
                     lib + "addon.plugin": mock.Mock(get_condvisibility=cond), lib + "addon.tmdate": mock.Mock(),
                     lib + "addon.logger": mock.Mock(kodi_try_except=lambda *a: lambda f: f)}
        for name in ("tmdbhelper", "tmdbhelper.lib", lib + "monitor", lib + "addon"): stand_ins[name] = mock.Mock()
        with mock.patch.dict(sys.modules, stand_ins):
            monitor = self.load(box, rel, "fb_imgmon").ImagesMonitor(mock.Mock())
        monitor.update_artwork()
        self.assertEqual(told[:2], [("ListItem.blurimage.original", "wide.jpg"), "work"])
        self.assertIn(("ListItem.blurimage", "blurred.jpg"), told)
        self.assertIn("ListItem.blurimage.original", monitor.properties)            # so it is cleared with the others
        for why, flag, value in (("the skin wants no blurred picture", blur, False), ("already on the next title", moved, True),
                                 ("extra fanart: each ask gives a random one", source, "Art(fanart{x})")):
            blur[0], moved[0], source[0] = True, False, "fanart"; flag[0] = value; del told[:]; monitor.update_artwork()
            self.assertEqual(told[0], "work", why)
        self.ok(box.run("tmdbh-small-fixes.sh")); self.assertEqual(box.text(rel), t)      # once only
        update = own + "# a newer version\n"                                        # after an update the kept copy is the new one's
        box.file(rel).write_bytes(update.encode()); self.ok(box.run("tmdbh-small-fixes.sh"))
        self.assertEqual(box.text(rel + ".pre-polish"), update); self.assertIn("picture first", box.text(rel))
        other = self.box(); other.edit(rel, "self.update_properties(self.blurcrop_properties", "self.update_all(self.blurcrop_properties")
        changed = other.text(rel); r = other.run("tmdbh-small-fixes.sh")
        self.assertIn("pictures come after their words", r.stdout + r.stderr); self.assertEqual(other.text(rel), changed)


class Licences(unittest.TestCase):
    """the skin's licence and TMDb Helper's do not go together in one work: no program has pieces of both"""
    def test_a_script_changes_the_one_or_the_other(self):
        scripts = [p for p in ROOT.rglob("*.sh") if "upstream" not in p.parts]; self.assertGreater(len(scripts), 15)
        for p in scripts:
            text = p.read_text("utf-8")
            with self.subTest(script=p.name):
                self.assertEqual("lib/api/trakt" in text or "lib/monitor" in text or "lib/query" in text, p.name.startswith("tmdbh-"))
                if p.name.startswith("tmdbh-"):
                    self.assertNotIn("1080i", text); self.assertIn("# Licence: GPL 3.0", text); self.assertIn("`%s`" % p.name, (ROOT / "NOTICE.md").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
