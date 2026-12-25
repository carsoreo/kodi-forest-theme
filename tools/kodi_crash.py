"""TV: keeps what can be known about a crash of Kodi. The service crash_record switches it on at each start of the box:
the kernel then starts this file whenever a program crashes and holds the program until it lets go. For anything but
Kodi it ends at once and nothing is kept. For Kodi it takes the registers and the top of the stack of every thread (a
second or two), lets Kodi end as it would have, and writes a folder in /userdata/system/kodi-crashes/:

    crash.txt       what crashed and where, the add-on script, every script at work with its age, and the calls that led
                    there, for every thread
    python.txt      the Python lines of the add-on that crashed (usercustomize.py asks Python for them)
    kernel.txt      the kernel's own lines about it, when it wrote any
    kodi.log        Kodi's log up to the crash
    threads.json.gz the registers, stacks and loaded files crash.txt is made from

The newest KEEP folders stay, at most ROOM bytes together. A crash while Kodi was closing goes into a folder ending in
"-closing"; only the newest of those stays, and it never pushes out another. They can hold names and keys: the files are
root's alone, and not in /userdata/system/logs, which batocera-support packs up to be sent.

    kodi_crash.py --on                  switch it on (the service does this, and switches it off by itself)
    kodi_crash.py --core <pid> <signal> <time> <thread>      what the kernel starts, with the crash on standard input
    kodi_crash.py --read <folder> [<folder with copies of the box's libraries>]      make crash.txt again and print it
"""
import base64, bisect, glob, gzip, json, os, re, shutil, signal, struct, sys, time

OUT = os.environ.get("KODI_CRASHES", "/userdata/system/kodi-crashes")
LOG = os.environ.get("KODI_DIR", "/userdata/system/.kodi") + "/temp/kodi.log"
PYTHON = "/var/run/forest-crash-python"         # usercustomize.py has Python write there; in memory
PATTERN = "/proc/sys/kernel/core_pattern"
BEFORE = "/var/run/forest-core-pattern"         # the setting as it was; the service puts it back
PROGRAM = "kodi.bin"
KEEP, ROOM = 5, 30 << 20
CLOSING = "-closing"                            # the end of a folder's name when Kodi was closing
STACK, OTHERS, ALL = 256 << 10, 64 << 10, 8 << 20      # of the thread that crashed, of each other one, together
LOG_END = 5 << 20
PATIENCE = 20                                   # seconds Kodi is held at the very most
LOOK = 1.0                                      # ...and of those, for the names of what the other threads were running
AT_WORK = ("LanguageInvoker", "JobWorker")      # Kodi's names for a thread with an add-on's script, and for one that waits for a folder
REGS = "r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi orig_rax rip cs eflags rsp ss".split()      # as the kernel saves them
CONTEXT = "r8 r9 r10 r11 r12 r13 r14 r15 rdi rsi rbp rbx rdx rax rcx rsp rip".split()                          # as a signal handler finds them
DWARF = "rax rdx rcx rbx rsi rdi rbp rsp r8 r9 r10 r11 r12 r13 r14 r15 rip".split()                             # as the unwind tables number them
RESTORE = b"\x48\xc7\xc0\x0f\x00\x00\x00\x0f\x05"      # the C library's way out of a signal handler: marks the frame below it


# ---- on

def switch_on():
    with open(PATTERN) as f: now = f.read().strip()
    here = os.path.abspath(__file__); line = "|%s -I -S %s --core %%P %%s %%t %%I" % (sys.executable, here)
    if len(line) > 127: sys.exit("The path is too long for the kernel: " + line)
    if here not in now:
        with open(BEFORE + ".new", "w") as f: f.write(now + "\n")
        os.replace(BEFORE + ".new", BEFORE)
    with open(PATTERN, "w") as f: f.write(line + "\n")


# ---- while the kernel holds Kodi

def regions(text):
    """[(start, end, rights, offset in the file, path)] from /proc/<pid>/maps"""
    out = []
    for line in text.splitlines():
        f = line.split(None, 5); start, end = (int(x, 16) for x in f[0].split("-"))
        out.append((start, end, f[1], int(f[2], 16), f[5] if len(f) > 5 else ""))
    return out


