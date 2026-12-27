# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The version is in `VERSION`.

## [1.9.5] - 2026-12-27

### Fixed

- Player: the lists of sound and subtitles open on the line that is on. They opened on the last one.

## [1.9.4] - 2026-12-27

### Fixed

- A plot that is longer than its place fades out at the end of its last line. A "…" stood at the right edge instead, away from the last word. On Home, the list pages, the title page and in Fen Light's
  look.
- Music tab: the big picture shows the whole cover, as a square. It showed the middle strip of it, wide as a film's, often without the heads.
- Browse: the tiles are plain, like the Music tab's. They had a light behind each drawing and a shade across.

### Changed

- **Screensaver:** the name or the month of the photo is small and faint now, far down in the corner.

## [1.9.3] - 2026-12-26

### Fixed

- The panel that Up opens on the page of a film does not begin with two empty lines, where nothing but the file's format is known.
- Up on a tab of Home without a genre menu does nothing. It opened a menu that held only "Back". The skin builds its menus anew once for that, at the first start after the update.
- The player's screen for music keeps the cover and the song's name. Where Kodi has no visualisation chosen, as on a new Kodi, it went black after some seconds, on an album from the box's own
  library too. So that nothing burns in, both move a little every minute or two, and are darker after five minutes without a press. With a visualisation they go, as before.
- The tile at the end of a long row on Home, **More...**, has an arrow in place of Kodi's logo.

## [1.9.2] - 2026-12-26

### Changed

- On the player's screen for music B goes back to the menus and the music plays on, as Y does, and X opens the player's buttons. In Kodi's own controller map B stopped the music, and only a
  click of the right stick led to repeat, shuffle and the queue.

### Fixed

- The screensaver is switched on when it is installed. It was off on a Kodi that had not had it before, and whoever selected it got an error box after a few minutes instead.
- On a new Kodi the panels, dialogs and notices were purple wherever no film was in focus: the skin's setup chooses a purple picture for behind them. Now that ground is a plain dark one. The
  skin's own background colours (Purple, Green and so on) have no effect any more, also for the whole screen where its blur is off; a picture of your own that you chose there stays.
- OK on the tabs of [the ready Home](docs/installation.md#a-ready-home) opens all films and all shows. It opened the first row, "In progress", which is empty until you have begun something. A Home that is
  there already stays as it is; `home_menu` off, install, on, install brings the new one.
- The panel that Up opens on the page of a film says the format of its file, as the documents did all along.
- `--remove` takes `.local`, `scripts` and `services` along when nothing is left in them.

### Documentation

- [One line to Kodi](docs/safeguards.md#one-line-to-kodi): why Kodi 21 can crash when another program connects to it or hangs up, and what a program that asks it something does about that.
- Menu sounds come with a keyboard, a remote or a phone, but not with a gamepad: Kodi 21.3 plays none for it, its own neither.

## [1.9.1] - 2026-12-26

### Changed

- The page of a film, show, season, episode or person that is not Fen Light's (Kodi's own library, other add-ons) has the calm look of Fen Light's page: the same order, sizes and distances, dim labels,
  names instead of codecs, up to five lines of plot, how far you have watched, and buttons whose names are not cut. Codecs, tagline, awards and budget are in the panel that Up opens. Where TMDb has no cast,
  Kodi's own is shown.
- The small plates in a line of facts (4K, 5.1) are dim instead of white, and the spotlight's buttons on Home start where the text over them starts. A plot that is cut there ends in an ellipsis.

### Fixed

- Kodi 21 on Batocera 44 could crash as a list opened or Home came back, and on the info screen of music. The skin started two scripts there in one instant, or five, and
  Kodi 21 with Python 3.13 or later can crash when one ends while another loads. Now it is one. The start of Kodi and the page of a film still have several; that takes Kodi 22.
  [What was found](docs/safeguards.md#two-scripts-at-once).
- Home's spotlight has no **View** and **More Information** while it has no film. They led to a picture of the skin's and to the system information. With a weather add-on or a picture folder of the hub's own they stay.
- The Options panel, as it comes with three tiles, says no lone "°F" or "°C" where Kodi has no weather add-on; **Settings** has the row to itself.
- "Stop playback?" fades in. It was dark in one picture, as Kodi plays only the first of two animations a window has for its opening.
- `--remove` leaves no empty folder behind.

## [1.9.0]

The first public version.
