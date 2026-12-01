# 工具页：番茄钟 / 粒子沙漏 / 摇一摇 / 日历（demo 级交互）

import random
import time

import lvgl as lv

from app import kit, fonts


def _card(app, scr, x, y, w, h, title, f16, f14):
    th = app.theme
    kit.box(scr, x, y, w, h, th.panel, radius=16, border=1, border_color=th.line)
    kit.label(scr, title, x + 18, y + 14, f16, th.text)
    return th


def build(app, scr):
    th = app.theme
    f14, f16, f24 = fonts.font(14), fonts.font(16), fonts.font(24)
    m24, m48 = fonts.mont(24), fonts.mont(48)

    kit.label(scr, "工具", 32, 14, f24, th.text)
    kit.label(scr, "四个小东西 · demo", 100, 22, f14, th.muted)
    kit.hline(scr, 32, 56, 736, th.line)

    # ---------- 番茄钟 ----------
    x, y, w, h = 32, 72, 350, 148
    _card(app, scr, x, y, w, h, "番茄钟", f16, f14)
    arc = lv.arc(scr)
    arc.set_size(96, 96)
    arc.set_pos(x + 16, y + 38)
    arc.set_bg_angles(0, 360)
    arc.set_rotation(270)
    arc.set_range(0, 100)
    arc.set_value(100)
    arc.set_style_arc_width(8, lv.PART.MAIN)
    arc.set_style_arc_color(kit.c(th.line), lv.PART.MAIN)
    arc.set_style_arc_width(8, lv.PART.INDICATOR)
    arc.set_style_arc_color(kit.c(th.accent), lv.PART.INDICATOR)
    arc.set_style_pad_all(0, lv.PART.KNOB)
    arc.set_style_bg_opa(lv.OPA.TRANSP, lv.PART.KNOB)

    t_lab = kit.label(scr, "25:00", x + 132, y + 54, m24, th.text)
    state_lab = kit.label(scr, "已暂停", x + 132, y + 88, f14, th.muted)

    pomo = {"left": 25 * 60, "run": False, "acc": 0}

    def start_cb(e):
        pomo["run"] = not pomo["run"]
        state_lab.set_text("专注中" if pomo["run"] else "已暂停")

    b = kit.btn(scr, x + 132, y + 106, 96, 32, th.panel2, 16,
                border=1, border_color=th.line, on_click=start_cb)
    kit.label(b, "开始 / 暂停", 0, 8, f14, th.muted, w=96,
              align=lv.TEXT_ALIGN.CENTER)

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
    x2, y2, w2, h2 = 418, 72, 350, 148
    _card(app, scr, x2, y2, w2, h2, "粒子沙漏", f16, f14)
    dots = []
    for r in range(4):
        for c in range(6):
            d = kit.dot(scr, x2 + 24 + c * 22, y2 + 54 + r * 22, 10, th.line)
            dots.append(d)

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
    x3, y3, w3, h3 = 32, 236, 350, 140
    _card(app, scr, x3, y3, w3, h3, "摇一摇 · 骰子", f16, f14)
    res = kit.label(scr, "6", x3 + 56, y3 + 42, m48, th.accent, w=90,
                    align=lv.TEXT_ALIGN.CENTER)

    def shake(e):
        n = random.randint(1, 6)
        res.set_text("%d" % n)
        app.toast("骰子：%d 点" % n, 900)

    b2 = kit.btn(scr, x3 + 170, y3 + 56, 148, 36, th.panel2, 18,
                 border=1, border_color=th.line, on_click=shake)
    kit.label(b2, "摇一下", 0, 10, f16, th.muted, w=148,
              align=lv.TEXT_ALIGN.CENTER)

    # ---------- 日历 ----------
    x4, y4, w4, h4 = 418, 236, 350, 140
    _card(app, scr, x4, y4, w4, h4, "日历", f16, f14)
    t = time.localtime()
    wday, mday = t[6], t[2]
    gap = ["一", "二", "三", "四", "五", "六", "日"]
    for i, g in enumerate(gap):
        kit.label(scr, g, x4 + 22 + i * 44, y4 + 44, f14, th.muted, w=40,
                  align=lv.TEXT_ALIGN.CENTER)
    for i, g in enumerate(gap):
        col = th.accent if (i + 1) == wday else th.text
        bg = th.panel2 if (i + 1) == wday else None
        cell = kit.box(scr, x4 + 20 + i * 44, y4 + 72, 40, 40, bg, radius=12)
        kit.label(cell, "%d" % (mday + i - wday + 1), 0, 11, f16, col,
                  w=40, align=lv.TEXT_ALIGN.CENTER)

    app.build_nav(scr, "tools")
