#!/bin/bash
# "Forest night": the Forest bloom Kodi theme with neutral near-black surfaces and forest green (187542) only as the accent
# (highlight, focus, progress).
#   kodi-night.sh <kodi dir> <theme dir> apply|revert|refresh      Kodi must be closed.
#   Fen Light's windows are not touched: fenlight/look.py has the look for them.
#   refresh re-does the recolouring and settings, for after another script or an update put old colours back, and copies
#   in any graphics that changed in <theme dir>/night-art/. It does nothing unless Forest night is applied.
#   The accent can be another colour than green: accent.py beside this script in <theme dir> has the setting, and makes the
#   others from it. Everything here is worked out in green and turned into that colour last.
#   With FOREST_LIVE=1 a refresh runs beside an open Kodi, for its settings page on a device where nothing runs before Kodi starts: Kodi
#   would write its settings files over ours when it closes, so those are left alone, and lines that begin with "live:" say what to set in it.
#   <kodi dir> holds addons/ and userdata/; <theme dir> is kodi-theme, with the recoloured graphics in <theme dir>/night-art/.
# apply keeps every original as *.pre-night (graphics in <theme dir>/pre-night-art/); revert puts them back. Of Kodi's two
# settings files only the handful of settings changed here go back, so everything else set since then is kept.
K=$1; T=$2; MODE=$3
[ -d "$K/addons/skin.arctic.fuse.2" ] && [ -d "$T" ] && { [ "$MODE" = apply ] || [ "$MODE" = revert ] || [ "$MODE" = refresh ]; } || { echo "usage: kodi-night.sh <kodi dir> <theme dir> apply|revert|refresh"; exit 1; }
[ "$FOREST_LIVE" ] && [ "$MODE" != refresh ] && { echo "only refresh can run beside an open Kodi"; exit 1; }
[ ! "$FOREST_LIVE" ] && pgrep -x kodi.bin >/dev/null 2>&1 && { echo "Kodi is running; close it first"; exit 1; }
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
PY=$(command -v python3 || command -v python)
"$PY" - "$K" "$T" "$MODE" <<'PY'
import os, re, shutil, sqlite3, sys, xml.etree.ElementTree as ET
K, T, mode = sys.argv[1:4]
live = bool(os.environ.get("FOREST_LIVE"))
sys.path.insert(0, T); sys.dont_write_bytecode = True
try: import accent
except ImportError: accent = None        # an older theme folder: everything green
GREEN = {"area": "#187542", "ring": "#2FA866", "saver": "#5FD39A"}
colours, wrong = GREEN, ""
if accent and mode != "revert": colours, wrong = accent.read(); colours = accent.palette(colours)
earlier = accent.used(T) if accent else []          # what the files may be in now
def green(text): return accent.green(text, earlier) if earlier else text
def tint(text): return accent.tint(text, colours) if accent else text
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
def copy_whole(src, dst):      # a copy that is whole, and on the drive before it counts: a saved original must never be half a file
    import os, shutil
    shutil.copy2(src, dst + ".new")
    try:
        with open(dst + ".new", "r+b") as f: os.fsync(f.fileno())
    except OSError: pass
    os.replace(dst + ".new", dst)
def valid(text):
    try: ET.fromstring(text.encode("utf-8")); return True
    except ET.ParseError: return False
skin = K + "/addons/skin.arctic.fuse.2"
texts = [skin + "/1080i/Includes_OSD.xml", skin + "/1080i/script-skinvariables-generator-textures-includes.xml"]
settings = K + "/userdata/addon_data/skin.arctic.fuse.2/settings.xml"
gui = K + "/userdata/guisettings.xml"
SKIN_IDS = ("focuscolor.name", "gradientcolor.name", "watchedprogresscolor.name")
# skin switches turned off here: coloured rating and status icons (a teal TMDb mark, a green or teal calendar), and the
# date in digits after a show's status ("Ended 09/03/2018" -> "Ended")
SKIN_OFF = ("furniture.enablecolourratings", "customrating.enablepremierestatusdates")

def ring():
    """the ring round the tile in focus: kodi-polish.sh writes its green beside the accent it belongs to"""
    f = skin + "/1080i/Includes_Textures_Native.xml"
    if not os.path.exists(f): return
    s = open(f, encoding="utf-8", newline="").read()
    new = re.sub(r'(<variable name="ColorRing"><value condition="String\.IsEqual\(Skin\.String\(focuscolor\.name\),ff)[0-9a-f]{6}(\)">ff)[0-9a-f]{6}(?=<)',
                 lambda m: m.group(1) + colours["area"][1:].lower() + m.group(2) + colours["ring"][1:].lower(), s)
    if new != s and valid(new): save(f, new, "")

