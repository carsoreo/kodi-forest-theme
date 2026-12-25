"""Files that Kodi reads are written whole or not at all. A script that writes one in place leaves half a file when it is
killed or the power goes, and a cut-short skin file still carries its patch mark, so nothing puts it right.
Every write goes to <name>.new and is moved into place.
Also here: the Trakt fix that was left half applied, and that no file is left behind by the scripts."""
import apart        # first: the settings of this machine stay out of it
import pathlib
import re
import unittest

import test_tv_scripts
from test_tv_scripts import BASH, TMDBH, Box

ROOT = pathlib.Path(__file__).resolve().parents[1]
tearDownModule = test_tv_scripts.tearDownModule

SCRIPTS = [*ROOT.glob("*.sh"), *ROOT.glob("night/*.sh"), *ROOT.glob("deck/kodi-deck-skin/*.sh"), *ROOT.glob("deck/*.py"),
           ROOT / "kodi_home_rows.py", ROOT / "genre_folders.py", ROOT / "browse-art/browse_menu.py"]
# Python: a file opened for writing, write_text/write_bytes, and every copy. Shell: cp, and a redirect into a file
WRITE = re.compile(r'''open\([^#]*?,\s*["']w[b+]?["']|\.write_(?:text|bytes)\(|shutil\.copy\w*\([^#]*?\)(?=[;\s]|$)''')
SHELL = re.compile(r'''(?:^|[;&|{(]\s*|then |else |do )(cp\b[^;|&}]*|[^#;]*?[^2&>]>>?\s*"\$[^;|&}]*)''')
ALLOWED = ('.new"', '.new)', ".new,", "pending", '.tmp"',      # the file that is then moved into place; an empty marker
           ': > "$OLD"', "shutil.copymode(")


class WholeFiles(unittest.TestCase):
    def test_no_script_writes_a_file_in_place(self):
        self.assertGreater(len(SCRIPTS), 12)
        for path in SCRIPTS:
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("#"): continue
                found = [m.group(0) for m in WRITE.finditer(line)]
                if path.suffix == ".sh": found += [m.group(1) for m in SHELL.finditer(line)]
                for write in found:
                    with self.subTest(where="%s:%d" % (path.relative_to(ROOT).as_posix(), n)):
                        self.assertTrue(any(a in write for a in ALLOWED), "written in place: " + write.strip()[:140])

    def test_the_check_above_sees_each_kind_of_write(self):
        for line in ('open(path, "w").write(t)', "p.write_text(t)", "shutil.copy2(src, T + src[len(old):])", "shutil.copyfile(a, b); n += 1",
                     "if fresh: shutil.copy(gui, gui + '.pre-night')"):
            with self.subTest(line=line): self.assertTrue(WRITE.search(line))
        for line in ('cp -a "$F" "$F.pre-polish"', '  : > "$OLD"; cp "$T/browse/discover.jpg" "$H/fanart.jpg"', 'if x; then cp "$A" "$B"; fi',
                     'echo "$TEXT" > "$F"', 'python - <<PY >> "$LOG"'):
            with self.subTest(line=line): self.assertTrue(SHELL.search(line))
        for line in ('grep -q x "$F" 2>/dev/null', '[ "$1" -gt 2 ] && exit', 'scp -q a b', '# cp "$A" "$B"'):
            with self.subTest(line=line): self.assertFalse(SHELL.search(line) and not line.startswith("#"))

    def test_a_saved_original_goes_back_whole_too(self):
        for path in SCRIPTS:
            if path.suffix != ".sh": continue
            text = path.read_text(encoding="utf-8")
            with self.subTest(script=path.name):
                if re.search(r"^\s*whole |[;{] whole |&& whole |\|\| whole ", text, re.M):
                    self.assertIn('whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }', text)


@unittest.skipUnless(BASH, "no bash")
class Scripts(unittest.TestCase):
    def box(self, layer="fixtures"):
        box = Box(layer); self.addCleanup(box.close); return box

    def test_a_start_leaves_no_new_file_behind(self):
        box = self.box(); box.start(); box.night("apply"); box.start()
        self.assertEqual([p.name for p in box.tmp.rglob("*.new")], [])

    def test_an_empty_saved_original_is_never_put_back(self):
        """a power cut can leave one; put back it would pass for the skin's own file"""
        box = self.box(); box.start()
        for script, files in test_tv_scripts.PATCHES.items():
            for rel, suffix, mark, _ in files:
                saved = pathlib.Path(str(box.file(rel)) + suffix)
                if not saved.exists() or mark not in box.text(rel): continue
                with self.subTest(file=rel):
                    patched = box.file(rel).read_bytes(); saved.write_bytes(b"")
                    box.file(rel).write_bytes(patched.replace(mark.encode(), mark.encode()[:-1] + b"0"))      # as an older version of the patch: it starts from the original
                    box.run(script)
                    self.assertGreater(len(box.file(rel).read_bytes()), len(patched) // 2)

    def test_the_trakt_fix_cut_short_behind_its_mark_is_done_again(self):
        box = self.box(); one, two = (box.file(TMDBH + "api/trakt/sync/" + n) for n in ("datatype.py", "datasync.py"))
        box.run("tmdbh-trakt-pages-fix.sh"); whole = two.read_bytes()
        at = whole.index(b"forest-bloom-tmdbh-pages v3") + 60
        cut = whole[:at] + b"\n    def broken(:\n"
        two.write_bytes(cut)
        box.run("tmdbh-trakt-pages-fix.sh")
        self.assertEqual(two.read_bytes(), whole)

    def test_the_trakt_fix_with_its_saved_original_gone_says_so(self):
        box = self.box(); two = box.file(TMDBH + "api/trakt/sync/datasync.py")
        own = two.read_bytes(); box.run("tmdbh-trakt-pages-fix.sh")
        patched = two.read_bytes(); box.file(TMDBH + "api/trakt/sync/datatype.py").write_bytes(box.file(TMDBH + "api/trakt/sync/datatype.py.pre-pages").read_bytes())
        pathlib.Path(str(two) + ".pre-guard").unlink()
        r = box.run("tmdbh-trakt-pages-fix.sh")
        self.assertEqual(r.returncode, 1); self.assertIn("its saved original is gone", r.stdout)
        self.assertEqual(two.read_bytes(), patched); self.assertNotEqual(patched, own)        # nothing made worse

    def test_the_trakt_fix_left_in_one_file_only_is_done_again(self):
        box = self.box(); one, two = (box.file(TMDBH + "api/trakt/sync/" + n) for n in ("datatype.py", "datasync.py"))
        own = two.read_bytes()
        box.run("tmdbh-trakt-pages-fix.sh")
        both = one.read_bytes(), two.read_bytes()
        self.assertIn(b"forest-bloom-tmdbh-pages v3", both[1])
        two.write_bytes(own)                                    # a run that was killed between the two files
        box.run("tmdbh-trakt-pages-fix.sh")
        self.assertEqual((one.read_bytes(), two.read_bytes()), both)
        self.assertEqual(pathlib.Path(str(two) + ".pre-guard").read_bytes(), own)        # and the saved original is still the add-on's own


if __name__ == "__main__":
    unittest.main()
