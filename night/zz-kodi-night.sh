#!/bin/bash
# Batocera user script: keeps the "Forest night" colours (kodi-night.sh) after the other theme scripts have run.
# Does nothing unless Forest night is applied. Named zz- so it runs last.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
T=${KODI_THEME:-/userdata/system/kodi-theme}
# what you chose that has to be in files of Kodi and its add-ons: clock, temperature, sounds, text size, motion, English, a notice; and the menus the settings page left to do
[ -f "$T/forest_start.py" ] && python3 "$T/forest_start.py" "${KODI_DIR:-/userdata/system/.kodi}" "$T"
bash "$T/kodi-night.sh" "${KODI_DIR:-/userdata/system/.kodi}" "$T" refresh
exit 0
