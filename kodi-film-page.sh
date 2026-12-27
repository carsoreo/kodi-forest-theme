#!/bin/bash
# Batocera user script, and the installer's on both devices: the page of a film, a show, a season, an episode and a person.
# Fen Light has a page of its own for a title (fenlight/). This is the skin's page, which everybody sees who has only Kodi's own library,
# in the same order, sizes and distances: logo, facts, plot, rating, a row of icons with one pill for the focus, then who made it.
#  1. DialogVideoInfo.xml: the upper half of the page, and Kodi's own cast where TMDb has none. Left out is what says nothing to a viewer:
#     codecs, awards, budget and tagline are in the panel that Up opens, with the whole plot.
#  2. Includes_DialogInfo.xml, Includes_Spotlight.xml: the two buttons of Home's spotlight start where the text over them starts, the one without the
#     focus has a quiet icon, and a plot that is cut there fades at its end. That panel names the budget.
#  3. Includes_Info.xml: the small plates in a line of facts (4K, 5.1) are dim instead of white.
# Somebody who has chosen another layout for this page in the skin (Flip, or Flix) keeps it, and so does a music video.
# Runs at every start of Kodi, so all re-apply after a skin update.
# Undo: delete this script and restore the *.pre-page files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
K=${KODI_DIR:-/userdata/system/.kodi}
A=$K/addons
T=${KODI_THEME:-/userdata/system/kodi-theme}; [ -d "$T" ] || T=$K/kodi-theme
S=$A/skin.arctic.fuse.2/1080i
MARK="forest-page v4"
# one script at a time: the installer's steps can run beside a start of Kodi. The lock is on the open folder (descriptor 9),
# so it ends with the script, also a killed one; a script started from this one has it already. Busy for 10 s: change nothing
lock() {
  command -v flock >/dev/null || return 0
  [ /proc/self/fd/9 -ef "$1" ] || exec 9<"$1" || return 0
  local e w=10 busy=${TMPDIR:-/tmp}/forest-lock-busy
  [ "$(find "$busy" -mmin -1 2>/dev/null)" ] && w=1      # another script of this start has waited already
  e=$(timeout $w flock 9 2>&1) || [ "$e" ] || { touch "$busy"; echo "${0##*/}: another script is changing these files, nothing done"; return 1; }
}
[ -d "$S" ] || exit 0
lock "$A" || exit 1
PY=$(command -v python3 || command -v python)
"$PY" - "$S" "$MARK" "$T/player/plot-fade.png" <<'PY'
import os, re, shutil, sys, xml.etree.ElementTree as E
from xml.sax.saxutils import escape
skin, mark, FADE = sys.argv[1:4]; note = "<!-- %s -->" % mark

def save(path, text):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    with open(path + ".new", "w", encoding="utf-8", newline="") as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
def keep(src, dst):      # a copy that is whole, and on the drive before it counts: a saved original must never be half a file
    shutil.copy2(src, dst + ".new")
    try:
        with open(dst + ".new", "r+b") as f: os.fsync(f.fileno())
    except OSError: pass
    os.replace(dst + ".new", dst)
def read(path):
    with open(path, encoding="utf-8", newline="") as f: return f.read()

# ---- the words of a window file
def tag(name, value=None, **attrs):
    head = name + "".join(' %s="%s"' % (k, escape(str(v), {'"': "&quot;"})) for k, v in attrs.items())
    return "<%s/>" % head if value is None else "<%s>%s</%s>" % (head, escape(str(value)), name)
def control(kind, *inside, id=None, **tags):
    """tags as name=value or name=(value, attributes); inside: finished pieces"""
    own = "".join(tag(k, v[0], **v[1]) if isinstance(v, tuple) else tag(k, v) for k, v in tags.items())
    return '<control type="%s"%s>' % (kind, "" if id is None else ' id="%s"' % id) + own + "".join(inside) + "</control>\n"
def ask(name, *inside, condition=None, **params):
    """one of the skin's own parts, with what it wants to know"""
    return '<include content="%s"%s>' % (name, ' condition="%s"' % condition if condition else "") + "".join(
        '<param name="%s">%s</param>' % (k, escape(str(v))) for k, v in params.items()) + "".join(inside) + "</include>\n"
def when(*conditions): return "".join(tag("visible", c) for c in conditions if c)
def box(left, top, width, height): return {"left": left, "top": top, "width": width, "height": height}
def there(name): return "!String.IsEmpty(%s)" % name
def none(name): return "String.IsEmpty(%s)" % name
def info(name, before="", after=""): return "$INFO[%s%s]" % (name, ",%s,%s" % (before, after) if before or after else "")
def tmdb(name): return "Window(Home).Property(TMDbHelper.ListItem.%s)" % name          # what TMDb Helper has found out about the title
def is_a(*kinds): return "[%s]" % " | ".join("String.IsEqual(ListItem.DBType,%s)" % k for k in kinds)
def any_of(conditions): return "[%s]" % " | ".join(conditions)
def picture(file, colour=None, also="", **tags): return control("image", also, texture=(file, {} if colour is None else {"colordiffuse": colour}), **tags)
def words(text, font, colour, also="", **tags): return control("label", also, font=font, textcolor=colour, label=text, **dict({"aligny": "center"}, **tags))
def gap(high, *on): return control("group", when(*on), height=high)

