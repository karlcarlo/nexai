# MQTT 传输层（P1）：无线程、在主循环 tick 里非阻塞轮询。
#
# 为什么不用 _thread：这套 lv_micropython 固件是 MICROPY_PY_THREAD_GIL=0，
# 两个线程同时跑字节码会导致内存破坏（实测段错误）。broker 与 UI 同机，
# 连接失败是瞬时 ECONNREFUSED，同步 connect 不会卡住界面。
#
# 线程安全边界：这个模块只在 UI 线程里被调用，回调也同步发生。

import json
import os
import socket
import time

from umqtt.simple import MQTTClient

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 1883
DEFAULT_DEVICE = "rasp3b"
KEEPALIVE = 60
PING_EVERY = 25          # 秒
RETRY_MAX = 60           # 退避上限
OUTBOX_MAX = 20          # 断线时最多缓存多少条待发


def _config_path():
    home = os.getenv("HOME") or ""
    return os.getenv("NEXAI_CONFIG") or (home + "/.config/nexai/config.json")


def load_config():
    cfg = {"host": DEFAULT_HOST, "port": DEFAULT_PORT, "user": "", "pass": "",
           "device_id": DEFAULT_DEVICE}
    try:
        with open(_config_path(), "r") as f:
            data = json.load(f)
        m = data.get("mqtt") or {}
        for k in ("host", "port", "user", "pass"):
            if m.get(k) not in (None, ""):
                cfg[k] = m[k]
        if data.get("device_id"):
            cfg["device_id"] = data["device_id"]
    except (OSError, ValueError):
        pass
    cfg["host"] = os.getenv("NEXAI_MQTT_HOST") or cfg["host"]
    cfg["port"] = int(os.getenv("NEXAI_MQTT_PORT") or cfg["port"])
    cfg["device_id"] = os.getenv("NEXAI_DEVICE") or cfg["device_id"]
    return cfg


class Bridge:
    """UI 线程里的 MQTT 客户端：poll() 负责连接/收包/发队列。"""

    def __init__(self, on_message, on_metrics=None):
        self.cfg = load_config()
        self.dev = self.cfg["device_id"]
        self.on_message = on_message
        self.on_metrics = on_metrics
        self.client = None
        self.connected = False
        self.last_error = ""
        self._outbox = []
        self._unread = 0
        self._backoff = 2
        self._next_try = 0.0
        self._last_ping = 0.0
        self._t0 = time.time()

    # ---------- 对外 ----------

    def start(self):
        self._next_try = 0.0
        self.poll()

    def set_unread(self, n):
        if n == self._unread:
            return
        self._unread = n
        self.publish("status", self._status(True), retain=True)

    def publish(self, suffix, payload, retain=False):
        if isinstance(payload, dict):
            payload = json.dumps(payload)
        if isinstance(payload, str):
            payload = payload.encode()
        if len(self._outbox) >= OUTBOX_MAX:
            self._outbox.pop(0)
        self._outbox.append((self.topic(suffix), payload, retain))

    def topic(self, suffix):
        return ("nexai/%s/%s" % (self.dev, suffix)).encode()

    # ---------- 主循环调用 ----------

    def poll(self):
        now = time.time()
        if not self.connected:
            if now < self._next_try:
                return
            try:
                self._connect()
            except Exception as e:
                self.last_error = str(e)
                self._next_try = now + self._backoff
                self._backoff = min(self._backoff * 2, RETRY_MAX)
            return

        try:
            self.client.check_msg()   # 非阻塞
            self._flush()
            if now - self._last_ping >= PING_EVERY:
                self.client.sock.write(b"\xc0\x00")   # PINGREQ
                self._last_ping = now
        except Exception as e:
            self._drop_connection(str(e))

    # ---------- 内部 ----------

    def _connect(self):
        c = self.cfg
        cli = MQTTClient("nexai-%s" % self.dev, c["host"], int(c["port"]),
                         user=c["user"] or None,
                         password=c["pass"] or None,
                         keepalive=KEEPALIVE)
        cli.set_callback(self._on_msg)
        cli.set_last_will(self.topic("status"),
                          json.dumps({"online": False}).encode(),
                          retain=True, qos=1)
        cli.connect(clean_session=False)
        cli.subscribe(self.topic("msg/in"), qos=1)
        cli.subscribe(self.topic("metrics"), qos=0)
        self.client = cli
        self.connected = True
        self._backoff = 2
        self._last_ping = time.time()
        self.publish("status", self._status(True), retain=True)
        self._flush()
        print("mqtt: connected %s:%s as %s" % (c["host"], c["port"], self.dev))

    def _drop_connection(self, reason):
        self.connected = False
        self.last_error = reason
        self.client = None
        self._backoff = 2
        self._next_try = time.time() + 2
        print("mqtt: disconnected (%s)" % reason)

    def _flush(self):
        while self._outbox:
            topic, payload, retain = self._outbox[0]
            self.client.publish(topic, payload, retain=retain, qos=1)
            self._outbox.pop(0)

    def _on_msg(self, topic, payload):
        try:
            data = json.loads(payload.decode())
        except Exception as e:
            print("mqtt: bad payload:", e)
            return
        if not isinstance(data, dict):
            return
        t = topic.decode() if isinstance(topic, bytes) else str(topic)
        if t.endswith("/metrics"):
            if self.on_metrics:
                self.on_metrics(data)
        elif self.on_message:
            self.on_message(data)

    def _status(self, online):
        return {"online": online, "fw": "v0.4", "dev": self.dev,
                "unread": self._unread, "uptime": int(time.time() - self._t0)}
