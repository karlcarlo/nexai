#!/usr/bin/env bash
# 在树莓派上运行 demo（桌面会话内走 SDL，无会话则走 fbdev）
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${NEXAI_BIN:-$HOME/nexai_src/ports/unix/build-lvgl/micropython}"
cd "$APP_DIR/demo"
[ -x "$BIN" ] || { echo "找不到 micropython: $BIN"; exit 1; }
exec "$BIN" -X heapsize=16M main.py
