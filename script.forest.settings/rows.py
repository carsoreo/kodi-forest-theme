"""The lines of the settings page: which there are on this device, what they say and what comes after a press. No Kodi in here.
Order and words are the same in batocera-forest's quick panel and on batocera-phone-remote's page. What a setting means, and what it can be,
is in forest_settings.py in the theme folder; here is only how it is shown."""
import os

GAMES_THERE = "/userdata/system/steam-games/scene.py"          # batocera-forest, whose letters these are
ON_OFF = ((True, "On"), (False, "Off"))
AUTO = ("auto", "Auto")
# as each language calls itself: somebody who looks for theirs may not know the English name
LANGUAGES = (("cs", "Čeština"), ("da", "Dansk"), ("de", "Deutsch"), ("en", "English"), ("es", "Español"), ("fr", "Français"), ("it", "Italiano"),
             ("hu", "Magyar"), ("nl", "Nederlands"),
             ("no", "Norsk"), ("pl", "Polski"), ("pt", "Português"), ("ro", "Română"), ("fi", "Suomi"), ("sv", "Svenska"), ("tr", "Türkçe"))
TIMES = (10, 15, 20, 30, 45, 60, 120, 300)
HOURS = ("21-7", "22-6", "22-7", "23-6", "23-7", "0-7")


def capital(*words): return tuple((w, w[:1].upper() + w[1:]) for w in words)
def seconds(n): return "%d min" % (n // 60) if n >= 60 and n % 60 == 0 else "%d s" % n
def clock(hours): return "Off" if hours == "off" else "%d:00 to %d:00" % tuple(map(int, hours.split("-")))


NOW, START = "now", "start"          # when it shows
# setting: (what it is called, its choices or how it is picked, when it shows)
LINES = (
    ("Look", (
        ("accent", "Color", capital("forest", "teal", "blue", "violet", "rose", "red", "amber", "slate"), START),
        ("text", "Text size", capital("normal", "large"), START),
        ("motion", "Motion", capital("full", "less"), START),
        ("letters", "Letters", capital("random", "neon", "hop", "reels", "snake", "fill"), NOW),
        ("season_letters", "Seasonal letters", ON_OFF, NOW))),
    ("Sound", (
        ("sounds", "Sounds", capital("off", "mist", "wood", "dew", "felt", "reed", "chip"), NOW),)),
    ("Time and place", (
        ("clock", "Clock", (AUTO, ("12", "12 hours"), ("24", "24 hours")), NOW),
        ("date", "Date", (AUTO, ("month first", "Month first"), ("day first", "Day first")), START),
        ("temperature", "Temperature", (AUTO, ("F", "°F"), ("C", "°C")), NOW),
        ("language", "Language", (AUTO,) + LANGUAGES, NOW))),
    ("Kodi", (
        ("volume", "Volume", (("keep", "As it is"),) + tuple((n, str(n)) for n in range(0, 101, 5)), START),
        ("games_button", "Games button", ON_OFF, START),
        ("stop_prompt", "Stop prompt", ON_OFF, NOW),
        ("english", "English", (("american", "American"), AUTO), START),
        ("suggestions", "Search suggestions", ON_OFF, START),
        ("tabs", "Tab names", "tabs", START),
        ("rows", "Home rows", "rows", START),
        ("genre_folders", "Genre folders", ON_OFF, START),
        ("episode_notice", "New episodes notice", ON_OFF, NOW),
        ("trakt_notice", "Trakt notice", ON_OFF, NOW),
        ("weekly_check", "Weekly check", ON_OFF, NOW),
        ("photos", "Screensaver photos", "folder", NOW),
        ("photo_seconds", "Time per photo", tuple((n, seconds(n)) for n in TIMES), NOW),
        ("photo_captions", "Photo captions", ON_OFF, NOW),
        ("night_hours", "Darker photos", (("off", "Off"),) + tuple((h, clock(h)) for h in HOURS), NOW),
        ("weather", "Screensaver weather", ON_OFF, NOW))),
)
NEEDS_PHOTOS = ("photo_seconds", "photo_captions", "night_hours")
SHOWN = {"photo_seconds": seconds, "night_hours": clock}          # a value that is none of the choices


class Line:
    def __init__(self, name, label, choices, when, heading):
        self.name, self.label, self.when, self.heading = name, label, when, heading
        self.pick = choices if isinstance(choices, str) else None
        self.choices = () if self.pick else choices

    def word(self, value):
        """how a value is written at the right"""
        if self.pick == "folder": return os.path.basename(value.rstrip("/")) or "Off"
        if self.pick == "rows": return {True: "On", False: "Off"}[value] if isinstance(value, bool) else "%d of 10" % len(value)
        if self.pick == "tabs": return ", ".join(value)
        return next((w for v, w in self.choices if v == value and type(v) is type(value)), None) or SHOWN.get(self.name, str)(value)

    def next(self, value, step):
        """the value one press further, or None at an end of a scale. A value of one's own, a color such as #2A5FB0, has its place before the first"""
        values = [v for v, _ in self.choices]
        if not values: return None
        if value not in values:
            if all(isinstance(v, int) and not isinstance(v, bool) for v in [value] + values[-2:]):          # a number between two of ours
                beside = [v for v in values if isinstance(v, int) and (v > value if step > 0 else v < value)]; return (beside[0] if step > 0 else beside[-1]) if beside else None
            return values[0 if step > 0 else -1]
        if values[0] == "keep" and value == "keep": return 50 if step > 0 else None          # from the box's own volume to one of Kodi's: neither silence nor all there is
        at = values.index(value) + step
        # from the loudest to the quietest in one press is no step
        if isinstance(values[-1], int) and not isinstance(values[-1], bool) and not 0 <= at < len(values): return None
        return values[at % len(values)]


def has_lists(kodi):
    """does the Fen Light that is installed have the lists behind the Home rows? The installer asks the same (install.py, tests)"""
    try:
        with open(kodi + "/addons/plugin.video.fenlight/resources/lib/caches/navigator_cache.py", encoding="utf-8", errors="replace") as f: return "tmdb_movies_on_this_day" in f.read()
    except OSError: return False


def useful(settings, device, name, kodi):
    """does the line do anything here? Kodi's American spelling only where nothing but the words changes, and not on a device where nothing runs before
    Kodi: it would load its language and its skin anew while it is open. Suggestions only with the add-on that asks for them, Home rows only with a Fen Light that has their lists"""
    if name == "rows": return has_lists(kodi)
    if name == "suggestions": return os.path.exists(kodi + "/addons/plugin.program.autocompletion/addon.xml")
    if name != "english": return True
    try:
        with open(kodi + "/userdata/guisettings.xml", encoding="utf-8", errors="replace") as f: return device == "tv" and settings.american(kodi, f.read())
    except OSError: return False


def lines(settings, device, get, kodi, root=""):
    """the lines of this device. settings: the module forest_settings; get: what a setting is now; kodi: its folder"""
    out = []
    for heading, group in LINES:
        first = heading
        for name, label, choices, when in group:
            where = settings.KNOWN[name][2]
            if where not in ("both", device) or name in settings.GAMES and not os.path.exists(root + GAMES_THERE) or name in NEEDS_PHOTOS and not get("photos") or not useful(settings, device, name, kodi):
                continue
            out.append(Line(name, label, choices, when, first)); first = ""
    return out
