# 设置页：主题切换 / 音量 / 语音唤醒 / 关于

import lvgl as lv

from app import kit, fonts
from app.theme import THEMES


def build(app, scr):
    th = app.theme
    f14, f16, f24 = fonts.font(14), fonts.font(16), fonts.font(24)

    kit.label(scr, "设置", 32, 14, f24, th.text)
    kit.label(scr, "改动即时生效 · 无需重启", 100, 22, f14, th.muted)
    kit.hline(scr, 32, 56, 736, th.line)

    # ---------- 主题 ----------
    kit.label(scr, "主题", 32, 74, f16, th.text)
    for i, t in enumerate(THEMES):
        y = 104 + i * 82
        active = t.key == th.key
        b = kit.btn(scr, 32, y, 340, 70, th.panel, 14,
                    border=2 if active else 1,
                    border_color=th.accent if active else th.line,
                    pressed=th.panel2,
                    on_click=lambda e, k=t.key: app.set_theme(k))
        ok = kit.dot(b, 18, 20, 30, t.accent)
        ok.set_style_border_width(2, 0)
        ok.set_style_border_color(kit.c(t.panel2), 0)
        kit.label(b, t.name, 62, 12, f16, th.text)
        kit.label(b, t.key, 62, 38, f14, th.muted)
        if active:
            kit.label(b, "当前", 262, 24, f14, th.accent)

    # ---------- 音量 ----------
    kit.label(scr, "音量", 420, 74, f16, th.text)
    s = lv.slider(scr)
    s.set_size(300, 10)
    s.set_pos(420, 112)
    s.set_range(0, 100)
    s.set_value(65, 0)  # lv_slider_set_value(obj, value, anim)
    s.set_style_bg_color(kit.c(th.line), lv.PART.MAIN)
    s.set_style_bg_opa(lv.OPA.COVER, lv.PART.MAIN)
    s.set_style_radius(5, lv.PART.MAIN)
    s.set_style_bg_color(kit.c(th.accent), lv.PART.INDICATOR)
    s.set_style_radius(5, lv.PART.INDICATOR)
    s.set_style_bg_color(kit.c(th.accent), lv.PART.KNOB)
    s.set_style_radius(11, lv.PART.KNOB)
    s.set_style_pad_all(11, lv.PART.KNOB)
    vol_lab = kit.label(scr, "65", 730, 104, f16, th.accent)

    def on_vol(e):
        vol_lab.set_text("%d" % s.get_value())

    s.add_event_cb(on_vol, lv.EVENT.VALUE_CHANGED, None)

    # ---------- 语音唤醒 ----------
    kit.label(scr, "语音唤醒", 420, 168, f16, th.text)
    kit.label(scr, "「小智小智」离线监听", 420, 192, f14, th.muted)
    sw = lv.switch(scr)
    sw.set_pos(704, 168)
    sw.set_style_bg_color(kit.c(th.line), lv.PART.MAIN)
    sw.set_style_bg_color(kit.c(th.accent), lv.PART.INDICATOR)
    sw.add_state(lv.STATE.CHECKED)

    # ---------- 关于 ----------
    kit.hline(scr, 420, 240, 348, th.line)
    kit.label(scr, "关于", 420, 256, f16, th.text)
    kit.label(scr, "小智桌宠 · v0.1 demo", 420, 286, f16, th.muted)
    kit.label(scr, "Raspberry Pi 3B · 800×480", 420, 310, f14, th.muted)
    kit.label(scr, "LVGL 9 + MicroPython · 开源 DIY", 420, 330, f14, th.muted)

    app.build_nav(scr, "settings")
