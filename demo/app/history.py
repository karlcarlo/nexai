# 指标历史环形缓冲：默认 100 点（3s/点 ≈ 5 分钟），供仪表盘画曲线。

POINTS = 100


class History:
    def __init__(self, points=POINTS):
        self.points = points
        self.cpu = []
        self.mem = []
        self.gpu = []

    def push(self, m):
        cpu = float((m.get("cpu") or {}).get("pct") or 0)
        mem = float((m.get("mem") or {}).get("pct") or 0)
        gpu = float((m.get("gpu") or {}).get("pct") or 0)
        for buf, v in ((self.cpu, cpu), (self.mem, mem), (self.gpu, gpu)):
            buf.append(v)
            if len(buf) > self.points:
                del buf[0]

    def get(self, key):
        if key == "cpu":
            return self.cpu
        if key == "mem":
            return self.mem
        if key == "gpu":
            return self.gpu
        return []

    def clear(self):
        self.cpu = []
        self.mem = []
        self.gpu = []
