#!/bin/bash
# Batocera user script, and the installer's on both devices: small things in TMDb Helper that were off.
#  1. The theme's colors for its genre folders.
#  2. No crash of its background thread when Trakt's stats reply holds a bare number.
#  3. Black title logos that can be seen.
#  4. A title's picture comes with its words.
#  5. The folders it misses.
# Licence: GPL 3.0, as TMDb Helper by jurialmunkey, whose code is in here and is changed (licences/GPL-3.0.txt, NOTICE.md). A program of its
# own for that reason: what changes the skin is in other files, under the skin's licence. Its marks are named after kodi-polish.sh, where
# this was before: a device that has them is up to date.
# Runs at every start of Kodi, before or after the scripts for the skin, so all re-apply after an update of TMDb Helper.
# Undo: delete this script and restore the *.pre-polish files next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
K=${KODI_DIR:-/userdata/system/.kodi}
A=$K/addons
H=$A/plugin.video.themoviedb.helper
T=${KODI_THEME:-/userdata/system/kodi-theme}
# a copy that is there whole or not at all, and on the drive before it counts: a saved original, and one going back.
# Never an empty file: a power cut can leave one, and put back it would pass for the skin's own
whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }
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

# 1. TMDb Helper's genre folders (Action, Comedy...) kept the add-on's own pictures: Trakt icons in bright red and its blue
#    logo as the big picture. The icons get the theme's cream and greys, the big picture is the Browse tab's Discover tile.
#    The word TRAKT under each drawing goes (too small to read on a tile, and the list says where it is from), and the
#    drawing moves to the middle. A word beside its drawing (Episode Groups) is that icon's name and stays.
#    Plain Python, because the mobile device has no Pillow outside Kodi; about 0.1 s an icon, once after an add-on update.
OLD=$H/.forest-old-pictures      # there until Kodi's own copies of the old pictures are gone, also after a run that broke off
if [ -f "$H/fanart.jpg" ] && [ -f "$T/browse/discover.jpg" ] && ! cmp -s "$T/browse/discover.jpg" "$H/fanart.jpg"; then
  [ -f "$H/fanart.jpg.pre-polish" ] || whole "$H/fanart.jpg" "$H/fanart.jpg.pre-polish"
  : > "$OLD"; whole "$T/browse/discover.jpg" "$H/fanart.jpg"
fi
[ -d "$H/resources/icons/trakt" ] && python3 - "$H/resources/icons/trakt" "$K/userdata" "$OLD" <<'PY'
import glob, os, shutil, sqlite3, struct, sys, zlib
from itertools import accumulate
folder, userdata, pending = sys.argv[1:]
def keep(src, dst):      # a copy that is whole, and on the drive before it counts: a saved original must never be half a file
    import os, shutil
    shutil.copy2(src, dst + ".new")
    try:
        with open(dst + ".new", "r+b") as f: os.fsync(f.fileno())
    except OSError: pass
    os.replace(dst + ".new", dst)
MARK = b"forest-bloom-polish: icon v3"
DRAWN = b"forest-bloom-polish: icon v"      # by any version of this step
INK, GREY = (243, 241, 234), (154, 158, 156)      # cream and the secondary grey

def part(r, g, b):
    """what a pixel belongs to: 0 the tile, 1 the drawing (red in the add-on's picture), 2 a word (white)"""
    top = max(r, g, b)
    return 1 if top - min(r, g, b) >= 12 else 0 if top < 60 else 2