def region(maps, address):
    return next((m for m in maps if m[0] <= address < m[1]), None)


def notes(core):
    """the notes at the start of a core file, read as a stream: [(type, content)]"""
    def take(n):
        data = b""
        while len(data) < n:
            more = core.read(n - len(data))
            if not more: raise EOFError("the crash stopped short")
            data += more
        return data
    head = take(64)
    if head[:6] != b"\x7fELF\x02\x01": raise ValueError("no 64-bit core file")
    phoff, count = struct.unpack_from("<Q", head, 32)[0], struct.unpack_from("<H", head, 56)[0]
    take(phoff - 64); at = phoff; table = take(56 * count); at += len(table)
    for i in range(count):
        kind, _, offset, _, _, size = struct.unpack_from("<IIQQQQ", table, 56 * i)
        if kind == 4: break
    else: raise ValueError("no notes in the core file")
    take(offset - at); data = take(size); out = []; at = 0
    while at + 12 <= len(data):
        name, size, kind = struct.unpack_from("<III", data, at); at += 12 + (name + 3 & ~3)
        out.append((kind, data[at:at + size])); at += size + 3 & ~3
    return out


def signal_frame(stack, base, code):
    """(registers, how, address) of the fault, when a signal handler ran on this stack: Python's own runs first and then
    passes the signal on. how: "reading", "writing" or "running". code(address, size) reads the program"""
    seen = {}
    for at in range(0, len(stack) - 440, 8):
        value = struct.unpack_from("<Q", stack, at)[0]
        if value not in seen: seen[value] = value > 4096 and code(value, len(RESTORE)) == RESTORE
        if seen[value]:
            found = struct.unpack_from("<23Q", stack, at + 8 + 40)      # the registers, flags, segments, error, trap, mask, address
            if found[18] & 0xffff == 0x33 and found[20] < 32:
                how = "running" if found[19] & 16 else "writing" if found[19] & 2 else "reading"
                return dict(zip(CONTEXT, found)), how if found[20] == 14 else "", found[22]
    return None


