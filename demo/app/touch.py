# 触摸输入：直接读 evdev 的绝对坐标多点设备（ft5x06 等），注册为 LVGL pointer indev。
# MicroPython 的 os 模块没有 open/poll，这里用 ffi 直接调 libc（unix 端口内置 ffi）。
# 不依赖 LV_USE_EVDEV 编译开关，坐标映射完全可控。

import ffi
import ustruct

EV_SYN = 0
EV_KEY = 1
EV_ABS = 3

ABS_X = 0x00
ABS_Y = 0x01
ABS_MT_POSITION_X = 0x35
ABS_MT_POSITION_Y = 0x36
BTN_TOUCH = 0x14A

_SYN_REPORT = 0
_O_RDONLY = 0
_O_NONBLOCK = 0x800  # Linux 上是 04000 八进制

_FMT = "llHHi"
_EV_SIZE = ustruct.calcsize(_FMT)  # 64 位系统上为 24 字节

_libc = ffi.open("libc.so.6")
_open = _libc.func("i", "open", "si")
_read = _libc.func("i", "read", "ipi")


class Touch:
    def __init__(self, lv, dev, w, h, swap_xy=False, invert_x=False, invert_y=False):
        self.lv = lv
        self.w = w
        self.h = h
        self.swap_xy = swap_xy
        self.invert_x = invert_x
        self.invert_y = invert_y

        self.fd = _open(dev, _O_RDONLY | _O_NONBLOCK)
        if self.fd < 0:
            raise OSError("open failed: %s" % dev)

        self.buf = bytearray(_EV_SIZE * 64)
        self.raw_x = 0
        self.raw_y = 0
        self.down = False

        self.indev = lv.indev_create()
        self.indev.set_type(lv.INDEV_TYPE.POINTER)
        self.indev.set_read_cb(self._read)
        print("touch: %s" % dev)

    def _map(self):
        x, y = self.raw_x, self.raw_y
        if self.swap_xy:
            x, y = y, x
        if self.invert_x:
            x = self.w - 1 - x
        if self.invert_y:
            y = self.h - 1 - y
        if x < 0:
            x = 0
        elif x >= self.w:
            x = self.w - 1
        if y < 0:
            y = 0
        elif y >= self.h:
            y = self.h - 1
        return x, y

    def _drain(self):
        # 非阻塞读；没有数据时 read 返回 -1(EAGAIN)
        n = _read(self.fd, self.buf, len(self.buf))
        if n <= 0:
            return
        i = 0
        while i + _EV_SIZE <= n:
            _sec, _usec, typ, code, val = ustruct.unpack_from(_FMT, self.buf, i)
            i += _EV_SIZE
            if typ == EV_ABS:
                if code == ABS_MT_POSITION_X or code == ABS_X:
                    self.raw_x = val
                elif code == ABS_MT_POSITION_Y or code == ABS_Y:
                    self.raw_y = val
            elif typ == EV_KEY and code == BTN_TOUCH:
                self.down = val != 0

    def _read(self, indev, data):
        self._drain()
        x, y = self._map()
        data.point.x = x
        data.point.y = y
        data.state = self.lv.INDEV_STATE.PRESSED if self.down else self.lv.INDEV_STATE.RELEASED
        return False


def attach(lv, dev, w, h):
    return Touch(lv, dev, w, h)