def wordless(px, parts, width, height, step, look, make, movable):
    """takes the word under the drawing, or the name beside it, out of px (the pixels, row after row) and puts the
    drawing in the middle. look: a pixel's color, make: the pixel for a color, movable: no see-through corners that a
    move would cut"""
    has = lambda y, what: what in parts[y * width:(y + 1) * width]
    drawing = [y for y in range(height) if has(y, 1)]; white = {y for y in range(height) if has(y, 2)}
    if not drawing or not white: return
    across = lambda what: [x for x in range(width) if what in parts[x::width]]
    wide, name = across(1), across(2)
    if name[0] - wide[-1] >= 10:
        # The icon's name stands beside the drawing, with clear tile between (Up Next, Episode Groups). The icon is shown
        # small, next to the list's own name: the drawn name is too small to read there and pushes the drawing off centre.
        soft = max(3, height // 32)      # the name's shadow reaches this far around it
        y0, y1 = max(min(white) - soft, 0), min(max(white) + soft, height - 1)
        # the fill starts no further left than half way to the drawing: the tile it runs on from is then clear of the drawing's own shadow
        x0, x1 = max(name[0] - soft, (wide[-1] + name[0]) // 2 + 2), name[-1] + soft; n = x1 - x0 + 1
        if x1 > width - 5: return      # no tile right of the name to fill from
        def shade(y, x):
            near = [look(px[(v * width + u) * step:(v * width + u + 1) * step]) for v in range(max(y - 2, 0), min(y + 3, height)) for u in range(x, x + 4)]
            return [sum(c) / len(near) for c in zip(*near)]
        for y in range(y0, y1 + 1):      # each row runs on from the tile left of the name to the tile right of it
            a, b = shade(y, x0 - 4), shade(y, x1 + 1)
            px[(y * width + x0) * step:(y * width + x1 + 1) * step] = b"".join(make(tuple(round(p + (q - p) * (i + 1) / (n + 1)) for p, q in zip(a, b))) for i in range(n))
        right = (width - wide[0] - wide[-1]) // 2
        if movable and 0 < right <= wide[0]:
            # the columns left of the drawing folded back fill the left, so the tile's grain carries on; the columns that leave on the right are tile
            rows = []
            for y in range(height):
                row = px[y * width * step:(y + 1) * width * step]
                rows.append(b"".join(row[x * step:(x + 1) * step] for x in range(right - 1, -1, -1)) + row[:(width - right) * step])
            px[:] = b"".join(rows)
        return
    last = first = max(white)
    while first - 1 in white: first -= 1
    # the word is the lowest block of white, with clear tile between it and the drawing. White that touches the
    # drawing is part of it
    if first - drawing[-1] <= max(2, height // 64): return
    soft = max(3, height // 32)      # the word's shadow reaches this far around it
    y0, y1 = max(first - soft, drawing[-1] + 2), min(last + soft, height - 1)
    columns = [x for x in range(width) if 2 in parts[first * width + x:(last + 1) * width:width]]
    x0, x1 = columns[0] - soft, columns[-1] + soft; n = x1 - x0 + 1
    if x0 < 4 or x1 > width - 5: return      # no tile beside the word to fill from
    def tile(y, x):
        """the tile's shade about there: its grain evened out over a few pixels, none of them the drawing's"""
        near = [look(px[(v * width + u) * step:(v * width + u + 1) * step]) for v in range(max(y - 2, drawing[-1] + 2), min(y + 3, height)) for u in range(x, x + 4)]
        return [sum(c) / len(near) for c in zip(*near)]
    for y in range(y0, y1 + 1):      # each row runs on from the tile on its left to the tile on its right
        a, b = tile(y, x0 - 4), tile(y, x1 + 1)
        px[(y * width + x0) * step:(y * width + x1 + 1) * step] = b"".join(make(tuple(round(p + (q - p) * (i + 1) / (n + 1)) for p, q in zip(a, b))) for i in range(n))
    down = (height - drawing[0] - drawing[-1]) // 2
    if movable and 0 < down <= drawing[0]:
        # the rows above the drawing folded back fill the top, so the tile's grain carries on; the rows that leave at the bottom are tile
        row = lambda y: px[y * width * step:(y + 1) * width * step]
        px[:] = b"".join(row(y) for y in range(down - 1, -1, -1)) + px[:(height - down) * width * step]

def color(r, g, b):
    top = max(r, g, b); glyph = top - min(r, g, b) >= 12
    if not glyph and top < 60: return tuple(round(v * 0.75) for v in (r, g, b))      # the grey tile, as dark as the theme's panels
    t = min(max((top - 44) / ((236 if glyph else 255) - 44), 0), 1)                  # how much of this pixel is drawing, the rest is tile
    return tuple(round(33 + (c - 33) * t) for c in (INK if glyph else GREY))         # the glyph cream, the word under it grey

def pixels(data, size, rows, step):
    """a PNG's pixels without its row filters"""
    raw, out, above = zlib.decompress(data), bytearray(), bytes(size)
    for y in range(rows):
        kind, row = raw[y * (size + 1)], bytearray(raw[y * (size + 1) + 1:(y + 1) * (size + 1)])
        if kind == 1:
            for i in range(step): row[i::step] = bytes(v & 255 for v in accumulate(row[i::step]))
        elif kind == 2: row = bytearray((v + u) & 255 for v, u in zip(row, above))
        elif kind:
            for i in range(size):
                left, up, corner = (row[i - step], above[i], above[i - step]) if i >= step else (0, above[i], 0)
                if kind == 3: guess = (left + up) >> 1
                else:
                    a, b, c = abs(up - corner), abs(left - corner), abs(left + up - 2 * corner)
                    guess = left if a <= b and a <= c else up if b <= c else corner
                row[i] = (row[i] + guess) & 255
        out += row; above = row
    return out

def redraw(png):
    chunks, at = [], 8
    while at < len(png):
        size = struct.unpack(">I", png[at:at + 4])[0]
        chunks.append((png[at + 4:at + 8], png[at + 8:at + 8 + size])); at += size + 12
    width, height, depth, kind, _, _, laced = struct.unpack(">IIBBBBB", chunks[0][1])
    step = {2: 3, 3: 1, 6: 4}.get(kind)
    packed = depth != 8 or laced      # its pixels are not read: with a list of colors that list still changes, and a word stays
    if not step or (kind != 3 and packed): raise ValueError("another kind of PNG")
    px = None if packed else pixels(b"".join(d for name, d in chunks if name == b"IDAT"), width * step, height, step)
    clear = any(name == b"tRNS" for name, _ in chunks) or (kind == 6 and min(px[3::4]) < 255)
    data = {}
    if kind == 3:      # the pixels name a color in the list: the word goes from the pixels, the colors change in the list
        pal = b"".join(d for name, d in chunks if name == b"PLTE"); listed = list(zip(pal[0::3], pal[1::3], pal[2::3]))
        tiles = [i for i, c in enumerate(listed) if not part(*c)]; nearest = {}
        def make(c):
            if c not in nearest: nearest[c] = bytes((min(tiles, key=lambda i: sum(abs(p - q) for p, q in zip(listed[i], c))),))
            return nearest[c]
        if px: wordless(px, px.translate(bytes(part(*listed[i]) if i < len(listed) else 0 for i in range(256))), width, height, step, lambda p: listed[p[0]], make, not clear)
        data[b"PLTE"] = bytes(v for c in listed for v in color(*c))
    else:
        old = list(zip(px[0::step], px[1::step], px[2::step])); parts = {c: part(*c) for c in set(old)}
        wordless(px, bytes(parts[c] for c in old), width, height, step, tuple, bytes, not clear)
        old = list(zip(px[0::step], px[1::step], px[2::step])); new = {c: color(*c) for c in set(old)}
        for i in range(3): px[i::step] = bytes(new[c][i] for c in old)
    if px: data[b"IDAT"] = zlib.compress(b"".join(b"\0" + px[y * width * step:(y + 1) * width * step] for y in range(height)))
    out, done = [], set()
    for name, d in chunks:
        if name in data:
            if name in done: continue
            done.add(name); d = data[name]
        out.append((name, d))
    out.insert(1, (b"tEXt", b"Comment\0" + MARK))
    return png[:8] + b"".join(struct.pack(">I", len(d)) + name + d + struct.pack(">I", zlib.crc32(name + d)) for name, d in out)

for path in sorted(glob.glob(folder + "/*.png")):
    with open(path, "rb") as f: png = f.read()
    if MARK in png[:200]: continue
    saved = path + ".pre-polish"; ours = DRAWN in png[:200]
    if ours:      # an older version of this step drew it: once more from the add-on's own picture
        try:
            with open(saved, "rb") as f: png = f.read()
        except OSError: png = b""
        if not png or DRAWN in png[:200]: print("tmdbh-small-fixes: %s stays as an older version drew it (the add-on's own picture is not there)" % os.path.basename(path)); continue
    try: new = redraw(png)
    except Exception as e: print("tmdbh-small-fixes: %s keeps its own colors (%s)" % (os.path.basename(path), e)); continue
    open(pending, "w").close()
    if not ours: keep(path, saved)
    with open(path + ".new", "wb") as f: f.write(new); f.flush(); os.fsync(f.fileno())
    os.replace(path + ".new", path)
db = userdata + "/Database/Textures13.db"
if os.path.exists(pending) and os.environ.get("FOREST_LIVE"): print("live: textures")          # beside an open Kodi: its settings page asks Kodi to forget them
elif os.path.exists(pending) and os.path.exists(db):      # Kodi shows its own copy of a picture for up to a day: drop those
    con = sqlite3.connect(db)
    for tid, cached in con.execute("select id, cachedurl from texture where url like '%plugin.video.themoviedb.helper%/icons/trakt/%' or url like '%plugin.video.themoviedb.helper%/fanart.jpg'").fetchall():
        con.execute("delete from sizes where idtexture=?", (tid,)); con.execute("delete from texture where id=?", (tid,))
        if os.path.exists(userdata + "/Thumbnails/" + cached): os.remove(userdata + "/Thumbnails/" + cached)
    con.commit(); con.close()
if os.path.exists(pending): os.remove(pending)
PY

# 2. Trakt's reply about your numbers can hold a bare number where TMDb Helper goes through a list: its background thread ended there
S=$H/resources/tmdbhelper/lib/query/database/trakt_stats.py
OLD='for item_k, item_v in base_v.items()'
if [ -f "$S" ] && ! grep -qF "isinstance(base_v, dict) else ())  # forest-bloom-polish" "$S" && grep -qF "$OLD" "$S" && { python3 -m py_compile "$S" 2>/dev/null || { echo "tmdbh-small-fixes: $S is not valid Python, left as it is"; false; }; }; then
  whole "$S" "$S.pre-polish"
  sed -i "s/$OLD/for item_k, item_v in (base_v.items() if isinstance(base_v, dict) else ())  # forest-bloom-polish/" "$S"
  python3 -m py_compile "$S" || { whole "$S.pre-polish" "$S"; echo "tmdbh-small-fixes: TMDb Helper patch failed, original restored"; }
fi
# 3. title logos drawn in black or near-black cannot be seen on the night page. TMDb
#    Helper already makes the cropped copy of every logo the skin shows; one whose brightest parts are still darker than
#    50 of 255 is painted in the theme's text color there (about one logo in a hundred; a dark red starts at 59).
#    The copies go to a folder of their own, so ones made before this are made again.
G=$H/resources/tmdbhelper/lib/monitor/images.py
if [ -f "$G" ] && ! grep -qF "forest-bloom-polish: dark logos" "$G"; then
  python3 - "$G" <<'PY'
import ast, shutil, sys
path = sys.argv[1]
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
t = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
SAVE = "                img.thumbnail(self.crop_size)" + nl + "                _saveimage(img, destination)"
READABLE = """def _readable_logo(img):  # forest-bloom-polish: dark logos
    rgba = img.convert('RGBA')
    alpha = rgba.getchannel('A')
    counts = rgba.convert('L').histogram(alpha.point(lambda v: 255 if v > 127 else 0))
    if sum(counts[50:]) * 20 >= sum(counts):  # a twentieth of it can be seen: the logo keeps its own colors
        return img
    light = rgba.copy()
    light.paste((243, 241, 234), (0, 0) + rgba.size)
    light.putalpha(alpha)
    return light


""".replace("\n", nl)
# two of its threads make the same copy, and the second gives Kodi the file the first is still writing: the logo would stay away
WRITE = "    with xbmcvfs.File(targetfile, 'wb') as f:" + nl + "        image.save(f, 'PNG')" + nl
WHOLE = """    part = f'{targetfile}.{get_ident()}'  # forest-bloom-polish: whole files only
    with xbmcvfs.File(part, 'wb') as f:
        image.save(f, 'PNG')
    xbmcvfs.rename(part, targetfile)
""".replace("\n", nl)
TEMP = "f'temp_{filename}'"      # the same for the picture it makes the copy from
PATH = "format('crop_v2')"
if "def _saveimage_png(" in t:       # TMDb Helper 6.22: the same steps, and no copy to make the picture from
    SAVE, PATH, TEMP = SAVE.replace("_saveimage(", "_saveimage_png("), "format('crop')", None
    WRITE = WRITE.replace("image.save(f, 'PNG')", "image.save(f, image_format, **kwargs)")
    WHOLE = WHOLE.replace("image.save(f, 'PNG')", "image.save(f, image_format, **kwargs)")
if t.count(SAVE) != 1 or t.count(WRITE) != 1 or TEMP and t.count(TEMP) != 1 or t.count(PATH) != 1 or t.count("class ImageFunctions(") != 1:
    sys.exit("tmdbh-small-fixes: TMDb Helper's logo code not found (it changed), dark logos stay dark")
t = t.replace(SAVE, SAVE.replace("(img,", "(_readable_logo(img),")).replace(WRITE, WHOLE)
if TEMP: t = t.replace(TEMP, "f'temp_{get_ident()}_{filename}'")
t = t.replace(PATH, PATH.replace("')", "_readable')")).replace("class ImageFunctions(", "from threading import get_ident" + nl + nl + nl + READABLE + "class ImageFunctions(", 1)
ast.parse(t)
keep(path, path + ".pre-polish")
save(path, t, "")
PY
fi
# 4. a title's words change 0.2 s before the picture behind them, as TMDb Helper tells the skin which picture only once its
#     blurred copy, the cropped logo and the colors are made. With this it says so before it starts on them. A file without the
#     mark is TMDb Helper's own, so it is the one to keep beside it, also after an update
G=$H/resources/tmdbhelper/lib/monitor/imgmon.py
if [ -f "$G" ] && ! grep -qF "forest-bloom-polish: picture first" "$G"; then
  python3 - "$G" <<'PY'
import ast, os, shutil, sys
path = sys.argv[1]
t = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
WORK = "        if not self.update_properties(self.blurcrop_properties, use_current_window=self.is_current_window_images):" + nl
CALL = "        self.picture_first()  # forest-bloom-polish: picture first" + nl
FIRST = """    def picture_first(self):
        if not get_condvisibility("Skin.HasSetting(TMDbHelper.EnableBlur)"):
            return
        source = self.get_property('Blur.SourceImage')
        if '{x}' in (source or ''):      # extra fanart: a random one on each ask, so asking twice would show two pictures
            return
        picture = self.get_artwork(
            source=source, build_fallback=True,
            built_artwork=self.remote_artwork.get(self.pre_item)) or self.get_property('Blur.Fallback')
        if picture:
            self.update_properties({'blurimage.original': picture}, use_current_window=self.is_current_window_images)

""".replace("\n", nl)
PLACE = "    cur_blurcrop_properties = None" + nl
if t.count(WORK) != 1 or t.count(PLACE) != 1:
    sys.exit("tmdbh-small-fixes: TMDb Helper's picture code not found (it changed), pictures come after their words")
t = t.replace(WORK, CALL + WORK).replace(PLACE, FIRST + PLACE)
ast.parse(t)
def put(name):      # whole or not at all, and on the drive before it counts
    with open(name + ".new", "rb+") as f: os.fsync(f.fileno())
    os.replace(name + ".new", name)
shutil.copy2(path, path + ".pre-polish.new"); put(path + ".pre-polish")
with open(path + ".new", "w", encoding="utf-8", newline="") as f: f.write(t)
shutil.copymode(path, path + ".new"); put(path)
PY
fi
# 5. TMDb Helper lists three folders it never creates and logs an error for each, every 10 minutes
D=$K/userdata/addon_data/plugin.video.themoviedb.helper
[ -d "$D" ] && mkdir -p "$D/log_tagger" "$D/log_library" "$D/timer_report"
exit 0
