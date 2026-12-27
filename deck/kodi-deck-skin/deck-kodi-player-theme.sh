#!/bin/bash
# Batocera user script: the skin's player in the Forest bloom look; Forest night (kodi-night.sh) gives it its own colours.
#  1. Player progress bar in the theme's yellow.
#  2. A solid strip behind the player controls and info panel, so subtitles do not show through the text.
#     Paused, the bar moves up out of the subtitles' way.
#  3. Kodi's slider stays out of sight while an add-on moves the subtitles with it.
#  4. The lists of sound and subtitles open on the line that is on.
# Runs at every start of Kodi, so all re-apply after a skin update.
# Undo: delete this script and restore the *.pre-player files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
# a copy that is there whole or not at all, and on the drive before it counts: a saved original, and one going back.
# Never an empty file: a power cut can leave one, and put back it would pass for the skin's own
whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }
# a file that was cut short must not be saved as the original
parses() { python3 -c 'import sys, xml.etree.ElementTree as E
for p in sys.argv[2:]:
    try: E.parse(p)
    except Exception: sys.exit("%s: %s is not valid XML, left as it is" % (sys.argv[1], p))' "${0##*/}" "$@"; }
own() { if grep -qF "$2" "$1" && [ -f "$1.pre-player" ]; then echo "$1.pre-player"; else echo "$1"; fi; }      # the file the patch starts from
# one script at a time: the installer's steps can run beside a start of Kodi. The lock is on the open folder (descriptor 9),
# so it ends with the script, also a killed one; a script started from this one has it already. Busy for 10 s: change nothing
lock() {
  command -v flock >/dev/null || return 0
  [ /proc/self/fd/9 -ef "$1" ] || exec 9<"$1" || return 0
  local e w=10 busy=${TMPDIR:-/tmp}/forest-lock-busy
  [ "$(find "$busy" -mmin -1 2>/dev/null)" ] && w=1      # another script of this start has waited already
  e=$(timeout $w flock 9 2>&1) || [ "$e" ] || { touch "$busy"; echo "${0##*/}: another script is changing these files, nothing done"; return 1; }
}
A=${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/addons
T=${KODI_THEME:-${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/kodi-theme}
[ -d "$A" ] || exit 0
lock "$A" || exit 1

# 1. player progress bar: yellow like every other progress mark in the theme (the skin blends two bars, so both)
O=$A/skin.arctic.fuse.2/1080i/Includes_OSD.xml
OLD='<midtexture colordiffuse="$VAR\[ColorGradient\]" border="12,0,12,0" diffuse="progress/diffuse.png">'
if [ -f "$O" ] && grep -q "$OLD" "$O" && parses "$O"; then      # both bars in one step: a kill between them left the second one as it was
  whole "$O" "$O.pre-player"
  sed -i "s#$OLD#<midtexture colordiffuse=\"fffaed8f\" border=\"12,0,12,0\" diffuse=\"progress/diffuse.png\">#
"'/<control type="progress" id="499">/,/<\/control>/ s#<texturebg [^>]*>progress/progress-nib.png</texturebg>#&<midtexture colordiffuse="fffaed8f" border="12,0,12,0">progress/progress-nib.png</midtexture>#' "$O"
  python3 -c "import sys, xml.etree.ElementTree as E; E.parse(sys.argv[1])" "$O" || { whole "$O.pre-player" "$O"; echo "kodi-player-theme: progress bar patch failed, original restored"; }
fi
# the rest of the film: the skin draws it fully see-through, so on a dark picture the bar had no visible end (3:1 on black)
TRACK='/<control type="progress" id="499">/,/<\/control>/'
if [ -f "$O.pre-player" ] && sed -n "${TRACK}p" "$O" | grep -q '<texturebg colordiffuse="00ffffff"' && parses "$O"; then
  sed -i "$TRACK"' s#<texturebg colordiffuse="00ffffff"#<texturebg colordiffuse="59ededed"#' "$O"
fi

# 2. subtitles are drawn with the video, under the skin's dialogs: a near-solid strip at the back of the
#    player controls and of the info panel covers them
BACK=$T/player/osd-back.png
# the seek bar dialog sits behind the control buttons and holds the times and the bar; it also shows alone while skipping.
# - the strip fades in and out with the controls, both when the window opens and when it shows on its own
# - the bar alone (paused, skipping) has no strip, so the subtitles can be read
# - the full-screen shade of the controls is here too, behind the bar: in the controls' own window it lies over the times,
#   the title and the bar and makes them hard to read
# - the bar moves up where there are subtitles. An add-on that moves the subtitles instead can set fenlight.subs_moving meanwhile
FADE="<animation effect=\"fade\" start=\"0\" end=\"100\" time=\"200\" tween=\"sine\" easing=\"out\">Visible</animation>\
<animation effect=\"fade\" start=\"100\" end=\"0\" time=\"150\" tween=\"sine\" easing=\"out\">Hidden</animation>\
<animation effect=\"fade\" start=\"0\" end=\"100\" time=\"200\" tween=\"sine\" easing=\"out\">WindowOpen</animation>\
<animation effect=\"fade\" start=\"100\" end=\"0\" time=\"150\" tween=\"sine\" easing=\"out\">WindowClose</animation>"
CTL="<control type=\"image\"><texture colordiffuse=\"panel_bg_70\">background/combined_flixart.png</texture>$FADE<visible>Window.IsActive(videoosd)</visible></control>"
# - the info panel's words and the rows of bookmarks would stand on the bare film, light grey on a bright sky at 1.3:1. A dark
#   ground lies under them, only while they are there (info-graphics/make_player_art.py)
CTL="$CTL<control type=\"image\"><texture>$T/player/osd-text.png</texture>$FADE<visible>Window.IsVisible(1145) | Window.IsVisible(1152)</visible></control>"
CTL="$CTL<control type=\"image\"><texture>$T/player/osd-rows.png</texture>$FADE<visible>Window.IsVisible(videobookmarks) | Window.IsVisible(1140) | Window.IsVisible(1141)</visible></control>"
CTL="$CTL<control type=\"image\"><!-- forest-bloom-player osd-back v12 --><bottom>0</bottom><height>340</height><texture>$BACK</texture>$FADE<visible>Window.IsActive(videoosd) | Window.IsVisible(1152)</visible></control>"
# - the info panel opens at once in 0.2 s and closes in 0.15; the skin waits 0.4 s when the controls are up. That and the bar's
#   move start quick and land soft, like every other move here
# - the info panel's window fades as a whole, so its strip has no fade of its own at that moment: the two would multiply, and
#   the strip come after its text. The seek bar's window has no fade, so there the strip keeps it
OWN=${FADE#*Hidden</animation>}
PACE='/<animation effect="fade"[^>]*>WindowOpen/ s# time="300"\( delay="400"\)\{0,1\}# time="200" tween="sine" easing="out"#; /<animation effect="fade"[^>]*>WindowClose/ s# time="300"# time="150" tween="sine" easing="out"#'
# the skin lowers the bar by 80 when it shows alone; 120 up from there clears two lines of subtitles that stay
SLIDE='<include>Animation_OSD_Seekbar_Slide</include>'
LIFT='<animation effect="slide" start="0" end="0,-120" time="200" tween="sine" easing="out" condition="VideoPlayer.HasSubtitles + VideoPlayer.SubtitlesEnabled + !Window.IsVisible(videoosd)">Conditional</animation>'
# the skin hides the bar while Kodi's slider is open, and moving the subtitles opens it (hidden, see 3)
SLIDER='<visible>!Window.IsActive(DialogSlider.xml)</visible>'
KEEP='<visible>!Window.IsActive(DialogSlider.xml) | !String.IsEmpty(Window(Home).Property(fenlight.subs_moving))</visible>'
for V in $A/skin.arctic.fuse.2/1080i/DialogSeekBar.xml $A/skin.arctic.fuse.2/1080i/Custom_1152_OSD_VideoInfoOverlay.xml; do
  if [ -f "$V" ] && [ -f "$BACK" ] && ! grep -qF "osd-back v12" "$V"; then
    grep -qF "<controls>" "$V" || { echo "kodi-player-theme: no <controls> in $V, left as it is"; continue; }
    parses "$(own "$V" "osd-back.png")" || continue
    if grep -qF "osd-back.png" "$V" && [ -f "$V.pre-player" ]; then whole "$V.pre-player" "$V"; else whole "$V" "$V.pre-player"; fi      # an earlier strip: start from the saved original
    sed -i "$PACE" "$V"
    ADD=$CTL; case $V in */Custom_1152_*) ADD=${CTL//"$OWN"/};; esac
    sed -i "0,/<controls>/ s#<controls>#&$ADD#; s#$SLIDE#&$LIFT#; s#$SLIDER#$KEEP#" "$V"
    python3 -c "import sys, xml.etree.ElementTree as E; E.parse(sys.argv[1])" "$V" || { whole "$V.pre-player" "$V"; echo "kodi-player-theme: $V patch failed, original restored"; }
  fi
done

V=$A/skin.arctic.fuse.2/1080i/DialogSeekBar.xml
[ -f "$V" ] && ! grep -qF "$SLIDE" "$V" && echo "kodi-player-theme: the seek bar's slide not found (skin changed), the bar does not move up for subtitles"

# 3. Kodi's slider (subtitle position, delay, volume sync) stays out of sight while the add-on moves the subtitles with it
V=$A/skin.arctic.fuse.2/1080i/DialogSlider.xml
if [ -f "$V" ] && grep -qF "<controls>" "$V" && ! grep -qF "forest-bloom-player slider v1" "$V" && parses "$(own "$V" "forest-bloom-player slider")"; then
  if grep -qF "forest-bloom-player slider" "$V" && [ -f "$V.pre-player" ]; then whole "$V.pre-player" "$V"; else whole "$V" "$V.pre-player"; fi
  sed -i 's#<controls>#&<control type="group"><!-- forest-bloom-player slider v1 --><visible>String.IsEmpty(Window(Home).Property(fenlight.subs_moving))</visible>#; s#</controls>#</control>&#' "$V"
  python3 -c "import sys, xml.etree.ElementTree as E; E.parse(sys.argv[1])" "$V" || { whole "$V.pre-player" "$V"; echo "kodi-player-theme: slider patch failed, original restored"; }
fi

# 4. Up from the sound or subtitle button goes to the line that is on; the skin goes to the last one, or where one was before.
#    The list itself says which it is (iscurrent). A film can bring dozens of subtitles: the first 60 are looked at
#    (only with the original saved, by 1)
if [ -f "$O.pre-player" ] && ! grep -qF "forest-bloom-player lists v1" "$O" && parses "$O"; then
  python3 - "$O" <<'EOF' || echo "kodi-player-theme: the lists of sound and subtitles open where the skin opens them"
import re, sys, xml.etree.ElementTree as E
path = sys.argv[1]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
with open(path, encoding="utf-8", newline="") as f: text = f.read()
row = '        <value condition="!String.IsEmpty(Container(%s).ListItemAbsolute(%d).Property(iscurrent))">SetFocus(%s,%d,absolute)</value>\n'
new = "".join('    <variable name="Action_OSD_Stream_%s">\n%s        <value>SetFocus(%s)</value>\n    </variable>\n' % (i, "".join(row % (i, n, i, n) for n in range(60)), i)
              for i in ("6206", "6207"))
start = text.index("<includes>") + len("<includes>")
text = text[:start] + "\n    <!-- forest-bloom-player lists v1 -->\n" + new + text[start:]
E.fromstring(text.encode("utf-8"))
save(path, text, "")
EOF
fi
for L in 1146_OSD_AudioStreams:6206 1147_OSD_SubtitleStreams:6207; do      # after the above: they point at it
  V=$A/skin.arctic.fuse.2/1080i/Custom_${L%:*}.xml; UP="<param name=\"onup\">SetFocus(${L#*:})</param>"
  [ -f "$V" ] && grep -qF "forest-bloom-player lists v1" "$O" && ! grep -qF "forest-bloom-player lists v1" "$V" || continue
  parses "$(own "$V" "forest-bloom-player lists")" || continue
  grep -qF "$UP" "$(own "$V" "forest-bloom-player lists")" || { echo "kodi-player-theme: $V has another way up (skin changed), its list opens where the skin opens it"; continue; }
  if grep -qF "forest-bloom-player lists" "$V"; then whole "$V.pre-player" "$V"; else whole "$V" "$V.pre-player"; fi
  sed -i "s#$UP#<param name=\"onup\">\$VAR[Action_OSD_Stream_${L#*:}]</param><!-- forest-bloom-player lists v1 -->#" "$V"
  python3 -c "import sys, xml.etree.ElementTree as E; E.parse(sys.argv[1])" "$V" || { whole "$V.pre-player" "$V"; echo "kodi-player-theme: $V patch failed, original restored"; }
done
exit 0
