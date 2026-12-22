# 消息中心 · MQTT 方案（电脑端推送 → 桌宠）

> 目标：把 Dock 的「音乐」换成「消息」，由电脑端通过 MQTT 把通知/提醒/状态推送到 Pi 3B，
> 设备上以列表 + 未读角标 + 轻提示呈现；断网、重启、重复推送都要有确定行为。

## 1. 拓扑

```
┌──────────────┐   publish QoS1    ┌───────────────────┐   subscribe QoS1   ┌──────────────────┐
│  电脑端       │ ────────────────► │  Mosquitto        │ ─────────────────► │  Pi 3B 桌宠       │
│ nexai_push.py│  nexai/rasp3b/... │  (跑在 Pi 上)      │   nexai/rasp3b/... │  UI + mqtt 线程   │
└──────────────┘                   └───────────────────┘                    └──────────────────┘
                                          ▲ retained status / LWT
                                          └────────────────────────────────
```

**Broker 放在 Pi 上**，理由：

| 方案 | 优点 | 缺点 | 结论 |
|---|---|---|---|
| Broker 在 Pi | IP 稳定；设备重启后消息仍在 broker 队列；手机/其它设备以后也能发布；电脑端只做出站连接，Windows 防火墙无需开放入站 | Pi 多 3MB 内存、多一个 systemd 服务 | ✅ 推荐 |
| Broker 在电脑 | 电脑上生态方便 | 电脑休眠 → 整条链路断；Windows 需开放 1883 入站；设备无法独立联调 | ❌ |
| 公共 broker | 零配置 | 隐私、可用性都不可控 | ❌ |

Mosquitto 版本：Raspberry Pi OS 仓库里的 `2.0.21`，`apt install mosquitto mosquitto-clients` 即可。

## 2. 主题（Topic）与消息契约

命名空间 `nexai/<device_id>/…`，`device_id` 取配置，默认 `rasp3b`。

| Topic | 方向 | QoS | retained | 用途 |
|---|---|---|---|---|
| `nexai/rasp3b/msg/in` | 电脑 → 设备 | 1 | 否 | 一条消息 |
| `nexai/rasp3b/msg/ack` | 设备 → 电脑 | 1 | 否 | 已显示 / 已读 / 已忽略回执 |
| `nexai/rasp3b/status` | 设备 → 电脑 | 1 | 是 | 在线状态、版本、IP、未读数（LWT 兜底） |
| `nexai/rasp3b/dnd` | 双向 | 1 | 是 | 免打扰开关（设备被点开关时发布，电脑也可远程改） |
| `nexai/rasp3b/metrics` | 电脑 → 设备 | 0 | 是 | 仪表盘指标，每 3s 一条（见 §2.4） |
| `nexai/rasp3b/cmd` | 电脑 → 设备 | 1 | 否 | 远程指令（清空、切主题、说一句话），可选 |

### 2.1 消息载荷

```json
{
  "id": "5f0c2e7a-...",          
  "ts": 1764690000,              
  "level": "info",               
  "source": "build",             
  "title": "构建完成",
  "body": "nexai demo 编译通过，耗时 2m13s",
  "ttl": 3600,                   
  "action": {"type": "none"}     
}
```

- `id`：**必填且全局唯一**，设备用最近 100 条做去重（broker 重投、脚本重跑都可能重复）
- `ts`：Unix 秒。设备时钟可能没同步，展示"3 分钟前"时以 `ts` 与本地时间差为准，差值 > 1 天就显示绝对时间
- `level`：`info` / `warn` / `urgent`，决定颜色、是否弹提示、是否常驻
- `source`：`build` / `wechat` / `calendar` / `system` / `ai`，映射成来源标签
- `ttl`：秒，过期后列表里不再显示（设备本地裁剪）
- `action`：`{"type":"goto","page":"tools"}` / `{"type":"speak"}` / `"none"`，本期只实现 `none` 与 `goto`

### 2.2 状态载荷（retained + LWT）

```json
{"online": true, "fw": "v0.3", "ip": "192.168.31.181", "unread": 3, "dnd": false}
```

LWT（遗嘱）预置为 `{"online": false}`，设备掉线后电脑端立刻能看到。

### 2.4 指标载荷（`metrics`）

```json
{"ts":1764690000,"host":"Y7000P-IRX9","os":"Windows",
 "cpu":{"pct":18.8,"cores":28,"freq":3450,"base":2100,"name":"..."},
 "mem":{"pct":48.1,"used_mb":31425,"total_mb":65311,"speed":5200,"type":"DDR5"},
 "disk":[{"n":"C:","used_gb":846.3,"total_gb":951.6,"pct":88.9}],
 "gpu":{"name":"NVIDIA GeForce RTX 4070 Laptop GPU","pct":35,"mem_used_mb":7663,"mem_total_mb":8188,"temp":49},
 "net":{"rx_kbps":1500.0,"tx_kbps":69.0,"link_mbps":4294},
 "uptime_s":11445,"batt":{"pct":79,"plugged":true}}
```

