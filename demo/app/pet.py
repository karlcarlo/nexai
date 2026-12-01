# 桌宠本体：机械感头部 + 会眨眼/会跟随心情的眼睛。
# 全部用基础图元拼，不依赖图片资源。

import lvgl as lv

from app import kit, fonts

MOODS = [
    "我在听 · 叫「小智小智」",
    "今天也要加油哦",
    "已联网 · 天气已更新",
    "鼻子有点痒",
    "可以摸我一下吗",
]


class Pet:
    def __init__(self, app, parent, cx, top, mood_label=None):
        self.app = app
        self.th = app.theme
        th = self.th
        self.cx = cx
        self.top = top
        self.mood_label = mood_label
        self.mood_i = 0

        hw, hh = 150, 132
        hx = cx - hw // 2
        self.h = kit.box(parent, hx, top, hw, hh, th.panel2, radius=34,
                         border=2, border_color=th.line)

        # 顶部天线 + 呼吸灯
        kit.vline(parent, cx, top - 22, 22, th.line)
        self.led = kit.dot(parent, cx - 6, top - 34, 12, th.accent2)
        self.led.set_style_shadow_width(12, 0)
        self.led.set_style_shadow_color(kit.c(th.accent2), 0)
        self.led.set_style_shadow_opa(120, 0)

        # 面罩
        kit.box(parent, hx + 12, top + 22, hw - 24, 88, th.bg, radius=24)

        # 眼睛（可整体压扁做眨眼）
        self.eye_w = 26
        self.eye_h = 44
        self.eye_cy = top + 66
        self.eye_l = kit.box(parent, cx - 42 - 13, self.eye_cy - self.eye_h // 2,
                             self.eye_w, self.eye_h, th.accent2, radius=10)
        self.eye_r = kit.box(parent, cx + 42 - 13, self.eye_cy - self.eye_h // 2,
                             self.eye_w, self.eye_h, th.accent2, radius=10)

        # 嘴
        self.mouth = kit.box(parent, cx - 12, top + 108, 24, 4, th.accent, radius=2)

        # 眨眼状态机
        self._blink_t = 0
        self._next_blink = 2600
        self._blink_step = 0
        self._bounce = 0
        self._led_t = 0

        app.tick_cbs.append(self.tick)

    # ---------- 动画 ----------

    def tick(self, dt):
        self._blink_t += dt
        self._led_t += dt

        # 呼吸灯
        if self._led_t >= 60:
            self._led_t = 0
            self.led.set_style_shadow_opa(90, 0)

        if self._blink_step:
            self._blink_step -= 1
            k = abs(self._blink_step - 3)  # 3->0->3 三角波
            h = 6 + (self.eye_h - 6) * k // 3
            self._set_eye_h(h)
        elif self._blink_t > self._next_blink:
            self._blink_t = 0
            self._next_blink = 3000 + (self._led_t % 2000)
            self._blink_step = 6

        if self._bounce:
            self._bounce -= 1
            dy = -8 if self._bounce > 6 else 8 - (self._bounce * 2)
            self.h.set_style_translate_y(dy, 0)

    def _set_eye_h(self, h):
        y = self.eye_cy - h // 2
        for e in (self.eye_l, self.eye_r):
            e.set_height(h)
            e.set_y(y)

    # ---------- 交互 ----------

    def poke(self):
        self._bounce = 12
        self._blink_step = 6
        self.mood_i = (self.mood_i + 1) % len(MOODS)
        if self.mood_label is not None:
            self.mood_label.set_text(MOODS[self.mood_i])
