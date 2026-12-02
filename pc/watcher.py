#!/usr/bin/env python3
"""nexai 系统告警：磁盘 / 内存 / CPU 超阈值时推送到桌宠。

Windows 上用计划任务 + pythonw 后台跑（见 docs/windows.md）：
    pythonw.exe watcher.py --loop
Linux/macOS 上可以 systemd --user 或直接 nohup。

用法：
    python watcher.py --list             # 打印当前指标，不推送
    python watcher.py --once             # 检查一次就退出
    python watcher.py --loop             # 常驻，默认每 60s 检查
    python watcher.py --once --dry-run   # 只打印将要推送的内容
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nexai_push import push, DEFAULT_HOST, DEFAULT_PORT, DEFAULT_DEVICE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# ---------- 指标 ----------

def _ps(command, timeout=15):
    """跑一段 PowerShell，返回 stdout（失败返回空串）。"""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, timeout=timeout,
            creationflags=_NO_WINDOW,
        )
        return out.stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def _num(text):
    try:
        return float(text.replace(",", ".").replace("%", "").strip())
    except ValueError:
        return None


def cpu_pct():
    if os.name == "nt":
        v = _num(_ps("(Get-Counter '\\Processor(_Total)\\% Processor Time' "
                     "-SampleInterval 1 -MaxSamples 1).CounterSamples.CookedValue"))
        return v
    try:
        def snap():
            with open("/proc/stat") as f:
                parts = f.readline().split()[1:]
            vals = [int(x) for x in parts]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            return sum(vals), idle
        t1, i1 = snap()
        time.sleep(0.3)
        t2, i2 = snap()
        if t2 == t1:
            return 0.0
        return (1.0 - (i2 - i1) / (t2 - t1)) * 100.0
    except Exception:  # noqa: BLE001
        return None


def mem_pct():
    if os.name == "nt":
        raw = _ps("Get-CimInstance Win32_OperatingSystem | "
                  "Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json")
        try:
            d = json.loads(raw)
            total = float(d["TotalVisibleMemorySize"])
            free = float(d["FreePhysicalMemory"])
            return (1.0 - free / total) * 100.0
        except Exception:  # noqa: BLE001
            return None
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, _, rest = line.partition(":")
                info[k] = int(rest.split()[0])
        total = info["MemTotal"]
        avail = info.get("MemAvailable", info.get("MemFree", 0))
        return (1.0 - avail / total) * 100.0
    except Exception:  # noqa: BLE001
        return None


def drives():
    if os.name != "nt":
        return ["/"]
    out = []
    for letter in "CDEFGHIJ":
        p = "%s:\\" % letter
        if os.path.exists(p):
            out.append(p)
    return out


def disk_rows(min_free_pct):
    rows = []
    for d in drives():
        try:
            u = shutil.disk_usage(d)
        except OSError:
            continue
        if u.total <= 0:
            continue
        free_pct = u.free * 100.0 / u.total
        rows.append({
            "key": "disk:%s" % d,
            "label": d,
            "free_pct": free_pct,
            "free_gb": u.free / float(1 << 30),
            "alert": free_pct < min_free_pct,
        })
    return rows


# ---------- 状态（冷却） ----------

def _state_path():
    base = os.getenv("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "nexai", "watch_state.json")


def load_state():
    try:
        with open(_state_path(), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state):
    path = _state_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except OSError:
        pass


# ---------- 主逻辑 ----------

def collect(args):
    """返回 [(key, title, body, level)]，已过滤冷却。"""
    state = load_state()
    now = time.time()
    out = []

    for row in disk_rows(args.disk_min):
        if not row["alert"]:
            continue
        last = state.get(row["key"], 0)
        if now - last < args.cooldown:
            continue
        level = "urgent" if row["free_pct"] < args.disk_min / 2 else "warn"
        out.append((row["key"], "磁盘空间告急",
                    "%s 剩余 %.1f%%（%.1f GB 可用）" % (
                        row["label"], row["free_pct"], row["free_gb"]), level))

    mem = mem_pct()
    if mem is not None and mem > args.mem_max and now - state.get("mem", 0) >= args.cooldown:
        out.append(("mem", "内存占用偏高", "当前 %.0f%%，高于 %d%% 阈值" % (mem, args.mem_max), "warn"))

    cpu = cpu_pct()
    if cpu is not None and cpu > args.cpu_max and now - state.get("cpu", 0) >= args.cooldown:
        out.append(("cpu", "CPU 占用偏高", "当前 %.0f%%，高于 %d%% 阈值" % (cpu, args.cpu_max), "warn"))

    return out, state


def run_once(args):
    if args.list:
        for row in disk_rows(args.disk_min):
            print("%-6s 可用 %5.1f%%  %6.1f GB" % (row["label"], row["free_pct"], row["free_gb"]))
        mem = mem_pct()
        cpu = cpu_pct()
        print("mem   %s%%" % ("%.0f" % mem if mem is not None else "n/a"))
        print("cpu   %s%%" % ("%.0f" % cpu if cpu is not None else "n/a"))
        return 0

    alerts, state = collect(args)
    if not alerts:
        if not args.quiet:
            print("一切正常，无告警")
        return 0

    now = time.time()
    for key, title, body, level in alerts:
        if args.dry_run:
            print("[dry-run] %s | %s | %s" % (title, level, body))
        else:
            try:
                push(title, body, level=level, source="system",
                     host=args.host, port=args.port, device=args.device)
                print("已推送: %s - %s" % (title, body))
            except Exception as e:  # noqa: BLE001
                print("推送失败: %s" % e, file=sys.stderr)
                continue
        if not args.dry_run:
            state[key] = now
    if not args.dry_run:
        save_state(state)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="nexai 系统告警推送")
    ap.add_argument("--loop", action="store_true", help="常驻循环")
    ap.add_argument("--once", action="store_true", help="检查一次就退出（默认）")
    ap.add_argument("--list", action="store_true", help="只打印指标")
    ap.add_argument("--dry-run", action="store_true", help="不真的推送")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--disk-min", type=float, default=10.0, help="磁盘可用百分比下限")
    ap.add_argument("--mem-max", type=float, default=90.0)
    ap.add_argument("--cpu-max", type=float, default=92.0)
    ap.add_argument("--cooldown", type=int, default=1800, help="同一告警的冷却秒数")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--device", default=DEFAULT_DEVICE)
    args = ap.parse_args(argv)

    if args.list:
        return run_once(args)
    if args.loop:
        while True:
            try:
                run_once(args)
            except Exception as e:  # noqa: BLE001
                print("检查异常: %s" % e, file=sys.stderr)
            time.sleep(args.interval)
    return run_once(args)


if __name__ == "__main__":
    sys.exit(main())
