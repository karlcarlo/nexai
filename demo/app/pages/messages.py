# 消息列表页：按 level 配色、未读点、相对时间、来源标签；空状态有引导文案。

import time

import lvgl as lv

from app import kit, fonts, icons

LEVEL_KEY = {"info": "accent2", "warn": "warn", "urgent": "danger"}
SOURCE_TEXT = {
    "build": "构建",
    "wechat": "微信",
    "calendar": "日程",
    "system": "系统",
    "ai": "AI",
    "manual": "手动",
}


def _rel(ts):
    try:
        d = int(time.time()) - int(ts)
    except (TypeError, ValueError):
        return ""
    if d < 60:
        return "刚刚"
    if d < 3600:
        return "%d 分钟前" % (d // 60)
    if d < 86400:
        return "%d 小时前" % (d // 3600)
    return "%d 天前" % (d // 86400)


def build(app, scr):
    th = app.theme
    f14, f16 = fonts.font(14), fonts.font(16)
    c16 = fonts.content(16)   # 正文/标题：覆盖任意汉字

    kit.bg(scr, th)
    kit.grid(scr, th, 40, 0, 0, 800, 480)
    kit.brackets(scr, th)
    app.build_statusbar(scr)

    kit.label(scr, "消息", 24, 58, fonts.med(24), th.text)
    kit.micro(scr, "INBOX", 92, 68, th)

    total = len(app.store.items)
    chip_lab = None
    if total:
        c = kit.chip(scr, 636, 60, 124, 28, "共 %d 条" % total, th, fg=th.accent,
                     border=th.accent, font=f14)
        try:
            chip_lab = c.get_child(0)
        except Exception:
            chip_lab = None

    # 可滚动列表容器
    listbox = lv.obj(scr)
    listbox.set_pos(24, 100)
    listbox.set_size(752, 272)
    listbox.set_style_bg_opa(lv.OPA.TRANSP, 0)
    listbox.set_style_border_width(0, 0)
    listbox.set_style_pad_all(0, 0)
    listbox.set_style_pad_row(8, 0)
    listbox.set_style_radius(0, 0)

    def refill():
        if chip_lab is not None:
            try:
                chip_lab.set_text("共 %d 条" % len(app.store.items))
            except Exception:
                pass
        try:
            listbox.clean()
        except Exception:
            for i in range(listbox.get_child_count() - 1, -1, -1):
                listbox.get_child(i).delete()

        msgs = app.store.items
        if not msgs:
            icons.envelope(listbox, 367, 86, th.dim)
            kit.label(listbox, "暂无消息", 0, 124, f16, th.muted, w=752,
                      align=lv.TEXT_ALIGN.CENTER)
            kit.label(listbox, "电脑端通过 MQTT 推送后会出现在这里", 0, 152, f14,
                      th.dim, w=752, align=lv.TEXT_ALIGN.CENTER)
            return

        for i, m in enumerate(msgs[:12]):
            row = kit.card(listbox, 0, i * 70, 752, 62, th, radius=14)
            color = getattr(th, LEVEL_KEY.get(m.get("level"), "accent2"))
            kit.box(row, 1, 10, 3, 42, color, radius=2)
            if not m.get("read"):
                kit.dot(row, 18, 27, 8, th.accent)
            kit.label(row, m.get("title", ""), 40, 9, c16, th.text, w=520)
            kit.label(row, m.get("body", ""), 40, 34, c16, th.muted, w=520)
            kit.label(row, _rel(m.get("ts", 0)), 588, 9, f14, th.dim, w=148,
                      align=lv.TEXT_ALIGN.RIGHT)
            src = m.get("source", "system")
            kit.label(row, SOURCE_TEXT.get(src, src), 588, 34, f14, color, w=148,
                      align=lv.TEXT_ALIGN.RIGHT)

    refill()
    app.msg_refresh = refill
    app.build_dock(scr, "messages")
