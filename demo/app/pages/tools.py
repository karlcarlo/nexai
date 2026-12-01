# 工具页：番茄钟 / 粒子沙漏 / 摇一摇 / 日历

import random
import time

import lvgl as lv

from app import kit, fonts


def build(app, scr):
    th = app.theme
    f14, f16, f24 = fonts.font(14), fonts.font(16), fonts.font(24)
    m24, m48 = fonts.mont(24), fonts.mont(48)

    kit.bg(scr, th)
    kit.grid(scr, th, 40, 0, 0, 800, 480)
    kit.brackets(scr, th)
    app.build_statusbar(scr)

    kit.label(scr, "工具", 24, 58, fonts.med(24), th.text)
    kit.micro(scr, "UTILITIES", 92, 68, th)

    # ---------- 番茄钟 ----------
    x, y, w, h = 24, 100, 368, 128
    kit.card(scr, x, y, w, h, th, radius=16)
    kit.micro(scr, "FOCUS", x + 20, y + 14, th)
    arc = lv.arc(scr)
    arc.set_size(88, 88)
    arc.set_pos(x + 20, y + 32)
    arc.set_bg_angles(0, 360)
    arc.set_rotation(270)
    arc.set_range(0, 100)
    arc.set_value(100)
    arc.set_style_arc_width(6, lv.PART.MAIN)
    arc.set_style_arc_color(kit.c(th.line), lv.PART.MAIN)
    arc.set_style_arc_width(6, lv.PART.INDICATOR)
    arc.set_style_arc_color(kit.c(th.accent), lv.PART.INDICATOR)
    arc.set_style_pad_all(0, lv.PART.KNOB)
    arc.set_style_bg_opa(lv.OPA.TRANSP, lv.PART.KNOB)

    t_lab = kit.label(scr, "25:00", x + 128, y + 30, m24, th.text)
    state_lab = kit.label(scr, "已暂停", x + 128, y + 62, f14, th.muted)

    pomo = {"left": 25 * 60, "run": False, "acc": 0}

    def start_cb(e):
        pomo["run"] = not pomo["run"]
        state_lab.set_text("专注中" if pomo["run"] else "已暂停")

    b = kit.btn(scr, x + 128, y + 86, 110, 30, th.panel_hi, 15,
                border=1, border_color=th.line, on_click=start_cb)
    kit.label(b, "开始 / 暂停", 0, 7, f14, th.muted, w=110,
              align=lv.TEXT_ALIGN.CENTER)

    # 右侧：轮次指标
    kit.micro(scr, "ROUND", x + 252, y + 30, th)
    kit.label(scr, "1 / 4", x + 252, y + 50, f16, th.text)
    for i in range(4):
        kit.dot(scr, x + 252 + i * 18, y + 88, 8,
                th.accent if i == 0 else th.line)

    def tick(dt):
        if not pomo["run"]:
            return
        pomo["acc"] += dt
        if pomo["acc"] < 1000:
            return
        pomo["acc"] = 0
        pomo["left"] -= 1
        if pomo["left"] <= 0:
            pomo["left"] = 25 * 60
            pomo["run"] = False
            state_lab.set_text("已暂停")
        m, s = divmod(pomo["left"], 60)
        t_lab.set_text("%02d:%02d" % (m, s))
        arc.set_value(pomo["left"] * 100 // (25 * 60))

    app.tick_cbs.append(tick)

    # ---------- 粒子沙漏 ----------
    x2, y2, w2, h2 = 408, 100, 368, 128
    kit.card(scr, x2, y2, w2, h2, th, radius=16)
    kit.micro(scr, "SAND", x2 + 20, y2 + 14, th)
    dots = []
    for r in range(4):
        for c in range(6):
            dots.append(kit.dot(scr, x2 + 22 + c * 24, y2 + 44 + r * 20, 10, th.line))

    sand = {"i": 0, "acc": 0}

    def tick_sand(dt):
        sand["acc"] += dt
        if sand["acc"] < 90:
            return
        sand["acc"] = 0
        i = sand["i"] % len(dots)
        dots[i].set_style_bg_color(kit.c(th.accent2), 0)
        dots[(i + 1) % len(dots)].set_style_bg_color(kit.c(th.line), 0)
        sand["i"] += 1

    app.tick_cbs.append(tick_sand)

    # ---------- 摇一摇 ----------
    x3, y3, w3, h3 = 24, 236, 368, 128
    kit.card(scr, x3, y3, w3, h3, th, radius=16)
    kit.micro(scr, "DICE", x3 + 20, y3 + 14, th)
    res = kit.label(scr, "6", x3 + 40, y3 + 40, m48, th.accent, w=96,
                    align=lv.TEXT_ALIGN.CENTER)

    kit.micro(scr, "RANDOM 1-6", x3 + 16, y3 + 96, th, w=144,
              align=lv.TEXT_ALIGN.CENTER)

    def shake(e):
        n = random.randint(1, 6)
        res.set_text("%d" % n)
        app.toast("骰子：%d 点" % n, 900)

    b2 = kit.btn(scr, x3 + 170, y3 + 62, 140, 34, th.panel_hi, 17,
                 border=1, border_color=th.line, on_click=shake)
    kit.label(b2, "摇一下", 0, 9, f16, th.muted, w=140,
              align=lv.TEXT_ALIGN.CENTER)

    # ---------- 日历 ----------
    x4, y4, w4, h4 = 408, 236, 368, 128
    kit.card(scr, x4, y4, w4, h4, th, radius=16)
    kit.micro(scr, "CALENDAR", x4 + 20, y4 + 14, th)
    t = time.localtime()
    wday, mday = t[6], t[2]
    gap = ["一", "二", "三", "四", "五", "六", "日"]
    for i, g in enumerate(gap):
        kit.label(scr, g, x4 + 22 + i * 46, y4 + 40, f14, th.dim, w=40,
                  align=lv.TEXT_ALIGN.CENTER)
    for i, g in enumerate(gap):
        col = th.accent if (i + 1) == wday else th.text
        bg = th.panel_hi if (i + 1) == wday else None
        cell = kit.box(scr, x4 + 22 + i * 46, y4 + 66, 40, 36, bg, radius=10)
        kit.label(cell, "%d" % (mday + i - wday + 1), 0, 9, f16, col,
                  w=40, align=lv.TEXT_ALIGN.CENTER)

    app.build_dock(scr, "tools")
