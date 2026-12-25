"""The page "Forest" in Kodi's Settings: every setting of the theme on one line, changed with left, right or OK. It writes forest.json
through forest_settings.py in the theme folder, as the command does, so the games menu, the phone's page and this one never disagree. What
Kodi can show at once it shows at once. The rest comes with Kodi's next start; the page says so and offers one restart when it is left,
never by itself and never while something plays."""
import json, os, subprocess, sys

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

HERE = os.path.dirname(os.path.abspath(__file__))
KODI = xbmcvfs.translatePath("special://home").rstrip("/\\")
# a mobile device, a Batocera box
THEME = next((t for t in (KODI + "/kodi-theme", os.path.dirname(KODI) + "/kodi-theme") if os.path.exists(t + "/forest_settings.py")), None)
DEVICE = "deck" if THEME and os.path.dirname(THEME) == KODI else "tv"
LATER = "After the next start"
BEGAN = "forest.settings.began"         # on Home: what the settings were when Kodi started, as far as this page can tell; gone with Kodi
LEFT, RIGHT, BACK, CLOSE = 1, 2, 92, 10


def ask(method, **params):
    """the result of one call of Kodi's own JSON-RPC, or None"""
    try: return json.loads(xbmc.executeJSONRPC(json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}))).get("result")
    except (ValueError, AttributeError): return None


def playing(): return xbmc.Player().isPlaying()
def log(text): xbmc.log("forest settings: %s" % text, xbmc.LOGWARNING)


