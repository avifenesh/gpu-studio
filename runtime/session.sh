#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT=${STUDIO_HOME:?Run setup first}
export NODE_PATH="$ROOT/tools/js/node_modules"
export STUDIO_CHROME=/usr/bin/chromium
export XDG_RUNTIME_DIR="$ROOT/run"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
export XDG_CURRENT_DESKTOP=Openbox
pulseaudio --start --exit-idle-time=-1
if ! pactl list short sinks | awk '$2=="studio"{found=1} END{exit !found}'; then
    pactl load-module module-null-sink sink_name=studio rate=48000 channels=2
fi
pactl set-default-sink studio
openbox --sm-disable >"$ROOT/logs/openbox.log" 2>&1 &
tint2 >"$ROOT/logs/tint2.log" 2>&1 &
x11vnc -display "$DISPLAY" -listen 127.0.0.1 -no6 -rfbport 5991 -forever -shared -nopw -noxdamage -noxrecord >"$ROOT/logs/vnc.log" 2>&1 &
vnc=$!
"$ROOT/venv/bin/python" "$ROOT/comfy/main.py" --listen 127.0.0.1 --port 8188 --offline \
    --disable-metadata --disable-all-custom-nodes --base-directory "$ROOT" >"$ROOT/logs/comfy.log" 2>&1 &
comfy=$!
"$ROOT/venv/bin/python" server_studio.py &
web=$!
trap 'kill "$comfy" "$web" "$vnc" 2>/dev/null || true' EXIT
wait -n "$comfy" "$web" "$vnc"
