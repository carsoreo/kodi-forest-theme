"""tools/usercustomize.py: Python's lists of argument names are made before any add-on runs, nothing is carried out while
they are made, only Kodi's own Python does it, and with them made the freeze of Python 3.12 does not come."""
import apart        # first: the settings of this machine stay out of it
import importlib.util, os, select, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "tools/usercustomize.py"
spec = importlib.util.spec_from_file_location("steady_start", FILE)
steady = importlib.util.module_from_spec(spec); spec.loader.exec_module(steady)

sys.path.insert(0, str(ROOT / "tools"))
import on_device

# five add-ons as Kodi starts them: each in a Python of its own, all with the one GIL, all at once
RACE = """
import importlib.util, os, sys, threading, _xxsubinterpreters as pythons
spec = importlib.util.spec_from_file_location("steady_start", sys.argv[1])
steady = importlib.util.module_from_spec(spec); spec.loader.exec_module(steady)
if sys.argv[2] == "made": steady.warm()
ADDON = '''
import sqlite3, zlib, hashlib, datetime
sqlite3.connect(":memory:", timeout=5, isolation_level=None, check_same_thread=False)
hashlib.md5(b"x", usedforsecurity=False); zlib.decompress(zlib.compress(b"x", level=1), bufsize=99); datetime.datetime.now(tz=None)
'''
ids = [pythons.create(isolated=False) for _ in range(5)]; gate = threading.Barrier(5)
def run(i): gate.wait(); pythons.run_string(i, ADDON)
threads = [threading.Thread(target=run, args=(i,), daemon=True) for i in ids]
for t in threads: t.start()
for t in threads: t.join()
print("all done", flush=True); os._exit(0)
"""


# what must be in the list, from the _parser lines in Modules/*/clinic/*.h of Python 3.12.8. "?": not in every build
HASHES = ("md5", "sha1", "sha224", "sha256", "sha384", "sha512", "sha3_224", "sha3_256", "sha3_384", "sha3_512", "shake_128", "shake_256")
EXPECTED = {
    "_sqlite3": "connect complete_statement fetchmany cursor blobopen create_function create_window_function create_aggregate set_authorizer "
                "set_progress_handler set_trace_callback ?load_extension backup create_collation ?serialize ?deserialize",
    "_hashlib": "new pbkdf2_hmac ?scrypt hmac_digest hmac_new digest hexdigest update " + " ".join("openssl_" + h for h in HASHES),
    "_ssl": "txt2obj load_cert_chain load_verify_locations _wrap_socket _wrap_bio get_ca_certs",
    "_pickle": "dump dumps load loads Pickler Unpickler find_class",
    "zlib": "compress decompress compressobj decompressobj flush __deepcopy__",
    "_elementtree": "TreeBuilder XMLParser append extend find findtext findall iterfind get iter makeelement __setstate__",
    "pyexpat": "ParserCreate Parse ParseFile ExternalEntityParserCreate UseForeignDTD", "select": "epoll register modify unregister poll",
    "_zoneinfo": "from_file no_cache clear_cache _unpickle utcoffset dst tzname", "_bz2": "decompress", "_socket": "socket",
    "_datetime": "now IsoCalendarDate", "_struct": "Struct unpack_from", "_queue": "put put_nowait get",
    "_bisect": "bisect_left bisect_right insort_left insort_right", "binascii": "b2a_uu a2b_base64 b2a_base64 b2a_hex hexlify a2b_qp b2a_qp",
    "math": "isclose prod nextafter", "cmath": "isclose", "array": "extend fromfile tofile __reduce_ex__",
    "_csv": "unregister_dialect get_dialect field_size_limit", "_lzma": "LZMADecompressor decompress", "_md5": "md5", "_sha1": "sha1",
    "_sha2": "sha224 sha256 sha384 sha512", "_sha3": "sha3_256", "_blake2": "blake2b blake2s", "_multiprocessing": "SemLock acquire",
    "grp": "getgrgid getgrnam"}


def python312():
    """a Python 3.12 on this computer, or None"""
    for command in (["py", "-V:3.12"], ["py", "-V:Astral/CPython3.12.15"], ["python3.12"], ["uv", "run", "--no-project", "--offline", "--python", "3.12", "python"]):
        if shutil.which(command[0]):
            r = subprocess.run(command + ["-c", "import sys; print(sys.version_info[:2] == (3, 12), sys.executable, sep='|')"], capture_output=True, text=True)
            if r.stdout.startswith("True|"): return r.stdout.strip().split("|", 1)[1]


