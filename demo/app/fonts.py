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


def _load(prefix, size):
    key = (prefix, size)
    if key in _cache:
        return _cache[key]
    name = "%s_%d.bin" % (prefix, size)
    path = "S:" + os.getcwd() + "/" + FONT_DIR + name
    f = None
    if _exists(FONT_DIR + name):
        try:
            f = lv.binfont_create(path)
        except Exception as e:
            print("binfont load failed:", path, e)
            f = None
    if f is None:
        f = _fallback(size)
    _cache[key] = f
    return f


def font(size):
    """正文字重（黑体）。"""
    return _load("nexai", size)


def med(size):
    """中黑字重（Noto Sans SC Medium 实例），用于标题。"""
    return _load("nexaib", size)


def content(size=16):
    """消息正文用的大字符集字体（GB2312 一/二级 6763 字），可显示任意推送内容。"""
    return _load("content", size)


def mont(size):
    """内置 Montserrat，用于数字/英文，观感比黑体更利落。"""
    return getattr(lv, "font_montserrat_%d" % size)


def preload(sizes=(14, 16)):
    for s in sizes:
        font(s)
    for s in (16, 24):
        med(s)
