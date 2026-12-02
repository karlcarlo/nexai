# 主页：状态条 + 时钟（数字 / 表盘）+ 每日一句 + 桌宠 + 底部 Dock

import time

import lvgl as lv

from app import kit, fonts, icons
from app.pet import Pet

QUOTES = [
    "把每一件小事做好，\n就是了不起。",
    "慢一点没关系，\n方向对就好。",
    "今天也要对自己\n温柔一点。",
]

LUNAR = ["农历十月十三", "农历十月十四", "农历十月十五"]
SOLAR_TERM = ["大雪", "小雪", "立冬"]

COND_NAME = {"sun": "晴", "cloud": "阴", "rain": "雨", "partly": "多云"}


def _pad2(n):
    return ("0%d" % n) if n < 10 else "%d" % n


def _digital_clock(app, scr, th, f16, m48):
    kit.card(scr, 24, 56, 308, 168, th)
    kit.micro(scr, "LOCAL TIME", 40, 72, th)
    big = kit.label(scr, "--:--", 40, 84, m48, th.text)
    kit.micro(scr, "UTC+8", 224, 84, th, w=88, align=lv.TEXT_ALIGN.RIGHT)
    kit.box(scr, 40, 152, 276, 3, th.line_soft, radius=2)
    sec_fill = kit.box(scr, 40, 152, 1, 3, th.accent, radius=2)
    date_l = kit.label(scr, "--月--日 星期-", 40, 164, f16, th.text)
    lunar_l = kit.label(scr, "农历", 40, 190, fonts.font(14), th.muted)

    def update():
        t = time.localtime()
        mon, mday, hour, minute, sec, wday = t[1], t[2], t[3], t[4], t[5], t[6]
        big.set_text("%s:%s" % (_pad2(hour), _pad2(minute)))
        w = 276 * sec // 60
        sec_fill.set_width(w if w > 2 else 2)
        date_l.set_text("%d月%s日 星期%s" % (mon, _pad2(mday),
                                            "一二三四五六日"[wday]))
        lunar_l.set_text("%s · %s" % (LUNAR[wday % 3], SOLAR_TERM[mday % 3]))

    return update


def _analog_clock(app, scr, th, f14, f16, m24):
    kit.card(scr, 24, 56, 308, 168, th)
    kit.micro(scr, "LOCAL TIME", 40, 72, th)

    cx, cy, r = 100, 150, 52
    kit.box(scr, cx - r, cy - r, r * 2, r * 2, None, radius=r,
            border=2, border_color=th.line)
    icons.dial_ticks(scr, cx, cy, r - 11, th.line, th.accent2)

    # 指针：12 点方向为 0°，顺时针
    h_hand = icons.hand(scr, cx, cy, 24, 0, 4, th.text)
    m_hand = icons.hand(scr, cx, cy, 36, 0, 3, th.text)
    s_hand = icons.hand(scr, cx, cy, 42, 0, 1, th.accent)
    kit.dot(scr, cx - 3, cy - 3, 6, th.accent)

    time_l = kit.label(scr, "--:--", 180, 88, m24, th.text)
    date_l = kit.label(scr, "--月--日", 180, 124, f16, th.text)
    wd_l = kit.label(scr, "星期-", 180, 148, f14, th.muted)
    lunar_l = kit.label(scr, "农历", 180, 172, f14, th.muted)

    def update():
        t = time.localtime()
        mon, mday, hour, minute, sec, wday = t[1], t[2], t[3], t[4], t[5], t[6]
        icons.hand_set(h_hand, cx, cy, 24, ((hour % 12) + minute / 60.0) * 30, 4)
        icons.hand_set(m_hand, cx, cy, 36, (minute + sec / 60.0) * 6, 3)
        icons.hand_set(s_hand, cx, cy, 42, sec * 6, 1)
        time_l.set_text("%s:%s" % (_pad2(hour), _pad2(minute)))
        date_l.set_text("%d月%s日" % (mon, _pad2(mday)))
        wd_l.set_text("星期%s" % "一二三四五六日"[wday])
        lunar_l.set_text(LUNAR[wday % 3])

    return update


def build(app, scr):
    th = app.theme
    m14, m16, m24, m48 = (fonts.mont(14), fonts.mont(16),
                          fonts.mont(24), fonts.mont(48))
    f14, f16 = fonts.font(14), fonts.font(16)

    kit.bg(scr, th)
    kit.grid(scr, th, 40, 0, 0, 800, 480)
    kit.brackets(scr, th)
    app.build_statusbar(scr)

    # ---------- 时钟卡 ----------
    if app.st.clock_style == "analog":
        update_clock = _analog_clock(app, scr, th, f14, f16, m24)
    else:
        update_clock = _digital_clock(app, scr, th, f16, m48)

    # ---------- 每日一句 ----------
    kit.card(scr, 24, 240, 308, 136, th)
    kit.micro(scr, "DAILY QUOTE", 40, 256, th)
    qi = time.localtime()[2] % len(QUOTES)
    kit.label(scr, QUOTES[qi], 40, 278, f16, th.text, w=276)
    kit.label(scr, "—— 每日一句", 40, 342, f14, th.dim)

    # ---------- 桌宠卡 ----------
    kit.card(scr, 348, 56, 428, 320, th)
    kit.micro(scr, "ASSISTANT", 364, 72, th)
    chip = kit.box(scr, 636, 64, 124, 24, None, radius=12,
                   border=1, border_color=th.line)
    kit.dot(chip, 12, 9, 6, th.accent2)
    kit.label(chip, "LISTENING", 24, 3, m14, th.accent2, letter_space=2)

    mood = kit.label(scr, "我在听 · 叫「小智小智」", 364, 306, f16, th.text,
                     w=396, align=lv.TEXT_ALIGN.CENTER)

    # 天气行：图标 + 城市/天气/温度/湿度
    w = app.st.weather
    icons.weather(w["cond"], scr, 448, 330, th.accent)
    kit.label(scr, "%s   %s   %d°   湿度 %d%%" % (
        w["city"], COND_NAME.get(w["cond"], "晴"), w["temp"], w["hum"]),
        476, 336, f14, th.muted)

    pet = Pet(app, scr, 562, 104, mood_label=mood)
    app.pet = pet

    # 整张卡可点，点哪儿都算摸头
    hit = kit.box(scr, 348, 56, 428, 320, None, radius=18)
    hit.add_flag(lv.obj.FLAG.CLICKABLE)
    hit.add_event_cb(lambda e: pet.poke(), lv.EVENT.CLICKED, None)
    hit.set_style_bg_color(kit.c(th.accent), lv.STATE.PRESSED)
    hit.set_style_bg_opa(14, lv.STATE.PRESSED)

    # ---------- 底部 Dock ----------
    app.build_dock(scr, "home")

    update_clock()
    app.second_cbs.append(update_clock)
