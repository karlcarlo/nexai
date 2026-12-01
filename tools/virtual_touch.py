#!/usr/bin/env python3
"""创建虚拟触摸设备并注入点击，用于无人值守验证触摸链路。

用法（在树莓派上）:
    python3 tools/virtual_touch.py --wait 6 --tap 587,424 --tap 741,424

行为:
    1. 用 /dev/uinput 建一个 800x480 的绝对坐标触摸设备
    2. 打印 NODE=/dev/input/eventN  (供 NEXAI_TOUCH 使用)
    3. 等 --wait 秒（等应用起来），然后依次注入 --tap 点击
    4. --hold 秒后销毁设备
"""

import argparse
import fcntl
import glob
import os
import struct
import sys
import time

UI_DEV_SETUP = 0x405C5503
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_SET_ABSBIT = 0x40045567
UI_ABS_SETUP = 0x401C5504

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
ABS_X, ABS_Y = 0, 1
ABS_MT_POSITION_X, ABS_MT_POSITION_Y = 0x35, 0x36
BTN_TOUCH = 0x14A
SYN_REPORT = 0

EV_FMT = "llHHi"
EV_SIZE = struct.calcsize(EV_FMT)

NAME = b"nexai-virtual-touch"


def emit(fd, etype, code, value):
    os.write(fd, struct.pack(EV_FMT, 0, 0, etype, code, value))


def setup_abs(fd, code, lo, hi):
    info = struct.pack("H2xiiiiii", code, 0, lo, hi, 0, 0, 0)
    fcntl.ioctl(fd, UI_ABS_SETUP, info)


def create_device(w, h):
    if not os.path.exists("/dev/uinput"):
        sys.exit("没有 /dev/uinput，无法创建虚拟触摸设备")

    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_SYN)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_KEY)
    fcntl.ioctl(fd, UI_SET_EVBIT, EV_ABS)
    fcntl.ioctl(fd, UI_SET_KEYBIT, BTN_TOUCH)
    for code in (ABS_X, ABS_Y, ABS_MT_POSITION_X, ABS_MT_POSITION_Y):
        fcntl.ioctl(fd, UI_SET_ABSBIT, code)
    setup_abs(fd, ABS_X, 0, w - 1)
    setup_abs(fd, ABS_Y, 0, h - 1)
    setup_abs(fd, ABS_MT_POSITION_X, 0, w - 1)
    setup_abs(fd, ABS_MT_POSITION_Y, 0, h - 1)

    name = NAME + b"\0" * (80 - len(NAME))
    fcntl.ioctl(fd, UI_DEV_SETUP, struct.pack("HHHH", 0x1, 0x1, 0x1, 0x1) + name + struct.pack("I", 0))
    fcntl.ioctl(fd, UI_DEV_CREATE)
    return fd


def find_node():
    for path in sorted(glob.glob("/sys/class/input/event*/device/name")):
        try:
            if open(path).read().strip() == NAME.decode():
                return "/dev/input/" + path.split("/")[4]
        except OSError:
            continue
    return None


def tap(fd, x, y, hold=0.12):
    emit(fd, EV_ABS, ABS_MT_POSITION_X, x)
    emit(fd, EV_ABS, ABS_MT_POSITION_Y, y)
    emit(fd, EV_ABS, ABS_X, x)
    emit(fd, EV_ABS, ABS_Y, y)
    emit(fd, EV_SYN, SYN_REPORT, 0)
    emit(fd, EV_KEY, BTN_TOUCH, 1)
    emit(fd, EV_SYN, SYN_REPORT, 0)
    time.sleep(hold)
    emit(fd, EV_KEY, BTN_TOUCH, 0)
    emit(fd, EV_SYN, SYN_REPORT, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", default="800x480")
    ap.add_argument("--wait", type=float, default=5.0)
    ap.add_argument("--hold", type=float, default=0.15)
    ap.add_argument("--gap", type=float, default=0.4, help="两次点击间隔（秒）")
    ap.add_argument("--tap", action="append", default=[],
                    help="x,y 依次注入的点击")
    args = ap.parse_args()

    w, h = [int(v) for v in args.size.lower().split("x")]
    fd = create_device(w, h)
    time.sleep(0.4)
    node = find_node()
    print("NODE=%s" % node, flush=True)
    if not node:
        sys.exit("找不到虚拟设备节点")

    time.sleep(args.wait)
    for spec in args.tap:
        x, y = [int(v) for v in spec.split(",")]
        tap(fd, x, y, args.hold)
        print("TAP %d,%d" % (x, y), flush=True)
        time.sleep(args.gap)

    time.sleep(0.8)
    fcntl.ioctl(fd, UI_DEV_DESTROY)
    os.close(fd)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
