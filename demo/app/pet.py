# 桌宠本体：机械头 + 面罩扫描线 + 眼神高光 + 声波条。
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

# 声波高度表（预生成，避免每帧三角运算）
_WAVE = [
    (4, 9, 14, 20, 26, 20, 14, 9, 6, 11, 17, 23, 17, 11, 7),
    (8, 15, 22, 16, 10, 14, 21, 27, 21, 14, 10, 16, 22, 15, 8),
    (18, 24, 15, 9, 5, 8, 13, 19, 25, 19, 13, 8, 5, 9, 15),
    (6, 10, 16, 22, 28, 22, 16, 10, 6, 10, 16, 22, 16, 10, 6),
    (12, 19, 25, 19, 13, 8, 5, 9, 15, 21, 26, 20, 14, 9, 6),
]


class Pet:
    def __init__(self, app, parent, cx, top, mood_label=None, w=168, h=140):
        self.app = app
        self.th = app.theme
        th = self.th
        self.cx = cx
        self.top = top
        self.mood_label = mood_label
        self.mood_i = 0

        hx = cx - w // 2
        self.h = kit.box(parent, hx, top, w, h, th.panel_hi, radius=36,
                         border=2, border_color=th.line)

        # 面罩
        vw = w - 28
        visor = kit.box(parent, hx + 14, top + 20, vw, 92, th.bg_top, radius=22,
                        border=1, border_color=th.line_soft)
        # 扫描线
        for i in range(4):
            kit.box(visor, 8, 12 + i * 22, vw - 16, 1, th.accent2, opa=38)

        # 眼睛 + 高光
        self.eye_w = 30
        self.eye_h = 46
        self.eye_cy = top + 66
        self.eye_l = kit.box(parent, cx - 44 - 15, self.eye_cy - self.eye_h // 2,
                             self.eye_w, self.eye_h, th.accent2, radius=13)
        self.eye_r = kit.box(parent, cx + 44 - 15, self.eye_cy - self.eye_h // 2,
                             self.eye_w, self.eye_h, th.accent2, radius=13)
        self.hi_l = kit.dot(parent, cx - 44 - 8, self.eye_cy - 16, 6, th.text)
        self.hi_r = kit.dot(parent, cx + 44 - 8, self.eye_cy - 16, 6, th.text)
        for o in (self.hi_l, self.hi_r):
            o.set_style_bg_opa(150, 0)

        # 嘴
        self.mouth = kit.box(parent, cx - 15, top + 118, 30, 5, th.accent, radius=3)

        # 天线 + 呼吸灯
        kit.vline(parent, cx, top - 22, 22, th.line)
        self.led = kit.glow_dot(parent, cx - 6, top - 34, 12, th.accent2, 14, 110)

        # 声波
        self.bars = []
        bw, gap = 4, 5
        n = 15
        total = n * bw + (n - 1) * gap
        bx = cx - total // 2
        for i in range(n):
            self.bars.append(kit.box(parent, bx + i * (bw + gap), top + h + 26,
                                     bw, 6, th.accent2, radius=2))
        self.bars[7].set_style_bg_color(kit.c(th.accent), 0)

        # 动画状态
        self._blink_t = 0
        self._next_blink = 2800
        self._blink_step = 0
        self._bounce = 0
        self._wave_i = 0
        self._wave_t = 0
        self._amp = 1 << 10  # 1024 = 1.0

        app.tick_cbs.append(self.tick)

    # ---------- 动画 ----------

    def tick(self, dt):
        self._blink_t += dt
        self._wave_t += dt

        # 眨眼
        if self._blink_step:
            self._blink_step -= 1
            k = abs(self._blink_step - 3)
            self._set_eye_h(8 + (self.eye_h - 8) * k // 3)
        elif self._blink_t > self._next_blink:
            self._blink_t = 0
            self._next_blink = 3200 + (self._wave_i % 5) * 600
            self._blink_step = 6

        # 声波
        if self._wave_t >= 110:
            self._wave_t = 0
            self._wave_i = (self._wave_i + 1) % len(_WAVE)
            self._draw_wave(_WAVE[self._wave_i])

        # 触碰回弹
        if self._bounce:
            self._bounce -= 1
            dy = -9 if self._bounce > 6 else 9 - (self._bounce * 3)
            self.h.set_style_translate_y(dy, 0)

        # 呼吸灯亮度
        led_opa = 70 + (self._wave_i % 5) * 18
        self.led.set_style_shadow_opa(led_opa, 0)

    def _draw_wave(self, table):
        scale = self._amp
        base_y = self.top + 140 + 26
        for i, v in enumerate(table):
            h = (v * scale) >> 10
            if h < 4:
                h = 4
            bar = self.bars[i]
            bar.set_height(h)
            bar.set_y(base_y + (28 - h) // 2)

    def _set_eye_h(self, h):
        y = self.eye_cy - h // 2
        for e in (self.eye_l, self.eye_r):
            e.set_height(h)
            e.set_y(y)

    # ---------- 交互 ----------

    def poke(self):
        self._bounce = 12
        self._blink_step = 6
        self._amp = 1 << 11  # 声波放大一小段时间
        self.mood_i = (self.mood_i + 1) % len(MOODS)
        if self.mood_label is not None:
            self.mood_label.set_text(MOODS[self.mood_i])
        lv.timer_create(self._calm, 1400, None)

    def _calm(self, t):
        self._amp = 1 << 10
        t.delete()
