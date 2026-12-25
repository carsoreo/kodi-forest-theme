#!/bin/bash
# Batocera user script, and the installer's on both devices: what the settings page needs in the skin.
#  1. "Forest" in Kodi's Settings, the first tile: it opens the page (script.forest.settings).
#  2. Text size "large" (the skin's switch Forest.Large): a second copy of the skin's fonts, a fifth larger. The lines of a plot keep
#     their height, so as many of them fit and none is cut in half; notices, row names and titles get more room.
#  3. Motion "less" (Forest.Less): lists move at once, long plots do not scroll by themselves, pictures change in 150 ms. That no
#     animation takes any time is one word in the skin's addon.xml, which forest_settings.py writes ("pace").
# Both are conditions the skin asks at its start: with neither on, every screen is what it was. forest_settings.py turns the switches.
# Runs on every start of Kodi after the other patches, so all re-apply after a skin update.
# Undo: first set Motion to Full, Text size to Normal and Sounds to Off and start Kodi once: that puts back the skin's addon.xml and Kodi's
# three values for its sounds. Then delete this script and restore the *.pre-ways files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
K=${KODI_DIR:-/userdata/system/.kodi}
A=$K/addons
S=$A/skin.arctic.fuse.2/1080i
MARK="forest-ways v1"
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
"$PY" - "$S" "$MARK" <<'PY'
import os, re, shutil, sys, xml.etree.ElementTree as E
skin, mark = sys.argv[1:3]; note = "<!-- %s -->" % mark          # in the three files that belong together: the health check asks for it in each
place = "<!-- forest-room v3 -->"              # in every other one: a place that is not there is said, and the rest stands
LARGE, LESS = "Skin.HasSetting(Forest.Large)", "Skin.HasSetting(Forest.Less)"
MORE, TITLE = 1.2, 1.1          # the biggest letters are easy to read as they are: they grow by a tenth, so that a title is not cut
CLOSER = 1.25                   # a plot's lines move together a little more than the letters grow: the tails of the last line stay inside the box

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

# ---- what the conditions below bring in. Kodi takes the first of two equal tags, and the first of two equal constants
def when(switch, name): return '<include condition="%s">%s</include>' % (switch, name)
widths = {360: 432, 400: 480, 300: 340, 340: 460, 410: 530}      # how wide a name may get: at the skin's size, and with large text
NEW = {"Includes_Forest.xml": '<include name="Forest_NoScroll"><scrolltime>0</scrolltime></include>'
                              '<include name="Forest_Fade"><fadetime>150</fadetime></include>'
                              '<include name="Forest_NoAutoscroll"><autoscroll>false</autoscroll></include>'
                              '<include name="Forest_Notice"><width>640</width></include>'
                              '<include name="Forest_TwoLines"><height>66</height></include>'
                              '<include name="Forest_NoticeTop"><top>12</top></include>'
                              '<include name="Forest_NoticeBottom"><bottom>12</bottom></include>'
                              '<include name="Forest_TabGap"><itemgap>0</itemgap></include>'
                              '<include name="Forest_TabNames"><itemgap>20</itemgap></include>'
                              '<include name="Forest_TabLeft"><width>40</width></include>'
                              '<include name="Forest_MenuLeft"><width>100</width></include>'
                              '<include name="Forest_Caption"><top>4</top><bottom>2</bottom></include>'
                              '<include name="Forest_PlayerPlot"><top>-14</top><height>76</height></include>'
                              + "".join('<include name="Forest_Wide_%d"><width max="%d">auto</width></include>' % w for w in sorted(widths.items())),
       "Includes_Forest_Less.xml": '<constant name="background_fadetime">150</constant>',
       "Includes_Forest_Large.xml": '<constant name="info_title_w">900</constant>'}

def larger(text):
    """the skin's font includes once more, under other names and larger. The space between the lines of a plot shrinks as the letters grow"""
    out = ""
    for m in re.finditer(r'<include name="(Font_Default\w*)">.*?</definition>\s*</include>', text, re.S):
        block = re.sub(r'(<param name="size_\w+?(_x2)?">)(\d+)', lambda n: n[1] + str(round(int(n[3]) * (TITLE if n[2] else MORE))), m[0])
        block = re.sub(r'(<param name="plot_linespacing_(\w+)">)([\d.]+)', lambda n: n[1] + "%.3f" % (float(n[3]) / (TITLE if n[2] == "head" else CLOSER)), block)
        out += re.sub(r'"(Font_Default\w*)"', r'"\g<1>_Large"', block) + "\n"
    return text.replace("</includes>", out + "</includes>") if out else text

