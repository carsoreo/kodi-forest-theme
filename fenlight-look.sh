#!/bin/bash
# Batocera user script: puts the Forest look into the installed Fen Light (fenlight/look.py), before Kodi starts, when the setting
# fen_light is on. It changes something only after an update of Fen Light or for another accent colour.
# Undo: python install.py tv --set fen_light off, and install; or python3 /userdata/system/kodi-theme/fenlight/look.py undo
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0
T=${KODI_THEME:-/userdata/system/kodi-theme}
[ -f "$T/fenlight/look.py" ] && [ "$(python3 "$T/forest_settings.py" get fen_light 2>/dev/null)" = on ] || exit 0
KODI_DIR=${KODI_DIR:-/userdata/system/.kodi} python3 "$T/fenlight/look.py" apply
exit 0
