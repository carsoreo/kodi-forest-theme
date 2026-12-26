# Kodi Forest theme

[![tests](https://github.com/carsoreo/kodi-forest-theme/actions/workflows/tests.yml/badge.svg)](https://github.com/carsoreo/kodi-forest-theme/actions/workflows/tests.yml)

A dark, quiet look for Kodi on a [Batocera](https://batocera.org) TV box, applied as small patches on top of the skin **Arctic Fuse 2**. It needs no
account and brings no source of films: Home shows Kodi's own library.

![Home: the tabs, and a film of the library with its logo, facts, plot and picture](docs/images/home.jpg)

<sub>Kodi's own library, with the open films of [Blender Studio](https://studio.blender.org). Credits are in [NOTICE.md](NOTICE.md#the-films-in-the-pictures).</sub>

## Highlights

### Look and navigation

- **Forest night colours:** near-black surfaces and one green accent for focus, highlights and progress, or [a colour of your own](docs/installation.md#accent-colour)
- **A ready Home** for a new skin: the tabs Movies and TV Shows from Kodi's own library. A Home you have set up yourself stays as it is
- **Every Home tab visible at once,** up to five
- **A calm page for every film,** show, episode and person: who made it instead of codecs, and how far you are
- **Consistent text:** "S3 E1", "2h 22m" and three-line plots on Home
- **One pace for movement:** what opens takes 0.2 s, what closes 0.15 s, and nothing waits before it starts
- **Large text, less motion** and quiet menu sounds in six styles, if you want them (the sounds with a keyboard or remote, not with a gamepad)
- **Games button:** from Home to Batocera's games menu without a black screen in between
- **Photo screensaver** with your own pictures, a clock, today's and tomorrow's weather; darker at night

![A row of films, the one in focus with a green ring](docs/images/row.jpg)

![The page of a film: logo, facts, plot, rating, a row of buttons and who made it](docs/images/film.jpg)

![The accent colours on a button, a tile, the ratings, the bars and the screensaver's words](docs/images/accent-presets.png)

![The screensaver, with a drawn picture in place of a photo: its title, the time and the weather](docs/images/screensaver.jpg)

### Playback

- **"Stop playback?"** appears before a video stops, so one stray press doesn't end the film
- **A volume of its own** for Kodi, if you want one; the Batocera level returns when Kodi closes

![The Stop playback prompt over a playing film](docs/images/stop-playback.jpg)

![The player: where the film stands, when it ends and what can be pressed](docs/images/player.jpg)

### Reliability

- **Steady start** keeps add-ons which start together from freezing Kodi on Batocera 42
- **Settings guard:** a copy of Kodi's settings, put back when a crash has cut the file short
- **Crash recorder and weekly health check,** which only speak up when something is wrong
- **TMDb Helper fixes** for long Trakt lists and watched episodes

### Your way

- **[Settings](docs/settings.md)** for what is a matter of taste, in Kodi under **Settings, Forest**: colour, clock, units, the screensaver, volume, notices and more
- **[Fen Light in the same look](docs/fen-light.md),** if you have that add-on: its title page, next-episode card and dialogs. Off by default, and not from its authors

![Settings, Forest: every setting on one page](docs/images/settings.jpg)

All components are listed in the **[component reference](docs/components.md)**.

## How it works

The theme ships scripts, not a modified skin. The scripts that patch the skin all work the
same way and are safe to run again:

1. Look for the script's own version marker, and stop if the patch is already there.
2. Keep a copy of the original next to the patched file.
3. Leave the file unchanged if the skin's layout is not the one expected.

They run every time Kodi starts, so the theme returns by itself after a skin update.

No accounts, keys or addresses are stored in this repository. Scripts that need them read them from Kodi's own settings.

## Getting started

You need two things first; the [installation guide](docs/installation.md) has the steps for both:

- On the box: Kodi with Arctic Fuse 2 and TMDb Helper, [started once](docs/installation.md#kodi-and-the-skin-from-nothing)
- On a computer: git, Python 3 with Pillow, and a [key for SSH](docs/installation.md#requirements) that lets it into the box

Then, on the computer:

```sh
git clone https://github.com/carsoreo/kodi-forest-theme.git
cd kodi-forest-theme
python install.py tv --dry-run --host root@batocera.local    # shows what would change
python install.py tv --host root@batocera.local              # installs or updates
python install.py tv --check --host root@batocera.local      # health check
python install.py tv --remove --host root@batocera.local     # takes it all off again
```

With a host named `tv` in `~/.ssh/config` you can leave `--host` and the address out, as the other examples here do. `--accent blue` installs in another
colour, and `--settings` lists what else can be yours. What the installer replaces it keeps in a dated folder on the box: [removing the theme](docs/installation.md#removing-the-theme).

## Compatibility

What it was tried on, and how far:

| | TV box in daily use | Batocera 44 | Mobile device |
|---|---|---|---|
| Machine | Small PC with Intel graphics on a 4K TV, gamepad | Virtual machine | Steam Deck OLED |
| System | Batocera 42 | Batocera 44 | SteamOS 3, Kodi as Flatpak |
| Screen | 1920×1080, scaled to 4K by Kodi | 1920×1080 | 1280×800 |
| Kodi | 21.2 | 21.3 | 21.3 |
| Arctic Fuse 2 | 2.12.12 | 2.12.12 | 2.12.12 |
| TMDb Helper | 6.15 | 6.22, where [some of its repairs](docs/components.md#tmdb-helper) are left out | 6.15 |
| Fen Light | Another build of it | None, and 2.1.63 for the [look](docs/fen-light.md) | Another build of it |
| Tried | Everything for the TV | A new installation: install, start, Home, the page of a film, a game started and quit, remove and install again | Six tabs, the look |

Anything else is untried: other boxes and graphics cards, screens that are not 16:9 or 16:10, another handheld, Kodi 20 or 22. The TV scripts expect
Batocera's folders.

**A mobile device cannot be set up with this yet.** A few changes to the skin there were made by hand, and the scripts in `deck/` only work on top of
them ([details](docs/installation.md#mobile-device)).

## With Fen Light, and without

The theme is complete without that add-on. If it is installed, there is also a Browse tab with one tile for each of its sections, "3 new episodes" shortly after
Kodi starts, and the [look for its windows](docs/fen-light.md) as a setting. A few parts only wake up with a build of Fen Light that has the lists for them, such
as the extra [Home rows](docs/components.md#home-menus); the add-on as its authors publish it has none of those.

![With Fen Light: the Browse tab with its tiles. Anime and Music are tabs that somebody has added](docs/images/browse.jpg)

## Works well with

| Project | What it adds |
|---|---|
| [batocera-forest](https://github.com/carsoreo/batocera-forest) | The same look for Batocera's games menu, and one accent colour for both |
| [batocera-phone-remote](https://github.com/carsoreo/batocera-phone-remote) | A page on the phone that starts games and films by name |
| [tv-home-forest](https://github.com/carsoreo/tv-home-forest) | A home screen for Android TVs in the same look |

## Documentation

| Document | Contents |
|---|---|
| [User guide](USER-GUIDE.md) | Buttons, screens and everyday use |
| [Installation](docs/installation.md) | Setup, updates and [removal](docs/installation.md#removing-the-theme) |
| [Settings](docs/settings.md) | Everything you can choose, with its default |
| [Fen Light](docs/fen-light.md) | The look for that add-on: what it changes, and undo |
| [Component reference](docs/components.md) | What every script, add-on and generator does |
| [Troubleshooting](docs/troubleshooting.md) | Known problems and how to solve them |
| [Safeguards](docs/safeguards.md) | What protects the setup from crashes and updates |
| [Changelog](CHANGELOG.md) | What changed in each version |
| [Contributing](CONTRIBUTING.md) | Tests, conventions and pull requests |

## Credits and licence

Arctic Fuse 2 and TMDb Helper are by **jurialmunkey**. The scripts and graphics made here are under the [MIT licence](LICENSE); the
pieces that come from other projects keep their original licences, and those of the skin may not be used commercially.
[NOTICE.md](NOTICE.md) lists them all.

Not made by or affiliated with Kodi, Batocera, Valve, TMDB, Trakt or the authors of the skin and the add-ons.
