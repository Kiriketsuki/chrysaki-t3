#!/usr/bin/env bash
# Installs or removes the Padoru song watcher as a systemd user service.
#
# Usage:
#   scripts/padoru-song/install.sh              Install and start the service.
#   scripts/padoru-song/install.sh --uninstall  Stop the service and remove every file it installed.
#
# The install copies the watcher and the song out of this checkout, so a branch
# switch or a deleted worktree does not break the service.

set -eu

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
UNIT_NAME="chrysaki-padoru-song.service"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
UNIT="$UNIT_DIR/$UNIT_NAME"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/chrysaki-t3/padoru-song"
CLIP_SRC="$ROOT/local-art/padoru/padoru-song.ogg"

do_uninstall() {
  systemctl --user disable --now "$UNIT_NAME" 2>/dev/null || true
  rm -f "$UNIT"
  systemctl --user daemon-reload
  rm -rf "$DATA_DIR"
  echo "Removed $UNIT and $DATA_DIR."
  echo "The off switch folder ${XDG_CONFIG_HOME:-$HOME/.config}/chrysaki-t3/padoru-song stays. Delete it by hand if you want."
}

do_install() {
  mkdir -p "$DATA_DIR" "$UNIT_DIR"
  install -m 0755 "$HERE/padoru-song.sh" "$DATA_DIR/padoru-song.sh"
  install -m 0644 "$HERE/app-theme.py" "$DATA_DIR/app-theme.py"
  install -m 0644 "$HERE/focus.py" "$DATA_DIR/focus.py"
  if [[ -f "$CLIP_SRC" ]]; then
    install -m 0644 "$CLIP_SRC" "$DATA_DIR/padoru-song.ogg"
  else
    echo "No song at $CLIP_SRC. The service runs and stays silent until the song is at $DATA_DIR/padoru-song.ogg."
  fi
  cat > "$UNIT" <<EOF
[Unit]
Description=Chrysaki T3: play the Padoru song when a T3 Code agent turn starts
After=pipewire.service pipewire-pulse.service

[Service]
ExecStart=$DATA_DIR/padoru-song.sh watch
Environment=PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin
# The watcher exits 0 when tail stops, so restart on any exit.
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable "$UNIT_NAME"
  systemctl --user restart "$UNIT_NAME"
  echo "Installed $UNIT_NAME. Remove it with: $0 --uninstall"
}

case "${1:-}" in
  --uninstall) do_uninstall ;;
  "") do_install ;;
  *) echo "usage: $0 [--uninstall]" >&2; exit 2 ;;
esac
