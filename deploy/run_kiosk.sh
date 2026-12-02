#!/usr/bin/env bash
# 纯 kiosk：停掉桌面会话，直接写 /dev/fb0（需要 sudo 停 lightdm）
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${NEXAI_BIN:-$HOME/nexai_src/ports/unix/build-lvgl/micropython}"
cd "$APP_DIR/demo"
[ -x "$BIN" ] || { echo "找不到 micropython: $BIN"; exit 1; }
trap 'sudo systemctl start lightdm 2>/dev/null || true' EXIT
sudo systemctl stop lightdm 2>/dev/null || true
sudo sh -c 'echo 0 > /sys/class/vtconsole/vtcon1/bind' 2>/dev/null || true
sleep 1
NEXAI_DISPLAY=fb exec "$BIN" -X heapsize=16M main.py