ICONS, CIRCLE, DISC = "special://skin/extras/icons/", "common/circle.png", "diffuse/circle/circle_50.png"
GREEN, ON_GREEN, IN_DISC = "$VAR[ColorHighlight]", "$VAR[ColorSelected]", "$VAR[ColorSelectedInverted]"
TEXT, BRIGHT, SOFT, DIM = "main_fg_100", "main_fg_90", "main_fg_70", "main_fg_12"
PERSON = "String.IsEqual(ListItem.Property(tmdb_type),person)"
# asked once, as the page opens. The skin has two other layouts of it; Flix is for titles only
OURS = "!Skin.String(Info.Layout,Flip) + [!Skin.String(Info.Layout,Flix) | %s] + !String.IsEqual(ListItem.DBType,musicvideo)" % PERSON
LINE = 39          # how high a line of a plot is, also in large text

# ---- the line of facts. Each place: [(what it says, when)], of which the first that is true counts; a dot stands between two
def runtime(h, m, *known):
    """2h 22m, 45m or 2h"""
    hours, minutes = there(h) + " + !Integer.IsEqual(%s,0)" % h, there(m) + " + !Integer.IsEqual(%s,0)" % m; known = "".join(" + " + k for k in known)
    return [(info(h, "", "h ") + info(m, "", "m"), hours + " + " + minutes + known), (info(m, "", "m"), minutes + known), (info(h, "", "h"), hours + known)]
def number(name, one, many): return [(info(name, "", " $LOCALIZE[%d]" % one), "Integer.IsEqual(%s,1)" % name), (info(name, "", " $LOCALIZE[%d]" % many), "Integer.IsGreater(%s,1)" % name)]
def known_as(own, found): return [(info(own), there(own)), (info(found), there(found))]
def only(kinds, places): return [(text, is_a(*kinds) + " + " + on) for text, on in places]
TITLE_FACTS = (
    only(["episode"], [(info("ListItem.Season", "S") + info("ListItem.Episode", " E"), there("ListItem.Episode"))]) + only(["season"], [(info("ListItem.Season", "$LOCALIZE[20373] "), "Integer.IsGreater(ListItem.Season,0)"), ("$LOCALIZE[20381]", "Integer.IsEqual(ListItem.Season,0)")]),
    only(["episode"], [(info("ListItem.Premiered"), there("ListItem.Premiered"))]) + only(["set"], [(info(tmdb("Set.Years")), there(tmdb("Set.Years")))]) + known_as("ListItem.Year", tmdb("Year")),
    known_as("ListItem.Mpaa", tmdb("MPAA")),
    only(["tvshow"], number("ListItem.Property(TotalSeasons)", 20373, 33054)) + only(["season"], number("ListItem.Property(TotalEpisodes)", 20359, 20360))
    + only(["set"], [(info(tmdb("Set.NumItems"), "", " $LOCALIZE[342]"), there(tmdb("Set.NumItems")))]),
    runtime("ListItem.Duration(h)", "ListItem.Duration(m)") + runtime(tmdb("Duration_H"), tmdb("Duration_M"), none("ListItem.Duration")))
LIFE = [(info(a) + info(b, " \u2013 "), there(a)) for a, b in ((tmdb("Birthday"), tmdb("Deathday")), ("ListItem.Property(birthday)", "ListItem.Property(deathday)"))]          # the first is written as the region has it
PERSON_FACTS = (LIFE,
                [(info("ListItem.Property(age)", "", " $LOCALIZE[31057]"), there("ListItem.Property(age)")), (info(tmdb("Age"), "", " $LOCALIZE[31057]"), there(tmdb("Age")))],
                known_as("ListItem.Property(born)", tmdb("Born")))
def facts(places):
    out, before = [], []
    for place in places:
        if before: out.append(picture(CIRCLE, GREEN, when(any_of(before), any_of([on for _, on in place])), top=21, width=7, height=7))
        earlier = ""
        for text, on in place: out.append(words(text, "font_main", BRIGHT, when(on, earlier), left=0, top=0, width="auto", height=48)); earlier = (earlier + " + " if earlier else "") + "![%s]" % on
        before += [on for _, on in place]
    return control("grouplist", *out, **box(80, 248, 1120, 48), orientation="horizontal", itemgap=16, usecontrolcoords="true")

