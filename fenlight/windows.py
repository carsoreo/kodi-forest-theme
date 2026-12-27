"""Fen Light's title page and next-episode card, written anew for the Forest look. Nothing of Fen Light's own window files is in here:
only the numbers and names its program asks a window for (which control it fills, which property it sets, which button does what).
look.py writes what page() and card() return into the installed add-on. A window that is made here is made in the theme's greens;
look.py puts the chosen accent in."""
from xml.sax.saxutils import escape

MARK = "forest-fenlight v1"
GROUND, PANEL, CARD, BAR, BUTTON = "FF0F1110", "FF232625", "F2171918", "FF4A4D4B", "FF313533"
TEXT, BRIGHT, SOFT, QUIET, LABEL = "FFF3F1EA", "E7EDEDED", "CCEDEDED", "FF9A9E9C", "FFC0C3C1"
AREA, RING, STATUS = "FF187542", "FF2FA866", "FF5FD39A"          # the greens accent.py knows
ART = "forest_look/"                                             # our own pictures, in the add-on's media folder
ICONS = "special://skin/extras/icons/"                           # Arctic Fuse 2's
OUT = {"tween": "cubic", "easing": "out"}


def tag(name, value, **attrs):
    head = name + "".join(' %s="%s"' % (k, escape(str(v), {'"': "&quot;"})) for k, v in attrs.items())
    return "<%s/>" % head if value is None else "<%s>%s</%s>" % (head, escape(str(value)), name)


def control(kind, *inside, id=None, **tags):
    """<control type="kind">: tags as name=value, or name=(value, attributes); inside: finished pieces"""
    head = '<control type="%s"%s>' % (kind, "" if id is None else ' id="%s"' % id)
    own = "".join(tag(k, v[0], **v[1]) if isinstance(v, tuple) else tag(k, v) for k, v in tags.items())
    return head + own + "".join(inside) + "</control>\n"


def window(first, *inside):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s: made by kodi-forest-theme (fenlight/windows.py), not by the authors of Fen Light -->\n<window>\n%s<controls>\n%s</controls>\n</window>\n'
            % (MARK, first, "".join(inside)))


def when(*conditions): return "".join(tag("visible", c) for c in conditions)
def prop(name): return "Window.Property(%s)" % name
def info(name, before="", after=""): return "$INFO[%s%s]" % (name, ",%s,%s" % (before, after) if before or after else "")
def there(name): return "!String.IsEmpty(%s)" % name
def focus(*ids): return " | ".join("Control.HasFocus(%s)" % i for i in ids)
def one_of(*ids): return "[%s]" % focus(*ids)
def box(left, top, width, height): return {"left": left, "top": top, "width": width, "height": height}
def move(end, condition, time=0, **more): return tag("animation", "Conditional", effect="slide", end=end, time=time, condition=condition, **more)


def picture(file, colour=None, border=None, **tags):
    look = {k: v for k, v in (("colordiffuse", colour), ("border", border)) if v is not None}
    return control("image", tags.pop("also", ""), texture=(file, look), **tags)


def words(text, font, colour, **tags):
    tags.setdefault("aligny", "center")
    return control("label", tags.pop("also", ""), font=font, textcolor=colour, label=text, **tags)


# ---- the title page

BUTTONS = tuple(range(10, 18)); PLOT, STRIP = 50, 9000
TOP = one_of(*BUTTONS, PLOT)                                     # the upper half has the focus, none of the rows
LINE, LONGEST = 39, 4                                            # the plot: how high a line is, and how many are shown
ROWS_AT, ROWS_UP = 985, 305                                      # where the rows start: peeking in at the foot, and with the focus
COUNT = {1: 3992, 2: 3993, 3: 3994}                              # unseen boxes that are so many lines high
PLOT_ON = "String.IsEqual(%s,true) + %s" % (prop("plot_enabled"), there(prop("forest.plot")))


