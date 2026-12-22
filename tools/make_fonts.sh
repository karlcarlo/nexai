#!/usr/bin/env bash
# 按 tools/charset.txt 生成 LVGL binfont 子集字体。
# 用法: ./tools/make_fonts.sh [字体文件路径]
# 依赖: npm i -g lv_font_conv
set -euo pipefail
cd "$(dirname "$0")/.."

FONT="${1:-${NEXAI_FONT:-/mnt/c/Windows/Fonts/simhei.ttf}}"
[ -f "$FONT" ] || { echo "字体不存在: $FONT"; exit 1; }
command -v lv_font_conv >/dev/null || { echo "缺少 lv_font_conv: npm i -g lv_font_conv"; exit 1; }

FONT_MED="${2:-${NEXAI_FONT_MED:-}}"
SYMS="$(tr -d '\n' < tools/charset.txt)"
mkdir -p demo/assets/fonts
for s in 14 16; do
  lv_font_conv --font "$FONT" --size "$s" --bpp 4 --format bin --no-compress \
    --symbols "$SYMS" -o "demo/assets/fonts/nexai_$s.bin"
  echo "  -> demo/assets/fonts/nexai_$s.bin"
done

# 消息正文：GB2312 一/二级字库（6763 字 + ASCII + 标点），覆盖任意推送内容
# 注意：charset_content.txt 第一个字符是空格，别 strip 掉（否则消息里的空格会变方框）
CONTENT_SYMS="$(tr -d '\n' < tools/charset_content.txt)"
lv_font_conv --font "$FONT" --size 16 --bpp 4 --format bin --no-compress \
  --symbols "$CONTENT_SYMS" -o demo/assets/fonts/content_16.bin
echo "  -> demo/assets/fonts/content_16.bin"

# 中黑（Medium）字重：只做标题用到的 16/24
if [ -n "$FONT_MED" ] && [ -f "$FONT_MED" ]; then
  for s in 16 24; do
    lv_font_conv --font "$FONT_MED" --size "$s" --bpp 4 --format bin --no-compress \
      --symbols "$SYMS" -o "demo/assets/fonts/nexaib_$s.bin"
    echo "  -> demo/assets/fonts/nexaib_$s.bin"
  done
fi
ls -la demo/assets/fonts
