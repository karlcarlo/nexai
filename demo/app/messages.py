# 消息存储：内存最近 N 条 + JSON 落盘，去重、过期裁剪、未读统计。
# 只被 UI 线程读写；MQTT 工作线程通过 App.push_message() 投递。

import json
import os
import time

DEFAULT_LIMIT = 50


def _path():
    home = os.getenv("HOME") or ""
    return os.getenv("NEXAI_MSGS") or (home + "/.config/nexai/messages.json")


class Store:
    def __init__(self, limit=DEFAULT_LIMIT):
        self.limit = limit
        self.items = []          # 新的在前
        self._ids = {}           # id -> True，用于去重
        self.load()

    # ---------- 持久化 ----------

    def load(self):
        try:
            with open(_path(), "r") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            data = data.get("messages") or []
        if not isinstance(data, list):
            return
        for m in data[: self.limit]:
            if not isinstance(m, dict):
                continue
            mid = m.get("id")
            if not mid or mid in self._ids:
                continue
            self._ids[mid] = True
            self.items.append(m)

    def save(self):
        path = _path()
        d = path[: path.rfind("/")] if "/" in path else "."
        try:
            if d and not _exists(d):
                os.mkdir(d)
        except OSError:
            pass
        tmp = path + ".tmp"
        try:
            with open(tmp, "w") as f:
                json.dump({"version": 1, "messages": self.items[: self.limit]}, f)
            try:
                os.remove(path)
            except OSError:
                pass
            os.rename(tmp, path)
        except OSError as e:
            print("messages save failed:", e)

    # ---------- 增删查 ----------

    def add(self, msg):
        """返回 True 表示新消息；重复 id / 过期 / 格式不对返回 False。"""
        if not isinstance(msg, dict):
            return False
        mid = msg.get("id")
        title = msg.get("title")
        if not mid or not title:
            return False
        if mid in self._ids:
            return False
        if msg.get("level") not in ("info", "warn", "urgent"):
            msg["level"] = "info"
        ts = msg.get("ts")
        if not isinstance(ts, (int, float)) or ts <= 0:
            msg["ts"] = int(time.time())
            ts = msg["ts"]
        ttl = msg.get("ttl")
        if isinstance(ttl, (int, float)) and ttl > 0 and ts + ttl < time.time():
            return False
        self._ids[mid] = True
        self.items.insert(0, msg)
        if len(self.items) > self.limit:
            drop = self.items.pop()
            self._ids.pop(drop.get("id"), None)
        return True

    def prune(self):
        """剔除已过期的消息；返回是否发生删除。"""
        now = time.time()
        keep = []
        changed = False
        for m in self.items:
            ttl = m.get("ttl")
            if isinstance(ttl, (int, float)) and ttl > 0 and m.get("ts", 0) + ttl < now:
                self._ids.pop(m.get("id"), None)
                changed = True
                continue
            keep.append(m)
        if changed:
            self.items = keep
        return changed

    def unread(self):
        n = 0
        for m in self.items:
            if not m.get("read"):
                n += 1
        return n

    def mark_all_read(self):
        for m in self.items:
            m["read"] = True

    def clear(self):
        self.items = []
        self._ids = {}


def _exists(path):
    try:
        os.stat(path)
        return True
    except OSError:
        return False