`cpu.freq` 是**动态频率**（PDH `% Processor Performance` × `base`/100），会随负载在
基准频率和睿频之间变化；`base` 是标称频率。注意 `psutil.cpu_freq()` 在 Windows 上返回的是
标称值，直接用它会一直显示 2.1 GHz，和任务管理器对不上。

QoS 0 + retained（丢一两帧无所谓，retained 让刚开机的设备立刻有值）。
设备端超过 **15 秒**没新数据就把数值判为离线（右上角显示"离线 Ns"）。
设备端保留最近 **100 点**（约 5 分钟）环形缓冲，用于仪表盘的三条迷你曲线。

### 2.3 分级行为

| level | 列表颜色 | 收到时 | 未读角标 |
|---|---|---|---|
| info | accent2（青） | 底部 toast 2.2s | 计数 |
| warn | warn（琥珀） | toast 2.6s + 桌宠眼睛变琥珀 | 计数 |
| urgent | danger（红） | 顶部横幅常驻 6s + 桌宠"看过来"，可点击直达列表 | 计数，并且 Dock 呼吸 |

免打扰开启时：不弹提示，只累加角标（消息本身照常入库）。

## 3. 设备端实现

### 3.1 模块划分

```
demo/app/
  mqtt_client.py     # 新：线程封装 umqtt，断线重连、心跳、LWT
  messages.py        # 新：消息存储（内存 + JSON 落盘）、去重、TTL、未读
  pages/messages.py  # 新：列表页 + 空状态
  app.py             # 改：Dock 音乐→消息、角标、push_message()、tick 内消费
```

### 3.2 线程模型：**不用线程，UI tick 内非阻塞轮询**

第一版按“工作线程 + 队列”实现，实测**直接段错误**：这套 lv_micropython 固件编译时是
`MICROPY_PY_THREAD=1` 但 `MICROPY_PY_THREAD_GIL=0`，两个线程同时执行字节码会破坏内存。
改成同步轮询后稳定：

```
   UI 线程（event_loop，40ms tick）
     └─ Bridge.poll()
          ├─ 未连接：到期就 connect（失败 → 指数退避 2s…60s）
          └─ 已连接：check_msg()（非阻塞）
                     flush()  把 UI 线程排队的 status 发出去
                     每 25s 发一次 PINGREQ
```

- **connect 不会卡界面**：broker 与 UI 同机，失败是瞬时 `ECONNREFUSED`
- `umqtt.simple.check_msg()` 本身就把 socket 设为非阻塞，无数据返回 `None`
- 依赖 `umqtt.simple`，从 `lib/micropython-lib/micropython/umqtt.simple` 复制进 `demo/vendor/umqtt/`，不重编固件
- 断线：`check_msg()` 抛异常 → 标记断线、2s 后重连；实测 broker 重启后 **2 秒**重连成功
- 发送队列上限 20 条，断线期间的 status 不会无限堆积

> 结论：等以后 FastAPI 配置进程落地（ADR-2），MQTT 可以搬进那个进程，UI 只读 IPC；
> 在那之前，“同机 broker + 同步轮询”是这套固件上最稳的形态。

### 3.3 存储与去重

- 内存保持最近 **50** 条，落盘 `~/.config/nexai/messages.json`（重启后仍有历史）
- 去重集合保留最近 100 个 `id`
- 过期裁剪：`ts + ttl < now` 的条目在列表刷新时剔除
- 落盘用"先写 tmp 再 rename"，避免断电写坏

### 3.4 配置

```json
{
  "mqtt": {"host": "127.0.0.1", "port": 1883, "user": "", "pass": "", "tls": false},
  "device_id": "rasp3b",
  "messages": {"max": 50, "toast": true, "dnd": false}
}
```

`host` 默认 `127.0.0.1`（broker 同机）。开机由 systemd 起 mosquitto，UI 服务 `After=mosquitto.service`。

### 3.5 字体：动态文本必须用大字符集

UI 文案的字体是“按源码字符集裁剪”的（约 60KB/档），但消息内容是**任意汉字**，
第一版就出现了「远程推送测试」的“远”显示成方框。

因此消息标题/正文/提示条改用 `content_16.bin`：**GB2312 一/二级字库 6763 字 + ASCII + 常用标点**，
16px、bpp4、500KB。实测加载后 LVGL 堆从 0.9MB 增到 2.05MB，MicroPython GC 仍余 628KB，运行稳定。

## 4. 电脑端

### 4.1 发布器（零依赖，标准库手写 MQTT 3.1.1）

实际实现见 `pc/nexai_push.py`，不依赖 paho，Windows 上无需 pip install。

```bash
# 一次性
python nexai_push.py --title "构建完成" --body "耗时 2m13s" --level info --source build
# 管道
echo '{"title":"开会","body":"10 分钟后"}' | python nexai_push.py --stdin
# 作为库
from nexai_push import push
push("磁盘告警", "C 盘剩余 6%", level="urgent", source="system")
```

- 自动补 `id`（uuid4）与 `ts`（time.time()）
- QoS 1；发布失败重试 3 次后落盘 `outbox.jsonl`，下次启动补发

