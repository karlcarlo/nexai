# 小智桌宠 · demo 入口
#   micropython main.py            # 自动选择 SDL / fbdev
#   NEXAI_DISPLAY=fb micropython main.py
#
# 真机上如果桌面会话占着 DRM，用 deploy/run_kiosk.sh 走纯 fbdev。

import sys
import time

sys.path.append("")
sys.path.append("vendor")

import lvgl as lv
from app import display, fonts
from app.app import App


def main():
    d = display.init()
    fonts.preload()
    app = App(d)

    # unix 移植需要一个事件循环来推进 lv_timer_handler
    try:
        from lv_utils import event_loop
        event_loop(freq=25)
        print("event loop: lv_utils/timer")
        while True:
            time.sleep_ms(500)
    except Exception as e:
        print("event loop fallback:", e)
        while True:
            lv.timer_handler()
            time.sleep_ms(8)


main()
