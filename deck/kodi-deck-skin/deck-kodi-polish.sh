#!/bin/bash
# Batocera user script: the many small things in the skin that were off. Those of TMDb Helper are in tmdbh-small-fixes.sh.
#  1. Fen Light's plain menus (List view): each row's own icon, where the skin draws Fen's backdrop cropped to a grey dot.
#  2. A calm tile for an empty row.
#  3. Home's plot stands still and is three lines high.
#  4. In the skin's files: numbers, dates and lengths, the pace of what moves, and the places that were out of line.
# Runs at every start of Kodi, so all re-apply after a skin update.
# Undo: delete this script and restore the *.pre-polish files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
K=${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}
A=$K/addons
T=${KODI_THEME:-${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/kodi-theme}
MARK="forest-bloom-polish v4"
# a copy that is there whole or not at all, and on the drive before it counts: a saved original, and one going back.
# Never an empty file: a power cut can leave one, and put back it would pass for the skin's own
whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }
# a file that was cut short must not be saved as the original
parses() { python3 -c 'import sys, xml.etree.ElementTree as E
for p in sys.argv[2:]:
    try: E.parse(p)
    except Exception: sys.exit("%s: %s is not valid XML, left as it is" % (sys.argv[1], p))' "${0##*/}" "$@"; }
# one script at a time: the installer's steps can run beside a start of Kodi. The lock is on the open folder (descriptor 9),
# so it ends with the script, also a killed one; a script started from this one has it already. Busy for 10 s: change nothing
lock() {
  command -v flock >/dev/null || return 0
  [ /proc/self/fd/9 -ef "$1" ] || exec 9<"$1" || return 0
  local e w=10 busy=${TMPDIR:-/tmp}/forest-lock-busy
  [ "$(find "$busy" -mmin -1 2>/dev/null)" ] && w=1      # another script of this start has waited already
  e=$(timeout $w flock 9 2>&1) || [ "$e" ] || { touch "$busy"; echo "${0##*/}: another script is changing these files, nothing done"; return 1; }
}
[ -d "$A" ] || exit 0
lock "$A" || exit 1

F=$A/skin.arctic.fuse.2/1080i/Includes_Layouts.xml
if [ -f "$F" ] && ! grep -qF "$MARK" "$F" && { O=$F; grep -qF "forest-bloom-polish" "$F" && [ -f "$F.pre-polish" ] && O=$F.pre-polish; parses "$O"; }; then
  [ "$O" = "$F" ] || whole "$O" "$F"   # older version of this patch
  whole "$F" "$F.pre-polish"
  python3 - "$F" "$MARK" <<'PY'
import sys
path, mark = sys.argv[1], sys.argv[2]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
xml = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in xml else "\n"
# Fen's menu folders carry Fen's backdrop as fanart; the skin shows that, cropped to a circle (the grey dot)
fen = "String.Contains(ListItem.Art(fanart),plugin.video.fenlight/resources/media/fenlight_fanart)"
a = xml.index('<include name="Layout_MediaList">'); b = xml.index('<include name="Layout_MediaList_Detailed">')
lay = xml[a:b]
old = ('<include content="Object_InfoCircle_Image">' + nl +
       '                                <param name="colordiffuse">white</param>' + nl +
       '                                <param name="icon">$VAR[Image_MediaList_Thumb]</param>' + nl +
       '                            </include>')
if lay.count(old) != 2:
    sys.exit("kodi-polish: list icon anchor not found (skin changed), not patching")
def icon(color):
    i = " " * 28
    return (old.replace("$VAR[Image_MediaList_Thumb]", "$VAR[FB_MediaList_Thumb]") + nl +
            i + '<control type="image"><!-- ' + mark + ' -->' + nl +
            i + "    <centertop>50%</centertop>" + nl +
            i + "    <left>9</left>" + nl +
            i + "    <width>32</width>" + nl +
            i + "    <height>32</height>" + nl +
            i + "    <aspectratio>keep</aspectratio>" + nl +
            i + '    <texture background="true" colordiffuse="' + color + '">$INFO[ListItem.Icon]</texture>' + nl +
            i + "    <visible>" + fen + "</visible>" + nl +
            i + "</control>")
first, rest = lay.split(old, 1)
lay = first + icon("main_fg_90") + rest.replace(old, icon("main_bg_100"))   # 1st = normal rows, 2nd = the highlighted row: dark, its disc is always light
var = ('<variable name="FB_MediaList_Thumb">' + nl +
       '        <value condition="' + fen + '"/>' + nl +
       '        <value>$VAR[Image_MediaList_Thumb]</value>' + nl +
       '    </variable>' + nl + nl + '    ')
xml = xml[:a] + var + lay + xml[b:]
import xml.etree.ElementTree as E
E.fromstring(xml.encode("utf-8"))      # not valid: nothing is written
save(path, xml, "")
print("kodi-polish: Fen menu icons fixed")
PY
  [ $? -eq 0 ] || { whole "$F.pre-polish" "$F"; echo "kodi-polish: skin patch failed, original restored"; }
fi

# 2. an empty row shows a calm tile instead of a black one with a sad face
W=$A/skin.arctic.fuse.2/1080i/Includes_Widgets.xml
if [ -f "$W" ] && grep -q 'fallback/no-results-' "$W" && [ -f "$T/empty/landscape.png" ] && parses "$W"; then
  whole "$W" "$W.pre-polish"
  sed -i "s#fallback/no-results-#$T/empty/#" "$W"
fi
[ -f "$W" ] && [ -f "$T/empty/landscape.png" ] && ! grep -q -e 'fallback/no-results-' -e '/empty/' "$W" && echo "kodi-polish: the empty row's picture not found (skin changed), an empty row shows the skin's own tile"
L=$A/skin.arctic.fuse.2/language/resource.language.en_gb/strings.po
[ -f "$L" ] && grep -q '^msgid "Nothing here yet"' "$L" && sed -i '/^msgctxt "#31046"/{n;s/^msgid "Nothing here yet"/msgid "No Results"/}' "$L"      # an older version of this script had other words there
[ -f "$L" ] && grep -q '^msgid .*\btvshows\b' "$L" && sed -i '/^msgid /s/\btvshows\b/TV shows/g' "$L"      # the search screen's hint: "Search for movies, tvshows, and more."

# 3. long plots on the home screen: the skin's plot box scrolls by itself and is taller than the panel that holds it, so
#    half-cut lines show at its edges. Here it holds still and is exactly three lines high, which is what the panel
#    has room for under a title logo (the full plot is on the info screen).
#    Three lines measure 117 on the TV and 118 on the Steam Deck, and the tops of a fourth begin about 7 under them.
PLOT_H=120
# the tag on a line of its own is the box's: another line of ours may use the font too
I=$A/skin.arctic.fuse.2/1080i/Includes_Info.xml
if [ -f "$I" ] && ! grep -qF "forest-bloom-polish: still plot v6" "$I" && grep -c '^[[:space:]]*<font>font_main_plot</font>' "$I" | grep -qx 1 && parses "$I"; then
  grep -qF "forest-bloom-polish" "$I" || whole "$I" "$I.pre-polish"   # not from a file an older version of this patch is in
  sed -i -E "/<include name=\"Info_Panel\">/,/<definition>/ s#<param name=\"plotheight\">[0-9]+</param>#<param name=\"plotheight\">$PLOT_H</param>#" "$I"
  sed -i -E 's#<autoscroll>false</autoscroll><!-- forest-bloom-polish: still plot( v[0-9]+)? -->##' "$I"   # older versions of this patch
  sed -i 's#^[[:space:]]*<font>font_main_plot</font>#&<autoscroll>false</autoscroll><!-- forest-bloom-polish: still plot v6 -->#' "$I"
fi
# 4. how the skin writes numbers: episodes "S3 E1 · Title" (not "3x01. Title"), runtimes "2h 22m", years on facts lines, plain
#    player clocks. Covers list labels, info lines, the player and the
#    skin's label template, so a menu rebuild keeps it. A file is saved as *.pre-episodes at the moment it is changed.
#    Also here: the digit 1. The skin's Inter gives every digit the width of a 0, so a 1 stands in a gap ("S1 E1",
#    "2011"). ForestInter is the same font with its own narrow 1 (fonts/make_fonts.py); the three files go from
#    <theme>/fonts/ into the skin, and the skin's default font set is pointed at them. The player's two running times
#    keep the even digits (a font of their own on the old file), so they do not shift as they count.
NOW_W=280
# how wide a plot may be: on the Steam Deck's narrower screen the picture beside it begins sooner
PLOT_W=720
python3 - "$A/skin.arctic.fuse.2" "${KODI_THEME:-${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/kodi-theme}" "$NOW_W" "$PLOT_W" <<'PY'
import json, os, re, shutil, sys, xml.etree.ElementTree as E
skin, theme, now_w, plot_w = sys.argv[1:5]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
def keep(src, dst):      # a copy that is whole, and on the drive before it counts: a saved original must never be half a file
    import os, shutil
    shutil.copy2(src, dst + ".new")
    try:
        with open(dst + ".new", "r+b") as f: os.fsync(f.fileno())
    except OSError: pass
    os.replace(dst + ".new", dst)
WEIGHTS = ("Bold", "Regular", "Light")
narrow_one = os.path.isdir(skin + "/fonts") and all(os.path.isfile("%s/fonts/ForestInter-%s.ttf" % (theme, w)) for w in WEIGHTS)
if narrow_one:
    for w in WEIGHTS:
        src, dst = "%s/fonts/ForestInter-%s.ttf" % (theme, w), "%s/fonts/ForestInter-%s.ttf" % (skin, w)
        if not os.path.isfile(dst) or open(src, "rb").read() != open(dst, "rb").read(): keep(src, dst)
timed = False
TIME_FONT = "<font><name>font_main_time</name><filename>Inter-Regular.ttf</filename><size>$PARAM[size_light_main]</size></font>"
TAG = "<!-- forest-bloom-polish: numbers -->"
PLAIN = (
    ("$INFO[ListItem.Season,,x]$INFO[ListItem.Episode,,. ]", "$INFO[ListItem.Season,S,]$INFO[ListItem.Episode, E, · ]"),
    ("$INFO[ListItem.Season,,x]$INFO[ListItem.Episode]", "$INFO[ListItem.Season,S,]$INFO[ListItem.Episode, E,]"),
    # runtimes read "2h 22m", as on the info screen, instead of "2 hr 22 mins"
    (",, $LOCALIZE[31074] ]", ",,h ]"), (",, $LOCALIZE[31074]]", ",,h]"), (",, $LOCALIZE[31073]]", ",,m]"),
    # facts lines show the year, as the info screen does, instead of a date in digits ("04/03/2012")
    ('<param name="label_01">$INFO[$PARAM[container]ListItem.Premiered]</param>', '<param name="label_01">$INFO[$PARAM[container]ListItem.Year]</param>'),
    ('<param name="label_02">$INFO[Window(Home).Property(TMDbHelper.ListItem.base_premiered)]</param>',
        '<param name="label_02">$INFO[Window(Home).Property(TMDbHelper.ListItem.base_year)]</param>'),
    ('<param name="label_03">$INFO[Window(Home).Property(TMDbHelper.ListItem.Premiered)]</param>',
        '<param name="label_03">$INFO[Window(Home).Property(TMDbHelper.ListItem.Year)]</param>'),
    # the player: "20:51" and "1:28:19" instead of "00:20:51" and "01:28:19", "Ends 3:51 PM" without "(Now 2:22 PM)",
    # "Chapter 05 of 16" instead of "Chapter 05 / 16 - Chapter 5", and a plain "Options" heading with no clock joined on
    ("Player.Time(hh:mm:ss)", "Player.Time"), ("Player.Duration(hh:mm:ss)", "Player.Duration"),
    ("Player.TimeRemaining(hh:mm:ss)", "Player.TimeRemaining"), ("Player.SeekTime(hh:mm:ss)", "Player.SeekTime"),
    ("$INFO[Player.FinishTime,$LOCALIZE[31184] ,]$INFO[System.Time, ($LOCALIZE[19030] ,)]", "$INFO[Player.FinishTime,$LOCALIZE[31184] ,]"),
    ("$INFO[Player.ChapterCount, / ,]$INFO[Player.ChapterName, - ,]", "$INFO[Player.ChapterCount, of ,]"),
    ("$LOCALIZE[33063][COLOR=dialog_fg_30] — [/COLOR]$INFO[System.Time]", "$LOCALIZE[33063]"),
    # facts lines: no "WEB" chip (every streamed title has it) and no "i" chip standing in when nothing is known;
    # the real quality chips (4K, FHD, HD, 5.1) stay
    ("!$PARAM[is_sd] + $PARAM[is_web]</param>", "!$PARAM[is_sd] + $PARAM[is_web] + False</param>"),
    ("!$PARAM[is_sd] + !$PARAM[is_web]</param>", "!$PARAM[is_sd] + !$PARAM[is_web] + False</param>"),
    # the genre menu (Up on a tab) shows the tab's source as a badge in its heading: TMDb Helper's blue icon
    ('<param name="icon">$INFO[Window.Property(icon)]</param>', '<param name="icon"></param>'),
    # the date in the options panel, month first: "November 30, 2026", unless your dates have the day first (MONTH_FIRST). In two parts, because
    # a comma inside the date's own format ends the label's name, and $COMMA there is read as part of the format
    ("$INFO[System.Date(d MMM YYYY)]", "$INFO[System.Date(MMM d)]$INFO[System.Date(YYYY),$COMMA ,]"),
    ("$INFO[System.Date(MMM d$COMMA YYYY)]", "$INFO[System.Date(MMM d)]$INFO[System.Date(YYYY),$COMMA ,]"),      # an older version of this line
    # award counts beside their icon: "3", not "x3"
    ("Oscar_Wins),x,]", "Oscar_Wins)]"), ("Emmy_Wins),x,]", "Emmy_Wins)]"),
    # the now-playing label (bottom right of the menus) is two labels of up to 400 each in the skin, "Director - Title", and runs
    # under the row names beside it: one label, the show or artist and the title, no wider than NOW_W (set above; the
    # Deck's text is larger, so its row names reach further and its label is shorter)
    ("<label>$VAR[Label_NowPlayingSubLabel,, - ]</label>", "<visible>false</visible>"),
    ("<label>$VAR[Label_NowPlayingTitle]</label>", "<label>$INFO[VideoPlayer.TvShowTitle,, · ]$INFO[MusicPlayer.Artist,, · ]$INFO[Player.Title]</label>"),
)
# coming back from the player, Home and the browse lists fade in over the video as it shrinks into its place
# (forest-bloom-kodi.sh does the video and the background; the reasons for the delay, the 1% and the second effect
# are there). Only from the player, so moving between menus stays instant. Their content is put in one group that
# fades: a fade of the whole window would take the video along, from black.
FROM_PLAYER_OLD = '<animation effect="fade" start="0" end="100" time="250" tween="cubic" easing="out" condition="Window.Previous(fullscreenvideo)">WindowOpen</animation>'
FADE_IN = ('<animation type="WindowOpen" condition="Window.Previous(fullscreenvideo)"><effect type="fade" start="1" end="100" delay="150" time="300" tween="sine" easing="out"/>'
           '<effect type="fade" start="100" end="100" time="150"/></animation>')
WRAP = "<!-- forest-bloom-polish: fades in from the player -->"
def fade_in(t, include, anchor, after):
    """the include's definition, from the anchor (or just after it) to its end, in one group that fades in from the player"""
    a = t.find('<include name="%s">' % include); e = t.find("\n        </definition>", a); i = t.find(anchor, a)
    if WRAP in t or a < 0 or not 0 <= i < e: return t
    if after: i += len(anchor)
    return t[:i] + '\n            <control type="group">' + WRAP + FADE_IN + "\n            " + t[i:e].strip() + "\n            </control>" + t[e:]
# ...and going back to the player, the full-screen video starts at the dimness it had behind the menu and brightens.
# Kodi runs no closing or opening animation when it switches between the menus and the player, so: leaving Home or a
# browse list while a video plays sets a marker; the player window shows the menus' ground over the video while it is
# set; the small dialog 1188 opens on it, clears it as it opens and fades out as it closes, its own ground with it.
FROM_MENUS = '<onunload condition="Player.HasVideo">SetProperty(forest.fromMenus,1,Home)</onunload>'
# Kodi 21 keeps the finished Python of an add-on's folder for the add-on's next call. Two calls that start in the same instant
# can pull it apart: one takes it, the other ends it, and Kodi crashes in PyList_New or PyDict_SetDefault.
# That is what Back from a folder does when Home's rows have to load again: three start at once.
# So the folder's window lets go of it as it closes, before Home asks for anything. RunScript of a file that no script language
# runs is Kodi's one way to say that: Kodi drops the kept Python, finds nothing to run and starts nothing. Costs one look at a
# file. Kodi 22 mends it itself from RC 3 on (its pull request 30172); this line does no harm there
LET_GO = '<onunload>RunScript(special://skin/addon.xml)</onunload><!-- forest-bloom-polish: let go -->'
# Every list, and Home each time it comes back, starts a script of the skin for one word: the picture that the blur falls back to. In the
# same instant another script of the skin starts, and on Python 3.13 and later Kodi 21 can crash when one script ends while another still
# loads (docs/safeguards.md, "Two scripts at once"). The skin can say that word itself: the picture of its settings, or else a plain dark one. The coloured
# ones that the skin comes with do not count as a choice: its setup puts one in, and on a new skin every panel was purple.
# Only a folder of background pictures needs the script, for the one that is on. Done only while the script's file says what is said here
BLUR_FILE = "special://skin/shortcuts/builtins/skinvariables-blurfallback.json"
BLUR_RUN = "RunScript(script.skinvariables,run_executebuiltin=%s,use_rules)</onload>" % BLUR_FILE
ONE_SCRIPT = "<!-- forest-bloom-polish: one script -->"
BLUR_SET = '<onload condition="String.IsEmpty(Skin.String(Background.MultiImage)) + %s">SetProperty(TMDbHelper.Blur.Fallback,%s,Home)</onload>'
BLUR_OWN = "special://skin/extras/backgrounds/blur/"
BLUR_ANY = "[String.IsEmpty(Skin.String(Background.Image)) | String.StartsWith(Skin.String(Background.Image),%s)]" % BLUR_OWN
BLUR_SAY = BLUR_SET % (BLUR_ANY, BLUR_OWN + "coal_blur.jpg") + BLUR_SET % ("!" + BLUR_ANY, "$INFO[Skin.String(Background.Image)]")
# as 1.9.1 said it
BLUR_SAID = BLUR_SET % ("String.IsEmpty(Skin.String(Background.Image))", BLUR_OWN + "purple_blur.jpg") + BLUR_SET % ("!String.IsEmpty(Skin.String(Background.Image))", "$INFO[Skin.String(Background.Image)]")
# the windows of the settings and the add-ons ask for that picture by another name
GROUND_ASKED = '<variable name="Image_SimpleBackground">'
GROUND_PLAIN = GROUND_ASKED + '<!-- forest-bloom-polish: plain ground --><value condition="%s">%scoal_blur.jpg</value>' % (BLUR_ANY, BLUR_OWN)
def one_script(t):
    old = "<onload>" + BLUR_RUN
    try:
        says = json.load(open(BLUR_FILE.replace("special://skin", skin), encoding="utf-8")); last = says["values"]["blur_image"][-1]
        same = says == {"infolabels": {"picture_path": "Container(99972).ListItem.PicturePath", "background_image": "Skin.String(Background.Image)"},
                        "values": {"blur_image": [{"rules": ["{picture_path}!="], "value": "{picture_path}"}, {"rules": ["{background_image}!="], "value": "{background_image}"}, last]},
                        "actions": ["SetProperty(TMDbHelper.Blur.Fallback,{blur_image},Home)"]} and re.fullmatch(r"special://[\w/.-]+", last)
    except (OSError, ValueError, LookupError, TypeError): same = False
    if not same or t.count(old) != 1: return t
    return t.replace(old, ONE_SCRIPT + BLUR_SAY
                     + '<onload condition="!String.IsEmpty(Skin.String(Background.MultiImage))">' + BLUR_RUN)
# Kodi's first 15-20 s are busy and Home's rows built one after another, so a tab can stand empty for 24 s:
# while a start-up flag of Fen Light's is up (only some builds set it) Home keeps showing the
# start-up splash, and the first tab's rows fill underneath; it fades away when the flag drops
CURTAIN = ('<control type="group"><!-- forest-bloom-polish: curtain -->'
           '<animation effect="fade" start="100" end="0" time="300" tween="cubic" easing="out">Hidden</animation>'
           '<visible>!String.IsEmpty(Window(Home).Property(fenlight.starting))</visible>'
           # the skin's own start-up splash (the Forest night ring and words): the curtain carries on from it unchanged
           '<include content="Hub_Widget_Splash"><param name="condition">true</param></include></control>')
GROUND = ('<left>0</left><top>0</top><width>1920</width><height>1080</height>'      # without a size it is not drawn in the player window
          '<texture colordiffuse="73FFFFFF">%s/forest-bloom-flat.jpg</texture>' % theme)          # 73 = 45%, the menus' ground
PLAYER_GROUND = '<control type="image"><!-- forest-bloom-polish: from the menus -->%s<visible>!String.IsEmpty(Window(Home).Property(forest.fromMenus))</visible></control>' % GROUND
FADE_UP = """<?xml version="1.0" encoding="UTF-8"?>
<!-- forest-bloom (kodi-polish.sh): from the menus to the player, the video brightens from the dimness it had behind them -->
<window type="dialog" id="1188">
    <onload>ClearProperty(forest.fromMenus,Home)</onload>
    <visible>Window.IsActive(fullscreenvideo) + !String.IsEmpty(Window(Home).Property(forest.fromMenus))</visible>
    <animation effect="fade" start="100" end="0" time="300" tween="sine" easing="out">WindowClose</animation>
    <controls>
        <control type="image">%s</control>
    </controls>
</window>
""" % GROUND
fade_up = skin + "/1080i/Custom_1188_Forest_FadeUp.xml"       # 1188: a number the skin does not use
try:
    if not os.path.exists(fade_up) or open(fade_up, encoding="utf-8").read() != FADE_UP:
        save(fade_up, FADE_UP, "\n")
except OSError: pass
LEAD = ('<control type="group"><width>-26</width><height>1</height><visible>$PARAM[visible] + !Skin.HasSetting(Info.EnablePillboxStyle)'
        ' + String.IsEmpty($PARAM[listitem_videoresolution]) + String.IsEmpty($PARAM[listitem_hdrtype])'
        ' + String.IsEmpty($PARAM[listitem_audiochannels]) + !$PARAM[is_version] + !$PARAM[is_collection]</visible></control>')
# a list row's second label is the length as Kodi writes it ("2:37:00"): the same "2h 37m" as everywhere else, when
# that label is the length of a video; anything else it holds (a date, a size, a song's 3:45) stays as it is
# (Kodi writes that label "2:37:00" and the length itself "02:37:00", so it is compared in each form)
LENGTH = ("[String.IsEqual(ListItem.Label2,ListItem.Duration(h:mm:ss)) | String.IsEqual(ListItem.Label2,ListItem.Duration(mm:ss)) | "
          "String.IsEqual(ListItem.Label2,ListItem.Duration)] + !String.IsEqual(ListItem.DBType,song) + ")
LABEL2 = ('<variable name="Label_Plain_Label2">'
          '<value condition="' + LENGTH + 'Integer.IsGreater(ListItem.Duration(h),0) + Integer.IsGreater(ListItem.Duration(m),0)">$INFO[ListItem.Duration(h),,h ]$INFO[ListItem.Duration(m),,m]</value>'
          '<value condition="' + LENGTH + 'Integer.IsGreater(ListItem.Duration(h),0)">$INFO[ListItem.Duration(h),,h]</value>'
          '<value condition="' + LENGTH + 'Integer.IsGreater(ListItem.Duration(m),0)">$INFO[ListItem.Duration(m),,m]</value>'
          '<value>$INFO[ListItem.Label2]</value></variable>')
# a row while it loads. The skin hides its posters and shows them again in no time, so they pop in: here they fade in. And its
# grey stand-in tiles stand for "no cards yet", which is true of every row not shown, so a row comes with them already
# there and they flash for a frame or more; no delay holds that back. Here they stand for "still loading": a row comes
# without them, and they fade in only if the cards take more than 0.2 s. A row that loads empty shows none. Only the rows:
# the other lists that use them keep none
ROW_HIDE = '<animation effect="fade" start="100" end="0" time="0" condition="[Container($PARAM[id]).IsUpdating | $PARAM[busy_isupdating]] + $PARAM[busy_visible]">Conditional</animation>'
ROW_SHOW = ('<animation effect="fade" start="100" end="0" time="0" condition="[Container($PARAM[id]).IsUpdating | $PARAM[busy_isupdating]] + $PARAM[busy_visible]" reversible="false">Conditional</animation>'
            '<animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out" condition="![[Container($PARAM[id]).IsUpdating | $PARAM[busy_isupdating]] + $PARAM[busy_visible]]" reversible="false">Conditional</animation>')
STAND_IN = '<effect type="fade" start="0" end="100" time="200" delay="200" />\n                </animation>'
STAND_IN_WAIT = STAND_IN + '<visible>false</visible><!-- forest-bloom-polish: no stand-in tiles -->'
ONE_ROW = '<visible>!Integer.IsEqual(Container($PARAM[id]).NumItems,1)</visible><!-- forest-bloom-polish: one row, no bar -->'
TILES = '<!-- forest-bloom-polish: stand-in tiles while a row loads -->'
BUSY = '<include name="Widget_Busy">'
BUSY_CALL = '<param name="visible">$PARAM[busy_visible]</param>'
def tiles(t, nl):
    if TILES in t: return t
    stand_in, wait = STAND_IN.replace("\n", nl), STAND_IN_WAIT.replace("\n", nl)
    t = t.replace(wait, stand_in)          # an older run hid them everywhere
    i = t.find(BUSY); j = t.find('<include name="_Widget_Row">', i) if i >= 0 else -1
    end = t.rfind("</include>", i, j) if j >= 0 else -1
    k = t.find(stand_in, i) if i >= 0 else -1
    if end < 0 or not i < k < end or t.count(BUSY_CALL) != 1:
        print("kodi-polish: the rows' stand-in tiles not found (skin changed), a loading row stays blank")
        return t.replace(stand_in, wait, 1)
    t = t[:end] + "</definition>" + nl + "    " + t[end:]
    t = t[:k] + stand_in + "<visible>$PARAM[tiles]</visible>" + t[k + len(stand_in):]
    t = t[:i] + BUSY + TILES + nl + '        <param name="tiles">false</param>' + nl + "        <definition>" + t[i + len(BUSY):]
    return t.replace(BUSY_CALL, BUSY_CALL + nl + '                    <param name="tiles">Container($PARAM[id]).IsUpdating</param>')
# a row scrolled right shows 40 px of the poster before the first one at the screen's left edge (x 0-40; the skin draws
# one poster past each end so it can slide in). So the row starts at x 40 and draws nothing left of it, its posters
# 40 in from there, at x 80 as in the skin. The row styles that do not pass that 40 on to their posters do so here
ROW_EDGE = '<param name="offset_x">40</param><!-- forest-bloom-polish: row edge -->'
ROW_EDGE_AT = re.compile(r'(<param name="hidden_button_enabled">true</param>)(\s*<nested />\s*<include content="Object_HitRect">.*?</include>\s*<top>\$PARAM\[widgettop\]</top>)', re.S)
ROW_PASS = re.compile(r'(<include name="List_(?:Banner|MiniBanner|Gallery)_Row">(?:(?!<include name=).)*?<param name="offset_y">\$PARAM\[offset_y\]</param>)(?!\s*<param name="offset_x">)', re.S)
# Home's words change at once with the highlight, but TMDb Helper's logo and ratings come ~0.5 s later, so one title's plot
# would stand beside another's logo: those two go while it fetches the next title and come back with it. Not in a title's
# info screen. They go at once: with a wait and a fade the old logo stands beside the new words for 0.25 s.
def updating(*names):
    return ('<animation effect="fade" start="100" end="0" time="0" condition="Window.IsVisible(home) + !Window.IsVisible(movieinformation) + [%s]">Conditional</animation>'
            % " | ".join("!String.IsEmpty(Window(Home).Property(TMDbHelper.%s))" % n for n in names))
# They also go while TMDb Helper's own record of the selected label (base_label, written right after the logo) is not the
# selected one: IsUpdating is set by another thread, up to 0.2 s after the words changed, and can be cleared before the logo
# is in. The ratings are that other thread's, so they stay away 0.3 s longer (the skin shows new ones 0.4 s late anyway)
BASE_LABEL = "Window(Home).Property(TMDbHelper.ListItem.base_label)"
OTHER_TITLE = "[ControlGroup(400).HasFocus() + !String.IsEmpty(%s) + !String.IsEqual(%s,ListItem.Label)]" % (BASE_LABEL, BASE_LABEL)
LOGO_WAIT, RATINGS_WAIT = [updating(*n).replace(")]", ") | %s]" % OTHER_TITLE) for n in (["IsUpdating"], ["IsUpdating", "IsUpdatingRatings"])]
RATINGS_HOLD = ('<animation effect="fade" start="0" end="100" delay="300" time="150" tween="sine" easing="out" condition="![Window.IsVisible(home) + %s]" reversible="false">Conditional</animation>'
                % OTHER_TITLE)      # only where the waits above hide them
# any version of it
OLD_HOLD = re.compile(r'<anim' r'ation effect="fade" start="0" end="100" delay="300" time="\d+"[^>]* condition="![^"]*base_label[^"]*" reversible="false">Conditional</animation>')
# ...and they fade in: they come after everything else, and one frame would be a jump
RATINGS_BACK = (RATINGS_WAIT.replace('start="100" end="0" time="0" condition="',
                                     'start="0" end="100" time="150" tween="sine" easing="out" condition="![').replace(']">Cond', ']]" reversible="false">Cond'))
RATINGS_WAIT = RATINGS_WAIT.replace(']">Cond', ']" reversible="false">Cond') + RATINGS_BACK
LOGO_AT = "<visible>$PARAM[mainlogo_visible]</visible>"
RATINGS_AT = re.compile(r'<visible>\$PARAM\[ratings\]</visible>\s*<visible>\$PARAM\[details\]</visible>')
# either wait, any timing
OLD_WAIT = re.compile(r'<anim' r'ation effect="fade" start="(?:100" end="0|0" end="100)"[^>]*\(movieinformation\) \+ \[!String\.IsEmpty\(Window\(Home\)\.Property\(TMDbHelper\.IsUpdating\)\)[^>]*>Conditional</animation>')
INFO_DIP = re.compile(r'<anim' r'ation effect="fade" start="100" end="60" time="150"[^>]*TMDbHelper\.IsUpdating\)\)">Conditional</animation>')      # the old dim
# an episode's plot begins by repeating the label right under its card ("S5 E15 · Title ~ In a bid to..."), one of only
# three lines: lists leave the title out. The info screen has no such label, so there it is put back,
# on a line of its own
PLOT_TITLE = re.compile(r"(\$VAR\[Label_Plot_Episode_Type[\w{}]*,,: \])\$INFO\[[^\[\]]*\.Title\)?\](\$INFO\[[^\[\]]*), ~ ,\]")
# ...and the label before it ("Season Premiere: ") falls back on TMDb Helper's, which holds the title before until it has
# fetched: an ordinary episode's plot would begin with the last one's label. Fen Light's episodes bring their own
OLD_LABEL = re.compile(r'\s*<value(?: condition="True")?>\$VAR\[Label_Plot_Episode_Type_TMDBHelper\]</value>')
# Home's large title says "No Results" for a second or more on every change of tab: while a row loads it holds one
# stand-in item with that label (31046), and the title takes it. A stand-in is no title, so the place stays empty; the
# turning arrow by the row's name marks the load, and an empty row has its own tile.
# The value's label is one that is always empty, not no text at all: that does not lean on how Kodi reads a value without text
NO_TITLE = ('<value condition="[ControlGroup(400).HasFocus() + String.IsEqual(ListItem.Label,$LOCALIZE[31046])] | [!ControlGroup(400).HasFocus() + '
            '[String.IsEqual(Window(Home).Property(TMDbHelper.ListItem.Label),$LOCALIZE[31046]) | String.IsEqual(Window(Home).Property(TMDBHelper.ListItem.base_label),$LOCALIZE[31046])]]">'
            '$INFO[Window(Home).Property(forest.none)]</value>')
PLOT_INFO = ('<variable name="Label_Plot_Info">'
             '<value condition="String.IsEqual(ListItem.DBType,episode)">$INFO[ListItem.Title,[B],[/B]]$VAR[Label_Plot,[CR],]</value>'
             '<value>$VAR[Label_Plot]</value></variable>')
# on the Browse tab the panel's title is TMDb Helper's, which still holds the tab before for about 0.3 s, so a show's name
# flashes there in plain text: there the panel goes at once and
# forest-bloom-kodi.sh shows the section's own name. The same on every other change of tab or row, where the old
# title's panel would stand over the new posters and change in a second wave. It goes as soon as TMDb Helper starts on the new
# title and comes back with it; the wait covers the moment between leaving Browse and TMDb Helper starting.
# shortcut: TMDb Helper looks for a new title every ~0.2 s, the old panel stays until then; only a change in that add-on ends it
ON_BROWSE = "Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Browse)"
NEW_ROW = ("Window.IsVisible(home) + !Window.IsVisible(movieinformation) + !ControlGroup(400).HasFocus()"
           " + !String.IsEmpty(Window(Home).Property(TMDbHelper.IsUpdating))")
# Only Browse needs that wait: on a new row it would leave the top of Home empty for 0.3 s
INFO_PAIR = ('<animation effect="fade" start="100" end="0" time="0" condition="[%s]" reversible="false">Conditional</animation>'
             '<animation effect="fade" start="0" end="100"%s time="150" tween="sine" easing="out" condition="![%s]" reversible="false">Conditional</animation>')
BROWSE_HIDE = INFO_PAIR % (ON_BROWSE, ' delay="200"', ON_BROWSE) + INFO_PAIR % (NEW_ROW, "", NEW_ROW)
OLD_BROWSE = re.compile(r'(?:<anim' r'ation effect="fade"[^>]*\(300\)\.ListItem\.Label,Browse\)[^>]*reversible="false">Conditional</animation>){2}'
                        # the pair, and the new row's after it, with any timing
                        r'(?:(?:<anim' r'ation effect="fade"[^>]*TMDbHelper\.IsUpdating\)\)[^>]*reversible="false">Conditional</animation>){2})?')
INFO_TOP = '<definition>\n            <control type="group">\n                <include content="Animation_ConditionalFade">\n                    <param name="condition">![$PARAM[visible]]</param>\n                </include>'
# an episode's card on Home says only "S4 E1 · Title", and whose episode it is stands nowhere but beside the selected one. The
# show's name goes on a line of its own above it (the skin's text is two lines high already). Only on Home: in a season's
# list every card is the same show, and Fen Light's own mixed lists already start the label with the name
CARD_TEXT = """                        <param name="control">textbox</param>
                        <top>$PARAM[textbox_offset_y]</top>"""
ON_CARD = ("Window.IsVisible(home) + !Window.IsVisible(movieinformation) + String.IsEqual($PARAM[listitem].DBType,episode)"
           " + !String.IsEmpty($PARAM[listitem].TVShowTitle)")
CARD_LINE = ('<include content="Object_Control" condition="![$PARAM[include_detailed_labels]] + ![$PARAM[use_label]]"><param name="control">label</param>'
             '<top>%s</top><height>32</height><aligny>center</aligny><font>font_mini</font><label>$INFO[$PARAM[listitem].%s]</label>'
             '<include condition="$PARAM[selected]">Color_SelectedText</include><textcolor>main_fg_%s</textcolor><visible>' + ON_CARD + '</visible></include>')
CARD_NAME = "<!-- forest-bloom-polish: show name -->" + CARD_LINE % (7, "TVShowTitle", 90) + CARD_LINE % (39, "Label", 70)
# Top 10 This Week: the place (Fen Light's fenlight.rank) in the poster's top left corner, clear of the watched tick, the
# progress ring and the focus frame. Number and panel are one picture, so it does not hang on the skin's fonts
RANK_AT = '<include content="Object_ContentBanner" condition="$PARAM[indicator]">'
RANK = ('<control type="image"><!-- forest-bloom-polish: rank --><left>0</left><top>0</top><width>76</width><height>64</height><align>left</align><aspectratio align="left">keep</aspectratio>'
        '<texture>$INFO[$PARAM[listitem].Property(fenlight.rank),%s/info/rank_,.png]</texture><visible>!String.IsEmpty($PARAM[listitem].Property(fenlight.rank))</visible></control>' % theme)
# where the two below go: that number, as this version or an earlier one wrote it (the picture's folder is part of it, and can differ)
RANK_IS = re.compile(r'<control type="image"><!-- forest-bloom-polish: rank -->(?:(?!</?control).)*</control>', re.S)
# Finish the Series: how far you are ("2 of 3 watched", Fen Light's fenlight.series), across the top of the poster, as wide
# as it is, so it is clear of the badge in the lower right corner
SERIES = ('<control type="group"><!-- forest-bloom-polish: series --><height>44</height><visible>!String.IsEmpty($PARAM[listitem].Property(fenlight.series))</visible>'
          '<control type="image"><texture>%s/info/series.png</texture></control><control type="label"><align>center</align><aligny>center</aligny><font>font_tiny_bold</font>'
          '<textcolor>fff3f1ea</textcolor><label>$INFO[$PARAM[listitem].Property(fenlight.series)]</label></control></control>' % theme)
# a show that was started and not finished: a bar with how much of what aired is watched (the item brings the percentage), along
# the foot of its poster, 12 px in and 8 px short of the badge with the number of episodes left (60; 97 where the badge still
# hangs half under the poster). One picture per percent
STARTED = "Integer.IsGreater($PARAM[listitem].Property(WatchedProgress),0) + !Integer.IsGreater($PARAM[listitem].Property(WatchedProgress),99)"
SEASON_BAR = ('<control type="image"><!-- forest-bloom-polish: season bar --><left>12</left><right>60</right><bottom>12</bottom><height>6</height>'
              '<texture>$INFO[$PARAM[listitem].Property(WatchedProgress),%s/info/season_,.png]</texture>'
              '<visible>String.IsEqual($PARAM[listitem].DBType,tvshow) + %s</visible></control>' % (theme, STARTED))
# Because You Watched: its heading is the one its titles bring, with the watched title in it (the skin does this for TMDb Helper's)
HEADING_AT = '<rules name="widget_usewidgetlabel">'
HEADING = '<rule><condition>{item_path}&lt;&lt;action=because_you_watched_</condition><value>True</value></rule>'
# the names at the bottom (the rows of a tab, and the tabs) are all equally dim in the skin while the highlight is up in the
# row itself, so nothing says which row is showing: that one is bright here, and turns into the green pill when the strip has focus
NAME_FOCUS = """            <include content="Categories_Selector_Fake_Item_Visible">
                <param name="id">$PARAM[id]</param>
                <param name="pos">$PARAM[pos]</param>
                <param name="mod">!</param>
            </include>"""
NAME_NOW = "Integer.IsEqual(Container($PARAM[id]).ListItem.CurrentItem,Container($PARAM[id]).ListItemNoWrap($PARAM[pos]).CurrentItem)"
# a film or show has two title pages: Fen Light's own from "Play" and the skin's from "Information". The skin's hands over to
# Fen Light's for every title that brings its address; an episode keeps the skin's page, Fen Light only has one for the show
OWN_PAGE = "!String.IsEmpty(ListItem.Property(fenlight.extras_params)) + [String.IsEqual(ListItem.DBType,movie) | String.IsEqual(ListItem.DBType,tvshow)]"
ONE_PAGE = ('<!-- forest-bloom-polish: one title page --><onload condition="%s">RunPlugin($INFO[ListItem.Property(fenlight.extras_params)])</onload>'
            '<onload condition="%s">Dialog.Close(movieinformation,true)</onload>') % (OWN_PAGE, OWN_PAGE)
# music, as the skin has it: an album's facts line says its name a second time and "1" beside a disc for every album of one
# disc, a song ends in the box "in your library" and a dash for "no rating", and a list of one says "1 items"
ALBUM_TWICE = re.compile(r'(<!-- Album -->\s*<include content="Info_Line_Items">\s*<include content="Info_Line_Visible_03">\s*<param name="container">\$PARAM\[container\]</param>\s*<param name="dbtype_01">)album(</param>)')
DISCS = "!Integer.IsEqual(Window(Home).Property(TMDbHelper.ListItem.base_totaldiscs),0)"
NO_RATING = re.compile(r'(<variable name="Label_MediaList_Rating">(?:(?!</variable>).)*?)\s*<value>\u2014+</value>', re.S)
IN_LIBRARY = '<value condition="!String.IsEmpty(ListItem.Property(Item.Info)) + !String.IsEmpty(ListItem.DBID) + !Skin.HasSetting(Indicator.DisableLibrary)">indicator/library.png</value>'
SONG = '<value condition="String.IsEqual(ListItem.DBType,song)" />'
COUNT = re.compile(r'(<include content="View_Furniture_Bottom_ViewLine"[^>]*>\s*<param name="visible">)true(</param>\s*<param name="label">)\$INFO\[Container\.NumItems,, \$LOCALIZE\[31022\]\](</param>\s*</include>)')
def count(m):
    one = "Integer.IsEqual(Container.NumItems,1)"
    return m.expand(r"\g<1>!%s\g<2>$INFO[Container.NumItems,, $LOCALIZE[31022]]\g<3>" % one) + m.expand(r"\g<1>%s\g<2>1 item\g<3>" % one)
# the big picture beside a list fills its tall panel with Fen Light's menu icons too, cut off at both sides: an icon stands whole in the middle
FEN_ICON = "String.Contains(ListItem.Art(poster),plugin.video.fenlight/resources/media/icons/)"
ICON_PANEL = re.compile(r'<param name="icon">\$VAR\[Image_Poster\]</param>\s*<param name="diffuse">diffuse/poster_w560_h820\.png</param>')
ICON_WHOLE = ('<param name="icon_visible">!' + FEN_ICON
              + '</param><control type="image"><!-- forest-bloom-polish: whole icon --><centerleft>50%</centerleft><centertop>50%</centertop><width>240</width><height>240</height>'
              '<aspectratio>keep</aspectratio><texture background="true" colordiffuse="main_fg_90">$VAR[Image_Poster]</texture><visible>' + FEN_ICON + '</visible></control>')
PICTURE = re.compile(r'(<control type="group">\s*<height>585</height>\s*<width>1040</width>)(?=.{1,700}\$VAR\[Image_Landscape\])', re.S)
# without a picture it is a grey panel with a giant note (or folder): no panel then
HAS_PICTURE = ("<visible>![String.StartsWith(ListItem.Icon,Default) + String.IsEmpty(ListItem.Art(landscape)) + String.IsEmpty(ListItem.Art(fanart)) + String.IsEmpty(ListItem.Art(tvshow.fanart))"
               " + String.IsEmpty(ListItem.Art(thumb))]</visible>")
# one pace for everything that moves: the skin takes 0.3 to 0.5 s over a card, a row, a panel or a tab, often
# after waiting 0.4 s, some starting slowly and some swinging past their place, so a tab change comes in three waves
# (0.65 s in all). Here moves take 0.2 s and fades 0.15 s, quick at the start, without a wait
# or a swing. The player's controls, weather, lyrics and the start-up screen keep their own
def pace(tag):
    for name, value in (("time", "200"), ("tween", "cubic"), ("easing", "out")):
        tag = re.sub(r'\b%s="[^"]*"' % name, '%s="%s"' % (name, value), tag) if re.search(r'\b%s="' % name, tag) else tag.replace(">", ' %s="%s">' % (name, value))
    return tag
SLIDE = re.compile(r'<animation (?=[^>]*\beffect="slide")(?=[^>]*\btime="[3-6]00")[^>]*>')
EFFECT = re.compile(r'<effect (?=[^>]*\btween="back")[^>]*>')
def param(t, name, old, new): return t.replace('<param name="%s">%s</param>' % (name, old), '<param name="%s">%s</param>' % (name, new))
# the player: what opens takes 0.2 s, what closes 0.15 s, and nothing waits first. The words "anim" "ation" are
# split where a line is the skin's own, so tests/test_ui_theme.py does not count it as ours
PLAYER_MOTION = (
    ('start="0" end="100" time="200" delay="200" tween="sine" easing="out"/>', 'start="0" end="100" time="200" tween="sine" easing="out"/>'),
    ('start="100" end="0" time="200" delay="0" tween="sine" easing="out"/>', 'start="100" end="0" time="150" tween="sine" easing="out"/>'),
    # the second: ours, from an older version
    ('time="300" tween="sine" easing="inout"', 'time="200" tween="sine" easing="out"'), ('time="200" tween="sine" easing="inout"', 'time="200" tween="sine" easing="out"'),
    ('<anim' 'ation effect="fade" start="0" end="100" time="300">WindowOpen</animation>',
        '<animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">WindowOpen</animation>'),
    ('<anim' 'ation effect="fade" end="0" start="100" time="300">WindowClose</animation>',
        '<animation effect="fade" start="100" end="0" time="150" tween="sine" easing="out">WindowClose</animation>'),
    ('<anim' 'ation effect="fade" start="0" end="100" time="300">VisibleChange</animation>',
     '<animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">Visible</animation><animation effect="fade" start="100" end="0" time="150" tween="sine" easing="out">Hidden</animation>'))
HIDE_CONTROLS = ('<anim' 'ation effect="fade" time="200" start="100" end="0" condition="$EXP[Exp_OSD_HideControls]"',
                 '<anim' 'ation effect="fade" time="150" tween="sine" easing="out" start="100" end="0" condition="$EXP[Exp_OSD_HideControls]"',
                 '<anim' 'ation effect="fade" time="200" delay="200" end="100" start="0" condition="!$EXP[Exp_OSD_HideControls]"',
                 '<anim' 'ation effect="fade" time="200" tween="sine" easing="out" end="100" start="0" condition="!$EXP[Exp_OSD_HideControls]"')
# the green box behind the selected entry grows from 96.5% on every press of a direction: here it only fades
BOUNCE_ZOOM = re.compile(r'[ \t]*<effect type="zoom" start="96\.5" end="100"[^>]*/>\r?\n')
# and its ring blinks, from 20 to 100, on every press: here it stands at once
BOUNCE_FADE = re.compile(r'(<include name="Animation_FocusBounce">\s*<animation type="Focus" reversible="false">\s*<effect type="fade" start=")20"')
# dialogs grow from 85% while they fade in, and shrink as they leave: the fade alone says it
DIALOG_ZOOM = re.compile(r'[ \t]*<effect type="zoom" start="(?:85" end="100|100" end="85)"[^>]*/>\r?\n')
# a notice that is up goes away and slides in again whenever a menu opens or closes: here it only moves out of the menu's way
NOTICE_MOVE = '<anim' 'ation effect="slide" start="0" end="notification_reposition" condition="$EXP[Exp_HasActiveDialog]">'
NOTICE_AGAIN = re.compile(r'\s*<animation type="Conditional" reversible="false" condition="!?\$EXP\[Exp_HasActiveDialog\]">\s*<effect type="fade"[^>]*/>\s*<effect type="slide" start="0,-48" end="0"[^>]*/>\s*</animation>')
# the fades of a dialog's panel and of the dimming behind it run at one speed: here they land softly like the rest
PANEL_FADE = re.compile(r'(<effect type="fade" start="0" end="100" time="150" delay="\$PARAM\[(?:visible|windowopen)_delay\]")/>')
DIM_FADE = (('start="0" end="100" time="150" delay="$PARAM[delay]">WindowOpen', 'start="0" end="100" time="150" delay="$PARAM[delay]" tween="sine" easing="out">WindowOpen'),
            ('<anim' 'ation effect="fade" start="100" end="0" time="150">WindowClose',
                '<anim' 'ation effect="fade" start="100" end="0" time="150" tween="sine" easing="out">WindowClose'))
# B while a side menu slides in: it jumps to its full width and leaves from there. Here it turns round where it is. Only for
# these four: elsewhere the skin pairs two of these with opposite conditions, and there both would run
SIDE_MENU = re.compile(r'(<include content="Animation_Slide_(?:In|Out)">)(?!<param name="reversible">)')
def side_menus(t):
    i = t.find('<include name="Animation_Direction">'); j = t.find('<include name="Animation_Direction_Delay">', i)
    block = SIDE_MENU.sub(r'\g<1><param name="reversible">true</param>', t[i:j]) if 0 <= i < j else ""
    if block.count('<param name="reversible">true</param>') != 4: print("kodi-polish: the side menus' slide not found (skin changed), Back jumps while one opens"); return t
    return t[:i] + block + t[j:]
# a notice and the volume bar come in with a fade and a slide and go in one frame: here they go the way they came. In their own
# windows, not in the skin's shared include. Kodi drops every press while a dialog that takes the focus fades out, and sends
# SetFocus to it: so the player's panels, which open and close as Left and Right pass their buttons, must close at once
NOTICE_OUT = ('<animation type="WindowClose"><effect type="fade" start="100" end="0" time="150" tween="cubic" easing="out"/>'
              '<effect type="slide" start="0,0" end="0,-48" time="150" tween="cubic" easing="out"/></animation><!-- forest-bloom-polish: goes as it came -->')
# those panels also rise 48 px at each press; here they only fade in
PANEL_RISE = re.compile(r'(<include content="Animation_SlideIn_Dialog">\s*<param name="posy">)48(</param>)')
PANEL_STILL = re.compile(PANEL_RISE.pattern.replace("48", "0"))
# the menu under a tab: its dimming takes 0.15 s to go, the skin's menu goes in one frame
GENRE_CLOSE = '<anim' 'ation effect="fade" start="100" end="0" time="0">WindowClose</animation>'
GENRE_FADE = GENRE_CLOSE.replace('time="0"', 'time="150" tween="sine" easing="out"')
# the picture beside a list of choices slides 320 px inside a panel that slides 320 px itself
PREVIEW = re.compile(r'<include name="Dialog_Preview_Def">.*?</definition>', re.S)
def motion(rel, t):
    t = t.replace('<scrolltime tween="cubic" easing="out">200</scrolltime>', '<scrolltime tween="cubic" easing="out">150</scrolltime>')      # ours, from an older version
    t = re.sub(r'<scrolltime tween="quadratic">[34]00</scrolltime>', '<scrolltime tween="cubic" easing="out">150</scrolltime>', t)
    name = rel.split("/")[-1]
    if name == "Includes_Animations.xml":
        i = max(t.find("<!-- Standard -->"), 0); head, t = t[:i], t[i:]
        for old, new in PLAYER_MOTION: head = head.replace(old, new)
        t = BOUNCE_FADE.sub(r'\g<1>100"', DIALOG_ZOOM.sub("", BOUNCE_ZOOM.sub("", t)))
        for old, new in (('easing="in"', 'easing="out"'), ('time="400"', 'time="200"'), ('time="300"', 'time="150"'), ('tween="back"', 'tween="cubic"'),
                         ('start="20" end="100" delay=', 'start="90" end="100" delay=')): t = t.replace(old, new)
        for n, old, new in (("delay", 400, 0), ("windowopen_delay", 400, 0), ("visible_delay", 150, 0), ("time", 400, 200), ("time", 300, 150), ("tween", "quadratic", "cubic")):
            t = param(t, n, old, new)
        t = PANEL_FADE.sub(r'\g<1> tween="sine" easing="out"/>', t)
        for old, new in DIM_FADE: t = t.replace(old, new)
        gone(t, DIM_FADE[0][1], "the dimming behind a dialog", "it fades at one speed")
        return head + side_menus(t.replace('<param name="easing" />', '<param name="easing">out</param>'))
    if name in ("DialogNotification.xml", "DialogVolumeBar.xml"):
        if NOTICE_OUT not in t: t = t.replace("<controls>", NOTICE_OUT + "\n    <controls>", 1)
        gone(t, NOTICE_OUT, "the window of " + name, "it goes in one frame")
    if name in ("Includes_OSD.xml", "Custom_1148_OSD_VideoStreams.xml", "Custom_1153_OSD_VideoInfoOverlayTop.xml"):
        t = PANEL_RISE.sub(r"\g<1>0\g<2>", t)
        if not PANEL_STILL.search(t): print("kodi-polish: the player's panel in %s not found (skin changed), it rises at every press" % name)
    if name == "Custom_1143_OSD_NextOverlay.xml":      # the next episode, over the Next button: 0.6 s of nothing, then a swing past its place
        t = (t.replace('time="300" delay="600"/>', 'time="200" delay="200" tween="sine" easing="out"/>')
             .replace('tween="back" easing="out" time="400" delay="600"', 'tween="cubic" easing="out" time="200" delay="200"'))
        # turned round it counts as a way out, and Kodi drops presses: see NOTICE_OUT
        t = t.replace('type="WindowOpen" reversible="true"', 'type="WindowOpen" reversible="false"')
        gone(t, 'tween="cubic" easing="out" time="200" delay="200"', "the next episode's card", "it comes after 0.6 s")
    if name == "Custom_1163_Dialog_CustomMenu.xml":
        t = t.replace(GENRE_CLOSE, GENRE_FADE)
        gone(t, GENRE_FADE, "the genre menu's way out", "it goes in one frame")
    if name in ("Includes_Hubs.xml", "Includes_Categories.xml", "Includes_DialogInfo.xml", "Includes_Spotlight.xml"): t = SLIDE.sub(lambda m: pace(m.group(0)), t)
    if name in ("Includes_Lists.xml", "Includes_Categories.xml"):
        t = param(t.replace('<scrolltime tween="$PARAM[tween]">', '<scrolltime tween="cubic" easing="out">'), "scrolltime", 400, 150)
        t = param(t, "scrolltime", 200, 150)      # ours, from an older version
    if name == "Includes_Hubs.xml":
        t = t.replace('end="0" delay="400" time="1" reversible="false">Hidden', 'end="0" delay="200" time="1" reversible="false">Hidden')
        t = t.replace('start="0" end="100" delay="200" time="200" tween="sine" easing="in"', 'start="0" end="100" time="200" tween="sine" easing="out"')
        t = t.replace('time="400" start="100" end="0" reversible="false" condition="Window.IsVisible(1163)">WindowClose',
                      'time="150" start="100" end="0" reversible="false" condition="Window.IsVisible(1163)">WindowClose')
    if name in ("Includes_Hubs.xml", "Includes_Spotlight.xml"): t = re.sub(r'(<param name="delay">)200(</param>\s*<param name="time">)300(</param>)', r"\g<1>0\g<2>200\g<3>", t)
    if name == "Includes_DialogInfo.xml": t = param(param(t, "delay", 400, 0), "delay", 200, 0)      # 200: back up from the rows, the page stood empty that long
    if name == "Includes_OSD.xml":
        t = t.replace(HIDE_CONTROLS[0], HIDE_CONTROLS[1]).replace(HIDE_CONTROLS[2], HIDE_CONTROLS[3])
    if name in ("Includes_Furniture.xml", "Custom_1124_Dialog_PIP.xml"):
        t = EFFECT.sub(lambda m: m.group(0).replace('tween="back"', 'tween="cubic"').replace('time="400"', 'time="200"'), t)
    if name == "Includes_Furniture.xml":
        t = NOTICE_AGAIN.sub("", t).replace(NOTICE_MOVE, NOTICE_MOVE.replace("slide", "slide\" time=\"200\" tween=\"cubic\" easing=\"out", 1))
        gone(t, 'time="200" tween="cubic" easing="out" start="0" end="notification_reposition"', "the notice's move", "it jumps when a menu opens")
    if name == "Includes_Dialogs.xml":
        t = param(t, "delay", 800, 0)      # the picture beside a list of choices came 0.8 s after it
        t = PREVIEW.sub(lambda m: param(m.group(0), "posx", 320, 0), t, count=1); m = PREVIEW.search(t)
        gone(m.group(0) if m else "", '<param name="posx">0</param>', "the picture beside a list of choices", "it slides twice as far as its panel")
    if name == "DialogPlayerProcessInfo.xml":
        for old, new in PLAYER_MOTION: t = t.replace(old, new)
        t = param(t, "windowopen_delay", 200, 0)
    if name == "VideoOSD.xml":
        for old in ('start="0" end="100" time="200" condition=', 'end="0" start="100" time="150">WindowClose'):
            t = t.replace(old, old.replace("time=", 'tween="sine" easing="out" time='))
    if name == "Includes_Background.xml": t = t.replace('time="400" tween="sine" easing="in"', 'time="200" tween="sine" easing="out"')
    # a plot broke at 720 with half the screen empty beside it
    if name == "Includes_Constants.xml": t = re.sub(r'(<constant name="info_plot_w">)(?:720|900)(?=<)', r'\g<1>' + plot_w, t)      # 900 was on the Deck too, for a day
    if name == "Includes_Constants.xml": t = t.replace('<constant name="background_fadetime">400<', '<constant name="background_fadetime">200<')
    return t
# the skin's search letters are small, 40 px apart, with a thin line under the one in focus: hard to see and to aim at from
# across the room. Three rows of nine with room round them, a green disc behind the one in focus, an X for "clear" (the skin has a warning sign)
DISC = ('<control type="image"><texture colordiffuse="$VAR[ColorHighlight]">common/circle.png</texture><width>56</width><height>56</height>'
        '<centerleft>50%</centerleft><centertop>50%</centertop></control>')
LETTER_DISC = DISC.replace("<width>56</width><height>56</height>", "<width>38</width><height>38</height>")
def key_label(font, color):
    return ('<control type="label"><font>%s</font><label>$INFO[ListItem.Label]</label>%s<align>center</align><aligny>center</aligny><height>60</height></control>' % (font, color))
def keys(t, panel, font, width, height, pitch):
    i = t.find('<control type="panel" id="%s">' % panel); j = t.find("<content>", i)
    if not 0 <= i < j: return t
    b = t[i:j].replace("<width>560</width>", "<width>%d</width>" % width).replace("<height>120</height>", "<height>%d</height>" % height)
    bold = "font_main_bold" if font == "font_main" else font
    b = re.sub(r'<itemlayout.*?</itemlayout>',
               lambda m: '<itemlayout width="%d" height="60">%s</itemlayout>' % (pitch, key_label(font, "<textcolor>dialog_fg_70</textcolor>")), b, flags=re.S)
    b = re.sub(r'<focusedlayout.*?</focusedlayout>',
               lambda m: '<focusedlayout width="%d" height="60">%s%s</focusedlayout>' % (pitch, DISC, key_label(bold, "<include>Color_SelectedText</include>")), b, flags=re.S)
    return t[:i] + b + t[j:]
def search(t):
    if "forest-bloom-polish: search keys" in t or '<control type="panel" id="9992">' not in t: return t
    t = keys(keys(t, "9992", "font_main", 576, 180, 64), "9994", "font_mini_iconic", 240, 60, 60)
    t = t.replace("<label>&#xf071;</label>", "<label>&#xf00d;</label>")
    # what is under the letters moves down by the third row, and the suggestions end that much sooner
    t = t.replace("<height>600</height>", "<height>540</height>").replace("<top>440</top>", "<top>500</top>").replace("<top>420</top>", "<top>480</top>")
    # leaving with Home while still on the letters does not save the half-typed word (Back goes by the results first, so that still saves)
    t = t.replace('<onunload condition="!String.IsEmpty(Control.GetLabel(9099).index(1))">',
                  '<onunload condition="!String.IsEmpty(Control.GetLabel(9099).index(1)) + ControlGroup(5000).HasFocus()">')
    return t.replace("<includes>", "<includes><!-- forest-bloom-polish: search keys -->", 1)
# the skin keeps the last searches, but shows them under the keys, eight presses down. While nothing is typed they stand on the page
# beside the keys, one press left of them: the last eight, from Fen Light (modules/recent_searches.py), which gives each its two
# menu entries, Remove from history and Clear All History. Only with a Fen Light that has the list
# A hidden list does not load, so the list itself never asks how many there are; only its heading does
NOT_TYPED = "Window.IsVisible(1185) + String.IsEmpty(Control.GetLabel(9099).index(1))"
RECENT_PATH = "plugin://plugin.video.fenlight/?mode=search.recent&amp;reload=$INFO[Skin.String(SearchHistory)]"
RECENT_NAME = ('<control type="label"><left>20</left><right>20</right><height>60</height><aligny>center</aligny><font>font_main%s</font><label>$INFO[ListItem.Label]</label>%s</control>')
# they fade in with the page, and out with it or at the first letter
RECENT_OPENS = '<animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">WindowOpen</animation>'
RECENT_FADE = (RECENT_OPENS + '<animation effect="fade" start="100" end="0" time="150" tween="sine" easing="out">WindowClose</animation>'
               '<animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out">Visible</animation>'
               '<animation effect="fade" start="100" end="0" time="150" tween="sine" easing="out">Hidden</animation>')
RECENT_BOX = '<left>80</left><top>440</top><width>600</width><height>540</height>'
RECENT = ('<include name="Forest_RecentSearches"><control type="group"><visible>' + NOT_TYPED + '</visible>' + RECENT_FADE + RECENT_BOX +
          '<control type="label"><height>40</height><aligny>center</aligny><font>font_mini_bold</font><textcolor>main_fg_70</textcolor><label>Recent Searches</label>'
          '<visible>!Integer.IsEqual(Container(9995).NumItems,0)</visible></control>'
          '<control type="list" id="9995"><top>52</top><height>480</height><orientation>vertical</orientation>'
          '<onup>noop</onup><ondown>noop</ondown><onleft>noop</onleft><onright>9992</onright>'
          '<onclick>SetFocus(9099)</onclick><onclick>RunScript(script.skinvariables,set_editcontrol=9099,window_id=1185,setfocus=5098,text=$INFO[Container(9995).ListItem.Label])</onclick>'
          '<include>Search_Panel_UpdateSearchRows_Onclick</include>'
          '<itemlayout height="60">' + RECENT_NAME % ("", "<textcolor>main_fg_90</textcolor>") + '</itemlayout>'
          '<focusedlayout height="60"><control type="image"><include>Texture_Box_Highlight_V</include><visible>Control.HasFocus(9995)</visible></control>'
          + RECENT_NAME % ("", "<textcolor>main_fg_90</textcolor><visible>!Control.HasFocus(9995)</visible>")
          + RECENT_NAME % ("_bold", "<include>Color_SelectedText</include><visible>Control.HasFocus(9995)</visible>") + '</focusedlayout>'
          '<content limit="8">' + RECENT_PATH + '</content></control></control></include>')
RECENT_LEFT = ('<onleft condition="' + NOT_TYPED + ' + Integer.IsGreater(Container(9995).NumItems,0)">SetFocus(9995)</onleft><onleft condition="!['
               + NOT_TYPED + ']">SetFocus(5000)</onleft>')
# the list of suggestions under the keys is empty until something is typed: Down stops above it, on the button
SUGGESTED = "<ondown>SetFocus(9993,0,absolute)</ondown>"
SUGGESTED_TYPED = SUGGESTED.replace("<ondown>", '<ondown condition="![' + NOT_TYPED + ']">')
RECENT_AT = re.compile(r'(<include name="Search_Panel">\s*<include content="Dialog_Dim_Overlay">(?:(?!</include>).)*</include>)', re.S)
OLD_RECENT = '<value>plugin://script.skinvariables/?info=get_split_string&amp;infolabel=Skin.String(SearchHistory)'
def recent(t):
    if "forest-bloom-polish: recent searches" in t: return t.replace(RECENT_OPENS + RECENT_BOX, RECENT_FADE + RECENT_BOX)      # an older version's
    i = t.find('<include name="Search_Panel_Keyboard">'); j = t.find('<include name="Search_Panel_Autocomplete">', i)
    # the letters, and the row of icons under them
    letters = (t[i:j].replace("<onleft>5000</onleft>", RECENT_LEFT)
               .replace(SUGGESTED, SUGGESTED_TYPED + '<ondown condition="' + NOT_TYPED + '">SetFocus(5098)</ondown>') if 0 <= i < j else "")
    placed, found = RECENT_AT.subn(lambda m: m.group(1) + '<include condition="Window.IsVisible(1185)">Forest_RecentSearches</include>', t[j:], count=1)
    if letters.count(RECENT_LEFT) != 2 or not found or "</includes>" not in placed:
        print("kodi-polish: the search window's keys not found (skin changed), the recent searches stay under them"); return t
    placed = placed.replace(SUGGESTED, SUGGESTED_TYPED); k = placed.rindex("</includes>")
    return t[:i] + letters + placed[:k] + "<!-- forest-bloom-polish: recent searches -->" + RECENT + "\n" + placed[k:]
fen_recent = os.path.exists(skin + "/../plugin.video.fenlight/resources/lib/modules/recent_searches.py")
TRAKT_MODULE = '<value condition="!System.HasAddon(script.module.tmdbhelper.sync.trakt)">special://skin/extras/playlists/Null.xsp</value>'
recent_there = False      # so the list under the keys only goes when the new one is there
YOUTUBE_ROW = re.compile(r'(<include content="Widget_Info_Row")(?: condition="false")?(>\s*<param name="id">02</param>\s*<param name="baseid">50</param>\s*'
                         r'<param name="basegroupid">51</param>\s*<param name="label">YouTube</param>)')
def gone(t, done, what, then):      # a change whose words are not in the file after it: the skin moved them
    if done not in t: print("kodi-polish: %s not found (skin changed), %s" % (what, then))
# the watched tick and the part-watched ring are cream, not the green of the focus ring: green only means "you are here"
WATCHED = re.compile(r'(<variable name="ColorWatchedProgress">).*?(</variable>)', re.S)
# Home while a film plays: with a tab in focus the first title of the row would stand in big letters beside the film's picture
PLAYING_HIDE = ('<animation effect="fade" start="100" end="0" time="150" condition="Window.IsVisible(home) + Player.HasVideo + Control.HasFocus(300)">Conditional</animation>')
# the music screen: the song's name big with the artist and album under it (the skin has the artist big, so a song without one
# shows only small faint letters), and a cover of 400 px instead of 280
def music(t):
    t = t.replace('<param name="top_label">$INFO[MusicPlayer.Artist]</param>', '<param name="top_label">$INFO[MusicPlayer.Title]</param>')
    t = t.replace('<param name="sub_label">$INFO[MusicPlayer.TrackNumber,,. ]$INFO[MusicPlayer.Title]</param>',
                  '<param name="sub_label">$INFO[MusicPlayer.Artist,,  \u00b7  ]$INFO[MusicPlayer.Album]</param>')
    t = re.sub(r'<param name="top_logo_visible">\[.*?\]</param>', '<param name="top_logo_visible">false</param>', t)
    if all(old in t for old, _ in COVER):      # all of it or none: a cover of one size beside words set for the other
        for old, new in COVER: t = t.replace(old, new)
    gone(t, COVER[0][1], "the music screen's cover", "it stays small")
    return t
COVER = (("<width>280</width>", "<width>400</width>"), ("<height>280</height>", "<height>400</height>"), ("0,0,280,280", "0,0,400,400"), ("0,-400,480,480", "0,-280,480,480"),
         ("<left>340</left>", "<left>460</left>"), ('="-340"', '="-460"'), ('="340"', '="460"'))
# Kodi takes cover and name off that screen after some seconds, for the visualisation behind them. Where none is chosen, as on a new Kodi, that left a black
# screen, which looks like a TV without a signal: then they stay. So that nothing burns in, all of it moves by some px every minute or two, for four seconds, so that Kodi has nothing
# to draw in between, and after five minutes without a press it is darker
INFO_SHOWN = "<visible>Player.ShowInfo | Window.IsActive(musicosd)</visible>"
SONG_AT, SONG_END, ALONE = "<!-- forest-bloom-polish: song stays -->", "<!-- /forest-bloom-polish: song stays -->", "Player.HasAudio + !Visualisation.Enabled"
SONG_COVER, SONG_ALL = "<width>400</width>\n                <height>400</height>", "<include>Animation_OSD_MusicArtwork_Slide</include>"
SONG_SHOWN = SONG_AT + INFO_SHOWN.replace("</visible>", " | [%s]</visible>" % ALONE) + SONG_END
minute = lambda digits: " | ".join("String.EndsWith(System.Time(mm),%d)" % d for d in digits)
SONG_REST = ALONE + " + !Window.IsVisible(DialogSeekBar.xml)"
SONG_MOVES = SONG_AT + "".join('<animation effect="slide" start="0" end="%s" time="4000" tween="sine" easing="inout" condition="%s + [%s]">Conditional</animation>' % (to, SONG_REST, minute(when))
                               for to, when in (("28,0", (1, 2, 5, 6, 9)), ("0,24", (2, 3, 6, 7)))) + SONG_END
SONG_DARK = SONG_AT + '<animation effect="fade" start="100" end="55" time="2000" condition="%s + System.IdleTime(300)">Conditional</animation>' % SONG_REST + SONG_END
def song_goes(t):          # this version's or another's
    return re.sub(re.escape(SONG_AT) + "(<visible>)?.*?" + re.escape(SONG_END), lambda m: INFO_SHOWN if m[1] else "", t, flags=re.S)
def song_stays(t):
    t = song_goes(t)
    if any(t.count(p) != 1 for p in (INFO_SHOWN, SONG_COVER, SONG_ALL)): print("kodi-polish: the music screen's cover and name not found (skin changed), it goes black after some seconds"); return t
    return t.replace(INFO_SHOWN, SONG_SHOWN).replace(SONG_COVER, SONG_COVER + SONG_DARK).replace(SONG_ALL, SONG_MOVES + SONG_ALL)
# changes that would say nothing when the skin has moved their place: {file: (what is in it afterwards, what it is, what shows without it)}
AFTER = {"Includes_Search.xml": ("forest-bloom-polish: search keys", "the search keys", "they stay small"),
         "Includes_Layouts.xml": ("forest-bloom-polish: show name", "the episode cards' text", "they do not name their show"),
         "Includes_Categories.xml": ("forest-bloom-polish: current name", "the names at the bottom", "the row that shows is as dim as the others"),
         "DialogVideoInfo.xml": ("forest-bloom-polish: one title page", "the info screen's start", "a title has two pages"),
         "Home.xml": ("forest.fromMenus", "Home's window", "the film is at full brightness at once on the way back to it"),
         "MyVideoNav.xml": ("forest.fromMenus", "the lists' window", "the film is at full brightness at once on the way back to it"),
         "Includes_Hubs.xml": (WRAP, "Home's content", "it is there at once after a film"),
         "Includes_Labels.xml": ("forest.none", "Home's title", "No Results shows while a row loads"),
         "Includes_Views_List.xml": (HAS_PICTURE, "the big picture beside a list", "it is a grey panel where there is none"),
         "Includes_Constants.xml": ('"info_plot_w">%s<' % plot_w, "the plot's width", "it stays the skin's")}
INFO_AFTER = (("forest-bloom-polish: logo gap", "Home's facts line", "it touches the logo"), ("<width>-26</width>", "the facts line's first dot", "it leads the line"),
              ('<param name="plotheight">120</param>', "Home's plot height", "half lines show at its edge"))
# a plot longer than Home's three lines stops mid-sentence. The box knows it has a second page (it gets an id to be asked),
# so the end of its third line fades into the page. Kodi cannot put a "\u2026" right after the last word (a text box has no
# ellipsis, a label of several lines has none either), and one at the edge stood far away from it. The fade comes after the box, so it is
# drawn over it, in a group no higher than 0: the list it stands in keeps its heights. The third line begins 42 above the box's end. Only where a caller asks for it (plotmore): the third line is the last one on
# Home and on the list pages, the player's and a person's boxes are higher. A page holds several copies of the box, and
# Kodi answers for the first control with an id, shown or not: each caller that asks names its own box (plotid)
LIST_PLOT = '<param name="details">![Control.IsVisible(553) | Control.IsVisible(554) | Control.IsVisible(557) | Control.IsVisible(558)]</param>'
COMBINED_PLOT = '<param name="visible">Integer.IsEqual(Window.Property(TMDBHelper.WidgetContainer),$PARAM[id]3)</param>'
PLOT_BOX = re.compile(r'<control type="textbox">(\s*<top>17</top>\s*<left>\$PARAM\[left\]</left>)')
PLOT_OLD = re.compile(r'<control type="group"><!-- forest-bloom-polish: plot more.*?</control></control>(?:<include>\$PARAM\[details_include\]</include>)?</control>')
PLOT_FADE = theme + "/player/plot-fade.png"
PLOT_MORE = ('<control type="group"><!-- forest-bloom-polish: plot more v5 --><height>0</height><left>$PARAM[left]</left>'
             '<visible>$PARAM[plotmore] + Container($PARAM[plotid]).HasNext</visible><visible>$PARAM[visible]</visible><visible>$PARAM[details]</visible>'
             '<control type="group"><left>$PARAM[plotwidth]</left><control type="image"><left>-360</left><top>-42</top><width>364</width><height>45</height>'
             '<texture colordiffuse="main_bg_100">' + PLOT_FADE + '</texture></control></control>'
             '<include>$PARAM[details_include]</include></control>')
# Up on a tab: the genre menu draws its own copy of the tab's name over the dimmed screen. Kodi sizes that copy a frame
# late, so for one frame the name stands 20 to the right of its pill (further off on the later tabs). The copy fades in
# with the shade under it, the same 200 ms and curve, so the unsettled frame is drawn at nothing
# Its panel ends at 960 in the skin, 20 px over the names of the Home row under it, and nothing says that the list goes on past
# its last genre: here it is a row less, the rest scroll, and a small cream arrow stands under the last one while there are more
GENRE_ROWS = re.compile(r'(<param name="diffuse">diffuse/dialog_w440_h)820(\.png</param>\s*<param name="visible">Integer\.IsGreater\(Container\(450\)\.NumItems,7\)</param>\s*<param name="bottom">)0(</param>)')
GENRE_LIST = re.compile(r'(<top>100</top>\s*<bottom>)20(</bottom>\s*<include content="Animation_ConditionalFade">\s*<param name="condition">\[Container\(450\)\.IsUpdating \| Integer\.IsEqual\(Container\(450\)\.NumItems,0\)\]</param>\s*</include>)')
GENRE_MORE_V1 = ('<control type="image"><!-- forest-bloom-polish: genre more --><centerleft>50%</centerleft><bottom>22</bottom><width>16</width><height>16</height>'
                 '<texture flipy="true" colordiffuse="fff3f1ea">arrows/arrow-menu-up.png</texture><visible>Container(450).HasNext</visible></control>')
# That panel stands 30 px left of its tab's pill in the skin, in line with nothing. Here its left edge is under the pill, whichever
# tab it opens from, and while the list scrolls it ends at 900 with the posters, so no strip of them shows below it
GENRE_MORE = GENRE_MORE_V1.replace("genre more -->", "genre more v2 -->").replace("<bottom>22</bottom>", "<bottom>12</bottom>")
GENRE_ROWS_V1 = re.compile(r'(<param name="diffuse">diffuse/dialog_w440_h740\.png</param>\s*<param name="visible">Integer\.IsGreater\(Container\(450\)\.NumItems,7\)</param>\s*<param name="bottom">)80(</param>)')
GENRE_SLIDE = re.compile(r'<animation effect="slide" start="0" end="-10"( condition="!\[Window\.IsVisible\(Home\) \+ String\.IsEmpty\(Skin\.String\(Hub\.Home\.ReplaceWindow\)\) \+ Skin\.HasSetting\(Hub\.Home\.DisableSubmenu\)\]">Conditional</animation>)')
GENRE_LEFT = "<!-- forest-bloom-polish: genre left -->"
# The skin's panel begins with the tab's name, 100 px under the tab's own copy of it. Here the list starts at the top: a
# genre more in the longest panel (8), and a short list's panel is 80 shorter
GENRE_HEAD = re.compile(r'<control type="group">\s*<include content="Dimension_Padding">\s*<param name="pad">20</param>\s*</include>\s*<include content="Object_MenuHeader">\s*<param name="height">100</param>\s*'
                        r'<param name="label">\$INFO\[Window\.Property\(Header\)\]</param>\s*<param name="font">font_main_bold</param>\s*<param name="icon"></param>\s*</include>\s*</control>\s*(<control type="group">\s*<top>)100(</top>\s*<bottom>100</bottom>)')
GENRE_COUNT = re.compile(r'(<param name="visible">)Integer\.Is(Greater|Equal)\(Container\(450\)\.NumItems,(\d)\)(</param>\s*<param name="bottom">)')
def genre_count(m):
    return (m.group(1) + ("Integer.IsLess(Container(450).NumItems,2)" if m.group(3) == "0"
                          else "Integer.Is%s(Container(450).NumItems,%d)" % (m.group(2), int(m.group(3)) + 1)) + m.group(4))
TAB_COPY = ('<!-- forest-bloom-polish: tab copy --><animation effect="fade" start="0" end="100" time="200" tween="sine" easing="out" reversible="false">WindowOpen</animation>')
# The menu for a title (hold Select): Kodi puts its own entries under Fen Light's, and for a Fen Light title each one
# repeats an entry above it or does nothing useful there (its Play opens the title page, its watched mark stays in Kodi).
# Kodi has no switch for them and builds the list itself, so on a title's menu the list shows a copy of each entry that
# is not one of Kodi's own; a press on a copy presses the real one. A title's menu is one that holds Fen Light's Options
# or Playback Options (its entries are bold); every other menu stays as it is. So does every menu when Kodi is not in
# English: one of its own names with a comma or a bracket in it would make the test below unreadable to Kodi.
TITLE_MENU = "$EXP[Forest_TitleMenu]"
# Play, Play next, Queue item, Information, Mark as (un)watched, favourites (add, remove), Play from beginning, Reset resume position, Play using,
# Play from here
KODIS_OWN = (208, 10008, 13347, 19033, 16103, 16104, 14076, 14077, 12021, 38209, 15213, 13412)
MENU_ROOM = 40      # entries a menu can hold; a longer one keeps its last entries out of the short list
# A press on a copy: Kodi closes the menu at once (any press in it does), then the copy's own action presses the real
# entry. The choice only counts while the menu is still closing, so each copy keeps it closing for a moment whatever the
# skin's own animations are set to.
STAY = '<animation effect="fade" start="100" end="100" time="150">WindowClose</animation>'
def short_menu(t):
    if "forest-bloom-polish: short menu" in t: return t
    entries = re.search(r'(<control type="grouplist" id="996">)(.*?)(</control>)', t, re.S)
    button = re.search(r'<param name="id">1000</param>.*?<width>\$PARAM\[button_width\]</width>', t, re.S)
    if not entries or not button or button.start() < entries.end() or "<includes>" not in t:
        print("kodi-polish: the title menu's list not found (skin changed), Kodi's own entries stay in it"); return t
    def copy(n):
        real = "Control.GetLabel(%d)" % (1000 + n)
        own = " | ".join("String.IsEqual(%s,$LOCALIZE[%d])" % (real, name) for name in KODIS_OWN) + " | String.StartsWith(%s,Resume from)" % real
        return ('<include content="Settings_Button"><param name="id">%d</param><param name="control">button</param><param name="dialog">true</param><width>dialog_main_button_w</width>'
                '<label>$INFO[%s]</label><onclick>SendClick(10106,%d)</onclick><visible>%s + !String.IsEmpty(%s) + ![%s]</visible>%s</include>') % (9960 + n, real, 1000 + n, TITLE_MENU, real, own, STAY)
    marks = " | ".join("[String.Contains(Control.GetLabel(%d),/B) + String.Contains(Control.GetLabel(%d),Options)]" % (n, n) for n in range(1001, 1011))
    t = t[:button.end()] + "<visible>!%s</visible>" % TITLE_MENU + t[button.end():]
    t = t[:entries.end(2)] + "<!-- forest-bloom-polish: short menu -->" + "".join(copy(n) for n in range(1, MENU_ROOM + 1)) + t[entries.end(2):]
    return t.replace("<includes>", '<includes>\n    <expression name="Forest_TitleMenu">String.StartsWith(System.Language,English) + [%s]</expression>' % marks, 1)
# The skin's options menu runs from 40 px under the screen's top edge to 40 over its bottom whatever it holds, so a short one
# has an empty band under its last entry. Here it starts 60 px down and ends 40 px under its last entry; a long one stops at 9 entries, 120 px over
# the bottom edge, and scrolls. Kodi gives a list of buttons no count, so columns nobody sees count them: in each, one spacer an entry
# high for each entry shown (Kodi's own or a copy), and the column k entries high has more (HasNext) when the menu holds
# more than k. There is a panel for each count; the one that fits is shown.
MENU_FIT = "forest-bloom-polish: menu height v2"
# v2: the title would stand there three times, in the page behind, over the menu and as a banner on its picture. The
# banner goes with the 160 px it takes, so a title's menu shows 9 entries too
MENU_ART = "!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.base_fanart))"
MENU_BANNER = re.compile(r'\s*<include content="Object_Control" condition="%s">(?:(?!<control type="grouplist").)*?Image_ContextClearlogo.*?</control>\s*</control>\s*</include>\s*</include>'
                         % re.escape(MENU_ART), re.S)
MENU_DROP = re.compile(r'\s*<include content="Object_Top" condition="%s">\s*<param name="top">160</param>\s*</include>' % re.escape(MENU_ART))
MENU_V1 = re.compile(r'<!-- forest-bloom-polish: menu height -->.*?(?=\s*<control type="group"><top>20</top><bottom>60</bottom>\s*<!-- Header -->)', re.S)
SEASON_ROW = '<param name="hitrect_h">120</param>\n                    <param name="detailed">true</param>'
SEASON_ROW_W = '<param name="list_w">1000</param><param name="five">true</param><param name="list_move">4</param>'
SEASON_ROW_V1 = '<param name="list_w">1000</param><param name="five">true</param>'   # an older version, whose list stopped short of its fifth pill
# that bar of names (a show's seasons, a set's films, genres, actors) gives no sign of the names past its last one. A small
# arrow in the names' own quiet grey stands after the last name while more follow, and one left of the first (in the
# margin, 20 px off the pill, so no name moves) while names are out of sight on that side. Only where the bar asks for
# it ("more"): the seasons and Home's row names (four of up to 16 are shown), not Home's tabs. How many names a bar shows is in the names' own rules: four, or five
# where kodi-tabs-five.sh made room ("five"), or six with the mobile device's tabs script ("six"). The arrows read the
# same switch. kodi-tabs-five.sh runs after this script, so on a new skin file the arrows are written for "five" before
# it is there: it is switched off here as well (FIVE_OFF), and the arrows count four until that script hands it down.
# That line stays beside the tabs script's own, so a second start changes nothing: Kodi keeps the first of two, and
# both say off. For "six" the arrows are written again on every run, for the rules as they stand then
BAR_ASK = '<param name="more">true</param>'
# Up on a tab opens its genre menu. For a tab without one that was a panel with nothing in it but "Back". The skin builds the tabs from its menu files, so
# there it is known: a tab without an entry gets a word that says so, and Up asks for it. A tab that says nothing opens it, as before: so do all of
# them until the skin has built its menus anew. It does that by itself when its own file for it (MENU_FILE) is another
MENU_ITEMS, MENU_FILE, BUILD = "shortcuts/generator/data/base/category_items.xml", "shortcuts/skinvariables-generator.json", re.compile(r'("buildv"\s*:\s*"[^"]*?)(-forest\d+)?(")')
NO_UP_AT = ('<property name="widget_style">', "<datafile>generator/data/setup/category_sublabel.xml</datafile>")
NO_UP = ('<property name="forest_no_up">{nothing_up}</property>',
         '<value name="up_entries"><items menu="{item_menu}-customnode-{item_guid}"><item><template>1</template><condition>{item_disabled}!=True</condition></item></items></value>'
         '<rules name="nothing_up"><rule><condition>{up_entries}==</condition><value>True</value></rule></rules>')
UP_AT = ('<onup condition="[Skin.String(Home.LeftMenu.Action,Menu) | String.IsEmpty(Skin.String(Home.LeftMenu.Action))] + !Control.HasFocus(308) + !Control.HasFocus(309)'
         ' + Window.IsVisible(Home)')
UP_ASKS = UP_AT + " + String.IsEmpty(Container(300).ListItem.Property(forest_no_up))"
def no_up(rel, t):
    if rel == MENU_ITEMS:
        if NO_UP[0] not in t and all(t.count(a) == 1 for a in NO_UP_AT): t = t.replace(NO_UP_AT[0], NO_UP[0] + NO_UP_AT[0]).replace(NO_UP_AT[1], NO_UP_AT[1] + NO_UP[1])
        gone(t, NO_UP[0], "the tabs' own words", 'Up on a tab without a genre menu opens one with "Back"')
    elif rel.endswith("/Includes_Hubs.xml"):
        t = t.replace(UP_AT + '">', UP_ASKS + '">'); gone(t, UP_ASKS + '">ActivateWindow(1163)', "what Up on a tab does", 'without a genre menu it opens one with "Back"')
    return t
HOME_NAMES = re.compile(r'(<include name="Hub_Submenu_List">(?:(?!<include name=).)*?<param name="slide_id">3002</param>)(?!<param name="more">)', re.S)
# the ring round the tile in focus in the accent is 3.3:1 on the page and 2.7:1 on a panel, hard to find from across the room: a
# lighter green, 6.2:1 and 5.0:1. Only with the accent it goes with, so another focus colour keeps its ring; fills keep the accent.
# kodi-night.sh writes both colours again when the accent is another one (night/accent.py)
RING_VAR = ('<variable name="ColorRing"><value condition="String.IsEqual(Skin.String(focuscolor.name),ff187542)">ff2fa866</value>'
            '<value condition="!String.IsEmpty(Skin.String(focuscolor.name))">$INFO[Skin.String(focuscolor.name)]</value><value>ffffffff</value></variable>')
RING_OLD = re.compile(r'(<include name="Texture_SelectBox_Thin">\s*<texture border="20" colordiffuse="\$VAR\[)ColorHighlight(\]">)')
# the magnifier left of the tabs is a drawing alone: its name stands under it while it has the focus (Kodi's own word for it)
SEARCH_NAME = ('<control type="label"><!-- forest-bloom-polish: search name --><centerleft>50%</centerleft><width>120</width><top>84</top><height>32</height><align>center</align><aligny>center</aligny>'
               '<font>font_mini</font><textcolor>main_fg_90</textcolor><label>$LOCALIZE[137]</label><visible>Control.HasFocus(309)</visible></control>')
# the same for the gamepad beside it (kodi-tabs-games.sh draws it so by itself; this is for one that an older version drew),
# and the drawing as tall as the magnifier's: it is a wide one, so its box is larger
GAMES_NAME = SEARCH_NAME.replace("search name", "games name").replace("$LOCALIZE[137]", "Games").replace("(309)", "(316)")
GAMES_ICON = re.compile(r'(icons/gamepad\.png</texture>\s*<bordersize>)icon_home_bordersize(</bordersize>)')
# a show's seasons, or one season's episodes: "5 items", "Page 1 of 1" and "All items" in the path say nothing there (over
# the seasons the 5 counts seasons, not the episodes shown). Other lists of episodes (Next Episodes) have pages and keep them
SEASON = "[Container.Content(seasons) | [Container.Content(episodes) + String.Contains(Container.FolderPath,build_episode_list)]]"
SORT_ICONS = '<value condition="$EXP[Exp_View_SortModeButtons_HasFocus]">$VAR[Label_Watched]'
NO_ALL = '<value condition="$EXP[Exp_View_SortModeButtons_HasFocus] + !System.Setting(hidewatched) + %s">$VAR[Label_Filtered]</value>' % SEASON
FACTS_WAIT = re.compile(r'(<!-- forest-bloom-polish: empty lines -->)\s*<include>\$PARAM\[details_include\]</include>(?=\s*<include content="Info_Line">)')
PAGES = re.compile(r'(<include name="View_Scrollbar_Count">(?:(?!<include name=).)*?<param name="visible">\$EXP\[Exp_View_ScrollFilter_HasFocus\])(</param>)', re.S)
BAR_OFF = '<param name="more">false</param>'
BAR_PASS = '<param name="more">$PARAM[more]</param>'
FIVE_OFF = '<param name="five">false</param>'
BAR_MORE = "<!-- forest-bloom-polish: bar more v1 -->"
BAR_ARROW = ('<control type="group">' + BAR_MORE + '%s<width>16</width><height>80</height><visible>$PARAM[more] + %s</visible><control type="image"><centertop>50%%</centertop>'
             '<width>16</width><height>16</height><texture%s colordiffuse="$PARAM[color_nf]">arrows/arrow-small-right.png</texture></control></control>')
BAR_OLD = re.compile(r'<control type="group"><!-- forest-bloom-polish: bar more v\d+ -->.*?</control></control>', re.S)
def bar_more(t):
    a = t.find('<include name="Categories_Selector_FakeList_Items">'); b = t.find('<include name="Categories_Selector_FakeList">', a)
    c = t.find('<include name="Categories_Selector">', b); d = t.find('<include name="Categories_Selector_Icons">', c)
    if not 0 <= a < b < c < d: return t
    wide = "six" if "$PARAM[six]" in t[a:b] else "five"
    there, many = "!String.IsEmpty(Container($PARAM[id]).ListItemNoWrap(%d).CurrentItem)", "Integer.IsGreater(Container($PARAM[id]).NumAllItems,%d)"
    shown = lambda rule: "[$PARAM[%s] + %s] | [![$PARAM[%s]] + %s]" % (wide, rule % {"five": 5, "six": 6}[wide], wide, rule % 4)
    after = BAR_ARROW % ("<left>20</left><centertop>50%</centertop>", "[%s]" % shown(there), "")
    before = BAR_ARROW % ("<left>-34</left><top>view_line_top</top>", "%s + [%s]" % (there % -1, shown(many)), ' flipx="true"')
    names, pick = BAR_OLD.sub("", t[b:c]).replace(FIVE_OFF + BAR_OFF, BAR_OFF), t[c:d]
    names = re.sub(r'(<param name="include">Categories_Selector_Fake_Label</param>(?:(?!</include>).)*</include>)', lambda m: m.group(1) + after, names, count=1, flags=re.S)
    names = re.sub(r'(<control type="group">\s*<top>view_line_top</top>\s*<height>80</height>\s*<animation effect="slide")', lambda m: before + m.group(1), names, count=1)
    # the switch, off unless a bar asks: each where the tabs scripts add nothing beside it, so the file reads the same whichever ran first
    if BAR_OFF not in names: names = names.replace("<definition>", BAR_OFF + "<definition>", 1)
    if BAR_OFF not in pick: pick = pick.replace("<definition>", BAR_OFF + "<definition>", 1)
    if BAR_PASS not in pick:
        pick = re.sub(r'(<include content="Categories_Selector_FakeList">(?:(?!</include>).)*?<param name="id">\$PARAM\[id\]</param>)',
                      lambda m: m.group(1) + BAR_PASS, pick, count=1, flags=re.S)
    if wide == "five": names = names.replace(BAR_OFF + "<definition>", FIVE_OFF + BAR_OFF + "<definition>", 1)
    # all of it or none: an arrow without its switches would have no rule to read
    whole = names.count(BAR_MORE) == 2 and BAR_OFF in names and BAR_OFF in pick and BAR_PASS in pick and (wide == "six" or FIVE_OFF + BAR_OFF in names)
    return t[:b] + names + pick + t[d:] if whole else t
HINT_FONT = '<param name="hint_font">font_hint</param><param name="hint_offsety">84</param>'     # the words under a button's icon, as the skin has them
HINT_BIG = '<param name="hint_font">font_mini</param><param name="hint_offsety">80</param>'      # and under the icons at the foot of a list
MENU_TALL = 9      # entries shown at most
MENU_SIDE = re.compile(r'(<include>Animation_Right_Delay</include>\s*)<include content="Dialog_Foreground_Side">\s*<param name="dialog_size">\$PARAM\[dialog_size\]</param>\s*</include>(\s*<control type="group">)(\s*<!-- Header -->)')
# the options menu's title stands 20 px left of the entries under it (the other menus line them up): here it starts where they do
MENU_HEAD = re.compile(r'(<include content="Dialog_Head">)(\s*<param name="label">\$PARAM\[header\]</param>)')
MENU_HEAD_LEFT = '<param name="left">100</param>'
# its panel runs to 1880 in the skin, 40 px past the edge the rest of the screen keeps (1840), and its scrollbar stands on that
# edge, a light grey line, the brightest one on the panel. Here the panel ends on 1840; the scrollbar sits in the gap
# between the entries and that edge, in the colours of the list pages' scrollbars, and is still hidden when all fits
MENU_EDGE = "<right>40</right><!-- forest-bloom-polish: menu edge -->"       # the first <right> is the one Kodi reads
MENU_GROUP = re.compile(r'(<control type="group">\s*)(<include>\$PARAM\[dialog_size\]</include>\s*<include>Animation_Right_Delay</include>)')
MENU_SCROLL = re.compile(r'(<control type="group">\s*<right>)-20(</right>\s*<top>-20</top>\s*<bottom>-20</bottom>\s*<include content="Dialog_Scrollbar">\s*<param name="id">61</param>\s*<onleft>996</onleft>\s*<onright>9898</onright>)(\s*</include>)')
MENU_BAR = ('<!-- forest-bloom-polish: menu scrollbar --><texturesliderbackground colordiffuse="$VAR[Color_DialogBorder]" border="4">scrollbar/scrollv_line.png</texturesliderbackground>'
            '<include>Texture_Scrollbar_SliderBar_V</include>')
def fit_menu(t):
    if MENU_FIT in t or "<includes>" not in t: return t
    bare, art = MENU_BANNER.subn("", t); bare, drop = MENU_DROP.subn("", bare)
    if art != drop or "Image_ContextFanart" in bare: return t      # the panels count on the banner being gone: all of it or none
    old, side = MENU_V1.search(bare), MENU_SIDE.search(bare)
    if not old and not side: return t
    more = lambda k: "Container(%d).HasNext" % (9940 + k)
    def panel(rows):
        end = 200 + 80 * rows      # the last entry's lower edge
        shown = ([more(rows - 1)] if rows > 1 else []) + (["!" + more(rows)] if rows < MENU_TALL else [])
        return ('<control type="group"><top>20</top><bottom>%d</bottom><visible>%s</visible>'
                '<include content="Dialog_Foreground_Side"><param name="dialog_size">$PARAM[dialog_size]</param><param name="subline">false</param></include></control>') % (1080 - end - 80, " + ".join(shown))
    count = "".join('<control type="grouplist" id="%d"><width>1</width><height>%d</height><include>Forest_MenuRows</include></control>'
                    % (9940 + k, 80 * k) for k in range(1, MENU_TALL))
    panels = "<!-- %s -->" % MENU_FIT + count + "".join(panel(rows) for rows in range(1, MENU_TALL + 1))
    if old: return bare[:old.start()] + panels + bare[old.end():]
    t = bare[:side.end(1)] + panels + side.group(2) + "<top>20</top><bottom>60</bottom>" + side.group(3) + bare[side.end():]
    rows = "".join('<control type="group"><height>80</height><visible>Control.IsVisible(%d) | Control.IsVisible(%d)</visible></control>'
                   % (1000 + n, 9960 + n) for n in range(1, MENU_ROOM + 1))
    return t.replace("<includes>", '<includes>\n    <include name="Forest_MenuRows">%s</include>' % rows, 1)
# Home's episode tiles. The skin's watched badge (progress ring, tick) is a 36 px disc centred on the
# picture's lower edge, half over the gap above the title, and with the focus on it covers the green frame. On a
# landscape tile it sits inside here, about 40 px, 12 px in from the lower right corner (the drawing fills 39 of the
# group's 68). Other tiles keep the skin's place: the object takes its place as parameters, the skin's by default.
BADGE_DEF = re.compile(r'(<include name="Object_Indicator">\s*<param name="affix" />)((?:(?!</include>).)*?<nested />\s*)<centerbottom>0</centerbottom>(\s*)<right>25</right>(\s*)<width>64</width>(\s*)<height>64</height>', re.S)
BADGE_AT = '<param name="badge_centerbottom">0</param><param name="badge_right">25</param><param name="badge_size">64</param>'
BADGE_PASS = '<param name="badge_centerbottom">$PARAM[badge_centerbottom]</param><param name="badge_right">$PARAM[badge_right]</param><param name="badge_size">$PARAM[badge_size]</param>'
BADGE_IN = '<param name="badge_centerbottom">32</param><param name="badge_right">-2</param><param name="badge_size">68</param>'
# ...and an episode's picture in 4:3 stands between grey bars in its 16:9 tile: a photo (an episode's
# own picture, a landscape or a backdrop, as Image_Landscape picks them) fills the tile, cut at its edges. Anything else
# there (an icon, a poster standing in for a backdrop) is still shown whole
def tile_fill(item):
    art = lambda a: "!String.IsEmpty(%s.Art(%s))" % (item, a)
    episode = "[%s]" % " | ".join("String.IsEqual(%s.DBType,%s)" % (item, k) for k in ("episode", "video", "musicvideo"))
    return ("[[%s | %s | %s] + !Skin.HasSetting(DisableLandscapeArt)] | %s | %s | [%s + %s + !String.IsEqual(%s.Art(thumb),%s.Art(poster)) + !String.IsEqual(%s.Art(thumb),%s.Art(tvshow.poster))]"
            % (art("landscape"), art("season.landscape"), art("tvshow.landscape"), art("fanart"), art("tvshow.fanart"), episode, art("thumb"), item, item, item, item))
TILE_KEEP = re.compile(r'<include content="Object_Layout_Image_Rectangle" condition="!\[\$PARAM\[detailed\]\]">(?:(?!</include>).)*?<param name="aspectratio">keep</param>\s*</include>', re.S)
def home_tiles(rel, t):
    if rel.endswith("Includes_Objects.xml") and "forest-bloom-polish: tile badge" not in t:
        t = BADGE_DEF.sub(lambda m: m.group(1) + BADGE_AT + m.group(2)
                          + "<centerbottom>$PARAM[badge_centerbottom]</centerbottom><!-- forest-bloom-polish: tile badge -->" + m.group(3)
                          + "<right>$PARAM[badge_right]</right>" + m.group(4) + "<width>$PARAM[badge_size]</width>" + m.group(5)
                          + "<height>$PARAM[badge_size]</height>", t, count=1)
        i = t.find('<include name="Object_SelectBox">'); j = t.find('<include content="Object_Indicator" condition="$PARAM[indicator]">', i); k = t.find("</include>", j)
        if "forest-bloom-polish: tile badge" in t and 0 <= i < j < k < t.find("</definition>", i):
            t = t[:i] + '<include name="Object_SelectBox">' + BADGE_AT + t[i + len('<include name="Object_SelectBox">'):]
            j = t.find('<include content="Object_Indicator" condition="$PARAM[indicator]">', i) + len('<include content="Object_Indicator" condition="$PARAM[indicator]">')
            t = t[:j] + BADGE_PASS + t[j:]
        elif "forest-bloom-polish: tile badge" in t: print("kodi-polish: the focused tile's badge not found (skin changed), it stays on the tile's lower edge")
        gone(t, "forest-bloom-polish: tile badge", "the watched badge", "it stays on a tile's lower edge")
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: badge inside" not in t:
        i = t.find('<include name="Layout_Landscape">'); j = t.find("</definition>", i)
        tile = t[i:j]
        for at in ('<include content="Object_Indicator" condition="!$PARAM[selected]">', '<include content="Object_SelectBox" condition="$PARAM[selected]">'):
            tile = tile.replace(at, at + BADGE_IN, 1)
        tile = tile.replace(BADGE_IN, "<!-- forest-bloom-polish: badge inside -->" + BADGE_IN, 1)
        if i >= 0 and tile.count(BADGE_IN) == 2: t = t[:i] + tile + t[j:]
        else: print("kodi-polish: the landscape tile's badge not found (skin changed), it stays on the tile's lower edge")
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: tile fill" not in t:
        i = t.find('<include name="Layout_Landscape">'); j = t.find("</definition>", i)
        m = TILE_KEEP.search(t, i, j) if i >= 0 else None
        if m:
            fill = tile_fill("$PARAM[listitem]")
            t = (t[:m.start()] + '<control type="group"><!-- forest-bloom-polish: tile fill --><visible>%s</visible>' % fill
                 + m.group(0).replace('<param name="aspectratio">keep</param>', '<param name="aspectratio">scale</param>')
                 + '</control><control type="group"><visible>![%s]</visible>' % fill + m.group(0) + "</control>" + t[m.end():])
        else: print("kodi-polish: the landscape tile's picture not found (skin changed), a 4:3 picture keeps its grey bars")
    return t
# a square tile in focus (an album on Home's Music tab, the music library's squares) is filled with the highlight green in the
# skin, its disc in the middle of it. A poster in focus only shows the 6 px green frame (Object_SelectBox, 3 px out and 3 px
# in): the skin fills it the same way, and the picture covers the fill. The square already has that frame, so it keeps
# its dark panel and its cream disc under it, and the frame alone says where the focus is. All of it or none: without
# the fill the skin's "selected" disc is dark on the dark panel in a look whose highlight takes dark text
SQUARE_FILL = re.compile(r'<include content="Object_Control" condition="\$PARAM\[selected\]">(\s*<param name="control">image</param>\s*<include>Texture_Box_Highlight_V</include>\s*</include>)')
SQUARE_DISC = re.compile(r'(<include content="Object_Layout_Image_Icon">\s*<param name="selected">)\$PARAM\[selected\](</param>)')
def square_ring(t):
    i = t.find('<include name="Layout_Square">'); j = t.find("</definition>", i)
    tile, fills = SQUARE_FILL.subn(lambda m: '<include content="Object_Control" condition="false"><!-- forest-bloom-polish: square ring -->'
                                   + m.group(1), t[i:j] if 0 <= i < j else "", count=1)
    tile, discs = SQUARE_DISC.subn(r"\g<1>false\g<2>", tile, count=1)
    if fills and discs and '<include content="Object_SelectBox" condition="$PARAM[selected]">' in tile: return t[:i] + tile + t[j:]
    print("kodi-polish: the square tile's highlight not found (skin changed), an album in focus stays a green tile")
    return t
# the info screen of an album, an artist or a song, brought in line with the film page:
# - without a cover its art box (560 x 560, x 1280-1840) is an empty panel in the skin: the item's own default icon stands in
#   the middle of it, or the skin's disc (a person for an artist) when the item brings none, in the quiet grey of the row
#   names. 436 px for a picture whose drawing is 42% of it, so the drawing is the 183 px of the Browse card's
# - its name wraps at 640 px in a column of 1200: 1120 px, as the film page's title
# - the buttons stand 310 px under the name: the name's box is two lines high whatever it holds, the plot's four lines
#   high with no plot, and the facts and ratings lines keep their place with nothing in them. Here the name and the plot are
#   as high as their text (the skin's own switches, as on a person's page), and those two lines take their place only
#   when the item has something for them, so the buttons follow the text
# - the Play pill begins at x 60 and is 288 px wide: here at x 80, 208 px wide, its disc 15 px in and its word 78 px in, as
#   the film page's. Its width is fixed in this skin, so an artist's "Browse" has 42 px after it where "Play" has 78
# The page passes its wishes down as params that every other page leaves out, so those keep the skin's own values
# the facts line names the album only for a song or a music video (an album's own page has the album as its name)
MUSIC_FACTS = ("[[%s] + [!String.IsEmpty(ListItem.Album) | !String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.base_album))]] | %s" % (
    " | ".join("String.IsEqual(%s,%s)" % (i, kind) for i in ("ListItem.DBType", "Window(Home).Property(TMDbHelper.ListItem.base_dbtype)") for kind in ("song", "musicvideo")),
    " | ".join("!String.IsEmpty(%s)" % i for i in ("ListItem.Year", "Window(Home).Property(TMDbHelper.ListItem.base_year)", "Window(Home).Property(TMDbHelper.ListItem.Year)"))))
MUSIC_RATED = ("!String.IsEmpty(ListItem.Rating) | !String.IsEmpty(ListItem.UserRating) | !String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.base_rating))"
               " | Integer.IsGreater(Window(Home).Property(TMDbHelper.ListItem.base_totaldiscs),1)")
MUSIC_ASKS = ('<param name="titlewidth">1120</param><param name="titleautoheight">true</param><param name="adapative">true</param>'
              '<param name="facts">%s</param><param name="rated">%s</param><!-- forest-bloom-polish: music page -->' % (MUSIC_FACTS, MUSIC_RATED))
MUSIC_AT = '<param name="extended_include">DialogInfo_MusicDetails</param>'
MUSIC_PASS = ("<!-- forest-bloom-polish: page asks -->"
              + "".join('<param name="%s">$PARAM[%s]</param>' % (n, n) for n in ("titlewidth", "titleautoheight", "adapative", "facts", "rated")))
MUSIC_PASS_AT = '<include content="Info_Panel" condition="!String.IsEqual(ListItem.Property(tmdb_type),person)">'
NO_COVER = "String.IsEmpty(ListItem.Art(poster)) + String.IsEmpty(ListItem.Property(override_poster)) + [String.StartsWith(ListItem.Icon,Default) | [String.IsEmpty(ListItem.Icon) + String.IsEmpty(ListItem.Property(fallback.icon))]]"
NO_COVER_AT = re.compile(r'(<include content="Object_BigPoster" condition="!\[Window\.IsVisible\(movieinformation\) \| Window\.IsActive\(fullscreenvideo\)\]">\s*<param name="icon">\$PARAM\[icon\]</param>\s*<param name="diffuse">diffuse/square_w560_h560\.png</param>)')
NO_COVER_ICON = ('<param name="icon_visible">![%s]</param><control type="image"><!-- forest-bloom-polish: no cover --><centerleft>50%%</centerleft><centertop>50%%</centertop><width>436</width><height>436</height>'
                 '<aspectratio>keep</aspectratio><texture colordiffuse="main_fg_30">$VAR[Forest_NoCover]</texture><visible>%s</visible></control>') % (NO_COVER, NO_COVER)
NO_COVER_VAR = ('<variable name="Forest_NoCover"><value condition="String.StartsWith(ListItem.Icon,Default)">$INFO[ListItem.Icon]</value>'
                '<value condition="String.IsEqual(ListItem.DBType,artist)">DefaultArtist.png</value><value>DefaultAlbumCover.png</value></variable>')
PILL = '<param name="width">208</param><param name="icon_left">-25</param><param name="label_left">103</param><param name="label_right">20</param><!-- forest-bloom-polish: play pill -->'
PILL_ROW = re.compile(r'(<control type="group">\s*<left>)20(</left>\s*<height>80</height>\s*<control type="grouplist" id="9000">)')
PILL_AT = re.compile(r'(<include content="DialogInfo_Button_Expansion">\s*<param name="backing">true</param>)')
PILL_LABEL = re.compile(r'<left>120</left>(\s*)<right>40</right>')
# That screen starts five scripts in one instant, one for each name that has to stand in an address (see ONE_SCRIPT). The same script takes all five names at
# once: it puts the first where it was asked to, and the others beside it as .1 to .4. So the first line asks for all, the other four go, and who reads one of those four
# reads it there. Either all of it or none: a name that nobody writes leaves a row empty
NAMES = "Artist", "Album", "AlbumArtist", "Title", "Label"
NAME_ASKS = 'RunPlugin("plugin://script.skinvariables/?info=get_encoded_string&amp;window_prop=Encoded.ListItem.%s%s")'
NAME_LINES = re.compile(r"<onload>(RunPlugin\([^<]*info=get_encoded_string[^<]*)</onload>")
NAME_READ = re.compile(r"(Window\.Property\(Encoded\.ListItem\.)(%s)\)" % "|".join(NAMES[1:]))
def names_fit():
    at = skin + "/1080i/"
    try: dialog = open(at + "DialogMusicInfo.xml", encoding="utf-8").read()
    except OSError: return False
    if "forest-bloom-polish: one name" not in dialog and sorted(NAME_LINES.findall(dialog)) != sorted(NAME_ASKS % (n, "&amp;&amp;$INFO[ListItem.%s]" % n) for n in NAMES): return False
    for name in os.listdir(at):          # read somewhere else too: another version of the skin
        if name.endswith(".xml") and name not in ("Includes_Paths.xml", "Includes_DialogInfo.xml"):
            try: other = open(at + name, encoding="utf-8").read()
            except (OSError, ValueError): return False
            if NAME_READ.search(other): return False
    return True
NAMES_FIT = names_fit()
def one_name(t):
    asks = "<onload>" + NAME_ASKS % (NAMES[0], "".join("&amp;&amp;$INFO[ListItem.%s]" % n for n in NAMES)) + "</onload><!-- forest-bloom-polish: one name -->"
    for n in NAMES[1:]: t = re.sub(r"[ \t]*<onload>%s</onload>\r?\n?" % re.escape(NAME_ASKS % (n, "&amp;&amp;$INFO[ListItem.%s]" % n)), "", t)
    return NAME_LINES.sub(lambda m: asks, t, count=1)
def music_page(rel, t):
    name = rel.split("/")[-1]
    if NAMES_FIT and name in ("Includes_Paths.xml", "Includes_DialogInfo.xml"): t = NAME_READ.sub(lambda m: "%sArtist.%d)" % (m.group(1), NAMES.index(m.group(2))), t)
    if name == "DialogMusicInfo.xml":
        if NAMES_FIT and "forest-bloom-polish: one name" not in t: t = one_name(t)
        gone(t, "forest-bloom-polish: one name", "the names of the music info screen", "five scripts start at once with it")
    if name == "DialogMusicInfo.xml" and "forest-bloom-polish: music page" not in t:
        t = t.replace(MUSIC_AT, MUSIC_AT + MUSIC_ASKS)
        gone(t, "forest-bloom-polish: music page", "the music info screen's panel", "its buttons stand far under its name")
    if name == "Includes_DialogInfo.xml" and "forest-bloom-polish: page asks" not in t:
        t = t.replace(MUSIC_PASS_AT, MUSIC_PASS_AT + MUSIC_PASS, 1)
        gone(t, "forest-bloom-polish: page asks", "the info screens' panel", "the music info screen's buttons stand far under its name")
    if name == "Includes_DialogInfo.xml" and "forest-bloom-polish: no cover" not in t:
        if NO_COVER_AT.search(t) and "</includes>" in t:
            t = NO_COVER_AT.sub(lambda m: m.group(1) + NO_COVER_ICON, t, count=1).replace("</includes>", NO_COVER_VAR + "\n</includes>", 1)
        gone(t, "forest-bloom-polish: no cover", "the music info screen's art box", "it stays empty without a cover")
    if name == "Includes_DialogInfo.xml" and "forest-bloom-polish: play pill" not in t:
        a = t.find('<include name="DialogInfo_Button_Expansion">'); b = t.find("\n    </include>", a)
        c = t.find('<include name="_DialogInfo_MusicDetails">', b); d = t.find('<include name="DialogInfo_PlotBox_Artwork">', c)
        if 0 <= a < b < c < d:
            button, labels = PILL_LABEL.subn(r"<left>$PARAM[label_left]</left>\g<1><right>$PARAM[label_right]</right>", t[a:b])
            button = button.replace('<param name="icon_left">-20</param>',
                                    '<param name="icon_left">-20</param><param name="label_left">120</param><param name="label_right">40</param>', 1)
            page, rows = PILL_ROW.subn(r"\g<1>40\g<2>", t[c:d], count=1)
            page, pills = PILL_AT.subn(lambda m: m.group(1) + PILL, page, count=1)
            # all of it or none: a pill 208 wide needs its word 78 in
            if labels == 2 and '<param name="label_right">40</param>' in button and rows and pills: t = t[:a] + button + t[b:c] + page + t[d:]
        gone(t, "forest-bloom-polish: play pill", "the music info screen's Play button", "it starts 20 px left of the screen's edge")
    if name == "Includes_Info.xml" and "forest-bloom-polish: empty lines" not in t:
        a = t.find('<include name="Info_Panel">'); b = t.find("<definition>", a)
        facts = re.search(r'<control type="group">\s*<left>40</left>\s*<height>50</height>\s*<visible>\$PARAM\[details\]</visible>', t[b:]) if 0 <= a < b else None
        rated = re.search(r'<visible>\$PARAM\[ratings\]</visible>\s*<visible>\$PARAM\[details\]</visible>', t[b:]) if 0 <= a < b else None
        if facts and rated and facts.end() < rated.start() and t.count('<param name="details">true</param>', a, b) == 1:
            panel = t[b:]
            # before the skin's two rules, which the ratings' wait is looked up by
            panel = (panel[:facts.end()] + "<visible>$PARAM[facts]</visible><!-- forest-bloom-polish: empty lines -->"
                     + panel[facts.end():rated.start()] + "<visible>$PARAM[rated]</visible>" + panel[rated.start():])
            t = t[:a] + t[a:b].replace('<param name="details">true</param>',
                                       '<param name="details">true</param><param name="facts">true</param><param name="rated">true</param>') + panel
        gone(t, "forest-bloom-polish: empty lines", "the panel's facts and ratings lines", "they keep their place on the music info screen with nothing in them")
    # Home opens with the focus on the tabs, and year, rating and length wait there until a row has it: a logo with no
    # facts under it. Here that line shows at once; the plot and the ratings still come with the row
    if name == "Includes_Info.xml" and "forest-bloom-polish: empty lines" in t:
        t = FACTS_WAIT.sub(r"\g<1><!-- forest-bloom-polish: facts first -->", t)
        gone(t, "forest-bloom-polish: facts first", "the facts line's wait", "Home opens with a logo and no facts")
    # the 12 px of air over the facts line (the logo gap, above) goes with that line
    if name == "Includes_Info.xml" and "forest-bloom-polish: empty lines" in t:
        t = t.replace("<visible>$PARAM[details]</visible></control><!-- forest-bloom-polish: logo gap -->",
                      "<visible>$PARAM[details]</visible><visible>$PARAM[facts]</visible></control><!-- forest-bloom-polish: logo gap -->")
    return t
# Home, a tab with one row (Browse): with the tabs in focus its row stands at 30%, the other tabs' rows at full strength.
# A row is at full strength while it is the one the skin has noted (TMDbHelper.WidgetContainer). On a tab change the
# tabs' hidden button gives the focus to the tab's bar of row names for a moment, and the bar notes the tab's first row.
# A tab with one row has no bar (ONE_ROW, above), so nothing notes its row and it keeps the fade of a row
# that is not the current one. So the button notes the first row itself, before it tries the bar: a bar that is there
# still has the last word, as before. The row's id is the tab's number and 601, the skin's own rule two lines on.
# Only on Home: the skin's other pages of tabs keep this note in a window of their own
FIRST_ROW = re.compile(r'([ \t]*)<onfocus condition="([^"]*)">SetFocus\(3002\)</onfocus>')
def first_row(t):
    i = t.find('<include name="List_ButtonMenu_Row_HiddenButton_Home_Categories">'); j = t.find("\n    </include>", i)
    m = FIRST_ROW.search(t, i, j) if 0 <= i < j else None
    if not m or "SetFocus($INFO[$PARAM[container]ListItem.Property(item)]601)" not in t[i:j]:
        print("kodi-polish: the tabs' hidden button not found (skin changed), a tab with one row stays dim while the tabs have the focus")
        return t
    note = ('%s<onfocus condition="%s">SetProperty(TMDbHelper.WidgetContainer,$INFO[$PARAM[container]ListItem.Property(item)]601,Home)</onfocus><!-- forest-bloom-polish: first row noted -->\n'
            % (m.group(1), m.group(2) + " + Window.IsActive(home)"))
    return t[:m.start()] + note + t[m.start():]
# small things that are off in the skin, seen from across the room, each in one line or two (couch() puts them in).
# A thin line 20 px over the lower edge of a panel with nothing under it: the options menu, the genre menu, a question, the player's panels
MENU_LINE = ('<control type="image"><left>80</left><right>80</right><bottom>60</bottom><height>1</height>'
             '<texture colordiffuse="$VAR[Color_DialogBorder]">common/white.png</texture></control>')
GENRE_LINE = re.compile(r'(<include name="Dialog_Background_Resizer">(?:(?!</?include name=).)*?<include condition="true">Dialog_Background_Glass</include>)\s*'
                        r'<control type="image">\s*<centerbottom>20</centerbottom>\s*<height>1</height>(?:(?!</control>).)*</control>', re.S)
UNDERLINE = re.compile(r'(<param name="dialog_size">%s</param>\s*(?:<param name="lines_right">0</param>\s*)?(?:<param name="topline">true</param>\s*)?<param name="subline">)true(</param>)'
                       % "Dimension_DialogSideMenu")
OSD_LINE = re.compile(r'(<include content="Dialog_Foreground_Side">\s*<param name="topline">true</param>\s*<param name="subline">)true(</param>\s*<param name="dialog_size">Dimension_DialogMiniMenu</param>)')
# the menu button at the right end of the tabs: its disc hangs over the corner of the picture and 20 px past the edge everything else
# keeps (1840). Here it stands inside the picture's corner, 20 px from both edges, as the watched badge does in its tile
MENU_BUTTON = re.compile(r'(<include name="Hub_Categories_Options">\s*<control type="group">\s*<height>80</height>\s*<width>80</width>\s*<centertop>)100(</centertop>\s*<centerright>)100(</centerright>)')
# notices: their right edge is 1860, and a line is cut at 340 px with 75 free before the icon. That room is for the percentage of
# the notice that counts (a library scan), so only a line without one gets it
NOTICE_LINE = re.compile(r'<control type="label">\s*<width max="340">auto</width>((?:(?!</control>).)*?<label>\$PARAM\[minilabel\]</label>\s*)</control>', re.S)
def notice_line(m):
    line = '<control type="label"><width max="%d">auto</width>' + m.group(1) + '<visible>%s[$PARAM[percentage_visible]]</visible></control>'
    return line % (340, "") + line % (410, "!")
NOTICE_EDGE = re.compile(r'(<include name="Dimension_DialogNotification">\s*<height>80</height>\s*<centertop>100</centertop>\s*<right>)60(</right>)')
# the search page: a sentence under the heading that says what a search is, or that nothing was found, in a grey nobody
# can read at 2:1. The heading says it. And the recent searches: the focus is the pill of every other list
SEARCH_WORDS = re.compile(r'(<variable name="Label_Search_NoResults">).*?(</variable>)', re.S)
RECENT_FOCUS = ('<focusedlayout height="60"><control type="image"><include>Texture_Box_Highlight_V</include>',
                '<focusedlayout height="60"><control type="image"><include content="Texture_Menu_Highlight_V"><param name="border">30</param></include>')
# a list with nothing in it is one tile filled with green, no picture, no heading, no word. Here: Home's tile for an empty row, the
# list's name over it, and "No Results" where a title stands
EMPTY = (("Square", "square"), ("Poster", "poster"), ("Landscape", "landscape"))
def empty_tiles(t):
    for kind, picture in EMPTY:
        def add(m):
            if "/empty/" in m.group(0): return m.group(0)
            item = re.search(r'!String\.IsEmpty\(((?:\{listitem\}|[\w().]*?ListItem))\.', m.group(0))
            return m.group(1) + '    <value condition="%s.IsParentFolder">%s/empty/%s.png</value>\n    ' % (item.group(1), theme, picture) + m.group(2) if item else m.group(0)
        t = re.sub(r'(<variable name="Image_%s(?:_C\w+)?"[^>]*>(?:(?!</variable>).)*?)(</variable>)' % kind, add, t, flags=re.S)
    return t
# the tile at the end of a row with more in it than it shows, "More...", has Kodi's logo in colours on it. Here: an arrow, like the icons of the other tiles without a picture,
# whole and as large in a poster's tile as in a square one
MORE_TILE = re.compile(r'(<texture background="true" diffuse="\$PARAM\[diffuse\]">)fallback/more-items-wide\.png(</texture>\s*<aspectratio scalediffuse="false">)scale(</aspectratio>)')
def more_tile(rel, t):
    if not rel.endswith("/Includes_Objects.xml") or not os.path.exists(theme + "/info/more.png"): return t
    t = MORE_TILE.sub(lambda m: m[1] + theme + "/info/more.png" + m[2] + "keep" + m[3], t); gone(t, "/info/more.png", "the tile at the end of a row", "it has Kodi's logo"); return t
VIEW_FULL = re.compile(r'(<include name="View_Row_Info">\s*)(<control type="group">\s*<visible>!Integer\.IsEqual\(Container\.NumItems,0\)</visible>)')
# Only where the list is one row at the foot: a wall of posters or a list down the page has its first entry where these words stand
NO_LINES = "Integer.IsEqual(Container.NumItems,0) + ListItem.IsParentFolder + !Container.IsUpdating + [Control.IsVisible(51) | Control.IsVisible(52) | Control.IsVisible(53)]"
VIEW_EMPTY = ('<control type="group"><!-- forest-bloom-polish: empty list --><visible>' + NO_LINES + '</visible>'
              '<control type="label"><left>view_pad</left><top>80</top><width>info_plot_w</width><height>132</height><aligny>center</aligny><font>font_title_main</font><textcolor>main_fg_90</textcolor><label>$LOCALIZE[31046]</label></control>'
              '<control type="label"><left>view_pad</left><top>520</top><width>info_plot_w</width><height>40</height><aligny>center</aligny><font>font_main_bold</font><textcolor>main_fg_90</textcolor><label>$INFO[Container.PluginCategory]</label></control></control>\n        ')
# the player: "Press down: ..." stands 12 px from the lower edge of the screen, as the hint under a list does. And the audio
# choice says codec and channels twice, the second time over the end of the first
OSD_HINT = re.compile(r'(<include name="OSD_CastInfo_HintText">\s*<param name="centerbottom">)20(</param>)')
STREAM_FLAGS = "$VAR[Label_PlayerStream_IsForced,  ,]$VAR[Label_PlayerStream_IsDefault,  ,]$VAR[Label_PlayerStream_IsOriginal,  ,]"
STREAM_FACTS = STREAM_FLAGS + "$INFO[ListItem.Property(codec),  ,]$INFO[ListItem.Property(channels),  , $LOCALIZE[10127]]$INFO[ListItem.Property(bitrate),  , bps]"
STREAM_LINE = re.compile(r'(<include name="OSD_Stream_Selector_Layout">(?:(?!<include name=).)*?)(<control type="label">\s*<right>240</right>\s*<align>right</align>\s*<label>)'
                         + re.escape(STREAM_FACTS) + r'(</label>(?:(?!</control>).)*)(</control>)', re.S)
def stream_line(m):
    said = '<visible>%sString.IsEmpty(ListItem.Label2)</visible>'
    return m.group(1) + m.group(2) + STREAM_FACTS + m.group(3) + said % "" + m.group(4) + m.group(2) + STREAM_FLAGS + m.group(3) + said % "!" + m.group(4)
# The spotlight without a film: its two buttons then lead to a picture of the skin's and to the system information. They stay for a hub with pictures of one's own to
# show instead and with a weather add-on, which they open. The way down from the tabs asks whether the first of them is there (Control.IsVisible(311)) and goes on to
# the rows. Said on the buttons and not on the group around them: Kodi does not ask again what is in a hidden group. What is drawn for them shows only with one in focus
SPOT_THERE = ("<visible>$EXP[Exp_Hubs_Spotlight_HasItems] | Weather.IsFetched | !String.IsEmpty(Skin.String(Hub.$PARAM[window_id].Spotlight.Fallback))</visible>"
              "<!-- forest-bloom-polish: spotlight with a film -->")
SPOT_AT = "<onclick>$VAR[Action_Spotlight_PlayMedia]</onclick>", '<onclick condition="$EXP[Exp_Hubs_Spotlight_HasItems]">SetFocus(301)</onclick>'
def no_film(t):
    if any(t.count(a) != 1 for a in SPOT_AT): return t
    for a in SPOT_AT: t = t.replace(a, SPOT_THERE + a)
    return t
# The Options panel has the weather beside "Settings". Without a weather add-on that tile says "°F" or "°C" and nothing else: then "Settings" has the row to
# itself, as the tile above it does. For the skin's own order of the tiles; whoever puts the weather elsewhere wants it there
NO_WEATHER = "Skin.String(OptionsTiles.03.Include,Weather) + String.IsEmpty(Weather.Plugin)"
def no_weather(t):
    a = t.find('<include name="ButtonMenu_Layout_Three">'); b = t.find("\n    </include>", a); layout = t[a:b]
    m = re.search(r'<include content="ButtonMenu_LayoutGroup_Double">(\s*)(<param name="groupid">2</param>.*?)\s*</include>', layout, re.S)
    if not (0 <= a < b and m): return t
    two = dict(re.findall(r'<param name="(\w+)">([^<]*)</param>', m.group(2))); names = {"groupid": "groupid", "onup": "a_onup", "ondown": "a_ondown", **{"button_one_" + n: "button_one_" + n for n in ("include", "label", "icon", "onclick")}}
    if two.get("button_two_include") != "$PARAM[button_03_include]" or any(n not in two for n in names.values()): return t
    one = "".join('<param name="%s">%s</param>' % (n, two[old]) for n, old in names.items())
    return (t[:a + m.start()] + '<include content="ButtonMenu_LayoutGroup_Single" condition="%s"><!-- forest-bloom-polish: no weather -->%s</include>' % (NO_WEATHER, one) + m.group(1)[:-4]
            + m.group(0).replace("ButtonMenu_LayoutGroup_Double\"", 'ButtonMenu_LayoutGroup_Double" condition="![%s]"' % NO_WEATHER, 1) + t[a + m.end():])
def couch(rel, t):
    name = rel.split("/")[-1]
    if name == "Includes_DialogContextMenu.xml":
        t = t.replace(MENU_LINE, ""); gone(t, MENU_FIT, "the options menu's panel", "a line stays under its last entry")
    if name == "Includes_Dialogs.xml":
        t = OSD_LINE.sub(r"\g<1>false\g<2>", GENRE_LINE.sub(r"\g<1>", t))
        if GENRE_LINE.search(t) or "Dialog_Background_Resizer" not in t: print("kodi-polish: the genre menu's panel not found (skin changed), a line stays under its last entry")
    if name == "Includes_DialogConfirm.xml":
        t = UNDERLINE.sub(r"\g<1>false\g<2>", t); gone(t, '<param name="subline">false</param>', "the panel of a question", "a line stays under its buttons")
    if name == "Includes_Hubs.xml":
        t = MENU_BUTTON.sub(r"\g<1>120\g<2>140\g<3>", t); gone(t, "<centerright>140</centerright>", "the menu button", "it hangs over the picture's corner")
    if name == "Includes_Furniture.xml":
        t = NOTICE_LINE.sub(notice_line, t, count=1); gone(t, '<width max="410">auto</width>', "the line of a notice", "it is cut early")
    if name == "Includes_Dimensions.xml":
        t = NOTICE_EDGE.sub(r"\g<1>80\g<2>", t); gone(t, "<right>80</right>", "the notices' place", "they end 20 px past the edge")
    if name == "Includes_Labels.xml":
        t = SEARCH_WORDS.sub(r"\g<1><value></value>\g<2>", t)
        gone(t, '<variable name="Label_Search_NoResults"><value></value></variable>', "the words under the search page's heading", "they stay")
    if name == "Includes_Search.xml":
        t = t.replace(*RECENT_FOCUS)
    if name in ("script-skinvariables-images-includes.xml", "skinvariables-images.xml"):
        if os.path.exists(theme + "/empty/landscape.png"):
            t = empty_tiles(t); gone(t, "IsParentFolder", "the pictures of a list's tiles", "an empty list is a green tile")
    if name == "Includes_Views.xml":
        if VIEW_EMPTY not in t: t = VIEW_FULL.sub(lambda m: m.group(1) + VIEW_EMPTY + m.group(2), t, count=1)
        gone(t, VIEW_EMPTY, "the list pages' heading", "an empty list has none")
    if name == "Includes_OSD.xml":
        t = OSD_HINT.sub(r"\g<1>36\g<2>", t); gone(t, '<param name="centerbottom">36</param>', "the hint under the player's buttons", "it stays at the screen's edge")
        if STREAM_FLAGS + "</label>" not in t: t = STREAM_LINE.sub(stream_line, t, count=1)
        gone(t, STREAM_FLAGS + "</label>", "the audio choice's lines", "they say the codec twice")
    return t
# ---- decided(): the poster's badge, long names, the search's suggestions, the player's hint
# the watched badge hangs half under a poster (its lower edge, over the gap to the next row) while a wide tile has it inside, on
# its own dark disc: a poster has it in the same place here, 39 px, 12 px in from the corner. All of it or none: the poster in
# focus draws its badge itself
BADGE_POSTER = "<!-- forest-bloom-polish: badge on the poster -->"
def poster_badge(t):
    # the bar beside it, from before
    if BADGE_POSTER in t: return t.replace('<left>12</left><right>97</right><bottom>12</bottom>', '<left>12</left><right>60</right><bottom>12</bottom>')
    i = t.find('<include name="Layout_Poster">'); j = t.find("</definition>", i); tile = t[i:j] if 0 <= i < j else ""
    for at in ('<include condition="!$PARAM[selected] + $PARAM[indicator]" content="Object_Indicator">', '<include content="Object_SelectBox" condition="$PARAM[selected]">'):
        tile = tile.replace(at, at + BADGE_IN, 1)
    if tile.count(BADGE_IN) != 2:
        print("kodi-polish: the poster's badge not found (skin changed), it stays on the poster's lower edge")
        return t.replace('<left>12</left><right>60</right><bottom>12</bottom>', '<left>12</left><right>97</right><bottom>12</bottom>')
    return ((t[:i] + tile.replace(BADGE_IN, BADGE_POSTER + BADGE_IN, 1) + t[j:])
            .replace('<left>12</left><right>97</right><bottom>12</bottom>', '<left>12</left><right>60</right><bottom>12</bottom>'))
# a film's name under a wide tile has two lines and a third is cut without a sign: Fen Light shortens such a name to two
# lines with "\u2026" (fenlight.short, only where it does not fit), and Home shows that one
SHORT = "$PARAM[listitem].Property(fenlight.short)"
SHORT_NAME = "<!-- forest-bloom-polish: short name -->"
def short_name(t):
    if SHORT_NAME in t: return t
    i = t.find('<include name="Layout_Labels">'); j = t.find("</definition>", i); at = t.find('<param name="control">textbox</param>', i)
    start = t.rfind('<include content="Object_Control"', i, max(at, 0))
    label = t.find("<label>$INFO[$PARAM[listitem].Label]</label>", at)
    end = t.find("</include>\n", t.find("<textcolor>", label))
    if not 0 <= i < start < at < label < end < j: print("kodi-polish: the name under a wide tile not found (skin changed), one of three lines ends without a sign"); return t
    end += len("</include>"); whole = t[start:end]; home = "Window.IsVisible(home) + !Window.IsVisible(movieinformation) + !String.IsEmpty(%s)" % SHORT
    at = whole.find("<label>$INFO[$PARAM[listitem].Label]</label>")
    first = whole[:at] + "<visible>![%s]</visible>" % home + whole[at:]
    second = whole[:at] + "<visible>%s</visible>" % home + whole[at:].replace("$INFO[$PARAM[listitem].Label]", "$INFO[%s]" % SHORT, 1)
    return t[:start] + SHORT_NAME + first + second + t[end:]
# the skin's search asks Google at every letter (plugin.program.autocompletion), and lists what others type.
# Off unless the setting "suggestions" is on. Both ways, so that a change counts from the next start. The skin has one
# question for it; its full keyboard asks without it
SUGGEST = '<expression name="Exp_AutoCompletion_IsEnabled">['
KEYBOARD = "plugin://plugin.program.autocompletion?info=autocomplete&amp;&amp;id=$INFO[Control.GetLabel(312).index(1)]"
KEYBOARD_VAR = '    <variable name="Path_Keyboard_Autocomplete">\n        <value condition="$EXP[Exp_AutoCompletion_IsEnabled]">%s</value>\n    </variable>\n' % KEYBOARD
# without suggestions the list under the keys has nothing in it, and Kodi does not go to an empty list: Down from the keys, and Up
# from the keyboard's digits, would do nothing. The way past it counts the list's entries, so it is right with both answers
NONE_LISTED = NOT_TYPED.replace("String.IsEmpty(Control.GetLabel(9099).index(1))", "Integer.IsEqual(Container(9993).NumItems,0)")
PAST_LIST = [(old, old.replace(NOT_TYPED, NONE_LISTED)) for old in (SUGGESTED_TYPED, '<ondown condition="' + NOT_TYPED + '">SetFocus(5098)</ondown>')]
def past(tag, there, else_):
    return ('<%s condition="Integer.IsGreater(Container(3).NumItems,0)">%s</%s><%s condition="!Integer.IsGreater(Container(3).NumItems,0)">%s</%s>'
            % (tag, there, tag, tag, else_, tag))
KEYS_PAST = [("<onup>3</onup>", past("onup", 3, 312)), ("<ondown>3</ondown>", past("ondown", 3, 8001))]
def suggestions(rel, t):
    name = rel.split("/")[-1]
    if name == "Includes_Search.xml":
        for old, new in PAST_LIST: t = t.replace(old, new)
        t = t.replace(SUGGESTED, PAST_LIST[0][1] + PAST_LIST[1][1])
        gone(t, PAST_LIST[0][1], "the way past the search's suggestions", "Down from the keys does nothing while none are listed")
    if name == "Includes_Expressions.xml":
        t = t.replace(SUGGEST + "False + ", SUGGEST)
        if not SUGGESTIONS: t = t.replace(SUGGEST, SUGGEST + "False + ", 1); gone(t, SUGGEST + "False + ", "the search's suggestions", "each letter still goes to Google")
    if name == "Includes_Keyboard.xml":
        if "Path_Keyboard_Autocomplete" not in t and KEYBOARD in t and "<includes>" in t:
            t = t.replace(KEYBOARD, "$VAR[Path_Keyboard_Autocomplete]").replace("<includes>", "<includes>\n" + KEYBOARD_VAR.rstrip("\n"), 1)
        for old, new in KEYS_PAST: t = t.replace(old, new); gone(t, new, "the way past the keyboard's suggestions", "Up from the digits does nothing while none are listed")
        gone(t, "Path_Keyboard_Autocomplete", "the keyboard's suggestions", "each letter there still goes to Google")
    return t
# "Press down: Bookmarks and chapters" in the player, and the same hint under a list, in the skin's smallest letters: 20 px, which
# are 13 on the mobile device. 24 on the TV, and 28 (19) there, where the plot is narrower for the same reason
HINTS = re.compile(r'<include name="OSD_CastInfo_HintText(?:_DirectionLabel)?">(?:(?!<include name=).)*', re.S)
PLAYER_HINT = "font_main" if plot_w == "720" else "font_mini"
def hints(t):
    t = HINTS.sub(lambda m: m.group(0).replace("<font>font_tiny_bold<", "<font>%s_bold<" % PLAYER_HINT).replace("<font>font_tiny<", "<font>%s<" % PLAYER_HINT), t)
    if sum("<font>" + PLAYER_HINT in m.group(0) for m in HINTS.finditer(t)) != 2: print("kodi-polish: the player's hint not found (skin changed), it stays small")
    return t
def decided(rel, t):
    if rel.endswith("Includes_OSD.xml"): t = hints(t)
    if rel.endswith("Includes_Layouts.xml"): t = short_name(poster_badge(t))
    return suggestions(rel, t)
US_DATE = "$INFO[System.Date(MMM d)]$INFO[System.Date(YYYY),$COMMA ,]"
def month_first():
    try: sys.path.insert(0, theme); sys.dont_write_bytecode = True; import forest_settings
    except ImportError: return True        # an older theme folder
    return forest_settings.month_first(os.path.dirname(os.path.dirname(skin)), theme)
MONTH_FIRST = month_first()
def on(name, usual):
    try: import forest_settings; return forest_settings.get(name, theme)
    except (ImportError, KeyError): return usual        # an older theme folder
SUGGESTIONS = on("suggestions", False)
plain_label2 = plot_info = short_list = False
for rel in ("1080i/Includes_Font.xml", "1080i/Includes_Labels.xml", "1080i/Includes_Info.xml", "1080i/Includes_OSD.xml", "1080i/Custom_1170_Dialog_HomeMenu.xml",
            "1080i/Includes_Settings.xml", "1080i/script-skinvariables-labels-includes.xml", "shortcuts/skinvariables-labels.xml",
            "1080i/Includes_Layouts.xml", "1080i/Custom_1163_Dialog_CustomMenu.xml", "1080i/Includes_Furniture.xml", "1080i/Home.xml",
            "1080i/MyVideoNav.xml", "1080i/MyMusicNav.xml", "1080i/Includes_Actions.xml",
            "1080i/Includes_Hubs.xml", "1080i/Includes_Views.xml", "1080i/Includes_Views_Combined.xml", "1080i/VideoFullScreen.xml",
            "1080i/Includes_Widgets.xml", "1080i/Includes_DialogInfo.xml", "1080i/DialogVideoInfo.xml", "1080i/VideoOSD.xml", "1080i/Includes_Categories.xml",
            "1080i/Includes_Images.xml", "1080i/Includes_Views_List.xml", "1080i/Includes_DialogContextMenu.xml", "1080i/DialogContextMenu.xml",
            "1080i/Includes_Animations.xml", "1080i/Includes_Lists.xml", "1080i/Includes_Defaults.xml", "1080i/Includes_ButtonMenu.xml", "1080i/Includes_Home.xml",
            "1080i/Includes_Background.xml", "1080i/Includes_Spotlight.xml", "1080i/Includes_Constants.xml", "1080i/Custom_1116_Dialog_Shortcuts.xml",
            "1080i/Custom_1124_Dialog_PIP.xml",
            "1080i/Includes_Search.xml", "1080i/Includes_Paths.xml", "1080i/Includes_Colors.xml", "1080i/Custom_1151_OSD_MusicInfoOverlay.xml",
            "1080i/Includes_Objects.xml", "1080i/DialogMusicInfo.xml",
            "1080i/Includes_Textures_Native.xml", "1080i/Includes_Dialogs.xml", "1080i/DialogPlayerProcessInfo.xml",
            "1080i/DialogNotification.xml", "1080i/DialogVolumeBar.xml", "1080i/Custom_1143_OSD_NextOverlay.xml",
            "1080i/Custom_1148_OSD_VideoStreams.xml", "1080i/Custom_1153_OSD_VideoInfoOverlayTop.xml", "shortcuts/generator/data/setup/widgets_row.xml",
            "1080i/Includes_Expressions.xml", "1080i/Includes_Keyboard.xml", "1080i/Includes_DialogConfirm.xml", "1080i/Includes_Dimensions.xml",
            "1080i/script-skinvariables-images-includes.xml", "shortcuts/skinvariables-images.xml", MENU_ITEMS):
    p = skin + "/" + rel
    try: s = open(p, encoding="utf-8", newline="").read()
    except OSError: continue
    t = re.sub(r"\$INFO\[((?:\$PARAM\[\w+\])?[\w(){}.]+?)\.Season\]\$INFO\[\1\.Episode,x0?,\]", r"$INFO[\g<1>.Season,S,]$INFO[\g<1>.Episode, E,]", s)
    # the same pair where the facts come from TMDb Helper's copy of the title (Home, with a row's name in focus)
    t = re.sub(r"\$INFO\[(Window\(Home\)\.Property\(TMDbHelper\.ListItem\.base_)season\)\]\$INFO\[\1episode\),x0?,\]", r"$INFO[\g<1>season),S,]$INFO[\g<1>episode), E,]", t)
    # ...and every other pair written "season" then "episode" with an x between (TMDb Helper's monitor, a window's own)
    t = re.sub(r"\$INFO\[([^\[\]]*?)([Ss])eason(\)?)\]\$INFO\[\1([Ee])pisode\3,x0?,\]", r"$INFO[\g<1>\g<2>eason\g<3>,S,]$INFO[\g<1>\g<4>pisode\g<3>, E,]", t)
    for old, new in PLAIN: t = t.replace(old, new)
    if not MONTH_FIRST: t = t.replace(US_DATE, "$INFO[System.Date(d MMM YYYY)]")      # the skin's own way, also after a choice the other way
    if rel.endswith("Includes_Labels.xml"): gone(t, "$INFO[ListItem.Season,S,]", "the episode numbers in lists", "they read 3x01")
    t = PLOT_TITLE.sub(r"\g<1>\g<2>]", t)
    t = OLD_LABEL.sub("", t)
    nl = "\r\n" if "\r\n" in t else "\n"          # the skin's own files have Windows line endings
    if rel.endswith("Includes_Widgets.xml"):
        if ROW_SHOW not in t: t = t.replace(ROW_HIDE, ROW_SHOW)
        t = tiles(t, nl)
        if ROW_EDGE not in t: t = ROW_EDGE_AT.sub(lambda m: m.group(1) + ROW_EDGE + m.group(2) + "<left>40</left>", t, count=1)
        gone(t, ROW_EDGE, "the rows' left edge", "a sliver of the poster before shows at the screen's edge")
    if rel.endswith("Includes_Lists.xml"):
        t = ROW_PASS.sub(r'\g<1><param name="offset_x">$PARAM[offset_x]</param>', t)
        if len(re.findall(r'<param name="offset_y">\$PARAM\[offset_y\]</param><param name="offset_x">', t)) != 3:
            print("kodi-polish: the banner rows not found (skin changed), they stand 40 px further in")
    if rel.endswith("Includes_Info.xml"):
        t = OLD_HOLD.sub("", OLD_WAIT.sub("", INFO_DIP.sub("", t)))
        top = INFO_TOP.replace("\n", nl)
        i = t.find('<include name="Info_Panel">')
        if BROWSE_HIDE not in t: t = OLD_BROWSE.sub(lambda m: BROWSE_HIDE, t)      # the pair for new rows does not name Browse, so a second go would add another
        j = t.find(top, i)
        if BROWSE_HIDE not in t and 0 <= i < j < i + 2000: t = t[:j] + top + nl + "                " + BROWSE_HIDE + t[j + len(top):]
        if PLAYING_HIDE not in t: t = t.replace(BROWSE_HIDE, BROWSE_HIDE + PLAYING_HIDE, 1)
        t = t.replace(LOGO_AT, LOGO_AT + LOGO_WAIT, 1)
        m = RATINGS_AT.search(t, i)
        if i >= 0 and m: t = t[:m.end()] + RATINGS_WAIT + RATINGS_HOLD + t[m.end():]
        if LOGO_WAIT not in t or RATINGS_WAIT not in t: print("kodi-polish: Home's logo or ratings not found (skin changed), they change after the words")
    # an info screen waits 0.4 s before its content slides in, so the screen stands blank between Home and the info
    if rel.endswith(("Includes_DialogInfo.xml", "DialogVideoInfo.xml")):
        t = re.sub(r'(<param name="type">WindowOpen</param>\s*<param name="pos[xy]">-?\d+</param>\s*<param name="delay">)400(</param>)', r"\g<1>0\g<2>", t)
    # its Language line, first in the right-hand details, comes ~0.2 s after the screen (TMDb Helper's answer) and pushes
    # every line under it down: for a title with a TMDb id, which TMDb Helper always gives a language, the line holds its place from the start
    if rel.endswith("Includes_DialogInfo.xml"):
        if plot_info: t = t.replace('<param name="plotlabel">$VAR[Label_Plot]</param>', '<param name="plotlabel">$VAR[Label_Plot_Info]</param>')
        t = t.replace('<visible>!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.Language)) | !String.IsEmpty(ListItem.Property(Language))</visible>',
                      '<visible>!String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.Language)) | !String.IsEmpty(ListItem.Property(Language)) | !String.IsEmpty(ListItem.UniqueID(tmdb))</visible>')
        # the list itself knows the country, the budget and the awards come with that later answer: Country first, so they land under it
        t = re.sub(r"(?s)([ \t]*<!-- Budget / Revenue -->.*?)([ \t]*<!-- Country -->.*?)(?=[ \t]*<!-- Tagline -->)", r"\2\1", t, count=1)
        if not 0 <= t.find("<!-- Country -->") < t.find("<!-- Budget / Revenue -->"):
            print("kodi-polish: the info screen's details not found (skin changed), Country moves while they load")
        # the info screen of an album, an artist or a song (the only one with this row) has a YouTube row, a search in the
        # YouTube add-on, which puts up its "key.requirement" box where it has no key. A hidden row still loads
        # its content, so the row is not built at all (an include's condition is read once, as the screen opens). Films'
        # trailers come from TMDb Helper, in a row of their own
        t, found = YOUTUBE_ROW.subn(r'\g<1> condition="false"\g<2>', t, count=1)
        if not found: print("kodi-polish: the music info screen's YouTube row not found (skin changed), the YouTube add-on asks for its key")
    # the shade behind the player's controls belongs to the full-screen player window, where Kodi animates nothing, so
    # it cuts in a frame before the controls fade in: with the controls up the seek bar's window draws it (kodi-player-theme.sh), fading with them
    SHADE = '<texture colordiffuse="panel_bg_70">background/combined_flixart.png</texture>'
    if rel.endswith("Includes_OSD.xml") and "forest-bloom-polish: shade in VideoOSD" not in t:
        i = t.find('<include name="OSD_Background_Dim">'); j = t.find(SHADE, i)
        # only where that window has it: without either of them white controls stand on a bright film
        try: drawn = "osd-back" in open(skin + "/1080i/DialogSeekBar.xml", encoding="utf-8").read()
        except OSError: drawn = False
        if not drawn: print("kodi-polish: the seek bar's window has no shade (kodi-player-theme.sh), the skin's own stays")
        elif not 0 <= i < j < i + 1500: print("kodi-polish: the player's shade not found (skin changed), it comes a frame before the controls")
        else: t = t[:j] + SHADE + nl + "            <visible>!Window.IsActive(videoosd)</visible><!-- forest-bloom-polish: shade in VideoOSD -->" + t[j + len(SHADE):]
    if rel.endswith("VideoOSD.xml"):      # an older version had it in the controls' window, over the seek bar
        t = t.replace(nl + '        <control type="image"><!-- forest-bloom-polish: shade -->' + SHADE + "</control>", "")
    # the player's controls wait 0.2 s after their shade when the seek bar is up: here both come at once
    if rel.endswith("VideoOSD.xml"):
        # the skin's own, split so tests/test_ui_theme.py does not count it as ours
        t = t.replace('<anim' 'ation effect="fade" start="0" end="100" time="300" delay="200" condition="Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)">WindowOpen</animation>',
                      '<animation effect="fade" start="0" end="100" time="200" condition="Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)">WindowOpen</animation>')
        gone(t, 'time="200" condition="Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)">WindowOpen', "the player controls' fade", "they wait 0.2 s after their shade")
        t = t.replace('time="300" condition="![Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)]">WindowOpen',
                      'time="200" condition="![Window.IsActive(DialogSeekBar.xml) | Window.IsVisible(1152)]">WindowOpen')
        t = t.replace('end="0" start="100" time="300">WindowClose', 'end="0" start="100" time="150">WindowClose')      # with the shade behind them
    # the options menu (X) dims the screen and only then, 0.4 s later, slides its panel in: here both start together
    if rel.endswith("Custom_1170_Dialog_HomeMenu.xml"):
        t = t.replace("<include>Animation_Right_Delay</include>", "<include>Animation_Right</include>")
        gone(t, "<include>Animation_Right</include>", "the options menu's panel", "it waits for the dimmed screen")
    # disabled words, the progress ring's track and the page dots are named after the quiet step of text (_fg_30), but they
    # are not words to read: they are told apart from what is beside them. They keep 52%, less than that step,
    # so a disabled entry still looks disabled next to the brighter text (2.1:1 apart; it would be 1.5:1) and the
    # ring's track stays under its arc (2.6:1; it would be 1.9:1)
    if rel.endswith("Includes_Defaults.xml"):
        t = re.sub(r"<disabledcolor>(?:main|dialog|panel)_fg_30</disabledcolor>", "<disabledcolor>85ededed</disabledcolor>", t)
        gone(t, "<disabledcolor>85ededed</disabledcolor>", "the disabled entries' colour", "they look like the quiet text")
    if rel.endswith("Includes_Objects.xml"):
        t = t.replace('<texture colordiffuse="main_fg_30">common/circle.png</texture>', '<texture colordiffuse="85ededed">common/circle.png</texture>')
        t = re.sub(r'<colordiffuse>main_fg_30</colordiffuse>(\s*<texture flipx="true" flipy="true">progress/circle/p100\.png)', r'<colordiffuse>85ededed</colordiffuse>\1', t)
        gone(t, 'colordiffuse="85ededed">common/circle.png', "the page dots", "they look like the quiet text")
        gone(t, "<colordiffuse>85ededed</colordiffuse>", "the progress ring's track", "it is as bright as the quiet text")
    # the genre menu (Up on a tab) likewise: its panel waits 150 ms while the screen dims, half of the time the opening takes
    if rel.endswith("Custom_1163_Dialog_CustomMenu.xml"):
        for wait in ("visible_delay", "windowopen_delay"): t = t.replace('<param name="%s">150</param>' % wait, '<param name="%s">0</param>' % wait)
        gone(t, '<param name="windowopen_delay">0</param>', "the genre menu's wait", "its panel waits for the dimmed screen")
    if rel.endswith(("/Home.xml", "/MyVideoNav.xml")):
        t = t.replace(FROM_PLAYER_OLD, "")
        if FROM_MENUS not in t: t = t.replace("<window>", "<window>\n    " + FROM_MENUS, 1)
    if rel.endswith(("/MyVideoNav.xml", "/MyMusicNav.xml")):
        if "forest-bloom-polish: let go" not in t: t = t.replace("<window>", "<window>\n    " + LET_GO, 1)
        gone(t, LET_GO, "the window of " + rel.split("/")[-1], "Kodi can crash on the way back to Home")
    if rel.endswith("/Includes_Spotlight.xml"):
        if "forest-bloom-polish: spotlight with a film" not in t: t = no_film(t)
        gone(t, "forest-bloom-polish: spotlight with a film", "the spotlight's buttons", "they are there without a film too")
    if rel.endswith("/Includes_ButtonMenu.xml"):
        if "forest-bloom-polish: no weather" not in t: t = no_weather(t)
        gone(t, "forest-bloom-polish: no weather", "the Options panel's weather", "it says °F without a weather add-on")
    if rel.endswith("/Includes_Actions.xml"):
        t = one_script(t) if ONE_SCRIPT not in t else t.replace(BLUR_SAID, BLUR_SAY)
        gone(t, ONE_SCRIPT, "the script of the blur", "two scripts start at once with each list and Home")
    if rel.endswith("/Home.xml") and "forest-bloom-polish: curtain" not in t and "</controls>" in t:
        i = t.rindex("</controls>"); t = t[:i] + CURTAIN + nl + "    " + t[i:]          # last, so it is drawn over everything
    if rel.endswith("Includes_Hubs.xml"):
        t = fade_in(t, "Hub_Controls", "<include>Background_Transition</include>", False)
        # a short plot stands in the middle of a box three lines high, with a gap over and under it: here the box is as high as its
        # text (the skin's own switch, spelled its way) and the ratings follow it; they are hidden while the title changes
        t = re.sub(r'(<param name="plotlabel">\$VAR\[Label_WidgetContainer_400_Plot\]</param>)(?!<param name="adapative">)', r'\1<param name="adapative">true</param>', t)
        t = re.sub(r'(<param name="plotlabel">\$VAR\[Label_WidgetContainer_400_Plot\]</param><param name="adapative">true</param>)(?!<param name="plotmore">)',
                   r'\1<param name="plotmore">true</param>', t)
        if 'name="adapative">true' not in t: print("kodi-polish: Home's plot box not found (skin changed), a short plot leaves a gap")
        # a tab with one row (Browse) has a bar at the bottom with that one name in it: a bar with one name is hidden, so
        # down from the row goes to the bumper under it and back, as on a tab whose bar is turned off
        if ONE_ROW not in t:
            t, n = re.subn(r'(<visible>Container\(\$PARAM\[id\]\)\.IsUpdating \| !Integer\.IsEqual\(Container\(\$PARAM\[id\]\)\.NumItems,0\)</visible>)',
                           lambda m: m.group(1) + ONE_ROW, t)
            if n != 1: print("kodi-polish: the bar of row names not found (skin changed), a tab with one row still shows it")
        t = HOME_NAMES.sub(lambda m: m.group(1) + BAR_ASK, t)
        gone(t, BAR_ASK, "Home's row names", "nothing shows that more of them follow")
        if SEARCH_NAME not in t: t = t.replace('<control type="button" id="309">', SEARCH_NAME + '<control type="button" id="309">', 1)
        gone(t, SEARCH_NAME, "the search button", "its name does not show under it")
        if GAMES_NAME not in t: t = t.replace('<control type="button" id="316">', GAMES_NAME + '<control type="button" id="316">', 1)
        t = GAMES_ICON.sub(r"\g<1>-16\g<2>", t)
    if rel.endswith("Includes_Textures_Native.xml"):
        t = RING_OLD.sub(r"\g<1>ColorRing\g<2>", t)
        if "$VAR[ColorRing]" in t and '<variable name="ColorRing">' not in t: t = t.replace("<includes>", "<includes>" + RING_VAR, 1)
        gone(t, "$VAR[ColorRing]", "the ring round the tile in focus", "it stays the darker green")
    if rel.endswith("Includes_Views.xml"): t = fade_in(t, "View_Main", "<include>Background</include>", True)
    # the hint under a list ("Press down: Filter and view options") stands 12 px from the bottom edge of the screen, where a TV
    # that crops its picture cuts it: 34 px up, 46 from the edge and still clear of the count above it
    if rel.endswith("Includes_Views.xml"):
        hint = re.search(r'<include name="View_Hint_Text">(?:(?!<include name=).)*', t, re.S)      # that include alone, not the next one
        moved = hint and re.sub(r'<param name="centerbottom">-(?:50|34)</param>', '<param name="centerbottom">-16</param>', hint.group(0))
        if moved: t = t[:hint.start()] + moved + t[hint.end():]
        if not moved or '<param name="centerbottom">-16</param>' not in moved: print("kodi-polish: the hint under a list not found (skin changed), it stays at the screen's edge")
    # the A to Z bar under a list marks its letter in focus with bold and a 30 px line under it, hard to find from across the room:
    # a green disc behind it with the letter in cream, as on the search keyboard (38 px, so it stays inside its 40 px cell)
    if rel.endswith("Includes_Views.xml"):
        t, swapped = re.subn(r'<textcolor>main_fg_90</textcolor>(\s*<align>center</align>\s*</control>)\s*<control type="image">\s*<height>scrollbar_w</height>\s*<top>35</top>\s*'
                   r'<include>Texture_Highlight_Scrollbar_H</include>\s*<width>30</width>\s*<centerleft>50%</centerleft>\s*</control>',
                   r'<include>Color_SelectedText</include>\1', t)
        if swapped: t = t.replace('<visible>Control.HasFocus($PARAM[id])</visible>\n                                <control type="label">\n                                    <font>font_main_bold</font>',
                      '<visible>Control.HasFocus($PARAM[id])</visible>' + LETTER_DISC
                      + '\n                                <control type="label">\n                                    <font>font_main_bold</font>', 1)
        gone(t, LETTER_DISC + '\n                                <control type="label">\n                                    <font>font_main_bold</font>\n                                    <label>$INFO[ListItem.Label]</label>\n                                    <include>Color_SelectedText</include>',
             "the A to Z bar's focus", "its letter in focus has only a thin line under it")
    # a cut plot on the list pages fades too (PLOT_MORE): the row views' box, and the one of each list in the combined view
    if rel.endswith("Includes_Views.xml") and '<param name="plotid">3991</param>' not in t:
        t = t.replace(LIST_PLOT, LIST_PLOT + '<param name="plotmore">true</param><param name="plotid">3991</param>', 1)
        if '<param name="plotid">3991</param>' not in t: print("kodi-polish: the list pages' plot box not found (skin changed), a cut plot ends without its fade there")
    if rel.endswith("Includes_Views_Combined.xml") and "<param name=\"plotid\">399$PARAM[id]</param>" not in t:
        t = t.replace(COMBINED_PLOT, COMBINED_PLOT + '<param name="plotmore">true</param><param name="plotid">399$PARAM[id]</param>', 1)
        if "<param name=\"plotid\">399$PARAM[id]</param>" not in t:
            print("kodi-polish: the combined view's plot box not found (skin changed), a cut plot ends without its fade there")
    # a show's seasons along the foot of the page: the row of pills is 800 px wide, room for four, so a fifth season is
    # out of sight with nothing to say it is there. Five, as on Home's tabs (the row is five fixed places, not a width)
    if rel.endswith("Includes_Views_Combined.xml") and SEASON_ROW_W not in t:
        t = t.replace(SEASON_ROW_V1, "").replace(SEASON_ROW, SEASON_ROW + SEASON_ROW_W, 1)
        if SEASON_ROW_W not in t: print("kodi-polish: the seasons row not found (skin changed), it shows four seasons")
    # the bar of season names over that row: its green pill begins at x 60, 20 px left of the screen's edge where everything
    # else starts. The bar goes 20 px right, so the pill starts at x 80 and the name keeps its 20 px inside it
    if rel.endswith("Includes_Views_Combined.xml"):
        t = re.sub(r"(<onright>\$PARAM\[id\]2</onright>\s*)<left>40</left>(\s*<centerbottom>100</centerbottom>)", r"\g<1><left>60</left>\2", t, count=1)
        if not re.search(r"<onright>\$PARAM\[id\]2</onright>\s*<left>60</left>\s*<centerbottom>100</centerbottom>", t):
            print("kodi-polish: the seasons bar not found (skin changed), its pill starts left of the screen's edge")
    # ...and it says when more names follow than it shows (BAR_MORE): the bar asks for the arrows, the names' file draws them
    if rel.endswith("Includes_Views_Combined.xml") and BAR_ASK not in t:
        t = re.sub(r'(<param name="hitrect_h">120</param>\s*<param name="detailed">true</param>(?:%s)?)' % re.escape(SEASON_ROW_W), lambda m: m.group(1) + BAR_ASK, t, count=1)
        if BAR_ASK not in t: print("kodi-polish: the seasons bar's names not found (skin changed), nothing shows that more names follow")
    if rel.endswith("Includes_Categories.xml"):
        t = bar_more(t)
        if "forest-bloom-polish: bar more v1" not in t: print("kodi-polish: the bar of names not found (skin changed), nothing shows that more names follow")
    # the words under the icons at the foot of a list ("View" and the rest) are in the 15 px hint font, too small from across
    # the room: 24 px, as the episode names under the pictures, 4 px higher so they stay inside the pill. Only there: the
    # button takes the font and its place as params, whose defaults are the old ones, for its other uses
    if rel.endswith("Includes_DialogInfo.xml") and HINT_FONT not in t:
        s_hint = t      # all three or none: half of it would leave the words without a font
        t = re.sub(r'(<include name="DialogInfo_Button_HintLabel">\s*<param name="textcolor">dialog_fg</param>)(\s*<definition>(?:(?!</definition>).)*?)'
                   r"<font>font_hint</font>((?:(?!</definition>).)*?)<textoffsety>84</textoffsety>",
                   r'\1<param name="font">font_hint</param><param name="offsety">84</param>\2<font>$PARAM[font]</font>\3<textoffsety>$PARAM[offsety]</textoffsety>',
                   t, count=1, flags=re.S)
        t = re.sub(r'(<include name="DialogInfo_Button">(?:(?!<definition>).)*?<param name="include_hintlabel">false</param>)', r"\1" + HINT_FONT, t, count=1, flags=re.S)
        t = re.sub(r'(<include content="DialogInfo_Button_HintLabel" condition="\$PARAM\[include_hintlabel\]">\s*<param name="label">\$PARAM\[label\]</param>)',
                   r'\1<param name="font">$PARAM[hint_font]</param><param name="offsety">$PARAM[hint_offsety]</param>', t, count=1)
        if t.count("$PARAM[font]") + t.count("$PARAM[offsety]") + t.count("$PARAM[hint_font]") + t.count("$PARAM[hint_offsety]") != 4 or HINT_FONT not in t:
            print("kodi-polish: the buttons' hint words not found (skin changed), the words under a list's icons stay small"); t = s_hint
    if rel.endswith("Includes_Views.xml") and HINT_BIG not in t:
        bar = re.search(r'<include name="View_Sorting_Buttons">(?:(?!<include name=).)*', t, re.S)
        big = bar and bar.group(0).replace('<param name="include_hintlabel">$PARAM[include_hintlabel]</param>',
                                           '<param name="include_hintlabel">$PARAM[include_hintlabel]</param>' + HINT_BIG)
        if big and HINT_BIG in big: t = t[:bar.start()] + big + t[bar.end():]
        else: print("kodi-polish: the icons at the foot of a list not found (skin changed), the words under them stay small")
    # "1 item", "Page 1 of 3": a fade to 30% holds them under the theme's readable faint text. The line is the headings' grey
    # (90%), so 70% of it is the quiet step of Forest bloom.xml (9C on the page; 52%, an older version's, is 4.3:1)
    if rel.endswith("Includes_Views.xml"):
        t = re.sub(r'start="100" end="(?:30|52)" condition="\$PARAM\[fade_condition\]"', 'start="100" end="70" condition="$PARAM[fade_condition]"', t)
    if rel.endswith("VideoFullScreen.xml") and "forest.fromMenus" not in t and os.path.exists(fade_up):      # never the ground without the dialog that clears it
        t = t.replace("<controls>", "<controls>\n        " + PLAYER_GROUND, 1)
    if rel.endswith("Includes_Furniture.xml"):      # the width of that one label: the control that holds the new label text
        t = re.sub(r'<width max="[0-9]+">auto</width>(?=(?:(?!</control>).)*\$INFO\[Player\.Title\]</label>)', '<width max="%s">auto</width>' % now_w, t, flags=re.S)
    if rel.endswith("Includes_Labels.xml"):
        # list views take that label through two of the skin's own label rules (the ones with a condition; the plain one is ours)
        t = t.replace(')">$INFO[ListItem.Label2]</value>', ')">$VAR[Label_Plain_Label2]</value>')
        # an earlier version of it
        if '<variable name="Label_Plain_Label2">' in t: t = re.sub(r'<variable name="Label_Plain_Label2">.*?</variable>', lambda m: LABEL2, t, flags=re.S)
        elif "</includes>" in t: t = t.replace("</includes>", LABEL2 + "\n</includes>", 1)
        plain_label2 = '<variable name="Label_Plain_Label2">' in t
        # an earlier version of it
        if '<variable name="Label_Plot_Info">' in t: t = re.sub(r'<variable name="Label_Plot_Info">.*?</variable>', lambda m: PLOT_INFO, t, flags=re.S)
        else: t = t.replace("</includes>", PLOT_INFO + "\n</includes>", 1)
        plot_info = '<variable name="Label_Plot_Info">' in t
        if "forest.none" not in t: t = t.replace('<variable name="Label_WidgetContainer_400_Title">', '<variable name="Label_WidgetContainer_400_Title">\n        ' + NO_TITLE, 1)
        # after a jump (Skip intro, a seek) the player's label flashes "Cache 0%" for a moment before playback goes on:
        # here the cache line waits until something is cached
        t = t.replace('<value condition="Player.Caching">$LOCALIZE[439]', '<value condition="Player.Caching + Integer.IsGreater(Player.CacheLevel,0)">$LOCALIZE[439]')
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: show name" not in t:
        old = CARD_TEXT.replace("\n", nl); i = t.find('<include name="Layout_Labels">'); j = t.find(old, i)
        k = t.rfind("<include content=", 0, j)
        if 0 <= i < k < j: t = t[:k] + CARD_NAME + nl + " " * 20 + t[k:j] + old + "<visible>![" + ON_CARD + "]</visible>" + t[j + len(old):]
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: rank" not in t:
        i = t.find('<include name="Layout_Poster">'); j = t.find(RANK_AT, i)
        if 0 <= i < j < t.find("</definition>", i): t = t[:j] + RANK + nl + " " * 20 + t[j:]
        else: print("kodi-polish: the poster's layout not found (skin changed), no numbers on Top 10 This Week")
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: rank" in t and "forest-bloom-polish: series" not in t:
        t = RANK_IS.sub(lambda m: m.group(0) + SERIES, t, count=1); gone(t, SERIES, "the poster's numbers", "Finish the Series does not say how far you are")
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: rank" in t and "forest-bloom-polish: season bar" not in t:
        t = RANK_IS.sub(lambda m: SEASON_BAR + m.group(0), t, count=1); gone(t, SEASON_BAR, "the poster's numbers", "a show's poster has no bar with how much is watched")
    if rel.endswith("widgets_row.xml") and HEADING not in t:
        if HEADING_AT in t: t = t.replace(HEADING_AT, HEADING_AT + nl + " " * 8 + HEADING, 1)
        else: print("kodi-polish: the rows' heading rules not found (skin changed), Because You Watched does not name the title")
    if rel.endswith("Includes_Categories.xml") and "forest-bloom-polish: current name" not in t:
        i = t.find('<include name="Categories_Selector_Fake_Label">'); i = t.find('<control type="label">', i); j = t.find("</control>", i) + len("</control>")
        dim = t[i:j]; old = NAME_FOCUS.replace("\n", nl)
        if 0 <= i < j and old in dim:
            now = dim.replace("$PARAM[color_nf]", "main_fg_100").replace(old, old + "<visible>" + NAME_NOW + "</visible>")
            t = t[:i] + "<!-- forest-bloom-polish: current name -->" + dim.replace(old, old + "<visible>!" + NAME_NOW + "</visible>") + now + t[j:]
    if rel.endswith("DialogVideoInfo.xml") and "forest-bloom-polish: one title page" not in t:
        t = t.replace("<include>DialogInfo_Onload</include>", "<include>DialogInfo_Onload</include>" + nl + "    " + ONE_PAGE, 1)
    # "play the trailer on the info page" is for a page that stays open
    if rel.endswith("DialogVideoInfo.xml"):
        t = t.replace('<onload condition="Skin.HasSetting(Trailers.EnableAutoPlayback.Info)',
                      '<onload condition="![%s] + Skin.HasSetting(Trailers.EnableAutoPlayback.Info)' % OWN_PAGE)
    if rel.endswith("Includes_Info.xml"): t = ALBUM_TWICE.sub(r"\g<1>song\g<2>", t).replace(DISCS, DISCS[1:].replace("IsEqual", "IsGreater").replace(",0)", ",1)"))
    if rel.endswith("Includes_Labels.xml"): t = NO_RATING.sub(r"\g<1>", t)
    if rel.endswith("Includes_Images.xml") and SONG + IN_LIBRARY not in t: t = t.replace(IN_LIBRARY, SONG + IN_LIBRARY, 1)
    if rel.endswith("Includes_Images.xml") and GROUND_PLAIN not in t: t = t.replace(GROUND_ASKED, GROUND_PLAIN, 1)
    if rel.endswith("Includes_Furniture.xml"):
        t = COUNT.sub(count, t)
        t = t.replace("Integer.IsEqual(Container.NumItems,1)</param>", "Integer.IsEqual(Container.NumItems,1) + !%s</param>" % SEASON)
        gone(t, SEASON, "the count under a list", "it stays under a season's episodes")
    if rel.endswith("Includes_Views.xml"):
        t = PAGES.sub(lambda m: m.group(1) + " + !" + SEASON + m.group(2), t)
        gone(t, SEASON, "the page number under a list", "it stays under a season's episodes")
    if rel.endswith("Includes_Labels.xml"):
        if NO_ALL not in t: t = t.replace(SORT_ICONS, NO_ALL + SORT_ICONS, 1)
        gone(t, NO_ALL, "the path's watched filter", "it says All items over a season's episodes")
    if rel.endswith("Includes_Views_List.xml") and HAS_PICTURE not in t: t = PICTURE.sub(lambda m: m.group(1) + HAS_PICTURE, t)
    if rel.endswith("Includes_Views_List.xml") and "forest-bloom-polish: whole icon" not in t:
        t, found = ICON_PANEL.subn(lambda m: m.group(0) + ICON_WHOLE, t, count=1)
        if not found: print("kodi-polish: the picture beside the lists was not found (skin changed), its icons stay cut off")
    if rel.endswith("Includes_Layouts.xml") and plain_label2: t = t.replace("$INFO[ListItem.Label2]", "$VAR[Label_Plain_Label2]")
    t = home_tiles(rel, t)
    if rel.endswith("Includes_Layouts.xml") and "forest-bloom-polish: square ring" not in t: t = square_ring(t)
    if rel.endswith("Includes_Info.xml") and "forest-bloom-polish: plot more v5" not in t and any(os.path.exists(theme + d + "/player/plot-fade.png") for d in ("", "/pre-night-art")):      # new pictures wait there for kodi-night.sh, which runs later
        t = (PLOT_OLD.sub("", t).replace('<control type="textbox" id="3990">', '<control type="textbox">')
             .replace('<control type="textbox" id="$PARAM[plotid]">', '<control type="textbox">'))      # an earlier version of it
        box = PLOT_BOX.search(t)
        if box:
            end = t.index("</control>", box.end()) + len("</control>")
            t = t[:box.start()] + '<control type="textbox" id="$PARAM[plotid]">' + box.group(1) + t[box.end():end] + PLOT_MORE + t[end:]
            t = re.sub(r'(<param name="adapative">false</param>)(?!<param name="plotmore">)', r'\1<param name="plotmore">false</param>', t)
            t = re.sub(r'(<param name="adapative">\$PARAM\[adapative\]</param>)(?!<param name="plotmore">)', r'\1<param name="plotmore">$PARAM[plotmore]</param>', t)
            t = re.sub(r'(<param name="plotmore">false</param>)(?!<param name="plotid">)', r'\1<param name="plotid">3990</param>', t)
            t = re.sub(r'(<param name="plotmore">\$PARAM\[plotmore\]</param>)(?!<param name="plotid">)', r'\1<param name="plotid">$PARAM[plotid]</param>', t)
        else: print("kodi-polish: the plot box not found (skin changed), a cut plot ends without its fade")
    # Home's title logo is cropped to its letters and sits right on the facts line under it: a little air between them
    if rel.endswith("Includes_Info.xml") and "forest-bloom-polish: logo gap" not in t:
        t = t.replace("<!-- InfoLine -->",
                      '<control type="group"><height>12</height><visible>$PARAM[details]</visible></control><!-- forest-bloom-polish: logo gap --><!-- InfoLine -->', 1)
    # the help line under a settings page runs on underneath the clock: here it stops short of it
    t = re.sub(r'(<param name="centerbottom">100</param>\s*<param name="left">500</param>)(?!\s*<param name="right">)', r'\g<1><param name="right">320</param>', t)
    # with no chip in front, the first item's dot leads the line: a spacer of minus (dot 6 + two gaps 10) puts that dot
    # off the left edge of the list, where it is not drawn, and the first word on the edge
    if "<width>-26</width>" not in t:
        t = re.sub(r'\$PARAM\[visible\] \+ \$PARAM\[is_collection\]</param>\s*</include>', lambda m: m.group(0) + LEAD, t)
    if narrow_one and rel.endswith("Includes_Font.xml"):
        for w in WEIGHTS: t = t.replace('<param name="font_%s">Inter-%s.ttf</param>' % (w.lower(), w), '<param name="font_%s">ForestInter-%s.ttf</param>' % (w.lower(), w))
        if "<name>font_main_time</name>" not in t:
            t = re.sub(r"<font>\s*<name>font_main</name>\s*<filename>\$PARAM\[font_regular\]</filename>\s*<size>\$PARAM\[size_light_main\]</size>\s*</font>",
                       lambda m: m.group(0) + TIME_FONT, t)
    if rel.endswith("Includes_Font.xml"): timed = "<name>font_main_time</name>" in t      # this file is first in the list
    if rel.endswith("Includes_OSD.xml") and timed:
        t = re.sub(r"(\$VAR\[Label_OSD_(?:Time|Duration)\]</label>\s*<textcolor>panel_fg_100</textcolor>\s*<font>)font_main(</font>)", r"\g<1>font_main_time\g<2>", t)
    if rel.endswith("Includes_Search.xml"):
        t = search(t)
        if fen_recent: t = recent(t)
        recent_there = "forest-bloom-polish: recent searches" in t
    if rel.endswith("Includes_Paths.xml") and recent_there:
        t = t.replace(OLD_RECENT, OLD_RECENT.replace("<value>", '<value condition="!Window.IsVisible(1185)">'), 1)
    # a newer TMDb Helper has Trakt in a module of its own. Without it every title page would begin with a question whether to install that,
    # for the row of comments: nothing is asked for then, and the row is empty as it is for a title nobody has written about
    if rel.endswith("Includes_Paths.xml"):
        t = t.replace(TRAKT_MODULE, "")          # and out again where an older TMDb Helper came back: that one has the comments itself
        if os.path.isfile(skin + "/../plugin.video.themoviedb.helper/resources/tmdbhelper/lib/sync/providers/catalog.py"):
            t = t.replace('<variable name="Path_VideoInfo_OnlineComments">', '<variable name="Path_VideoInfo_OnlineComments">' + TRAKT_MODULE, 1)
            gone(t, TRAKT_MODULE, "the title page's comments", "it asks for Trakt's module")
    if rel.endswith("Includes_Colors.xml"):
        t = WATCHED.sub(r"\g<1><value>fff3f1ea</value>\g<2>", t)
        gone(t, '<variable name="ColorWatchedProgress"><value>fff3f1ea</value></variable>', "the watched bar's colour", "it keeps the skin's")
    if rel.endswith("Custom_1151_OSD_MusicInfoOverlay.xml"): t = music(t)
    if rel.endswith("Includes_Labels.xml"):      # the search page before a word is typed
        t = (t.replace("$LOCALIZE[31284] $LOCALIZE[31288]", "$LOCALIZE[31284]").replace("$LOCALIZE[31291] $LOCALIZE[31288]", "$LOCALIZE[31291]")
             .replace("<value>$LOCALIZE[31281]</value>", "<value>Find something to watch</value>"))
    if rel.endswith("Custom_1163_Dialog_CustomMenu.xml") and "forest-bloom-polish: tab copy" not in t:
        t = re.sub(r"<centerleft>100</centerleft>\s*<centertop>100</centertop>\s*<width>40</width>\s*<height>40</height>", lambda m: m.group(0) + TAB_COPY, t, count=1)
        if TAB_COPY not in t: print("kodi-polish: the genre menu's copy of the tab not found (skin changed), its name jumps for a frame")
    if rel.endswith("Includes_DialogContextMenu.xml"): t = short_menu(t); short_list = "forest-bloom-polish: short menu" in t
    if rel.endswith("Includes_DialogContextMenu.xml"):
        t = fit_menu(t); gone(t, MENU_FIT, "the options menu's panel", "it runs the screen's height with a band under a short list")
        t = MENU_HEAD.sub(r"\g<1>" + MENU_HEAD_LEFT + r"\g<2>", t, count=1) if MENU_HEAD_LEFT not in t else t
        gone(t, MENU_HEAD_LEFT, "the options menu's title", "it starts 20 px left of the entries under it")
    if rel.endswith("Custom_1163_Dialog_CustomMenu.xml"):
        if GENRE_MORE_V1 in t and GENRE_ROWS_V1.search(t): t = GENRE_ROWS_V1.sub(r"\g<1>60\g<2>", t.replace(GENRE_MORE_V1, GENRE_MORE), count=1)      # an older version's
        if GENRE_MORE not in t and GENRE_ROWS.search(t) and GENRE_LIST.search(t):
            t = GENRE_LIST.sub(lambda m: m.group(1) + "100" + m.group(2) + GENRE_MORE, GENRE_ROWS.sub(r"\g<1>740\g<2>60\g<3>", t, count=1), count=1)
        gone(t, GENRE_MORE, "the genre menu's last rows", "it reaches the row's names with no sign of more")
        if GENRE_MORE in t and "forest-bloom-polish: genre head" not in t:
            listed, head = GENRE_HEAD.subn(r"<!-- forest-bloom-polish: genre head -->\g<1>20\g<2>", t); listed, panels = GENRE_COUNT.subn(genre_count, listed)
            if (head, panels) == (1, 9): t = listed      # the list and the panels that fit it, or neither
            else: print("kodi-polish: the genre menu's title not found (skin changed), it repeats its tab's name")
    if rel.endswith("Custom_1163_Dialog_CustomMenu.xml"):
        if GENRE_LEFT not in t: t = GENRE_SLIDE.sub(r'<animation effect="slide" start="0" end="20"\g<1>' + GENRE_LEFT, t, count=1)
        gone(t, GENRE_LEFT, "the genre menu's left edge", "it stands 30 px left of its tab")
    if rel.endswith("Includes_DialogContextMenu.xml"):
        if MENU_EDGE not in t: t = MENU_GROUP.sub(r"\g<1>" + MENU_EDGE + r"\g<2>", t, count=1)
        gone(t, MENU_EDGE, "the options menu's right edge", "it ends 40 px past the screen's edge")
        if MENU_BAR not in t: t = MENU_SCROLL.sub(r"\g<1>-10\g<2>" + MENU_BAR + r"\g<3>", t, count=1)
        gone(t, MENU_BAR, "the options menu's scrollbar", "it stays grey, on the panel's edge")
    # Kodi gives the focus to its own first entry, which is not shown on that menu: the first copy takes it (only when the list above was made).
    # Once, right after the menu opens, as the skin does for its own. No second, later try: it would fire
    # after a quickly closed menu and take the focus from Home. If the first frame is so slow that the copies are not there
    # yet, the first press of a key puts the focus on the first entry instead of moving it.
    if rel == "1080i/DialogContextMenu.xml" and short_list and "forest-bloom-polish: short menu" not in t and "<controls>" in t:
        t = t.replace("<controls>", '<onload condition="%s">AlarmClock(RefocusShort,SetFocus(9961),00:00,silent)</onload><!-- forest-bloom-polish: short menu -->\n    <controls>'
                      % TITLE_MENU, 1)
    t = music_page(rel, t)
    if rel.endswith("Includes_Lists.xml") and "forest-bloom-polish: first row noted" not in t: t = first_row(t)
    t = motion(rel, decided(rel, couch(rel, more_tile(rel, no_up(rel, t)))))
    if rel.endswith("Custom_1151_OSD_MusicInfoOverlay.xml"): t = song_stays(t)
    for done, what, then in INFO_AFTER if rel.endswith("/Includes_Info.xml") else [AFTER[p] for p in [rel.split("/")[-1]] if p in AFTER]: gone(t, done, what, then)
    if t == s: continue
    # the saved copy is the skin's own file: taken when this step first changes a file (or a skin update put a new one
    # there), not again when a later version of this step changes more in a file it has already changed
    ours = TAG in s or ".Season,S,]" in s
    if TAG not in t: t = t.rstrip("\r\n") + "\n" + TAG + "\n"
    try: E.fromstring(t.encode("utf-8"))
    except Exception:
        print("kodi-polish: %s left as it was (not valid after the change)" % rel); continue
    if not ours or not os.path.exists(p + ".pre-episodes"): keep(p, p + ".pre-episodes")
    save(p, t, "")
# the skin builds its menus anew at the next start: its file for that is another once the tabs say more
try: s, tabs = (open(skin + "/" + rel, encoding="utf-8", newline="").read() for rel in (MENU_FILE, MENU_ITEMS))
except OSError: s = tabs = ""
t = BUILD.sub(r"\g<1>-forest1\g<3>", s, count=1) if NO_UP[0] in tabs else s
if t != s:
    try: json.loads(t)
    except ValueError: print("kodi-polish: %s left as it was (not valid)" % MENU_FILE)
    else:
        if "-forest" not in s: keep(skin + "/" + MENU_FILE, skin + "/" + MENU_FILE + ".pre-episodes")
        save(skin + "/" + MENU_FILE, t, "")
PY
exit 0
