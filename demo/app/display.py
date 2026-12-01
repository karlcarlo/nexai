# 显示后端：优先 SDL 窗口（开发机/桌面会话），否则直接写 Linux framebuffer（真机 kiosk）
# 环境变量：
#   NEXAI_DISPLAY = auto | sdl | fb
#   NEXAI_FB      = 帧缓冲路径，默认 /dev/fb0
#   NEXAI_TOUCH   = 触摸设备节点，默认 /dev/input/event2

import lvgl as lv
import os

WIDTH = 800
HEIGHT = 480


def _exists(path):
    """MicroPython 的 os 没有 os.path（unix 端也一样）。"""
    try:
        os.stat(path)
        return True
    except OSError:
        return False


class Display:
    def __init__(self):
        self.mode = None
        self.disp = None
        self.indev = None
        self._keep = []
        self.touch = None


def _init_sdl(d, w, h):
    d.disp = lv.sdl_window_create(w, h)
    d._keep.append(lv.sdl_mouse_create())
    try:
        d._keep.append(lv.sdl_keyboard_create())
    except Exception:
        pass
    d.mode = "sdl"


def _init_fb(d, w, h):
    d.disp = lv.linux_fbdev_create()
    lv.linux_fbdev_set_file(d.disp, os.getenv("NEXAI_FB") or "/dev/fb0")
    d.mode = "fb"

    from app import touch as touch_mod
    dev = os.getenv("NEXAI_TOUCH") or "/dev/input/event2"
    if _exists(dev):
        d.touch = touch_mod.attach(lv, dev, w, h)
        d.indev = d.touch.indev
    else:
        print("touch device missing:", dev)


def init(w=WIDTH, h=HEIGHT):
    if not lv.is_initialized():
        lv.init()

    d = Display()
    want = (os.getenv("NEXAI_DISPLAY") or "auto").lower()

    if want in ("auto", "sdl") and hasattr(lv, "sdl_window_create"):
        try:
            _init_sdl(d, w, h)
            print("display: sdl %dx%d" % (w, h))
            return d
        except Exception as e:
            print("sdl init failed:", e)

    _init_fb(d, w, h)
    print("display: fbdev %dx%d" % (w, h))
    return d
