# 仪表盘：显示 Windows 端的运行参数（CPU / 内存 / GPU / 磁盘 / 网络 / 系统）。
# 数据由电脑端 pc/metrics.py 每 3 秒经 MQTT 推到 nexai/<dev>/metrics。

import time

import lvgl as lv

from app import kit, fonts

STALE_SEC = 15  # 超过这么久没数据就显示"离线"


def _color(pct, th):
    if pct >= 85:
        return th.danger
    if pct >= 60:
        return th.warn
    return th.accent2


def _gauge(parent, x, y, size, th):
    arc = lv.arc(parent)
    arc.set_size(size, size)
    arc.set_pos(x, y)
    arc.set_bg_angles(135, 405)      # 270° 仪表弧
    arc.set_rotation(0)
    arc.set_range(0, 100)
    arc.set_value(0)
    arc.set_style_arc_width(6, lv.PART.MAIN)
    arc.set_style_arc_color(kit.c(th.line), lv.PART.MAIN)
    arc.set_style_arc_width(6, lv.PART.INDICATOR)
    arc.set_style_arc_color(kit.c(th.accent2), lv.PART.INDICATOR)
    arc.set_style_pad_all(0, lv.PART.KNOB)
    arc.set_style_bg_opa(lv.OPA.TRANSP, lv.PART.KNOB)
    lab = kit.label(arc, "--", 0, size // 2 - 13, fonts.mont(24), th.text,
                    w=size, align=lv.TEXT_ALIGN.CENTER)
    return arc, lab


