#!/usr/bin/env python3
"""采集 Windows 运行指标，经 MQTT 推到桌宠仪表盘。

一次采样包含：CPU（占用/频率/核心）、内存、磁盘各分区、GPU（nvidia-smi）、
网络收发速率、CPU/GPU 温度、开机时长、电池（笔记本）。

用法：
    python metrics.py --once --dry-run     # 采样一次，打印 JSON
    python metrics.py --once               # 采样一次并推送
    python metrics.py --loop               # 常驻，默认每 3 秒推送
    python metrics.py --loop --interval 2
"""

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nexai_push import MqttPublisher, DEFAULT_HOST, DEFAULT_PORT, DEFAULT_DEVICE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

try:
    import psutil
except ImportError:  # 纯标准库兜底
    psutil = None

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_CPU_NAME = platform.processor() or ""

# SMBIOS 内存类型码 → 名称
_MEM_TYPES = {20: "DDR", 21: "DDR2", 22: "DDR2", 24: "DDR3", 26: "DDR4", 34: "DDR5"}
_GPU_CMD = ["nvidia-smi",
            "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
            "--format=csv,noheader,nounits"]


# ---------- 单项采集 ----------

def _run(cmd, timeout=3):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                             creationflags=_NO_WINDOW)
        return out.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def gpu_info():
    """nvidia-smi 优先；没有就退化成 WMI 里的显卡名。"""
    line = _run(_GPU_CMD)
    if line:
        parts = [p.strip() for p in line.split("\n")[0].split(",")]
        if len(parts) >= 5:
            try:
                return {
                    "name": parts[0],
                    "pct": int(float(parts[1])),
                    "mem_used_mb": int(float(parts[2])),
                    "mem_total_mb": int(float(parts[3])),
                    "temp": int(float(parts[4])),
                }
            except ValueError:
                pass
    return None


def cpu_temp():
    """台式机常常读不到；笔记本一般有 MSAcpi 热区。失败返回 None。"""
    if os.name != "nt":
        return None
    raw = _run(["powershell", "-NoProfile", "-Command",
                "(Get-CimInstance -Namespace root/wmi -ClassName "
                "MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue | "
                "Select-Object -First 1).CurrentTemperature"], timeout=4)
    try:
        return round(int(raw) / 10.0 - 273.15, 1)
    except (TypeError, ValueError):
        return None


def os_version():
    """Windows 11 26H2 这种格式：用 build 号判 10/11（ProductName 在 11 上仍写 10），
    再拼注册表里的 DisplayVersion（24H2 / 25H2 / 26H2 …）。"""
    if os.name != "nt":
        return sys.platform
    display = ""
    build = 0
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion") as k:
            try:
                display = str(winreg.QueryValueEx(k, "DisplayVersion")[0])
            except OSError:
                display = ""
            try:
                build = int(str(winreg.QueryValueEx(k, "CurrentBuild")[0]))
            except (OSError, ValueError):
                build = 0
    except Exception:  # noqa: BLE001
        pass
    if not build:
        try:
            build = int(platform.version().split(".")[2])
        except Exception:  # noqa: BLE001
            build = 0
    name = "Windows 11" if build >= 22000 else "Windows 10"
    return ("%s %s" % (name, display)).strip() if display else name


def mem_speed():
    """内存实际运行速度（MT/s）与代际；属于静态信息，启动时查一次即可。

    任务管理器「速度 5200 MT/秒」对应的是 ConfiguredClockSpeed（实际运行），
    而 Speed 是条子标称值（这里 5600），两者在 XMP/降频时会不一致。
    """
    if os.name != "nt":
        return None
    raw = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                "Get-CimInstance Win32_PhysicalMemory | Select-Object -First 1 "
                "ConfiguredClockSpeed,Speed,SMBIOSMemoryType | ConvertTo-Json -Compress"],
               timeout=6)
    try:
        d = json.loads(raw)
    except (ValueError, TypeError):
        return None
    try:
        speed = int(d.get("ConfiguredClockSpeed") or d.get("Speed") or 0)
    except (TypeError, ValueError):
        return None
    if speed <= 0:
        return None
    try:
        mtype = _MEM_TYPES.get(int(d.get("SMBIOSMemoryType") or 0), "")
    except (TypeError, ValueError):
        mtype = ""
    return {"speed": speed, "type": mtype}