def plot_is(lines):
    """the condition for a plot of so many lines (LONGEST: that many or more). A box that the text runs out of has a next page"""
    if not lines: return "![%s]" % PLOT_ON
    said = [PLOT_ON]
    if lines > 1: said.append("Container(%d).HasNext" % COUNT[lines - 1])
    if lines < LONGEST: said.append("!Container(%d).HasNext" % COUNT[lines])
    return " + ".join(said)


def closer():
    """what stands under the plot moves up by the lines that it does not take"""
    return "".join(move("0,%d" % -(LINE * (LONGEST - n)), plot_is(n)) for n in range(LONGEST))


def facts():
    out = []
    for n in range(1, 6):
        name = prop("forest.fact%d" % n)
        if n > 1: out.append(picture(ART + "dot.png", AREA, top=21, width=7, height=7, also=when(there(name))))
        out.append(words(info(name), "font13", BRIGHT, left=0, top=0, width="auto", height=48, also=when(there(name))))
    return control("grouplist", *out, **box(80, 248, 1120, 48), orientation="horizontal", itemgap=16, usecontrolcoords="true")


def plot():
    text = info(prop("forest.plot")); font = "font_main_plot"; on = "String.IsEqual(%s,true)" % prop("plot_enabled")
    unseen = [control("textbox", id=i, **box(80, 312, 1120, LINE * n + 19), font=font, textcolor="00EDEDED", label=text, autoscroll="false") for n, i in COUNT.items()]
    high = {n: 28 + LINE * n for n in range(1, LONGEST + 1)}
    # the button lies over the text and is as high as it; what shows the focus is the pill behind the text
    size = "".join(tag("animation", "Conditional", effect="zoom", end="100,%.3f" % (100 * high[n] / high[LONGEST]), center="640,300", time=0,
                       condition=plot_is(n)) for n in range(1, LONGEST))
    button = control("button", size, "<texturefocus/><texturenofocus/>", when(on), id=PLOT, **box(48, 300, 1184, high[LONGEST]), onup=PLOT, ondown=STRIP)
    behind = [picture(ART + "panel.png", AREA, 30, **box(48, 300, 1184, high[n]), also=when(focus(PLOT), plot_is(n))) for n in high]
    shown = []
    for i, colour, who in ((3990, SOFT, "!" + focus(PLOT)), (3991, TEXT, focus(PLOT))):
        shown.append(control("textbox", when(on, who), id=i, **box(80, 312, 1120, LINE * LONGEST + 4), font=font, textcolor=colour, label=text, autoscroll="false"))
        # cut: the last line fades at its end into what lies behind it, the page or the button's panel
        shown.append(picture(ART + "fade.png", AREA if colour == TEXT else GROUND, **box(840, 312 + LINE * (LONGEST - 1), 364, LINE + 4), also=when(on, who, "Container(%d).HasNext" % i)))
    return "".join(unseen + [button] + behind + shown)


def numbers():
    """rating, other ratings when they are switched on, and how far it is watched"""
    line = {"left": 0, "top": 0, "width": "auto", "height": 40}
    rating, percent, news = prop("forest.rating"), prop("forest.percent"), prop("forest.next")
    out = [picture("flags/monochrome/ratings/tmdb.png", BRIGHT, left=10, top=4, width=32, height=32, aspectratio="keep", also=when(there(rating))),
           words(info(rating), "font13", SOFT, also=when(there(rating)), **line)]
    for n, name in ((4, "imdb"), (1, "metascore"), (2, "tomatometer"), (3, "tomatousermeter")):      # filled by number: picture 410n, words 400n
        on = when("String.IsEqual(%s,true)" % prop(name + "_rating"))
        out.append(control("image", on, id=4100 + n, left=10, top=4, width=32, height=32, aspectratio="keep"))
        out.append(control("label", on, id=4000 + n, font="font13", textcolor=SOFT, aligny="center", **line))
    begun = "Integer.IsGreater(%s,0) + !Integer.IsEqual(%s,100)" % (percent, percent)
    out += [control("image", when(there(rating)), width=16, height=40),
            picture("%THEME%/info/bar_" + info(prop("forest.bar")) + ".png", top=14, width=240, height=12, also=when(begun)),
            picture(ICONS + "clock.png", SOFT, width=40, height=40, aspectratio="keep", also=when(there(percent), "![%s]" % begun)),
            words(info(prop("forest.progress")) + info(prop("forest.ends"), "  ·  "), "font13", SOFT, also=when(there(percent)), **line),
            picture(ICONS + "calendar.png", SOFT, width=40, height=40, aspectratio="keep", also=when(there(news))),
            words(info(news), "font13", SOFT, also=when(there(news)), **line)]
    return control("grouplist", *out, **box(70, 484, 1130, 40), orientation="horizontal", itemgap=12, usecontrolcoords="true")


