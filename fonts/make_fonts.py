"""Makes fonts/ForestInter-{Bold,Regular,Light}.ttf from the skin's Inter files: the same font, but the digit 1 is the
font's own proportional alternate (glyph "one.ss01", 816 units wide) instead of the default, which is as wide as a 0
(1292 units) and so stands in a gap: "S1 E1", "2011", "11m". Kodi cannot switch OpenType features on, so the choice has
to be made in the file.

    python fonts/make_fonts.py <folder with the skin's Inter-*.ttf>      (needs fontTools; run on a PC, not on a device)

Inter is under the SIL Open Font License, which allows changed copies under another name."""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont

src, out = Path(sys.argv[1]), Path(__file__).resolve().parent
for weight in ("Bold", "Regular", "Light"):
    font = TTFont(src / ("Inter-%s.ttf" % weight))
    wide, narrow = font["hmtx"]["one"][0], font["hmtx"]["one.ss01"][0]
    assert narrow < wide == font["hmtx"]["zero"][0], (weight, wide, narrow)
    for table in font["cmap"].tables:
        if ord("1") in table.cmap: table.cmap[ord("1")] = "one.ss01"
    for record in font["name"].names:                 # the family is named apart from Inter, as its licence asks of a changed copy
        if record.nameID in (1, 3, 4, 6, 16): record.string = record.toUnicode().replace("Inter", "ForestInter")
    font.save(out / ("ForestInter-%s.ttf" % weight))
    print("ForestInter-%s.ttf: 1 is %d wide, was %d" % (weight, narrow, wide))
