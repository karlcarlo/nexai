# 仪表盘：Windows 端运行参数（CPU / 内存 / GPU / 磁盘 / 网络 / 系统）+ 5 分钟历史曲线。
# 数据来源：电脑端 pc/metrics.py 每 3 秒经 MQTT 推到 nexai/<dev>/metrics。

import time

import lvgl as lv

from app import kit, fonts

STALE_SEC = 15  # 超过这么久没数据就显示"离线"


def _color(pct, th, base=None):
    """超阈值用告警色，否则用这条指标自己的身份色（默认 accent2）。"""
    if pct >= 85:
        return th.danger
    if pct >= 60:
        return th.warn
    return base if base is not None else th.accent2


def _gauge(parent, x, y, size, th):
    """只画弧，数值放在弧右边，给曲线留空间。"""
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
    return arc


def _spark(parent, x, y, w, h, color):
    """迷你折线：无背景、无网格、无点，只留 2px 线。"""
    ch = lv.chart(parent)
    ch.set_size(w, h)
    ch.set_pos(x, y)
    ch.set_type(lv.chart.TYPE.LINE)
    ch.set_point_count(2)
    ch.set_axis_range(lv.chart.AXIS.PRIMARY_Y, 0, 100)
    ch.set_div_line_count(0, 0)
    ch.set_style_bg_opa(lv.OPA.TRANSP, 0)
    ch.set_style_border_width(0, 0)
    ch.set_style_pad_all(0, 0)
    ch.set_style_radius(0, 0)
    ch.set_style_line_width(0, lv.PART.MAIN)      # 隐藏网格线
    ch.set_style_line_width(2, lv.PART.ITEMS)     # 曲线粗细（ITEMS = 连线）
    ch.set_style_line_rounded(True, lv.PART.ITEMS)
    # 数据点径走 PART_INDICATOR（lv_chart.c: point_w = style_width(INDICATOR)/2），
    # 不是 ITEMS —— 设成 0 才真正去掉"一串珠子"的颗粒感
    ch.set_style_width(0, lv.PART.INDICATOR)
    ch.set_style_height(0, lv.PART.INDICATOR)
    ser = ch.add_series(lv.color_hex(color), lv.chart.AXIS.PRIMARY_Y)
    return ch, ser


