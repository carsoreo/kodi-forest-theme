#!/bin/bash
# Batocera user script: fixes TMDb Helper 6.15.x's Trakt sync after Trakt's API change.
# 1. Trakt returns sync lists (watched, collection, ratings...) 100 items per page, so TMDb Helper
#    only saw the first 100 watched movies. It now reads every page.
# 2. "Watched shows" no longer lists seasons/episodes, so every show had no watched episodes
#    (wrong watched icons on shows, and the next-episodes list crashed comparing a number to None).
#    The episodes are now rebuilt from sync/history/episodes.
# 3. The in-progress check treats a missing episode count as 0 instead of crashing.
# Licence: GPL 3.0, as TMDb Helper by jurialmunkey, whose code is in here and is changed (licences/GPL-3.0.txt, NOTICE.md).
# Runs at every start of Kodi, so it re-applies after a TMDb Helper update (and skips if the code changed).
# Undo: delete this script, restore datatype.py.pre-pages and datasync.py.pre-guard next to the originals.
[ "$1 $2" = "gameStart kodi" ] || [ "$1" = "manual" ] || exit 0          # not before a game: that would start later for nothing
D=${KODI_DIR:-/userdata/system/.kodi}/addons/plugin.video.themoviedb.helper/resources/tmdbhelper/lib/api/trakt/sync
F=$D/datatype.py
G=$D/datasync.py
MARK="forest-bloom-tmdbh-pages v3"
# a copy that is there whole or not at all, and on the drive before it counts: a saved original, and one going back.
# Never an empty file: a power cut can leave one, and put back it would pass for the skin's own
whole() { [ -s "$1" ] && cp -a "$1" "$2.new" && { sync "$2.new" 2>/dev/null; [ -s "$2.new" ]; } && mv -f "$2.new" "$2"; }
# one script at a time: the installer's steps can run beside a start of Kodi. The lock is on the open folder (descriptor 9),
# so it ends with the script, also a killed one; a script started from this one has it already. Busy for 10 s: change nothing
lock() {
  command -v flock >/dev/null || return 0
  [ /proc/self/fd/9 -ef "$1" ] || exec 9<"$1" || return 0
  local e w=10 busy=${TMPDIR:-/tmp}/forest-lock-busy
  [ "$(find "$busy" -mmin -1 2>/dev/null)" ] && w=1      # another script of this start has waited already
  e=$(timeout $w flock 9 2>&1) || [ "$e" ] || { touch "$busy"; echo "${0##*/}: another script is changing these files, nothing done"; return 1; }
}
[ -f "$F" ] && [ -f "$G" ] || exit 0
lock "${KODI_DIR:-/userdata/system/.kodi}/addons" || exit 1
# done when both have it and both are still Python: one that was cut short behind its mark starts again from its original
grep -qF "$MARK" "$F" && grep -qF "$MARK" "$G" && python3 -c 'import ast, sys
for p in sys.argv[1:]: ast.parse(open(p, encoding="utf-8").read())' "$F" "$G" 2>/dev/null && exit 0
# an older version of this patch: start again from the saved originals
lost() { echo "tmdbh-trakt-pages-fix: $1 holds an older or half-done fix and its saved original is gone: install TMDb Helper again, then run the installer"; exit 1; }
if grep -qF "forest-bloom-tmdbh-pages" "$F"; then [ -f "$F.pre-pages" ] && whole "$F.pre-pages" "$F" || lost "$F"; fi
if grep -qF "forest-bloom-tmdbh-pages" "$G"; then [ -f "$G.pre-guard" ] && whole "$G.pre-guard" "$G" || lost "$G"; fi
# a file that was cut short must not be saved as the original
python3 -c 'import ast, sys
for p in sys.argv[1:]: ast.parse(open(p, encoding="utf-8").read())' "$F" "$G" 2>/dev/null || { echo "tmdbh-trakt-pages-fix: $F or $G is not valid Python, left as it is"; exit 0; }
whole "$F" "$F.pre-pages"
whole "$G" "$G.pre-guard"
python3 - "$F" "$G" "$MARK" <<'PY'
import sys
path, gpath, mark = sys.argv[1], sys.argv[2], sys.argv[3]
def save(path, text, newline=None):      # whole or not at all: a power cut or a kill must not leave Kodi half a file
    import os, shutil
    with open(path + ".new", "w", encoding="utf-8", newline=newline) as f: f.write(text); f.flush(); os.fsync(f.fileno())
    if os.path.exists(path): shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)

