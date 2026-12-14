#!/usr/bin/env bash
# Plays the Padoru song when an agent turn starts in T3 Code.
#
# Trigger: the T3 Code server writes one "ProviderTurnAnalytics.runStarted" span
# to its trace file for each turn that it starts. The span comes from the
# orchestrator, not from a provider adapter, so it fires for every provider.
#
# The song is long, so a turn start never restarts it. While the song plays,
# turn starts do nothing. After the song ends, the next turn start plays it again.
#
# Usage:
#   padoru-song.sh watch   Follow the trace file and play on each turn start.
#   padoru-song.sh play    Run the same checks as one turn start, once.
#   padoru-song.sh stop    Stop the song that plays now.
#   padoru-song.sh status  Print the settings and the result of each check.
#
# Settings (environment):
#   PADORU_SONG_FILE      Audio file. Default: $DATA_DIR/padoru-song.ogg
#   PADORU_SONG_COOLDOWN  Seconds after the song ends before it can play again. Default: 10
#   PADORU_SONG_THEME     Theme id that turns the sound on. Default: chrysaki-padoru
#   PADORU_SONG_OFF       Set to 1 to switch the sound off.
#   PADORU_SONG_CLIENT_STORAGE  LevelDB folder of the desktop app localStorage.
#                         Default: ~/.config/t3code-v2/Local Storage/leveldb
#   T3CODE_HOME           T3 Code data folder. Default: ~/.t3
#
# Off switch: the file $CONFIG_DIR/off. Create it to stop the sound, delete it
# to start the sound again. The watcher reads it at each turn start.

set -u

T3_HOME="${T3CODE_HOME:-$HOME/.t3}"
TRACE="$T3_HOME/userdata/logs/server.trace.ndjson"
SETTINGS="$T3_HOME/userdata/settings.json"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/chrysaki-t3/padoru-song"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/chrysaki-t3/padoru-song"
STATE_DIR="${XDG_RUNTIME_DIR:-/tmp}/chrysaki-t3-padoru-song"
SONG="${PADORU_SONG_FILE:-$DATA_DIR/padoru-song.ogg}"
COOLDOWN="${PADORU_SONG_COOLDOWN:-10}"
WANT_THEME="${PADORU_SONG_THEME:-chrysaki-padoru}"
OFF_FILE="$CONFIG_DIR/off"
THEME_CACHE="$STATE_DIR/theme"
PID_FILE="$STATE_DIR/player.pid"
ENDED_FILE="$STATE_DIR/ended"
LOCK_FILE="$STATE_DIR/play.lock"
CLIENT_STORAGE="${PADORU_SONG_CLIENT_STORAGE:-${XDG_CONFIG_HOME:-$HOME/.config}/t3code-v2/Local Storage/leveldb}"
THEME_TTL=60
# A span older than this is a replay of an old line, for example after the
# trace file rotates. The watcher ignores it.
MAX_AGE_S=15
SPAN='"name":"ProviderTurnAnalytics.runStarted"'

log() { printf 'padoru-song: %s\n' "$*"; }

# Prints the active theme id. Caches it for THEME_TTL seconds, because
# `t3 theme show` takes about half a second. A change to the settings file
# also ends the cache, because `t3 theme set` writes the theme there.
active_theme() {
  local now age
  now=$(date +%s)
  if [[ -f "$THEME_CACHE" && ! "$SETTINGS" -nt "$THEME_CACHE" ]]; then
    age=$(( now - $(stat -c %Y "$THEME_CACHE") ))
    if (( age < THEME_TTL )); then
      cat "$THEME_CACHE"
      return
    fi
  fi
  local out id
  out=$(timeout 5 t3 theme show 2>/dev/null) || { echo ""; return; }
  id=$(printf '%s\n' "$out" | sed -n 's/^Environment theme: "\([^"]*\)".*/\1/p' | head -n1)
  mkdir -p "$STATE_DIR"
  printf '%s' "$id" > "$THEME_CACHE"
  printf '%s' "$id"
}

# Prints the theme that the desktop app shows. The environment theme is only a
# default: each client keeps its own choice in the localStorage key
# t3code:theme-halves:v1, for example {"dark":"chrysaki-night-glass"}.
# Chromium keeps localStorage in LevelDB. The .log file holds the newest writes,
# and a table with a higher number is newer than one with a lower number. The
# first match in that order is the current value. Prints nothing if no file
# holds the key.
client_theme() {
  local f value
  [[ -d "$CLIENT_STORAGE" ]] || return
  while IFS= read -r f; do
    value=$(strings -n 8 "$f" 2>/dev/null | grep -A1 -F 't3code:theme-halves:v1' \
      | sed -n 's/.*"dark":"\([^"]*\)".*/\1/p' | tail -n1)
    if [[ -n "$value" ]]; then
      printf '%s' "$value"
      return
    fi
  done < <(ls -1 "$CLIENT_STORAGE"/*.log "$CLIENT_STORAGE"/*.ldb 2>/dev/null \
    | awk -F/ '{n=$NF; sub(/\..*/, "", n); print (($NF ~ /\.log$/) ? 1 : 0), n, $0}' \
    | sort -k1,1nr -k2,2nr | cut -d' ' -f3-)
}

