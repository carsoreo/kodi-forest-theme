# Safeguards

What keeps the setup from breaking, and what to do when it breaks anyway.

## Overview

| Risk | Protection | Device |
|---|---|---|
| A crash cuts one of Kodi's settings files short, and Kodi starts with factory settings | [Settings guard](#settings-guard): a copy of each file, put back before Kodi starts | TV at every start and close; both at every install |
| Kodi updates a patched add-on by itself | [Auto-update is off](#auto-update-of-the-patched-add-ons) for each patched add-on, apart from Kodi's general setting | Both |
| An update of the skin removes the patches | The scripts patch again at every start of Kodi | TV; on the mobile device run the installer |
| Add-ons that start together block each other, and Kodi freezes | [Steady start](#steady-start): what they fight over is made before any of them runs | TV |
| A start of Kodi freezes all the same | Close Kodi and open it again | TV |
| Kodi crashes on the way back from an add-on's list to Home | [Back from a list](#back-from-a-list): the list lets go of its add-on's Python first | Both |
| Kodi 21 on Python 3.13 or later crashes as one script ends while another loads | [Two scripts at once](#two-scripts-at-once): the skin starts one where it started two to five. The rest is Kodi's own | Both; a Kodi that has the fault mended does not need it |
| Kodi 21 crashes as another program connects to it or hangs up | [One line to Kodi](#one-line-to-kodi): a program keeps its connection | Both; Kodi 22 has it mended |
| Kodi crashes and nothing says why | [Crash recorder](#crash-recorder): keeps what was running and Kodi's log | TV |
| A script is killed, or the power goes, while it writes a file Kodi reads | [Whole files](#whole-files): every write goes to a file beside it that is then moved into place | Both |
| Two scripts patch the same file at the same moment | [One at a time](#one-at-a-time): a lock that every patch script takes | Both |
| A skin file is cut short or not valid, with its patch mark still in it | The installer stops and the health check fails on any skin file that is not valid XML | Both |
| A patch no longer fits a new version | The installer stops at that script and names it. For another TMDb Helper than 6.15 it only leaves the repair out and says so. The [health check](troubleshooting.md#health-check) lists every patch | Both |
| Something breaks and nobody runs the health check | The TV box runs it [once a week](components.md#tv-extras) and Kodi shows one line when it found something | TV |
| An install breaks off halfway | `VERSION` is written last, replaced files are in the backup folder, and the same command can run again | Both |

## Settings guard

`tools/kodi_settings_guard.py` copies Kodi's settings files to `userdata/last-good/` while they are whole, and puts a
copy back when a file is broken.

**Files:** every `.xml` in `userdata/` (`guisettings.xml`, `sources.xml`, `favourites.xml` and others) and each add-on's
`addon_data/<add-on>/settings.xml`. The copies stay on the device, in Kodi's own folder.

**Rules:**

- A file is broken when it is empty, cut short or has a blanked-out block. It is moved to `last-good/<name>.broken` and
  the copy takes its place.
- Any other file is left alone, also one this check cannot read itself: an older copy never replaces a file that ends
  as it should.
- A file that is gone stays gone: it was removed on purpose. `guisettings.xml` is the exception, because without it Kodi
  starts with factory settings.
- A `guisettings.xml` with factory settings does not replace a copy that has your settings. The guard says so and waits
  for `--restore`.
- Of `guisettings.xml`, one copy for each of the last seven days it changed is kept too, as
  `last-good/guisettings.xml.<date>`. They are for a file that is whole but wrong: copy one over `guisettings.xml` by
  hand, with Kodi closed.
- Every file put back is listed in `last-good/restored.log`. The health check shows the last line.
- Each pass writes its time to `last-good/checked`. On the TV the health check warns when Kodi was started without a
  pass before it, which means the start script no longer runs.
- A pass that was killed between taking a broken file away and putting the copy in its place is finished by the next
  pass.
- The copy of an add-on that was removed is deleted. Copies are no more readable than the files they copy.

**When it runs:** on the TV before every start of Kodi and again when it has closed
(`aa-kodi-settings-guard.sh`), never while Kodi is open; on both devices during every install, after Kodi is closed and
again at the end. A copy is therefore as old as the last
clean close: a crash loses only what was changed in the session that crashed.

**After changing a settings file by hand** (with Kodi closed), run the guard once, or the next repair brings back the
copy from before the change.

**By hand,** with Kodi closed:

```bash
python3 /userdata/system/kodi-theme/kodi_settings_guard.py /userdata/system/.kodi             # check and copy
python3 /userdata/system/kodi-theme/kodi_settings_guard.py /userdata/system/.kodi --restore   # put guisettings.xml back
```

On the mobile device the paths are `~/.var/app/tv.kodi.Kodi/data/kodi-theme/` and `~/.var/app/tv.kodi.Kodi/data`.

**To reset Kodi on purpose:** delete `userdata/last-good/guisettings.xml` together with `userdata/guisettings.xml`.

**Limits:**

- Nothing runs before Kodi on the mobile device. There the copies are only as new as the last install, and a broken file
  is put back at the next install or by hand.
- The first break before any copy exists is not covered.

## Steady start

`tools/usercustomize.py` is copied to `/userdata/system/.local/lib/python3.12/site-packages/`. Python runs a file of that
name by itself each time it starts. In any program but Kodi it does nothing.

**The fault:** `parser_init` in Python 3.12's `Python/getargs.c`. The first call of a function of a compiled module makes a
list of its argument names, under a lock. Inside an add-on's own interpreter Python lets go of the GIL while it holds that
lock. A second add-on that needs any such list then takes the GIL and waits for the lock: neither goes on. Python 3.13
does this another way.

**The cure:** Kodi's own Python comes up before any add-on, alone. The file makes the lists there, by calling each function
once with an argument that no function has. Python refuses the call after it has made the list, so nothing is carried out.

**Limits:**

- Not covered: `asyncio`, two functions of `_ssl` (`get_channel_binding`, `public_bytes`), the codecs for Chinese, Japanese
  and Korean text, `syslog`, and compiled modules that an add-on brings itself. The first use of one of these can still meet
  another add-on's first use.
- A Batocera with another Python does not read the file. With Python 3.13 or later it is not needed.

**Did it run?** It leaves one line in `/var/run/forest-steady-start`: Kodi's process id and `all made`, or what went wrong. The
health check shows it as **Steady start**, and warns when the file is there but did not run in the Kodi that is open.

**Undo:** `python install.py tv --set steady_start off`, then install.

Python has one place for such a file. When yours is there already, it stays, and Steady start is left out.

## Back from a list

**The fault** is in Kodi 18 to 21 (`CScriptInvocationManager`). An add-on can ask Kodi to keep its Python after a call, for
its next one (`reuselanguageinvoker`; Fen Light does). Kodi looks whether the kept Python is free and takes it in two steps,
and between them another call can end it. The first call then runs in a Python that is gone: SIGSEGV in `PyList_New`, or in
`PyDict_SetDefault` when it comes a moment earlier. It takes a kept Python that is idle and two calls in the same instant.

**When that happened:** Fen Light keeps its Python after calls that end while one of its lists is open in the Videos window;
a call for a Home row that ends on Home closes its own. On Back, rows that have to load again (after a mark, a sync or a stop) start three at a time, with the list's
Python still kept. Rows that are still good do not load again, and the two have to meet within an instant, so it was rare.

**The cure:** `kodi-polish.sh` gives the Videos and Music windows an action for when they close, which Kodi runs before it
opens Home: `RunScript(special://skin/addon.xml)`. No script language runs an `.xml`, so nothing starts; but Kodi lets go of
the kept Python before it finds that out. It costs one look at a file. Stepping from list to list stays as quick as before.

**Limits:**

- What is left needs two starts in the same instant while a list is open: the list loads again, or an info page opens,
  just as another script starts; or a list is opened from Home before Home's rows have finished loading. Fen Light's **Tools > Toggle Language Invoker** off closes that too, and makes each list start a new Python.
- Kodi mends the fault itself from 22.0 RC 3 on (pull request 30172 at `xbmc/xbmc`). The action does no harm there.

**Undo:** delete the two lines marked `forest-bloom-polish: let go` in the skin's `MyVideoNav.xml` and `MyMusicNav.xml`. The next
start of Kodi puts them back as long as the script is there.

## Two scripts at once

**The fault** is in Kodi 21 (`CPythonInvoker`) and shows with Python 3.13 and later, so on Batocera 44, not on 42. When a script starts, and again when it ends, Kodi
takes "the first thread" of its main Python (`PyInterpreterState_ThreadHead`) for its own. Since 3.13 Python puts a passing thread there for a moment, each time
a script loads a compiled module, and frees it again. A script that starts or ends in that moment goes on with a thread that is gone: SIGSEGV at 0x1e43 in
`libpython3.14.so`, from `PyThreadState_Swap` in `CPythonInvoker::onExecutionDone`. So it takes one script that starts or ends and another that is still loading. Two that
start together do that; two that come one after the other do not.

**Proof** (Batocera 44, Kodi 21.3, Python 3.14.5, in a virtual machine). A small library before Kodi wrote down each time what Kodi got. The two crashes it saw were both
right after a passing thread. Four scripts at once crashed Kodi 10 times in 370; with the library giving Kodi its own thread instead, not once in 600.

**The cure is Kodi's.** Kodi 22 has it (pull request 27320 at `xbmc/xbmc`). Version 21 gets no more updates from Kodi, but who builds it can add the change: Flathub's Kodi 21.3
has it, Batocera 44's does not. No setting avoids the fault, and a library in front of Kodi is not a theme's to install. So here the skin only starts fewer scripts:

| Where | The skin's own | Here |
|---|---|---|
| A list opens, Home comes back, and most other windows | A script that sets one property, the picture the blur falls back to, beside one or two others | The skin sets it. Only with a folder of background pictures (`Background.MultiImage`) the script stays, and the risk with it |
| The info screen of an album, an artist or a song | Five in one instant, one for each name that has to stand in an address | One for all five |

| How often a script got a passing thread, with the processor busy | Before | After |
|---|---|---|
| The films' list opened and left at once | in 18 of 200 rounds | in 0 of 600 |
| The info screen of a song | in 57 of 60 | in 2 of 60 |

Only a few of these crash, most go well by luck: none of the rounds in this table did, before or after. The list and Home stand as quickly as before (the list in 0.03 s,
Home in 0.05 s, the middle of 28 times each).

`kodi-polish.sh` does both, and only while the skin's lines and the script's own file say what they say now; else it leaves them and prints a line.

**What is left:**

- The start of Kodi: the skin and TMDb Helper start six scripts within a second and a half. A passing thread in 11 of 30 starts, as before (7 of 15). Making
  one of them, the blurred picture, ten seconds later gave 7 of 30: too little to tell, and left out.
- The page of a film or a show: TMDb Helper fills its rows with three scripts at a time. Making the rows wait for each other was tried and left out: some were filled three times, others never.
- Rows of add-ons on Home that load at the same time.
- The search page (up to three lists of add-ons at once), and choosing one of the skin's own colour schemes (two scripts).

**Undo:** the changes are marked `forest-bloom-polish: one script` in the skin's `Includes_Actions.xml` and `one name` in `DialogMusicInfo.xml`; the names are read in
`Includes_Paths.xml` and `Includes_DialogInfo.xml`. `--remove` puts all four back. The next start of Kodi changes them again as long as `kodi-polish.sh` is there.

## One line to Kodi

For whoever writes a program that asks Kodi something over its port 9090 (JSON-RPC): a phone remote, home automation, a script.

**The fault** is in Kodi 21 (`CTCPServer::Announce`). When something begins, ends or pauses, Kodi tells every program that is connected, and goes through its list of them without a lock. A
program that connects or hangs up in that moment changes the list under it: SIGSEGV in the thread `Announce`. Seen with a program that opened a connection for each question, 20
times a second, while songs were started and stopped. Kodi 22 has it mended.

**What helps:** open one connection and keep it as long as Kodi runs. Give each question a number of its own, and switch the notices off if you do not read them, or Kodi
fills a line that nobody empties:

```json
{"jsonrpc": "2.0", "id": 1, "method": "JSONRPC.SetConfiguration", "params": {"notifications": {"Player": false, "Playlist": false, "GUI": false, "System": false,
 "VideoLibrary": false, "AudioLibrary": false, "Application": false, "Input": false, "Other": false}}}
```

The names count to the letter: Kodi says nothing about one that it does not know, and leaves that notice on. Its answer lists what is on.

The theme's own programs beside Kodi ask it seldom or keep their line.

## Crash recorder

`tools/kodi_crash.py`, switched on at each start of the box by the service `crash_record`. When Kodi crashes, the kernel
starts it and holds Kodi until it has read what it needs, a second or two. Kodi then ends as it would have. While
nothing crashes it does nothing.

**What it keeps,** in `/userdata/system/kodi-crashes/<date-time>/`:

| File | Contents |
|---|---|
| `crash.txt` | The signal, the scripts that the crashed part of Kodi names, every script at work with its age and every row or list that waited for an add-on, and the calls that led there, for every thread |
| `python.txt` | The add-on's Python lines. [Steady start](#steady-start) asks Python for them when Kodi starts. |
| `kodi.log` | Kodi's log up to the crash, the last 5 MB. Kodi itself keeps only the log before the present one. |
| `kernel.txt` | The kernel's own lines, when it wrote any |
| `threads.json.gz` | The registers and the top of each stack, from which `crash.txt` is made |

**Rules:**

- The last five crashes stay, 30 MB at most.
- A crash while Kodi was closing goes into a folder ending in `-closing`. Only the newest of those stays, it never pushes out
  another crash, and the health check does not warn about it.
- They can hold account names and keys. The files belong to root alone, and the folder is not in `/userdata/system/logs`,
  because `batocera-support` packs that up to be sent. **A network share (Samba) with guest access can still read them:**
  anyone in your network then can. Look through a file before you send it to anyone.
- For any other program nothing is kept, as before.
- A closing by force (the installer) is not a crash and leaves nothing.
- Should it take longer than 20 seconds to read Kodi, it is ended and Kodi goes on ending.

**Limits:**

- A function without a public name shows as `(after <the one before it>)`; the number before it is its place in the file.
- `python.txt` needs Python 3.12 and a Kodi that was started after the recorder was switched on. When the add-on's Python was
  already gone, it names no add-on; `crash.txt` still can.
- It writes down how Kodi crashed. It does not prevent it, and does not start Kodi again.

**Read one again:** `python3 /userdata/system/kodi-theme/kodi_crash.py --read <folder>`. On another computer, add a folder with
copies of the box's libraries.

**Undo:** `python install.py tv --set crash_recorder off`, then install. That puts the kernel's setting back.

## Whole files

Every script writes a file that Kodi reads as `<name>.new` and then moves it over the old one: the skin's XML files,
TMDb Helper's patched code, Kodi's and the skin's settings, the menu files, fonts and graphics. A saved original is
made and put back the same way, and an empty one is never put back. A kill or a power cut leaves the old file or the
new one, never half of one.

A skin file is also checked before it is written: a result that is not valid XML is not written at all.
`tests/test_whole_files.py` fails on a script that writes in place.

A file that is cut short is not saved as the original either: before a script saves one, it checks that the file is valid,
and when it is not it leaves the file and its saved original as they are and prints a line.

Why it matters: a cut-short skin file can still carry its patch mark. The scripts then see "already patched" and never
touch it again, and by its mark alone it would count as "in place".

## One at a time

The installer's steps can run while Kodi is being started, which runs the same scripts. Without a lock both found a file
unpatched and patched it twice, and the second saved the first one's result as the original.

- Every patch script locks Kodi's `addons` folder before it looks at a file. No lock file is made. The lock ends with the
  script, also when it is killed.
- A script that finds the folder locked waits up to 10 seconds, then changes nothing, prints a line and ends with an error,
  so the installer stops there. For a minute after that the other scripts wait one second, so a start of Kodi is not held
  up by 10 seconds for each of them.
- Without `flock` the scripts run without the lock, as before.

## Auto-update of the patched add-ons

The installer switches off auto-update for each of these add-ons, when it is installed:

| Add-on | Why |
|---|---|
| `plugin.video.themoviedb.helper` | Patched; a newer version needs a new Trakt sign-in and rebuilds its cache |
| `script.skinvariables`, `script.module.jurialmunkey` | The versions the skin and TMDb Helper were set up with |
| `skin.arctic.fuse.2` | Patched in many files |
| `plugin.video.fenlight` | Its databases and lists are read; the [look for it](fen-light.md) fits one version |

It is Kodi's own switch: **Auto-update** on the add-on's page. The switch is stored apart from Kodi's general settings
(`update_rules` in the add-on database), so it also holds when those are back at factory values. A switch that is
already set is left as it is. To update one of these add-ons, use **Update** on its page, then run the installer.

When Kodi's add-on database cannot be read or is in use, the installer says so and goes on; the health check then shows
the switches as missing.

**Limit:** the switch stops Kodi's automatic updates. An update of another add-on that needs a newer version of a
library on this list can still bring that library along.

## The accident

Kodi crashed on the TV during a test run: a fault in its Python engine, while a script opened four add-on folders one
after another and went Home. The crash cut `guisettings.xml` short.

At the next start Kodi made factory settings: the stock skin, the stock screensaver, and add-on updates switched on.
Within half a minute it had updated 21 add-ons. TMDb Helper went from the patched 6.15.6 to 6.22.9, which rebuilt its
cache in a new format.

Repair, by hand: the settings from an old backup, the earlier add-on versions from `addons/packages`, the
installer, and a new TMDb Helper cache. Settings changed since then were lost.

What changed afterwards: the settings guard, the auto-update switches, two more
lines in the health check, and the [rules for tests on a device](../CONTRIBUTING.md#testing-on-a-device).
