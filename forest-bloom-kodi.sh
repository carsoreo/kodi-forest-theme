#!/bin/bash
# Batocera user script (/userdata/system/scripts): keeps Arctic Fuse 2 in the TV's Forest bloom look.
# Runs at every start of Kodi, so it re-applies after a skin update replaces the skin folder.
#  1. the "Forest bloom" colour theme file (green surfaces)
#  2. while the skin setting ForestBloom is on (Skin.SetBool(ForestBloom)),
#     the background is the flat theme green instead of the focused item's artwork.
#     (A skin setting survives skin reloads; the skin's own Background.HideArtwork flag is cleared on widget focus.)
#  3. the focused item's artwork as a card at the top right, and the cards of the Browse and Music tabs
#  4. dark text on the warm-white highlight, until Forest night puts its green there
# Undo: delete this script, Skin.Reset(ForestBloom), and restore the *.orig files in the skin's 1080i folder.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing

K=${KODI_DIR:-/userdata/system/.kodi}
SKIN=$K/addons/skin.arctic.fuse.2
THEME=${KODI_THEME:-/userdata/system/kodi-theme}
[ -d "$SKIN" ] || exit 0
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
lock "$K/addons" || exit 1

cmp -s "$THEME/Forest bloom.xml" "$SKIN/colors/Forest bloom.xml" || whole "$THEME/Forest bloom.xml" "$SKIN/colors/Forest bloom.xml"

ON='Skin.HasSetting(ForestBloom)'
CARD='forest-bloom-art-card v26'  # bump when the card changes so older cards get replaced

# start from the skin's own file: back it up if unpatched, or restore the backup if an older patch of ours is in it
fresh() {
    if grep -qF "kodi-theme" "$1" && [ -f "$1.orig" ]; then parses "$1.orig" && whole "$1.orig" "$1"
    elif grep -qF "forest-bloom" "$1" && [ -f "$1.orig" ]; then parses "$1"      # another script of ours was here: not the original
    else parses "$1" && whole "$1" "$1.orig"; fi
}

