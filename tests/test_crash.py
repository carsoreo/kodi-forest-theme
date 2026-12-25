"""tools/kodi_crash.py: a real crash is read back with its calls, what stays and who may read it, the switch in the kernel, and
that Python is asked for its lines only while the recorder is on. The crashes need Linux on a 64-bit PC."""
import apart        # first: the settings of this machine stay out of it
import gzip, importlib.util, io, json, os, platform, shutil, struct, subprocess, sys, tempfile, threading, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import kodi_crash as crash, on_device
from test_tv_scripts import BASH

spec = importlib.util.spec_from_file_location("steady_start", ROOT / "tools/usercustomize.py")
steady = importlib.util.module_from_spec(spec); spec.loader.exec_module(steady)
LINUX = sys.platform == "linux" and platform.machine() == "x86_64"


def core(threads, extra=()):
    """the start of a core file with these (thread id, {register: value})"""
    data = b""
    for kind, content in [(1, bytes(32) + struct.pack("<i", tid) + bytes(76) + struct.pack("<21Q", *(regs.get(r, 0) for r in crash.REGS))
                           + bytes(56)) for tid, regs in threads] + list(extra):
        data += struct.pack("<III", 5, len(content), kind) + b"CORE\0\0\0\0" + content + bytes(-len(content) % 4)
    head = b"\x7fELF\x02\x01\x01" + bytes(9) + struct.pack("<HHIQQQIHHHHHH", 4, 62, 1, 0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    table = struct.pack("<IIQQQQQQ", 4, 0, 300, 0, 0, len(data), 0, 0) + struct.pack("<IIQQQQQQ", 1, 5, 4096, 0, 0, 0, 0, 0)
    return head + table + bytes(300 - 64 - len(table)) + data


class Recorder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True); self.out = self.tmp / "crashes"
        for name, value in (("OUT", str(self.out)), ("PATTERN", str(self.tmp / "pattern")), ("BEFORE", str(self.tmp / "before"))):
            patch = mock.patch.object(crash, name, value); patch.start(); self.addCleanup(patch.stop)

    def folder(self, name, size):
        (self.out / name).mkdir(parents=True); (self.out / name / "threads.json.gz").write_bytes(bytes(size))

    def test_the_newest_five_stay_and_no_more_than_fits(self):
        for n in range(7): self.folder("2026-12-2%d-100000" % n, 10)
        (self.out / "mine").mkdir(); crash.prune()
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["2026-12-2%d-100000" % n for n in range(2, 7)] + ["mine"])
        with mock.patch.object(crash, "ROOM", 25): crash.prune()
        self.assertEqual(sorted(p.name for p in self.out.glob("2*")), ["2026-12-25-100000", "2026-12-26-100000"])
        with mock.patch.object(crash, "ROOM", 1): crash.prune()
        self.assertEqual([p.name for p in self.out.glob("2*")], ["2026-12-26-100000"])      # the newest always stays

    def test_a_crash_while_closing_never_pushes_out_another(self):
        for n in range(5): self.folder("2026-12-2%d-100000" % n, 10)
        self.folder("2026-12-26-100000-closing", 10); self.folder("2026-12-27-100000-closing", 10); crash.prune()
        names = lambda: sorted(p.name for p in self.out.iterdir())
        self.assertEqual(names(), ["2026-12-2%d-100000" % n for n in range(5)] + ["2026-12-27-100000-closing"])
        with mock.patch.object(crash, "ROOM", 55): crash.prune()
        self.assertEqual(names(), ["2026-12-2%d-100000" % n for n in range(5)])                 # no room left for it

    def test_a_folder_without_a_whole_file_goes(self):
        self.folder("2026-12-20-100000", 10); (self.out / "2026-12-21-100000").mkdir()
        (self.out / "2026-12-22-100000").mkdir(); (self.out / "2026-12-22-100000/kodi.log.new").write_bytes(b"half")
        crash.prune(); self.assertEqual([p.name for p in self.out.iterdir()], ["2026-12-20-100000"])

    def test_only_this_kodis_own_line_counts_as_closing(self):
        line = b"2026-12-22 10:00:58.942 T:22963    info <general>: Stopping the application...\n"
        self.assertTrue(crash.closing(b"x\n" + line + b"more\n", 22963)); self.assertTrue(crash.closing(line.strip(), 22963))
        self.assertFalse(crash.closing(line, 2296)); self.assertFalse(crash.closing(b"", 22963))      # an earlier Kodi's log
        self.assertFalse(crash.closing(b"T:22963    info <general>: my add-on: Stopping the application...\n", 22963))

    def test_the_switch_puts_the_kernels_setting_back(self):
        pattern = self.tmp / "pattern"; pattern.write_text("/userdata/system/logs/core.%e\n")
        with mock.patch.object(crash.sys, "executable", "/usr/bin/python3"), mock.patch.object(crash.os.path, "abspath", lambda p: "/userdata/system/kodi-theme/kodi_crash.py"):
            crash.switch_on(); line = pattern.read_text()
            self.assertEqual(line, "|/usr/bin/python3 -I -S /userdata/system/kodi-theme/kodi_crash.py --core %P %s %t %I\n"); self.assertLess(len(line), 128)
            crash.switch_on()                                           # on twice: the old setting is not lost
        if not BASH: self.skipTest("no bash")
        def stop():      # the service's own, with kodi_crash.py nowhere
            subprocess.run([BASH, (ROOT / "crash_record").as_posix(), "stop"],
                           env=dict(os.environ, CORE_PATTERN=pattern.as_posix(), CORE_BEFORE=(self.tmp / "before").as_posix()), capture_output=True, check=True)
            return pattern.read_text()
        self.assertEqual(stop(), "/userdata/system/logs/core.%e\n"); self.assertEqual(stop(), "/userdata/system/logs/core.%e\n")
        pattern.write_text("|/usr/bin/another %P\n"); self.assertEqual(stop(), "|/usr/bin/another %P\n")       # someone else's is left alone
        pattern.write_text(line); (self.tmp / "before").unlink(); self.assertEqual(stop(), "core\n")

    def test_the_notes_are_read_from_a_stream_that_comes_in_bits(self):
        data = core([(7, {"rip": 5}), (8, {"rip": 6})], [(0x53494749, bytes(128))])
        class Bits(io.BytesIO):
            def read(self, n): return super().read(min(n, 100))
        found = crash.notes(Bits(data)); self.assertEqual([k for k, _ in found], [1, 1, 0x53494749])
        self.assertEqual(struct.unpack_from("<i", found[1][1], 32)[0], 8)
        with self.assertRaises(EOFError): crash.notes(io.BytesIO(data[:400]))
        with self.assertRaises(ValueError): crash.notes(io.BytesIO(b"no core" * 20))

    def test_a_fault_below_a_signal_handler_is_found(self):
        frame = struct.pack("<Q", 0x5000) + bytes(40) + struct.pack("<23Q", *range(100, 117), 0, 0x33, 6, 14, 0, 8)
        stack = bytes(64) + frame + bytes(600); code = lambda at, n: crash.RESTORE if at == 0x5000 else b""
        regs, how, address = crash.signal_frame(stack, 0, code)
        self.assertEqual((regs["r8"], regs["rip"], how, address), (100, 116, "writing", 8))
        self.assertIsNone(crash.signal_frame(bytes(2000), 0, code))

    def test_python_is_asked_only_while_the_recorder_is_on(self):
        pattern = self.tmp / "core"; handler = mock.Mock()
        with mock.patch.object(steady, "PATTERN", str(pattern)), mock.patch.object(steady, "CRASH", str(self.tmp / "python")), mock.patch.dict(sys.modules, faulthandler=handler):
            pattern.write_text("core\n"); steady.listen(); handler.enable.assert_not_called()
            pattern.write_text("|/usr/bin/python3 -I -S /userdata/system/kodi-theme/kodi_crash.py --core %P %s %t %I\n"); steady.listen()
            (fd,), options = handler.enable.call_args; os.close(fd); self.assertEqual(options, {"all_threads": True})
            with mock.patch.object(steady, "wanted", lambda: True), mock.patch.object(steady, "warm", lambda: []), mock.patch.object(steady, "RAN", str(self.tmp / "ran")):
                pattern.unlink(); steady.main(); self.assertIn("all made", (self.tmp / "ran").read_text())      # its failing stops nothing

    def test_the_health_check_reads_what_is_kept(self):
        theme = self.tmp / "theme"; theme.mkdir(); core_pattern = self.tmp / "core"; core_pattern.write_text("core\n")
        with mock.patch.object(on_device, "CRASHES", str(self.out)), mock.patch.object(on_device, "CORE_PATTERN", str(core_pattern)):
            self.assertIsNone(on_device.crashes({"theme": str(theme)}))
            (theme / "kodi_crash.py").write_text(""); self.assertEqual(on_device.crashes({"theme": str(theme)}), {"on": False, "kept": [], "days": None, "closing": None})
            self.folder("2026-12-22-100000", 1)
            (self.out / "2026-12-22-100000/crash.txt").write_text("Kodi crashed\n\nThread that crashed: 1 LanguageInvoker\n    libpython3.12.so.1.0+0x1a5f1e  PyDict_SetDefault+0x3e\n")
            core_pattern.write_text("|/usr/bin/python3 -I -S /userdata/system/kodi-theme/kodi_crash.py --core\n")
            self.assertEqual(on_device.crashes({"theme": str(theme)}), {"on": True, "kept": [["2026-12-22 10:00", "PyDict_SetDefault+0x3e"]], "days": 0, "closing": None})
            for cut in ("Kodi crashed\n\nThread that crashed: 1 LanguageInvoker\n\n", "Kodi crashed\n\nThread that crashed: 1 LanguageInvoker", ""):
                (self.out / "2026-12-22-100000/crash.txt").write_text(cut); self.assertEqual(on_device.crashes({"theme": str(theme)})["kept"], [["2026-12-22 10:00", ""]])
            self.folder("2026-12-23-090000-closing", 1); found = on_device.crashes({"theme": str(theme)})
            self.assertEqual((len(found["kept"]), found["closing"]), (1, "2026-12-23 09:00"))

    def test_scripts_and_folders_are_found_two_steps_from_the_stack(self):
        """a thread's stack points at Kodi's object, and that points at the text"""
        memory = bytearray(0x3000); base = 0x10000
        struct.pack_into("<2Q", memory, 0x100, base + 0x800, base + 0x1000)
        script = b"/userdata/system/.kodi/addons/plugin.video.fenlight/resources/lib/fenlight.py"; folder = b"plugin://plugin.video.fenlight/?mode=build_movie_list&name=Trending"
        memory[0x800:0x800 + len(script)] = script; memory[0x1000:0x1000 + len(folder)] = folder
        read = lambda at, n: bytes(memory[at - base:at - base + n]) if 0 <= at - base < len(memory) else b""
        maps = [(0x400000, 0x500000, "r-xp", 0, "/usr/lib/kodi/kodi.bin"), (base, base + len(memory), "rw-p", 0, "")]; stack = struct.pack("<4Q", 0, base + 0x100, 0x400010, 7)
        self.assertEqual(crash.scripts(read, maps, stack), [script.decode(), folder.decode()])
        self.assertEqual(crash.scripts(read, maps, stack, until=0), [])                 # out of time: Kodi is not held for more

    def test_the_scripts_at_work_stand_together_with_their_age(self):
        thread = lambda tid, name, **more: dict({"id": tid, "name": name, "regs": dict.fromkeys(crash.REGS, 0), "stacks": [[0, b""]]}, **more)
        found = {"program": "kodi.bin", "pid": 1, "thread": 7, "signal": 11, "how": "reading", "address": 16, "time": 0, "scripts": [], "maps": [],
                 "threads": [thread(7, "LanguageInvoker", age=0.02, scripts=["fenlight.py"]), thread(1, "kodi.bin", age=360.0),
                     thread(8, "JobWorker", age=43.5, scripts=["plugin://a"]), thread(9, "LanguageInvoker", age=0.01, scripts=[])]}
        waits = {8: ["kodi.bin+0x1  _ZN5XFILE16CPluginDirectory11StartScriptEv"]}      # thread 10 is a JobWorker with nothing to do
        found["threads"].append(thread(10, "JobWorker", age=50.0, scripts=["plugin://old"]))
        for t in found["threads"]: t["regs"]["rip"] = t["id"]
        patch = mock.patch.object(crash, "calls", lambda regs, *more: waits.get(regs["rip"], ["idle"])); patch.start(); self.addCleanup(patch.stop)
        lines = crash.told(found).splitlines(); i = next(n for n, l in enumerate(lines) if "youngest first" in l)
        self.assertEqual([l.strip() for l in lines[i + 1:i + 6]], ["0.01 s  9 LanguageInvoker", "0.02 s  7 LanguageInvoker (crashed)", "fenlight.py", "8 JobWorker", "plugin://a"])
        self.assertNotIn("plugin://old", "\n".join(lines))
        for t in found["threads"]: t.pop("age"); t.pop("scripts", None)
        self.assertNotIn("youngest first", crash.told(found))           # a record from before this

    @unittest.skipUnless(LINUX, "needs Linux on a 64-bit PC")
    def test_a_program_is_read_with_the_calls_that_led_there(self):
        """without the kernel's part: a live program stands in for the crashed one, stopped, with its own registers"""
        here = self.tmp / crash.PROGRAM; shutil.copy(os.path.realpath(sys.executable), here); os.chmod(here, 0o755)
        env = dict(os.environ, PYTHONHOME=sys.base_prefix)
        p = subprocess.Popen([str(here), "-c",
                              "open('/proc/self/comm', 'w').write('LanguageInvoker'); import time; print('up', flush=True); time.sleep(60)"], stdout=subprocess.PIPE, env=env)
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        p.stdout.readline(); import time; time.sleep(0.3)
        import ctypes; libc = ctypes.CDLL(None); libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
        if libc.ptrace(16, p.pid, None, None): self.skipTest("a program may not be looked into here")
        os.waitpid(p.pid, 0); area = ctypes.create_string_buffer(27 * 8); libc.ptrace(12, p.pid, None, area)
        regs = dict(zip(crash.REGS, struct.unpack_from("<21Q", area.raw)))       # it stays stopped, as a crashed one is
        log = self.tmp / "kodi.log"; log.write_text("the log\n"); before = os.umask(0o022); self.addCleanup(os.umask, before)
        def crashed(when):
            r, w = os.pipe(); keep = os.dup(0); os.dup2(r, 0); os.close(r)
            feed = threading.Thread(target=lambda: (os.write(w, core([(p.pid, regs)])), os.close(w))); feed.start()
            try:
                with mock.patch.object(crash, "LOG", str(log)), mock.patch.object(crash, "PYTHON", str(self.tmp / "none")), mock.patch.object(crash.sys,
                     "stdin", mock.Mock(buffer=os.fdopen(0, "rb", closefd=False))), \
                     mock.patch.object(crash.os, "nice"): crash.crashed(p.pid, 11, when, p.pid)
            finally: feed.join(); os.dup2(keep, 0); os.close(keep)
        crashed(1_798_000_000)
        folder, = self.out.iterdir(); text = (folder / "crash.txt").read_text()
        self.assertRegex(text, r"youngest first.*:\n +\d+\.\d\d s  %d LanguageInvoker \(crashed\)\n" % p.pid)       # its age, from the kernel
        self.assertIn("_PyEval_EvalFrameDefault", text); self.assertIn("__libc_start_main", text)
        self.assertEqual((folder / "kodi.log").read_text(), "the log\n"); self.assertEqual({d.stat().st_mode & 0o777 for d in (folder, self.out)}, {0o700})
        self.assertEqual({f.stat().st_mode & 0o777 for f in folder.iterdir()}, {0o600})
        with gzip.open(folder / "threads.json.gz") as f: self.assertEqual(crash.told(json.load(f)), text)      # read again later: the same
        full = lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device"))
        with mock.patch.object(crash.os, "replace", full): crashed(1_798_000_100)
        self.assertEqual(list(self.out.iterdir()), [folder])            # a full disk: no empty folder stays
        log.write_text("2026-12-22 10:00:58.942 T:%d    info <general>: Stopping the application...\n" % p.pid); crashed(1_798_000_200)
        self.assertEqual(sorted(d.name.endswith("-closing") for d in self.out.iterdir()), [False, True])

    @unittest.skipUnless(LINUX, "needs Linux")
    def test_another_program_leaves_nothing(self):
        crash.crashed(os.getpid(), 11, 1_798_000_000, os.getpid()); self.assertFalse(self.out.exists())

    def test_the_service_is_whole(self):
        data = (ROOT / "crash_record").read_bytes(); self.assertFalse([b for b in data if b < 9 or b == 13])
        self.assertIn(b"--on", data)


if __name__ == "__main__": unittest.main()
