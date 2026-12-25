"""Health check of the theme on a device: python install.py tv --check (or deck). Read-only.
install.py asks the device (tools/on_device.py); this file says what the answers mean. One line per item, OK, WARN or
FAIL: FAIL is something broken, WARN is worth a look. Exit code 1 when anything fails."""
import re


# marks in TMDb Helper's own code, which was 6.15 when they were made: another version has other code, and the theme stands without them.
# In 6.15 itself one that is missing is a fault like any other. {mark: what is not there then}
HELPER, MADE_FOR = "plugin.video.themoviedb.helper", "6.15."
OTHERS = {"forest-bloom-polish: dark logos": "black title logos stay dark",
          "forest-bloom-polish: picture first": "pictures come a little after their words",
          "isinstance(base_v, dict) else ())  # forest-bloom-polish": "its reading of Trakt's numbers is its own",
          "forest-bloom-tmdbh-pages v3": "its Trakt lists are as it reads them"}


def others(version):
    """the OTHERS that may be missing with this version of TMDb Helper"""
    return {} if not version or version.startswith(MADE_FOR) else OTHERS


def without(gone):
    """a sentence for the OTHERS that did not go in"""
    return "left out, as this version of TMDb Helper has other code: " + ", ".join(OTHERS[m] for m in sorted(gone))


def marks(script):
    """the marks a patch script leaves in the files it changed, read from the script itself"""
    found = re.findall(r"""^(?:MARK|CARD|TAG) ?= ?["'](?:<!-- )?([^"'$]+?)(?: -->)?["']""", script, re.M)      # MARK="forest-bloom-tabs5 v5"
    found += re.findall(r'! grep -qF "([^"$]+)"', script)                                                      # applied when this is missing
    return set(found + re.findall(r'"(forest-[^"]+)" not in ', script))


def report(seen, marks_of, differs, version):
    """[(level, text)] from what the device answered. marks_of: {script: its marks}. differs: {path: hash there or None}"""
    out = []; add = lambda level, text: out.append((level, text))
    if not seen["running"]: add("WARN", "Kodi: not running")
    elif not seen["answers"]: add("FAIL", "Kodi: running but not answering")
    elif seen.get("addons_answer") is False: add("FAIL", "Kodi: running, but its add-ons do not answer (a frozen start: close Kodi and open it again)")
    else: add("OK", "Kodi: running and answering" + (", add-ons too" if seen.get("addons_answer") else ""))
    add("OK" if seen["version"] == version else "WARN", "Theme version: device %s, repo %s" % (seen["version"] or "unknown", version))
    for script, need in marks_of.items():
        lost = need - set(seen["marks"]); gone, name = sorted(lost - set(others(seen["addons"].get(HELPER)))), script.rsplit("/", 1)[-1]
        add("FAIL" if gone else "OK", "Patch %s: %s" % (name, "missing " + ", ".join(gone) if gone else without(lost) if lost else "in place (marks: %d)" % len(need)))
    broken = seen.get("broken") or []
    add("FAIL" if broken else "OK", "Skin files: " + ("not valid XML: %s (docs/troubleshooting.md)" % ", ".join(broken) if broken else "all valid XML"))
    names = [(p.split("/kodi-theme/")[1] if "/kodi-theme/" in p else p.rsplit("/", 1)[-1]) + ("" if old else " (missing)") for p, old in differs.items()]
    add("WARN" if names else "OK", "Theme files: "
        + ("%d differ from the repo: %s%s" % (len(names), ", ".join(names[:6]), ", ..." if names[6:] else "") if names else "all match the repo"))
    colour = seen.get("accent")
    if colour: add(*(("WARN", "Accent colour: " + colour[1]) if colour[1] else ("OK", "Accent colour: " + colour[0])))
    for addon, label in (("plugin.video.fenlight", "Fen Light"), ("plugin.video.themoviedb.helper", "TMDb Helper")):
        if label == "Fen Light" and not seen["addons"][addon] and not seen.get("fen_used", True): continue      # nothing on Home asks for it: it is not missed
        add(*(("OK", "%s: %s" % (label, seen["addons"][addon])) if seen["addons"][addon] else ("FAIL", label + ": not installed")))
    if seen.get("fen_look"): add(seen["fen_look"][0], "Fen Light's windows: " + seen["fen_look"][1])
    for path, free in seen["free_gb"].items():
        if free is None: add("WARN", "Free space on %s: cannot be read" % path)
        else: add("FAIL" if free < 1 else "WARN" if free < 10 else "OK", "Free space on %s: %d GB" % (path, free))
    if seen["sd"] is not None: add(*(("OK", "SD card: present") if seen["sd"] else ("WARN", "SD card: not there")))
    add(*{"0": ("FAIL", "Add-on updates: automatic, so an update can remove the patches"), "1": ("OK", "Add-on updates: only a notice"),
          "2": ("OK", "Add-on updates: off")}.get(seen["updates"], ("WARN", "Add-on updates: setting not found")))
    loose = seen["unpinned"]
    add(*(("WARN", "Auto-update of the patched add-ons: cannot be read") if loose is None else
          ("FAIL", "Auto-update of the patched add-ons: still on for %s (the installer switches it off)" % ", ".join(loose)) if loose else
          ("OK", "Auto-update of the patched add-ons: off for each")))
    if seen.get("games_off") is not None:
        add(*(("WARN", "Games button: its add-on is switched off in Kodi, so the screen is black on the way to the games menu") if seen["games_off"]
              else ("OK", "Games button: on")))
    at, when = seen.get("checked") or (None, None)        # the settings guard's last pass: the device's own numbers, and its clock as text
    late = seen.get("guard_hook") and seen.get("started") and (at is None or at < seen["started"] - 300)
    if not seen["copy"]: add("WARN", "Settings copy: none yet (made by the installer, and on the TV at every start of Kodi)")
    elif late: add("WARN", "Settings copy: there, but the settings guard did not run before this start of Kodi (last pass: %s)" % (when or "never"))
    else: add("OK", "Settings copy: there" + (", checked " + when if when else "") + (", last put back: " + seen["restored"] if seen["restored"] else ""))
    how = seen.get("steady")        # None where there is nothing to say
    if how is not None: add("OK" if how == "all made" else "WARN", "Steady start: " + ("ran in this Kodi" if how == "all made" else
        "ran in this Kodi, but not all of it worked: " + how[:200] if how else "its file is there but did not run in this Kodi, so a start can freeze"))
    crashes = seen.get("crashes")       # None on a device without the crash recorder
    if crashes and not crashes["on"]: add("WARN", "Crash recorder: off, so nothing is kept of a crash of Kodi (batocera-services start crash_record)")
    if crashes and crashes["kept"]:     # said for a week, so the weekly check names a crash once
        when, where = crashes["kept"][-1]
        add("WARN" if crashes["days"] < 7 else "OK",
            "Crashes of Kodi kept: %d, last %s%s (/userdata/system/kodi-crashes)" % (len(crashes["kept"]), when, " in " + where if where else ""))
    elif crashes and crashes["on"]: add("OK", "Crashes of Kodi kept: none")
    if crashes and crashes["closing"]: add("OK", "Crash while Kodi closed: last %s" % crashes["closing"])
    errors = seen["errors"]
    add("WARN" if errors else "OK", "Errors in kodi.log since Kodi started: " + (", ".join("%s %d" % e for e in errors.items()) or "none"))
    return out


def show(lines):
    for level, text in lines: print("%-4s  %s" % (level, text))
    return 1 if any(level == "FAIL" for level, _ in lines) else 0
