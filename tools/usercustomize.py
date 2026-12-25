"""TV: ends the frozen starts of Kodi. Python runs this file by itself each time it starts, from
/userdata/system/.local/lib/python3.12/site-packages/. In every program but Kodi it does nothing.

The freeze is a fault in Python 3.12 (gone in 3.13): Python/getargs.c, parser_init. The first time a function of a
compiled module such as sqlite3 is called, Python makes the list of its argument names. It takes one lock for that,
and an add-on, which runs in a Python of its own inside Kodi, then lets go of the GIL (the lock that lets one thread
run at a time) with the first lock still in its hand. Another add-on that needs any such list in that moment waits
for the first lock while holding the GIL. Neither ever goes on, and every other add-on waits for them.

Kodi's own Python comes up before any add-on, alone, and does not let go of the GIL there. So the lists are made
then: each function below is called once with an argument no function has. Python makes the list, sees the wrong name
and refuses the call, so nothing is carried out. One line in RAN then says which Kodi it was and how it went; the health
check reads it. Undo: delete this file (docs/safeguards.md says what the next install does).

It also asks Python to write down which lines the add-ons were at when Kodi crashes, but only while the crash recorder
(kodi_crash.py) is on: Python's own handler then runs first, and the kernel writes no line of its own about the crash.
"""
import os, sys

NO = {"no such argument": 0}
RAN = "/var/run/forest-steady-start"        # in memory: gone after a restart of the box
CRASH = "/var/run/forest-crash-python"      # where Python writes at a crash; kodi_crash.py keeps it
PATTERN = "/proc/sys/kernel/core_pattern"   # names kodi_crash.py while the crash recorder is on


def calls():
    """(module, the functions in it that make such a list; from Modules/*/clinic/*.h of Python 3.12.8). A function that needs
    an object gets a small one. Not covered: asyncio (slow to load, and no add-on on the TV uses it), get_channel_binding
    and public_bytes in _ssl (they need a connection and a certificate), the codecs for Chinese, Japanese and Korean text
    (cjkcodecs), syslog, and compiled modules that an add-on brings itself"""
    of = lambda thing, *names: [getattr(thing, n) for n in names if hasattr(thing, n)]      # Batocera's sqlite3 has no load_extension
    def sqlite(m):
        c = m.connect(":memory:")
        return [m.connect, m.complete_statement, c.cursor().fetchmany] + of(c, "cursor", "blobopen", "create_function",
            "create_window_function", "create_aggregate", "set_authorizer", "set_progress_handler", "set_trace_callback", "load_extension",
            "backup", "create_collation", "serialize", "deserialize")
    def hashes(m):
        out = of(m, *(n for n in dir(m) if n.startswith("openssl_") and callable(getattr(m, n))), "new", "pbkdf2_hmac", "scrypt", "hmac_digest", "hmac_new")
        return out + of(m.openssl_shake_128(), "digest", "hexdigest") + [m.hmac_new(b"k", digestmod="sha256").update]
    def ssl(m):
        c = m._SSLContext(m.PROTOCOL_TLS_CLIENT)
        return [m.txt2obj] + of(c, "load_cert_chain", "load_verify_locations", "_wrap_socket", "_wrap_bio", "get_ca_certs")
    def pickle(m):
        import io
        return of(m, "dump", "dumps", "load", "loads", "Pickler", "Unpickler") + [m.Pickler(io.BytesIO()).dump, m.Unpickler(io.BytesIO()).find_class]
    def zlib(m):
        c, d = m.compressobj(), m.decompressobj()
        return of(m, "compress", "decompress", "compressobj", "decompressobj") + of(c, "compress", "flush", "__deepcopy__") \
            + of(d, "decompress", "flush", "__deepcopy__") + [m._ZlibDecompressor().decompress]
    def elements(m):
        e = m.Element("a")
        return [m.TreeBuilder, m.XMLParser] + of(e, "append", "extend", "find", "findtext", "findall", "iterfind", "get", "iter", "makeelement", "__setstate__")
    def expat(m): return [m.ParserCreate] + of(m.ParserCreate(), "Parse", "ParseFile", "ExternalEntityParserCreate", "UseForeignDTD")
    def epoll(m):
        e = m.epoll()
        try: return [m.epoll] + of(e, "register", "modify", "unregister", "poll")
        finally: e.close()
    def zones(m):
        import io
        utc = m.ZoneInfo.from_file(io.BytesIO(b"TZif" + bytes(16) + bytes(16) + b"\0\0\0\1\0\0\0\4" + bytes(6) + b"UTC\0"))      # the smallest zone file
        return of(m.ZoneInfo, "from_file", "no_cache", "clear_cache", "_unpickle") + of(utc, "utcoffset", "dst", "tzname")
    return [("_sqlite3", sqlite), ("_hashlib", hashes), ("_ssl", ssl), ("_pickle", pickle), ("zlib", zlib), ("_elementtree", elements),
            ("pyexpat", expat), ("select", epoll), ("_zoneinfo", zones), ("_bz2", lambda m: [m.BZ2Decompressor().decompress]),
            ("_socket", lambda m: [m.socket]),
            ("_datetime", lambda m: [m.datetime.now, type(m.date(2000, 1, 1).isocalendar())]),
            ("_struct", lambda m: [m.Struct, m.unpack_from, m.Struct("b").unpack_from]),
            ("_queue", lambda m: of(m.SimpleQueue(), "put", "put_nowait", "get")),
            ("_bisect", lambda m: of(m, "bisect_left", "bisect_right", "insort_left", "insort_right")),
            ("binascii", lambda m: of(m, "b2a_uu", "a2b_base64", "b2a_base64", "b2a_hex", "hexlify", "a2b_qp", "b2a_qp")),
            ("math", lambda m: of(m, "isclose", "prod", "nextafter")), ("cmath", lambda m: [m.isclose]),
            ("array", lambda m: of(m.array("b"), "extend", "fromfile", "tofile", "__reduce_ex__")),
            ("_csv", lambda m: of(m, "unregister_dialect", "get_dialect", "field_size_limit")),
            ("_lzma", lambda m: [m.LZMADecompressor, m.LZMADecompressor().decompress]),
            ("_md5", lambda m: [m.md5]), ("_sha1", lambda m: [m.sha1]), ("_sha2", lambda m: of(m, "sha224", "sha256", "sha384", "sha512")),
            ("_sha3", lambda m: [m.sha3_256]), ("_blake2", lambda m: [m.blake2b, m.blake2s]),
            ("_multiprocessing", lambda m: [m.SemLock, m.SemLock(1, 1, 1, "/forest-%d" % os.getpid(), True).acquire]),
            ("grp", lambda m: [m.getgrgid, m.getgrnam])]


