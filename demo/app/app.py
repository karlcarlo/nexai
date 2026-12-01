# 应用主干：主题状态、页面注册、导航、时钟与动画 tick 调度。

import os
import time

import lvgl as lv

from app import kit, fonts
from app.theme import THEMES, theme_by_key
from app.pages import home, tools, settings

W = 800
H = 480

NAV = [
    ("home", "对话"),
    ("music", "音乐"),
    ("photo", "相册"),
    ("tools", "工具"),
    ("settings", "设置"),
]

# 暂无实现的页面，点击后给个提示而不是死链接
STUBS = {
    "music": "音乐模块 demo 未接入",
    "photo": "相册模块 demo 未接入",
}


class App:
    def __init__(self, display):
        self.d = display
        self.theme = theme_by_key(os.getenv("NEXAI_THEME") or "classic")
        self.page = os.getenv("NEXAI_PAGE") or "home"
        if self.page not in ("home", "tools", "settings"):
            self.page = "home"
        self.screens = {}
        self.tick_cbs = []
        self.second_cbs = []
        self._clocks = []
        self._toast = None
        self._now = "--:--"
        self._tick_prev = time.ticks_ms()

        self._build_all()
        lv.screen_load(self.screens[self.page])

        self.t_second = lv.timer_create(self._on_second, 1000, None)
        self.t_tick = lv.timer_create(self._on_tick, 40, None)
        self._on_second(None)

    # ---------- 构建 ----------

    def _new_screen(self):
        scr = lv.obj()
        scr.set_style_bg_color(kit.c(self.theme.bg_top), 0)
        scr.set_style_bg_opa(lv.OPA.COVER, 0)
        scr.set_style_pad_all(0, 0)
        scr.set_style_radius(0, 0)
        scr.set_style_border_width(0, 0)
        kit.no_scroll(scr)
        return scr

    def _build_all(self):
        self.tick_cbs = []
        self.second_cbs = []
        self._clocks = []
        screens = {}
        for key in ("home", "tools", "settings"):
            screens[key] = self._new_screen()
        self.screens = screens

        home.build(self, screens["home"])
        tools.build(self, screens["tools"])
        settings.build(self, screens["settings"])

    def rebuild(self):
        old = self.screens
        self._build_all()
        lv.screen_load(self.screens[self.page])
        for s in old.values():
            try:
                s.delete()
            except Exception:
                pass

    # ---------- 导航 ----------

    def build_statusbar(self, scr):
        th = self.theme
        kit.glow_dot(scr, 22, 26, 6, th.accent2, 10, 110)
        kit.micro(scr, "NEXAI", 36, 19, th, color=th.muted)
        kit.vline(scr, 98, 23, 14, th.line)
        kit.label(scr, "小智", 108, 16, fonts.font(14), th.text)
        kit.micro(scr, "WIFI", 612, 19, th)
        kit.micro(scr, "5V", 668, 19, th)
        lbl = kit.label(scr, "--:--", 712, 17, fonts.mont(16), th.text, w=64,
                        align=lv.TEXT_ALIGN.RIGHT)
        self._clocks.append(lbl)
        kit.hline(scr, 24, 48, 752, th.line_soft)

    def build_dock(self, scr, page_key):
        """底部一条 Dock：5 个入口，当前页用 accent 淡底 + 顶部指示条。"""
        th = self.theme
        iw = 147
        kit.card(scr, 24, 392, 752, 64, th, radius=22)
        for i, (key, txt) in enumerate(NAV):
            x = 32 + i * iw
            active = key == page_key
            if active:
                kit.box(scr, x + 5, 400, iw - 10, 48, th.accent, radius=14, opa=30)
                kit.box(scr, x + iw // 2 - 18, 397, 36, 3, th.accent, radius=2)
            hit = kit.box(scr, x, 396, iw, 56, None)
            hit.add_flag(lv.obj.FLAG.CLICKABLE)
            hit.add_event_cb(lambda e, k=key: self.goto(k), lv.EVENT.CLICKED, None)
            kit.label(scr, txt, x + 5, 415, fonts.font(16),
                      th.accent if active else th.muted, w=iw - 10,
                      align=lv.TEXT_ALIGN.CENTER)

    def goto(self, key):
        if key in STUBS:
            self.toast(STUBS[key])
            return
        if key not in self.screens:
            return
        self.page = key
        lv.screen_load_anim(self.screens[key],
                            lv.SCR_LOAD_ANIM.MOVE_LEFT, 180, 0, False)

    def set_theme(self, key):
        if key == self.theme.key:
            return
        self.theme = theme_by_key(key)
        self.rebuild()

    # ---------- 提示条 ----------

    def toast(self, text, ms=1600):
        th = self.theme
        self._remove_toast()
        scr = self.screens[self.page]
        box = kit.box(scr, 0, 0, 320, 46, bg=th.panel_hi, radius=23,
                      border=1, border_color=th.line)
        kit.label(box, text, 0, 14, fonts.font(16), th.text, w=320,
                  align=lv.TEXT_ALIGN.CENTER)
        box.align(lv.ALIGN.BOTTOM_MID, 0, -84)
        self._toast = box
        lv.timer_create(self._toast_done, ms, None)

    def _toast_done(self, t):
        self._remove_toast()
        t.delete()

    def _remove_toast(self):
        if self._toast is not None:
            try:
                self._toast.delete()
            except Exception:
                pass
            self._toast = None

    # ---------- 定时器 ----------

    def _on_second(self, t):
        now = time.localtime()
        self._now = "%02d:%02d" % (now[3], now[4])
        for c in self._clocks:
            try:
                c.set_text(self._now)
            except Exception:
                pass
        for fn in list(self.second_cbs):
            fn()

    def _on_tick(self, t):
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self._tick_prev)
        self._tick_prev = now
        for fn in list(self.tick_cbs):
            fn(dt)
