#!/usr/bin/env bash
# 在树莓派上把 demo 装成开机自启的 kiosk 服务（关闭桌面会话）
# 用法: sudo ./deploy/install_kiosk.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BIN="${NEXAI_BIN:-/home/rasp/nexai_src/ports/unix/build-lvgl/micropython}"
USER_NAME="${SUDO_USER:-rasp}"

[ -x "$BIN" ] || { echo "找不到 micropython: $BIN"; exit 1; }

# 关闭图形界面：省 250-300MB，并让 fb0 独占给桌宠
systemctl set-default multi-user.target
systemctl disable --now lightdm 2>/dev/null || true

cat > /etc/systemd/system/nexai-demo.service <<UNIT
[Unit]
Description=nexai desktop pet demo (LVGL fbdev kiosk)
After=systemd-user-sessions.service

[Service]
Type=simple
ExecStartPre=+/bin/sh -c 'echo 0 > /sys/class/vtconsole/vtcon1/bind 2>/dev/null || true' 
User=$USER_NAME
WorkingDirectory=$APP_DIR/demo
Environment=NEXAI_DISPLAY=fb
Environment=HOME=/home/$USER_NAME
ExecStart=$BIN -X heapsize=16M main.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now nexai-demo.service
sleep 2
systemctl --no-pager --lines=5 status nexai-demo.service || true
echo "已启用 nexai-demo.service；恢复桌面: sudo systemctl set-default graphical.target && sudo systemctl enable --now lightdm"