player() {
  if command -v pw-play >/dev/null 2>&1; then
    echo pw-play
  elif command -v paplay >/dev/null 2>&1; then
    echo paplay
  fi
}

# Prints the pid of the player that plays the song now, or nothing.
playing_pid() {
  local pid comm
  [[ -f "$PID_FILE" ]] || return
  pid=$(cat "$PID_FILE")
  comm=$(cat "/proc/$pid/comm" 2>/dev/null) || return
  [[ "$comm" == "pw-play" || "$comm" == "paplay" ]] && echo "$pid"
}

switched_off() {
  [[ "${PADORU_SONG_OFF:-0}" == "1" || -e "$OFF_FILE" ]]
}

# Runs every check for one turn start. Logs the reason when it skips.
try_play() {
  local now ended theme bin
  if switched_off; then
    log "skipped: switched off"; return
  fi
  if [[ ! -f "$SONG" ]]; then
    log "skipped: no song at $SONG"; return
  fi
  if [[ -n "$(playing_pid)" ]]; then
    log "skipped: song still playing"; return
  fi
  now=$(date +%s)
  ended=$(cat "$ENDED_FILE" 2>/dev/null || echo 0)
  if (( now - ended < COOLDOWN )); then
    log "skipped: cooldown ($(( COOLDOWN - (now - ended) ))s left)"; return
  fi
  theme=$(active_theme)
  if [[ "$theme" != "$WANT_THEME" ]]; then
    log "skipped: theme is '${theme:-unknown}'"; return
  fi
  # The environment theme is a default. Each client can show another theme, so
  # the theme that the desktop app shows must also match. If the app storage
  # exists but holds no readable theme, the watcher stays silent.
  if [[ -d "$CLIENT_STORAGE" ]]; then
    theme=$(client_theme)
    if [[ "$theme" != "$WANT_THEME" ]]; then
      log "skipped: app shows '${theme:-unknown}'"; return
    fi
  fi
  bin=$(player)
  if [[ -z "$bin" ]]; then
    log "skipped: no pw-play or paplay"; return
  fi
  mkdir -p "$STATE_DIR"
  # The lock makes the check and the start one step. This process takes the
  # lock before the fork, and the subshell and the player inherit it. The lock
  # ends only when the song ends, so a second turn start cannot play a copy.
  exec 9>"$LOCK_FILE"
  if ! flock -n 9; then
    exec 9>&-
    log "skipped: song still playing"; return
  fi
  # The subshell waits for the player, then records the end time for the
  # cooldown. The pid file names the player itself, so `stop` can kill it.
  (
    "$bin" "$SONG" >/dev/null 2>&1 &
    echo $! > "$PID_FILE"
    wait
    date +%s > "$ENDED_FILE"
    rm -f "$PID_FILE"
  ) &
  exec 9>&-
  log "played with $bin"
}

stop() {
  local pid
  pid=$(playing_pid)
  if [[ -z "$pid" ]]; then
    log "nothing plays"; return
  fi
  kill "$pid"
  log "stopped player $pid"
}

# Prints the age in seconds of the span in one trace line, or 0 if the line
# has no start time.
span_age() {
  local start_ns
  start_ns=$(printf '%s' "$1" | sed -n 's/.*"startTimeUnixNano":"\([0-9]*\)".*/\1/p')
  [[ -z "$start_ns" ]] && { echo 0; return; }
  echo $(( $(date +%s) - start_ns / 1000000000 ))
}

watch() {
  log "watching $TRACE"
  # -F follows the file across rotation. -n0 skips the lines that exist now.
  tail -n0 -F "$TRACE" 2>/dev/null | grep --line-buffered -F "$SPAN" | while IFS= read -r line; do
    if (( $(span_age "$line") > MAX_AGE_S )); then
      continue
    fi
    try_play
  done
}

status() {
  local pid
  pid=$(playing_pid)
  echo "trace:    $TRACE $([[ -f "$TRACE" ]] && echo '(found)' || echo '(missing)')"
  echo "song:     $SONG $([[ -f "$SONG" ]] && echo '(found)' || echo '(missing)')"
  echo "player:   $(player)${pid:+, playing now as pid $pid}"
  echo "theme:    $(active_theme) (sound plays with $WANT_THEME)"
  if [[ -d "$CLIENT_STORAGE" ]]; then
    echo "app:      $(client_theme) (from $CLIENT_STORAGE)"
  else
    echo "app:      no desktop app storage, the environment theme decides"
  fi
  echo "cooldown: ${COOLDOWN}s after the song ends"
  if switched_off; then
    echo "switch:   off"
  else
    echo "switch:   on (create $OFF_FILE to switch off)"
  fi
}

case "${1:-watch}" in
  watch) watch ;;
  play) try_play ;;
  stop) stop ;;
  status) status ;;
  *) echo "usage: $0 [watch|play|stop|status]" >&2; exit 2 ;;
esac