class SteadyStart(unittest.TestCase):
    def test_no_function_takes_the_wrong_argument(self):
        self.assertEqual([w for w in steady.warm() if w[0] != "select" or hasattr(select, "epoll")], [])      # Windows has no epoll

    def test_every_function_that_can_freeze_is_in_the_list(self):
        listed = steady.calls(); self.assertEqual(sorted(name for name, _ in listed), sorted(EXPECTED))
        for name, functions in listed:
            if not importlib.util.find_spec(name) or (name == "select" and not hasattr(select, "epoll")): continue       # not on this system
            found = functions(importlib.import_module(name)); names = {f.__name__ for f in found}
            with self.subTest(module=name):
                self.assertEqual({n for n in EXPECTED[name].split() if n[0] != "?"} - names, set())
                self.assertEqual(names - set(EXPECTED[name].replace("?", "").split()), set())

    def test_the_same_name_on_two_objects_counts_twice(self):
        count = lambda module, name: [f.__name__ for f in dict(steady.calls())[module](importlib.import_module(module))].count(name)
        self.assertEqual((count("zlib", "decompress"), count("zlib", "flush"), count("zlib", "__deepcopy__"), count("_pickle", "dump"),
                          count("_struct", "unpack_from")), (3, 2, 2, 2, 2))

    def test_a_function_that_this_python_lacks_costs_only_that_one(self):
        lacks = mock.Mock(); del lacks.connect.return_value.load_extension       # as on Batocera
        found = dict(steady.calls())["_sqlite3"](lacks)
        self.assertIn(lacks.connect, found); self.assertIn(lacks.connect.return_value.deserialize, found)

    def test_only_kodis_own_python_3_12_makes_them(self):
        pythons = mock.Mock(); pythons.get_main.return_value = 0
        for version, program, current, answer in (((3, 12, 8), "/usr/lib/kodi/kodi.bin", 0, True), ((3, 12, 8), "/usr/lib/kodi/kodi.bin", 3, False),
                                                  ((3, 12, 8), "/usr/bin/python3.12", 0, False), ((3, 13, 0), "/usr/lib/kodi/kodi.bin", 0, False)):
            pythons.get_current.return_value = current
            with self.subTest(version=version, program=program, current=current), mock.patch.object(steady.os, "readlink", lambda p, program=program: program, create=True), \
                 mock.patch.object(steady.sys, "version_info", version), mock.patch.dict(sys.modules, _xxsubinterpreters=pythons):
                self.assertEqual(steady.wanted(), answer)

    def test_it_leaves_a_line_that_says_how_it_went(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(steady, "RAN", tmp + "/ran"), mock.patch.object(steady, "wanted", lambda: True):
            for warm, line in ((lambda: [], "all made"), (lambda: [("_ssl", None, "no")], "_ssl None: no"), (mock.Mock(side_effect=OSError("x")), "OSError('x')")):
                with self.subTest(line=line), mock.patch.object(steady, "warm", warm):
                    steady.main(); self.assertEqual(Path(tmp, "ran").read_text(), "%d %s\n" % (os.getpid(), line))
            os.remove(tmp + "/ran")
            with mock.patch.object(steady, "wanted", lambda: False): steady.main()
            self.assertFalse(os.path.exists(tmp + "/ran"))

    def test_the_device_knows_whether_it_ran_in_the_kodi_that_is_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            file, ran = Path(tmp, "file"), Path(tmp, "ran"); pid, age = ["4242"], [600]
            pgrep = lambda *a, **k: mock.Mock(stdout=pid[0] + "\n" if pid[0] else "")
            with mock.patch.object(on_device, "STEADY", str(file)), mock.patch.object(on_device, "STEADY_RAN", str(ran)), mock.patch.object(on_device.subprocess, "run", pgrep), \
                 mock.patch.object(on_device, "started", lambda: on_device.time.time() - age[0]), mock.patch.object(on_device.sys, "version_info", (3, 12, 8)):
                self.assertIsNone(on_device.steady())                                   # not installed
                file.write_text("x"); self.assertEqual(on_device.steady(), "")          # there, but it did not run
                age[0] = 5; self.assertIsNone(on_device.steady()); age[0] = 600         # Kodi is only just coming up
                ran.write_text("17 all made\n"); self.assertEqual(on_device.steady(), "")      # an earlier Kodi's line
                ran.write_text("4242 all made\n"); self.assertEqual(on_device.steady(), "all made")
                pid[0] = ""; self.assertIsNone(on_device.steady()); pid[0] = "4242"     # Kodi is closed
                with mock.patch.object(on_device.sys, "version_info", (3, 13, 0)): self.assertIsNone(on_device.steady())

    def test_a_fault_in_it_never_reaches_the_start(self):
        code = compile(FILE.read_text(encoding="utf8"), "usercustomize.py", "exec")
        with mock.patch.object(steady.os, "readlink", side_effect=OSError, create=True): exec(code, {"__name__": "usercustomize"})

    def test_the_freeze_does_not_come_once_they_are_made(self):
        python = python312()
        if not python: self.skipTest("no Python 3.12 here")
        for _ in range(12):
            r = subprocess.run([python, "-c", RACE, str(FILE), "made"], capture_output=True, text=True, timeout=30)      # a freeze is a timeout
            self.assertEqual((r.stdout.strip(), r.stderr), ("all done", ""))       # an add-on that fell over early would race nobody


if __name__ == "__main__": unittest.main()