def fontsets(text):
    """each set of fonts in either size"""
    text = re.sub(r"<include>(Font_Default\w*)</include>",
                  lambda m: '<include condition="!%s">%s</include><include condition="%s">%s_Large</include>' % (LARGE, m[1], LARGE, m[1]), text)
    return re.sub(r'<include content="(Font_Default\w*)">(.*?)</include>',
        lambda m: '<include content="%s" condition="!%s">%s</include><include content="%s_Large" condition="%s">%s</include>' % (
        m[1], LARGE, m[2], m[1], LARGE,
        re.sub(r'(<param name="plot_linespacing_(\w+)">)([\d.]+)', lambda n: n[1] + "%.3f" % (float(n[3]) / (TITLE if n[2] == "head" else CLOSER)), m[2])), text, flags=re.S)

def still(text): return re.sub(r"<scrolltime(?![^>]*>0<)", lambda m: when(LESS, "Forest_NoScroll") + m[0], text)
def fades(text): return re.sub(r"<fadetime>(?:200|400|600)<", lambda m: when(LESS, "Forest_Fade") + m[0], text)
def plots(text): return re.sub(r'<autoscroll delay="[1-9]', lambda m: when(LESS, "Forest_NoAutoscroll") + m[0], text)
def wide(text): return re.sub(r'<width max="(%s)">auto' % "|".join(map(str, widths)), lambda m: when(LARGE, "Forest_Wide_" + m[1]) + m[0], text)
def notice(text):
    return re.sub(r'(<include name="Dimension_DialogNotification">.*?)(<width>520</width>)', lambda m: m[1] + when(LARGE, "Forest_Notice") + m[2], text, count=1, flags=re.S)
def lines(text):      # the two lines of a notice, further apart
    def part(m):
        return (m[0].replace("<top>17</top>", when(LARGE, "Forest_NoticeTop") + "<top>17</top>", 1)
                .replace("<bottom>17</bottom>", when(LARGE, "Forest_NoticeBottom") + "<bottom>17</bottom>", 1))
    return re.sub(r'<include name="Furniture_Busy_FloatingText">(?:(?!<include name=).)*', part, text, count=1, flags=re.S)
def five(): path = skin + "/Includes_Categories.xml"; return os.path.exists(path) and 'name="five"' in read(path)          # kodi-tabs-five.sh is in
def tabs(text):       # five tabs beside the Games button end before the picture: they move together. "more" are the seasons and the names of rows
    if not five(): return text
    ask = "$PARAM[five] + " + ("![$PARAM[more]] + " if 'name="more"' in text else "") + LARGE
    for gap, name in ((20, "Forest_TabGap"), (40, "Forest_TabNames")):
        text = re.sub(r'(<include name="Categories_Selector_FakeList">(?:(?!<include name=).)*?)(<itemgap>%d</itemgap>)' % gap,
                      lambda m: m[1] + when(ask, name) + m[2], text, count=1, flags=re.S)
    return text
def genres(text):     # the menu under a tab stands there by the same gaps: 20 less before it and 20 for each tab
    ask = LARGE + " + Skin.String(Hubs.MenuStyle,Text)"
    return text if not five() else re.sub(r'(<orientation>horizontal</orientation>\s*)(<itemgap>20</itemgap>\s*<control type="group">\s*)(<width>80</width>)',
                                          lambda m: m[1] + when(ask, "Forest_TabGap") + m[2] + when(ask, "Forest_MenuLeft") + m[3], text, count=1)
def tabs_left(text):
    return re.sub(r'(<include name="Hub_Categories">(?:(?!<include name=).)*?)(<width>60</width>)',
                  lambda m: m[1] + when(LARGE, "Forest_TabLeft") + m[2], text, count=1, flags=re.S)
def hints(text): return text.replace("<height>55</height>", when(LARGE, "Forest_TwoLines") + "<height>55</height>")
def player(text): return text.replace("<top>-4</top>", when(LARGE, "Forest_PlayerPlot") + "<top>-4</top>", 1)
def captions(text): return text.replace("<top>$PARAM[textbox_offset_y]</top>", when(LARGE, "Forest_Caption") + "<top>$PARAM[textbox_offset_y]</top>")
def known(text):
    return re.sub(r"<includes>", lambda m: m[0]
                  + '<include file="Includes_Forest_Less.xml" condition="%s" /><include file="Includes_Forest_Large.xml" condition="%s" /><include file="Includes_Forest.xml" />'
                  % (LESS, LARGE), text, count=1)
def door(text):
    at = text.find("<item>", text.find('<param name="id">8000</param>'))
    if '<param name="id">8000</param>' not in text or at < 0: return text
    return (text[:at] + "<item><label>Forest</label><label2>Color / Text size / Sounds</label2>"
            "<icon>special://home/addons/script.forest.settings/resources/media/tree.png</icon><visible>System.HasAddon(script.forest.settings)</visible><onclick>RunScript(script.forest.settings)</onclick></item>"
            + text[at:])