def disks():
    out = []
    if psutil is not None:
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in (p.opts or "") or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except OSError:
                continue
            out.append({
                "n": p.mountpoint.rstrip("\\/") or p.mountpoint,
                "used_gb": round(u.used / (1 << 30), 1),
                "free_gb": round(u.free / (1 << 30), 1),
                "total_gb": round(u.total / (1 << 30), 1),
                "pct": round(u.percent, 1),
            })
        return out
    # 兜底：Windows 上直接扫盘符
    for letter in "CDEFG":
        root = "%s:\\" % letter
        if not os.path.exists(root):
            continue
        try:
            import shutil
            u = shutil.disk_usage(root)
        except OSError:
            continue
        out.append({
            "n": "%s:" % letter,
            "used_gb": round(u.used / (1 << 30), 1),
            "free_gb": round(u.free / (1 << 30), 1),
            "total_gb": round(u.total / (1 << 30), 1),
            "pct": round(u.used * 100.0 / u.total, 1),
        })
    return out


class PdhCpuPerf:
    """读 PDH 的 "% Processor Performance"（Task Manager 的实时频率就是这么算的）：
    实际频率 = 基准频率 × 该计数器 / 100，turbo 时可以超过 100%。

    psutil.cpu_freq() 在 Windows 上返回的是标称/最大频率，不随负载变化，
    所以仪表盘曾经一直显示 2.1 GHz，而 Task Manager 显示 4.0 GHz。
    """

    _PATH = "\\Processor Information(_Total)\\% Processor Performance"

    def __init__(self):
        self.ok = False
        self._pdh = None
        self._query = None
        self._counter = None
        self._val = None
        if os.name != "nt":
            return
        try:
            import ctypes

            class _Val(ctypes.Structure):
                _fields_ = [("CStatus", ctypes.c_ulong),
                            ("_pad", ctypes.c_ulong),
                            ("d", ctypes.c_double)]

            self._ctypes = ctypes
            self._Val = _Val
            pdh = ctypes.WinDLL("pdh.dll")
            q = ctypes.c_void_p()
            if pdh.PdhOpenQueryW(None, 0, ctypes.byref(q)) != 0:
                return
            c = ctypes.c_void_p()
            if pdh.PdhAddEnglishCounterW(q, ctypes.c_wchar_p(self._PATH), 0,
                                         ctypes.byref(c)) != 0:
                return
            pdh.PdhCollectQueryData(q)   # 首次采集做基线
            self._pdh, self._query, self._counter = pdh, q, c
            self._val = _Val()
            self.ok = True
        except Exception:  # noqa: BLE001
            self.ok = False

    def percent(self):
        """返回当前性能百分比（如 165.0），失败返回 None。"""
        if not self.ok:
            return None
        try:
            if self._pdh.PdhCollectQueryData(self._query) != 0:
                return None
            v = self._val
            if self._pdh.PdhGetFormattedCounterValue(
                    self._counter, 0x200, None,  # PDH_FMT_DOUBLE
                    self._ctypes.byref(v)) != 0:
                return None
            if v.CStatus != 0:
                return None
            return v.d
        except Exception:  # noqa: BLE001
            return None


class NetMeter:
    """用累计字节数算速率。"""

    def __init__(self):
        self.last = None
        self.last_t = None

    def sample(self):
        if psutil is None:
            return None
        io = psutil.net_io_counters()
        now = time.time()
        rx = tx = 0.0
        if self.last is not None and now > self.last_t:
            dt = now - self.last_t
            rx = (io.bytes_recv - self.last.bytes_recv) * 8 / 1000.0 / dt
            tx = (io.bytes_sent - self.last.bytes_sent) * 8 / 1000.0 / dt
        self.last = io
        self.last_t = now
        link = 0
        try:
            stats = psutil.net_if_stats()
            for name, st in stats.items():
                if st.isup and st.speed and "loopback" not in name.lower():
                    link = max(link, st.speed)
        except Exception:  # noqa: BLE001
            pass
        return {"rx_kbps": round(max(0.0, rx), 1), "tx_kbps": round(max(0.0, tx), 1),
                "link_mbps": int(link)}