def clear_texture_cache():
    """Kodi keeps its own copy of every image by path; drop the theme's so the recoloured files are read again."""
    db = K + "/userdata/Database/Textures13.db"
    if live: print("live: textures"); return
    if not os.path.exists(db): return
    con = sqlite3.connect(db)
    rows = con.execute("select id, cachedurl from texture where url like '%kodi-theme%'").fetchall()
    for tid, cached in rows:
        con.execute("delete from sizes where idtexture=?", (tid,)); con.execute("delete from texture where id=?", (tid,))
        f = K + "/userdata/Thumbnails/" + cached
        if os.path.exists(f): os.remove(f)
    con.commit(); con.close(); print("texture cache: %d entries dropped" % len(rows))

if mode == "revert":
    for f in texts + [skin + "/1080i/Includes_Hubs.xml"]:
        if os.path.exists(f + ".pre-night"): shutil.move(f + ".pre-night", f)
    for f, ids in ((settings, [pre + sid for pre in ("", "defaultuser.") for sid in SKIN_IDS + ("revertselectedtext",)] + list(SKIN_OFF)), (gui, ["lookandfeel.skincolors"])):
        if not os.path.exists(f + ".pre-night"): continue
        s, was = (open(p, encoding="utf-8", newline="").read() for p in (f, f + ".pre-night"))
        for sid in ids:          # each goes back to what it was; one that apply added goes away
            pat = r'[ \t]*<setting id="%s"[^>]*>[^<]*</setting>\r?\n?' % re.escape(sid)
            m = re.search(pat, was)
            s = re.sub(pat, lambda _: m.group(0) if m else "", s)
        save(f, s, ""); os.remove(f + ".pre-night")
    old = T + "/pre-night-art"
    if os.path.isdir(old):
        for root, _, files in os.walk(old):
            for n in files:
                src = os.path.join(root, n); copy_whole(src, T + src[len(old):])
        shutil.rmtree(old)
    ring(); shutil.rmtree(T + "/accent-art", ignore_errors=True)
    if os.path.exists(T + "/accent-used.json"): os.remove(T + "/accent-used.json")
    clear_texture_cache(); print("Forest night reverted"); sys.exit(0)

# ---- apply / refresh ----
fresh = mode == "apply"
if fresh and os.path.exists(gui + ".pre-night"): sys.exit("already applied (revert first)")
if not fresh and not os.path.exists(gui + ".pre-night"): sys.exit(0)          # Forest night is not on
if wrong: print("Forest night: %s; everything is green" % wrong)
SWAPS = [  # order matters: the special cases first, then the plain colour map
    (r"<focusedcolor>FF151E1B</focusedcolor>", "<focusedcolor>FFF3F1EA</focusedcolor>"),          # light text on the green focus
    (r'(<texture(?:focus|sliderbarfocus) colordiffuse=")FFF3F1EA', r"\g<1>FF187542"),               # focused buttons
    (r"<textcolor>FFFAED8F", "<textcolor>FF5FD39A"),                                               # yellow text: a lighter green that stays readable
    ("151E1B", "0F1110"), ("1C2723", "171918"), ("2A3833", "232625"), ("222E2A", "1B1D1C"), ("46574F", "4A4D4B"),
    ("8FA39B", "9A9E9C"), ("B8C4BF", "C0C3C1"), ("C9D6D0", "D2D5D3"), ("071612", "050606"), ("03100C", "000000"),
    ("FAED8F", "187542"), ("FF616B", "187542"),
    ("1F8A4F|166A3C", "187542")]   # the accents of older versions
def recolour(text):
    for old, new in SWAPS: text = re.sub(old, new, text, flags=re.I)
    return text.replace("•", "·")          # one separator everywhere: the player's title and codec lines used the heavier dot
def keep(f, s, paint):
    """*.pre-night must be the original of the file as it is now: after an add-on or skin update (or a newer theme patch)
    replaced the file, the old copy belongs to the old version and revert would put that back. Recoloured, both must match."""
    b = f + ".pre-night"
    if fresh or not os.path.exists(b) or paint(open(b, encoding="utf-8", newline="").read()).lower() != paint(s).lower():   # colours differ in case only
        if earlier and s != open(f, encoding="utf-8", newline="").read(): save(b, s, "")      # its accent is not green now: kept in green
        else: copy_whole(f, b)
if accent: accent.note(T, colours)          # first: a run cut short is put right by the next one
for f in texts:
    if not os.path.exists(f): continue
    s0 = open(f, encoding="utf-8", newline="").read(); s = green(s0)
    if not valid(s): print("Forest night: %s is not valid XML, left as it is" % f); continue
    keep(f, s, recolour)
    if tint(recolour(s)) != s0: save(f, tint(recolour(s)), "")
ring()
# colour file: same names as Forest bloom, new values
bloom = open(skin + "/colors/Forest bloom.xml", encoding="utf-8").read()
night = tint(recolour(bloom)).replace("Forest bloom theme", "Forest night theme (kodi-night.sh)")
for f in (skin + "/colors/Forest night.xml", T + "/Forest night.xml"):      # only when it differs: this runs at every start of Kodi
    if not os.path.exists(f) or open(f, encoding="utf-8").read() != night: save(f, night)