def _bar(parent, x, y, w, h, th, pct):
    kit.box(parent, x, y, w, h, th.line, radius=h // 2)
    fill = kit.box(parent, x, y, max(2, int(w * pct / 100)), h,
                   _color(pct, th), radius=h // 2)
    return fill


def _fmt_rate(kbps):
    if kbps is None:
        return "--"
    if kbps >= 1000:
        return "%.1f Mb/s" % (kbps / 1000.0)
    return "%.0f kb/s" % kbps


def _fmt_gb(mb):
    if not mb:
        return "--"
    if mb >= 1024:
        return "%.1f GB" % (mb / 1024.0)
    return "%d MB" % mb


def build(app, scr):
    th = app.theme
    f14, f16 = fonts.font(14), fonts.font(16)
    m14, m16 = fonts.mont(14), fonts.mont(16)

    kit.bg(scr, th)
    kit.grid(scr, th, 40, 0, 0, 800, 480)
    kit.brackets(scr, th)
    app.build_statusbar(scr)

    kit.label(scr, "仪表盘", 24, 58, fonts.med(24), th.text)
    kit.micro(scr, "WINDOWS TELEMETRY", 108, 68, th)
    host_lab = kit.label(scr, "--", 520, 60, m14, th.muted, w=180,
                         align=lv.TEXT_ALIGN.RIGHT, letter_space=1)
    live_lab = kit.label(scr, "", 708, 60, f14, th.dim, w=68,
                         align=lv.TEXT_ALIGN.RIGHT)

    refs = {}

    # ---------- 第一行：CPU / 内存 / GPU ----------
    cards = (
        ("cpu", 24, "CPU"),
        ("mem", 277, "MEMORY"),
        ("gpu", 530, "GPU"),
    )
    for key, x, title in cards:
        kit.card(scr, x, 100, 245, 128, th, radius=16)
        kit.micro(scr, title, x + 18, 112, th)
        if key == "mem":
            pass  # 标题已是中文，不再叠一层拉丁标签
        arc, val = _gauge(scr, x + 16, 136, 76, th)
        sub = kit.label(scr, "--", x + 100, 152, f14, th.muted, w=132)
        extra = kit.label(scr, "", x + 100, 176, f14, th.dim, w=132)
        refs[key] = {"arc": arc, "val": val, "sub": sub, "extra": extra}

    # ---------- 第二行：磁盘 / 网络 / 系统 ----------
    kit.card(scr, 24, 244, 245, 128, th, radius=16)
    kit.micro(scr, "DISK", 42, 256, th)
    disk_rows = []
    for i in range(2):
        y = 282 + i * 40
        name = kit.label(scr, "--", 42, y - 2, f16, th.text, w=30)
        fill = _bar(scr, 74, y + 3, 130, 6, th, 0)
        pctl = kit.label(scr, "--", 210, y - 2, m14, th.muted, w=44,
                         align=lv.TEXT_ALIGN.RIGHT)
        disk_rows.append({"name": name, "fill": fill, "pct": pctl})

    kit.card(scr, 277, 244, 245, 128, th, radius=16)
    kit.micro(scr, "NETWORK", 295, 256, th)
    rx_lab = kit.label(scr, "RX  --", 295, 280, m16, th.accent2)
    tx_lab = kit.label(scr, "TX  --", 295, 306, m16, th.warn)
    link_lab = kit.label(scr, "--", 295, 334, m14, th.dim, w=210)

    kit.card(scr, 530, 244, 245, 128, th, radius=16)
    kit.micro(scr, "SYSTEM", 548, 256, th)
    up_lab = kit.label(scr, "--", 548, 278, f16, th.text, w=210)
    batt_lab = kit.label(scr, "", 548, 304, f14, th.muted, w=210)
    os_lab = kit.label(scr, "", 548, 328, m14, th.dim, w=210)

    # ---------- 刷新 ----------
    def refresh(m=None):
        m = app.metrics if m is None else m
        if not m:
            host_lab.set_text("等待数据")
            return
        host_lab.set_text(str(m.get("host", ""))[:14])

        cpu = m.get("cpu") or {}
        p = float(cpu.get("pct") or 0)
        refs["cpu"]["arc"].set_value(int(p))
        refs["cpu"]["arc"].set_style_arc_color(kit.c(_color(p, th)), lv.PART.INDICATOR)
        refs["cpu"]["val"].set_text("%.0f%%" % p)
        refs["cpu"]["sub"].set_text("%d 核" % (cpu.get("cores") or 0))
        refs["cpu"]["extra"].set_text("%.1f GHz" % ((cpu.get("freq") or 0) / 1000.0))

        mem = m.get("mem") or {}
        p = float(mem.get("pct") or 0)
        refs["mem"]["arc"].set_value(int(p))
        refs["mem"]["arc"].set_style_arc_color(kit.c(_color(p, th)), lv.PART.INDICATOR)
        refs["mem"]["val"].set_text("%.0f%%" % p)
        refs["mem"]["sub"].set_text("%s / %s" % (
            _fmt_gb(mem.get("used_mb")), _fmt_gb(mem.get("total_mb"))))

        gpu = m.get("gpu") or {}
        p = float(gpu.get("pct") or 0)
        refs["gpu"]["arc"].set_value(int(p))
        refs["gpu"]["arc"].set_style_arc_color(kit.c(_color(p, th)), lv.PART.INDICATOR)
        refs["gpu"]["val"].set_text("%.0f%%" % p if gpu else "--")
        name = str(gpu.get("name", ""))
        for junk in ("NVIDIA ", "GeForce ", " Laptop GPU", " Laptop"):
            name = name.replace(junk, "")
        refs["gpu"]["sub"].set_text(name[:14] or "--")
        if gpu:
            refs["gpu"]["extra"].set_text("%s · %d°C" % (
                _fmt_gb(gpu.get("mem_used_mb")), gpu.get("temp") or 0))
        else:
            refs["gpu"]["extra"].set_text("--")

        for i, row in enumerate(disk_rows):
            d = (m.get("disk") or [])
            if i < len(d):
                pct = float(d[i].get("pct") or 0)
                row["name"].set_text(d[i].get("n", "--"))
                row["fill"].set_width(max(2, int(130 * pct / 100)))
                row["fill"].set_style_bg_color(kit.c(_color(pct, th)), 0)
                row["pct"].set_text("%.0f%%" % pct)
            else:
                row["name"].set_text("--")
                row["fill"].set_width(2)
                row["pct"].set_text("--")

        net = m.get("net") or {}
        rx_lab.set_text("RX  " + _fmt_rate(net.get("rx_kbps")))
        tx_lab.set_text("TX  " + _fmt_rate(net.get("tx_kbps")))
        link = net.get("link_mbps") or 0
        link_lab.set_text("LINK %d Mbps" % link if link else "LINK --")

        up = m.get("uptime_s") or 0
        up_lab.set_text("运行 %d 小时 %d 分" % (up // 3600, (up % 3600) // 60))
        b = m.get("batt") or {}
        if b:
            batt_lab.set_text("电池 %d%% · %s" % (b.get("pct", 0),
                                                "已插电" if b.get("plugged") else "放电中"))
        else:
            batt_lab.set_text("")
        os_lab.set_text(str(m.get("os", ""))[:16])

    def update_live():
        m = app.metrics
        if not m:
            live_lab.set_text("离线")
            live_lab.set_style_text_color(kit.c(th.danger), 0)
            return
        age = int(time.time()) - int(m.get("ts") or 0)
        if age > STALE_SEC:
            live_lab.set_text("离线 %ds" % age)
            live_lab.set_style_text_color(kit.c(th.danger), 0)
        else:
            live_lab.set_text("%ds 前" % age if age >= 1 else "实时")
            live_lab.set_style_text_color(kit.c(th.accent2), 0)

    app.metrics_refresh = refresh
    refresh()
    update_live()
    app.second_cbs.append(update_live)

    app.build_dock(scr, "dash")
