#!/bin/bash
# Batocera user script: Arctic Fuse 2 shows only 4 home tabs at once and scrolls the rest off screen.
# This widens the top tab row (list 300) to 5 so Movies, TV Shows, Anime, Browse and Music are all visible.
# Other rows that share the same layout (the row picker at the bottom of the home screen) keep 4.
# Also lets tab and row names be wider before they are cut off with "...".
# Runs at every start of Kodi, so it re-applies after a skin update.
# Undo: delete this script and restore the two *.pre-tabs5 files next to the originals.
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
MARK="forest-bloom-tabs5 v5"
[ -f "$D/Includes_Categories.xml" ] && [ -f "$D/Includes_Hubs.xml" ] || exit 0
lock "${KODI_DIR:-/userdata/system/.kodi}/addons" || exit 1
grep -qF "$MARK" "$D/Includes_Categories.xml" && grep -qF "$MARK" "$D/Includes_Hubs.xml" && exit 0
from=()
for f in Includes_Categories.xml Includes_Hubs.xml; do
  if grep -qF "forest-bloom-tabs5" "$D/$f" && [ -f "$D/$f.pre-tabs5" ]; then from+=("$D/$f.pre-tabs5"); else from+=("$D/$f"); fi
done
parses "${from[@]}" || exit 0
for f in Includes_Categories.xml Includes_Hubs.xml; do
  grep -qF "forest-bloom-tabs5" "$D/$f" && [ -f "$D/$f.pre-tabs5" ] && whole "$D/$f.pre-tabs5" "$D/$f"   # older version of this patch
  whole "$D/$f" "$D/$f.pre-tabs5"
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
cat, hubs = load("Includes_Categories.xml"), load("Includes_Hubs.xml")
nl = "\r\n" if "\r\n" in cat else "\n"
def fail(msg):
    sys.exit("kodi-tabs-five: %s (skin changed), not patching" % msg)

# 1. the real (invisible) list takes its width from parameters; default stays 4 slots of 200 px
a = cat.index('<include name="Categories_Selector">'); b = cat.index('<include name="Categories_Selector_Icons">')
sel = cat[a:b]
old = "<movement>3</movement>" + nl + "                <width>800</width>"
dflt = (re.search(r'<param name="scrolltime">\d+</param>', sel) or [""])[0]      # 400, or the pace the polish script, which runs first, has set
if sel.count(old) != 1 or sel.count(dflt) != 1:
    fail("list anchor not found")
sel = sel.replace(old, "<movement>$PARAM[list_move]</movement>" + nl + "                <width>$PARAM[list_w]</width>")
sel = sel.replace(dflt, dflt + nl + '        <param name="list_w">800</param>' + nl + '        <param name="list_move">3</param>' + nl + '        <param name="five">false</param>')
call = '<include content="Categories_Selector_FakeList">'
if sel.count(call) != 1:
    fail("label call not found")
sel = sel.replace(call, call + nl + '                <param name="five">$PARAM[five]</param>')
cat = cat[:a] + sel + cat[b:]

# 2. the labels drawn on top. Slots 4 and -4 exist only for the top tab row (id 300).
a = cat.index('<include name="Categories_Selector_FakeList_Items">'); b = cat.index('<include name="Categories_Selector_FakeList">')
if cat[a:b].count('<param name="pos">') != 7:
    fail("label block changed")
top = "$PARAM[five]"   # literal true/false, handed down from the caller
empty = "String.IsEmpty(Container($PARAM[id]).ListItemNoWrap(%d).CurrentItem)"
item = ('        <include content="$PARAM[include]">' + nl +
        '            <param name="visible">%s</param>' + nl +
        '            <param name="color_nf">$PARAM[color_nf]</param>' + nl +
        '            <param name="id">$PARAM[id]</param>' + nl +
        '            <param name="pos">%d</param>' + nl +
        '        </include>' + nl)
body = '<include name="Categories_Selector_FakeList_Items">' + nl + "        <!-- " + mark + " -->" + nl
body += item % ("%s + %s" % (top, empty % 1), -4)
for k in (3, 2, 1):   # tab k places left of the focused one shows once the row runs out on the right
    body += item % ("[%s + %s] | [![%s] + %s]" % (top, empty % (5 - k), top, empty % (4 - k)), -k)
for pos in range(0, 4):
    body += item % ("true", pos)
body += item % (top, 4)
body += "    </include>" + nl + nl + "    "
cat = cat[:a] + body + cat[b:]
# the label group takes the flag and hands it to both label sets
a = cat.index('<include name="Categories_Selector_FakeList">'); b = cat.index('<include name="Categories_Selector">')
fl = cat[a:b]
for anchor, add in (('<param name="id">302</param>', '        <param name="five">false</param>'),
                    ('<param name="include">Categories_Selector_Fake_Button</param>', '                                <param name="five">$PARAM[five]</param>'),
                    ('<param name="include">Categories_Selector_Fake_Label</param>', '                                <param name="five">$PARAM[five]</param>')):
    if fl.count(anchor) != 1:
        fail("label group anchor not found")
    fl = fl.replace(anchor, anchor + nl + add)
cat = cat[:a] + fl + cat[b:]

# 3. only the top tab row asks for 5 slots
anchor = '<include content="Categories_Selector" condition="Skin.String(Hubs.MenuStyle,Text)">'
if hubs.count(anchor) != 1:
    fail("hub anchor not found")
hnl = "\r\n" if "\r\n" in hubs else "\n"
hubs = hubs.replace(anchor, anchor + hnl + '            <param name="list_w">1000</param>  <!-- ' + mark + ' -->' + hnl
                    + '            <param name="list_move">4</param>' + hnl + '            <param name="five">true</param>')
# 4. tab and row names may be 360 px wide (the skin: 260), so "Recommended for You" is not cut off
old = '<width max="260">auto</width>'
if cat.count(old) < 2:      # 3 when kodi-polish.sh, which runs first, has added its bright copy of the name
    fail("label width anchor not found")
cat = cat.replace(old, '<width max="360">auto</width>')
# ...and the highlight bubble behind a name must be 40 wider than the name (20 padding each side); the skin stops it at 300
bub = '<width max="300">auto</width>'
if cat.count(bub) != 2:
    fail("bubble width not found")
cat = cat.replace(bub, '<width max="400">auto</width>')
save(d + "/Includes_Categories.xml", cat, "")
save(d + "/Includes_Hubs.xml", hubs, "")
PY
python - "$D" <<'PY' || { for f in Includes_Categories.xml Includes_Hubs.xml; do whole "$D/$f.pre-tabs5" "$D/$f"; done; echo "kodi-tabs-five: result is not valid XML, restored originals"; }
import sys, xml.etree.ElementTree as E
for n in ("Includes_Categories.xml", "Includes_Hubs.xml"):
    E.parse(sys.argv[1] + "/" + n)
PY