def patch(p, old_lines, new_code):
    src = open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in src else "\n"
    old = nl.join(old_lines) + nl
    if src.count(old) != 1:
        sys.exit("tmdbh-trakt-pages-fix: anchor not found in %s (TMDb Helper changed), not patching" % p)
    save(p, src.replace(old, new_code.replace("\n", nl)), "")

patch(path, [
    "    def get_response_sync(self, *args, **kwargs):",
    "        path = self.trakt_api.get_request_url(*args, **kwargs)",
    "        data = self.trakt_api.get_api_request(path, headers=self.trakt_api.headers)",
    "        if data is None:",
    "            return",
    "        try:",
    "            return data.json()",
    "        except ValueError:",
    "            return",
    "        except AttributeError:",
    "            return",
], '''    def get_response_sync(self, *args, **kwargs):  # %s
        # Trakt pages sync lists; any failed page returns None so the cache is kept.
        # Callers that set their own limit or page get one request, as before.
        paged = 'limit' not in kwargs and 'page' not in kwargs
        items, page, pages = [], 1, 1
        while page <= pages:
            params = dict(kwargs, page=page, limit=250) if paged else kwargs
            path = self.trakt_api.get_request_url(*args, **params)
            data = self.trakt_api.get_api_request(path, headers=self.trakt_api.headers)
            if data is None:
                return
            try:
                meta = data.json()
            except (ValueError, AttributeError):
                return
            if not paged or not isinstance(meta, list):
                return meta if page == 1 else None
            items += meta
            try:
                pages = int(data.headers.get('X-Pagination-Page-Count') or 1)
            except (ValueError, TypeError, AttributeError):
                pages = 1
            page += 1
        if args[:3] == ('sync', 'watched', 'shows') and items and not any(i.get('seasons') for i in items):
            return self.add_watched_seasons(items)
        return items

    def add_watched_seasons(self, shows):
        # Trakt's watched shows no longer list episodes: rebuild them from the watch history.
        history = self.get_response_sync('sync', 'history', 'episodes')
        if history is None:
            return
        eps = {}
        for h in history:
            try:
                key = (h['show']['ids']['trakt'], h['episode']['season'], h['episode']['number'])
                watched_at = h['watched_at']
            except (KeyError, TypeError):
                continue
            ep = eps.setdefault(key, {'number': key[2], 'plays': 0, 'last_watched_at': watched_at})
            ep['plays'] += 1
            if watched_at > ep['last_watched_at']:
                ep['last_watched_at'] = watched_at
        seasons = {}
        for (trakt_id, season, _), ep in eps.items():
            seasons.setdefault(trakt_id, {}).setdefault(season, []).append(ep)
        for show in shows:
            try:
                found = seasons.get(show['show']['ids']['trakt']) or {}
            except (KeyError, TypeError):
                continue
            show['seasons'] = [
                {'number': n, 'episodes': sorted(e, key=lambda x: x['number'])}
                for n, e in sorted(found.items())]
        return shows
''' % mark)

patch(gpath, [
    "    def is_inprogress_show(self, tmdb_id, aired_episodes, watched_episodes):",
    "        if aired_episodes <= watched_episodes:",
], '''    def is_inprogress_show(self, tmdb_id, aired_episodes, watched_episodes):  # %s
        if (aired_episodes or 0) <= (watched_episodes or 0):
''' % mark)
PY
[ $? -eq 0 ] || { whole "$F.pre-pages" "$F"; whole "$G.pre-guard" "$G"; exit 0; }
python3 -m py_compile "$F" "$G" || { whole "$F.pre-pages" "$F"; whole "$G.pre-guard" "$G"; echo "tmdbh-trakt-pages-fix: compile failed, restored originals"; }