### 4.2 Windows 落地

`pc/win/install_tasks.ps1` 一键注册两个登录自启的计划任务（`pythonw` 后台、崩溃每分钟重启）：
`NexaiWatcher`（磁盘/内存/CPU 阈值告警，带冷却）与 `NexaiReminders`（按 `reminders.json` 到点提醒）。
完整步骤见 [windows.md](windows.md)。

### 4.3 触发源（按投入产出排序）

| 来源 | 做法 | 工作量 |
|---|---|---|
| 构建/脚本完成 | 在脚本末尾调 `push()` | 5 分钟 |
| 日历/会议提醒 | Windows 任务计划 + `push()` | 半小时 |
| 磁盘/CPU 告警 | 定时轮询 + 阈值 | 半小时 |
| 微信/QQ 消息 | 用现成 hook 工具转发到 `push()` | 半天，看工具 |
| Windows 系统通知 | `winrt` 通知监听器，捕获所有 toast | 1 天，最重 |

## 5. UI 交互规格

- Dock：`音乐` → `消息`，图标换成信封；未读时右上角挂 `N` 角标（>9 显示 9+）
- 列表页：标题 `消息` + `INBOX` 微标签 + 右上 `N 条未读` 胶囊
- 行：左侧 level 色条 + 未读点；标题（中黑 16）+ 正文（14 次级）+ 右上相对时间 + 右下来源标签
- 空状态：信封图标 + `暂无消息` + `电脑端通过 MQTT 推送后会出现在这里`
- 进入列表页即清零角标（行内未读点保留到下次进入）

## 6. 联调与验证

```bash
# Pi：装 broker 并设为本机监听
sudo apt install -y mosquitto mosquitto-clients
sudo systemctl enable --now mosquitto

# 电脑或 Pi 上直接发一条
mosquitto_pub -h 192.168.31.181 -t nexai/rasp3b/msg/in -q 1 -m \
  '{"id":"t1","ts":1764690000,"level":"warn","source":"build","title":"构建完成","body":"耗时 2m13s"}'

# 观察设备状态（另一个终端）
mosquitto_sub -h 192.168.31.181 -t 'nexai/rasp3b/#' -v
```

自动化验证沿用现有手法：`tools/virtual_touch.py` 点进消息页 → `mosquitto_pub` 注入 → 抓 `/dev/fb0` 比对。
断网用例：`sudo systemctl stop mosquitto`，确认状态灯变灰、重连后补收（QoS1 + 持久会话）。

## 7. 分阶段落地

| 阶段 | 内容 | 产出 | 预估 |
|---|---|---|---|
| P1 | broker + 设备端 mqtt（同步轮询）+ status/LWT + 重连 | ✅ 已完成 | — |
| P2 | 消息存储 + 列表页 + 角标 + toast + 落盘 | ✅ 已完成 | — |
| P3 | 电脑端 publisher CLI `pc/nexai_push.py`（零依赖，标准库 MQTT 3.1.1） | ✅ 已随仓库提供；触发源待接 | 0.5 天 |
| P4（可选） | ack 回执、免打扰、`cmd` 远程控制、语音播报 | 双向闭环 | 1 天 |

## 8. 风险与对策

| 风险 | 对策 |
|---|---|
| Pi 内存/CPU 余量 | umqtt 线程实测 ~1MB；报文限长 4KB，超长截断 |
| WiFi 抖动导致反复重连 | 指数退避 + 上限 60s，重连期间 UI 不阻塞 |
| 电脑时钟/设备时钟不一致 | 以 `ts` 为准显示相对时间；差值过大退化为绝对时间 |
| 消息风暴 | 每秒最多处理 5 条，UI 提示 2 秒一条，其余只入库 |
| broker 无鉴权（局域网） | 默认仅监听局域网；后续加 `allow_anonymous false` + 设备级用户名 |
| 私密内容上屏 | 免打扰 + `source` 黑名单；敏感源只在列表显示标题 |

## 9. 本期已完成（P1+P2）

- Pi 上 mosquitto：`/etc/mosquitto/conf.d/nexai.conf`（`listener 1883 0.0.0.0`、`allow_anonymous true`、`max_queued_messages 100`）
- 设备端 `app/mqtt_client.py`：同步轮询、QoS1 订阅、retained status + LWT、2s 重连
- 消息入库/去重/TTL/落盘/角标/提示条全部打通，字体换用 6763 字内容字体（含 GB2312 二级，生僻字也能显示）
- 电脑端 `pc/nexai_push.py`：零依赖发布器，可在 Windows/macOS/Linux 直接用
- 实测：本机 `mosquitto_pub` 通、跨机（开发机 → Pi）通、broker 重启 2s 自动重连、LWT 生效

## 10. 本期已做的 UI 部分

- Dock 的「音乐」已替换为「消息」，信封图标，未读角标
- 消息列表页 + 空状态 + 分级配色已就绪，接上 MQTT 即可显示真实数据
- 预留 `app.push_message(dict)` 接口，工作线程只需把消息塞进去
