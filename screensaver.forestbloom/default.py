"""Forest Bloom photo frame screensaver: your photos, the clock, the weather and a line of your own. The text moves now and then so that
nothing burns in. What it shows is chosen in forest.json (forest_settings.py in the theme folder): photos, photo_seconds, photo_captions,
night_hours, weather, line_file, line_title."""
import json
import os
import random
import re
import sys
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON_PATH = xbmcaddon.Addon().getAddonInfo("path")
THEME = "/userdata/system/kodi-theme"
WEATHER_FILE = "/userdata/screensaver/weather.txt"  # today's line and tomorrow's, if something on the box writes them; else Kodi's own
WEATHER_FOR = 3 * 3600    # seconds until such a file is too old
ACCENT_FILE = "/userdata/system/kodi-theme/accent-used.json"   # the theme's accent (night/accent.py), once it was another one than green
OVERLAY = 100        # overlay group id in the skin file
HOME_X, HOME_Y = 80, 760
DRIFT = 60           # px the overlay may wander from its home spot
DRIFT_EVERY = 300    # seconds; the move happens while the overlay is faded out
LOWER, UPPER = 1, 2  # the two picture controls: the upper one fades in and out over the lower one, which is always there
FADE = 3             # the skin's crossfade
WAYS = 4             # the ways a photo can settle into its place, in the skin file
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def settings():
    """what is chosen; without the theme's file, the defaults"""
    out = {"photos": "", "photo_seconds": 30, "photo_captions": True, "night_hours": "23-7", "weather": True, "line_file": "", "line_title": "", "day_first": False}
    try:
        if THEME not in sys.path:
            sys.path.append(THEME)
        import forest_settings
        out.update({name: forest_settings.get(name, THEME) for name in out if name != "day_first"})
        out["day_first"] = not forest_settings.month_first(xbmcvfs.translatePath("special://home").rstrip("/"), THEME)
    except Exception as e:  # never a black screen for a setting
        xbmc.log("forestbloom: settings not read: %s" % e, xbmc.LOGWARNING)
    out["photos"], out["line_file"] = (os.path.expanduser(out[n]) for n in ("photos", "line_file"))
    if out["photos"] and not out["photos"].endswith("/"):
        out["photos"] += "/"
    return out


def read_line(path):
    """(name, more about it) from a file that holds "Name|more about it"; ("", "") without one"""
    if not path:
        return "", ""
    try:
        f = xbmcvfs.File(path)
        text = f.read().strip()
        f.close()
    except Exception:  # not there yet: just leave the line empty
        return "", ""
    name, _, more = text.partition("|")
    return name.strip(), more.strip()


def own_line(title, name, more, colour):
    """the line under the weather, with its colours: the title in the accent, the rest cream and grey"""
    if not name:
        return ""
    return ("[COLOR %s]%s[/COLOR][COLOR FF9A9E9C]  \u00b7  [/COLOR]" % (colour, title) if title else "") + name + ("[COLOR FFC0C3C1]  \u00b7  %s[/COLOR]" % more if more else "")


def accent():
    """the colour of the words that stand out, AARRGGBB"""
    try:
        with open(ACCENT_FILE, encoding="utf-8") as f:
            found = json.load(f)[0]["saver"]
        if re.match("#[0-9A-F]{6}$", found):
            return "FF" + found[1:]
    except (OSError, ValueError, LookupError, TypeError):
        pass
    return "FF5FD39A"


def read_weather(now):
    """(today, tomorrow), the dots between the parts as grey as the skin's; ("", "") without a file, or with an old one"""
    try:
        if not 0 <= now - xbmcvfs.Stat(WEATHER_FILE).st_mtime() < WEATHER_FOR:
            return "", ""
        f = xbmcvfs.File(WEATHER_FILE)
        today, _, tomorrow = f.read().strip().partition("\n")
        f.close()
    except Exception:
        return "", ""
    return "[COLOR FF9A9E9C]  \u00b7  [/COLOR]".join(p.strip() for p in today.split("\u00b7") if p.strip()), tomorrow.strip()


def caption(filename, day_first=False):
    """what the name of a photo tells: "Prints_02 - Old Harbour.jpg" its title, "5-4-2026_IMG_1.jpg" its month (April where dates have
    the day first)"""
    name = filename.rsplit(".", 1)[0]
    title = re.search(r"_\d+ - (.+)$", name)
    if title:
        return title.group(1).strip()
    date = re.match(r"(\d{1,2})-(\d{1,2})-(\d{4})(?:_|$)", name)
    month = int(date.group(2 if day_first else 1)) if date else 0
    return "%s %s" % (MONTHS[month - 1], date.group(3)) if 1 <= month <= 12 else ""


