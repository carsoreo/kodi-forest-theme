#!/bin/bash
# Batocera user script: gives Kodi its own volume, separate from Batocera's menu/game volume.
# Kodi plays through the system volume, so it takes over whatever Batocera was last set to.
# On Kodi start: save the Batocera volume and set the system volume to KODI_LEVEL.
# On Kodi stop: put the saved Batocera volume back. Kodi's own volume control still works on top.
# Undo: delete this script (and /userdata/system/kodi-theme/es-volume).
# The level is the setting "volume" (0-100; python install.py tv --set volume 100). Without one Kodi has the box's volume, as it is.
# A film is about 9 quieter than games: with Kodi at 100 and Batocera's own volume lower, both are as loud. Kodi's own volume belongs at 100 %
KODI_LEVEL=
[ "$2" != kodi ] || KODI_LEVEL=$(python3 "${KODI_THEME:-/userdata/system/kodi-theme}/forest_settings.py" get volume 2>/dev/null)
case "$KODI_LEVEL" in ''|*[!0-9]*) KODI_LEVEL= ;; esac
SAVE=/userdata/system/kodi-theme/es-volume
# There while the level is Kodi's; still there at the next start when Kodi was cut off. On the disk, not in memory: a box that
# is restarted with Kodi open keeps Kodi's level as its own (audio.volume), and only this file tells that it is not the menu's
KODI_ON=/userdata/system/kodi-theme/kodi-volume-on
give_back() {
    LEVEL=$(cat "$SAVE" 2>/dev/null)
    case "$LEVEL" in ''|*[!0-9]*) LEVEL=$(batocera-settings-get audio.volume) ;; esac
    case "$LEVEL" in ''|*[!0-9]*) LEVEL=76 ;; esac
    timeout 5 batocera-audio setSystemVolume "$LEVEL"; rm -f "$KODI_ON"
}
case "$1 $2" in
    "gameStart kodi")
        [ "$KODI_LEVEL" ] || { [ ! -e "$KODI_ON" ] || give_back; exit 0; }
        if [ ! -e "$KODI_ON" ]; then
            NOW=$(timeout 5 batocera-audio getSystemVolume)
            case "$NOW" in ''|*[!0-9]*) ;; *) echo "$NOW" > "$SAVE.tmp" && mv "$SAVE.tmp" "$SAVE" ;; esac
        fi
        touch "$KODI_ON"
        timeout 5 batocera-audio setSystemVolume "$KODI_LEVEL"
        ;;
    "gameStop kodi") [ ! "$KODI_LEVEL" ] && [ ! -e "$KODI_ON" ] || give_back ;;
    "gameStart "*) [ ! -e "$KODI_ON" ] || give_back ;;
esac
exit 0
