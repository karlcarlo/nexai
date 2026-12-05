# 运行时状态：主题、时钟样式、天气、网络、电源。
# 现在大部分是本地探测 + 缺省值；后续接 FastAPI 配置时，只需替换 load()/poll()。

import os

try:
    import json
except ImportError:  # 极少见
    json = None


def _read_wifi_bars():
    """从 /proc/net/wireless 取链路质量，映射到 0-4 格；取不到返回 -1。"""
    try:
        with open("/proc/net/wireless", "r") as f:
            lines = f.read().split("\n")
    except OSError:
        return -1
    for line in lines:
        if ":" not in line:
            continue
        parts = line.replace(":", " ").split()
        if len(parts) < 4:
            continue
        try:
            # 列: iface | status(0000) | quality | level | noise ...
            q = float(parts[2].rstrip("."))
        except ValueError:
            continue
        # cfg80211 驱动通常给出 0-70；少数给出 0-100
        pct = q * 100.0 / 70.0 if q <= 70 else q
        if pct >= 70:
            return 4
        if pct >= 50:
            return 3
        if pct >= 30:
            return 2
        if pct >= 10:
            return 1
        return 0
    return -1


def _read_power():
    """Pi 3B 是 5V 供电，没有电池；有电池的平台走 /sys/class/power_supply。"""
    try:
        names = os.listdir("/sys/class/power_supply")
    except OSError:
        names = []
    for n in names:
        base = "/sys/class/power_supply/" + n
        try:
            with open(base + "/capacity") as f:
                pct = int(f.read().strip())
            return {"src": "battery", "pct": pct}
        except (OSError, ValueError):
            continue
    return {"src": "mains", "pct": 100}


class State:
    def __init__(self):
        self.theme_key = os.getenv("NEXAI_THEME") or "classic"
        self.clock_style = os.getenv("NEXAI_CLOCK") or "digital"  # digital | analog
        # 开机默认落在仪表盘页（可用 NEXAI_PAGE 覆盖，调试/截图用）
        self.page = os.getenv("NEXAI_PAGE") or "dash"
        if self.clock_style not in ("digital", "analog"):
            self.clock_style = "digital"
        if self.page not in ("home", "messages", "dash", "tools", "settings"):
            self.page = "dash"

        # 天气：没有联网 API 时用这份占位，接入后由后台线程覆盖
        self.weather = {"city": "杭州", "cond": "sun", "temp": 24, "hum": 52}
        self.wifi = {"bars": _read_wifi_bars()}
        self.power = _read_power()

        self.load_overrides()

    def load_overrides(self):
        """~/.config/nexai/state.json 可覆盖默认（为将来 Web 配置留的入口）。"""
        if json is None:
            return
        home = os.getenv("HOME") or ""
        path = os.getenv("NEXAI_STATE") or (home + "/.config/nexai/state.json")
        try:
            with open(path) as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        w = data.get("weather")
        if w:
            self.weather.update(w)
        if data.get("clock_style") in ("digital", "analog"):
            self.clock_style = data["clock_style"]

    def refresh_net(self):
        bars = _read_wifi_bars()
        if bars >= 0:
            self.wifi["bars"] = bars
