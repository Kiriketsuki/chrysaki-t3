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
# Focus: the song plays only for a turn in the chat that the desktop app shows.
# focus.py links the turn start to its thread id through the trace, and compares
# the app window title with the title of that thread. It needs Hyprland. If any
# part of the check fails, the song stays silent.
#
# Usage:
#   padoru-song.sh watch   Follow the trace file and play on each turn start.
#   padoru-song.sh play [THREAD]
#                          Run the same checks as one turn start, once. With a
#                          thread id, the focus check also runs. Without one, it
#                          does not, so a manual test can play from a terminal.
#   padoru-song.sh stop    Stop the song that plays now.
#   padoru-song.sh status  Print the settings and the result of each check.
#
# Settings (environment):
#   PADORU_SONG_FILE      Audio file. Default: $DATA_DIR/padoru-song.ogg
#   PADORU_SONG_COOLDOWN  Seconds after the song ends before it can play again. Default: 10
#   PADORU_SONG_THEME     Theme id that turns the sound on. Default: chrysaki-padoru
#                         Only the theme that the desktop app shows decides. If
#                         the app storage is missing or unreadable, the sound
#                         stays silent.
#   PADORU_SONG_OFF       Set to 1 to switch the sound off.
#   PADORU_SONG_CLIENT_STORAGE  LevelDB folder of the desktop app localStorage.
#                         Default: ~/.config/t3code-v2/Local Storage/leveldb
#   PADORU_SONG_STATE_DB  T3 Code state database, for the thread titles.
#                         Default: $T3CODE_HOME/userdata/statev2.sqlite
#   PADORU_SONG_WINDOW_CLASS  Window class of the desktop app. Default: com.t3tools.T3Code
#   T3CODE_HOME           T3 Code data folder. Default: ~/.t3
#
# Off switch: the file $CONFIG_DIR/off. Create it to stop the sound, delete it
# to start the sound again. The watcher reads it at each turn start.

set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

T3_HOME="${T3CODE_HOME:-$HOME/.t3}"
TRACE="$T3_HOME/userdata/logs/server.trace.ndjson"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/chrysaki-t3/padoru-song"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/chrysaki-t3/padoru-song"
STATE_DIR="${XDG_RUNTIME_DIR:-/tmp}/chrysaki-t3-padoru-song"
SONG="${PADORU_SONG_FILE:-$DATA_DIR/padoru-song.ogg}"
COOLDOWN="${PADORU_SONG_COOLDOWN:-10}"
WANT_THEME="${PADORU_SONG_THEME:-chrysaki-padoru}"
OFF_FILE="$CONFIG_DIR/off"
PID_FILE="$STATE_DIR/player.pid"
ENDED_FILE="$STATE_DIR/ended"
LOCK_FILE="$STATE_DIR/play.lock"
CLIENT_STORAGE="${PADORU_SONG_CLIENT_STORAGE:-${XDG_CONFIG_HOME:-$HOME/.config}/t3code-v2/Local Storage/leveldb}"
# A span older than this is a replay of an old line, for example after the
# trace file rotates. The watcher ignores it.
MAX_AGE_S=15
SPAN='"name":"ProviderTurnAnalytics.runStarted"'
# An earlier span of the same trace names the thread of the turn.
THREAD_ATTR='"orchestration_v2.thread_id"'

log() { printf 'padoru-song: %s\n' "$*"; }

# Prints the theme that the desktop app shows. The app keeps its choice in
# localStorage. The saved environment theme is only a default for new clients,
# so the watcher ignores it. app-theme.py reads the LevelDB files of that
# storage and prints nothing when it cannot decide.
client_theme() {
  [[ -d "$CLIENT_STORAGE" ]] || return
  python3 -I "$HERE/app-theme.py" "$CLIENT_STORAGE" 2>/dev/null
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

# Prints the time when the last song ended, or 0. An empty or corrupt file
# counts as 0, so a bad file cannot break the cooldown arithmetic.
ended_at() {
  local value
  value=$(cat "$ENDED_FILE" 2>/dev/null)
  [[ "$value" =~ ^[0-9]+$ ]] || value=0
  echo "$value"
}

switched_off() {
  [[ "${PADORU_SONG_OFF:-0}" == "1" || -e "$OFF_FILE" ]]
}

# Runs every check for one turn start. The optional argument is the thread id
# of the turn, or "-" when the trace named none. Logs the reason when it skips.
try_play() {
  local thread="${1:-}" now ended theme bin reason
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
  ended=$(ended_at)
  if (( now - ended < COOLDOWN )); then
    log "skipped: cooldown ($(( COOLDOWN - (now - ended) ))s left)"; return
  fi
  # Only the app theme decides. A missing or unreadable app storage prints
  # nothing, so the watcher stays silent.
  theme=$(client_theme)
  if [[ "$theme" != "$WANT_THEME" ]]; then
    log "skipped: app shows '${theme:-unknown}'"; return
  fi
  # The focus check runs last of the cheap checks, because it calls hyprctl and
  # reads the state database.
  if [[ "$thread" == "-" ]]; then
    log "skipped: the trace named no thread for the turn"; return
  fi
  if [[ -n "$thread" ]] && ! reason=$(python3 -I "$HERE/focus.py" check "$thread" 2>/dev/null); then
    log "skipped: ${reason:-focus check failed}"; return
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
  # Another process can end a song between the first cooldown check and the
  # lock, so check the cooldown again while this process holds the lock.
  ended=$(ended_at)
  if (( $(date +%s) - ended < COOLDOWN )); then
    exec 9>&-
    log "skipped: cooldown"; return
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

watch() {
  log "watching $TRACE"
  # -F follows the file across rotation. -n0 skips the lines that exist now.
  # focus.py prints "<age in seconds> <thread id>" for each turn start.
  tail -n0 -F "$TRACE" 2>/dev/null \
    | grep --line-buffered -F -e "$SPAN" -e "$THREAD_ATTR" \
    | python3 -u -I "$HERE/focus.py" filter \
    | while read -r age thread; do
      if [[ ! "$age" =~ ^[0-9]+$ ]] || (( age > MAX_AGE_S )); then
        continue
      fi
      # An empty thread id would skip the focus check, which only a manual
      # play may do. A turn start without an id stays silent.
      try_play "${thread:--}"
    done
}

status() {
  local pid app window
  pid=$(playing_pid)
  echo "trace:    $TRACE $([[ -f "$TRACE" ]] && echo '(found)' || echo '(missing)')"
  echo "song:     $SONG $([[ -f "$SONG" ]] && echo '(found)' || echo '(missing)')"
  echo "player:   $(player)${pid:+, playing now as pid $pid}"
  if [[ -d "$CLIENT_STORAGE" ]]; then
    app=$(client_theme)
    echo "app:      ${app:-unreadable, so the sound stays silent} (from $CLIENT_STORAGE)"
  else
    echo "app:      no app storage at $CLIENT_STORAGE, so the sound stays silent"
  fi
  echo "theme:    the sound plays while the app shows $WANT_THEME"
  if window=$(python3 -I "$HERE/focus.py" window 2>/dev/null); then
    echo "focus:    the app shows '$window'. A turn in that chat plays the sound"
  else
    echo "focus:    ${window:-no app window}, so the sound stays silent"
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
  play) try_play "${2:-}" ;;
  stop) stop ;;
  status) status ;;
  *) echo "usage: $0 [watch|play [THREAD]|stop|status]" >&2; exit 2 ;;
esac
