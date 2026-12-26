# Component reference

- [Installer](#installer)
- [Colours](#colours)
- [Settings](#settings)
- [Skin and look](#skin-and-look)
- [Player](#player)
- [TMDb Helper](#tmdb-helper)
- [TV extras](#tv-extras)
- [Sounds](#sounds)
- [Mobile device](#mobile-device)
- [Home menus](#home-menus)
- [Screensaver](#screensaver)
- [Graphics and fonts](#graphics-and-fonts)

## Installer

| File | Purpose |
|---|---|
| `install.py` | On the computer: [the commands](installation.md#the-installer), which files go where and what runs in which order |
| `tools/on_device.py` | Its half on the device: looks, installs, answers the health check |
| `tools/forest_remove.py` | [Takes the theme off](installation.md#removing-the-theme). It works out all changes on copies first; `--dry-run` ends there. It does not leave the work to the theme's scripts on the device, which can be older or half gone |

## Colours

The current look is **Forest night**. The scripts first build an older, all-green look called **Forest bloom**, which
Forest night then recolours.

| Use | Colour |
|---|---|
| Page | `0F1110` |
| Dialogs | `171918` |
| Panels | `232625` |
| Accent: focus, highlights, progress | `187542` |
| Ring round the tile in focus | `2FA866` |
| Text | `F3F1EA` |
| Words in the accent: the screensaver, a show's status | `5FD39A` |

The three greens can be [another colour](installation.md#accent-colour). `night/accent.py` names every accent colour in one
place and makes them all from the one you choose. `night/kodi-night.sh` works everything out in green and puts the colour in last:
in the skin's files and settings, and in the pictures, which are painted once and kept in `accent-art/`. `accent-used.json` says which
colour is in; the stop prompt, the Games button's cover and the screensaver read theirs from it. Text on the accent keeps 4.5:1
and the accent 3:1 on the page and on dialogs, whatever is chosen. Fen Light's own windows keep their colours unless the [look for them](fen-light.md) is on.

## Settings

`tools/forest_settings.py` knows every [setting](settings.md): its default, what makes sense, and where the file is. The scripts, the add-ons and
the services read theirs through it. It also puts clock, temperature and sounds into Kodi's own settings, and text size and motion into the skin's. `others` does the same for
Kodi's American spelling and TMDb Helper's notice at the start, and keeps what stood there in `others-was.json`.

| File | Purpose |
|---|---|
| `script.forest.settings/` | The page in Kodi. `rows.py` has its lines and words, `default.py` the window, `tools/make_settings_page.py` makes the window's file |
| `tools/forest_start.py` | What the page leaves for Kodi's next start: the menus' scripts, and all that has to be in Kodi's files. On the TV at every start; on the mobile device the page runs it beside Kodi |
| `tools/forest_restart.py` | Opens Kodi again after the page has closed it |

**Where the page is, and why.** The first tile of Kodi's Settings: where one looks for a setting, two presses from Home. It is an add-on with a window
file of its own, so an update of the skin cannot break it. The one line that leads there is put back at every start of Kodi; until then the page is under
Add-ons, Program add-ons, Forest.

**The restart.** Kodi can start itself anew where the program `kodi` started it (a computer, a mobile device). Batocera starts it another way: there the page
closes Kodi and `forest_restart.py` opens it from the games menu, through the hidden entry that batocera-phone-remote (a page on the phone for the box) brings. Where neither is there
the button says "Close Kodi".

## Skin and look

| File | Purpose |
|---|---|
| `forest-bloom-kodi.sh`, `Forest bloom.xml` | Colour file, solid background and the artwork card on Home |
| `kodi-tabs-five.sh` | TV: shows five Home tabs at once and gives long row names room |
| `kodi-tabs-games.sh` | TV: a gamepad button beside the Home tabs that closes Kodi and goes to the games menu, see [Games button](#games-button) |
| `kodi-polish.sh` | Icons in Fen Light's menus, the tile of an empty row or list, [letting go of an add-on's Python](safeguards.md#back-from-a-list) when a list closes, [one script where the skin starts several](safeguards.md#two-scripts-at-once), the three-line plot, the Top 10 numbers, and how numbers, dates and runtimes are written |
| `kodi-film-page.sh` | The page of a film, a show, a season, an episode and a person, see [Title page](#title-page) |
| `kodi-text-motion.sh` | "Forest" in Kodi's Settings, large text and less motion, see [Text size and motion](#text-size-and-motion) |
| `night/kodi-night.sh` | Applies, refreshes or reverts Forest night: colours, highlight settings, graphics and the start-up screen |
| `night/accent.py` | The accent colour: the setting, the presets and the colours made from it |
| `night/zz-kodi-night.sh` | TV: refreshes Forest night after the other scripts have run |

`kodi-polish.sh` writes episodes as "S3 E1 · Title", runtimes as "2h 22m" and, where dates have the month first, the options panel's date as "November
30, 2026".

### Title page

What opens for a title when Fen Light has no part in it: a film, show, season or episode of Kodi's own library, a title of another add-on, and a person. It has the order, sizes and distances of
[Fen Light's page in this look](fen-light.md): logo, one line of facts, up to five lines of plot, the rating and how far you are, a row of icons, who made it. Below it come the cast and the skin's other rows.

- The buttons are the skin's, with the same switches (Skin settings) and the same actions.
- **Up** opens the panel with the whole plot. What says little on the page is there: tagline, awards, codecs, budget.
- The cast comes from TMDb. Where TMDb has none, Kodi's own cast from the library stands there.
- Other layouts of the page that the skin offers (Flip, Flix) stay as they are, and so do music videos.

The same script dims the small plates in a line of facts (4K, 5.1) and lines the spotlight's buttons on Home up with the text over them. `kodi-polish.sh` takes these buttons away while the spotlight has no film and nothing else to open (the weather, or a picture folder of the hub's own), and the weather tile from beside **Settings** in the Options panel while Kodi has no weather add-on.

### Text size and motion

Both are switches of the skin that its files ask at Kodi's start, `Forest.Large` and `Forest.Less`; with neither on, every file resolves to what it was.

- **Large** loads a second copy of the skin's fonts, made from the skin's own by `kodi-text-motion.sh`: a fifth larger, the largest a tenth. The space between the lines of
  a plot shrinks as the letters grow, so a box holds as many lines as before and none is cut in half. Row names, notices, titles and what stands under a tile get more room.
- **Less** is one word in the skin's `addon.xml`: `effectslowdown="0.00001"`. Kodi multiplies the length of every animation with it, those of add-ons' windows too, so nothing
  slides, zooms or turns anywhere. Lists that scroll and pictures that cross-fade are not animations to Kodi; those are switched in the skin's files. The loading ring stands still.

Forest night turns off two skin settings: coloured rating icons, and dates after a show's status. Reverting turns them
back on if they were on before.

## Player

| File | Purpose |
|---|---|
| `kodi-player-theme.sh`, `player-art/` | Progress bar in the theme's colour, a solid strip behind the controls, a dark ground under the words of the info panel and the bookmarks (`info-graphics/make_player_art.py`) |
| `confirm_stop.py`, `stop-prompt/` | The "Stop playback?" prompt |
| `joystick.xml` | Controller map that opens the prompt from the B button. On the player's screen for music B goes back and the music plays on, and X opens the player's buttons; in Kodi's own map B stops the music there and only a click of the right stick opens them |

The prompt offers **Continue Watching** (focused by default) and **Stop**.

## TMDb Helper

`tmdbh-trakt-pages-fix.sh` corrects TMDb Helper 6.15.x after a change in Trakt's API. It reads every page of a Trakt list
instead of the first 100 items, and rebuilds the watched episodes of shows.

`tmdbh-small-fixes.sh` gives its genre folders the theme's colours, paints title logos that are too dark to see, brings a title's picture together with its
words, prevents a crash at start-up and creates the log folders it misses. Both scripts are under the GPL 3.0, as TMDb Helper is, and hold nothing of the skin.

TMDb Helper 6.22 has other code there. What does not fit is left out, the installer says what, and the rest of the theme goes in.

## TV extras

| File | Purpose |
|---|---|
| `tools/usercustomize.py` | [Steady start](safeguards.md#steady-start): keeps add-ons that start together from freezing Kodi |
| `crash_record`, `tools/kodi_crash.py` | Service: the [crash recorder](safeguards.md#crash-recorder), keeps what Kodi was doing when it crashed |
| `aa-kodi-settings-guard.sh`, `tools/kodi_settings_guard.py` | [Settings guard](safeguards.md#settings-guard): keeps a copy of Kodi's settings files and puts one back when a crash has broken the file |
| `tools/kodi_walk.py`, `tools/walk_on_device.py` | Pictures of the main screens on a device, for before and after a change |
| `kodi-volume.sh` | With the setting `volume`: sets the system volume to that level while Kodi runs and restores it afterwards |
| `kodi-notices.sh`, `tools/kodi_notices.py` | The short lines after a start of Kodi: "3 new episodes", and the weekly health check's line |
| `health_weekly`, `tools/health_weekly.py` | Service: the [health check](troubleshooting.md#health-check) once a week on the box itself, silent unless something is wrong |

**Lines after a start.** About 45 seconds after Kodi answers, `tools/kodi_notices.py` shows up to two notices. It runs
outside Kodi, is no add-on, and asks nothing of Trakt or TMDb. A start with a video playing is passed over.

| Notice | When |
|---|---|
| **Up Next**: 3 new episodes | Episodes that aired since the last count (a week back at most), not watched, of a show with a watched episode in that season or the one before it, and not dropped. Counted from Fen Light's databases on the box: the watched list, each show's last and next episode as the Home rows last stored them, and every episode of a season whose page Fen Light has stored (a season released in one day then counts in full; with the show's page alone, at most two episodes of it). Nothing new, or no such files: no notice. |
| **Health check**: 2 problems | The weekly check found something. Shown once; the lines are in `/userdata/system/logs/kodi-notices/health.log`. |

To see a notice with a number of your own, on the TV box with Kodi open:

```sh
python3 /userdata/system/kodi-theme/kodi_notices.py --episodes 3
python3 /userdata/system/kodi-theme/kodi_notices.py --problems 2
```

**Weekly health check.** The service `health_weekly` starts `tools/health_weekly.py` every hour. That does nothing until
a week has passed since its last check, and nothing while a video plays or in Kodi's first two minutes. The check is the one of
`python install.py tv --check`, held against `health.json`, which the installer leaves in the theme folder. It only
reads and gives up after three minutes. "Kodi: not running" and the errors in Kodi's log do not count as problems, and
with Forest night switched off its patch is not missed. An install takes back what the last check left to say.
`/userdata/system/services/health_weekly once` checks now and prints every line.
A crash is told once, not every week again. Other parts of the box can have a word in it: every executable file in `/userdata/system/health.d` is run, and
each line it prints counts as a problem, with the file's name before it.

## Sounds

`sounds/` holds six Kodi add-ons with quiet sounds for the menus, 0.8 MB together, made by code without samples and free for any use (CC0). All are installed and none
is on until `sounds` names one.

## Mobile device

Tried on one device ([which](../README.md#compatibility)); the folder and the install command are called `deck`. It [cannot be set up from a clean skin](installation.md#before-you-start).

| File | Purpose |
|---|---|
| `deck/kodi-deck-skin/deck-kodi-tabs-six.sh` | Shows six Home tabs at once |
| `deck/kodi-deck-skin/` (other scripts) | The polish, player and night scripts for the mobile device |
| `deck/kodi-deck-skin/Includes_*.xml` | Reference copies of skin files with [manual edits](installation.md#before-you-start) |

## Home menus

| File | Purpose |
|---|---|
| `kodi_home_rows.py` | Adds Home rows for the lists below, where the installed Fen Light has them, and, with `tidy_home`, removes an empty Music tab |
| `browse-art/browse_menu.py` | Writes the Browse tab |
| `genre_folders.py` | TV: gives genres with few Trakt titles three TMDb lists instead |

The rows added are Surprise Me, Because You Watched, Finish the Series, Top 10 This Week, Released on This Day, Highest Rated and Under 90
Minutes for movies, My Shows This Week, New Seasons, Because You Watched, Top 10 This Week, Binge-Worthy and Highest Rated
for TV shows, and New Seasons for anime. Fen Light 2.1.63 has none of these lists, so without another build of it no row is added.

Such a build gives the titles of Top 10 This Week the property `fenlight.rank`. `kodi-polish.sh` patches the skin's
posters to show that number and, from `fenlight.series`, how much of a film series you have watched, and the heading of Because You Watched to name the title.
The search window lists the last eight searches beside its keys, where the installed Fen Light keeps them.
A show that was started and not finished has a bar (`2FA866` on `2A2D2B`) at the foot of its poster, from the item
property `WatchedProgress` that Fen Light and TMDb Helper set.

## Screensaver

`screensaver.forestbloom/` is a Kodi add-on that shows your photos with the time, today's and tomorrow's weather and, if you like, a line
of your own. [Settings](settings.md#screensaver-tv) has what can be chosen; without a folder of photos the time stands on a plain ground. The text moves slightly every five minutes to prevent burn-in.

- A photo stays for 30 seconds (`photo_seconds`). It settles into its place while it fades in, and then stands still: Kodi draws pictures at whole
  pixels, so a slow zoom would tick
- The caption comes from the file name: `Prints_02 - Old Harbour.jpg` gives "Old Harbour", `5-4-2026_IMG_1.jpg` gives "May 2026", or "April 2026" where dates have the day first
- From 23:00 to 7:00 the photos are darker (`night_hours`)

## Games button

The gamepad button on the TV's Home closes Kodi, with Batocera's games menu behind it. That takes about nine seconds: Home
stands still for three, then the screen is black. `script.forest.games/` is a Kodi add-on that covers them.

| File | Purpose |
|---|---|
| `default.py` | Starts the cover, then closes Kodi. Kodi closes even if the cover cannot start |
| `cover.py` | A window outside Kodi, above all others. It fades in, shows how far along it is, and slides up once the games menu has its window. It goes by itself after 30 seconds at the latest |

The box draws windows without a compositor, so the cover cannot be see-through: it fades over a picture of the screen.

## Graphics and fonts

| Folder | Contents |
|---|---|
| `browse-art/` | Browse tiles, made by `make_art.py` |
| `info-graphics/` | Rating rings, progress bars, the age-rating badge, the Top 10 numbers and what else is on the posters, the arrow at the end of a row, made by `make_info_graphics.py` |
| `empty-art/` | Empty-row tiles |
| `night/recolor_art.py` | Recolours these graphics for Forest night |
| `fonts/` | ForestInter: the skin's Inter font with a narrower digit 1, made by `make_fonts.py` |

ForestInter removes the gaps in text such as "S1 E1" and "2011". `kodi-polish.sh` installs it into the skin; without the
font files, the skin keeps its own font.