# ---- the logo, as TMDb Helper has cut it to its letters. Until it has, and where it never does: the picture as it is, after a moment. No logo: the name
CUT, WHOLE = there(tmdb("CropImage")), any_of([there("ListItem.Art(clearlogo)"), there("ListItem.Art(tvshow.clearlogo)")]); LOGOS = "Skin.HasSetting(TMDbHelper.EnableCrop)"
def name(logo=True):
    place, keep_ = box(80, 80, 1030, 155), {"aspectratio": ("keep", {"align": "left", "aligny": "bottom"}), "fadetime": 0}
    plain, title = "![%s + [%s | %s]]" % (LOGOS, CUT, WHOLE) if logo else "", dict(box(80, 80, 1120, 155), textcolor=TEXT, label="$VAR[Label_Title]", aligny="center", wrapmultiline="true")
    long_ = "Container(3997).HasNext"          # more than two lines of large letters: an unseen box two lines high tells
    out = (control("textbox", id=3997, **box(80, 80, 1120, 160), font="font_title_main", textcolor="00ffffff", label="$VAR[Label_Title]", autoscroll="false")
           + control("label", when(plain, "!" + long_), font="font_title_main", **title) + control("label", when(plain, long_), font="font_head_bold", **title))
    if not logo: return out
    raw = [picture(info("ListItem.Art(%s)" % a), None, when(LOGOS, none(tmdb("CropImage")), there("ListItem.Art(%s)" % a), also) + tag("animation", "Visible", effect="fade", start=0, end=100, delay=400, time=100), **place, **keep_)
           for a, also in (("clearlogo", ""), ("tvshow.clearlogo", none("ListItem.Art(clearlogo)")))]
    return out + picture("$VAR[Image_CropLogo]", None, when(LOGOS, CUT), **place, **keep_) + "".join(raw)

# ---- the plot: as high as its text up to so many lines, whose end then fades into the page: a box that the text runs out of has a next page
def plot(label, lines, number_):
    # with large text the lines stand a little closer than they are high
    closer = tag("animation", "Conditional", effect="slide", end="0,-8", time=0, condition="Skin.HasSetting(Forest.Large)")
    more = control("group", when("Container(%d).HasNext" % number_), closer, picture(FADE, "main_bg_100", **box(780, -LINE - 4, 364, LINE + 6)), height=0)      # after the box, so over it
    return control("textbox", '<height max="%d">auto</height>' % (LINE * lines + 4), id=number_, left=20, width=1120, font="font_main_plot", textcolor=SOFT, label=label, aligny="top", autoscroll="false") + more

# ---- the ratings, those that are chosen in the skin's settings, and how far it is watched
def chosen(name_): return any_of(["Skin.String(CustomRating.%s.Item0%d,%s)" % (kind, n, name_) for kind in ("Movies", "TVShows") for n in range(1, 7)])          # in the skin's settings
BEGUN = "Integer.IsGreater(ListItem.PercentPlayed,0)"; SEEN = "Integer.IsGreater(ListItem.PlayCount,0) + !" + BEGUN + " + ![$EXP[Exp_IsFolder]]"
OWN = "%s + %s + [!String.IsEqual(ListItem.Rating,%s) | !%s]" % (there("ListItem.Rating"), chosen("Kodi"), tmdb("TMDb_Rating"), chosen("TMDb"))
RATED = any_of([OWN, there("ListItem.UserRating"), BEGUN, SEEN] + ["%s + %s" % (there(tmdb(n + "_Rating")), chosen(n)) for n in ("TMDb", "IMDb", "Trakt")])
def numbers():
    line = {"width": "auto", "height": 40}
    late = tag("animation", "Visible", effect="fade", start=0, end=100, delay=300, time=100)          # until it is known whether TMDb has the same number
    own = lambda icon, name_, on: picture("flags/monochrome/ratings/%s.png" % icon, BRIGHT, when(on) + late, top=4, width=32, height=32, aspectratio="keep") + words(info(name_), "font_main", SOFT, when(on) + late, **line)
    # the skin's own Kodi rating is TMDb's a second time for most films: it asks a list that is not there, and its place has the library's number only when that is another one
    return control("group", when(RATED), ask("Info_RatingsLine", "<top>0</top><left>0</left>",
        own("kodi", "ListItem.Rating", OWN), own("user", "ListItem.UserRating", there("ListItem.UserRating")),
        control("group", when(any_of([BEGUN, SEEN])), width=16, height=40),
        control("progress", when(BEGUN), '<texturebg colordiffuse="main_fg_12" border="12,0,12,0">progress/progress-nib.png</texturebg>'
                '<midtexture colordiffuse="$VAR[ColorWatchedProgress]" border="12,0,12,0">progress/progress-nib.png</midtexture>', top=14, width=240, height=12, info="ListItem.PercentPlayed"),
        words(info("ListItem.PercentPlayed", "", "% $LOCALIZE[16102]") + info("ListItem.EndTimeResume", "  \u00b7  $LOCALIZE[31184] "), "font_main", SOFT, when(BEGUN), **line),
        picture(ICONS + "clock.png", SOFT, when(SEEN), width=40, height=40, aspectratio="keep"), words("$LOCALIZE[16102]", "font_main", SOFT, when(SEEN), **line), container="Container(3998)."), left=20, height=40)