def buttons():
    """a row of icons; the one with the focus opens and shows its name. One that is closed is 96 wide, so each circle has a fixed place"""
    out, circles = [], []
    grow = ('<animation type="Visible"><effect type="zoom" start="45,100" end="100,100" center="-96,40" time="140" tween="cubic" easing="out"/>'
            '<effect type="fade" start="30" end="100" time="100"/></animation>')
    for at, n in enumerate(BUTTONS):
        name, icon = info(prop("button%d.label" % n)), ICONS + info(prop("forest.button%d" % n)) + ".png"
        out.append(control("button", tag("animation", "Conditional", effect="zoom", start=100, end="230,100", center="0,40", time=0, condition=focus(n)),
                           "<label></label><texturefocus/><texturenofocus/>", id=n, width=96, height=80, onup=PLOT, ondown=2050))
        out.append(control("button", when(focus(n)), grow, "<texturefocus/>", id=9000 + n, left=-96, width=("auto", {"min": 190, "max": 480}), height=80, enable="false",
                           label="[B]%s[/B]" % name, font="font12", disabledcolor=TEXT, align="center", aligny="center", textoffsetx=78,
                           texturenofocus=(ART + "pill.png", {"colordiffuse": AREA, "border": 39})))
        out.append(control("group", when("!" + focus(n)), picture(icon, BRIGHT, **box(11, 11, 58, 58), aspectratio="keep"), id=9100 + n, left=-96, width=96, height=80))
        here = box(95 + 96 * at, 563, 50, 50)
        circles += [picture(ART + "dot.png", "FFEDEDED", also=when(focus(n)), **here), picture(icon, GROUND, aspectratio="keep", also=when(focus(n)), **here)]
    return control("grouplist", *out, id=STRIP, **box(80, 548, 1160, 80), orientation="horizontal", itemgap=0, usecontrolcoords="true",
                   onleft=STRIP, onright=STRIP, onup=PLOT, ondown=2050) + "".join(circles)


