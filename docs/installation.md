# Installation

- [Requirements](#requirements)
- [Kodi and the skin from nothing](#kodi-and-the-skin-from-nothing)
- [The installer](#the-installer)
- [TV (Batocera)](#tv-batocera)
- [Mobile device](#mobile-device)
- [Accent colour](#accent-colour)
- [Updating](#updating)
- [Installing by hand](#installing-by-hand)
- [Removing the theme](#removing-the-theme)
- [Undoing one change](#undoing-one-change)
- [Folder paths](#folder-paths)

## Requirements

- Kodi 21 with **Arctic Fuse 2** and **TMDb Helper** installed and set up, and started at least once: [how](#kodi-and-the-skin-from-nothing)
- No account and no other add-on is needed. With the add-on Fen Light there are also the Browse tab, the count of new episodes and, if you want it, the [look for its windows](fen-light.md)
- Python 3 with [Pillow](https://python-pillow.org) on a computer: `python -m pip install pillow`
- SSH access with a key: under the names `tv` (user `root`) and `deck` (your user) in the computer's `~/.ssh/config`, or with the address in
  the command, `--host root@192.168.1.20`. The names say which kind of device it is, not what yours is called.
  On Batocera a key goes in like this, with the box's password (`linux`, unless you changed it), where `ssh-copy-id` exists:
  `ssh-copy-id root@batocera.local`. Elsewhere, add your `.pub` file's line to `/userdata/system/.ssh/authorized_keys` on the box

Turn off automatic add-on updates in Kodi. A patch can then only disappear after an update you made yourself.

## Kodi and the skin from nothing

On Batocera: START in the games menu, **Kodi Media Center**. In Kodi:

1. Settings > System > Add-ons: **Unknown sources** on, and **Update official add-ons from** set to **Any repositories**. Without the second one
   the skin does not install: *The dependency on plugin.video.themoviedb.helper version 6.12.1 could not be satisfied.* Kodi's own repository has an older TMDb Helper.
   Set **Updates** there to **Notify, but don't install updates**: otherwise an update can take the theme's patches away while nobody looks, and the health check says FAIL.
2. Settings > File manager > Add source: `https://jurialmunkey.github.io/repository.jurialmunkey/`. That is the skin's author, not this project.
3. Settings > Add-ons > Install from zip file: `repository.jurialmunkey` from there. Then Install from repository > **jurialmunkey Alpha Repository** >
   Look and feel > Skin > **Arctic Fuse 2**. TMDb Helper comes with it.
4. Say yes to the new skin within ten seconds, or Kodi goes back to the old one. The skin's setup wizard then asks for colours, dialogs and a layout. The first two do not matter,
   the theme brings its own. As layout take **Advanced**.
5. Close Kodi. The installer gives a new skin [a ready Home](#a-ready-home) with tabs.

## The installer

Run it on the computer, in the folder of this repository. `deck` instead of `tv` is for a mobile device, which [cannot be set up yet](#mobile-device).

| Command | What it does |
|---|---|
| `python install.py tv --dry-run` | Shows what would be copied and run. Changes nothing. |
| `python install.py tv` | Installs or updates the theme |
| `python install.py tv --check` | [Health check](troubleshooting.md#health-check). Changes nothing. |
| `python install.py tv --accent blue` | Installs or updates with another [accent colour](#accent-colour) |
| `python install.py tv --settings` | Lists the [settings](settings.md) |
| `python install.py tv --set clock 24` | Changes one of them |
| `python install.py tv --remove` | [Takes the theme off again](#removing-the-theme). With `--dry-run` behind it, it changes nothing and shows what it would do |

The installer:

1. makes the Forest night graphics on the computer and compares every file with the device
2. stops if something is playing in Kodi, and otherwise closes Kodi
3. saves the files it replaces, the Home menus and the skin's settings in a dated folder on the device:
   `/userdata/system/kodi-backups/` or `~/.local/share/kodi-forest/backups/`
4. copies the files that differ
5. puts back a settings file that is broken, and copies the whole ones ([settings guard](safeguards.md#settings-guard))
6. switches the theme on in the skin, runs the scripts in the right order, and stops at the first one that fails
7. switches off [auto-update for the patched add-ons](safeguards.md#auto-update-of-the-patched-add-ons)

Then start Kodi again. Running the installer again is safe: Home rows and Browse tiles you deleted or moved stay that way. It does not change accounts or add-on settings; it copies the settings files, and the copies stay on the device.

## TV (Batocera)

### 1. Install

```sh
python install.py tv --dry-run
python install.py tv
```

### 2. Start Kodi

Open Kodi from the games menu. Batocera runs the theme's scripts whenever Kodi starts, so
the theme stays in place.

### 3. Read the notes

The installer leaves out a part that your TV box is not ready for, and says so. [Optional parts](#4-optional-parts) lists
what each one needs. Run the installer again afterwards.

### 4. Optional parts

<a id="a-ready-home"></a>
**A ready Home.** Where nobody has set up a Home in the skin, the installer puts one in: the tabs Movies and TV Shows with rows of Kodi's own library (in progress, new,
top rated, random), in Kodi's language and without any account. With Fen Light on the box, some of its rows and the Browse tab too. Change it in the skin like any other: what
you change or delete stays so. `python install.py tv --set home_menu off` and an install take it out: the skin has its own Home again, and your changes are kept in a folder beside the
menu, whose name the installer prints. Put Fen Light in later? Switch `home_menu` off, install, switch it on, install. A Home of your own is never replaced: a hub chosen as Home, a side menu or spotlight that you have changed, the layout **Detailed**, or the skin's own logins.

**Home menus.** The Browse tab needs Fen Light and a Home tab named "Browse": add it in the skin. Tabs with other names than Movies, TV Shows, Anime and
Browse go into the setting [`tabs`](settings.md#look-and-home). The genre menus are found by themselves once the Movies or TV Shows tab
has one. If the menus do not change, [rebuild them yourself](#rebuilding-the-home-menus).

**Services.** `health_weekly` and `crash_record` are switched on by the installer.

A changed service file takes effect after a restart of the TV box.

**Screensaver.** Name your folder of photos, `python install.py tv --set photos /userdata/my-photos` (16:9 fits; others are cropped), and enable and
select the screensaver in Kodi's settings. The [other choices](settings.md#screensaver-tv) are settings too. The weather needs a Kodi
weather add-on, whose place it names. Something else on the box can write it instead, to `/userdata/screensaver/weather.txt`: today on the first line, its
parts with ` · ` between them, and tomorrow on the second. That file counts while it is less than three hours old.

**Kodi settings.** These are optional and set by hand:

| Setting | Value | Effect |
|---|---|---|
| Language | Yours | The menus, and whether dates have the month or the day first |
| Add-on `service.xbmc.versioncheck` | Off | One service fewer at start-up |
| TMDb Helper's age-rating prefix | Empty | "PG-13" instead of "Rated PG-13" |

## Mobile device

**A mobile device cannot be set up with this yet.** The scripts in `deck/` work only on top of changes that were made by hand; on a clean skin the installer stops at the first of them. They
are here for whoever wants to finish that. The scripts and the install command are called `deck`.

### Before you start

Some touch, position and label changes in that device's skin were made by hand and have no script. Reference copies are
in `deck/kodi-deck-skin/Includes_*.xml`. They are for Arctic Fuse 2 version 2.12.12 only, from before the six-tab patch;
do not copy them onto another version.

Do not run `forest-bloom-kodi.sh`, `kodi-polish.sh`, `kodi-player-theme.sh`, `kodi-tabs-five.sh` or
`kodi-tabs-games.sh` on the mobile device. They contain sizes for a 1080p screen, or belong to the TV's games menu. The installer uses the mobile device's own copies.

### Install

Wake the mobile device, then:

```sh
python install.py deck --dry-run
python install.py deck
```

The home folder and a memory card are found by themselves, whatever they are called.

## Accent colour

```sh
python install.py tv --accent blue
```

![The eight presets on a button, a tile in focus, the ratings, the bars and the screensaver's words](images/accent-presets.png)

Presets: `forest` (the green), `teal`, `blue`, `violet`, `rose`, `red`, `amber`, `slate`. Or any colour, as `"#2A5FB0"`; one that is too
light or too dark for text on it is moved to the nearest that works. The choice stays over later installs. `--accent forest` brings the green back.

Fen Light's own windows keep the colours of that add-on, unless you switch the [look for them](fen-light.md) on.

It is the [setting](settings.md) `accent`. On a TV box it is shared: [batocera-forest](https://github.com/carsoreo/batocera-forest) colours the games menu
with it too. `--set accent blue` changes it without an install; Kodi takes it at its next start. On the TV
`python3 /userdata/system/kodi-theme/accent.py show` prints what is set, and `accent.py blue` sets it without the computer.

## Updating

| Change | TV | Mobile device |
|---|---|---|
| This repository | Run the installer | Run the installer |
| TMDb Helper | Start Kodi again | Run the installer |
| Arctic Fuse 2 | Start Kodi again | Avoid it: an update removes the manual edits, which must then be redone by hand |

On the TV, always open Kodi from the games menu. A remote start does not come up correctly.

## Installing by hand

Only needed when the installer cannot be used. `files()` and `steps()` in [install.py](../install.py) are the exact lists.
Close Kodi before you run any script: Kodi overwrites its settings files when it closes.

**Theme folder.** `/userdata/system/kodi-theme/` on the TV, `~/.var/app/tv.kodi.Kodi/data/kodi-theme/` on the mobile device:

| From this repository | To the theme folder |
|---|---|
| `Forest bloom.xml`, `art-card-mask.png`, `shade.png`, `confirm_stop.py`, `night/accent.py`, `tools/forest_settings.py`, `tools/forest_start.py`, `tools/forest_restart.py`, `joystick.xml` (with the path in it changed on the Deck) | top level |
| Deck only: `deck/kodi-deck-skin/kodi-night.sh`, `deck/kodi-deck-skin/deck-kodi-polish.sh`, `kodi-text-motion.sh`, `tmdbh-small-fixes.sh`, `kodi_home_rows.py`, `browse-art/browse_menu.py`: the settings page runs them from here | top level |
| TV only: `night/kodi-night.sh`, `home_menu.py`, `genre_folders.py`, `kodi_home_rows.py`, `browse-art/browse_menu.py`, `tools/kodi_notices.py`, `tools/health_weekly.py`, `tools/health_check.py`, `tools/on_device.py`, `tools/kodi_crash.py` | top level |
| `stop-prompt/`, `fonts/` | same name |
| `browse-art/out/`, `empty-art/`, `info-graphics/out/`, `player-art/` | `browse/`, `empty/`, `info/`, `player/` |
| The output of `python night/recolor_art.py <theme folder> <output folder>`, run on the computer on a copy of the theme folder | `night-art/` |

If Forest night is already on, put the four graphics folders in `pre-night-art/` instead.

**Other files**

| From this repository | To |
|---|---|
| TV: top-level `*.sh` and `night/zz-kodi-night.sh`; `fenlight-look.sh` only with the [look for Fen Light](fen-light.md) | `/userdata/system/scripts/`, executable |
| TV: `health_weekly`, `crash_record` | `/userdata/system/services/`, executable; then `batocera-services enable` and `start`. The weekly check also needs `health.json`, which only the installer writes. |
| TV: `tools/usercustomize.py` | `/userdata/system/.local/lib/python3.12/site-packages/` |
| TV: `screensaver.forestbloom/` | Kodi's `addons/` |
| TV: `script.forest.games/` | Kodi's `addons/`. Then start Kodi and enable **Forest Games** under Add-ons, My add-ons, Program add-ons; the installer does that itself. |
| `script.forest.settings/` and the folders in `sounds/` | Kodi's `addons/`. Then start Kodi and enable **Forest** and the six **Forest Sounds** under Add-ons, My add-ons; the installer does that itself. |
| Deck: `deck/kodi-deck-skin/*.sh`, `tmdbh-small-fixes.sh`, `tmdbh-trakt-pages-fix.sh`, `kodi-film-page.sh`, `kodi-text-motion.sh`, `kodi_home_rows.py`, `browse-art/browse_menu.py` | `~/.local/share/kodi-forest/` |
| `joystick.xml` (as `forest-joystick.xml` when you have one of your own; yours then wins), on the Deck with the path in it changed to the Deck's theme folder | Kodi's `userdata/keymaps/` |

**Skin switch.** With Kodi closed, set `ForestBloom` to `true` in `userdata/addon_data/skin.arctic.fuse.2/settings.xml`.

**Scripts on the TV,** in the installer's order. The last four are optional and change the Home menus, so back up
`userdata/addon_data/script.skinvariables/nodes/` first. Use `refresh` instead of `apply` if Forest night was applied before.

```sh
cd /userdata/system/scripts
for s in forest-bloom-kodi kodi-film-page kodi-player-theme kodi-polish kodi-tabs-five kodi-tabs-games kodi-text-motion tmdbh-small-fixes tmdbh-trakt-pages-fix; do bash $s.sh manual; done
cd /userdata/system/kodi-theme
python3 forest_start.py /userdata/system/.kodi /userdata/system/kodi-theme
bash kodi-night.sh /userdata/system/.kodi /userdata/system/kodi-theme apply
python3 genre_folders.py
python3 home_menu.py
python3 browse_menu.py
python3 kodi_home_rows.py
```

**Scripts on the mobile device**

```sh
cd ~/.local/share/kodi-forest
export KODI_DIR=~/.var/app/tv.kodi.Kodi/data
export KODI_THEME=$KODI_DIR/kodi-theme
for s in deck-kodi-tabs-six deck-kodi-player-theme deck-kodi-polish kodi-film-page kodi-text-motion tmdbh-small-fixes tmdbh-trakt-pages-fix; do bash $s.sh manual; done
python3 $KODI_THEME/forest_start.py $KODI_DIR $KODI_THEME
bash kodi-night.sh $KODI_DIR $KODI_THEME refresh
python3 browse_menu.py
python3 kodi_home_rows.py
```

## Removing the theme

```sh
python install.py tv --remove --dry-run    # shows what would be done
python install.py tv --remove              # "deck" for the mobile device
```

It refuses while something plays, and otherwise closes Kodi. Before it changes anything it copies every file it will change or delete, but for Kodi's own cache of pictures, into a dated folder,
`removed-<date>`, beside the backups of the installs, and says where. Then:

| | What happens |
|---|---|
| Files of Arctic Fuse 2, TMDb Helper and Fen Light | The original that was saved beside each one goes back, byte for byte. A file that an update has replaced since is the add-on's own already and stays |
| Settings of Kodi, the skin and TMDb Helper | Each goes back to what it was, if it still has the theme's value. One you changed since stays. Where an installation from before 1.9.0 kept no note of what was there, it gets Kodi's or the skin's usual value |
| Home | The theme's rows, tiles and genre folders go. Rows and tiles that you renamed, changed or added stay. [The ready Home](#a-ready-home) goes too and the skin has its own again, unless you changed it: then it stays, as it is yours |
| Add-ons, scripts, services, Steady start, sounds, fonts, controller map | Removed. In a controller map of your own the button that asked before stopping stops the video at once, as in Kodi |
| Auto-update of the patched add-ons | On again where the installer switched it off. An installation from before 1.9.0 has no note of that: then it says for which ones it is still off |
| The settings guard's copies, and the start guard's and the health check's logs | Moved into the `removed-<date>` folder |

This stays on the device, and the command says so:

- `forest.json`, your settings. On a TV box other projects of Forest read that file too, and a later install of this theme finds its part of it again. To be rid of that part,
  delete `"kodi"` and what belongs to it from the file.
- your photos and videos
- files in the theme folder that are not the theme's, and pictures there that a tile of your own still shows
- the backups, and on the TV what the crash recorder kept in `/userdata/system/kodi-crashes`. Delete them when you no longer need them; they hold copies of settings, with sign-ins in them.

**A file without its original.** When the original of a file is gone and Kodi no longer has the zip of the installed version, that file keeps the theme's changes, and the command names it. For the
add-on's own file: in Kodi, Add-ons, My add-ons, the add-on's page, **Versions**, and choose the version again, the same one too. Then run the command once more.

Where files of the skin were changed by hand before the installer came, as on [the mobile device it was made for](#before-you-start), they come back with those changes.

Changes that you made by hand to the skin's files after the first install go with the theme's; they are in the `removed-<date>` folder. Running the command again is safe, also after a connection
that broke, and on a device where only a part of the theme is there.

**To have the theme back:** on a TV box, install it again. On a mobile device the installer [does not build it on a clean skin](#before-you-start): there, close Kodi and put back what is in the
`removed-<date>` folder, where every file has its full path. On the device:

```sh
cd ~/.local/share/kodi-forest/backups/removed-<date>
tar -c -C "./$HOME" . | tar -x --no-overwrite-dir -C "$HOME"
```

With `hdmi_keepalive` gone a TV box loses its screen again while the TV is off, as before the theme.

## Undoing one change

**The last install.** With Kodi closed, copy the files back from the newest `theme-<date>` folder in the backup folder. They
keep their full paths in it.

**Forest night only.** This returns to the colours and graphics from before Forest night, and keeps settings you changed
since:

```sh
bash kodi-night.sh <kodi folder> <theme folder> revert
```

**One patch.** On the TV, delete its script from `/userdata/system/scripts/`. On both devices, copy the saved original back
over the patched file, with Kodi closed. The script's header names it, for example `*.orig`, `*.pre-polish` or `*.pre-player`. Before you take out
`kodi-text-motion.sh`, set Motion to Full, Text size to Normal and Sounds to Off and start Kodi once: that puts back what they
changed outside those files.

**Home menus.** With Kodi closed, copy the `*.before-home-rows` or `*.before-music-tab` file back over
the menu file it is named after, then [rebuild the menus](#rebuilding-the-home-menus). To get Home rows back that you deleted, put
`[]` in the `*.forest-rows` file beside the menu file and run the installer again; for a genre menu, in its `*.forest-genres` file.

**Six tabs on the mobile device.** Restore the three `*.pre-six` files, then run the later theme scripts again.

### Taking all of it off (TV)

There is no command for this yet. The steps are put together from what the installer does; nobody has gone through them in one go.

1. On the computer, let the installer put back what it can. For each of `home_menu`, `genre_folders`, `stop_prompt`, `steady_start`,
   `weekly_check`, `crash_recorder` and `fen_light`: `python install.py tv --set <setting> off`. For each of `text`, `motion`, `sounds`, `clock` and
   `temperature`: `--set <setting> default`. Then `--set english auto`, `--set trakt_notice on`, and `python install.py tv`.
2. With Kodi closed, on the box, delete the theme's scripts, so that they do not patch the skin again:

   ```sh
   cd /userdata/system/scripts
   rm -f aa-kodi-settings-guard.sh kodi-notices.sh kodi-volume.sh fenlight-look.sh tmdbh-trakt-pages-fix.sh
   rm -f forest-bloom-kodi.sh kodi-player-theme.sh kodi-polish.sh kodi-tabs-five.sh kodi-tabs-games.sh kodi-text-motion.sh zz-kodi-night.sh
   rm -f /userdata/system/services/health_weekly /userdata/system/services/crash_record
   ```
3. Start Kodi and choose its own skin. Uninstall Arctic Fuse 2 and TMDb Helper, and install them again if you want to keep them: that takes
   every patch away. Uninstall **Forest**, **Forest Games**, **Forest Bloom Photo Frame** and the six **Forest Sounds** too.
4. Close Kodi and delete the folder `/userdata/system/kodi-theme`. `/userdata/system/forest.json` belongs to the other Forest projects as
   well: keep it while you use one of them.
5. Auto-update stays off for the add-ons [on this list](safeguards.md#auto-update-of-the-patched-add-ons): switch it on again on each one's page.

The backups in `/userdata/system/kodi-backups` stay until you delete them.

### Rebuilding the Home menus

The skin rebuilds its menus at the next start when `Shortcuts.RebuildDateTime` has changed. With Kodi closed, set it to any
other number in `userdata/addon_data/skin.arctic.fuse.2/settings.xml`.

## Folder paths

The scripts default to the paths above. Two variables override them in the scripts that patch the skin and in the mobile
device's setup scripts:

| Variable | Meaning |
|---|---|
| `KODI_DIR` | The folder that holds `addons/` and `userdata/` |
| `KODI_THEME` | The theme folder |

`kodi-night.sh` takes both as arguments instead. `joystick.xml`, `confirm_stop.py` and
the TV services use fixed paths or their own folder; edit them if your paths differ. `install.py` has its own list of paths
in `DEVICES`.
