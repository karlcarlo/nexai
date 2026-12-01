# 三套主题令牌（Classic / Cat / Tupi Warm）
# 所有页面只通过 token 取色，切换主题时整体重建即可。


class Theme:
    __slots__ = (
        "key", "name", "bg", "panel", "panel2", "line",
        "accent", "accent2", "text", "muted", "warn",
    )

    def __init__(self, key, name, bg, panel, panel2, line,
                 accent, accent2, text, muted, warn):
        self.key = key
        self.name = name
        self.bg = bg
        self.panel = panel
        self.panel2 = panel2
        self.line = line
        self.accent = accent
        self.accent2 = accent2
        self.text = text
        self.muted = muted
        self.warn = warn


THEMES = [
    # 深色科技风：近黑底 + 冷蓝强调
    Theme("classic", "经典",
          0x0B0E13, 0x141A22, 0x1B2431, 0x28323F,
          0x4C9AFF, 0x2ED3A7, 0xE8EFF7, 0x7C8A9C, 0xFFB020),
    # 柔和浅色系：奶白底 + 粉色点缀
    Theme("cat", "猫系",
          0xFDF5F7, 0xFFFFFF, 0xFFF0F4, 0xF2DCE3,
          0xFF7EA8, 0x7FC8BC, 0x4A3F45, 0xA78E97, 0xF2A65A),
    # 复古暖棕：木色 + 琥珀强调
    Theme("tupi", "暖调",
          0x1E1712, 0x2A2118, 0x362A1E, 0x4B3A28,
          0xE0A45E, 0x9FBF7A, 0xF3E6D3, 0xA98E72, 0xD9704F),
]


def theme_by_key(key):
    for t in THEMES:
        if t.key == key:
            return t
    return THEMES[0]