def details():
    """who made it, where it comes from: two columns, filled one after the other"""
    out = []
    for n in range(6):
        name = lambda what: prop("forest.detail%d.%s" % (n + 1, what))
        out.append(control("group", when(there(name("value"))), tag("animation", "Visible", effect="fade", start=0, end=100, time=150, **OUT),
                           picture(ART + "dot.png", "1FEDEDED", top=4, width=52, height=52),
                           picture(ICONS + info(name("icon")) + ".png", "B3EDEDED", top=4, width=52, height=52, aspectratio="keep"),
                           words(info(name("label")), "font10", LABEL, **box(72, 0, 480, 26)),
                           words(info(name("value")), "font12", "FFEDEDED", **box(72, 27, 480, 34)), **box(80 + 580 * (n % 2), 664 + 80 * (n // 2), 560, 60)))
    return "".join(out)


POSTER, STILL = (212, 318, "poster"), (370, 208, "still")
KNOWN = "$INFO[Container(%d).ListItem.Property(%s)%s]"


def tile(size, focused):
    wide, high, mask = size
    image = control("image", left=8, top=8, width=wide, height=high, aspectratio=("scale", {"scalediffuse": "false"}),
                    texture=("$INFO[ListItem.Property(thumbnail)]", {"diffuse": ART + mask + ".png"}))
    return image + (picture(ART + "ring.png", RING, 28, left=5, top=5, width=wide + 6, height=high + 6, also=when(focused)) if focused else "")


def card_tile(width, height, inside, focused):
    if not focused: return picture(ART + "panel.png", PANEL, 30, width=width, height=height) + inside
    return "".join(picture(ART + "panel.png", c, 30, width=width, height=height, also=when(w)) for c, w in ((AREA, focused), (PANEL, "![%s]" % focused))) + inside


def row(number, title, layout, width, height, down, extra=("", 0), named=None):
    """one row: its name, with what the tile in focus is, and the tiles. The number of a list is the add-on's"""
    listed, bar = number, number + 2000; mine = focus(listed, bar)
    left = extra[1]; count = 1160 if not left else 700
    name = "[B]%s[/B]" % title
    heads = (words(name + "  [COLOR %s]$INFO[Container(%d).NumItems][/COLOR]" % (QUIET, listed), "font14", TEXT, width=1160, height=40,
             also=when("!" + focus(listed)) if named else ""),
             words(name + named, "font14", TEXT, width=1160, height=40, also=when(focus(listed))) if named else "")
    items = '<itemlayout width="%d" height="%d">%s</itemlayout><focusedlayout width="%d" height="%d">%s</focusedlayout>\n' % (
        width, height, layout(None), width, height, layout(mine))
    tiles = control("list", tag("scrolltime", 150, **OUT), items, id=listed, left=left - 8 if layout in PICTURED else left, top=60 if layout in PICTURED else 68,
                    width=(5 if not left else 3) * 238, height=height, onup=UP[number], ondown=bar, orientation="horizontal", pagecontrol=bar)
    scroll = control("scrollbar", *("<%s colordiffuse=\"%s\">%swhite.png</%s>" % (t, c, ART, t) for t, c in (
        ("texturesliderbackground", PANEL), ("texturesliderbar", BAR), ("texturesliderbarfocus", AREA))),
        when("String.IsEqual(%s,true) + [%s]" % (prop("enable_scrollbars"), mine)),
        id=bar, left=left, top=68 + height + 4, width=count, height=12, onup=listed, ondown=down, showonepage="false", orientation="horizontal")
    return control("group", when("Integer.IsGreater(Container(%d).NumItems,0)" % listed), control("group", *heads, extra[0], tiles, scroll, left=8), height=1080 - ROWS_UP)


def posters(focused): return tile(POSTER, focused)
def stills(focused): return tile(STILL, focused)


def people(focused):
    name = words("$INFO[ListItem.Property(name)]", "font12", LABEL, **box(8, 334, 212, 32), scroll="true" if focused else "false")
    return tile(POSTER, focused) + name


def texts(focused):
    return card_tile(569, 296, control("textbox", **box(31, 24, 507, 238), font="font12", textcolor=TEXT, label="$INFO[ListItem.Property(text)]", autoscroll="false"), focused)


def guide(focused):
    lines = [control("textbox", **box(6, top, 200, high), font="font12", align="center", aligny="center", textcolor=TEXT,
             label="$INFO[ListItem.Property(%s)]" % what, autoscroll="false")
             for top, high, what in ((12, 66, "name"), (158, 38, "ranking"))]
    return card_tile(212, 208, control("image", **box(62, 76, 88, 88), aspectratio="keep", texture="$INFO[ListItem.Property(thumbnail)]") + "".join(lines), focused)


LIKED = "ListItem.Property(liked_status)"


def lists(focused):
    liked = picture(ICONS + "heart.png", TEXT, **box(505, 20, 36, 36), aspectratio="keep", also=when("String.IsEqual(%s,true)" % LIKED))
    return card_tile(569, 262, control("textbox", **box(31, 24, 470, 214), font="font12", textcolor=TEXT, label="$INFO[ListItem.Property(name)]",
                                       autoscroll="false") + liked, focused)


PICTURED = (posters, stills, people)
# number of the list, what Fen Light calls it, how it looks, width and height of a tile's place
LISTS = ((2050, "Cast", people, 238, 372), (2051, "Recommended", posters, 238, 334), (2052, "More Like This", posters, 238, 334), (2053, "AI Similar", posters, 238, 334),
         (2054, "Reviews", texts, 595, 296), (2055, "Comments", texts, 595, 296), (2056, "Trivia", texts, 595, 296), (2057, "Blunders", texts, 595, 296),
         (2058, "Parental Guide", guide, 238, 208), (2059, "In Trakt Lists", lists, 595, 262), (2060, "Videos", stills, 396, 224),
         (2061, "More from Year", posters, 238, 334), (2062, "More from Genres", posters, 238, 334), (2063, "More from Networks", posters, 238, 334),
         (2064, info(prop("more_from_collection.name")), posters, 238, 334))
UP = {n: LISTS[at - 1][0] if at else STRIP for at, (n, *_) in enumerate(LISTS)}      # an empty row is passed over: Kodi goes on in the same direction


def rows():
    out = []; pitch = 446
    for at, (number, title, layout, width, height) in enumerate(LISTS):
        down = LISTS[at + 1][0] if at + 1 < len(LISTS) else number          # not round to the top: the rows would stay where they are
        known = lambda what, before="": KNOWN % (number, what, ",%s" % before if before else "")
        named = "  ·  " + known("name") + known("release_date", " · ") + known("vote_average", " · ") if layout is posters else "  ·  " + known("name") if layout is stills else \
            known("role", "  ·  ") if layout is people else None
        extra = ("", 0)
        if number == 2064:          # a film series: its poster and what it is about, then its films
            extra = (control("image", **box(0, 68, 212, 318), aspectratio=("scale", {"scalediffuse": "false"}),
                     texture=(info(prop("more_from_collection.poster")), {"diffuse": ART + "poster.png"}))
                     + control("textbox", tag("autoscroll", "true", time=2500, delay=5000, repeat=8000), **box(238, 68, 212, 318), font="font12",
                         textcolor=LABEL, label=info(prop("more_from_collection.overview"))), 476)
        out.append(row(number, title, layout, width, height, down, extra, named))
    # up under the logo when a row has the focus: from wherever the length of the plot had put them
    rise = "".join(move("0,%d" % (ROWS_UP - ROWS_AT + LINE * (LONGEST - n)), "!%s + %s" % (TOP, plot_is(n)), 150, tween="cubic", easing="inout",
                        reversible="true") for n in range(LONGEST + 1))
    dim = tag("animation", "Conditional", effect="fade", start=100, end=45, time=100, reversible="true", condition=TOP)
    return control("grouplist", closer(), rise, dim, tag("scrolltime", 150, **OUT), *out, **box(72, ROWS_AT, 1200, 1080 - ROWS_UP), orientation="vertical",
                   itemgap=pitch - (1080 - ROWS_UP), usecontrolcoords="true")


def page():
    at = {"left": 1280, "top": 950, "width": 560, "height": 60, "align": "right"}
    search, info_key, trakt = 2050, [n for n, _, look, *_ in LISTS if look is posters], 2059
    liked = "String.IsEqual(Container(%d)." + LIKED + ",%s)"
    corner = [words("[B]$INFO[System.Time][/B]", "font13", QUIET, also=when("!" + one_of(search, trakt, *info_key)), **at),
              words("Menu: Search", "font12", QUIET, also=when(focus(search)), **at), words("Info: More Info", "font12", QUIET, also=when(focus(*info_key)), **at),
              words("Menu: Like List", "font12", QUIET, also=when(focus(trakt), liked % (trakt, "false")), **at),
              words("Menu: Unlike List", "font12", QUIET, also=when(focus(trakt), liked % (trakt, "true")), **at)]
    art = (control("image", id=200, **box(1280, 80, 560, 840), aspectratio=("keep", {"align": "right", "aligny": "top"}), fadetime=150,
           texture=(None, {"diffuse": ART + "cover.png"})) +
           control("image", id=201, **box(80, 80, 1030, 155), aspectratio=("keep", {"align": "left", "aligny": "bottom"}), fadetime=150) +
           words("[B]%s[/B]" % info(prop("title")), "font60", TEXT, **box(80, 80, 1120, 155), wrapmultiline="true", also=when("String.IsEqual(%s,false)" % prop("clearlogo"))))
    # what the add-on writes its own lines into; forest_look.py takes them apart, and the page shows the parts
    unseen = control("group", *(control("label", id=i) for i in (2001, 3001, 4005)), control("image", id=4105), control("image", id=202), visible="false")
    upper = control("group", tag("animation", "Conditional", effect="fade", start=100, end=0, time=100, condition="!" + TOP),
                    facts(), plot(), control("group", closer(), numbers(), buttons(), details()))
    fade = lambda time: tag("animation", "WindowOpen", effect="fade", start=0, end=100, time=time, **OUT)
    ground = control("image", fade(120), width=1920, height=1080, texture=(ART + "white.png", {"colordiffuse": GROUND}))
    return window(tag("defaultcontrol", BUTTONS[0], always="true") + tag("animation", "WindowClose", effect="fade", start=100, end=0, time=120, **OUT) + "\n",
                  ground, control("group", fade(150), *corner, art, unseen, upper, rows()))


# ---- the card at the end of an episode, and the one that says that a film goes on during its credits

def card():
    episode, credits = ("String.IsEqual(%s,%s)" % (prop("mode"), m) for m in ("next_episode", "stinger")); wait = prop("pause_timer")
    def heading(text, *on): return words("[B]%s[/B]" % text, "font14", TEXT, **box(374, 16, 600, 44), also=when(*on))
    def button(number, name, wide, left, right):
        return control("button", id=number, width=wide, height=60, onleft=left, onright=right, label=name, font="font12", textcolor=TEXT,
                       focusedcolor=TEXT, align="center", aligny="center",
                       texturefocus=(ART + "dot.png", {"colordiffuse": AREA, "border": 30}), texturenofocus=(ART + "dot.png", {"colordiffuse": BUTTON, "border": 30}))
    def scene(number, colour, top, text):      # the picture is set by number, its colour by name
        return control("image", id=number, **box(374, top, 36, 36), aspectratio="keep", colordiffuse=info(prop(colour))) + words(text, "font12", LABEL, **box(424, top, 490, 36))
    inside = control("group",
        picture(ART + "panel.png", CARD, 30, width=990, height=220),
        control("image", **box(16, 16, 334, 188), aspectratio=("scale", {"scalediffuse": "false"}), texture=(info(prop("thumb")), {"diffuse": ART + "still.png"})),
        # on a pill, as the picture can be as light as the words. A button that cannot be pressed: only that is as wide as its text
        control("button", when(episode, there(prop("episode_status.label"))), "<texturefocus/>", left=28, top=28,
            width=("auto", {"min": 60, "max": 310}), height=36, enable="false",
                label="[B]%s[/B]" % info(prop("episode_status.label")), font="font10", textcolor=STATUS, disabledcolor=STATUS, textoffsetx=14, align="center", aligny="center",
                texturenofocus=(ART + "panel.png", {"colordiffuse": CARD, "border": 18})),
        heading("Next episode in $INFO[Player.TimeRemaining]", episode, "String.IsEmpty(%s)" % wait),
        heading("Waiting " + info(wait), episode, there(wait)), heading("Stay for the credits", credits),
        control("group", when(episode),
                words(info(prop("episode_label")), "font12", LABEL, **box(374, 64, 600, 36), scroll="true"),
                control("grouplist", button(11, "Play", 160, 12, 10), button(10, "Close", 160, 11, 12), button(12, "Cancel", 160, 10, 11),
                        **box(374, 128, 600, 60), orientation="horizontal", itemgap=8)),
        control("group", when(credits), scene(200, "color_during", 84, "Scene during the credits"), scene(201, "color_after", 138, "Scene after the credits")),
        left=890, top=160)
    moves = "".join(tag("animation", how, effect="fade", start=a, end=b, time=t, **OUT) for how, a, b, t in (("WindowOpen", 0, 100, 200), ("WindowClose", 100, 0, 150)))
    return window("".join("<onload>Dialog.Close(%s,true)</onload>" % d for d in ("fullscreeninfo", "videoosd")) + moves + "\n", inside)
