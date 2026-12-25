#!/bin/bash
# Batocera user script: a Games button on Kodi's Home, right of the search icon. It closes Kodi, and
# Batocera's games menu is behind it; script.forest.games covers the black seconds between them. The tabs move 80 px to the right to make room.
# TV only: there is no games menu behind Kodi on the mobile device.
# Runs at every start of Kodi, after kodi-tabs-five.sh, so it re-applies after a skin update.
# Undo: python install.py tv --set games_button off. By hand: delete this script and restore the three *.pre-games files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
# a copy that is there whole or not at all, and on the drive before it counts: a saved original, and one going back.
# Never an empty file: a power cut can leave one, and put back it would pass for the skin's own
whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }
# a file that was cut short must not be saved as the original
parses() { python -c 'import sys, xml.etree.ElementTree as E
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
D=${KODI_DIR:-/userdata/system/.kodi}/addons/skin.arctic.fuse.2/1080i
MARK="forest-bloom-games v2"
FILES="Includes_Hubs.xml Includes_Expressions.xml Custom_1163_Dialog_CustomMenu.xml"
todo=; from=()
lock "${KODI_DIR:-/userdata/system/.kodi}/addons" || exit 1
for f in $FILES; do [ -f "$D/$f" ] || exit 0; grep -qF "$MARK" "$D/$f" || todo=1; done
# switched off (python install.py tv --set games_button off): the files go back to what they were, and the scripts before this one
# put in what they have added since
if [ "$(python3 "${KODI_THEME:-/userdata/system/kodi-theme}/forest_settings.py" get games_button 2>/dev/null)" = off ]; then
  back=
  for f in $FILES; do grep -qF "forest-bloom-games" "$D/$f" && whole "$D/$f.pre-games" "$D/$f" && rm -f "$D/$f.pre-games" && back=1; done
  [ ! "$back" ] || { echo "kodi-tabs-games: the Games button is off"; for s in kodi-polish kodi-tabs-five; do [ ! -f "${0%/*}/$s.sh" ] || bash "${0%/*}/$s.sh" manual; done; }
  exit 0
fi
[ "$todo" ] || exit 0
for f in $FILES; do                      # an older version of this patch goes back first; without its saved original, change nothing
  grep -qF "forest-bloom-games" "$D/$f" && [ ! -s "$D/$f.pre-games" ] && { echo "kodi-tabs-games: $f is patched and its original is gone, not patching"; exit 0; }
  if grep -qF "forest-bloom-games" "$D/$f"; then from+=("$D/$f.pre-games"); else from+=("$D/$f"); fi
done
parses "${from[@]}" || exit 0
for f in $FILES; do
  grep -qF "forest-bloom-games" "$D/$f" && whole "$D/$f.pre-games" "$D/$f"
  whole "$D/$f" "$D/$f.pre-games"
done
python - "$D" "$MARK" <<'PY'
import re, sys
d, mark = sys.argv[1], sys.argv[2]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
def load(n):
    return open(d + "/" + n, encoding="utf-8", newline="").read()
hubs, expr, genres = load("Includes_Hubs.xml"), load("Includes_Expressions.xml"), load("Custom_1163_Dialog_CustomMenu.xml")
nl = "\r\n" if "\r\n" in hubs else "\n"
def fail(msg):
    sys.exit("kodi-tabs-games: %s (skin changed), not patching" % msg)

if re.search(r'\b316\b', hubs):
    fail("control 316 is taken")
# when the skin shows the search icon left of the tabs; the Games button joins it on Home only
bar = ("!Skin.HasSetting(SideMenu.DisableSearchAndOptions) + [Skin.HasSetting(HubsMenu.EnableSearchAndOptions) | "
       "[Window.IsVisible(Home) + Integer.IsEqual(Skin.String(Hub.Home.ReplaceWindow),$PARAM[window_id])]]")
home = bar + " + Window.IsVisible(Home)"

# 1. left from the first tab goes to Games on Home, to search elsewhere; right from search goes to Games on Home
old = '<onleft condition="%s">309</onleft>' % bar
if hubs.count(old) != 2:                 # the tabs as words and as icons
    fail("way from the tabs to search not found")
hubs = hubs.replace(old, '<onleft condition="%s">316</onleft>' % home + nl + '            <onleft condition="%s + !Window.IsVisible(Home)">309</onleft>' % bar)
a = hubs.find('<include name="Hub_Categories_Search">'); b = hubs.find('<include name="Hub_Categories_Options">')
old = "<onright>SetFocus(300,0,absolute)</onright>"
if not 0 <= a < b or hubs[a:b].count(old) != 1:
    fail("search button not found")
search = hubs[a:b].replace(old, '<onright condition="Window.IsVisible(Home)">316</onright>' + nl +
                           '                    <onright condition="!Window.IsVisible(Home)">SetFocus(300,0,absolute)</onright>')

# 2. the button itself, drawn as the search button is. Up does nothing on it
icon = '''                    <control type="image">
                        <texture colordiffuse="%s">special://skin/extras/icons/gamepad.png</texture>
                        <bordersize>-16</bordersize>
                        <visible>%sControl.HasFocus(316)</visible>
                    </control>
'''
button = '''<include name="Hub_Categories_Games">  <!-- %s -->
        <control type="group">
            <height>80</height>
            <width>80</width>
            <centertop>100</centertop>
            <centerleft>180</centerleft>
            <control type="group">
                <top>view_line_top</top>
                <height>80</height>
                <control type="image">
                    <include>Texture_Circle_Highlight_V</include>
                    <aspectratio>keep</aspectratio>
                    <visible>Control.HasFocus(316)</visible>
                </control>
                <control type="label"><!-- forest-bloom-polish: games name --><centerleft>50%%</centerleft><width>120</width><top>84</top><height>32</height><align>center</align><aligny>center</aligny><font>font_mini</font><textcolor>main_fg_90</textcolor><label>Games</label><visible>Control.HasFocus(316)</visible></control><control type="button" id="316">
                    <texturenofocus />
                    <texturefocus />
                    <onfocus>ClearProperty(TMDbHelper.WidgetContainer.UpdateLock,1198)</onfocus>
                    <onfocus condition="!Skin.HasSetting(Hub.$PARAM[window_id].DisableSpotlight)">SetProperty(TMDbHelper.WidgetContainer,301,$PARAM[property_window_id])</onfocus>
                    <onfocus>ClearProperty(Background.ShowOverlay,Home)</onfocus>
                    <onfocus>ClearProperty(Background.HideArtwork)</onfocus>
                    <onfocus>SetProperty(Focus.ControlID,$NUMBER[300],$PARAM[property_window_id])</onfocus>
                    <onfocus>SetProperty(Slide.WidgetContainer,300,$PARAM[property_window_id])</onfocus>
                    <include>Home_Menu_List_OnBackInfo</include>
                    <onclick condition="System.AddonIsEnabled(script.forest.games)">RunScript(script.forest.games)</onclick>
                    <onclick condition="!System.AddonIsEnabled(script.forest.games)">Quit</onclick>
                    <onleft>309</onleft>
                    <onright>SetFocus(300,0,absolute)</onright>
                    <ondown condition="Control.IsVisible(311)">311</ondown>
                    <ondown condition="!Control.IsVisible(311)">400</ondown>
                </control>
                <control type="group">
                    <height>40</height>
                    <width>40</width>
                    <centertop>50%%</centertop>
                    <centerleft>50%%</centerleft>
%s%s                </control>
            </control>
        </control>
    </include>

    ''' % (mark, icon % ("main_fg_30", "!"), icon % ("$VAR[ColorSelected]", ""))
hubs = hubs[:a] + search + button.replace("\n", nl) + hubs[b:]

# 3. room for it in the row, and its place next to search
a = hubs.find('<include name="Hub_Categories">')
if a < 0:
    fail("tab row not found")
row = hubs[a:]
room = re.search(r'<control type="group">\s*<width>80</width>\s*<visible>%s</visible>\s*</control>' % re.escape(bar), row)
call = '<include content="Hub_Categories_Search" condition="%s">' % bar
if not room or row.count(call) != 1:
    fail("room for search not found")
row = row.replace(call, '<include content="Hub_Categories_Games" condition="%s">' % home + nl +
                  '                <param name="window_id">$PARAM[window_id]</param>' + nl +
                  '                <param name="property_window_id">$PARAM[property_window_id]</param>' + nl +
                  '            </include>' + nl + '            ' + call)
row = row[:room.end()] + nl + nl + '                <control type="group">' + nl + '                    <width>60</width>' + nl + \
      '                    <visible>%s</visible>' % home + nl + '                </control>' + row[room.end():]
hubs = hubs[:a] + row
# 4. the names of the tabs step back while the button has focus, as they do for search
old = '<value condition="Control.HasFocus(308) | Control.HasFocus(309) | Control.HasFocus(307)">'
if hubs.count(old) != 1:
    fail("color of the tabs not found")
hubs = hubs.replace(old, old.replace("Control.HasFocus(309)", "Control.HasFocus(309) | Control.HasFocus(316)"))
# 5. Home counts the button as part of its menu
m = re.search(r'<expression name="Exp_HomeMenu_HasFocus">[^<]*</expression>', expr)
if not m or m.group().count("Control.HasFocus(309)") != 1:
    fail("Home's menu not found")
expr = expr[:m.start()] + m.group().replace("Control.HasFocus(309)", "Control.HasFocus(309) | Control.HasFocus(316)") + "  <!-- " + mark + " -->" + expr[m.end():]
# 6. the genre menu (Up on a tab) draws the tab once more, so it needs the same room. kodi-text-motion.sh may have been at this place
# before: the button was off meanwhile
wider = r'<include [^>]*>Forest_MenuLeft</include>'
m = re.search(r'([ \t]*)<control type="group">\s*(?:' + wider + r')?<width>80</width>((?:\s*<visible>[^<]*</visible>)+)\s*</control>', genres)
if not m or "SideMenu.DisableSearchAndOptions" not in m.group(2):
    fail("room for search in the genre menu not found")
room = re.sub(wider, "", m.group()).replace("<width>80</width>", "<width>60</width>  <!-- " + mark + " -->" + nl + m.group(1) + "    <visible>Window.IsVisible(Home)</visible>")
genres = genres[:m.end()] + nl + nl + room + genres[m.end():]
import xml.etree.ElementTree as E
for text in (hubs, expr, genres):        # checked before anything is saved
    try: E.fromstring(text.encode("utf-8"))
    except E.ParseError as e: fail("result is not valid XML: %s" % e)
save(d + "/Includes_Hubs.xml", hubs, "")
save(d + "/Includes_Expressions.xml", expr, "")
save(d + "/Custom_1163_Dialog_CustomMenu.xml", genres, "")
PY
exit 0                                   # not patching is no error: Kodi starts with the skin as it is
