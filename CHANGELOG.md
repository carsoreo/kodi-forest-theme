# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The version is in `VERSION`.

## [Unreleased]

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