def warm():
    """makes the lists. Returns [(module, function or None, what went wrong)]: a module this Python lacks is passed over"""
    wrong = []
    for name, functions in calls():
        try: found = functions(__import__(name))
        except ModuleNotFoundError: continue
        except Exception as e: wrong.append((name, None, repr(e))); continue
        for f in found:
            try: f(**NO); wrong.append((name, f.__name__, "took the wrong argument"))
            except TypeError: pass
            except Exception as e: wrong.append((name, f.__name__, repr(e)))
    return wrong


def wanted():
    """only in Kodi, on the Python with the fault, and only in Kodi's own Python: every add-on's runs this file too"""
    if sys.version_info[:2] != (3, 12) or os.path.basename(os.readlink("/proc/self/exe")) != "kodi.bin": return False
    import _xxsubinterpreters as pythons
    return pythons.get_current() == pythons.get_main()


def listen():
    """Python writes the add-on's lines to CRASH when Kodi crashes, and Kodi then ends as it does without this"""
    with open(PATTERN) as f:
        if "/kodi_crash.py " not in f.read(): return
    import faulthandler
    faulthandler.enable(os.open(CRASH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), all_threads=True)      # stays open as long as Kodi


def main():
    if not wanted(): return
    try: listen()
    except Exception: pass          # no such lines then; the rest of a crash is kept all the same
    try: how = "; ".join("%s %s: %s" % w for w in warm()) or "all made"
    except Exception as e: how = repr(e)
    with open(RAN, "w") as f: f.write("%d %s\n" % (os.getpid(), how))


if __name__ == "usercustomize":
    try: main()
    except Exception: pass          # never in the way of a start; without its line the health check says that it did not run
