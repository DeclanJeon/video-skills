#!/bin/sh
# 매일 09:00 모델 동기화 타이머를 사용자 systemd에 등록한다. 다시 실행하면 갱신된다.
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd)
dest="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
pi_bin=$(command -v pi)
python=$(command -v python3)
"$python" -c 'import yaml'
mkdir -p "$dest"
sed -e "s#@REPO@#$repo#" -e "s#@PI_BIN@#$pi_bin#" -e "s#@NODE_DIR@#$(dirname "$pi_bin")#" -e "s#@PYTHON@#$python#" \
  "$repo/automation/video-model-sync.service" > "$dest/video-model-sync.service"
cp "$repo/automation/video-model-sync.timer" "$dest/video-model-sync.timer"
systemctl --user daemon-reload
systemctl --user enable --now video-model-sync.timer
loginctl show-user "$(id -un)" -p Linger
systemctl --user list-timers video-model-sync.timer --no-pager