# ---- the buttons: a row of icons, the one with the focus opens and shows its name. The numbers, the switches that hide one and what each does are the skin's
def press(*actions): return "".join(tag("onclick", a) for a in actions)
def off(name): return "!Skin.HasSetting(Info.Button.Disable%s)" % name
def kodis(number_): return "Control.IsEnabled(%d)" % number_          # a button of Kodi's own that nobody sees, off when there is nothing to do
ART_BACK = "<onfocus>ClearProperty(Background.DialogInfo.HideArtwork,Home)</onfocus>"
WIKI = (4005, "Wiki", ICONS + "globe.png", None, off("Wiki"), press("runscript(script.wikipedia,wikipedia=$VAR[Path_Wikipedia_Title],tmdb_type=$VAR[Path_Wikipedia_Type])"))
TITLE_BUTTONS = (
    (4001, "$VAR[Label_DialogInfo_PlayButton]", "$VAR[Image_DialogInfo_PlayButton]", None, None, ART_BACK + press("$VAR[Action_DialogInfo_PlayMedia]")),
    (4002, "$LOCALIZE[31393]", ICONS + "videoplay.png", there("ListItem.Trailer") + " | " + there(tmdb("Trailer")), off("Trailer"),
     ask("Action_PlayTrailer_OnClick", trailer="ListItem.Trailer", trailer_fallback=tmdb("Trailer"), title="$VAR[Label_Title]", items="$VAR[Path_VideoInfo_Trailers]")),
    (4014, "$LOCALIZE[40000]", ICONS + "bookmarks.png", "ListItem.HasVideoVersions", off("Versions"), press("SendClick(14)")),
    (4015, "$LOCALIZE[40211]", ICONS + "director.png", "ListItem.HasVideoExtras + " + kodis(15), off("Extras"), press("SendClick(15)")),
    (4004, "Trakt", ICONS + "watchlist.png", there("Window(Home).Property(TMDbHelper.TraktIsAuth)"), off("Trakt"), press("$VAR[Action_Sync]")), WIKI,
    (4007, "$LOCALIZE[563]", ICONS + "star.png", kodis(7), off("Rating"), press("SendClick(7)")),
    (4010, "$LOCALIZE[39123]", ICONS + "image.png", kodis(10), off("Artwork"), press("SendClick(10)")),
    (4006, "$LOCALIZE[184]", ICONS + "update.png", kodis(6), off("Refresh"), press("SendClick(6)")))
LIVED = any_of([there("ListItem.Property(biography)"), there(tmdb("biography"))])
PERSON_BUTTONS = ((4001, "$LOCALIZE[21887]", ICONS + "infobubble.png", LIVED, None, ART_BACK + press("SetFocus(61)")), WIKI)
GROW = ('<animation type="Visible"><effect type="zoom" start="45,100" end="100,100" center="-96,40" time="140" tween="cubic" easing="out"/>'
        '<effect type="fade" start="30" end="100" time="100"/></animation>')
def buttons(row, down):
    """two rows, one on the other: what is pressed and the pill, then the icons. Both have the same widths, so an icon stands on its pill wherever that is"""
    # Kodi goes from one to the next by their numbers, so the pills have some too
    under, over = [], []; inside = lambda name_, file, colour, pill=None: control("button", name_, "<texturefocus/>", file, id=pill, left=-96, width=("auto", {"min": 190, "max": 390}), height=80, enable="false",
                                                                       font="font_mini_bold", disabledcolor=colour, align="center", aligny="center", textoffsetx=78)
    for number_, label, icon, visible, switch, does in row:
        on, off_ = "Control.HasFocus(%d)" % number_, "!Control.HasFocus(%d)" % number_; label = tag("label", label)
        here = [control("button", when(visible), "<label/><font/><texturefocus/><texturenofocus/>", does, id=number_, width=96, height=80),
                inside(label, when(on) + GROW + '<texturenofocus border="40" colordiffuse="%s">common/menu.png</texturenofocus>' % GREEN, ON_GREEN, number_ + 100)]
        shown = [control("group", when(visible), picture(icon, BRIGHT, when(off_), **box(11, 11, 58, 58), aspectratio="keep"),
                         picture(DISC, ON_GREEN, when(on), **box(15, 15, 50, 50)), picture(icon, IN_DISC, when(on), **box(15, 15, 50, 50), aspectratio="keep"), width=96, height=80),
                 inside(label, when(on) + "<texturenofocus/>", "00ffffff")]
        under.append(once(switch, *here)); over.append(once(switch, *shown))
    lie = dict(orientation="horizontal", itemgap=0, usecontrolcoords="true")
    return control("group", control("grouplist", "<onup>61</onup>", down, *under, id=9000, **box(20, 0, 1160, 80), **lie), control("grouplist", *over, **box(20, 0, 1160, 80), **lie), height=80)
