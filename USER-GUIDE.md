# User guide

What the theme adds to Kodi in everyday use. How to install it: [installation](docs/installation.md). How it is built:
[component reference](docs/components.md).

This is about a TV box with Batocera and a gamepad. What needs the add-on Fen Light says so.

## Contents

1. [Starting and closing](#1-starting-and-closing)
2. [Buttons](#2-buttons)
3. [Home](#3-home)
4. [The stop prompt](#4-the-stop-prompt)
5. [Screensaver](#5-screensaver)
6. [Notices](#6-notices)
7. [Settings](#7-settings)
8. [Things not to press](#8-things-not-to-press)
9. [When something is wrong](#9-when-something-is-wrong)

## 1. Starting and closing

- **Start:** press **Start** in the games menu and choose **Kodi Media Center**. The theme is put on again at every start of Kodi. There
  is nothing to do after an update of the skin
- **Close:** in Home's tab row, **Left** past the first tab to the gamepad, then **Select**: the games menu is back after about nine seconds.
  Or leave Kodi open: the screensaver starts by itself, if you have chosen one

## 2. Buttons

**B** while a video plays asks before it stops (section 4), and on the player's screen for music it leaves the music on. The other
buttons in the menus and in a video are Kodi's own:

| Button | In the menus | While a video plays |
|---|---|---|
| **A** | Select | Pause and resume |
| **B** | Back | "Stop playback?" |
| **Hold B** | | Back to the menus; the video keeps playing |
| **X**, or **hold A** | Options for what is in focus | Player controls |
| **Y** | Back to the video or the music that plays behind the menus | |

While music plays, on the player's screen:

| Button | Does |
|---|---|
| **B** or **Y** | Back to the menus; the music plays on |
| **X** | The player's buttons, and **X** or **B** closes them: next, stop, repeat, shuffle. **Down** from there: the queue |
| **A** | Pause and resume |
| **Up / Down** | Next / previous song |

## 3. Home

- **Tabs** across the top, all visible at once. **Down** goes into the rows of a tab; the line at the bottom names them, and an arrow
  says that more follow. A clock at the bottom right is there with **Clock** in
  Settings > Skin > Interface on; it takes the place of the Options icon, and **B** still opens Options
- **Up** on a tab opens its genre menu, if you have set one up in the skin. A tab without one stays as it is
- With a title in focus the top of the screen shows its logo, year, age rating, length, up to three lines of plot and its rating. The
  picture on the right is that title's artwork
- On a poster, a ring shows how far you got and a tick means watched. A show that you have started has a bar at the foot
- An empty row shows a "No Results" tile. On a new Kodi all rows are empty until you have added films or shows to its library
- **While something plays,** the video goes on behind the menu, dimmed so the text stays readable. **Y** returns to it
- **Browse** (with Fen Light): one tile for each section of that add-on

What you change on Home in the skin stays so.

**The page of a film,** show, episode or person opens with **Information** in its menu (**X**); on a new Kodi OK plays a film of the library at once. Its buttons are the skin's own: Play, Trailer, Wiki, your rating, artwork,
refresh. **Up** from them opens the whole plot with everything else that is known, also the video's format. **Down** goes to the director and the writer, then to the cast.

## 4. The stop prompt

**B** while a video plays asks "Stop playback?" and says how long is left. **Continue Watching** has the focus, so a slip or a second **B** does
nothing. **Right**, then **A** on **Stop**, stops. The setting **Stop prompt** switches the question off.

## 5. Screensaver

Your photos with the time and the weather, or the time on a plain ground until you name a folder: **Settings, Forest, Screensaver photos**. It also has to be
chosen as the screensaver in Kodi: Settings, Interface, Screensaver.

- A photo stays for 30 seconds. From 23:00 to 7:00 the photos are darker
- **Caption:** from the name of the file. `Prints_02 - Old Harbour.jpg` gives "Old Harbour", `5-4-2026_photo.jpg` gives "May 2026" (or April, where dates have the day first)
- **Weather:** Kodi's own, for the place you have set there, or from a file ([details](docs/installation.md#4-optional-parts))
- **A line of your own** under the date, from a file: [`line_file`](docs/settings.md#notes)
- The text moves a little every five minutes, so nothing burns in

## 6. Notices

| Notice, shortly after a start of Kodi | Meaning |
|---|---|
| **Up Next: 3 new episodes** | Episodes that have aired since the last count, of shows that you are watching in Fen Light. Without that add-on it never comes |
| **Health check: 2 problems** | The box looks after itself once a week and has found something: [health check](docs/troubleshooting.md#health-check) |

Nothing new and nothing wrong: no notice.

## 7. Settings

**Settings, Forest** in Kodi: colour, text size, motion, the sounds of the menus (with a keyboard or remote, not with a gamepad), clock, date, temperature, and what the theme does in Kodi.
Up and Down move, Left, Right or Select change. A line that says "After the next start" waits for one; when you leave the page it offers to restart
Kodi, and "Later" is fine too. Where Kodi cannot be opened again by itself, the button says "Close Kodi".

[All settings](docs/settings.md), also from the computer: `python install.py tv --settings`.

## 8. Things not to press

**Updates** of the skin or of TMDb Helper in Kodi's add-on browser: they replace files that the theme has changed. The installer switches off
their automatic updates for that reason. The theme comes back at the next start of Kodi, if the new version still has the places it changes.

## 9. When something is wrong

| What you see | Do this |
|---|---|
| Home is empty after the start, though the library is not | Close Kodi and start it again: [why](docs/troubleshooting.md#home-stays-empty-after-starting) |
| Kodi is gone after its start or a stop (Batocera 44) | Start it again: [why](docs/troubleshooting.md#batocera-44-kodi-closes-while-it-starts-or-when-a-video-is-stopped) |
| Wrong colours after an update | Close and start Kodi again; if they stay, [run the installer](docs/troubleshooting.md#the-theme-is-missing-after-an-update) |
| Text as boxes, or in another font | [Text is in the wrong font](docs/troubleshooting.md#text-is-in-the-wrong-font) |
| Kodi in its stock blue look | Close it at once: [Kodi opens in its stock look](docs/troubleshooting.md#kodi-opens-in-its-stock-look) |
| Kodi quieter or louder than the games | Kodi has a volume of its own on top of the box's; the setting [`volume`](docs/settings.md#notes) gives the box another level while Kodi runs |

To take all of it off again, or single parts: [Removing the theme](docs/installation.md#removing-the-theme).
