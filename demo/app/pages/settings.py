# 设置页：主题切换 / 音量 / 语音唤醒 / 关于

import lvgl as lv

from app import kit, fonts
from app.theme import THEMES


def build(app, scr):
    th = app.theme
    f14, f16, f24 = fonts.font(14), fonts.font(16), fonts.font(24)
    m14, m16 = fonts.mont(14), fonts.mont(16)

    kit.bg(scr, th)
    kit.grid(scr, th, 40, 0, 0, 800, 480)
    kit.brackets(scr, th)
    app.build_statusbar(scr)

    kit.label(scr, "设置", 24, 58, f24, th.text)
    kit.micro(scr, "SETTINGS", 92, 68, th)

    # ---------- 主题 ----------
    kit.micro(scr, "THEME", 24, 100, th)
    for i, t in enumerate(THEMES):
        y = 120 + i * 78
        active = t.key == th.key
        kit.card(scr, 24, y, 348, 66, th, radius=14)
        if active:
            kit.box(scr, 24, y, 348, 66, None, radius=14,
                    border=2, border_color=th.accent)
        kit.dot(scr, 42, y + 18, 30, t.accent)
        kit.label(scr, t.name, 84, y + 12, f16, th.text)
        kit.label(scr, t.key.upper(), 84, y + 36, m14, th.dim, letter_space=2)
        if active:
            kit.chip(scr, 292, y + 21, 60, 24, "当前", th, fg=th.accent,
                     border=th.accent, font=fonts.font(14))
        hit = kit.box(scr, 24, y, 348, 66, None, radius=14)
        hit.add_flag(lv.obj.FLAG.CLICKABLE)
        hit.add_event_cb(lambda e, k=t.key: app.set_theme(k), lv.EVENT.CLICKED, None)

    # ---------- 音量 / 唤醒 ----------
    kit.card(scr, 408, 88, 368, 148, th, radius=16)
    kit.micro(scr, "VOLUME", 428, 102, th)
    s_vol = lv.slider(scr)
    s_vol.set_size(280, 8)
    s_vol.set_pos(428, 134)
    s_vol.set_range(0, 100)
    s_vol.set_value(65, 0)
    s_vol.set_style_bg_color(kit.c(th.line), lv.PART.MAIN)
    s_vol.set_style_bg_opa(lv.OPA.COVER, lv.PART.MAIN)
    s_vol.set_style_radius(4, lv.PART.MAIN)
    s_vol.set_style_bg_color(kit.c(th.accent), lv.PART.INDICATOR)
    s_vol.set_style_radius(4, lv.PART.INDICATOR)
    s_vol.set_style_bg_color(kit.c(th.accent), lv.PART.KNOB)
    s_vol.set_style_radius(10, lv.PART.KNOB)
    s_vol.set_style_pad_all(10, lv.PART.KNOB)
    vol_lab = kit.label(scr, "65", 730, 122, m16, th.accent)

    def on_vol(e):
        vol_lab.set_text("%d" % s_vol.get_value())

    s_vol.add_event_cb(on_vol, lv.EVENT.VALUE_CHANGED, None)

    kit.hline(scr, 428, 164, 328, th.line_soft)
    kit.micro(scr, "VOICE WAKE", 428, 176, th)
    kit.label(scr, "「小智小智」离线监听", 428, 196, f14, th.muted)
    sw = lv.switch(scr)
    sw.set_pos(700, 180)
    sw.set_style_bg_color(kit.c(th.line), lv.PART.MAIN)
    sw.set_style_bg_color(kit.c(th.accent), lv.PART.INDICATOR)
    sw.add_state(lv.STATE.CHECKED)

    # ---------- 关于 ----------
    kit.card(scr, 408, 252, 368, 112, th, radius=16)
    kit.micro(scr, "ABOUT", 428, 266, th)
    kit.label(scr, "小智桌宠 · v0.2 demo", 428, 286, f16, th.text)
    kit.micro(scr, "RASPBERRY PI 3B / 800x480", 428, 314, th, color=th.muted)
    kit.micro(scr, "LVGL 9 + MICROPYTHON", 428, 334, th, color=th.muted)

    app.build_dock(scr, "settings")
