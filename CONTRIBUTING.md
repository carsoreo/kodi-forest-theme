# Contributing

## Project layout

| Path | Contents |
|---|---|
| `install.py`, `VERSION` | Installer and health check, and the theme's version |
| `*.sh`, other `*.py` | Scripts for the TV; `kodi-film-page.sh`, `kodi-text-motion.sh`, `tmdbh-*.sh` and `kodi_home_rows.py` for both devices |
| `health_weekly`, `crash_record` | Batocera services |
| `stop-prompt/`, `joystick.xml` | The "Stop playback?" window and the controller map that opens it |
| `night/` | Forest night colours and the accent colour |
| `deck/` | Scripts for the mobile device |
| `tools/` | What runs on the device beside Kodi: settings, health check, notices, guards, crash recorder. `on_device.py` is the installer's other half, `forest_remove.py` the part that takes the theme off; `kodi_walk.py` takes [pictures of the screens](#testing-on-a-device) |
| `browse-art/`, `info-graphics/`, `empty-art/`, `player-art/`, `fonts/` | Graphics, fonts and their generators |
| `fenlight/`, `fenlight-look.sh` | The [look for Fen Light](docs/fen-light.md) |
| `screensaver.forestbloom/` | Screensaver add-on |
| `script.forest.games/` | The TV's way from Kodi to the games menu |
| `script.forest.settings/` | The settings page in Kodi |
| `sounds/` | Six sound add-ons for Kodi's menus |
| `tests/` | Unit tests and fixtures |
| `docs/` | Documentation and screenshots |

## Test

