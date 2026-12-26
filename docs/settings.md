# Settings

What is a matter of taste, or of your TV, box and services, is a setting. All of them have a default; nothing has to be set.

**In Kodi: Settings, Forest.** One line for each setting, the value at the right; left, right or OK changes it. What Kodi can do at once it
does at once. The rest says "After the next start", and the page offers one restart when you leave it. From a computer:

```sh
python install.py tv --settings            # every setting: what it is set to, what it means, what it can be
python install.py tv --set clock 24        # change one
python install.py tv --set clock default   # take it back
```

`deck` instead of `tv` is for a [mobile device](installation.md#mobile-device). The answer says when a change shows: from the next start of Kodi, or after the
next install. On the mobile device nothing runs before Kodi, so most of them need an install there. On the TV box itself
`python3 /userdata/system/kodi-theme/forest_settings.py` does the same.

## For every Forest project

These are at the top of the file. [batocera-forest](https://github.com/carsoreo/batocera-forest) and the others on the same box read them too.

| Setting | Default | What it does | Values |
|---|---|---|---|
| `accent` | forest | The accent colour | forest, teal, blue, violet, rose, red, amber, slate, or a colour such as #2A5FB0 |
| `text` | normal | Text size. large: what has to be read is about a fifth larger. Subtitles stay as they are | normal, large |
| `motion` | full | less: nothing slides, zooms or turns; a change is a short fade or comes at once | full, less |
| `sounds` | off | Sounds of the menus, never while something plays; [not with a gamepad](#notes). off: as Kodi was before | off, mist, wood, dew, felt, reed, chip |
| `clock` | auto | 12 or 24 hours. auto: as Kodi's region has it | auto, 12, 24 |
| `date` | auto | December 24 or 24 December. auto: as `dates` below says | auto, month first, day first |
| `temperature` | auto | F or C. auto: as Kodi's region has it | auto, F, C |
| `language` | auto | A language such as de, for the other Forest projects on the box. The theme's own words are English only so far | a word |

## Look and Home

| Setting | Default | What it does | Values |
|---|---|---|---|
| `dates` | auto | The same for this theme alone, where `date` is auto. auto: as Kodi's region has it | auto, month-first, day-first |
| `english` | american | Kodi's own words: Favorites, not Favourites, where its region is the USA and its English (US) is there. auto: as Kodi has it | american, auto |
| `suggestions` | off | The search lists what others type. Each letter goes to Google for it | on, off |
| `games_button` | on | The gamepad beside the Home tabs that goes to the games menu | on, off |
| `home_menu` | on | A Home with tabs from Kodi's library, where nobody has set one up | on, off |
| `tabs` | Movies, TV Shows, Anime, Browse | What these four Home tabs are called in your Kodi; - for one you do not have | 4 names with commas between them |
| `rows` | on | The Home rows the installer adds. One that is there stays | on, off, or names from the list below |
| `tiles` | on | The tiles the installer adds to the Browse tab. One that is there stays | on, off, or names from the list below |
| `tidy_home` | off | At the first install: Up Next first in its tab, an empty Music tab out | on, off |
| `genre_folders` | on | TMDb lists for the genres Trakt has few titles for | on, off |
| `fen_light` | off | The [Forest look for Fen Light's own windows](fen-light.md), put into the copy you have installed | on, off |
| `genre_menus` | auto | Which menus those genres are in. auto: those of your Movies and TV Shows tabs | auto, or two ids: movies, TV shows |

## Playing and notices

| Setting | Default | What it does | Values |
|---|---|---|---|
| `volume` | keep | The box's volume while Kodi runs. keep: as it is | 0 to 100, keep |
| `stop_prompt` | on | B asks before a video stops. off: it stops at once; from the next install on Kodi's own controller map is back, where B stops the music on its player's screen too | on, off |
| `trakt_notice` | off | "Trakt authorized in 0.5s" at each start of Kodi. Messages about errors stay as they are | on, off |
| `episode_notice` | on | "3 new episodes" after a start of Kodi | on, off |

## Screensaver (TV)

| Setting | Default | What it does | Values |
|---|---|---|---|
| `photos` | off | Screensaver: the folder with your photos. off: the time on a plain ground | a full path, or off |
| `photo_seconds` | 30 | Screensaver: how long a photo stays | 10 to 3600 |
| `photo_captions` | on | Screensaver: the title or month from a photo's file name | on, off |
| `night_hours` | 23-7 | Screensaver: when the photos are darker | two hours of the day such as 23-7, or off |
| `weather` | on | Screensaver: the weather beside the date | on, off |
| `line_file` | off | Screensaver: a file with a line of your own under the weather, as Name\|more about it | a full path, or off |
| `line_title` | off | Screensaver: what stands before that line | any text |

## Safeguards

| Setting | Default | What it does | Values |
|---|---|---|---|
| `weekly_check` | on | The health check once a week, and its notice | on, off |
| `crash_recorder` | on | Keeps what Kodi was doing when it crashed | on, off |
| `steady_start` | on | Keeps add-ons that start together from freezing Kodi | on, off |

Rows for `rows`: Surprise Me, Because You Watched, Finish the Series, Released on This Day, Top 10 This Week, Highest Rated, Under 90 Minutes, My Shows This Week, New Seasons, Binge-Worthy.
Tiles for `tiles`: Movies, TV Shows, Anime, Discover, Search, My Lists, Favorites, By Runtime, People, Year in Review, Random.
Separate names with commas: `--set rows "New Seasons, Highest Rated"`. Both only say what the installer adds. Rows and tiles that are on
Home already are yours: change or delete them in the skin.

All of these rows need a build of Fen Light that has the lists behind them; Fen Light 2.1.63 has none. Without them no row is added, and the page in Kodi leaves the line out.
Of the tiles, By Runtime and Year in Review need such a build.

## Notes

- **Clock and temperature** are Kodi's own region settings (Settings, Interface, Regional). `auto` leaves those alone. Another value is
  put into them at each start of Kodi on the TV and at each install, so all of Kodi follows, the weather too.
- **Text size and motion** need a start of Kodi. Titles in the largest letters grow by a tenth only, so that they are not cut. With less motion a
  long name in focus still runs through its line: it could not be read otherwise.
- **Sounds** come with a keyboard, a remote or a phone. With a gamepad Kodi 21.3 plays no menu sounds, its own neither. They are set in Kodi too: Settings, System, Audio has the same six ("Forest Sounds: Mist" and so on) and their volume. What you change there
  stays. Before the first sound the theme notes the three values Kodi had, and `off` puts back those that are still the theme's.
- **On the page, but not here:** Letters and Seasonal letters belong to batocera-forest, and are there only on a box that has it. Home rows on the
  page are the ones Home has: a row you untick is taken out, one you tick comes back. The commands above only say what an install adds.
- **Not on the page:** what only an installer can use (`genre_menus`, `line_file`), what counts at the first install only
  (`tidy_home`), and what nobody needs on a sofa (`crash_recorder`, `steady_start`, `tiles`). `english` is there only where it changes something, and on
  the mobile device it takes an install; `suggestions` only where the add-on for it is.
- **English:** Kodi has its American spelling in an add-on of its own, "English (US)". It is used where that add-on is installed and Kodi's region is
  one of the USA's; dates, clock, units and the order of lists stay as they are. With any other region Kodi stays as it is.
- **Background:** the skin's own background colours (Purple, Green and so on in its settings) have no effect: its setup chooses one by itself, and the theme's ground is plain and dark. A picture of
  your own that you choose there is shown.
- **Suggestions:** without them the search lists your recent searches until you type, where the installed Fen Light keeps them, and nothing after that. The setting needs the skin's add-on for it (plugin.program.autocompletion).
- **Language:** menus follow Kodi's language. The few words this theme adds itself ("Games", "Recent Searches", the stop prompt, the
  notices) are English only so far. Tabs are found by the names in `tabs`, or by the skin's own names in any language.
- **Volume:** with a number, the box goes to that level when Kodi starts and back when it closes. A film is quieter than most games, so
  100 for Kodi and less for the games evens that out. Try it with your amplifier turned down.
- **Photos:** `--set photos /userdata/my-photos`. JPG and PNG, 16:9 fits. A caption comes from names such as `Prints_02 - Old Harbour.jpg`
  or `5-4-2026_IMG_1.jpg` (May 2026, or April where dates have the day first).
- **A line of your own:** something on the box writes a file with one line, `Name|more about it`; `line_file` says where, `line_title` what
  stands before it. For example a word of the day.
- **Switched off** means taken away too: the next install removes the file or stops the service, and does not bring it back. A controller map that is not exactly the theme's is yours and stays, whatever is in it.

## The file

`/userdata/system/forest.json` on a Batocera box, `forest.json` in the theme folder elsewhere:

```json
{
 "accent": "blue",
 "clock": "24",
 "kodi": {
  "volume": 100,
  "rows": ["New Seasons", "Highest Rated"]
 }
}
```

Only what differs from the default is in it. A value that is missing or makes no sense counts as the default and is never an error.
Keys that this theme does not know stay as they are. A file that cannot be read counts as empty; the next change keeps it as
`forest.json.broken` and takes along what can still be told of it. `forest.json.lock` beside it makes sure that two projects do not write at once;
leave it there.