MARK="$ON\">$THEME/forest-bloom-flat.jpg"
# Image_Foreground is defined in more than one include file; patch every definition
for IMG in $(grep -l '<variable name="Image_Foreground">' "$SKIN"/1080i/*.xml); do
    grep -qF "$MARK" "$IMG" && continue
    fresh "$IMG" || continue
    sed -i "s#<variable name=\"Image_Foreground\">#&\n        <value condition=\"$ON\">$THEME/forest-bloom-flat.jpg</value>#" "$IMG"
    grep -qF "$MARK" "$IMG" && echo "forest bloom: home artwork patch applied to $(basename "$IMG")"
done

[ "$IMG" ] || echo "forest bloom: home artwork variable not found (skin changed), the artwork stays behind the menus"

# 3. the focused item's artwork as a hard-edged rounded card top-right (no fade into the green)
BG="$SKIN/1080i/Includes_Background.xml"
if [ -f "$BG" ] && ! grep -qF "$CARD" "$BG" && fresh "$BG"; then
    python - "$BG" "$THEME" <<'PY' || echo "forest bloom: artwork card left out (the skin's file changed)"
import sys, xml.etree.ElementTree as E
path, theme = sys.argv[1], sys.argv[2]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
xml = open(path, encoding="utf-8").read()
# coming back from the player, the video shrinks from the full screen into its place behind the menu (150% about the
# top right corner is the full screen) while everything drawn over it fades in; kodi-polish.sh fades the menus' own
# content the same way. Not the whole window: Kodi draws the video at the opacity of what holds it, so a fading
# window faded the video in from black. Both wait 150 ms, since Kodi starts the clock at the window's first frame and
# then stalls drawing it. While they wait nothing is hidden: Kodi does not draw a control whose whole animation is
# still waiting (the video went black, and pictures loaded only when the wait ended, stalling again), so each has a
# second effect at no delay, and the fades start at 1%. If the skin's lines here change, the step is left out.
FROM = '<animation type="WindowOpen" condition="Window.Previous(fullscreenvideo)">%s<effect type="fade" start="100" end="100" time="150"/></animation>'
FADE_IN = FROM % '<effect type="fade" start="1" end="100" delay="150" time="300" tween="sine" easing="out"/>'
SHRINK = FROM % '<effect type="zoom" start="150" end="100" center="1920,0" delay="150" time="300" tween="sine" easing="out"/>'
a = xml.find('<include name="Background_Video">'); b = xml.find("\n    </include>", a)
video = '<control type="videowindow">\n                    <right>0</right>\n                    <width>flixart_size_w</width>\n'
masks = ('<texture colordiffuse="black">diffuse/flixart/flixart_invert.png</texture>', '<texture colordiffuse="black">common/white.png</texture>')
if a >= 0 and xml.count(video, a, b) == 1 and sum(xml.count(m, a, b) for m in masks) == 3:
    v = xml[a:b].replace(video, video + "                    " + SHRINK + "\n")
    for m in masks: v = v.replace(m, m + FADE_IN)
    xml = xml[:a] + v + xml[b:]
    # the rest of the background (artwork, the ground, the card) in one group that fades in
    a = xml.find('<include name="Background_Main">'); e = xml.find("\n        </definition>", a)
    i = xml.find('<include condition="$PARAM[plain_background]">Background_Main_Plain</include>', a)
    if a >= 0 and 0 <= i < e:
        xml = xml[:i] + '<control type="group"><!-- forest-bloom: fades in from the player -->' + FADE_IN + "\n                " + xml[i:e] + "\n            </control>" + xml[e:]
# last thing in the background overlay include, so the skin's darkening shade sits underneath the card
start = xml.index('<include name="Background_Main_Overlay">')
end = xml.index("\n    </include>", start) + 1
art = "$INFO[Window(Home).Property(TMDbHelper.ListItem.BlurImage.Original)]"
# down while the tab row has focus and back up, as the skin moves its own title on Home: 0.2 s, slowing at the end
def tab_slide(y):
    return "".join(f'<animation effect="slide" start="{a}" end="{b}" time="200" tween="cubic" easing="out" reversible="false" condition="{c}$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>'
                   for a, b, c in (("0", f"0,{y}", ""), (f"0,{y}", "0", "!")))
card = f"""        <control type="image"><!-- forest-bloom-art-card v26 -->
            <left>1060</left>
            <top>60</top>
            <width>780</width>
            <height>439</height>
            <fadetime>200</fadetime>
            <aspectratio>scale</aspectratio>
            <texture background="true" diffuse="{theme}/art-card-mask.png">{art}</texture>
            <!-- home, and browse windows in a row view (same layout as home: info top-left, one row below) or on a
                 show's seasons page (the skin's combined view, seasons over their episodes: the same place is empty
                 there. Seasons only: the skin uses that view for genres, actors, studios and more, which were not looked at);
                 not on the Browse and Music tabs, which have cards of their own (a backdrop left from another tab would
                 show through); not for the skin's own stand-in, a purple picture, where a title has none; not while a video plays behind the menus, which shows there instead -->
            <visible>[[Window.IsVisible(home) + !String.IsEqual(Container(300).ListItem.Label,Browse) + !String.IsEqual(Container(300).ListItem.Label,Music)] | [Window.IsVisible(videos) + [String.Contains(Container.Viewmode,Row) | [String.IsEqual(Container.Viewmode,Combined) + Container.Content(seasons)]]]] + Skin.HasSetting(ForestBloom) + !Window.IsVisible(movieinformation) + !String.IsEmpty(Window(Home).Property(TMDbHelper.ListItem.BlurImage.Original)) + !String.Contains(Window(Home).Property(TMDbHelper.ListItem.BlurImage.Original),skin/extras/backgrounds) + $EXP[Exp_Video_IsNotPlaying]</visible>
        </control>
"""
# Browse tab (forest-bloom browse_menu.py): the focused section's tile, large, plus its one-line description
on_browse = "Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Browse) + Skin.HasSetting(ForestBloom)"
card += f"""        <control type="image"><!-- forest-bloom-browse-card -->
            <left>1060</left>
            <top>60</top>
            <width>780</width>
            <height>439</height>
            <fadetime>200</fadetime>
            <aspectratio>scale</aspectratio>
            <texture diffuse="{theme}/art-card-mask.png">$INFO[Container(3601).ListItem.Art(thumb)]</texture>
            <visible>{on_browse} + $EXP[Exp_Video_IsNotPlaying]</visible>
        </control>
        <control type="label"><!-- forest-bloom-browse-title: the section's own name, at once (the skin's title is hidden here, kodi-polish.sh) -->
            <left>80</left>
            <top>90</top>
            <width>860</width>
            <height>70</height>
            <aligny>center</aligny>
            <font>font_title_main</font>
            <textcolor>main_fg_100</textcolor>
            <label>$INFO[Container(3601).ListItem.Label]</label>
            {tab_slide(175)}
            <!-- 31046: "No Results", the row's stand-in for a moment while its cards load -->
            <visible>{on_browse} + !String.IsEqual(Container(3601).ListItem.Label,$LOCALIZE[31046])</visible>
        </control>
        <control type="label"><!-- forest-bloom-browse-description -->
            <left>80</left>
            <top>200</top>
            <width>860</width>
            <height>120</height>
            <wrapmultiline>true</wrapmultiline>
            <aligny>top</aligny>
            <font>font_main_plot</font>
            <textcolor>D9F3F1EA</textcolor>
            <label>$INFO[Container(3601).ListItem.Property(plot)]</label>
            <!-- while the tab row has focus the skin moves the title down; keep the description under it -->
            {tab_slide(175)}
            <visible>{on_browse}</visible>
        </control>
"""
# Music tab: the focused album's cover, whole, as a square card as high as the others and with their right edge, and its name under the skin's title. The tab's rows are
# Recently Added (4601) and Artists (4602), one shown at a time by the row names at the bottom. Without a picture, the
# card has the row's own disc (or person) icon on the dark fill of the row's cards, as large as the Browse card's drawing,
# in the card's middle: the skin's disc is 42% of its picture, so a box of 436 px draws it 183 px wide
# (Browse's is 182). The disc stands 1% left of its picture's middle, which the albums' box makes up for with 4 px
on_music = "Window.IsVisible(home) + String.IsEqual(Container(300).ListItem.Label,Music) + Skin.HasSetting(ForestBloom)"
rows = (("4601", "Control.IsVisible(4601)", 5), ("4602", "Control.IsVisible(4602)", 1))
pictures, artists = "", ""
for row, shown, icon_left in rows:
    item = f"Container({row}).ListItem"
    no_thumb = f"String.StartsWith({item}.Icon,Default) + [String.IsEmpty({item}.Art(thumb)) | String.IsEqual({item}.Art(thumb),{item}.Icon)]"
    pictures += f"""            <control type="image">
                <fadetime>200</fadetime>
                <aspectratio scalediffuse="false">scale</aspectratio>
                <texture diffuse="{theme}/art-cover-mask.png">$INFO[{item}.Art(thumb)]</texture>
                <visible>{shown} + ![{no_thumb}]</visible>
            </control>
            <control type="image">
                <left>{icon_left}</left>
                <top>2</top>
                <width>436</width>
                <height>436</height>
                <aspectratio>keep</aspectratio>
                <texture colordiffuse="main_fg_100">$INFO[{item}.Icon]</texture>
                <visible>{shown} + {no_thumb}</visible>
            </control>
"""
    # for an album the skin's title is its artist (as a show's title is above an episode), so this line names the album;
    # without an artist the title is the album already, and an artist's own card needs nothing more
    artists += f"""            <control type="label">
                <width>860</width>
                <height>50</height>
                <aligny>top</aligny>
                <font>font_main_plot</font>
                <textcolor>D9F3F1EA</textcolor>
                <label>$INFO[{item}.Title]</label>
                <visible>{shown} + !String.IsEqual({item}.DBType,artist) + [!String.IsEmpty({item}.Artist) | !String.IsEmpty({item}.AlbumArtist)]</visible>
            </control>
"""
card += f"""        <control type="group"><!-- forest-bloom-music-card -->
            <left>1401</left>
            <top>60</top>
            <width>439</width>
            <height>439</height>
            <visible>{on_music} + $EXP[Exp_Video_IsNotPlaying] + !$EXP[Exp_InfoDialogs]</visible>
            <control type="image">
                <texture colordiffuse="main_fg_12">{theme}/art-cover-mask.png</texture>
            </control>
{pictures}        </control>
        <control type="group"><!-- forest-bloom-music-artist -->
            <left>80</left>
            <top>217</top>
            <width>860</width>
            <height>50</height>
            <!-- the skin's title is the focused album's artist only while a row has focus (else it is TMDb Helper's last
                 item); the album info dialog draws over Home, and the skin fades its title while a film plays -->
            <visible>{on_music} + ControlGroup(400).HasFocus() + $EXP[Exp_Video_IsNotPlaying] + !$EXP[Exp_InfoDialogs]</visible>
{artists}        </control>
"""
# the skin's full-page shade only exists to keep text readable over fanart; on the flat green it just leaves dark blotches
shade = '<texture colordiffuse="$VAR[ColorBackground]">background/combined_flixart.png</texture>'
assert shade in xml
xml = xml.replace(shade, shade + "\n            <visible>!Skin.HasSetting(ForestBloom)</visible>", 1)
# one solid ground under all content instead. While a video plays behind the menus the ground goes part see-through:
# the video stays visible, dimmed to about half, and the text over it stays readable
head = '<include name="Background_Main_Overlay">'
xml = xml.replace(head, head + """
        <control type="image"><!-- forest-bloom-solid-ground -->
            <texture>""" + theme + """/forest-bloom-flat.jpg</texture>
            <animation effect="fade" start="100" end="45" time="300" tween="cubic" easing="out" condition="!$EXP[Exp_Video_IsNotPlaying]">Conditional</animation>
            <visible>Skin.HasSetting(ForestBloom)</visible>
        </control>""", 1)
end = xml.index("\n    </include>", start) + 1
xml = xml[:end] + card + xml[end:]
E.fromstring(xml.encode("utf-8"))      # not valid: nothing is written and the file stays as it was
save(path, xml)
PY
    grep -q "forest-bloom-art-card" "$BG" && echo "forest bloom: artwork card added"
fi

# 4. dark text on the warm-white highlight. AF2's "RevertSelectedText" is named backwards: off = dark text.
#    The skin's saved default profile can switch it back on, so turn both off before Kodi reads its settings.
SET=$K/userdata/addon_data/skin.arctic.fuse.2/settings.xml
# (not while the Forest night colours are on: their green highlight takes light text)
[ -f "$SET" ] && ! grep -q 'skincolors">Forest night' "$K/userdata/guisettings.xml" && sed -i -E 's#(id="(defaultuser\.)?revertselectedtext" type="bool">)true#\1false#g' "$SET"
exit 0