def scripts(read, maps, stack, deep=16 << 10, until=None):
    """the script files and add-on folders Kodi's part of the thread holds. That part is the oldest end of the stack; it points
    at Kodi's objects, and those hold the path as text. This names the add-on also when its Python is gone already"""
    heap = sorted((m[0], m[1]) for m in maps if m[2].startswith("rw") and not m[4].startswith("/")); starts = [m[0] for m in heap]
    def good(p):
        if p <= 4096 or p % 8: return False
        i = bisect.bisect_right(starts, p) - 1
        return i >= 0 and p < heap[i][1]
    words = lambda data: set(struct.unpack_from("<%dQ" % (len(data) // 8), data))
    late = lambda: until is not None and time.monotonic() > until
    out, looked = [], set()
    def look(p):
        looked.add(p); data = read(p, 512)
        for hit in re.findall(rb"/[\x20-\x7e]{0,200}/addons/[\x20-\x7e]{3,200}?\.py(?!\w)|plugin://[\x21-\x7e]{3,300}", data):
            if hit.decode() not in out: out.append(hit.decode())
        return data
    for p in sorted(filter(good, words(stack[-deep:]))):
        if late(): break
        data = look(p)
        for q in filter(good, words(data) - looked): look(q)
        if len(looked) > 40000: break
    return out[:20]


def age(here, tid, up):
    """seconds since this thread began, or None. up: seconds since the box did"""
    try:
        with open("%s/task/%d/stat" % (here, tid)) as f: return round(up - int(f.read().rsplit(")", 1)[1].split()[19]) / os.sysconf("SC_CLK_TCK"), 2)
    except (OSError, ValueError, IndexError): return None


def record(pid, number, when, thread, core, proc="/proc"):
    """everything that is gone once Kodi has ended"""
    here = "%s/%d" % (proc, pid)
    def text(path):
        try:
            with open(path, errors="replace") as f: return f.read()
        except OSError: return ""
    maps = regions(text(here + "/maps")); memory = os.open(here + "/mem", os.O_RDONLY)
    def read(address, size):
        try: return os.pread(memory, size, address)
        except (OSError, OverflowError, ValueError): return b""
    def top(sp, size):
        m = region(maps, sp)
        return read(sp, min(size, m[1] - sp)) if m else b""
    threads, info, left = [], None, ALL
    for kind, data in notes(core):
        if kind == 1 and len(data) >= 336:
            regs = dict(zip(REGS, struct.unpack_from("<21Q", data, 112))); tid = struct.unpack_from("<i", data, 32)[0]
            sp = regs["rsp"] - 128 & ~7; stack = top(sp, min(left, STACK if not threads else OTHERS)); left -= len(stack)      # the first is the one that crashed
            threads.append({"id": tid, "name": text("%s/task/%d/comm" % (here, tid)).strip(), "regs": regs, "stacks": [[sp, stack]]})
        elif kind == 0x53494749 and info is None: info = data
    if not threads: raise ValueError("no threads in the core file")
    how, address = ("using", struct.unpack_from("<Q", info, 16)[0]) if info and struct.unpack_from("<i", info, 8)[0] in (1, 2) else ("", 0)
    first = threads[0]; sp, stack = first["stacks"][0]
    handled = signal_frame(stack, sp, read)
    if handled:
        first["fault"], how, address = handled
        if region(maps, first["fault"]["rsp"]) != region(maps, sp):        # the handler had a stack of its own
            sp = first["fault"]["rsp"] - 128 & ~7; stack = top(sp, STACK); first["stacks"].append([sp, stack])
    named = scripts(read, maps, stack)
    try: up = float(text(proc + "/uptime").split()[0])
    except (IndexError, ValueError): up = None
    for t in threads: t["age"] = age(here, t["id"], up) if up is not None else None
    until = time.monotonic() + LOOK
    # the youngest first: two that began together are what to look for
    for t in sorted((t for t in threads if t["name"] in AT_WORK), key=lambda t: t["age"] if t["age"] is not None else 1e9):
        t["scripts"] = named if t is first else scripts(read, maps, t["stacks"][-1][1], until=until)
    os.close(memory)
    return {"program": os.readlink(here + "/exe"), "pid": pid, "thread": thread, "signal": number, "how": how, "address": address, "time": when,
            "scripts": named, "maps": [m for m in maps if m[4].startswith("/")], "threads": threads}


def kernel_lines(thread):
    """what the kernel said about this thread in its last lines, and the line after each"""
    lines = []
    try: f = os.open("/dev/kmsg", os.O_RDONLY | os.O_NONBLOCK)
    except OSError: return ""
    while True:
        try: lines.append(os.read(f, 8192).decode("utf-8", "replace").split(";", 1)[-1].splitlines()[0])
        except BlockingIOError: break
        except OSError as e:
            if e.errno == 32: continue          # overwritten while reading: go on with the next
            break
    os.close(f)
    return "".join(l + "\n" + (after + "\n" if after.startswith("Code:") else "") for l, after in zip(lines, lines[1:] + [""]) if "[%d]" % thread in l)


def closing(log, pid):
    """had this Kodi begun to close? Its main thread, whose number is the program's, then writes this line. Another number is
    an earlier Kodi's log: this one crashed before it opened its own"""
    return re.search(rb"T:%d +info <general>: Stopping the application\.\.\.\s" % pid, log + b"\n") is not None


def prune():
    """the newest KEEP crashes, and of those as many as fit in ROOM; the newest always stays. A crash while Kodi closed is
    kept apart: only the newest, and only in the room the others leave. A folder without a whole file goes"""
    size, real, apart = 0, 0, 0
    folders = sorted((d for d in glob.glob(OUT + "/2*") if os.path.isdir(d)), reverse=True)
    for folder in sorted(folders, key=lambda d: d.endswith(CLOSING)):       # stable: the real ones first, each newest first
        files = [os.path.join(at, name) for at, _, names in os.walk(folder) for name in names]
        if all(f.endswith(".new") for f in files): shutil.rmtree(folder, ignore_errors=True); continue
        here = sum(map(os.path.getsize, files))
        if folder.endswith(CLOSING): stays = not apart and size + here <= ROOM; apart += 1
        else: stays = not real or real < KEEP and size + here <= ROOM; real += 1
        if stays: size += here
        else: shutil.rmtree(folder, ignore_errors=True)


def crashed(pid, number, when, thread):
    try: program = os.readlink("/proc/%d/exe" % pid)
    except OSError: return
    if os.path.basename(program.replace(" (deleted)", "")) != PROGRAM: return
    os.umask(0o077); signal.alarm(PATIENCE)     # should this hang, it is ended and Kodi is let go
    found = trouble = None
    try: found = record(pid, number, when, thread, sys.stdin.buffer)
    except Exception as e: trouble = repr(e)
    os.close(0)                                 # the kernel stops writing: Kodi ends now
    signal.alarm(0); os.nice(10)
    def end_of(path):
        try:
            with open(path, "rb") as f: f.seek(max(0, os.path.getsize(path) - LOG_END)); return f.read()
        except OSError: return b""
    log = end_of(LOG); tail = CLOSING if closing(log, pid) else ""
    folder = OUT + time.strftime("/%Y-%m-%d-%H%M%S", time.localtime(when))
    while os.path.exists(folder + tail): folder += "-2"
    folder += tail
    def keep(name, make):
        """one file, whole or not at all; its trouble (a full disk) does not stop the others"""
        path = folder + "/" + name
        try:
            data = make()
            if data:
                with open(path + ".new", "wb") as f: f.write(data)
                os.replace(path + ".new", path)
        except Exception:
            try: os.remove(path + ".new")
            except OSError: pass
    def threads():
        for t in found["threads"]: t["stacks"] = [[sp, base64.b64encode(stack).decode()] for sp, stack in t["stacks"]]
        return gzip.compress(json.dumps(found).encode(), 6)
    def python():
        return end_of(PYTHON) if os.path.getmtime(PYTHON) >= when - 60 else b""      # else an earlier Kodi's
    try:
        os.makedirs(folder, mode=0o700)
        if found: keep("threads.json.gz", threads)
        else: keep("crash.txt", lambda: ("Kodi crashed with signal %d. Its threads could not be read: %s\n" % (number, trouble)).encode())
        keep("kodi.log", lambda: log); keep("python.txt", python); keep("kernel.txt", lambda: kernel_lines(thread).encode())
        if found: keep("crash.txt", lambda: told(found).encode())       # last: the rest is safe whatever happens here
    finally: prune()


# ---- afterwards: which calls led there

class Program:
    """one program or library file: its unwind tables and the names of its functions"""
    def __init__(self, path):
        with open(path, "rb") as f: self.d = d = f.read()
        if d[:6] != b"\x7fELF\x02\x01": raise ValueError("not a 64-bit program")
        phoff, shoff = struct.unpack_from("<QQ", d, 32); count, size, sections = struct.unpack_from("<HHH", d, 56)
        self.loads, self.frames, self.names = [], None, []
        for i in range(count):
            kind, _, offset, address, _, length = struct.unpack_from("<IIQQQQ", d, phoff + 56 * i)
            if kind == 1: self.loads.append((offset, address, length))
            if kind == 0x6474e550: self.frames = address
        heads = [struct.unpack_from("<IIQQQQIIQQ", d, shoff + 64 * i) for i in range(sections)] if shoff else []
        for kind, table in ((h[1], h) for h in heads):
            if kind in (2, 11):
                names = heads[table[6]][4]
                for name, info, _, _, value, length in struct.iter_unpack("<IBBHQQ", d[table[4]:table[4] + table[5]]):
                    if info & 15 in (2, 10) and value: self.names.append((value, length, names + name))
        self.names.sort()

    def address(self, offset):
        return next((offset - o + a for o, a, n in self.loads if o <= offset < o + n), None)

    def at(self, address):
        return next((address - a + o for o, a, n in self.loads if a <= address < a + n), None)

    def name(self, address, shown):
        """the function this address is in. The caller's own place is just after its call, so the byte before that is looked up"""
        i = bisect.bisect_right(self.names, (address, 1 << 64, 0)) - 1
        if i < 0: return ""
        value, length, name = self.names[i]
        text = self.d[name:self.d.index(b"\0", name)].decode("utf-8", "replace")
        return "%s+0x%x" % (text, shown - value) if address < value + max(length, 1) else "(after %s)" % text      # a function without a name

    def number(self, at, form, base=0):
        """a number as the unwind tables write it: (value, position after it)"""
        if form == 0xff: return None, at
        kind = form & 15
        if kind in (1, 9): value, end = leb(self.d, at, kind == 9)
        else:
            f = {0: "<Q", 2: "<H", 3: "<I", 4: "<Q", 10: "<h", 11: "<i", 12: "<q"}[kind]; value = struct.unpack_from(f, self.d, at)[0]; end = at + struct.calcsize(f)
        if value and form & 0x70 == 0x10: value += self.address(at)
        elif value and form & 0x70 == 0x30: value += base
        return value, end

    def rules(self, address):
        """how to get from this place in the program to its caller: (rule for the frame's address, {register: rule}, return register)"""
        if self.frames is None: return None
        d, head = self.d, self.at(self.frames)
        if d[head] != 1 or d[head + 3] != 0x3b: return None        # the only form in use: a sorted table
        _, at = self.number(head + 4, d[head + 1], self.frames); count, at = self.number(at, d[head + 2], self.frames)
        low, high = 0, count
        while low < high:
            middle = (low + high) // 2
            if struct.unpack_from("<i", d, at + 8 * middle)[0] + self.frames <= address: low = middle + 1
            else: high = middle
        if not low: return None
        entry = self.at(struct.unpack_from("<i", d, at + 8 * (low - 1) + 4)[0] + self.frames)
        length, back = struct.unpack_from("<II", d, entry); end = entry + 4 + length
        cie = entry + 4 - back; size = struct.unpack_from("<I", d, cie)[0]; stop = cie + 4 + size
        at = cie + 9; zero = d.index(b"\0", at); extra = d[at:zero].decode(); at = zero + 1
        step, at = leb(d, at); scale, at = leb(d, at, True); back_to, at = leb(d, at); form = 0
        if extra[:1] == "z":
            size, at = leb(d, at); program = at + size
            for c in extra[1:]:
                if c == "R": form = d[at]; at += 1
                elif c == "L": at += 1
                elif c == "P": _, at = self.number(at + 1, d[at])
        else: program = at
        start, at = self.number(entry + 8, form); size, at = self.number(at, form & 15)
        if not start <= address < start + size: return None
        if extra[:1] == "z": size, at = leb(d, at); at += size
        first = {"cfa": None}; self.run(program, stop, first, {}, step, scale, form, start, None)
        state = dict(first); self.run(at, end, state, first, step, scale, form, start, address)
        return state.pop("cfa"), state, back_to

    def run(self, at, end, state, first, step, scale, form, here, until):
        d, kept = self.d, []
        while at < end:
            op = d[at]; at += 1; low = op & 63
            if op >> 6 == 1: here += low * step
            elif op >> 6 == 2: value, at = leb(d, at); state[low] = ("at", value * scale)
            elif op >> 6 == 3: state.pop(low, None); state.update({low: first[low]} if low in first else {})
            elif op == 0: pass
            elif op == 1: here, at = self.number(at, form)
            elif op in (2, 3, 4): f = {2: "<B", 3: "<H", 4: "<I"}[op]; here += struct.unpack_from(f, d, at)[0] * step; at += struct.calcsize(f)
            elif op in (5, 0x11): r, at = leb(d, at); value, at = leb(d, at, op == 0x11); state[r] = ("at", value * scale)
            elif op == 6: r, at = leb(d, at); state.pop(r, None); state.update({r: first[r]} if r in first else {})
            elif op == 7: r, at = leb(d, at); state[r] = ("gone",)
            elif op == 8: r, at = leb(d, at); state.pop(r, None)
            elif op == 9: r, at = leb(d, at); value, at = leb(d, at); state[r] = ("in", value)
            elif op == 10: kept.append(dict(state))
            elif op == 11: state.clear(); state.update(kept.pop())
            elif op in (12, 0x12): r, at = leb(d, at); value, at = leb(d, at, op == 0x12); state["cfa"] = ("reg", r, value * (scale if op == 0x12 else 1))
            elif op == 13: r, at = leb(d, at); state["cfa"] = ("reg", r, state["cfa"][2])
            elif op in (14, 0x13): value, at = leb(d, at, op == 0x13); state["cfa"] = ("reg", state["cfa"][1], value * (scale if op == 0x13 else 1))
            elif op == 15: size, at = leb(d, at); state["cfa"] = ("sum", d[at:at + size]); at += size
            elif op in (16, 0x16): r, at = leb(d, at); size, at = leb(d, at); state[r] = ("sum at" if op == 16 else "sum", d[at:at + size]); at += size
            elif op == 0x14: r, at = leb(d, at); value, at = leb(d, at); state[r] = ("is", value * scale)
            elif op == 0x2e: _, at = leb(d, at)
            else: raise ValueError("unwind step 0x%x" % op)
            if until is not None and here > until: return      # past the place looked for; a move itself changes no rule


def leb(d, at, signed=False):
    value = shift = 0
    while True:
        b = d[at]; at += 1; value |= (b & 127) << shift; shift += 7
        if b < 128: return (value - (1 << shift) if signed and b & 64 else value), at


def total(code, regs, word, stack=()):
    """the small sums some unwind rules are written as"""
    s, at = list(stack), 0
    while at < len(code):
        op = code[at]; at += 1
        if 0x30 <= op <= 0x4f: s.append(op - 0x30)
        elif 0x70 <= op <= 0x8f: value, at = leb(code, at, True); s.append(regs[DWARF[op - 0x70]] + value)
        elif op == 6: s.append(word(s.pop()))
        elif op in (8, 9): s.append(struct.unpack_from("<B" if op == 8 else "<b", code, at)[0]); at += 1
        elif op in (10, 11): s.append(struct.unpack_from("<H" if op == 10 else "<h", code, at)[0]); at += 2
        elif op == 0x12: s.append(s[-1])
        elif op == 0x23: value, at = leb(code, at); s.append(s.pop() + value)
        elif op in (0x1a, 0x1c, 0x22, 0x24, 0x2a):
            b, a = s.pop(), s.pop(); s.append({0x1a: a & b, 0x1c: a - b, 0x22: a + b, 0x24: a << (b & 63), 0x2a: int(a >= b)}[op])
        else: raise ValueError("sum step 0x%x" % op)
    return s[-1]


def calls(regs, stacks, maps, program, most=60):
    """the calls that led to these registers, newest first: [(place in words, how sure)]"""
    out, first = [], True
    def word(address):
        for base, data in stacks:
            if base <= address <= base + len(data) - 8: return struct.unpack_from("<Q", data, address - base)[0]
        raise LookupError("the kept part of the stack ends here")
    while len(out) < most:
        pc = regs["rip"]; m = region(maps, pc)
        if not m or "x" not in m[2]:
            if out and not m and not pc: break
            out.append("0x%x (in no file)" % pc)
            if not first: break
            try: regs = dict(regs, rip=word(regs["rsp"]), rsp=regs["rsp"] + 8)         # a call to nowhere: its caller is on top of the stack
            except LookupError: break
            first = False; continue
        offset = pc - m[0] + m[3]; p = program(m[4]); place = "%s+0x%x" % (os.path.basename(m[4]), offset)
        if not p: out.append(place + " (no copy of this file)"); break
        address = p.address(offset); look = address if first else address - 1
        out.append("%-40s %s" % (place, p.name(look, address))); here = p.at(address)
        if p.d[here:here + len(RESTORE)] == RESTORE:
            try: regs = {n: word(regs["rsp"] + 40 + 8 * i) for i, n in enumerate(CONTEXT)}
            except LookupError as e: out.append("... " + str(e)); break
            out.append("---- the signal came here"); first = True; continue
        first = False
        try:
            rules = p.rules(look)
            if not rules: raise LookupError("no way back is known from here")
            cfa, rest, back = rules
            frame = regs[DWARF[cfa[1]]] + cfa[2] if cfa[0] == "reg" else total(cfa[1], regs, word)
            new = dict(regs, rsp=frame)
            for r, rule in rest.items():
                if r >= len(DWARF): continue
                if rule[0] == "at": new[DWARF[r]] = word(frame + rule[1])
                elif rule[0] == "is": new[DWARF[r]] = frame + rule[1]
                elif rule[0] == "in": new[DWARF[r]] = regs[DWARF[rule[1]]]
                elif rule[0] == "sum at": new[DWARF[r]] = word(total(rule[1], regs, word, [frame]))
                elif rule[0] == "sum": new[DWARF[r]] = total(rule[1], regs, word, [frame])
            if back in rest and rest[back][0] == "gone" or not new["rip"]: break         # the first call of the thread
            if new["rsp"] <= regs["rsp"]: raise LookupError("the stack makes no sense from here")
            regs = new
        except (LookupError, ValueError, KeyError, TypeError, struct.error) as e: out.append("... " + (str(e) or repr(e))); break
    return out


def told(found, libraries=None):
    """crash.txt"""
    maps = [tuple(m) for m in found["maps"]]; cache = {}
    def program(path):
        if path not in cache:
            try: cache[path] = Program(os.path.join(libraries, os.path.basename(path)) if libraries else path)
            except (OSError, ValueError, struct.error, IndexError): cache[path] = None
        return cache[path]
    try: name = signal.Signals(found["signal"]).name
    except ValueError: name = "signal %d" % found["signal"]
    out = ["Kodi crashed on %s: %s%s" % (time.strftime("%Y-%m-%d at %H:%M:%S", time.localtime(found["time"])), name,
           ", %s address 0x%x" % (found["how"], found["address"]) if name in ("SIGSEGV", "SIGBUS") and found["how"] else "")]
    if found["scripts"]: out += ["", "Scripts this thread's part of Kodi names (the add-on is most likely among them):"] + ["    " + s for s in found["scripts"]]
    led = []
    for n, t in enumerate(found["threads"]):
        stacks = [(sp, base64.b64decode(data) if isinstance(data, str) else data) for sp, data in t["stacks"]]
        fault = t.get("fault") if not n else None               # Python's own handler and what it did are left out
        led.append(calls(fault or t["regs"], stacks, maps, program, 60 if not n else 25))
    # an older record has no "scripts". A JobWorker lives on from job to job, so its age says nothing, and an idle one is left out
    busy = [(t["name"] == "JobWorker", t["age"] if t["age"] is not None else 1e9, n, t) for n, t in enumerate(found["threads"])
            if "scripts" in t and (t["name"] != "JobWorker" or any("PluginDirectory" in line for line in led[n]))]
    if busy: out += ["", "Scripts at work, the youngest first, then the rows and lists that wait for an add-on (JobWorker):"]
    for job, _, n, t in sorted(busy, key=lambda b: b[:3]):
        out.append("    %10s  %d %s%s" % ("" if job or t["age"] is None else "%.2f s" % t["age"], t["id"], t["name"], "" if n else " (crashed)"))
        out += ["                  " + s for s in t["scripts"][:4]]
    for n, t in enumerate(found["threads"]):
        out += ["", "%s %d %s" % ("Thread that crashed:" if not n else "Thread", t["id"], t["name"])]
        out += ["    " + line for line in led[n]]
    first = found["threads"][0]; regs = first.get("fault") or first["regs"]
    return "\n".join(out + ["", "Registers: " + " ".join("%s=%x" % r for r in regs.items()), ""])


def main(argv):
    if argv[:1] == ["--core"]: crashed(*map(int, argv[1:5]))
    elif argv == ["--on"]: switch_on()
    elif argv[:1] == ["--read"] and len(argv) in (2, 3):
        with gzip.open(argv[1] + "/threads.json.gz") as f: print(told(json.load(f), *argv[2:]))
    else: sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
