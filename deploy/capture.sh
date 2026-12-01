#!/usr/bin/env bash
# 抓取当前 /dev/fb0 一帧为 raw RGB565（800x480x2 字节），在本机用 ffmpeg 转 PNG
set -euo pipefail
OUT="${1:-/tmp/nexai_fb.raw}"
dd if=/dev/fb0 of="$OUT" bs=$((800 * 480 * 2)) count=1 status=none
echo "$OUT"