def _bar(parent, x, y, w, h, th, pct):
    kit.box(parent, x, y, w, h, th.line, radius=h // 2)
    return kit.box(parent, x, y, max(2, int(w * pct / 100)), h,
                   _color(pct, th), radius=h // 2)


def _fmt_rate(kbps):
    if kbps is None:
        return "--"
    if kbps >= 1000:
        return "%.1f Mb/s" % (kbps / 1000.0)
    return "%.0f kb/s" % kbps


def _fmt_size(gb):
    """按 Windows 资源管理器习惯排版：<100 一位小数、>=100 取整、>=1024 用 TB。"""
    if gb >= 1024:
        return "%.2f TB" % (gb / 1024.0)
    if gb >= 100:
        return "%.0f GB" % gb
    return "%.1f GB" % gb


def _fmt_gb(mb):
    if not mb:
        return "--"
    if mb >= 1024:
        return "%.1f GB" % (mb / 1024.0)
    return "%d MB" % mb


def build(app, scr):
    th = app.theme
    f14, f16 = fonts.font(14), fonts.font(16)
    m14, m16, m24 = fonts.mont(14), fonts.mont(16), fonts.mont(24)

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
    series = (("cpu", 24, "CPU", th.accent), ("mem", 277, "MEMORY", th.accent2),
              ("gpu", 530, "GPU", th.accent3))
    for key, x, title, sc in series:
        kit.card(scr, x, 100, 245, 128, th, radius=16)
        kit.dot(scr, x + 16, 116, 6, sc)
        kit.micro(scr, title, x + 28, 110, th)
        avg = kit.label(scr, "", x + 150, 110, m14, th.dim, w=79,
                        align=lv.TEXT_ALIGN.RIGHT)
        arc = _gauge(scr, x + 14, 128, 60, th)
        val = kit.label(scr, "--", x + 86, 122, m24, th.text)
        sub = kit.label(scr, "--", x + 86, 156, f14, th.muted, w=146)
        extra = kit.label(scr, "", x + 86, 178, f14, th.dim, w=146)
        spark, ser = _spark(scr, x + 14, 200, 217, 18, sc)
        kit.hline(scr, x + 14, 219, 217, th.line_soft)
        refs[key] = {"arc": arc, "val": val, "sub": sub, "extra": extra,
                     "spark": spark, "ser": ser, "n": 0, "avg": avg, "sc": sc}

    # ---------- 第二行：磁盘 / 网络 / 系统 ----------
    kit.card(scr, 24, 244, 245, 128, th, radius=16)
    kit.micro(scr, "DISK", 42, 254, th)
    # 盘符 + 进度条 + 百分比一行，"X 可用，共 Y" 一行
    disk_rows = []
    for i in range(2):
        y = 276 + i * 40
        name = kit.label(scr, "--", 42, y, f14, th.text, w=44)
        fill = _bar(scr, 88, y + 5, 106, 6, th, 0)
        pctl = kit.label(scr, "--", 198, y, f14, th.muted, w=50,
                         align=lv.TEXT_ALIGN.RIGHT)
        cap = kit.label(scr, "", 42, y + 20, f14, th.muted, w=206)
        disk_rows.append({"name": name, "fill": fill, "pct": pctl, "cap": cap})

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

    def _draw_spark(key, th_now):
        hist = app.history.get(key)
        ref = refs[key]
        n = len(hist)
        if n < 2:
            return
        if n != ref["n"]:
            ref["spark"].set_point_count(n)
            ref["n"] = n
        # 自适应量程：固定 0-100 时曲线几乎是一条直线，看不出波动
        lo, hi = min(hist), max(hist)
        span = hi - lo
        if span < 8:                      # 波动太小就别放大噪声
            mid = (lo + hi) / 2.0
            lo, hi = mid - 4, mid + 4
        pad = (hi - lo) * 0.15
        lo = max(0, int(lo - pad))
        hi = min(100, int(hi + pad) + 1)
        if hi - lo < 4:
            hi = lo + 4
        ch = ref["spark"]
        ch.set_axis_range(lv.chart.AXIS.PRIMARY_Y, lo, hi)
        ch.set_series_values(ref["ser"], [int(v) for v in hist], n)
        ch.set_series_color(ref["ser"], kit.c(_color(hist[-1], th_now, ref["sc"])))
        total = 0.0
        for v in hist:
            total += v
        ref["avg"].set_text("AVG %.0f%%" % (total / n))

    def refresh(m=None):
        m = app.metrics if m is None else m
        for key in ("cpu", "mem", "gpu"):
            _draw_spark(key, th)
        if not m:
            host_lab.set_text("等待数据")
            return
        host_lab.set_text(str(m.get("host", ""))[:16])

        cpu = m.get("cpu") or {}
        p = float(cpu.get("pct") or 0)
        refs["cpu"]["arc"].set_value(int(p))
        refs["cpu"]["arc"].set_style_arc_color(
            kit.c(_color(p, th, refs["cpu"]["sc"])), lv.PART.INDICATOR)
        refs["cpu"]["val"].set_text("%.0f%%" % p)
        refs["cpu"]["sub"].set_text("%d 核" % (cpu.get("cores") or 0))
        refs["cpu"]["extra"].set_text("%.1f GHz" % ((cpu.get("freq") or 0) / 1000.0))

        mem = m.get("mem") or {}
        p = float(mem.get("pct") or 0)
        refs["mem"]["arc"].set_value(int(p))
        refs["mem"]["arc"].set_style_arc_color(
            kit.c(_color(p, th, refs["mem"]["sc"])), lv.PART.INDICATOR)
        refs["mem"]["val"].set_text("%.0f%%" % p)
        refs["mem"]["sub"].set_text("%s / %s" % (
            _fmt_gb(mem.get("used_mb")), _fmt_gb(mem.get("total_mb"))))
        speed = mem.get("speed")
        if speed:
            mtype = mem.get("type") or ""
            refs["mem"]["extra"].set_text(
                ("%s %d MT/s" % (mtype, speed)).strip())
        else:
            refs["mem"]["extra"].set_text("")

        gpu = m.get("gpu") or {}
        p = float(gpu.get("pct") or 0)
        refs["gpu"]["arc"].set_value(int(p))
        refs["gpu"]["arc"].set_style_arc_color(
            kit.c(_color(p, th, refs["gpu"]["sc"])), lv.PART.INDICATOR)
        refs["gpu"]["val"].set_text("%.0f%%" % p if gpu else "--")
        name = str(gpu.get("name", ""))
        for junk in ("NVIDIA ", "GeForce ", " Laptop GPU", " Laptop"):
            name = name.replace(junk, "")
        refs["gpu"]["sub"].set_text(name[:14] or "--")
        if gpu:
            refs["gpu"]["extra"].set_text("%s · %d°C" % (
                _fmt_gb(gpu.get("mem_used_mb")), gpu.get("temp") or 0))
        else:
            refs["gpu"]["extra"].set_text("")

        d = m.get("disk") or []
        for i, row in enumerate(disk_rows):
            if i < len(d):
                item = d[i]
                pct = float(item.get("pct") or 0)
                total_gb = float(item.get("total_gb") or 0)
                free_gb = item.get("free_gb")
                if free_gb is None:
                    free_gb = total_gb - float(item.get("used_gb") or 0)
                free_gb = float(free_gb)
                row["name"].set_text(str(item.get("n", "--")))
                row["fill"].set_width(max(2, int(106 * pct / 100)))
                row["fill"].set_style_bg_color(kit.c(_color(pct, th)), 0)
                row["pct"].set_text("%.0f%%" % pct)
                row["cap"].set_text("%s 可用，共 %s" % (
                    _fmt_size(free_gb), _fmt_size(total_gb)))
            else:
                row["name"].set_text("--")
                row["fill"].set_width(2)
                row["pct"].set_text("--")
                row["cap"].set_text("")

        net = m.get("net") or {}
        rx_lab.set_text("RX  " + _fmt_rate(net.get("rx_kbps")))
        tx_lab.set_text("TX  " + _fmt_rate(net.get("tx_kbps")))
        link = net.get("link_mbps") or 0
        link_lab.set_text("LINK %d Mbps" % link if link else "LINK --")

        up = m.get("uptime_s") or 0
        up_lab.set_text("运行 %d 小时 %d 分" % (up // 3600, (up % 3600) // 60))
        b = m.get("batt") or {}
        if b:
            batt_lab.set_text("电池 %d%% · %s" % (
                b.get("pct", 0), "已插电" if b.get("plugged") else "放电中"))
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
