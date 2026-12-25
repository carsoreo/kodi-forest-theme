"""The part of tools/kodi_walk.py that runs on the TV or the mobile device. kodi_walk.py sends it over ssh with a DATA
line in front; it is never copied to the device. It presses its way through Kodi's screens and saves a picture of each.

It follows CONTRIBUTING.md, "Testing on a device", by construction:
  - it starts only when Kodi answers, nothing plays, Kodi is on Home with no dialog open, nobody has used it for two
    minutes, the skin is Arctic Fuse 2, a settings copy exists and no other walk is running
  - after every press it waits until Kodi is idle, and it stops the whole walk the moment something plays
  - Select is pressed in one place only, on a film in Home's first row whose address is Fen Light's title page, after
    a check that this is what has the focus
  - a window that was asked for and did not come ends the walk: it may still come, and the next press would land in it
  - a walk opens at most one add-on folder and leaves it with Back, then lets Kodi settle. The scene "back" is the one
    exception: it opens the same folder again and again, each time only after Kodi has settled on Home
  - it never changes a setting, the volume or the mute state (Kodi saves its settings file on such a change)
  - it has a time limit, and at the end it goes back to Home and watches a little longer for a late window. Only
    there, on the way out, it presses Back after 8 s when Kodi still looks busy: better than being left in a folder"""
import codecs, glob, json, os, re, socket, struct, time

SKIN = "skin.arctic.fuse.2"
TABS, ROW = 300, 601                                    # the Home tabs and the first row of posters
# Home's row only counts on Home: in any other window Kodi reports that control as updating for ever
BUSY = ["Window.IsActive(busydialog)", "Window.IsActive(busydialognocancel)", "Container.IsUpdating", "Window.IsVisible(home) + Container(%d).IsUpdating" % ROW]
HOME, TITLE, FOLDER = "Home.xml", "extras.xml", "MyVideoNav.xml"
SETTINGS, CHOICE = "settings_manager.xml", "select.xml"       # Fen Light's own windows
FEN = "plugin://plugin.video.fenlight/?mode="
FILM, SHOW = 10843, 1396                                # After Hours and Breaking Bad at TMDb: only looked at, never played


PLAYED = "something started to play: it was stopped, and the walk ends"


class Stop(Exception):
    """the walk ends here"""


class Gone(Stop):
    """Kodi is not there any more"""


class Skip(Exception):
    """this scene ends here, the next one starts from Home"""