# file: (what is done to it, what is missing when it does not take). The first four belong together
TOGETHER = {"Includes.xml": ((known, "the new includes"),), "Includes_Font.xml": ((larger, "larger fonts"),), "Font.xml": ((fontsets, "larger fonts"),)}
EDITS = {"Settings.xml": ((door, "\"Forest\" in the settings: the page is under Add-ons, Program add-ons"),),
         "Includes_Categories.xml": ((wide, "wider names of rows"), (tabs, None), (still, None)), "Includes_Hubs.xml": ((tabs_left, None),),
         "Includes_DialogCustom1163.xml": ((wide, "wider names of genres"),), "Custom_1163_Dialog_CustomMenu.xml": ((genres, None),),
         "Includes_Furniture.xml": ((wide, "wider notices"), (lines, "room between the lines of a notice")),
         "Includes_Dimensions.xml": ((notice, "wider notices"),),
         "Includes_OSD_CastInfo.xml": ((player, "room for the second line in the player's information"),), "Includes_Dialogs.xml": ((hints, "room for the hints' second line"),),
         "Includes_Defaults.xml": ((still, "lists that do not slide"), (plots, "plots that do not scroll")), "Includes_Lists.xml": ((still, "lists that do not slide"),),
         "Includes_Home.xml": ((still, "lists that do not slide"),),
         "Includes_Layouts.xml": ((plots, None), (captions, "room for the second line under a tile")), "Includes_ButtonMenu.xml": ((still, None),),
         "Includes_Spotlight.xml": ((still, None),),
         "Custom_1116_Dialog_Shortcuts.xml": ((still, None),), "Includes_Background.xml": ((fades, None),), "Includes_OSD.xml": ((fades, None),),
         "Includes_Weather.xml": ((fades, None),)}

for name, body in NEW.items():
    text = '<?xml version="1.0" encoding="UTF-8"?>\n<includes>\n%s\n</includes>\n%s\n' % (body, place); E.fromstring(text.encode())
    if not os.path.exists(skin + "/" + name) or read(skin + "/" + name) != text: save(skin + "/" + name, text)

OURS = re.compile(r'<include condition="[^"]*Skin\.HasSetting\(Forest\.(?:Large|Less)\)[^"]*">Forest_\w+</include>|<item><label>Forest</label>(?:(?!</item>).)*script\.forest\.settings(?:(?!</item>).)*</item>|<!-- forest-room v\d+ -->\s*')

def changed(name, edits):
    """(the text to write, the text it is made from), or None: it is done, not there, or its place was not found"""
    path = skin + "/" + name
    if not os.path.exists(path): return None
    old = read(path); sign = note if name in TOGETHER else place
    if sign in old: return None
    if sign[:17] in old and sign == place: old = OURS.sub("", old)          # an older version of this patch: ours comes out, what the other scripts did since stays
    elif sign[:17] in old:        # the fonts: once more from the original
        if not os.path.exists(path + ".pre-ways"): print("kodi-text-motion: %s keeps an older version of this patch, its original is not there" % name); return None
        old = read(path + ".pre-ways")
    try: E.fromstring(old.encode())
    except E.ParseError as e: print("kodi-text-motion: %s is not valid XML, left as it is (%s)" % (name, e)); return None
    new = old
    for edit, what in edits:
        was, new = new, edit(new)
        if new == was and what: print("kodi-text-motion: place not found in %s (skin changed): no %s" % (name, what))
    if new == old: return None
    new = new.rstrip() + "\n" + sign + "\n"
    try: E.fromstring(new.encode())
    except E.ParseError as e: print("kodi-text-motion: %s would not be valid XML, left as it is (%s)" % (name, e)); return None
    return new, old

def put(name, new, old):
    path = skin + "/" + name
    if read(path) == old: keep(path, path + ".pre-ways")
    elif name not in TOGETHER: save(path + ".pre-ways", old)
    save(path, new)

# the fonts name the includes and the includes the files: all three or none
state = {n: changed(n, e) for n, e in TOGETHER.items()}; there = {n for n in TOGETHER if os.path.exists(skin + "/" + n) and note in read(skin + "/" + n)}
if len(there) + sum(bool(s) for s in state.values()) == len(TOGETHER):
    for name in ("Includes.xml", "Includes_Font.xml", "Font.xml"):
        if state[name]: put(name, *state[name])
    done = [n for n, s in state.items() if s]
    for name, edits in EDITS.items():
        found = changed(name, edits)
        if found: put(name, *found); done.append(name)
    if done: print("kodi-text-motion: %d files" % len(done))
else: print("kodi-text-motion: the skin's fonts not found (skin changed): no large text, no page in the settings")
PY
exit 0
