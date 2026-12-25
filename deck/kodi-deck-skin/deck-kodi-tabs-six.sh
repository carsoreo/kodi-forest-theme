#!/bin/bash
# Steam Deck: show all six home tabs at once (Movies, TV Shows, Anime, Browse, Music and one of your own) instead of four.
# Six tabs do not fit beside the artwork card on the Deck's 16:10 screen, so while the tab row has focus the card
# shrinks to 77% and drops just below the row; it returns to full size when focus moves down to the posters.
# Run with Kodi closed:  deck-kodi-tabs-six.sh manual
# Order: after the Forest bloom script (step 4 anchors on its artwork card) and before kodi-night.sh apply, whose
# "revert" puts back the Includes_Hubs.xml it saved. Safe to run again: each of the three files is patched only if it
# does not carry the patch yet, so a second run repairs a file that another script or a skin update put back.
# Nothing is written unless all three results are valid; a skin whose layout changed is left alone.
# Undo: restore the three *.pre-six files. Each is the file as it was just before this script patched it, so patches
# made to those files afterwards (Forest night's start-up screen, hand edits) go too: apply those again.
[ "$1" = "manual" ] || exit 0
D=${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/addons/skin.arctic.fuse.2/1080i
MARK="deck-tabs6 v1"
# one script at a time: the installer's steps can run beside a start of Kodi. The lock is on the open folder (descriptor 9),
# so it ends with the script, also a killed one; a script started from this one has it already. Busy for 10 s: change nothing
lock() {
  command -v flock >/dev/null || return 0
  [ /proc/self/fd/9 -ef "$1" ] || exec 9<"$1" || return 0
  local e w=10 busy=${TMPDIR:-/tmp}/forest-lock-busy
  [ "$(find "$busy" -mmin -1 2>/dev/null)" ] && w=1      # another script of this start has waited already
  e=$(timeout $w flock 9 2>&1) || [ "$e" ] || { touch "$busy"; echo "${0##*/}: another script is changing these files, nothing done"; return 1; }
}
[ ! -d "$D" ] || lock "${KODI_DIR:-$HOME/.var/app/tv.kodi.Kodi/data}/addons" || exit 1
python3 - "$D" "$MARK" <<'PY' || echo "tabs-six: nothing changed"
import os, re, shutil, sys, xml.etree.ElementTree as E
d, mark = sys.argv[1], sys.argv[2]
N = 6
names = ("Includes_Categories.xml", "Includes_Hubs.xml", "Includes_Background.xml")
if not all(os.path.isfile(d + "/" + n) for n in names): sys.exit("tabs-six: skin files not found in " + d)
def load(n): return open(d + "/" + n, encoding="utf-8", newline="").read()
before = cat, hubs, bg = load(names[0]), load(names[1]), load(names[2])
nl = "\r\n" if "\r\n" in cat else "\n"
def one(text, old, new, what):
    if text.count(old) != 1: sys.exit("tabs-six: %s not found once (%d)" % (what, text.count(old)))
    return text.replace(old, new)
def todo(text):
    # a backup taken now would be of the older patch, not of the original
    if mark not in text and "deck-tabs6" in text: sys.exit("tabs-six: an older version is applied; restore the *.pre-six files first")
    return mark not in text

if todo(cat):
    # 1. the real (invisible) list: width and movement become parameters; default stays 4 slots of 200 px
    a = cat.index('<include name="Categories_Selector">'); b = cat.index('<include name="Categories_Selector_Icons">')
    sel = cat[a:b]
    sel = one(sel, "<movement>3</movement>" + nl + "                <width>800</width>",
              "<movement>$PARAM[list_move]</movement>" + nl + "                <width>$PARAM[list_w]</width>", "list size")
    dflt = (re.search(r'<param name="scrolltime">\d+</param>', sel) or [""])[0]      # 400, or the pace the polish script, which runs first, has set
    sel = one(sel, dflt, dflt + nl + '        <param name="list_w">800</param>' + nl + '        <param name="list_move">3</param>' + nl
              + '        <param name="six">false</param>', "defaults")
    call = '<include content="Categories_Selector_FakeList">'
    sel = one(sel, call, call + nl + '                <param name="six">$PARAM[six]</param>', "label call")
    cat = cat[:a] + sel + cat[b:]

    # 2. the labels drawn on top: slots beyond 3 (and the matching ones to the left) only where the caller asks for six
    a = cat.index('<include name="Categories_Selector_FakeList_Items">'); b = cat.index('<include name="Categories_Selector_FakeList">')
    if cat[a:b].count('<param name="pos">') != 7: sys.exit("tabs-six: label block changed")
    six = "$PARAM[six]"
    empty = "String.IsEmpty(Container($PARAM[id]).ListItemNoWrap(%d).CurrentItem)"
    def item(visible, pos):
        return ('        <include content="$PARAM[include]">' + nl +
                '            <param name="visible">%s</param>' % visible + nl +
                '            <param name="color_nf">$PARAM[color_nf]</param>' + nl +
                '            <param name="tap">$PARAM[tap]</param>' + nl +
                '            <param name="id">$PARAM[id]</param>' + nl +
                '            <param name="pos">%d</param>' % pos + nl +
                '        </include>' + nl)
    body = '<include name="Categories_Selector_FakeList_Items">' + nl + "        <!-- " + mark + " -->" + nl
    for k in range(N - 1, 0, -1):     # the tab k places left of the focused one shows once the row runs out on the right
        wide = "%s + %s" % (six, empty % (N - k))
        body += item("[%s] | [![%s] + %s]" % (wide, six, empty % (4 - k)) if k <= 3 else wide, -k)
    for pos in range(0, 4): body += item("true", pos)
    for pos in range(4, N): body += item(six, pos)
    body += "    </include>" + nl + nl + "    "
    cat = cat[:a] + body + cat[b:]
    a = cat.index('<include name="Categories_Selector_FakeList">'); b = cat.index('<include name="Categories_Selector">')
    fl = cat[a:b]
    for anchor, add in (('<param name="id">302</param>', '        <param name="six">false</param>'),
                        ('<param name="include">Categories_Selector_Fake_Button</param>', '                                <param name="six">$PARAM[six]</param>'),
                        ('<param name="include">Categories_Selector_Fake_Label</param>', '                                <param name="six">$PARAM[six]</param>')):
        fl = one(fl, anchor, anchor + nl + add, "label group")
    cat = cat[:a] + fl + cat[b:]

# 3. only the home tab row asks for six slots
if todo(hubs):
    hnl = "\r\n" if "\r\n" in hubs else "\n"
    anchor = '<include content="Categories_Selector" condition="Skin.String(Hubs.MenuStyle,Text)">'
    hubs = one(hubs, anchor, anchor + hnl + '            <param name="list_w">1200</param>  <!-- ' + mark + ' -->' + hnl +
               '            <param name="list_move">5</param>' + hnl + '            <param name="six">true</param>', "hub call")

# 4. the artwork card and the Browse tile make room while the tab row has focus (card: right 80, top 60, 780 x 439)
bnl = "\r\n" if "\r\n" in bg else "\n"
anim = (bnl + '            <animation effect="zoom" end="77" center="1648,60" time="200" tween="cubic" easing="inout" condition="Window.IsVisible(home) + $EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>' +
        bnl + '            <animation effect="slide" end="0,120" time="200" tween="cubic" easing="inout" condition="Window.IsVisible(home) + $EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>')
eased = anim.replace('easing="inout"', 'easing="out"')   # first version: Kodi plays ease-out backwards (a slow start) on the way back
had = eased in bg or anim in bg      # already carries this patch: the *.pre-six backup stays the file from before this script
bg = bg.replace(eased, anim)
# 5. the Browse description (a hand edit on the Deck) sat on the title's descenders once a tile had focus: 20 lower,
#    and its slide 20 shorter, so its place under the title while the tab row has focus does not move
desc = ('end="0,185" time="0" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation><!-- deck-browse-desc-slide: under the title while the tab row has focus -->'
        + bnl + '            <left>80</left>' + bnl + '            <top>165</top>')
bg = bg.replace(desc, desc.replace('end="0,185"', 'end="0,165"').replace('<top>165</top>', '<top>185</top>'))
#    ...and it and the Browse title move with the skin's title, in 0.2 s slowing at the end, not at once (as on the TV, forest-bloom-kodi.sh)
snap = '<animation effect="slide" end="0,165" time="0" condition="$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>'
glide = "".join('<animation effect="slide" start="%s" end="%s" time="200" tween="cubic" easing="out" reversible="false" condition="%s$EXP[Exp_HomeMenu_HasFocus]">Conditional</animation>' % m
                for m in (("0", "0,165", ""), ("0,165", "0", "!")))
bg = bg.replace(snap + "<!-- deck-browse-desc-slide", glide + "<!-- deck-browse-desc-slide")
title = "<label>$INFO[Container(3601).ListItem.Label]</label>" + bnl + "            "
bg = bg.replace(title + snap, title + glide)
# 6. Kodi's own info dialog (a title in the library) opens over the list, and the artwork card stayed up behind its poster
card = "[Window.IsVisible(videos) + String.Contains(Container.Viewmode,Row)]] + Skin.HasSetting(ForestBloom)"
if card + " + !Window.IsVisible(movieinformation)" not in bg: bg = bg.replace(card, card + " + !Window.IsVisible(movieinformation)")
# 7. the Browse title is the focused tile's name, and for a moment while the tiles load that is the row's stand-in,
#    string 31046 "No Results": no title then (the TV's card has the same condition, forest-bloom-kodi.sh)
bg = re.sub(r"(<label>\$INFO\[Container\(3601\)\.ListItem\.Label\]</label>(?:(?!</control>).)*?Skin\.HasSetting\(ForestBloom\))(</visible>)",
            r"\g<1> + !String.IsEqual(Container(3601).ListItem.Label,$LOCALIZE[31046])\g<2>", bg, flags=re.S)
if anim not in bg:      # this file's patch has no marker of its own
    for tag in ('<control type="image"><!-- forest-bloom-art-card v5 -->', '<control type="image"><!-- forest-bloom-browse-card -->'):
        bg = one(bg, tag, tag + anim, "card")
new = [(n, old, text) for n, old, text in zip(names, before, (cat, hubs, bg)) if text != old]
if not new: sys.exit(print("already applied"))
for n, old, text in new: E.fromstring(text.encode("utf-8"))      # every result valid before anything is written
for n, old, text in new:
    p = d + "/" + n
    if not (had and n == names[2]): shutil.copy2(p, p + ".pre-six.new"); os.replace(p + ".pre-six.new", p + ".pre-six")      # the saved original, whole too
    with open(p + ".new", "w", encoding="utf-8", newline="") as f: f.write(text); f.flush(); os.fsync(f.fileno())      # whole or not at all
    shutil.copymode(p, p + ".new"); os.replace(p + ".new", p)
print("tabs-six: applied (%s)" % ", ".join(n for n, old, text in new))
PY
exit 0