def once(switch, *pieces):
    """pieces that the skin's own switch leaves out"""
    return "".join(pieces) if not switch else "".join(p.replace(">", ">" + when(switch), 1) for p in pieces)

# ---- who made it and where it comes from: two columns, a dim name over each
def detail(icon, label, text, visible, number_=None, opens=None, up="", other=None):
    """other: (the condition under which text is there, what stands there without it)"""
    on = "Control.HasFocus(%s)" % number_; seen = []
    for colours, focus in (((DIM, SOFT, SOFT, BRIGHT), "!" + on), ((ON_GREEN, IN_DISC, ON_GREEN, ON_GREEN), on)) if number_ else (((DIM, SOFT, SOFT, BRIGHT), ""),):
        value = [words(t, "font_mini", colours[3], when(w), **box(92, 34, 460, 36)) for t, w in ([(text, "")] if not other else [(text, other[0]), (other[1], "![%s]" % other[0])])]
        seen.append(control("group", when(focus), picture(DISC, colours[0], **box(20, 12, 52, 52)), picture(ICONS + icon + ".png", colours[1], **box(20, 12, 52, 52), aspectratio="keep"),
                            words(label, "font_tiny", colours[2], **box(92, 8, 460, 26)), *value))
    button = control("button", '<label/><font/><texturefocus border="20" colordiffuse="%s">common/box.png</texturefocus><texturenofocus/>' % GREEN, up,
                     press("SetProperty(type,%s,1120)" % opens, "ActivateWindow(1120)"), id=number_, **box(8, 0, 560, 76)) if number_ else ""
    return control("group", when(visible), button, *seen, height=80)
def either(own, found): return own + " | " + found
DIRECTOR, WRITER = either(there("ListItem.Director"), there(tmdb("Director"))), either(there("ListItem.Writer"), there(tmdb("Writer")))
WAYS = "".join("<%s>%s</%s>" % (w, n, w) for w, n in (("onup", 9000), ("ondown", 5000)))
def known(name_, found): return there("ListItem." + name_), found          # what the title itself brings goes before what TMDb Helper finds: it is there at once, and it is somebody's own
def details():
    left = (detail("video-addons", "$LOCALIZE[20339]", info("ListItem.Director"), DIRECTOR, 90001, "Director", WAYS + "<onright>90002</onright>", known("Director", "$VAR[Label_FromDirector]")),
            detail("user-pen", "$LOCALIZE[31065]", info(tmdb("Creator")), "![%s] + %s" % (DIRECTOR, there(tmdb("Creator")))),
            detail("building", "$LOCALIZE[572]", info("ListItem.Studio"), either(there("ListItem.Studio"), there(tmdb("Studio"))), other=known("Studio", "$VAR[Label_FromStudio]")),
            detail("earth-americas", "$LOCALIZE[574]", "$VAR[Label_Country]", either(there("ListItem.Country"), there(tmdb("Country")))))
    right = (detail("write", "$LOCALIZE[20417]", info("ListItem.Writer"), WRITER, 90002, "Writer", WAYS + "<onleft>90001</onleft>", known("Writer", "$VAR[Label_FromWriter]")),
             detail("genre", "$LOCALIZE[515]", "$VAR[Label_Genre]", either(there("ListItem.Genre"), there(tmdb("Genre")))),
             detail("photo-film", "$LOCALIZE[20360]", info("ListItem.Property(watchedepisodes)", "$LOCALIZE[16102] ", " $LOCALIZE[1443] ") + info("ListItem.Property(totalepisodes)"),
                    "Integer.IsGreater(ListItem.Property(totalepisodes),0)"),
             # last, as TMDb Helper finds it out after the page is there: it pushes nothing away. A film without a word says so in as many
             detail("language", "$LOCALIZE[248]", "$VAR[Label_Language]", "[%s] + !String.StartsWith(%s,No Language) + !%s" % (
                 either(there(tmdb("Language")), there("ListItem.Property(Language)")), tmdb("Language"), is_a("tvshow", "season"))))
    column = lambda at, *rows: control("grouplist", *rows, **box(at, 0, 580, 240), orientation="vertical", itemgap=0, usecontrolcoords="true")
    return control("group", column(0, *left), column(580, *right), height=240)

