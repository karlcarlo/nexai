# 主页：状态栏 + 时钟 / 农历 + 每日一句 + 桌宠 + 底部导航

import time

import lvgl as lv

from app import kit, fonts
from app.pet import Pet

QUOTES = [
    "把每一件小事做好，\n就是了不起。",
    "慢一点没关系，\n方向对就好。",
    "今天也要对自己\n温柔一点。",
]

LUNAR = ["农历十月十三", "农历十月十四", "农历十月十五"]
SOLAR_TERM = ["大雪", "小雪", "立冬"]


def _pad2(n):
    return ("0%d" % n) if n < 10 else "%d" % n


def build(app, scr):
    th = app.theme
    f14, f16, f24 = fonts.font(14), fonts.font(16), fonts.font(24)
    m16, m48 = fonts.mont(16), fonts.mont(48)

    # ---------- 状态栏 ----------
    kit.box(scr, 0, 0, 800, 44, th.panel)
    kit.hline(scr, 0, 43, 800, th.line)
    kit.dot(scr, 16, 18, 8, th.accent2)
    kit.label(scr, "小智", 32, 12, f16, th.text)
    kit.label(scr, "NEXAI · DESKTOP PET", 76, 15, f14, th.muted)

    wifi_dot = kit.dot(scr, 646, 19, 6, th.accent2)
    kit.label(scr, "WiFi", 658, 15, f14, th.muted)
    kit.label(scr, "5V", 704, 15, f14, th.muted)
    clock_s = kit.label(scr, "--:--", 730, 12, m16, th.text, w=54,
                        align=lv.TEXT_ALIGN.RIGHT)

    # ---------- 时钟卡 ----------
    kit.box(scr, 16, 56, 300, 156, th.panel, radius=16, border=1, border_color=th.line)
    kit.box(scr, 16, 74, 4, 120, th.accent, radius=2)
    big = kit.label(scr, "--:--", 32, 62, m48, th.text)
    secs = kit.label(scr, ":--", 172, 86, m16, th.muted)
    date_l = kit.label(scr, "--月--日 星期-", 32, 130, f16, th.text)
    lunar_l = kit.label(scr, "农历", 32, 158, f14, th.muted)

    # ---------- 每日一句 ----------
    kit.box(scr, 16, 224, 300, 152, th.panel, radius=16, border=1, border_color=th.line)
    kit.box(scr, 16, 240, 4, 120, th.accent, radius=2)
    qi = time.localtime()[2] % len(QUOTES)
    kit.label(scr, QUOTES[qi], 34, 244, f16, th.text, w=256)
    kit.label(scr, "—— 每日一句", 34, 340, f14, th.muted)

    # ---------- 桌宠卡 ----------
    card = kit.box(scr, 332, 56, 452, 320, th.panel, radius=16,
                   border=1, border_color=th.line)
    mood = kit.label(scr, "我在听 · 叫「小智小智」", 352, 266, f16, th.text,
                     w=412, align=lv.TEXT_ALIGN.CENTER)
    kit.label(scr, "杭州   晴   24°   湿度 52%", 352, 294, f14, th.muted,
              w=412, align=lv.TEXT_ALIGN.CENTER)
    kit.label(scr, "轻点头像试试", 352, 320, f14, th.muted,
              w=412, align=lv.TEXT_ALIGN.CENTER)

    pet = Pet(app, scr, 558, 96, mood_label=mood)
    card.add_event_cb(lambda e: pet.poke(), lv.EVENT.CLICKED, None)

    # ---------- 底部导航 ----------
    app.build_nav(scr, "home")

    # ---------- 时间刷新 ----------
    def update_clock():
        # MicroPython 的 localtime() 返回元组：(年,月,日,时,分,秒,周几,年内第几天)
        t = time.localtime()
        mon, mday, hour, minute, sec, wday = t[1], t[2], t[3], t[4], t[5], t[6]
        big.set_text("%s:%s" % (_pad2(hour), _pad2(minute)))
        secs.set_text(":%s" % _pad2(sec))
        clock_s.set_text("%s:%s" % (_pad2(hour), _pad2(minute)))
        date_l.set_text("%d月%s日 星期%s" % (mon, _pad2(mday),
                                             "一二三四五六日"[wday]))
        lunar_l.set_text("%s · %s" % (LUNAR[wday % 3], SOLAR_TERM[mday % 3]))

    update_clock()
    app.second_cbs.append(update_clock)
