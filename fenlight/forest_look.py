# -*- coding: utf-8 -*-
"""Forest look (kodi-forest-theme, MIT; not by the authors of Fen Light): hands the title page and the next-episode card what they show
in values of their own. base_window.py asks dress() for the window's class, by the one line that fenlight/look.py puts in. Whatever goes
wrong in here is passed over: the window then opens without that value."""
import re

ICONS = {"movies_play": "play", "tvshow_browse": "list", "show_trailers": "videoplay", "show_images": "images", "show_extrainfo": "circle-info", "show_genres": "masks-theater",
         "show_director": "video-addons", "show_options": "sliders", "show_recommended": "thumbs-up", "show_more_like_this": "clone", "show_trakt_manager": "list-check",
         "show_personallists_manager": "list-ul", "show_tmdb_manager": "list-ol", "show_favorites_manager": "heart", "playback_choice": "gear", "show_plot": "infobubble",
         "show_keywords": "tags", "show_in_trakt_lists": "layer-group", "close_all": "xmark", "play_nextep": "forward-step", "play_random_episode": "shuffle"}
DOT = "  \u00b7  "


def episodes(text): return re.sub(r"\bS(\d+)E(\d+)\b", lambda m: "S%d E%d" % (int(m[1]), int(m[2])), text)
def parts(text): return [p.strip() for p in re.sub(r"\[/?B\]", "", text).split("\u2022") if p.strip()]


def names(found, room=34):
    """whole names only, then how many more there are"""
    found = ["United States" if n == "United States of America" else n for n in dict.fromkeys([found] if isinstance(found, str) else found or []) if n]
    text = ""
    for shown in range(len(found), 0, -1):
        text = " / ".join(found[:shown]) + (" +%d" % (len(found) - shown) if shown < len(found) else "")
        if len(text) <= room: break
    return text


def progress(line):
    """{name: value} from the line under the title: "35% Watched", when it would end, or a show's episodes"""
    said = parts(line); found = re.match(r"(\d+)%", said[0]) if said else None
    if not found: return {"next": DOT.join(episodes(p) for p in said), "percent": "", "bar": "", "progress": "", "ends": ""}
    done = min(int(found[1]), 100); clock = re.search(r"\d+:\d\d.*$", said[1]) if len(said) > 1 else None
    clock = re.sub(r"^0(?=\d:\d\d [AP])", "", clock[0]) if clock else ""
    return {"next": "", "percent": str(done), "bar": str(int(round(done / 5.0)) * 5), "progress": "Watched" if done == 100 else "%d%% watched" % done if done else "Not started",
            "ends": ("Rewatch ends " if done == 100 else "Ends ") + clock if clock else ""}


def details(page):
    get = page.meta_get; film = page.media_type == "movie"; more = get("extra_info") or {}; creator = more.get("created_by") or ""
    rows = (("Director", names(get("director")), "video-addons"), ("Creator", "" if film or creator == "N/A" else names(creator.split(", ")), "user-pen"),
            ("Writer", names(get("writer")), "write"), ("Studio" if film else "Network", names(get("studio")), "building"), ("Genre", names(get("genre")), "genre"),
            ("Country", names(get("country")), "earth-americas"), ("Status", "" if film else page.status_infoline_value or "", "signal"))
    return [r for r in rows if r[1]][:6]


def rating(page):
    found = page.meta_get("rating"); return {"rating": ("%.4f" % float(found))[:-3] if found else ""}      # cut to one digit, as on Home


def facts(page):
    credits = (page.stinger_dialog or "").replace(" Credits Stinger", " credits")
    found = [str(f) for f in (page.year if page.year != "None" else "", page.mpaa, page.get_duration(), credits) if f]
    return {"fact%d" % n: v for n, v in enumerate(found, 1)}


def people(page): return {"detail%d.%s" % (n, k): v for n, row in enumerate(details(page), 1) for k, v in zip(("label", "value", "icon"), row)}


# everything on the title page that does not change while it is open. Each by itself: one odd value takes only its own line away
TITLE = (lambda page: {"plot": page.meta_get("tvshow_plot") or page.meta_get("plot") or ""},
         lambda page: {"button%d" % n: ICONS.get(what, "circle-dot") for n, what in page.button_action_dict.items()}, rating, facts, people)


def put(page, found):
    for name, value in found.items(): page.setProperty("forest." + name, value)


def for_title(window):
    class Forest(window):
        def set_properties(self):
            window.set_properties(self)
            for part in TITLE:
                try: put(self, part(self))
                except Exception: pass

        def set_label(self, number, text):
            window.set_label(self, number, text)
            if number != 3001: return
            try: put(self, progress(text))
            except Exception: pass
    return Forest


def for_card(window):
    class Forest(window):
        def set_properties(self):
            window.set_properties(self)
            try: self.setProperty("episode_label", "%s  \u00b7  S%d E%d  \u00b7  %s" % (self.meta["title"], self.meta["season"], self.meta["episode"], self.meta["ep_name"]))
            except Exception: pass
    return Forest


MAKE, MADE = {"Extras": for_title, "NextEpisode": for_card}, {}


def dress(window):
    try:
        name = window.__name__
        if name not in MAKE: return window
        if window not in MADE: MADE[window] = MAKE[name](window)
        return MADE[window]
    except Exception: return window