# ---- the picture on the right, and the drawing of one where there is none
def cover(empty):
    bare = " + ".join(none("ListItem." + a) for a in ("Art(poster)", "Art(season.poster)", "Art(tvshow.poster)", "Property(override_poster)"))
    nothing = bare + " + [String.IsEmpty(ListItem.Icon) | String.StartsWith(ListItem.Icon,Default)]"
    # a film of the library that nobody has a poster for has a picture out of the film: that is a wide one, and stays one
    wide = bare + " + !String.IsEmpty(ListItem.DBID) + !String.IsEmpty(ListItem.Icon) + !String.StartsWith(ListItem.Icon,Default)"
    still = control("image", '<texture diffuse="diffuse/landscape_w560_h310.png">$INFO[ListItem.Icon]</texture>', when(wide), **box(0, 0, 560, 310), aspectratio=("scale", {"scalediffuse": "false"}))
    return control("group", control("group", when("![%s]" % wide), ask("Object_BigPoster", icon="$VAR[Image_Poster]", diffuse="diffuse/poster_w560_h820.png", icon_visible="![%s]" % nothing)),
                   still, picture(ICONS + empty + ".png", "main_fg_30", when(nothing), **box(180, 320, 200, 200), aspectratio="keep"), **box(1280, 80, 560, 840))

DOWN = "".join('<ondown condition="%s">%d</ondown>' % c for c in ((DIRECTOR, 90001), ("![%s] + [%s]" % (DIRECTOR, WRITER), 90002), ("![%s] + ![%s]" % (DIRECTOR, WRITER), 5000)))
def page(*upper):
    return control("group", when("!ControlGroup(5000).HasFocus()"), tag("animation", "Visible", effect="fade", start=0, end=100, time=150, tween="sine", easing="out"),
                   tag("animation", "Hidden", effect="fade", start=100, end=0, time=100, tween="sine", easing="out"),
                   tag("animation", "WindowOpen", effect="fade", start=0, end=100, time=150, tween="sine", easing="out"),
                   tag("animation", "WindowClose", effect="fade", start=100, end=0, time=120, tween="sine", easing="out"), *upper)
def stack(*rows): return control("grouplist", *rows, **box(60, 312, 1200, 640), orientation="vertical", itemgap=0, usecontrolcoords="true")
def title_page():
    said = any_of([there("ListItem.Plot"), there("ListItem.Property(base_plot)"), is_a("episode")])
    return page(cover("film"), name(), facts(TITLE_FACTS), stack(plot("$VAR[Forest_PagePlot]", 5, 3995), gap(16, said), numbers(), gap(24, RATED), gap(8, "![%s]" % RATED),
                                                                 buttons(TITLE_BUTTONS, DOWN), gap(28), details()))
def person_page():
    return page(cover("person"), name(logo=False), facts(PERSON_FACTS), stack(plot("$VAR[Label_DialogInfo_Biography]", 10, 3996), gap(24), buttons(PERSON_BUTTONS, "<ondown>5000</ondown>")))

# ---- Kodi's own cast, for a title of the library that TMDb Helper has none for. Kodi fills the list 50 of this window by itself
# It waits until TMDb Helper has looked, and does not go away again under the focus
NO_CAST = ("[[Integer.IsEqual(Container(5050).NumItems,0) + !Container(5050).IsUpdating + String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))] | Control.HasFocus(50)]"
           " + !Integer.IsEqual(Container(50).NumItems,0)")
SET = is_a("set")          # Kodi has its films in that list
CAST = "".join(ask("Widget_Info_Row", "<onfocus>SetProperty(CurrentID,$INFO[Window.Property(BaseID)])</onfocus>", condition="!Skin.HasSetting(Info.UseLocalCast) + !" + PERSON + " + " + OURS + " + " + which,
           id="50", baseid="", basegroupid="52", label=heading, include="List_Poster_Row", widgetfade_include="true", set_widgetcontainer="false", menuid="8000", detailed="true",
           widget_hideartwork="!Skin.HasSetting(Widgets.DontHideArtworkOnClassic)", widget_showoverlay="true", visible=NO_CAST, altvisible="true") for which, heading in (("!" + SET, "$LOCALIZE[206]"), (SET, "$LOCALIZE[342]")))

def swap(text, old, new, count=1): return text.replace(old, new, count) if old in text else None
def group_at(text, inside):
    """where the group begins and ends that holds this line first"""
    m = re.search(r'<control type="group">\s*' + re.escape(inside), text)
    if not m: return None
    deep = 0
    for c in re.finditer(r"<control\b[^>]*?(/?)>|</control>", text[m.start():]):
        deep += -1 if c[0] == "</control>" else 0 if c[1] else 1
        if not deep: return m.start(), m.start() + c.end()
