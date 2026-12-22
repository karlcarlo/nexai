# 小智桌宠 · demo 入口
#   micropython main.py            # 自动选择 SDL / fbdev
#   NEXAI_DISPLAY=fb micropython main.py
#
# 真机上如果桌面会话占着 DRM，用 deploy/run_kiosk.sh 走纯 fbdev。

import os
import sys
import time

sys.path.append("")
sys.path.append("vendor")

import lvgl as lv
from app import display, fonts
from app.app import App

_fs = None


def _init_fs():
    """LVGL 的文件系统：binfont 通过 'S:' 盘读取，这里用 Python 实现的 POSIX 驱动。"""
    global _fs
    import fs_driver
    _fs = lv.fs_drv_t()
    fs_driver.fs_register(_fs, "S", 4096)


def main():
    d = display.init()
    try:
        _init_fs()
    except Exception as e:
        print("fs driver init failed:", e)
    fonts.preload()
    app = App(d)

    # MQTT：接收电脑端推送（NEXAI_MQTT=0 可关闭）
    if os.getenv("NEXAI_MQTT") != "0":
        try:
            from app.mqtt_client import Bridge
            bridge = Bridge(app.push_message, on_metrics=app.on_metrics)
            app.bridge = bridge
            bridge.set_unread(app.store.unread())
            bridge.start()
        except Exception as e:
            print("mqtt init failed:", e)

    # 无 MQTT 时也能验证收消息链路：定时注入一条测试消息
    test = os.getenv("NEXAI_PUSH_TEST")
    if test:
        def _push(t):
            app.push_message({
                "id": "test-%d" % time.ticks_ms(),
                "ts": int(time.time()),
                "level": "urgent",
                "source": "system",
                "title": "测试推送",
                "body": "来自 NEXAI_PUSH_TEST 的注入",
            })
        lv.timer_create(_push, int(test), None)

    # 主循环：自己轮询 lv_timer_handler。
    # 不用 lv_utils.event_loop —— 它基于 SIGEV_SIGNAL 的 ffi 回调（lock=True），
    # 某次回调耗时超过周期时，下一个信号会重入同一把非重入锁 → pthread 自锁，
    # 界面永久卡死（2026-12-22 的事故就是这么来的）。
    print("event loop: poll")
    while True:
        lv.timer_handler()
        time.sleep_ms(10)


main()
