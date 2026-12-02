# 图元图标：18x18 画布，2px 描边、圆头，全部用基础对象绘制，不依赖图片。
# 统一风格：线性、等粗、直角端点，和仪表盘风格一致。

import math

import lvgl as lv

from app import kit

S = 18  # 设计画布尺寸


def _apply(line, ox, oy, pts, width):
    """把折线点集写进 line 对象；坐标可负，内部归一化到非负并同步位置/尺寸。"""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    minx, miny = min(xs), min(ys)
    norm = [{"x": int(p[0] - minx), "y": int(p[1] - miny)} for p in pts]
    line.set_points(norm, len(norm))
    line.set_size(int(max(xs) - minx + width), int(max(ys) - miny + width))
    line.set_pos(int(ox + minx), int(oy + miny))


def _stroke(parent, ox, oy, pts, width, color):
    line = lv.line(parent)
    line.set_style_line_width(width, 0)
    line.set_style_line_color(kit.c(color), 0)
    line.set_style_line_rounded(True, 0)
    _apply(line, ox, oy, pts, width)
    return line


def _ring(parent, x, y, d, color, w=2):
    o = kit.box(parent, x, y, d, d, None, radius=d // 2,
                border=w, border_color=color)
    return o


# ---------- Dock 图标 ----------

def mic(parent, x, y, color):
    """麦克风：胶囊 + 支架 + 底座。"""
    kit.box(parent, x + 6, y + 1, 6, 9, color, radius=3)
    _stroke(parent, x, y, [(3, 8), (3, 10), (9, 10), (9, 8)], 2, color)
    _stroke(parent, x, y, [(9, 10), (9, 15)], 2, color)
    _stroke(parent, x, y, [(6, 15), (12, 15)], 2, color)


def note(parent, x, y, color):
    """音符：符头 + 符干 + 符尾。"""
    kit.box(parent, x + 2, y + 11, 6, 5, color, radius=3)
    _stroke(parent, x, y, [(8, 13), (8, 4), (14, 6)], 2, color)


def envelope(parent, x, y, color):
    """信封：外框 + 折角。"""
    kit.box(parent, x + 1, y + 4, 16, 11, None, radius=2, border=2, border_color=color)
    _stroke(parent, x, y, [(2, 5), (9, 11), (16, 5)], 2, color)


def photo(parent, x, y, color):
    """相片：外框 + 山形 + 太阳。"""
    kit.box(parent, x + 1, y + 3, 16, 12, None, radius=2, border=2, border_color=color)
    kit.dot(parent, x + 4, y + 6, 3, color)
    _stroke(parent, x, y, [(3, 13), (7, 8), (11, 13), (13, 11), (15, 13)], 2, color)


def wrench(parent, x, y, color):
    """扳手：斜柄 + 开口头。"""
    _stroke(parent, x, y, [(4, 14), (11, 7)], 2, color)
    kit.box(parent, x + 10, y + 2, 5, 5, None, radius=2, border=2, border_color=color)
    kit.dot(parent, x + 2, y + 13, 3, color)


def gear(parent, x, y, color):
    """齿轮：外圈 + 中心 + 四向齿。"""
    _ring(parent, x + 3, y + 3, 12, color, 2)
    kit.dot(parent, x + 7, y + 7, 4, color)
    _stroke(parent, x, y, [(9, 0), (9, 2)], 2, color)
    _stroke(parent, x, y, [(9, 16), (9, 18)], 2, color)
    _stroke(parent, x, y, [(0, 9), (2, 9)], 2, color)
    _stroke(parent, x, y, [(16, 9), (18, 9)], 2, color)


def gauge(parent, x, y, color):
    """仪表盘：表圈 + 指针 + 轴心。"""
    kit.box(parent, x + 2, y + 3, 13, 13, None, radius=7,
            border=2, border_color=color)
    _stroke(parent, x, y, [(8.5, 9.5), (12, 5.5)], 2, color)
    kit.dot(parent, x + 7, y + 8, 3, color)


