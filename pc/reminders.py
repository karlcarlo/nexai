#!/usr/bin/env python3
"""定时提醒：读 reminders.json，到点把待办推到桌宠。

reminders.json 示例（放在 pc/ 目录，或 --file 指定）：
[
  {"at": "09:30", "title": "站会",     "days": [1,2,3,4,5]},
  {"at": "18:10", "title": "写日报",   "days": [1,2,3,4,5]},
  {"at": "10:00", "title": "周会",     "days": [1]},
  {"at": "20:00", "title": "提醒吃药", "days": [1,2,3,4,5,6,7], "level": "warn"}
]
days: 1=周一 … 7=周日；省略表示每天。

用法：
    python reminders.py --once             # 检查一次（计划任务用）
    python reminders.py --loop             # 常驻，每 30s 检查
    python reminders.py --once --dry-run
    python reminders.py --once --now 09:30 # 测试：把"现在"当成 09:30
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nexai_push import push, DEFAULT_HOST, DEFAULT_PORT, DEFAULT_DEVICE  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

WEEKDAY = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 7}  # Python 周一是 0


def _base_dir():
    base = os.getenv("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "nexai")


def _default_file():
    here = os.path.dirname(os.path.abspath(__file__))
    cfg = os.path.join(_base_dir(), "reminders.json")
    return cfg if os.path.exists(cfg) else os.path.join(here, "reminders.json")


def _state_path():
    return os.path.join(_base_dir(), "reminders_state.json")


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


def load_reminders(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        data = data.get("reminders") or []
    return [r for r in data if isinstance(r, dict) and r.get("at") and r.get("title")]


def _at_minutes(text):
    try:
        hh, mm = text.strip().split(":")
        return int(hh) * 60 + int(mm)
    except (ValueError, AttributeError):
        return None


def due_now(reminders, today, weekday, now_min, window):
    """返回 [(idx, reminder)]：落在 [at, at+window) 且今天没发过。"""
    out = []
    for i, r in enumerate(reminders):
        at = _at_minutes(r["at"])
        if at is None:
            continue
        days = r.get("days") or [1, 2, 3, 4, 5, 6, 7]
        if weekday not in days:
            continue
        if at <= now_min < at + max(1, window // 60):
            out.append((i, r))
    return out


def run_once(args):
    path = args.file or _default_file()
    if not os.path.exists(path):
        if not args.quiet:
            print("没有提醒文件: %s" % path)
        return 0
    reminders = load_reminders(path)

    if args.now:
        hh, mm = args.now.split(":")
        now_min = int(hh) * 60 + int(mm)
        t = time.localtime()
        today, weekday = time.strftime("%Y-%m-%d", t), WEEKDAY[t.tm_wday]
    else:
        t = time.localtime()
        now_min = t.tm_hour * 60 + t.tm_min
        today, weekday = time.strftime("%Y-%m-%d", t), WEEKDAY[t.tm_wday]

    state = load_state()
    fired = set(state.get(today) or [])
    due = [(i, r) for i, r in due_now(reminders, today, weekday, now_min, args.window)
           if i not in fired]

    if not due:
        if not args.quiet:
            print("没有到点的提醒")
        return 0

    for i, r in due:
        title = r.get("title", "提醒")
        body = r.get("body") or ("到点了：%s" % r["at"])
        level = r.get("level", "info")
        if args.dry_run:
            print("[dry-run] %s | %s | %s" % (title, level, body))
        else:
            try:
                push(title, body, level=level, source="calendar",
                     host=args.host, port=args.port, device=args.device)
                print("已推送: %s" % title)
            except Exception as e:  # noqa: BLE001
                print("推送失败: %s" % e, file=sys.stderr)
                continue
        fired.add(i)

    if args.dry_run:
        return 0  # dry-run 不落状态，避免把当天真实提醒吞掉

    state[today] = sorted(fired)
    # 只保留最近 7 天，避免状态文件无限增长
    if len(state) > 8:
        for k in sorted(state.keys())[:-7]:
            state.pop(k, None)
    save_state(state)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="nexai 定时提醒")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--interval", type=int, default=30)
    ap.add_argument("--window", type=int, default=300, help="到点后多少秒内仍触发")
    ap.add_argument("--file", default=None)
    ap.add_argument("--now", default=None, help="测试用：HH:MM")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--device", default=DEFAULT_DEVICE)
    args = ap.parse_args(argv)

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