class Page(xbmcgui.WindowXMLDialog):
    def begin(self, settings, accent, rows, start):
        self.settings, self.accent, self.rows, self.start = settings, accent, rows, start; self.touched, self.lines, self.home = set(), [], xbmcgui.Window(10000)
        try: self.began = json.loads(self.home.getProperty(BEGAN) or "{}")
        except ValueError: self.began = {}
        return self

    def get(self, name): return self.settings.get(name, THEME)

    def onInit(self):
        if not self.lines: self.fill(); self.setFocusId(self.number(0))

    def number(self, n): return (200 if self.lines[n].heading else 100) + n

    def fill(self):
        """all lines anew: which there are can change, the photos have three of their own"""
        before = len(self.lines); self.lines = self.rows.lines(self.settings, DEVICE, self.get, KODI)
        self.setProperty("accent", "FF" + self.accent.palette(self.get("accent"))["area"][1:])
        for n, line in enumerate(self.lines):
            value = self.get(line.name)
            if line.pick == "rows": value = self.ticked()
            note = "[COLOR B3F3F1EA]%s[/COLOR]     " % LATER if self.waits(line) else ""; word = line.word(value)
            for key, text in (("label", line.label), ("head", line.heading), ("color", "FF" + self.accent.palette(value)["area"][1:] if line.name == "accent" else ""),
                              ("value", note + word), ("focus", note + (word if line.pick else "\u2039  %s  \u203a" % word))): self.setProperty("%s.%d" % (key, n), text)
        for n in range(len(self.lines), before): self.setProperty("label.%d" % n, "")

    def waits(self, line):
        if line.pick == "rows": return any(self.start.rows(THEME).values())          # what counts is Home, not the setting
        return line.when == "start" and line.name in self.began and self.began[line.name] != self.get(line.name)

    def line(self, control): return self.lines[control % 100] if control >= 100 and control % 100 < len(self.lines) else None

    def onAction(self, action):
        what = action.getId()
        if what in (BACK, CLOSE): return self.close()
        line = self.line(self.getFocusId()) if what in (LEFT, RIGHT) else None
        if line and not line.pick: self.step(line, 1 if what == RIGHT else -1)

    def onClick(self, control):
        line = self.line(control)
        if not line: return
        if not line.pick: return self.step(line, 1, around=True)
        value = getattr(self, "pick_" + line.pick)(line)
        if value is not None: self.put(line, value)

    def step(self, line, way, around=False):
        now = self.get(line.name); value = line.next(now, way)
        if value is None and around: value = line.choices[0][0]
        if value is not None: self.put(line, value)

    def put(self, line, value):
        now = self.get(line.name)
        if value == now and line.pick != "rows": return self.fill()
        self.began.setdefault(line.name, now); self.home.setProperty(BEGAN, json.dumps(self.began))
        try: self.settings.put(line.name, value, THEME)
        except OSError as e: log(e); return xbmcgui.Dialog().ok("Not saved", str(e))
        self.touched.add(line.name)
        try: self.at_once(line.name, value)
        except Exception as e: log("%s: %r" % (line.name, e))
        self.fill()

    # ---- what shows at once

    def at_once(self, name, value):
        if name in ("clock", "temperature", "sounds"): self.settings.region_live(ask, THEME)
        elif name == "stop_prompt": self.controller_map(value)
        # on the TV the start scripts do it
        elif name == "trakt_notice" and DEVICE != "tv": xbmcaddon.Addon("plugin.video.themoviedb.helper").setSetting("startup_notifications", str(value).lower())
        elif name == "weekly_check" and DEVICE == "tv":
            subprocess.Popen(["bash", "-c",
                             "batocera-services enable health_weekly; batocera-services start health_weekly"
                             if value else "batocera-services stop health_weekly; batocera-services disable health_weekly"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def controller_map(self, on):
        """off: the prompt itself stops at once then (confirm_stop.py), so no file has to go. on: the map, where an install with "off" left it out"""
        ours, place = THEME + "/joystick.xml", KODI + "/userdata/keymaps/"
        def leads_here(name):
            try:
                with open(place + name, encoding="utf-8", errors="replace") as f: return "confirm_stop.py" in f.read()
            except OSError: return False
        if not on or not os.path.exists(ours) or leads_here("joystick.xml") or os.path.exists(place + "forest-joystick.xml"): return
        # one of your own stays, and wins
        to = place + ("forest-joystick.xml" if os.path.exists(place + "joystick.xml") else "joystick.xml"); os.makedirs(place, exist_ok=True)
        with open(ours, "rb") as f: data = f.read()
        with open(to + ".new", "wb") as f: f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(to + ".new", to); xbmc.executebuiltin("Action(reloadkeymaps)")

    # ---- what is picked from a list

    def pick_folder(self, line):
        now = self.get(line.name)
        if now:
            chosen = xbmcgui.Dialog().select(line.label, ["Choose a folder", "Off"])
            if chosen != 0: return "" if chosen == 1 else None
        found = xbmcgui.Dialog().browseSingle(0, line.label, "files", defaultt=now)
        return None if not found or found == now else self.settings.KNOWN[line.name][1](xbmcvfs.translatePath(found) if found.startswith("special:") else found)

    def ticked(self):
        """the rows Home has, under whatever name, and those that wait to come or go"""
        paths = [str(w.get("path", "")) for t in self.settings.home_menu(KODI) for w in (t.get("widgets") if isinstance(t.get("widgets"), list) else ()) if isinstance(w, dict)]
        late = self.start.rows(THEME)
        return [n for n, lists in self.settings.ROW_LISTS.items() if n not in late["remove"] and (n in late["add"] or any("action=" + l in p for l in lists for p in paths))]

    def pick_rows(self, line):
        names, was = self.settings.ROWS, self.ticked(); found = xbmcgui.Dialog().multiselect(line.label, list(names), preselect=[names.index(n) for n in was])
        if found is None: return None
        now = [names[i] for i in sorted(found)]; add, remove = [n for n in now if n not in was], [n for n in was if n not in now]
        if not add and not remove: return None
        try: self.start.leave(["rows"], THEME, add, remove)
        except OSError as e: log(e); xbmcgui.Dialog().ok("Not saved", str(e)); return None
        return True if len(now) == len(names) else now or False          # for the next install

    def pick_tabs(self, line):
        now = list(self.get(line.name)); usual = self.settings.OWN["tabs"][0]
        which = xbmcgui.Dialog().select(line.label, ["%s: %s" % p if p[0] != p[1] else p[0] for p in zip(usual, now)])
        if which < 0: return None
        labels = [xbmc.getLocalizedString(int(l[10:-1])) if l.startswith("$LOCALIZE[") and l[10:-1].isdigit() else l
                  for l in (str(t.get("label", "")) for t in self.settings.home_menu(KODI)) if l]
        chosen = xbmcgui.Dialog().select(usual[which], labels + ["None"], preselect=labels.index(now[which]) if now[which] in labels else -1)
        if chosen < 0: return None
        now[which] = labels[chosen] if chosen < len(labels) else self.settings.NONE; return now

    # ---- when it is left

    def finish(self):
        """what has to be ready before Kodi's next start, and the one question"""
        here = DEVICE != "tv"; due = self.start.waiting(THEME) if here else []          # what a film kept from being got ready the last time
        changed = [line for line in self.rows.lines(self.settings, DEVICE, self.get, KODI) if line.name in (*self.touched, *due) and line.when == "start"]
        if not changed: return
        import forest_restart
        names = [line.name for line in changed]          # also what is back as it was: it can have been got ready the other way before
        try: self.start.leave([n for n in names if n != "rows" and (here or n in self.start.MENUS)], THEME)          # on the TV the start scripts do all the rest, at every start
        except OSError as e: log(e)
        late = [line for line in changed if self.waits(line)]
        if playing(): return          # not beside a film: it waits for the next time
        if here: self.prepare(names)
        if not late or playing(): return
        way = forest_restart.way(os.getpid(), THEME); yes = "Restart Kodi" if way else "Close Kodi"
        if not xbmcgui.Dialog().yesno(LATER, ", ".join(line.label for line in late), nolabel="Later", yeslabel=yes) or playing(): return
        if way in (None, "self"): return xbmc.executebuiltin("Quit" if way is None else "RestartApp")
        python = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else "python3"           # sys.executable is Kodi in here
        try:
            subprocess.Popen([python, "-B", THEME + "/forest_restart.py", str(os.getpid()), way], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True, cwd="/")
        except OSError as e: log(e)
        xbmc.executebuiltin("Quit")

    def prepare(self, names):
        """on a device where nothing runs before Kodi starts: the same scripts, now, beside Kodi"""
        python = "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else "python3"; wait = xbmcgui.DialogProgressBG(); wait.create("Forest", "Getting ready")
        try:
            said = (subprocess.run([python, "-B", THEME + "/forest_start.py", KODI, THEME, "live"] + names, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100).stdout.decode("utf-8", "replace"))
        except (OSError, subprocess.SubprocessError) as e: said = "%r" % e
        finally: wait.close()
        done = False
        for words in (l.split() for l in said.splitlines() if l.startswith("live: ")):
            if words[1] == "string" and len(words) == 4: xbmc.executebuiltin("Skin.SetString(%s,%s)" % tuple(words[2:]))
            elif words[1] == "bool" and len(words) == 4: xbmc.executebuiltin("Skin.SetBool(%s,%s)" % tuple(words[2:]) if words[3] == "true" else "Skin.Reset(%s)" % words[2])
            elif words[1] == "textures": self.forget_pictures()
            done |= words[1] == "done"
        if not done: log(said[-1500:])

    def forget_pictures(self):
        """Kodi keeps a copy of every picture by its path: the theme's have changed"""
        def has(value): return {"field": "url", "operator": "contains", "value": value}
        helper = has("plugin.video.themoviedb.helper")
        for which in (has("kodi-theme"), {"and": [helper, has("/icons/trakt/")]}, {"and": [helper, has("helper/fanart.jpg")]}):
            for t in (ask("Textures.GetTextures", filter=which) or {}).get("textures", []): ask("Textures.RemoveTexture", textureid=t["textureid"])


def main():
    if not THEME: return xbmcgui.Dialog().ok("Forest", "The theme's folder was not found")
    if THEME not in sys.path: sys.path.insert(0, THEME)
    sys.dont_write_bytecode = True
    import accent, forest_settings, forest_start
    sys.path.insert(0, HERE); import rows
    page = Page("forest-page.xml", HERE, "Default", "1080i").begin(forest_settings, accent, rows, forest_start)
    page.doModal(); page.finish()


if __name__ == "__main__": main()
