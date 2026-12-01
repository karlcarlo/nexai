# 轻量 UI 组件工厂：统一用主题 token 构建对象，避免各页面重复样板代码。

import lvgl as lv


def c(v):
    return lv.color_hex(v)


def no_scroll(o):
    try:
        o.clear_flag(lv.obj.FLAG.SCROLLABLE)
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
        o.set_style_bg_opa(lv.OPA.TRANSPARENT, 0)
    else:
        o.set_style_bg_color(c(bg), 0)
        o.set_style_bg_opa(opa, 0)
    no_scroll(o)
    return o


def label(parent, txt, x, y, font, color, w=None, align=None, opa=lv.OPA.COVER):
    l = lv.label(parent)
    l.set_text(txt)
    l.set_style_text_font(font, 0)
    l.set_style_text_color(c(color), 0)
    l.set_style_text_opa(opa, 0)
    if w is not None:
        l.set_width(w)
        l.set_style_text_align(align if align is not None else lv.TEXT_ALIGN.LEFT, 0)
    l.set_pos(x, y)
    return l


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


def hline(parent, x, y, w, color):
    return box(parent, x, y, w, 1, bg=color)


def vline(parent, x, y, h, color):
    return box(parent, x, y, 1, h, bg=color)
