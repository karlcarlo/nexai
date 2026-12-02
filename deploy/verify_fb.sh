#!/usr/bin/env bash
# 在真机上验证一帧：停桌面 → fbdev 跑 demo → 抓帧 → 恢复桌面
# 用法: ./verify_fb.sh [home|tools|settings]
set -uo pipefail
PAGE="${1:-home}"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${NEXAI_BIN:-$HOME/nexai_src/ports/unix/build-lvgl/micropython}"
SHOT="/tmp/nexai_${PAGE}.raw"
LOG="/tmp/nexai_${PAGE}.log"
cd "$APP_DIR/demo"

sudo systemctl stop lightdm 2>/dev/null || true
# 解绑 fbcon，避免控制台残影盖在 fb0 上
sudo sh -c 'echo 0 > /sys/class/vtconsole/vtcon1/bind' 2>/dev/null || true
sleep 1
NEXAI_DISPLAY=fb NEXAI_PAGE="$PAGE" "$BIN" -X heapsize=16M main.py > "$LOG" 2>&1 &
PID=$!
sleep 5
dd if=/dev/fb0 of="$SHOT" bs=$((800*480*2)) count=1 status=none || true
kill $PID 2>/dev/null || true
wait $PID 2>/dev/null || true
sudo systemctl start lightdm 2>/dev/null || true

echo "--- log ---"
tail -20 "$LOG"
echo "--- shot: $SHOT ($(stat -c%s "$SHOT" 2>/dev/null || echo 0) bytes) ---"
