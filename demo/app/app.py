# 应用主干：状态、主题、页面注册、导航 Dock、时钟与动画调度。

import os
import time

import lvgl as lv

from app import kit, fonts, icons
from app import messages as msgstore
from app.history import History
from app.state import State
from app.theme import THEMES, theme_by_key
from app.pages import home, tools, settings

W = 800
H = 480

NAV = [
    ("home", "对话"),
    ("messages", "消息"),
    ("dash", "仪表"),
    ("tools", "工具"),
    ("settings", "设置"),
]

# 暂无实现的页面，点击后给个提示而不是死链接
STUBS = {}

# 心跳文件：外部看门狗（deploy/nexai-watchdog.sh）靠它的 mtime 判断 UI 是否还在跑
HEARTBEAT = os.getenv("NEXAI_HEARTBEAT") or "/run/nexai/heartbeat"


class App:
    def __init__(self, display):
        self.d = display
        self.st = State()
        self.theme = theme_by_key(self.st.theme_key)
        self.page = self.st.page
        self.screens = {}
        self.tick_cbs = []
        self.second_cbs = []
        self._clocks = []
        self._wifi_bars = []
        self._power = []
        self._toast = None
        self._now = "--:--"
        self._tick_prev = time.ticks_ms()

        # 消息：存储 + 工作线程投递队列 + 角标引用
        self.store = msgstore.Store()
        self._pending = []
        self._badges = []
        self.msg_refresh = None
        self.metrics = None
        self.metrics_refresh = None
        self.history = History()
        self.pet = None
        self.bridge = None
        self._store_dirty = False
        self._store_last_save = 0.0
        if os.getenv("NEXAI_DEMO_MSGS") and not self.store.items:
            self._seed_demo_messages()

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
        self._wifi_bars = []
        self._badges = []
        screens = {}
        for key in ("home", "messages", "dash", "tools", "settings"):
            screens[key] = self._new_screen()
        self.screens = screens

        home.build(self, screens["home"])
        from app.pages import messages as messages_page
        from app.pages import dash as dash_page
        messages_page.build(self, screens["messages"])
        dash_page.build(self, screens["dash"])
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

    # ---------- 状态栏 ----------

    def build_statusbar(self, scr):
        th = self.theme
        kit.glow_dot(scr, 22, 26, 6, th.accent2, 10, 110)
        kit.micro(scr, "NEXAI", 36, 19, th, color=th.muted)
        kit.vline(scr, 98, 23, 14, th.line)
        kit.label(scr, "小智", 108, 16, fonts.font(14), th.text)

        # WiFi 信号格（真实读取 /proc/net/wireless）
        bars = []
        n = self.st.wifi["bars"]
        if n < 0:
            n = 0
        for i in range(4):
            h = 3 + i * 3
            bars.append(kit.box(scr, 604 + i * 5, 38 - h, 3, h,
                                th.accent2 if i < n else th.line, radius=1))
        self._wifi_bars.append(bars)

        # 电源：市电 / 电池
        pw = self.st.power
        icons.power(scr, 636, 24, th.text, th.line,
                    None if pw["src"] == "mains" else pw["pct"])

        lbl = kit.label(scr, "--:--", 700, 17, fonts.mont(16), th.text, w=76,
                        align=lv.TEXT_ALIGN.RIGHT)
        self._clocks.append(lbl)
        kit.hline(scr, 24, 48, 752, th.line_soft)

    # ---------- Dock ----------

    def build_dock(self, scr, page_key):
        th = self.theme
        iw = 147
        kit.card(scr, 24, 392, 752, 64, th, radius=22)
        for i, (key, txt) in enumerate(NAV):
            x = 32 + i * iw
            active = key == page_key
            fg = th.accent if active else th.muted

            item = kit.box(scr, x + 5, 400, iw - 10, 48,
                           th.accent if active else None, radius=14,
                           opa=30 if active else lv.OPA.COVER)
            item.add_flag(lv.obj.FLAG.CLICKABLE)
            item.add_event_cb(lambda e, k=key: self.goto(k), lv.EVENT.CLICKED, None)
            # 按压反馈：亮度抬升 + 2% 缩放
            item.set_style_bg_color(kit.c(th.accent), lv.STATE.PRESSED)
            item.set_style_bg_opa(60, lv.STATE.PRESSED)
            try:
                item.set_style_transform_scale(248, lv.STATE.PRESSED)
                item.set_style_transform_pivot_x((iw - 10) // 2, lv.STATE.PRESSED)
                item.set_style_transform_pivot_y(24, lv.STATE.PRESSED)
            except Exception:
                pass

            if active:
                kit.box(scr, x + iw // 2 - 18, 397, 36, 3, th.accent, radius=2)

            icons.dock_icon(key, item, 33, 15, fg)
            kit.label(item, txt, 59, 14, fonts.font(16), fg)

            if key == "messages":
                n = self.store.unread()
                badge = kit.box(item, 94, 2, 20, 20, th.accent, radius=10)
                lab = kit.label(badge, "%d" % n if n < 10 else "9+", 0, 1,
                                fonts.mont(14), th.bg_top, w=20,
                                align=lv.TEXT_ALIGN.CENTER)
                self._badges.append((badge, lab))
                if not n:
                    badge.add_flag(lv.obj.FLAG.HIDDEN)

    # ---------- 导航 ----------

    def goto(self, key):
        if key in STUBS:
            self.toast(STUBS[key])
            return
        if key not in self.screens:
            return
        if key == "messages":
            self.store.mark_all_read()
            self.store.save()
            if self.msg_refresh:
                self.msg_refresh()
            self._update_badges()
        self.page = key
        lv.screen_load_anim(self.screens[key],
                            lv.SCR_LOAD_ANIM.MOVE_LEFT, 180, 0, False)

    def set_theme(self, key):
        if key == self.theme.key:
            return
        self.st.theme_key = key
        self.theme = theme_by_key(key)
        self.rebuild()

    def set_clock_style(self, key):
        if key == self.st.clock_style:
            return
        self.st.clock_style = key
        self.rebuild()

    # ---------- 提示条 ----------

    def toast(self, text, ms=1600):
        th = self.theme
        self._remove_toast()
        scr = self.screens[self.page]
        box = kit.box(scr, 0, 0, 320, 46, bg=th.panel_hi, radius=23,
                      border=1, border_color=th.line)
        kit.label(box, text, 0, 14, fonts.content(16), th.text, w=320,
                  align=lv.TEXT_ALIGN.CENTER)
        box.align(lv.ALIGN.BOTTOM_MID, 0, -112)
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

    # ---------- 消息 ----------

    def on_metrics(self, data):
        """电脑端每 3 秒推一次；在 UI 线程（bridge.poll 内）回调。"""
        self.metrics = data
        try:
            self.history.push(data)
        except Exception as e:
            print("history push err:", e)
        if self.metrics_refresh is not None:
            try:
                self.metrics_refresh(data)
            except Exception as e:
                print("metrics refresh err:", e)

    def push_message(self, msg):
        """供 MQTT 工作线程调用：只入队，绝不在此处触碰 LVGL。"""
        self._pending.append(msg)

    def _drain_messages(self):
        if not self._pending:
            return
        pending = self._pending
        self._pending = []
        added = 0
        for m in pending:
            if not self.store.add(m):
                continue
            added += 1
            lvl = m.get("level", "info")
            if lvl == "urgent" and self.pet is not None:
                try:
                    self.pet.poke()
                except Exception:
                    pass
            if self.page != "messages":
                title = m.get("title", "")
                if lvl == "urgent":
                    self.toast("急报 · " + title, 4000)
                elif lvl == "warn":
                    self.toast("提醒 · " + title, 2600)
                else:
                    self.toast(title, 2200)
        if not added:
            return
        self._store_dirty = True      # 攒到下一次秒回调再写卡（5 秒节流）
        self._update_badges()
        if self.page == "messages" and self.msg_refresh:
            self.msg_refresh()

    def _update_badges(self):
        n = self.store.unread()
        for badge, lab in self._badges:
            try:
                if n:
                    badge.remove_flag(lv.obj.FLAG.HIDDEN)
                    lab.set_text("%d" % n if n < 10 else "9+")
                else:
                    badge.add_flag(lv.obj.FLAG.HIDDEN)
            except Exception:
                pass
        if self.bridge is not None:
            try:
                self.bridge.set_unread(n)
            except Exception:
                pass

    def _seed_demo_messages(self):
        now = int(time.time())
        for m in (
            {"id": "demo-1", "ts": now - 150, "level": "warn", "source": "build",
             "title": "构建完成", "body": "nexai demo 编译通过，耗时 2m13s"},
            {"id": "demo-2", "ts": now - 900, "level": "info", "source": "wechat",
             "title": "新消息 · 工作群", "body": "张工：明天上午十点评审，记得带上样机"},
            {"id": "demo-3", "ts": now - 3000, "level": "urgent", "source": "system",
             "title": "磁盘空间不足", "body": "C 盘剩余 6%，建议清理 Docker 镜像"},
        ):
            self.store.add(m)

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
        # 心跳：给外部看门狗判断 UI 是否还在跑（/run 是 tmpfs，不磨损 SD 卡）
        try:
            hb = open(HEARTBEAT, "w")
            hb.write(str(int(time.time())))
            hb.close()
        except Exception:
            pass
        # 消息落盘节流：最多每 5 秒写一次 SD 卡，避免在 40ms tick 里同步写卡
        if self._store_dirty and time.time() - self._store_last_save >= 5:
            self._store_dirty = False
            self._store_last_save = time.time()
            try:
                self.store.save()
            except Exception:
                pass

        # 每 15 秒刷新一次信号格
        self._net_tick = getattr(self, "_net_tick", 0) + 1
        if self._net_tick % 15 == 0:
            self.st.refresh_net()
            self._redraw_wifi()

    def _redraw_wifi(self):
        th = self.theme
        n = self.st.wifi["bars"]
        if n < 0:
            n = 0
        for bars in self._wifi_bars:
            for i, b in enumerate(bars):
                try:
                    b.set_style_bg_color(
                        kit.c(th.accent2 if i < n else th.line), 0)
                except Exception:
                    pass

    def _on_tick(self, t):
        self._drain_messages()
        if self.bridge is not None:
            try:
                self.bridge.poll()
            except Exception as e:
                print("mqtt poll err:", e)
        now = time.ticks_ms()
        dt = time.ticks_diff(now, self._tick_prev)
        self._tick_prev = now
        for fn in list(self.tick_cbs):
            fn(dt)