SLIDE = re.compile(r'<include content="Animation_Slide_(In|Out)">\s*<param name="type">Window(?:Open|Close)</param>\s*<param name="posy">160</param>(?:\s*<param name="delay">\d+</param>)?\s*</include>')
FADES = {"In": tag("animation", "WindowOpen", effect="fade", start=0, end=100, time=150, tween="sine", easing="out", condition=OURS),
         "Out": tag("animation", "WindowClose", effect="fade", start=100, end=0, time=120, tween="sine", easing="out", condition=OURS)}
def window(t):
    at = group_at(t, "<include>DialogInfo_Main_Group</include>")
    if not at: return None
    pages = [ask("Object_Control", inside, condition=OURS + " + " + who, control="group") for inside, who in ((title_page(), "!" + PERSON), (person_page(), PERSON))]
    new = t[:at[0]] + "".join(pages) + ask("Object_Control", t[at[0]:at[1]], condition="![%s]" % OURS, control="group")
    # the rows under it come and go as the page does; with the skin's own page they slide with it
    rest = SLIDE.sub(lambda m: FADES[m[1]] + m[0].replace('">', '" condition="![%s]">' % OURS, 1), t[at[1]:])
    # a person's page has buttons too: they take the focus, as a title's do
    button = '<control type="button" id="8000">'
    if button not in new: return None
    first = "".join('<onfocus condition="%s + %s + %s">SetFocus(%d)</onfocus>' % (OURS, PERSON, on, n) for on, n in ((LIVED, 4001), ("!" + LIVED, 4005)))
    new = new.replace(button, button + first, 1)
    rest = swap(rest, "<include>DialogInfo_PlotBox</include>", ask("DialogInfo_PlotBox", textbox="$VAR[Forest_PageBox]"))
    films = '<include condition="!%s">DialogInfo_VideoWidgets</include>' % PERSON
    return new + rest.replace(films, CAST + films, 1) if rest and films in rest else None

MONEY = lambda name: there(tmdb(name)) + " + !String.IsEqual(%s,$0)" % tmdb(name)
def said(name, number_): return "[CR][CR][B][COLOR=dialog_fg_90]$LOCALIZE[%d][/COLOR][/B][CR]%s" % (number_, info(tmdb(name)))
# the file's format, which the skin has on its own page only. Every part of the skin's text but tagline and plot begins with two empty lines, to stand apart from the
# one before it. Without those two the panel would open on them: then the format is the first, and the rest stands apart from that
FORMAT = ("[B][COLOR=dialog_fg_90]$LOCALIZE[31207][/COLOR][/B][CR][UPPERCASE]$INFO[ListItem.VideoResolution,, · ]"
          "$INFO[ListItem.VideoCodec]$INFO[ListItem.VideoAspect, · ,:1]$INFO[ListItem.AudioCodec, · ,]$VAR[Label_ListItem_AudioChannels, · ,][/UPPERCASE]")
BEGINS = any_of(there(tmdb(n)) for n in ("Tagline", "base_plot", "Plot", "biography"))
FILE = "\n    ".join('<variable name="%s">%s</variable>' % (name, tag("value", before + FORMAT, condition=there("ListItem.VideoCodec") + " + " + on))
                     for name, on, before in (("Forest_PageFirst", "!" + BEGINS, ""), ("Forest_PageFile", BEGINS, "[CR][CR]")))
PANEL = FILE + "\n    " + '<variable name="Forest_PageBox">' + "".join(tag("value", "$VAR[Forest_PageFirst]$VAR[Label_Overlay_PlotBox]" + what + "$VAR[Forest_PageFile]", **({"condition": on} if on else {})) for on, what in (
    (MONEY("Budget") + " + " + MONEY("Revenue"), said("Budget", 31265) + said("Revenue", 31264)), (MONEY("Budget"), said("Budget", 31265)), (MONEY("Revenue"), said("Revenue", 31264)), ("", ""))) + "</variable>"
# an episode's plot has its name over it
PLOT = ('<variable name="Forest_PagePlot"><value condition="String.IsEqual(ListItem.DBType,episode)">$INFO[ListItem.Title,[B],[/B]]$VAR[Label_Plot,[CR],]</value>'
        "<value>$VAR[Label_Plot]</value></variable>")
def parts(t):
    # the spotlight's button without the focus: the icon as in the page's details
    i = t.find('<include name="DialogInfo_Button_PlayBrowse">'); j = t.find("\n    </include>", i)
    quiet = swap(t[i:j], '<param name="shadow_colordiffuse">shadow_hard</param>',
                 '<param name="colorbacking">main_fg_12</param><param name="colordiffuse">main_fg_70</param><param name="shadow_colordiffuse">00ffffff</param>') if 0 <= i < j else None
    # its disc and its name stand as far in as on the page, and a long name has the pill to its end
    if quiet: quiet = quiet.replace("<left>-20</left>", "<left>-25</left>", 1).replace("<left>80</left>", "<left>63</left>").replace("<right>40</right>", "<right>12</right>") \
        if (quiet.count("<left>-20</left>"), quiet.count("<left>80</left>"), quiet.count("<right>40</right>")) == (1, 2, 1) else None
    return swap(t[:i] + quiet + t[j:], "<includes>", "<includes>\n    " + PLOT + "\n    " + PANEL) if quiet else None