DOCK_ICONS = {
    "home": mic,
    "messages": envelope,
    "dash": gauge,
    "photo": photo,
    "tools": wrench,
    "settings": gear,
}


def dock_icon(key, parent, x, y, color):
    fn = DOCK_ICONS.get(key)
    if fn is None:
        return
    fn(parent, x, y, color)


# ---------- 状态图标 ----------

def wifi_bars(parent, x, y, bars, active, idle):
    """4 格信号：bars 为点亮的格数（0-4）。"""
    for i in range(4):
        h = 3 + i * 3
        kit.box(parent, x + i * 5, y + (12 - h), 3, h,
                active if i < bars else idle, radius=1)


def power(parent, x, y, color, muted, pct=None):
    """电源：市电画插头，电池画电量条。"""
    if pct is None:
        # 市电：电源符号（圆环 + 顶部竖线）
        kit.box(parent, x + 1, y + 3, 13, 13, None, radius=7,
                border=2, border_color=color)
        _stroke(parent, x, y, [(7.5, 0), (7.5, 8)], 2, color)
        return
    kit.box(parent, x, y + 2, 15, 10, None, radius=2, border=2, border_color=color)
    kit.box(parent, x + 15, y + 5, 2, 4, color, radius=1)
    fill = max(1, int(11 * pct / 100))
    col = color if pct > 25 else muted
    kit.box(parent, x + 2, y + 4, fill, 6, col, radius=1)


def sun(parent, x, y, color):
    kit.dot(parent, x + 5, y + 5, 9, color)
    for i in range(8):
        a = math.radians(i * 45)
        r1, r2 = 8.0, 10.5
        _stroke(parent, x, y, [
            (8 + r1 * math.sin(a), 9 - r1 * math.cos(a)),
            (8 + r2 * math.sin(a), 9 - r2 * math.cos(a)),
        ], 1, color)


def cloud(parent, x, y, color):
    kit.box(parent, x + 3, y + 8, 17, 9, None, radius=5, border=2, border_color=color)
    kit.box(parent, x + 6, y + 4, 9, 9, None, radius=5, border=2, border_color=color)


def rain(parent, x, y, color):
    cloud(parent, x, y - 3, color)
    for i, dx in enumerate((5, 9, 13)):
        _stroke(parent, x, y, [(dx, 15), (dx - 1, 18)], 2, color)


def partly(parent, x, y, color):
    kit.dot(parent, x + 2, y + 2, 7, color)
    kit.box(parent, x + 5, y + 9, 12, 7, None, radius=4, border=2, border_color=color)


WEATHER_ICONS = {
    "sun": sun,
    "cloud": cloud,
    "rain": rain,
    "partly": partly,
}


def weather(key, parent, x, y, color):
    fn = WEATHER_ICONS.get(key, sun)
    fn(parent, x, y, color)


# ---------- 表盘 ----------

def _hand_pts(length, angle_deg):
    a = math.radians(angle_deg)
    return [(0.0, 0.0), (length * math.sin(a), -length * math.cos(a))]


def hand(parent, cx, cy, length, angle_deg, width, color):
    """从 (cx,cy) 画一根指针，angle 以 12 点方向为 0、顺时针为正。"""
    return _stroke(parent, cx, cy, _hand_pts(length, angle_deg), width, color)


def hand_set(line, cx, cy, length, angle_deg, width):
    """原地更新指针角度（不重建对象，避免每秒产生垃圾对象）。"""
    _apply(line, cx, cy, _hand_pts(length, angle_deg), width)


def dial_ticks(parent, cx, cy, r, color, accent):
    for i in range(12):
        a = math.radians(i * 30)
        d = 5 if i % 3 == 0 else 3
        px = cx + r * math.sin(a) - d / 2
        py = cy - r * math.cos(a) - d / 2
        kit.dot(parent, int(px), int(py), d, accent if i % 3 == 0 else color)
