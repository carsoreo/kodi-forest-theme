"""The theme's shades for Fen Light's other windows. Those stay what they are, line for line: only the colours in them change, and words that
they put in capitals are shown as they are written. One grey does three jobs there, so where it stands decides what it becomes."""
import re

import windows

ACCENT, WORDS, FRAME, DIM, STATUS = "187542", "F3F1EA", "3A3D3C", "9A9E9C", "5FD39A"
GREY, DARK = "CCCCCC", "1F2020"
# what is left once the grey is told apart: their shade -> the theme's
PLAIN = {DARK: "171918", "302F2F": "232625", "4A4347": "232625", "555556": "4A4D4B", "9C9A9B": DIM, "A9A8A8": DIM, "B7B4BB": "C0C3C1"}


def colour(before, theirs, ours, text, flags=re.I):
    """before: what stands in front of the colour, as a pattern; the two digits for how solid it is stay"""
    return re.sub(r"(%s)([0-9A-F]{2})(?:%s)(?![0-9A-F])" % (before, theirs), lambda m: m[1] + m[2] + ours, text, flags=flags)


def recolour(text):
    rows = [m.span() for m in re.finditer(r"<focusedlayout.*?</focusedlayout>", text, re.S)]

    def picture(m):
        """an icon is drawn like a word. Any other grey picture is the highlight where it shows the focus, else a frame or a line"""
        if re.search(r"radio_button|addon_icon|common/(info|arrow)", m[4]): return m[1] + m[2] + WORDS + m[4]
        if m[3].upper() == DARK: return m[0]
        rest = text[m.end():].partition("</control>")[0]; focus = any(a <= m.start() < b for a, b in rows) or "HasFocus" in rest
        return m[1] + m[2] + (ACCENT if focus else FRAME) + m[4]
    text = re.sub(r'(<texture [^<>]*colordiffuse=")([0-9A-F]{2})(%s|%s)("[^<>]*>[^<]*)' % (GREY, DARK), picture, text, flags=re.I)
    text = colour(r'<texture(?:focus|sliderbarfocus)[^<>]*colordiffuse="', GREY, ACCENT, text)
    text = colour(r"<(?:focused|text|selected)color>", GREY + "|" + DARK, WORDS, text)
    text = colour(r"<textcolor>", "4A4347", "D2D5D3", text)
    text = colour(r"<textcolor>|\[COLOR ", "B40025", STATUS, text)
    for theirs, ours in PLAIN.items(): text = colour(r'"|>|\[COLOR ', theirs, ours, text)
    text = re.sub(r'colordiffuse="red"(?=[^<>]*>[^<]*selected)', 'colordiffuse="FF%s"' % WORDS, text)          # a red tick would stand on the accent
    # a window as large as the screen stands on the theme's plain ground, not on a dimmed picture
    back = "<texture>$INFO[%s]</texture>" % windows.prop("fanart")
    if back in text: text = re.sub(r'(colordiffuse="FF)000000(?="[^<>]*>[^<]*white\.png)', r"\g<1>" + windows.GROUND[2:], text.replace(back, "<texture></texture>"), count=1)
    text = text.replace("[UPPERCASE]", "").replace("[/UPPERCASE]", "")
    return marked(text)


def marked(text):
    """the mark goes behind the window's own first tag"""
    m = re.search(r"<window\b[^>]*>", text)
    return text[:m.end()] + "<!-- %s -->" % windows.MARK + text[m.end():] if m else text
