# The Forest look for Fen Light

Fen Light is an add-on for Kodi by Tikipeter, in the build of AnonyMouse. **This look is not from them**: they did not make it, have not approved
it, and do not answer questions about it. None of their files are in this repository. The installer changes the copy that you have installed
already, on your device, and can put every file back.

It is off until you ask for it:

```sh
python install.py tv --set fen_light on
python install.py tv
```

`deck` instead of `tv` is for a [mobile device](installation.md#mobile-device).

Seen on a real Kodi 21.3 (Batocera 44 in a virtual machine) with the add-on as its authors made it: the title pages, the next-episode card, choices, question, notice, progress, text, settings and person page, in green and in blue, switched off and on again. Discover, the pictures and the colour picker were not opened.

## What it changes

| Part | What you see |
|---|---|
| Title page | A page of this theme's own: logo, year, age rating and length, up to four lines of plot, rating, how far you are and when it ends, one row of icon buttons that open to show their name, the people behind it, and the rows (cast, recommended, reviews ...) below |
| Next-episode card | A card of this theme's own at the top right: picture, "Next episode in", the episode as S1 E4, and the three buttons |
| Episode lists | "S1 E4 · Name" instead of "01x04 - Name" |
| Question, notice, choices, progress, person page, texts, pictures, Discover, settings | Their own windows in the theme's shades: dark ground, warm white text, the accent only where the focus is |

All of it follows your [accent colour](settings.md). Menus, settings and buttons keep Fen Light's names. The buttons on the title page are the ones chosen in
Fen Light's own settings.

"Stop playback?" is part of the theme itself and needs nothing of this.

## What it does not touch

Everything that has to do with finding, choosing or downloading something to play, the windows of that included: they look as Fen Light made them.
The add-on's data, sign-ins and settings stay as they are.

## Which version

It is made for **Fen Light 2.1.63**, and knows its files by their content. With another version, or a file that somebody has changed, that window stays as it
is, whole, and the installer says so: `made for Fen Light 2.1.63, yours is ...`. A build that has a Forest look in it already is not touched at all.

An update of Fen Light, or installing it again, takes the look away. The TV puts it back before the next start of Kodi where the version still fits. On the
mobile device, and wherever it does not fit, `python install.py <device> --check` says so; run the installer again.

## Undo

```sh
python install.py tv --set fen_light off
python install.py tv
```

Every file is then as it was, byte for byte. On the device itself, with Kodi closed:
`KODI_DIR=<Kodi's folder> python3 <theme folder>/fenlight/look.py undo`.

Each original lies beside its file as `*.pre-forest`. If one of them is missing, install Fen Light again: that takes the look away too.

## How it is made

| File in `fenlight/` | |
|---|---|
| `windows.py` | Makes the two windows of our own. It uses only what the add-on's program asks a window for: the numbers of the controls it fills and the names of the values it sets |
| `forest_look.py` | Goes into the add-on. Hands those two windows their values in parts (the year by itself, the percentage by itself). One line in the add-on asks for it |
| `shades.py` | Changes the colours in the other windows |
| `look.py` | Checks, saves, writes, undoes |
| `made_for.json` | A checksum of each file it was made for. `known.py` writes it |
| `art/` | Masks, a ring, a pill, drawn by `make_art.py`. Icons are Arctic Fuse 2's, from your installation |

To look at the two windows without Kodi: `python tests/draw_window.py title out.png`. It shows where things stand, not how Kodi draws them.

With an untouched copy of the add-on in `tests/upstream/fenlight-original`, which git leaves out, `tests/test_fen_light.py` also tries everything on the real files
and compares every line of this repository's part with their text.
