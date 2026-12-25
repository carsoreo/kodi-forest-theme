# Licence and credits

This repository changes other people's work on a device. It ships very little of that work, but what it does ship keeps
its own licence.

## Credits

- **Arctic Fuse 2** (`skin.arctic.fuse.2`), the skin this themes, is by **jurialmunkey** and under
  [Creative Commons Attribution-NonCommercial-ShareAlike 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- **TMDb Helper** (`plugin.video.themoviedb.helper`) is also by jurialmunkey, under the GPL 3.0.
- **Fen Light** is by Tikipeter, in the build of AnonyMouse. It has no published licence, so none of its files are here. The [look for it](docs/fen-light.md) is off
  by default, is not from its authors, and changes only the copy that somebody has installed.
- **Inter** is by The Inter Project Authors, under the SIL Open Font License 1.1.
- **Font Awesome 6 Free** (`browse-art/fa-solid.otf`) is by Fonticons, Inc.; the font is under the SIL Open Font
  License 1.1.
- **Kodi** is by the XBMC Foundation, under the GPL 2.0 or later.

## The films in the pictures

`docs/images/home.jpg`, `row.jpg`, `film.jpg`, `stop-playback.jpg`, `player.jpg` and `settings.jpg` show Kodi with open films. Their posters, logos and pictures were made smaller and stand in the skin's
frames, nothing else was changed. The plots were written for this.

| Film | By | Licence | Credit |
|---|---|---|---|
| [Sintel](https://durian.blender.org/sharing/) (2010) | Blender Foundation, Colin Levy | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | © copyright Blender Foundation, durian.blender.org |
| [Big Buck Bunny](https://peach.blender.org/about/) (2008) | Blender Foundation, Sacha Goedegebure | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | (c) copyright 2008, Blender Foundation / www.bigbuckbunny.org |
| Tears of Steel (2012) | Blender Foundation, Ian Hubert | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | (CC) Blender Foundation, mango.blender.org |
| Elephants Dream (2006) | Blender Foundation, Netherlands Media Art Institute, Bassam Kurdali | [CC BY 2.5](https://creativecommons.org/licenses/by/2.5/) | (c) copyright 2006, Blender Foundation / Netherlands Media Art Institute / www.elephantsdream.org |
| Cosmos Laundromat (2015), Spring (2019), Coffee Run (2020), Sprite Fright (2021), Charge (2022), Hero (2018), Wing It! (2023), The Daily Dweebs (2017), Caminandes: Llamigos (2016) | Blender Studio | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | © Blender Foundation, [studio.blender.org](https://studio.blender.org/remixing/) |

The ratings beside "TMDB" are from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.

## What is under which licence

| Files | Licence |
|---|---|
| `deck/kodi-deck-skin/Includes_*.xml`, `tests/fixtures/tv/addons/skin.arctic.fuse.2/`, `tests/fixtures/deck/1080i/` (copies and changed copies of Arctic Fuse 2 files), and the pieces of its XML in `tests/*.py`, but for `tests/test_tmdb_helper.py` | CC BY-NC-SA 4.0, as the skin. Not for commercial use. |
| `tests/fixtures/tv/addons/plugin.video.themoviedb.helper/` (cut-down copies of TMDb Helper files) | GPL 3.0, as the add-on. Text in `licences/GPL-3.0.txt` |
| The pieces of skin XML inside `forest-bloom-kodi.sh`, `kodi-film-page.sh`, `kodi-player-theme.sh`, `kodi-polish.sh`, `kodi-tabs-five.sh`, `kodi-tabs-games.sh`, `kodi-text-motion.sh`, `night/kodi-night.sh`, and inside `deck-kodi-player-theme.sh`, `deck-kodi-polish.sh`, `deck-kodi-tabs-six.sh` and `kodi-night.sh` in `deck/kodi-deck-skin/` | CC BY-NC-SA 4.0, as the skin they change |
| `tmdbh-small-fixes.sh`, `tmdbh-trakt-pages-fix.sh` and `tests/test_tmdb_helper.py`, with pieces of TMDb Helper in them | GPL 3.0, as the add-on |
| `fonts/ForestInter-*.ttf` (Inter with a narrower 1, renamed as the licence asks) | SIL OFL 1.1, text in `fonts/OFL.txt` |
| `browse-art/fa-solid.otf` | SIL OFL 1.1, text in `browse-art/OFL.txt` |
| `sounds/` (the sounds of the menus and their icon, made by code, no samples) | CC0 1.0: free for any use, <https://creativecommons.org/publicdomain/zero/1.0/> |
| Everything else (the scripts, the screensaver, the generated graphics, the rest of the tests) | MIT, below and in `LICENSE` |

The skin's licence and TMDb Helper's cannot be combined in one work, so no script has pieces of both. The installer copies each of them to the device as a
program of its own and starts them one after the other.

The patches the scripts write into the skin on a device are changes to Arctic Fuse 2, so a patched skin stays under
CC BY-NC-SA 4.0. Those they write into TMDb Helper stay under the GPL 3.0 in the same way.

## MIT licence

Copyright (c) 2026 carsoreo

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
