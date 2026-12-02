#!/usr/bin/env python3
"""nexai 消息推送器：零依赖（只用标准库）MQTT 3.1.1 发布。

电脑端跑这个脚本，把通知推到 Pi 上的 broker（nexai/<device>/msg/in）。

用法：
    python3 nexai_push.py --title "构建完成" --body "耗时 2m13s" --level info --source build
    echo '{"title":"开会","body":"10 分钟后"}' | python3 nexai_push.py --stdin
    NEXAI_MQTT_HOST=192.168.31.181 python3 nexai_push.py -t "磁盘告警" -b "C 盘 6%" --level urgent

作为库：
    from nexai_push import push
    push("磁盘告警", "C 盘剩余 6%", level="urgent", source="system")
"""

import argparse
import json
import os
import socket
import sys
import time
import uuid

# Windows 控制台默认 GBK，输出中文/emoji 会抛 UnicodeEncodeError
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


def _load_config():
    r"""按优先级找配置文件：%APPDATA%\nexai\config.json → ~/.config/nexai/config.json。"""
    cands = []
    appdata = os.getenv("APPDATA")
    if appdata:
        cands.append(os.path.join(appdata, "nexai", "config.json"))
    cands.append(os.path.join(os.path.expanduser("~"), ".config", "nexai", "config.json"))
    for path in cands:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return {}


CFG = _load_config()
_MQTT = CFG.get("mqtt") or {}
DEFAULT_HOST = os.getenv("NEXAI_MQTT_HOST") or _MQTT.get("host") or "192.168.31.181"
DEFAULT_PORT = int(os.getenv("NEXAI_MQTT_PORT") or _MQTT.get("port") or 1883)
DEFAULT_DEVICE = os.getenv("NEXAI_DEVICE") or CFG.get("device_id") or "rasp3b"


def _encode_len(n):
    out = bytearray()
    while True:
        b = n % 128
        n //= 128
        if n:
            b |= 0x80
        out.append(b)
        if not n:
            return bytes(out)


def _encode_str(s):
    b = s.encode("utf-8") if isinstance(s, str) else s
    return len(b).to_bytes(2, "big") + b


class MqttPublisher:
    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, client_id=None,
                 user=None, password=None, timeout=6.0):
        self.host = host
        self.port = port
        self.client_id = client_id or ("nexai-pc-%s" % uuid.uuid4().hex[:8])
        self.user = user
        self.password = password
        self.timeout = timeout
        self.sock = None
        self._pid = 0

    # ---------- 连接 ----------

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), self.timeout)
        self.sock.settimeout(self.timeout)
        flags = 0x02  # clean session
        payload = _encode_str(self.client_id)
        if self.user:
            flags |= 0x80
            payload += _encode_str(self.user)
        if self.password:
            flags |= 0x40
            payload += _encode_str(self.password)
        var = _encode_str("MQTT") + bytes([4, flags]) + (60).to_bytes(2, "big")
        self.sock.sendall(bytes([0x10]) + _encode_len(len(var) + len(payload)) + var + payload)
        ack = self._recv_exact(4)
        if ack[0] != 0x20:
            raise RuntimeError("不是 CONNACK: %r" % ack)
        rc = ack[3]
        if rc != 0:
            raise RuntimeError("broker 拒绝连接，返回码 %d" % rc)

    # ---------- 发布 ----------

    def publish(self, topic, payload, qos=1, retain=False):
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload, ensure_ascii=False)
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        body = _encode_str(topic)
        header = 0x30
        if qos:
            self._pid = (self._pid + 1) % 65535 or 1
            body += self._pid.to_bytes(2, "big")
            header |= qos << 1
        if retain:
            header |= 0x01
        body += payload
        self.sock.sendall(bytes([header]) + _encode_len(len(body)) + body)
        if qos == 1:
            ack = self._recv_exact(4)
            if ack[0] != 0x40:
                raise RuntimeError("没收到 PUBACK: %r" % ack)

    def disconnect(self):
        if self.sock is not None:
            try:
                self.sock.sendall(b"\xe0\x00")
            except OSError:
                pass
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    # ---------- 底层 ----------

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise RuntimeError("连接被 broker 关闭")
            buf += chunk
        return buf


def make_message(title, body, level="info", source="manual", ttl=None, action=None):
    msg = {
        "id": uuid.uuid4().hex,
        "ts": int(time.time()),
        "level": level if level in ("info", "warn", "urgent") else "info",
        "source": source,
        "title": title,
        "body": body,
    }
    if ttl:
        msg["ttl"] = int(ttl)
    if action:
        msg["action"] = action
    return msg


def push(title, body, level="info", source="manual", host=DEFAULT_HOST,
         port=DEFAULT_PORT, device=DEFAULT_DEVICE, ttl=None, retries=2):
    """发一条消息；失败自动重试，仍失败则抛异常（调用方可落 outbox）。"""
    topic = "nexai/%s/msg/in" % device
    msg = make_message(title, body, level, source, ttl)
    last = None
    for _ in range(retries + 1):
        cli = MqttPublisher(host, port)
        try:
            cli.connect()
            cli.publish(topic, msg, qos=1)
            cli.disconnect()
            return msg
        except Exception as e:  # noqa: BLE001
            last = e
            try:
                cli.disconnect()
            except Exception:
                pass
            time.sleep(1)
    raise RuntimeError("推送失败: %s" % last)


def main(argv=None):
    ap = argparse.ArgumentParser(description="向 nexai 桌宠推送一条消息")
    ap.add_argument("-t", "--title", help="标题")
    ap.add_argument("-b", "--body", default="", help="正文")
    ap.add_argument("--level", default="info", choices=["info", "warn", "urgent"])
    ap.add_argument("--source", default="manual")
    ap.add_argument("--ttl", type=int, default=None, help="过期秒数")
    ap.add_argument("--stdin", action="store_true", help="从 stdin 读 JSON")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--device", default=DEFAULT_DEVICE)
    args = ap.parse_args(argv)

    if args.stdin:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        data = json.loads(raw)
        args.title = data.get("title", args.title)
        args.body = data.get("body", args.body)
        args.level = data.get("level", args.level)
        args.source = data.get("source", args.source)
        args.ttl = data.get("ttl", args.ttl)

    if not args.title:
        print("必须提供 --title 或用 --stdin 传 JSON", file=sys.stderr)
        return 2

    try:
        msg = push(args.title, args.body, args.level, args.source,
                   args.host, args.port, args.device, args.ttl)
    except Exception as e:  # noqa: BLE001
        print("失败: %s" % e, file=sys.stderr)
        return 1
    print("已推送 %s -> %s:%s/%s" % (msg["title"], args.host, args.port, args.device))
    return 0


if __name__ == "__main__":
    sys.exit(main())