def is_night(hour, hours="23-7"):
    """is it between the two hours, past midnight or not?"""
    if hours == "off":
        return False
    first, last = map(int, hours.split("-"))
    return first <= hour < last if first < last else hour >= first or hour < last


def photos(folder):
    return [f for f in xbmcvfs.listdir(folder)[1] if f.lower().endswith((".jpg", ".jpeg", ".png"))] if folder else []


class Order:
    """every photo once in a random order, then again in another; never the same twice in a row. look() gives their names and is
    asked at each round: the daily sync brings new ones and takes old ones away"""
    def __init__(self, look):
        self.look, self.left, self.last = look, [], None

    def next(self):
        if not self.left:
            names = self.look()
            if not names:
                return None
            self.left = random.sample(names, len(names))
            if len(self.left) > 1 and self.left[-1] == self.last:
                self.left.reverse()
        self.last = self.left.pop()
        return self.last


class Monitor(xbmc.Monitor):
    def __init__(self):
        super().__init__()
        self.done = False
        self.frame = None

    def onScreensaverDeactivated(self):
        self.done = True
        if self.frame:
            self.frame.close()  # at once: the loop in main() only looks once a second


class Frame(xbmcgui.WindowXMLDialog):
    upper = False       # is the upper picture the one that is seen?
    way = 0
    name = ""           # the photo that is seen
    order = None
    chosen = {}         # settings()

    def onInit(self):
        self.setProperty("line", own_line(self.chosen["line_title"], *read_line(self.chosen["line_file"]), accent()))
        if not self.chosen["weather"]:
            self.setProperty("no_weather", "1")
        if self.chosen["day_first"]:
            self.setProperty("day_first", "1")
        self.weather()
        self.order = Order(lambda: photos(self.chosen["photos"]))
        self.photo(first=True)

    def weather(self):
        today, tomorrow = read_weather(time.time()) if self.chosen["weather"] else ("", "")
        self.setProperty("weather", today)
        self.setProperty("tomorrow", tomorrow)

    def night(self):
        if is_night(time.localtime().tm_hour, self.chosen["night_hours"]):
            self.setProperty("night", "1")
        else:
            self.clearProperty("night")

    def photo(self, first=False):
        """the next photo into the picture that is not seen now, set off on its way, then shown"""
        for _ in range(5):          # one may be gone since the list was read
            name = self.order.next()
            if not name:
                return
            if xbmcvfs.exists(self.chosen["photos"] + name):
                break
        else:
            return
        upper = not first and not self.upper
        side = "upper" if upper else "lower"
        self.clearProperty("run_" + side)           # its way begins anew: nobody sees it now
        self.clearProperty("caption_on")
        try:
            self.getControl(UPPER if upper else LOWER).setImage(self.chosen["photos"] + name, False)
        except RuntimeError:
            return
        self.way = self.way % WAYS + 1
        self.setProperty("way_" + side, str(self.way))
        self.setProperty("run_" + side, "1")
        if upper:
            self.setProperty("upper", "1")
        else:
            self.clearProperty("upper")
        self.upper, self.name = upper, name

    def tell(self):
        """the caption, once the photo is there"""
        text = caption(self.name, self.chosen["day_first"]) if self.chosen["photo_captions"] else ""
        if text:
            self.setProperty("caption", text)
            self.setProperty("caption_on", "1")

    def drift(self, monitor):
        self.setProperty("moving", "1")  # skin fades the overlay out
        if monitor.waitForAbort(1.5):
            return
        try:
            self.getControl(OVERLAY).setPosition(HOME_X + random.randint(-DRIFT, DRIFT), HOME_Y + random.randint(-DRIFT, DRIFT // 2))
        except RuntimeError:
            pass
        self.clearProperty("moving")  # and back in at the new spot


def main():
    monitor = Monitor()
    frame = Frame("screensaver-forestbloom.xml", ADDON_PATH, "default", "1080i")
    monitor.frame = frame
    frame.chosen = settings()
    photo_for = frame.chosen["photo_seconds"]
    frame.night()       # before it is seen: no bright photo that then goes dark
    frame.show()
    ticks = 0
    try:
        while not monitor.done and not monitor.abortRequested():
            if monitor.waitForAbort(1):
                break
            ticks += 1
            if ticks % photo_for == 0:
                frame.photo()
            elif ticks % photo_for == FADE:
                frame.tell()
            if ticks % 60 == 0:
                frame.night()
                frame.weather()
            if ticks > 10 and ticks % DRIFT_EVERY == 10:
                frame.drift(monitor)
    finally:  # whatever happens, never leave the window open behind a finished script
        monitor.frame = None
        frame.close()
        del frame


if __name__ == "__main__":
    main()
