#!/bin/bash
# Batocera user script: each time Kodi starts, starts the short lines that follow a start: "3 new episodes", and the
# weekly health check's line when it found something (tools/kodi_notices.py, kept in /userdata/system/kodi-theme/).
# That runs in the background, outside Kodi, and this returns at once. Undo: delete this script.
THEME=${KODI_THEME:-/userdata/system/kodi-theme}
[ "$1" = "gameStart" ] && [ "$2" = "kodi" ] || exit 0
[ -f "$THEME/kodi_notices.py" ] || exit 0
# From Batocera 44 on the launcher leaves copies of its pipes open in here, and waits until nobody has one: what is started here and stays must not keep them
for f in /proc/$$/fd/*; do f=${f##*/}; [ "$f" -lt 3 ] || [ "/proc/$$/fd/$f" -ef "$0" ] || eval "exec $f>&-"; done
KODI_THEME="$THEME" setsid nohup python3 "$THEME/kodi_notices.py" >/dev/null 2>&1 &
exit 0