class Kodi:
    def __init__(self, limit):
        self.sock, self.text, self.n, self.end = None, "", 0, time.time() + limit
        self.leaving = self.stopped_playback = False
        self.rounds, self.said = 40, []
        self.last_stop = 0.0
        self.decode, self.json = codecs.getincrementaldecoder("utf-8")("ignore"), json.JSONDecoder()

    def ask(self, method, params):
        """one JSON-RPC call; the whole reply"""
        if self.sock is None: self.sock = socket.create_connection(("127.0.0.1", 9090), 5); self.sock.settimeout(20)
        self.n += 1
        self.sock.sendall(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}).encode())
        while True:
            self.text = self.text.lstrip()
            try: reply, end = self.json.raw_decode(self.text)
            except ValueError:
                data = self.sock.recv(65536)
                if not data: raise Gone("Kodi closed the connection")
                self.text += self.decode.decode(data); continue
            self.text = self.text[end:]
            if reply.get("id") == self.n: return reply      # anything else is a notice Kodi sends to everyone

    def rpc(self, method, **params):
        if time.time() > self.end: raise Stop("the time limit is over")
        reply = self.ask(method, params)
        # an error must not read as "nothing plays" or "not busy"
        if "result" not in reply: raise Stop("Kodi answered %s with %s" % (method, json.dumps(reply.get("error"))[:120]))
        return reply["result"]

    def builtin(self, command):
        """Kodi's event port takes built-in commands; JSON-RPC has none for them"""
        payload = b"\x01" + command.encode() + b"\x00"
        packet = b"XBMC\x02\x00" + struct.pack(">HLLHL", 0x0A, 1, 1, len(payload), 0x57414C4B) + b"\0" * 10 + payload
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u: u.sendto(packet, ("127.0.0.1", 9777))

    def labels(self, *names): return self.rpc("XBMC.GetInfoLabels", labels=list(names))
    def label(self, name): return self.labels(name).get(name, "")
    def true(self, *conditions): return any(self.rpc("XBMC.GetInfoBooleans", booleans=list(conditions)).values())
    def window(self): return self.label("Window.Property(xmlfile)").replace("\\", "/").rsplit("/", 1)[-1]
    def scripts(self):
        """how many add-on scripts Kodi has open. Its rows that are not on screen do not say when they have loaded"""
        count = 0
        for main in glob.glob("/proc/[0-9]*/comm"):
            try:
                if open(main).read().strip() == "kodi.bin": count += sum(open(t).read().strip() == "LanguageInvoker" for t in glob.glob(main[:-4] + "task/*/comm"))
            except OSError: pass        # it ended while it was looked at
        return count
    def playing(self): return bool(self.rpc("Player.GetActivePlayers"))

    def safe(self):
        going = self.rpc("Player.GetActivePlayers")
        if going:
            for player in going: self.rpc("Player.Stop", playerid=player["playerid"])
            self.stopped_playback, self.last_stop = True, time.time()
            if not self.leaving: raise Stop(PLAYED)       # on the way out it is stopped too, and the way out goes on

    def idle(self, settle=0.5, limit=30):
        """waits until Kodi has been quiet for two looks in a row"""
        end, quiet = time.time() + (8 if self.leaving else limit), 0
        while quiet < 2:
            if time.time() > end:
                if self.leaving: break      # the way out goes on: a Kodi left inside an add-on folder is the worse end
                raise Skip("Kodi stayed busy")
            self.safe()
            quiet = 0 if self.true(*BUSY) else quiet + 1
            time.sleep(0.25)
        time.sleep(settle)

    def press(self, action, times=1):
        for _ in range(times): self.rpc("Input.ExecuteAction", action=action); self.idle()

    def focus(self, control): self.builtin("SetFocus(%d)" % control); time.sleep(0.4); self.idle()

    def expect(self, *windows, limit=20):
        """a window that was asked for. When it does not come the walk ends: it may come later, under the next press"""
        end = time.time() + limit
        while self.window() not in windows:
            if time.time() > end: raise Stop("asked for %s, Kodi shows %s" % (" or ".join(windows), self.window() or "nothing"))
            self.safe(); time.sleep(0.5)
        self.idle()

    def home(self):
        """back to Home from wherever a scene ended: dialogs closed, then Back, and only then the direct way"""
        for step in range(8):
            if self.window() == HOME: return self.idle(settle=1.5)
            if step == 0: self.builtin("Dialog.Close(all,true)")
            elif step < 6: self.rpc("Input.ExecuteAction", action="back")
            else: self.builtin("ActivateWindow(home)")
            time.sleep(1); self.idle()
        raise Stop("could not get back to Home; Kodi shows " + self.window())