# skin settings: highlight, focus and progress in the accent; light text on the highlight
if not fresh and not os.path.exists(settings): s = s0 = None; print("Forest night: the skin has no settings yet; its colours go in at the next start")
else:
    if fresh: copy_whole(settings, settings + ".pre-night")
    s = s0 = open(settings, encoding="utf-8", newline="").read()
def setting(s, sid, kind, value):
    pat = r'(<setting id="%s" type="%s">)[^<]*(</setting>)' % (re.escape(sid), kind)
    if re.search(pat, s): return re.sub(pat, r"\g<1>%s\g<2>" % value, s)
    return s.replace("</settings>", '    <setting id="%s" type="%s">%s</setting>\n</settings>' % (sid, kind, value))
for pre in ("", "defaultuser.") if s else ():
    for sid in SKIN_IDS: s = setting(s, pre + sid, "string", "ff" + colours["area"][1:].lower())
    s = setting(s, pre + "revertselectedtext", "bool", "true")
for sid in SKIN_OFF if s else (): s = setting(s, sid, "bool", "false")
if live and s: print("".join("live: string %s ff%s\n" % (sid, colours["area"][1:].lower()) for sid in [pre + sid for pre in ("", "defaultuser.") for sid in SKIN_IDS]), end="")
elif s != s0: save(settings, s, "")
if fresh: copy_whole(gui, gui + ".pre-night")
g = open(gui, encoding="utf-8", newline="").read() if os.path.exists(gui) else ""      # refresh goes on without it
g2 = re.sub(r'<setting id="lookandfeel.skincolors"[^>]*>[^<]*', '<setting id="lookandfeel.skincolors">Forest night', g)   # drops default="true"
if fresh and g2 == g: sys.exit("guisettings: skin colours setting not found")
if g2 != g and not live: save(gui, g2, "")
# graphics. In another accent than green, the ones with the accent in them come from accent-art/, painted once by accent.py
new, old = T + "/night-art", T + "/pre-night-art"
painted = accent.paint(new, T + "/accent-art", colours) if accent else {}
n = 0
for root, _, files in os.walk(new):
    for name in files:
        src = os.path.join(root, name); rel = src[len(new):]; dst = T + rel
        src = painted.get(rel.replace(os.sep, "/"), src)
        if os.path.exists(dst) and open(src, "rb").read() == open(dst, "rb").read(): continue
        if fresh and os.path.exists(dst):
            os.makedirs(os.path.dirname(old + rel), exist_ok=True); copy_whole(dst, old + rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True); copy_whole(src, dst); n += 1
if n: clear_texture_cache()          # not at every start: Kodi would have to rebuild its copy of every theme image

# start-up screen: the theme's ring as the loader and one line of text, instead of the skin's logo and Kodi spinner
hubs = skin + "/1080i/Includes_Hubs.xml"
h = open(hubs, encoding="utf-8", newline="").read()
if "forest-night-startup" not in h:
    a = h.find("<include>Object_StartUp_Logo</include>")
    b = h.find("</include>", h.find('<include content="Furniture_Busy" condition="$PARAM[busyspinner]">', a)) if a > 0 else -1
    if a > 0 and b > a:
        nl = "\r\n" if "\r\n" in h else "\n"
        ind = " " * 16
        def img(name, extra=""):
            return (ind + '<control type="image"><centerleft>50%</centerleft><centertop>500</centertop><width>120</width><height>120</height>'
                    '<texture>' + T + '/player/' + name + '</texture>' + extra + '</control>' + nl)
        new = ("<!-- forest-night-startup -->" + nl + img("ring-track.png") +
               img("ring-arc.png", '<animation effect="rotate" end="-360" center="auto" time="1100" loop="true" condition="true">Conditional</animation>') +
               ind + '<control type="label"><centertop>620</centertop><height>40</height><aligny>center</aligny><align>center</align>'
               '<textcolor>main_logo</textcolor><label>Loading</label></control>')
        if valid(h[:a] + new + h[b + len("</include>"):]):
            copy_whole(hubs, hubs + ".pre-night")          # h has no Forest night in it here, so it is this skin version's own
            save(hubs, h[:a] + new + h[b + len("</include>"):], "")
        else: print("start-up screen: the result is not valid, left alone")
    else:
        print("start-up screen: skin layout changed, left alone")
h = open(hubs, encoding="utf-8", newline="").read().replace("<label>Getting things ready</label>", "<label>Loading</label>")      # an older version's wording
a = h.find('<include name="Hub_Widget_Splash">'); b = h.find("forest-night-startup", a)
plain = '<control type="image"><texture colordiffuse="main_bg_100">common/white.png</texture></control><!-- forest-night-startup-bg: no skin artwork -->'
if 0 < a < b and h[a:b].count("<include>Background_StartUp</include>") == 1: h = h[:a] + h[a:b].replace("<include>Background_StartUp</include>", plain) + h[b:]
if h != open(hubs, encoding="utf-8", newline="").read() and valid(h): save(hubs, h, "")
print("Forest night %s: %d graphics" % ("applied" if fresh else "refreshed", n))
PY