You need Python 3.11 or later, `bash` and git. The tests use only the standard library, no Kodi and no device; [Pillow](https://python-pillow.org)
adds those that look at pictures.

```sh
python -m unittest discover -s tests                # everything
cd tests && python -m unittest test_home_rows       # one file
cd tests && python -m unittest test_install.Health  # one class
```

Everything takes about four minutes on Linux, and about 15 with the real skin beside it (below). On Windows, in Git Bash, a script starts far more slowly:
count on three to eight times as long, run only the file you need, and the whole suite in WSL. Most of the time goes into `test_tv_scripts.py`, `test_install.py`,
`test_clarity.py`, `test_accent.py`, `test_whole_install.py` and `test_remove.py`.

Skipped is not failed. A test says why it is skipped (`-v` shows it):

| Skipped | When | What it takes |
|---|---|---|
| Everything that runs a script | `bash` is not found | On Windows: Git for Windows |
| The lock between two scripts, a real crash read back, real processes | Windows | Linux, or WSL |
| Pictures | No Pillow | `python -m pip install pillow` |
| The freeze that Steady start prevents | No Python 3.12 beside yours | `python3.12` in the path; 3.13 and later do not have the fault |
| The real skin, TMDb Helper and Fen Light | `tests/upstream/` is empty | Copies from a device, see below |
| One line about notices | Always, on the cut-down skin | The real skin |

GitHub Actions runs them on Linux for every pull request, without Pillow and without the real skin.

| Tests | Cover |
|---|---|
| `test_tv_scripts.py` | Every patch against a stand-in Kodi folder: apply, run again, update, undo; that the skin's changed words are reported; the repository's own rules (line endings, syntax) |
| `test_tv_episode_format.py` | How numbers, dates and runtimes are written |
| `test_clarity.py`, `test_couch.py`, `test_decided.py` | What `kodi-polish.sh` does for the eye: contrast, lines, margins, an empty list, the badge on a poster, the search without suggestions |
| `test_tmdb_helper.py` | What is changed in TMDb Helper, run with stand-ins; that no script has pieces of it and of the skin |
| `test_film_page.py` | The page of a film, a show and a person: what is on it, where, and that nothing of the skin's is lost; the spotlight's buttons |
| `test_text_motion.py` | Large text and less motion: with neither the skin is what it was, there and back |
| `test_ui_theme.py` | Valid XML, animation timing, colour contrast, graphics that exist |
| `test_accent.py` | The accent colour: its contrast for any choice, the setting, the pictures, and there and back |
| `test_safe_scripts.py`, `test_whole_files.py` | Two scripts at once, cut-short files, no file written in place, a half-applied patch done again |
| `test_settings.py`, `test_settings_page.py` | The settings, with the cases every Forest project shares (`settings.json`, the same file in each), and their page in Kodi without Kodi |
| `test_remove.py` | `--remove`: install and off again on the stand-in of both devices, byte by byte; what somebody changed stays; an update of the skin, a lost original, a run that breaks off |
| `test_install.py`, `test_whole_install.py` | The installer's file list, the health check, and whole installs on a stand-in of both devices (`standin.py`). |
| `test_home_menu.py`, `test_home_rows.py`, `test_browse_menu.py`, `test_genre_folders.py` | The ready Home, its rows, the Browse tab, the genre menus: what you changed stays |
| `test_deck_*.py` | Six tabs, and drift between the TV and mobile device scripts |
| `test_steady_start.py`, `test_settings_guard.py`, `test_crash.py`, `test_notices.py` | Steady start, the settings guard, the crash recorder, the lines after a start and the weekly check |
| `test_stop_prompt.py`, `test_games_button.py`, `test_screensaver.py` | The stop prompt, the Games button and the screensaver |
| `test_fen_light.py` | The look for Fen Light: put in, again, another version, undone byte for byte; with a copy of the add-on also that nothing of its text is here |
| `test_walk.py` | The program that takes pictures on a device: what it refuses, and what it does when something goes wrong |

The fixtures in `tests/fixtures/` are cut-down files. To test against the real ones, copy a device's
`addons/skin.arctic.fuse.2` and `addons/plugin.video.themoviedb.helper` into `tests/upstream/tv/` or `tests/upstream/deck/`.
Git ignores that folder. Take them from a device that this version of the theme is on: one test compares what the scripts make of the
originals with what is there.

## Testing on a device

A test script drives a Kodi that someone uses. One has crashed Kodi and cost its settings
([the account](docs/safeguards.md#the-accident)). So:

1. **Before:** run `python install.py tv --check`. Go on only when the settings copy is there and nothing fails.
2. **Nothing playing:** stop when `Player.GetActivePlayers` is not empty. Mute for a test play, and put the sound back.
3. **One step at a time:** after every press or window change, wait until Kodi is idle. Leave an add-on folder with Back.
   Never open several add-on folders back to back with `ActivateWindow`: that is what was running when Kodi crashed.
4. **A time limit and a way out:** give every script a time limit, and a `finally` that puts the sound back.
5. **After every start of Kodi:** check that the skin is Arctic Fuse 2 (`Settings.GetSettingValue` of
   `lookandfeel.skin` over JSON-RPC) before the next step. If Kodi shows its stock look, close it at once and follow
   [Kodi opens in its stock look](docs/troubleshooting.md#kodi-opens-in-its-stock-look).
6. **After:** leave Kodi on Home with the sound as it was, remove test files and history rows, and say what was changed.
7. **A settings file changed by hand** (Kodi closed) is followed by one run of the
   [settings guard](docs/safeguards.md#settings-guard), or the next repair brings back the copy from before the change.
8. **Select only on what was checked:** right before the press, read the window, the control that has the focus and
   the kind of item. Select on an episode plays it.
9. **A window that did not come ends the run:** it may still come, and the next press would land in it (the first
   line of a Trakt menu adds to the watchlist). Close all dialogs, go Home and watch for it a little longer.
10. **Nobody at it:** start only when Kodi is on Home with no dialog open, and has had no press for two minutes or
    its screensaver is on. Close nothing that was open before the test. One test at a time on a device.

For pictures of the screens, use `python tools/kodi_walk.py tv`: it keeps rules 2 to 5 and 8 to 10 by itself and
changes no setting. One exception, on its way out only: when Kodi still looks busy after 8 s it presses Back anyway,
so that Kodi is not left inside a folder.
Its scene `back` is the stress test for [the crash on the way back to Home](docs/safeguards.md#back-from-a-list): it opens one list of Fen Light and leaves it,
up to `--rounds` times, and lets Kodi settle in between. It is the one exception to "never several folders": run it alone,
at a time when a crash of Kodi disturbs nobody, and with the crash recorder on.
Run it before and after a change to the look, the second time with `--against <the first run's folder>`: it lists
the screens that changed by half a percent of the picture or more, so a change that reaches a screen it was not meant
for shows up. A new test
script takes its pressing and waiting from `tools/walk_on_device.py` and does not write its own.

To record frames on the TV (a transition, a flicker), read what the graphics card sends to the screen, not what X
hands out:

    ffmpeg -f kmsgrab -framerate 60 -i - -vf "hwmap=derive_device=vaapi,scale_vaapi=w=1920:h=1080:format=nv12,hwdownload,format=nv12" ...

`-f x11grab` is wrong at rest: after a change that Kodi draws in one frame it can show the picture from before the
press, while the card's own picture is right. Kodi's
`TakeScreenshot` is right too, for a single picture. Without the `scale_vaapi` step the `kmsgrab` picture comes out
garbled.

## Writing a patch

A patch script must:

- do nothing when it has already run
- save the original next to the patched file
- leave the file unchanged if the expected text is missing
- take the lock (`lock`) before it looks at a file, and close it (`9<&-`) for a program that goes on after the script
- save an original only from a file that is valid (`parses`)
- check the result before writing it, and write nothing when it is not valid
- write every file whole: to `<name>.new`, then moved over the old one (`save()` in the Python parts, `whole` for a
  saved original in the shell parts). `tests/test_whole_files.py` fails on a write in place
- describe its purpose and how to undo it in its header

Also follow these rules:

- **List a mark that goes into several files** in `IN_EACH` in `tools/on_device.py`, so the health check asks for it in each.
- **Bump `MARK` whenever the output of a patch changes.** Otherwise devices with the old patch never receive the new one.
- **Keep the copies for the mobile device in step.** After changing `kodi-polish.sh`, `kodi-player-theme.sh` or `night/kodi-night.sh`,
  run `python tests/test_deck_drift.py --write`. The intended differences are listed at the top of that file.
- **The shell scripts have the same short functions** (`whole`, `parses`, `lock`, `save`, `keep`). That is on purpose: each of them stands alone, so one that is
  missing or older never stops another. The Python scripts share `tools/forest_settings.py`. Change all copies; a test fails when they differ.
- **What changes TMDb Helper goes into a `tmdbh-*.sh`,** never into a script with pieces of the skin: [their licences](NOTICE.md) do not go together in one file.
- **What a change puts on a device, `--remove` takes off again.** A new file of the installer is known by itself. A new kind of saved original goes into `SAVED` in `tools/forest_remove.py`, a file that a
  script adds to an add-on into `ADDED`, one that it writes in the theme folder into `MADE`; a setting of Kodi or the skin that is changed without a copy into `CHANGED` in `tools/on_device.py`. `test_remove.py` fails
  on what stays behind.
- **`tools/usercustomize.py` and `joystick.xml` are known by their content.** After a change add the new hash to `STARTERS` or `KEYMAPS` in `tools/on_device.py`, or devices
  take the installed one for the owner's own and leave it.
- **Avoid `\1` in Python code inside a heredoc.** It can arrive as a control byte. Use `\g<1>` in a raw string, or `&` in
  `sed`.
- **Use LF line endings.** `.gitattributes` enforces this.

The installer and the health check read the marks from the scripts. They find `MARK`, `CARD` and `TAG` lines, `! grep -qF "..."`
and `if "forest-..." not in`, so write a new mark in one of these forms. A new top-level `*.sh` is copied to the TV by itself;
add it to `PATCHES` in `install.py` if it patches files.

**Fen Light has no licence.** Nothing of its files may come into this repository, not in a test, a remark or a picture either. An edit names its place with
as few words as it takes. Leave out whatever has to do with finding, choosing or downloading streams. A pull request about that is closed.

## Options

Before a value goes into a script, ask whether a stranger with another TV, other services and another language needs it as it is. If it is
taste or home, it becomes a [setting](docs/settings.md):

- add it to `OWN` in `tools/forest_settings.py` with a default for strangers, and to `docs/settings.md`; a test compares the two
- if somebody on the sofa can use it, give it a line in `script.forest.settings/rows.py`, with the words the games menu and the phone's page have
- read it through that file, never from `forest.json` directly: a wrong value must give the default
- keep your own photos, places, names and addresses out of the code, the documents and the pictures

## Version and changelog

- Add every change a user can notice to **Unreleased** in [CHANGELOG.md](CHANGELOG.md), in the same pull request.
- For a release, move those lines under a new version with the date, put the same number in `VERSION`, and tag the commit.
- Raise the last number for fixes, the middle one for new features, and the first one when a device needs work by hand.

## Design rules

- Write accent colours in the theme's greens: `kodi-night.sh` turns them into the chosen colour. A green that is new goes into `ROLES` in
  `night/accent.py`; a picture with the accent in it into `PICTURES` there. `tests/accents.json` is the same file in batocera-forest.
- The accent needs a contrast of at least 3:1 against its background. `187542` measures 3.3:1 on the page and 3.1:1 on
  dialogs, and its text measures 5.1:1. The thin ring round the tile in focus is `2FA866`, at least 5:1 on every panel.
- Text that counts every second uses `font_main_time`, whose digits all have the same width. All other text uses
  ForestInter.

## Platform notes

**Kodi**

- A test never talks to a Kodi that is open on the same computer: `tests/apart.py` gives the scripts a port where nobody answers and the name of a program that is not there.
- `ReloadSkin()` can crash Kodi: on the TV during playback, and on the mobile device at any time. Restart Kodi instead.
- Episode numbers such as "3x01" come from three places: the skin's label rules, Fen Light's own text, and Kodi's episode
  sort, which adds them unless the add-on sets the label mask `%L`.
- Test the screensaver with `ActivateScreensaver`. `ActivateWindow(screensaver)` does not load it.

**Mobile device**

- SteamOS ends every process of an SSH session when the session closes. Start background helpers with
  `systemd-run --user`.
- Touch arrives as a mouse: a tap is a click, a long press opens the context menu, and lists do not follow a drag.

## Pull requests

- Work on a branch and open a pull request against `main`, with one change per pull request.
- Add or update a test when you change behaviour.
- Update the [component reference](docs/components.md) and the [user guide](USER-GUIDE.md) when you add or change a feature.
- Wait for the tests to pass before merging.