def spotlight(t):
    new, found = re.subn(r"(<centertop>160</centertop>\s*<left>)20(</left>)", r"\g<1>40\g<2>", t, count=1)
    # a plot that is cut fades at its end there too, as under a row (kodi-polish.sh draws it for a box that asks)
    new, plots = re.subn(r'(<param name="plotlabel">\$VAR\[Label_Plot_C301\]</param>)', r'\g<1><param name="plotmore">true</param><param name="plotid">3994</param>', new, count=1)
    return new if found and plots else None
PLATE = ('<texturefocus colordiffuse="$PARAM[colordiffuse]" border="4">flags/blank.png</texturefocus>', '<texturenofocus colordiffuse="$PARAM[colordiffuse]" border="4">flags/blank.png</texturenofocus>',
         "<textcolor>ff2a2a2a</textcolor>", "<shadowcolor>20ffffff</shadowcolor>", '<texture colordiffuse="$PARAM[colordiffuse]" border="4">flags/blank.png</texture>',
         '<texture colordiffuse="20ffffff">$PARAM[icon]</texture>', '<texture colordiffuse="ff1a1a1a">$PARAM[icon]</texture>')
def plates(t):
    i = t.find('<include name="Info_Line_VideoQuality_Object">'); j = t.find('<include name="Info_Line_VideoQuality_Resolution">', i); part = t[i:j]
    if not 0 <= i < j or any(p not in part for p in PLATE): return None
    for old in PLATE:
        new = old.replace("$PARAM[colordiffuse]", "main_fg_12").replace("ff2a2a2a", "main_fg_70").replace("ff1a1a1a", "main_fg_70").replace("20ffffff", "00ffffff"); part = part.replace(old, new)
    return t[:i] + part + t[j:]

# file: (what is done, what is missing without it). The first two belong together: the page names what the second one holds
TOGETHER = {"Includes_DialogInfo.xml": parts, "DialogVideoInfo.xml": window}
EDITS = {"Includes_Spotlight.xml": (spotlight, "the spotlight's buttons start left of the text over them"), "Includes_Info.xml": (plates, "the plates in a line of facts stay white")}

OURS_BEFORE = re.compile("forest-page v")          # any version of this patch
def changed(name, edit):
    """the text to write, or None: it is done, not there, or its place was not found"""
    path = skin + "/" + name
    if not os.path.exists(path): return None
    old = read(path)
    if note in old: return None
    if OURS_BEFORE.search(old):          # an older version of this patch: once more from what was there before it
        if not os.path.exists(path + ".pre-page"): return None
        old = read(path + ".pre-page")
    try: E.fromstring(old.encode())
    except E.ParseError as e: print("kodi-film-page: %s is not valid XML, left as it is (%s)" % (name, e)); return None
    new = edit(old)
    if not new: return None
    new = new.rstrip() + "\n" + note + "\n"
    try: E.fromstring(new.encode())
    except E.ParseError as e: print("kodi-film-page: %s would not be valid XML, left as it is (%s)" % (name, e)); return None
    return new

again = False
def put(name, new):
    path = skin + "/" + name
    was = read(path)
    if not OURS_BEFORE.search(was): keep(path, path + ".pre-page")
    # made from an original of before the other two scripts: what they had done in it is gone
    global again; again = again or any(m in was and m not in new for m in ("forest-bloom-polish", "forest-room"))
    save(path, new); print("kodi-film-page: " + name)

ready = {n: changed(n, e) for n, e in TOGETHER.items()}; done = {n for n in TOGETHER if os.path.exists(skin + "/" + n) and note in read(skin + "/" + n)}
if len(done) + sum(map(bool, ready.values())) == len(TOGETHER):
    for name_, new in ready.items():
        if new: put(name_, new)
else: print("kodi-film-page: the page of a film not found (skin changed), it stays the skin's")
for name_, (edit, without) in EDITS.items():
    new = changed(name_, edit)
    if new: put(name_, new)
    elif os.path.exists(skin + "/" + name_) and note not in read(skin + "/" + name_): print("kodi-film-page: place not found in %s (skin changed): %s" % (name_, without))
sys.exit(3 if again else 0)
PY
[ $? -eq 3 ] && for s in kodi-polish.sh deck-kodi-polish.sh kodi-text-motion.sh; do [ -f "${0%/*}/$s" ] && bash "${0%/*}/$s" manual; done      # they put it in again
exit 0
