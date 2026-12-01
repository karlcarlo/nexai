# 主题字体加载：优先 LVGL binfont（中日韩字形），失败则回落到内置 Montserrat
# 字体文件由 tools/make_fonts.sh 用 lv_font_conv 生成。

import lvgl as lv
import os

_cache = {}


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False
FONT_DIR = "assets/fonts/"

_FALLBACK = {
    14: "font_montserrat_14",
    16: "font_montserrat_16",
    24: "font_montserrat_24",
}


def _fallback(size):
    # 取不超过 size 的最大内置字号
    best = 14
    for s in (14, 16, 24):
        if s <= size:
            best = s
    return getattr(lv, _FALLBACK[best])


def font(size):
    if size in _cache:
        return _cache[size]

    path = "S:" + os.getcwd() + "/" + FONT_DIR + "nexai_%d.bin" % size
    f = None
    if _exists(FONT_DIR + "nexai_%d.bin" % size):
        try:
            f = lv.binfont_create(path)
        except Exception as e:
            print("binfont load failed:", path, e)
            f = None
    if f is None:
        f = _fallback(size)
    _cache[size] = f
    return f


def mont(size):
    """内置 Montserrat，用于数字/英文，观感比黑体更利落。"""
    return getattr(lv, "font_montserrat_%d" % size)


def preload(sizes=(14, 16, 24, 48)):
    for s in sizes:
        font(s)