# ---------- 采样 ----------

class Sampler:
    def __init__(self):
        self.net = NetMeter()
        self.gpu = gpu_info()
        self.temp = cpu_temp()
        self.tick = 0
        self.pdh = PdhCpuPerf()
        self.mem_static = mem_speed()
        if psutil is not None:
            psutil.cpu_percent(interval=None)  # 预热，下一次才有差值

    def sample(self):
        self.tick += 1
        p = {"ts": int(time.time()), "host": socket.gethostname()}
        p["os"] = os_version()

        if psutil is not None:
            # 第一次没有历史差值，阻塞 0.3s 取一个真实值
            cpu_pct = psutil.cpu_percent(interval=0.3 if self.tick == 1 else None)
            freq = psutil.cpu_freq()
            base = int((freq.max or freq.current or 0) if freq else 0)
            # 优先用 PDH 的动态频率；拿不到才退回 psutil 的标称值
            perf = self.pdh.percent()
            if perf is not None and base:
                cur = int(base * perf / 100.0)
            else:
                cur = int(freq.current) if freq else 0
            p["cpu"] = {
                "pct": round(cpu_pct, 1),
                "cores": psutil.cpu_count(logical=True),
                "freq": cur,
                "base": base,
                "name": _CPU_NAME,
            }
            vm = psutil.virtual_memory()
            p["mem"] = {"pct": round(vm.percent, 1),
                        "used_mb": int(vm.used / (1 << 20)),
                        "total_mb": int(vm.total / (1 << 20))}
            if self.mem_static:
                p["mem"]["speed"] = self.mem_static["speed"]
                if self.mem_static["type"]:
                    p["mem"]["type"] = self.mem_static["type"]
            try:
                bat = psutil.sensors_battery()
                if bat is not None:
                    p["batt"] = {"pct": int(bat.percent), "plugged": bool(bat.power_plugged)}
            except Exception:  # noqa: BLE001
                pass
            p["uptime_s"] = int(time.time() - psutil.boot_time())
        else:
            p["cpu"] = {"pct": 0, "cores": os.cpu_count() or 0, "freq": 0, "name": ""}
            p["mem"] = {"pct": 0, "used_mb": 0, "total_mb": 0}

        p["disk"] = disks()

        net = self.net.sample()
        if net:
            p["net"] = net

        # GPU 每 5 个周期刷一次（nvidia-smi 有 ~50ms 开销）
        if self.tick % 5 == 1:
            self.gpu = gpu_info()
        if self.gpu:
            p["gpu"] = self.gpu

        # CPU 温度更贵，每 20 个周期（约 1 分钟）刷一次
        if self.temp is not None or self.tick % 20 == 1:
            if self.tick % 20 == 1:
                self.temp = cpu_temp()
            if self.temp is not None:
                p["temp"] = {"cpu": self.temp}

        return p


# ---------- 主循环 ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description="nexai 仪表盘指标采集")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true", help="只打印，不推送")
    ap.add_argument("--interval", type=float, default=3.0)
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--device", default=DEFAULT_DEVICE)
    args = ap.parse_args(argv)

    topic = "nexai/%s/metrics" % args.device
    sampler = Sampler()

    if not args.loop:
        payload = sampler.sample()
        text = json.dumps(payload, ensure_ascii=False)
        if args.dry_run:
            print(text)
            return 0
        cli = MqttPublisher(args.host, args.port)
        cli.connect()
        cli.publish(topic, payload, qos=0, retain=True)
        cli.disconnect()
        print("已推送指标 %d 字节" % len(text))
        return 0

    # 常驻：保持长连接，断了就重连
    cli = None
    backoff = 2
    while True:
        try:
            if cli is None:
                cli = MqttPublisher(args.host, args.port)
                cli.connect()
                backoff = 2
            cli.publish(topic, sampler.sample(), qos=0, retain=True)
        except Exception as e:  # noqa: BLE001
            print("推送失败: %s（%ds 后重连）" % (e, backoff), file=sys.stderr)
            try:
                cli.disconnect()
            except Exception:  # noqa: BLE001
                pass
            cli = None
            time.sleep(backoff)
            backoff = min(backoff * 2, 60)
            continue
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
