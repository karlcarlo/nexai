# 三套主题令牌（Classic / Cat / Tupi Warm）
# v2 增加了层次用色：背景渐变两端、卡面高光、次级/三级文字、网格线。
# 对比度按 WCAG：主文字 >= 7:1，次级 >= 4.5:1，弱化标签 >= 3:1。

import lvgl as lv


class Theme:
    __slots__ = (
        "key", "name",
        "bg_top", "bg_bot", "grid", "frame",
        "panel", "panel_hi", "line", "line_soft",
        "text", "muted", "dim",
        "accent", "accent2", "accent3", "warn", "danger",
    )

    def __init__(self, key, name, bg_top, bg_bot, grid, frame,
                 panel, panel_hi, line, line_soft,
                 text, muted, dim, accent, accent2, accent3, warn, danger):
        self.key = key
        self.name = name
        self.bg_top = bg_top
        self.bg_bot = bg_bot
        self.grid = grid
        self.frame = frame
        self.panel = panel
        self.panel_hi = panel_hi
        self.line = line
        self.line_soft = line_soft
        self.text = text
        self.muted = muted
        self.dim = dim
        self.accent = accent
        self.accent2 = accent2
        self.accent3 = accent3
        self.warn = warn
        self.danger = danger


THEMES = [
    # 深色科技风：近黑底 + 冷蓝强调
    Theme("classic", "经典",
          0x0B0E13, 0x0E1218, 0x10151B, 0x1F2833,
          0x151B24, 0x1D2633, 0x28323F, 0x1E2732,
          0xE9F0F8, 0x8796A9, 0x5E6B7C,
          0x4C9AFF, 0x35D6AC, 0x9B8CFF, 0xFFB020, 0xFF5C5C),
    # 柔和浅色系：奶白底 + 粉色点缀
    Theme("cat", "猫系",
          0xFDEDF2, 0xFAE3EA, 0xFCEFF3, 0xF0D5DE,
          0xFFFFFF, 0xFFF3F7, 0xF0DAE2, 0xF8E8EE,
          0x3F353B, 0x6F636A, 0x8A7C84,
          0xFF7EA8, 0x59BFAE, 0x7E8CF0, 0xEF9A4B, 0xE5484D),
    # 复古暖棕：木色 + 琥珀强调
    Theme("tupi", "暖调",
          0x1B1410, 0x1F1711, 0x231A13, 0x4A3826,
          0x2B2119, 0x3A2D20, 0x4E3B29, 0x3A2B1E,
          0xF4E7D4, 0xA78C70, 0x7C6650,
          0xE3A75F, 0x9DBE78, 0xCE7E86, 0xD9704F, 0xC8543F),
]


def theme_by_key(key):
    for t in THEMES:
        if t.key == key:
            return t
    return THEMES[0]
