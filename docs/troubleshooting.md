# Troubleshooting

- [Health check](#health-check)
- [Home stays empty after starting](#home-stays-empty-after-starting)
- [Kodi does not open on the mobile device](#kodi-does-not-open-on-the-mobile-device)
- [The theme is missing after an update](#the-theme-is-missing-after-an-update)
- [Batocera 44: Kodi closes while it starts or when a video is stopped](#batocera-44-kodi-closes-while-it-starts-or-when-a-video-is-stopped)
- [A skin file is not valid](#a-skin-file-is-not-valid)
- [Kodi opens in its stock look](#kodi-opens-in-its-stock-look)
- [Subtitles overlap the paused seek bar](#subtitles-overlap-the-paused-seek-bar)
- [Text is in the wrong font](#text-is-in-the-wrong-font)

For everyday questions see the [user guide](../USER-GUIDE.md#9-when-something-is-wrong).

## Health check

Start here when something looks wrong. On the computer, in the folder of this repository:

```sh
python install.py tv --check
python install.py deck --check
```

It changes nothing and prints one line per item: Kodi and whether its add-ons answer, the theme version, every patch,
whether every skin file is valid, the theme files, Fen Light and TMDb Helper, free space, the SD card, add-on updates,
the settings copy and when it was last checked, and errors in Kodi's log.

| Result | Meaning |
|---|---|
| `OK` | Nothing to do |
| `WARN` | Worth a look, for example a file that is older than the one in the repository |
| `FAIL` | Broken. For a missing patch, [run the installer](installation.md#the-installer). |

Errors in Kodi's log are only counted per add-on. A few are normal.

On the TV box the same check also runs by itself once a week, without the computer. It says nothing while all is well.
When something is wrong, Kodi shows **Health check: 2 problems** once, at its next start, and the lines are in
`/userdata/system/logs/kodi-notices/health.log`. Then run the check from the computer.
[Details](components.md#tv-extras).

## Home stays empty after starting

**Symptom:** rows show "No Results" or blank tiles, and nothing plays.

**Solution:** close Kodi and open it again.

**Cause:** a fault in Python 3.12, which Kodi carries on Batocera 42. Several add-ons start at the same moment, each in its
own Python interpreter. When two of them call a function of a compiled module (such as `sqlite3`) for the first time in the
same instant, they can block each other, and every other add-on waits for them. It is not caused by one add-on.
[Steady start](safeguards.md#steady-start) removes the known places where this happens, though not every one. The health check
says whether it ran.

The health check says `Kodi: running, but its add-ons do not answer` while a start is frozen.

## Kodi does not open on the mobile device

**Symptom:** only Steam's loading screen appears.

**Solution:** press the Steam button, choose **Exit game**, and start Kodi again.

## The theme is missing after an update

**Symptom:** green pages, yellow progress bars, or fewer Home tabs after updating the skin or TMDb Helper.

**Solution:** on the TV, close Kodi and start it again. On the mobile device, see
[Updating](installation.md#updating).

If the theme still does not return, the update changed the part of the file that a script patches. Run
[the installer](installation.md#the-installer): it stops at that script and shows its message. The script must be updated
for the new version. Another TMDb Helper than 6.15 does not stop it: the repairs that do not fit are left out, and it says which.

## Batocera 44: Kodi closes while it starts or when a video is stopped

**Symptom:** now and then Kodi is gone, after a second or as Home comes back, and the games menu is there.

**Cause:** [a fault in Kodi 21](safeguards.md#two-scripts-at-once) with the Python 3.14 of Batocera 44: it can crash when one add-on's script ends while another's loads, and
a start has many of them. It happens without this theme too: once in 25 starts with Arctic Fuse 2, TMDb Helper and Fen Light alone. With the
theme and its Fen Light, about one stop in eight and one start in five did. All of that is in a virtual machine. Kodi 22 has it mended, and Flathub's Kodi 21.3.
Batocera 42 has an older Python and does not have this fault: no such crash in daily use.

**Solution:** start Kodi again. The [crash recorder](safeguards.md#crash-recorder) keeps what it was doing.

## A skin file is not valid

**Symptom:** the health check or the installer says `Skin files: not valid XML: <name>`; a part of a screen is missing
or drawn wrong.

**Cause:** something cut the file short or changed it by hand. The theme's own scripts write every file whole
([whole files](safeguards.md#whole-files)).

**Solution:** put the skin's own copy of that file back, then run the installer, which patches it again. With Kodi
closed, on the device ([Folder paths](installation.md#folder-paths)), the first of these that is there:

1. The saved original beside the file: the same name with `.pre-polish`, `.pre-player`, `.pre-tabs5`, `.pre-games`,
   `.pre-episodes`, `.pre-page`, `.pre-ways`, `.pre-night` or `.orig` after it. Copy it over the file.
2. The skin's zip, from Kodi's `addons` folder:

   ```bash
   python3 -c "import glob, sys, zipfile; zipfile.ZipFile(sorted(glob.glob('packages/skin.arctic.fuse.2-*.zip'))[-1]).extract('skin.arctic.fuse.2/1080i/' + sys.argv[1])" Home.xml
   ```

3. Neither: install the skin again from its repository in Kodi.

Files named `script-…` are made by add-ons and may not be in the zip; for those only 1 and 3 apply.

The installer does everything else before it stops for this, so the settings copies and the auto-update switches are in
place; only the version number is not written.

## Kodi opens in its stock look

**Symptom:** after a crash, Kodi shows the blue Estuary skin.

**Cause:** the crash cut Kodi's settings file (`userdata/guisettings.xml`) short, and Kodi started with factory settings.
The [settings guard](safeguards.md#settings-guard) prevents this on the TV once it has a copy; on the mobile device it
only runs with the installer.

**Solution:**

1. Close Kodi at once. With factory settings it updates add-ons by itself.
2. Run [the installer](installation.md#the-installer). It puts a broken settings file back from the copy.
3. If the look is still stock, Kodi has already written factory settings over the file. With Kodi closed, on the device:
   `python3 <theme folder>/kodi_settings_guard.py <Kodi folder> --restore`. The folders are in
   [Folder paths](installation.md#folder-paths).
4. Run `python install.py tv --check`. An add-on that was updated shows as a missing patch or a new version number: put
   its earlier version back from `addons/packages` and run the installer again.

## Subtitles overlap the paused seek bar

While paused, the seek bar moves up above subtitles at the bottom of the picture. A dark strip behind the full player
controls covers subtitles of any kind.

**Solution:** if they still overlap, the player patch is missing: run [the installer](installation.md#the-installer).

## Text is in the wrong font

**Symptom:** text appears as boxes or in a different font.

**Solution:** run [the installer](installation.md#the-installer). It puts the fonts back and runs the polish script again.
