#!/bin/bash
# Batocera user script: before Kodi starts, puts back a settings file that a crash has cut short
# (tools/kodi_settings_guard.py, kept in /userdata/system/kodi-theme/, says what and why).
# It runs again when Kodi has closed, so the copies hold what that session changed.
# Named aa- so it runs before the scripts that read those files. Undo: delete this script.
[ "$1 $2" = "gameStart kodi" ] || [ "$1 $2" = "gameStop kodi" ] || [ "$1" = "manual" ] || exit 0          # not around a game: that would start later for nothing
THEME=${KODI_THEME:-/userdata/system/kodi-theme}
[ -f "$THEME/kodi_settings_guard.py" ] || exit 0
pgrep -x kodi.bin >/dev/null && exit 0      # never under a running Kodi: it writes its own files when it closes
"$(command -v python3 || command -v python)" "$THEME/kodi_settings_guard.py" "${KODI_DIR:-/userdata/system/.kodi}"
exit 0