def scenes(k, shot):
    """{name: what it does}. Each starts on Home and may end anywhere: the walk goes Home after it"""
    def first_tab():
        k.focus(TABS)
        k.press("left", max(int(k.label("Container(%d).CurrentItem" % TABS) or 1) - 1, 0))

    def first_row():
        """the first tab's first row, and sure of it: what a press does depends on where it lands"""
        first_tab(); k.focus(ROW)
        if k.window() != HOME or not k.true("Control.HasFocus(%d)" % ROW): raise Skip("Home's first row did not take the focus")

    def tabs():
        first_tab(); shot("home-tabs")
        count = int(k.label("Container(%d).NumItems" % TABS) or 0)
        for n in range(count):
            name = re.sub(r"[^\w]+", "-", k.label("Container(%d).ListItem.Label" % TABS).lower()).strip("-") or "tab%d" % n      # goes into a file name
            if n: shot("tab-" + name)
            k.press("down"); shot("tab-%s-row" % name); k.focus(TABS)
            if n < count - 1: k.press("right")
        k.press("left", count - 1)

    def row():
        first_row(); shot("row"); k.press("right", 2); shot("row-moved"); k.press("left", 2)
        k.press("down"); shot("row-names"); k.press("up")

    def music():
        """the Music tab's card: each album in its first row, then the album info dialog over it"""
        first_tab()
        for n in range(int(k.label("Container(%d).NumItems" % TABS) or 0)):
            if k.label("Container(%d).ListItem.Label" % TABS) == "Music": break
            k.press("right")
        else: raise Skip("no Music tab")
        k.press("down"); shot("music-first")
        k.press("right"); shot("music-second")
        k.press("info"); time.sleep(1.5); k.idle(); shot("music-info"); k.press("back")

    def genres():
        first_tab(); k.press("up")
        if k.window() == HOME: raise Skip("no menu opened above the tab")
        shot("genre-menu"); k.press("down", 2); shot("genre-menu-down")
        k.press("up", 2)        # the menu opens where it was left: it is left where it was

    def options():
        first_row(); k.press("contextmenu")
        if k.window() == HOME: raise Skip("no options menu opened")
        shot("options-menu")

    def title():
        first_row()
        kind = k.label("Container(%d).ListItem.DBType" % ROW)
        # the only Select of the walk. On an episode it would play, and on a film it does what Fen Light is set to:
        # only an address that names its title page is pressed
        if kind != "movie": raise Skip("the first card is %s, not a film: Select is not pressed" % (kind or "of no known kind"))
        where = k.label("Container(%d).ListItem.FileNameAndPath" % ROW)
        if "plugin.video.fenlight" not in where or "mode=extras_menu_choice" not in where:
            raise Skip("the first card does not open Fen Light's title page (%s): Select is not pressed" % (where[:80] or "no address"))
        if k.window() != HOME or not k.true("Control.HasFocus(%d)" % ROW): raise Skip("Home's first row lost the focus")
        k.safe(); k.rpc("Input.ExecuteAction", action="select"); k.expect(TITLE)
        shot("title"); k.press("right", 2); shot("title-buttons")
        for n in (1, 2, 3): k.press("down"); shot("title-down%d" % n)

    def settings():
        k.builtin("RunPlugin(%sopen_settings)" % FEN); k.expect(SETTINGS, limit=10)
        shot("settings"); k.press("down", 2); shot("settings-down")

    def dialog():
        k.builtin("RunPlugin(%strakt_manager_choice&tmdb_id=%d&imdb_id=None&tvdb_id=None&media_type=movie)" % (FEN, FILM))
        k.expect(CHOICE, limit=10); shot("dialog")

    def enter(query):
        k.builtin("ActivateWindow(videos,%s%s,return)" % (FEN, query)); k.expect(FOLDER)
        end = time.time() + 30
        while not int(k.label("Container.NumItems") or 0):
            if time.time() > end: raise Skip("the list stayed empty")
            time.sleep(0.5)

    def back():
        """the way Kodi can crash on Back, over and over: a folder of Fen Light, Home's rows told to load again while it is
        open (the same call Fen Light makes after a mark or a sync), and Back"""
        done, usual = 0, k.scripts()
        def settled():
            """Home with every row loaded: a list opened before that is another way to the same crash"""
            end, quiet = time.time() + 60, 0
            while quiet < 3:
                if time.time() > end: raise Skip("add-on scripts kept running on Home after round %d" % done)
                k.safe(); quiet = quiet + 1 if k.scripts() <= usual else 0; time.sleep(0.5)
        try:
            while done < k.rounds and time.time() < k.end - 60:      # the last minute is for a round that has begun
                enter("build_movie_list&action=tmdb_movies_popular"); k.idle()
                k.builtin("UpdateLibrary(video,special://skin/foo)"); time.sleep(0.5); k.idle()
                k.rpc("Input.ExecuteAction", action="back"); k.expect(HOME); done += 1; settled()
        except socket.timeout: raise Gone("KODI DOES NOT ANSWER in round %d: frozen, or very slow" % (done + 1))
        except (Gone, OSError) as e: raise Gone("KODI WENT AWAY in round %d (%s). See /userdata/system/kodi-crashes, then docs/troubleshooting.md" % (done + 1, e))
        finally: k.said.append("back: %d rounds without a crash" % done)

    def folder(name, query):
        def scene():
            enter(query); k.idle(settle=2); shot(name); k.press("down", 2); shot(name + "-down")
            k.idle(settle=3)        # the list's own script must be done before the folder is left
        return scene

    return {"tabs": tabs, "music": music, "row": row, "genres": genres, "options": options, "title": title, "settings": settings, "dialog": dialog,
            "seasons": folder("seasons", "build_season_list&tmdb_id=%d" % SHOW),
            "episodes": folder("episodes", "build_episode_list&tmdb_id=%d&season=1" % SHOW),
            "back": back, "films": folder("films", "build_movie_list&action=tmdb_movies_popular")}


DEFAULT = ["tabs", "row", "genres", "options", "title", "settings", "dialog"]       # the rest search the net or open an add-on folder
FOLDERS = {"seasons", "episodes", "films", "back"}
LOCK_FOR = 600      # seconds: longer than a walk can take with its way out


def lock(path):
    """False when another walk holds it. One that died leaves its file: that one is taken over when it is too old to be alive"""
    try:
        if time.time() - os.path.getmtime(path) < LOCK_FOR: return False
        os.remove(path)
    except OSError: pass
    try: os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except OSError: return False


