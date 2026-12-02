# 轻量 UI 组件工厂：统一用主题 token 构建对象。
# v2 增加了卡片（渐变+描边）、微标签（拉丁小字宽字距）、状态胶囊、仪表边框。

import lvgl as lv

from app import fonts


def c(v):
    return lv.color_hex(v)


def no_scroll(o):
    try:
        o.remove_flag(lv.obj.FLAG.SCROLLABLE)
    except Exception:
        pass
    return o


def box(parent, x, y, w, h, bg=None, radius=0, border=0, border_color=0,
        border_side=None, pad=0, opa=lv.OPA.COVER):
    o = lv.obj(parent)
    o.set_pos(x, y)
    o.set_size(w, h)
    o.set_style_radius(radius, 0)
    o.set_style_pad_all(pad, 0)
    o.set_style_border_width(border, 0)
    if border:
        o.set_style_border_color(c(border_color), 0)
        if border_side is not None:
            o.set_style_border_side(border_side, 0)
    if bg is None:
        o.set_style_bg_opa(lv.OPA.TRANSP, 0)
    else:
        o.set_style_bg_color(c(bg), 0)
        o.set_style_bg_opa(opa, 0)
    no_scroll(o)
    return o


def card(parent, x, y, w, h, th, radius=18):
    """卡面：平涂 + 1px 描边 + 顶部受光高光。
    不用渐变：800x480 是 RGB565，浅渐变会出现明显色带，反而不精致。"""
    o = box(parent, x, y, w, h, bg=th.panel, radius=radius,
            border=1, border_color=th.line)
    box(o, 16, 1, w - 32, 1, th.panel_hi)
    return o


def label(parent, txt, x, y, font, color, w=None, align=None, opa=lv.OPA.COVER,
          letter_space=0):
    l = lv.label(parent)
    l.set_text(txt)
    l.set_style_text_font(font, 0)
    l.set_style_text_color(c(color), 0)
    l.set_style_text_opa(opa, 0)
    if letter_space:
        l.set_style_text_letter_space(letter_space, 0)
    if w is not None:
        l.set_width(w)
        l.set_style_text_align(align if align is not None else lv.TEXT_ALIGN.LEFT, 0)
    l.set_pos(x, y)
    return l


def micro(parent, txt, x, y, th, color=None, w=None, align=None):
    """小号拉丁标签：宽字距 + 弱化色，用来给数值配文（LOCAL TIME / LUNAR …）。"""
    return label(parent, txt, x, y, fonts.mont(14),
                 th.dim if color is None else color,
                 w=w, align=align, letter_space=3)


def chip(parent, x, y, w, h, txt, th, fg=None, bg=None, border=None,
         font=None):
    fg = th.muted if fg is None else fg
    o = box(parent, x, y, w, h, bg, radius=h // 2,
            border=1 if border or bg is None else 0, border_color=border or th.line)
    label(o, txt, 0, (h - 18) // 2, font or fonts.mont(14), fg, w=w,
          align=lv.TEXT_ALIGN.CENTER, letter_space=2)
    return o


def btn(parent, x, y, w, h, bg, radius, on_click=None,
        border=0, border_color=0, pressed=None):
    b = lv.button(parent)
    b.set_pos(x, y)
    b.set_size(w, h)
    b.set_style_radius(radius, 0)
    b.set_style_bg_color(c(bg), 0)
    b.set_style_bg_opa(lv.OPA.COVER, 0)
    b.set_style_border_width(border, 0)
    if border:
        b.set_style_border_color(c(border_color), 0)
    b.set_style_shadow_width(0, 0)
    b.set_style_pad_all(0, 0)
    if pressed is not None:
        b.set_style_bg_color(c(pressed), lv.STATE.PRESSED)
    if on_click is not None:
        b.add_event_cb(on_click, lv.EVENT.CLICKED, None)
    no_scroll(b)
    return b


def dot(parent, x, y, d, color):
    return box(parent, x, y, d, d, bg=color, radius=d // 2)


def glow_dot(parent, x, y, d, color, width=12, opa=120):
    o = dot(parent, x, y, d, color)
    o.set_style_shadow_width(width, 0)
    o.set_style_shadow_color(c(color), 0)
    o.set_style_shadow_opa(opa, 0)
    return o


def hline(parent, x, y, w, color):
    return box(parent, x, y, w, 1, bg=color)


def vline(parent, x, y, h, color):
    return box(parent, x, y, 1, h, bg=color)


def grid(parent, th, step=40, x0=0, y0=0, w=800, h=480):
    """极淡的网格，一次性静态绘制，给深色背景一点"图纸"质感。"""
    x = x0
    while x < x0 + w:
        vline(parent, x, y0, h, th.grid)
        x += step
    y = y0
    while y < y0 + h:
        hline(parent, x0, y, w, th.grid)
        y += step


def brackets(parent, th, inset=8, size=12, thick=1, color=None):
    """四角 L 形角标 + 外框，仪表盘既视感。"""
    color = th.frame if color is None else color
    box(parent, inset, inset, 800 - inset * 2, 480 - inset * 2,
        None, radius=4, border=thick, border_color=color)
    # 左上
    box(parent, inset, inset, size, 2, color)
    box(parent, inset, inset, 2, size, color)
    # 右上
    box(parent, 800 - inset - size, inset, size, 2, color)
    box(parent, 800 - inset - 2, inset, 2, size, color)
    # 左下
    box(parent, inset, 480 - inset - 2, size, 2, color)
    box(parent, inset, 480 - inset - size, 2, size, color)
    # 右下
    box(parent, 800 - inset - size, 480 - inset - 2, size, 2, color)
    box(parent, 800 - inset - 2, 480 - inset - size, 2, size, color)


def bg(parent, th):
    """整屏背景：竖向渐变 + 网格 + 角标。"""
    o = lv.obj(parent)
    o.set_pos(0, 0)
    o.set_size(800, 480)
    o.set_style_radius(0, 0)
    o.set_style_border_width(0, 0)
    o.set_style_pad_all(0, 0)
    o.set_style_bg_color(c(th.bg_top), 0)
    o.set_style_bg_grad_color(c(th.bg_bot), 0)
    o.set_style_bg_grad_dir(lv.GRAD_DIR.VER, 0)
    o.set_style_bg_opa(lv.OPA.COVER, 0)
    no_scroll(o)
    return o
