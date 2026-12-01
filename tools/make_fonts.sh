#!/usr/bin/env bash
# 按 tools/charset.txt 生成 LVGL binfont 子集字体。
# 用法: ./tools/make_fonts.sh [字体文件路径]
# 依赖: npm i -g lv_font_conv
set -euo pipefail
cd "$(dirname "$0")/.."

FONT="${1:-${NEXAI_FONT:-/mnt/c/Windows/Fonts/simhei.ttf}}"
[ -f "$FONT" ] || { echo "字体不存在: $FONT"; exit 1; }
command -v lv_font_conv >/dev/null || { echo "缺少 lv_font_conv: npm i -g lv_font_conv"; exit 1; }

SYMS="$(tr -d '\n' < tools/charset.txt)"
mkdir -p demo/assets/fonts
for s in 14 16 24 48; do
  lv_font_conv --font "$FONT" --size "$s" --bpp 4 --format bin --no-compress \
    --symbols "$SYMS" -o "demo/assets/fonts/nexai_$s.bin"
  echo "  -> demo/assets/fonts/nexai_$s.bin"
done
ls -la demo/assets/fonts