def ready(k, d):
    """why the walk must not start, or None"""
    if k.rpc("JSONRPC.Ping") != "pong": return "Kodi does not answer"
    if k.playing(): return "something is playing"
    # whoever left Kodi on another screen has a place there, and leaving Kodi's own Settings writes its settings file
    if not k.true("Window.IsActive(home)") or k.true("System.HasModalDialog"):
        return "Kodi is not on Home, or a dialog is open (%s): nothing is closed for a walk" % (k.window() or "no window")
    if not d.get("now") and not k.true("System.IdleTime(120)", "System.ScreenSaverActive"):
        return "Kodi was used in the last two minutes (with --now it starts anyway: only when nobody is at it)"
    skin = k.rpc("Settings.GetSettingValue", setting="lookandfeel.skin").get("value")
    if skin != SKIN: return "the skin is %s, not Arctic Fuse 2: see docs/troubleshooting.md, Kodi opens in its stock look" % skin
    if not os.path.exists(d["kodi"] + "/userdata/last-good/guisettings.xml"): return "there is no settings copy yet: run the installer first"


def walk(d, k=None):
    k = k or Kodi(d["limit"]); out = {"shots": [], "skipped": {}, "stopped": None, "folder": d["kodi"] + "/temp/" + d["name"], "said": k.said}
    k.rounds = d.get("rounds") or k.rounds
    started = False; held = d["kodi"] + "/temp/walk.lock"
    def shot(name):
        path = "%s/%02d-%s.png" % (out["folder"], len(out["shots"]) + 1, name)
        k.safe(); k.builtin("TakeScreenshot(%s,sync)" % path)
        end = time.time() + 6
        while not os.path.exists(path) and time.time() < end: time.sleep(0.1)
        time.sleep(0.3)
        if not os.path.exists(path): raise Skip("no picture was written for " + name)
        out["shots"].append(os.path.basename(path))
    try:
        try: why = ready(k, d)
        except Stop as e: why = str(e)
        if why: raise Stop("not started: " + why)
        todo = scenes(k, shot); names = d.get("scenes") or DEFAULT
        unknown = [s for s in names if s not in todo]
        if unknown: raise Stop("not started: no scene named %s; there are %s" % (", ".join(unknown), ", ".join(todo)))
        if len(FOLDERS.intersection(names)) > 1: raise Stop("not started: one add-on folder a walk, of " + ", ".join(sorted(FOLDERS)))
        os.makedirs(d["kodi"] + "/temp", exist_ok=True)
        if not lock(held): raise Stop("not started: another walk is running on this Kodi (%s)" % held)
        os.makedirs(out["folder"], exist_ok=True); started = True
        if k.true("System.ScreenSaverActive"): k.rpc("Input.ExecuteAction", action="noop"); time.sleep(2)
        for name in names:
            try: k.home()
            except Skip as e: raise Stop("could not get back to Home: %s" % e)      # no scene starts from anywhere else
            try: todo[name]()
            except Skip as e: out["skipped"][name] = str(e)
    except Stop as e: out["stopped"] = str(e)
    except (OSError, ValueError, KeyError, AttributeError) as e: out["stopped"] = "lost Kodi: %r" % e
    finally:
        if started:         # a walk that never began presses nothing: someone may be watching
            try:
                k.end, k.leaving = time.time() + 90, True       # the way out has its own time, also after the limit
                k.home()
                # a window that was late may still come: after a walk that ended early it gets longer to show up
                # an add-on can start again after a stop, so a stop keeps the watch on for 30 s more
                watch, last = time.time() + (15 if out["stopped"] else 3), time.time() + 180
                while time.time() < min(last, max(watch, k.last_stop + 30)):
                    k.end = max(k.end, time.time() + 40)
                    time.sleep(1); k.safe()
                    if k.window() != HOME: k.home()
                k.focus(TABS)
            except Exception as e: out["stopped"] = (out["stopped"] + "; then " if out["stopped"] else "") + "at the end: %s" % e
            if k.stopped_playback and PLAYED not in (out["stopped"] or ""): out["stopped"] = (out["stopped"] + "; and " if out["stopped"] else "") + PLAYED
            try: os.remove(held)
            except OSError: pass
            if not out["shots"]:
                try: os.rmdir(out["folder"])        # nothing to fetch: nothing left behind
                except OSError: pass
    return out


if "DATA" in globals(): print(json.dumps(walk(DATA)))
