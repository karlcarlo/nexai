# 小智 AI 工业桌宠 · nexai

树莓派 3B + 5 寸 800×480 触摸屏的工业极简风 AI 桌面终端：LVGL 9 仪表盘界面、三套主题、
桌宠动画、MQTT 消息中心、Windows 运行参数仪表盘。

```
800×480 横屏 · LVGL 9.3 · lv_micropython · Raspberry Pi OS (64bit) · 当前 v0.4 demo
```

---

## 真机效果

全部截图来自 Pi 3B + 5 寸 800×480 屏，走 `/dev/fb0` 直接输出后从帧缓冲抓取，非渲染图。

| 主页（数字时钟） | 主页（表盘时钟） |
|---|---|
| ![home](docs/screenshots/home.png) | ![analog](docs/screenshots/analog.png) |

| 消息中心（MQTT 推送） | 仪表盘（Windows 实时参数） |
|---|---|
| ![messages](docs/screenshots/messages.png) | ![dash](docs/screenshots/dash.png) |

| 工具 | 设置 |
|---|---|
| ![tools](docs/screenshots/tools.png) | ![settings](docs/screenshots/settings.png) |

| 主题 · 猫系 | 主题 · 暖调 |
|---|---|
| ![cat](docs/screenshots/theme-cat.png) | ![tupi](docs/screenshots/theme-tupi.png) |

开机自启后默认落在**仪表盘**（`sudo reboot` 后自动恢复；可用 `NEXAI_PAGE` 指定其它页）：

![boot](docs/screenshots/boot.png)

---

## 功能

### 界面与交互

| 能力 | 状态 | 说明 |
|---|---|---|
| 800×480 横屏渲染（fbdev） | ✅ | LVGL 9.3 partial 渲染，30fps 定时刷新 |
| 触摸输入 | ✅ | 自研 evdev 绝对坐标解析，ft5x06 `/dev/input/event2` |
| 三套主题实时切换 | ✅ | 经典 / 猫系 / 暖调，令牌化配色，切换即重建 |
| 工业仪表盘视觉 | ✅ | 背景网格、四角角标、1px 受光边、拉丁微标签 |
| 图元图标系统 | ✅ | 18×18、2px 描边，全部 `lv.line` + 圆角矩形绘制，零位图 |
| 双字重 | ✅ | Noto Sans SC 400/500 实例化后子集化，标题走中黑 |
| 按压反馈 | ✅ | Dock 项着色 + 2% 缩放，卡片淡高亮 |
| Dock 导航 | ✅ | 对话 / 消息 / 仪表 / 工具 / 设置，当前项高亮 + 顶条 |
| 桌宠动画 | ✅ | 眨眼、声波、呼吸灯、点按回弹换心情 |
| 中文字体 | ✅ | 界面子集 + GB2312 一/二级 6763 字内容字体，合计 1.3MB |

### 业务模块

| 模块 | 状态 | 说明 |
|---|---|---|
| 主页 | ✅ | 时钟（数字/表盘可切）、日期、农历节气、每日一句、天气、WiFi 信号、供电状态 |
| 消息中心 | ✅ | MQTT 接收电脑端推送，未读角标、三级强度、落盘、去重、TTL |
| 仪表盘 | ✅ | Windows 的 CPU/内存/GPU/磁盘/网络/温度 + 5 分钟曲线 + 磁盘容量 |
| 工具 | ✅ demo 级 | 番茄钟、粒子沙漏、摇一摇骰子、月历 |
| 设置 | ✅ demo 级 | 主题、音量、语音唤醒开关、时钟样式 |
| 语音助手 | ⏳ | 待接 Porcupine + Vosk/在线 ASR + TTS |
| 游戏（RetroArch） | ⏳ | 待接 NES |
| Web 配置后台 | ⏳ | FastAPI 独立进程 |
| OTA | ⏳ | 应用层升级 + 回滚 |

### 电脑端（Windows）

| 能力 | 状态 | 说明 |
|---|---|---|
| 消息推送 CLI | ✅ | `pc/nexai_push.py`，标准库手写 MQTT 3.1.1，零依赖 |
| 系统告警 | ✅ | `pc/watcher.py`：磁盘/内存/CPU 超阈值推送，带冷却 |
| 定时提醒 | ✅ | `pc/reminders.py`：按 `reminders.json` 到点提醒，支持按星期 |
| 仪表盘数据源 | ✅ | `pc/metrics.py`：psutil + nvidia-smi，每 3s 上报 |
| 一键安装 | ✅ | `pc/win/install_tasks.ps1`：注册三个登录自启计划任务（pythonw 后台） |

---

## 架构

```
┌──────────────────────────── 树莓派 3B ─────────────────────────────┐
│                                                                    │
│  nexai-demo.service (kiosk)                                        │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │ MicroPython + LVGL 9 单进程                                   │  │
│  │   主循环（唯一线程）── lv.timer_handler() + 10ms 轮询          │  │
│  │      ├─ pages/   home · messages · dash · tools · settings    │  │
│  │      ├─ mqtt_client  ── 同步轮询（无工作线程）                 │  │
│  │      └─ history/state/messages  内存状态                       │  │
│  └──────────────────────────────────────────────────────────────┘  │
│         │ subscribe msg/in · metrics        ▲ publish status (LWT)  │
│         ▼                                    │                      │
│  ┌───────────────────────┐                                          │
│  │ mosquitto (1883)      │◄────────── 电脑端（Windows）───────────┐  │
│  │ retained + QoS1 队列   │   nexai_push · watcher · reminders     │  │
│  └───────────────────────┘   metrics（每 3s）                     │  │
└────────────────────────────────────────────────────────────────────┘
```

关键约束：**只有 UI 线程碰 LVGL**。MQTT 不做工作线程（本固件 `MICROPY_PY_THREAD_GIL=0`，
双线程会破坏内存），改为在 40ms tick 内非阻塞轮询；broker 与 UI 同机，连接失败是瞬时的。

---

## 目录

```
demo/               设备端（MicroPython + LVGL）
  main.py           入口：显示 → 文件系统 → 字体 → UI → 轮询主循环
  app/
    app.py          状态、页面调度、Dock、消息消费、指标分发
    display.py      fbdev / SDL 显示后端
    touch.py        evdev 绝对坐标触摸
    theme.py        三套主题令牌（含 accent3 身份色）
    kit.py          组件工厂（卡片/微标签/胶囊/网格/角标/迷你图）
    icons.py        图元图标（麦克风/信封/仪表/天气/WiFi/电源）
    pet.py          桌宠（眨眼/声波/呼吸灯/点按回弹）
    mqtt_client.py  MQTT 同步轮询客户端（status/LWT/重连）
    messages.py     消息存储（去重/TTL/落盘）
    history.py      指标环形缓冲（100 点 ≈ 5 分钟）
    state.py        主题/时钟样式/天气/供电
    pages/          home · messages · dash · tools · settings
  assets/fonts/     5 个字体 bin（1.3MB）
  vendor/           lv_utils · lv_timer · fs_driver · umqtt

pc/                 电脑端（Windows / Linux 通用）
  nexai_push.py     零依赖 MQTT 发布器（CLI + 库）
  watcher.py        磁盘/内存/CPU 告警
  reminders.py      定时提醒
  metrics.py        仪表盘指标采集
  reminders.json    提醒清单示例
  win/              计划任务一键安装/卸载（含 add_metrics_task.ps1）

deploy/             deploy.sh · run_demo.sh · run_kiosk.sh · verify_fb.sh · install_kiosk.sh · nexai-watchdog.sh
tools/              make_fonts.sh · charset*.txt · virtual_touch.py
docs/               architecture · build · mqtt-messages · ui-design · windows · screenshots
```

---

## 快速开始

### 设备端（Pi 上已部署的情况）

```bash
# 从开发机同步代码并重启服务
./deploy/deploy.sh
ssh rasp@<pi> 'sudo systemctl restart nexai-demo'

# 前台跑一版（调试用，先停服务）
ssh rasp@<pi> 'sudo systemctl stop nexai-demo'
ssh rasp@<pi> 'cd ~/nexai/demo && NEXAI_DISPLAY=fb \
  ~/nexai_src/ports/unix/build-lvgl/micropython -X heapsize=16M main.py'
```

> **必须带 `-X heapsize=16M`**：内容字体 500KB，走 Python 文件系统驱动读取时
> 2MB 的默认 GC 堆不够会段错误。所有脚本和 systemd 单元已内置。

### 从零构建 lv_micropython

完整步骤（含必须打的补丁）见 [docs/build.md](docs/build.md)，要点：

```bash
git clone --depth 1 --recurse-submodules --shallow-submodules \
    https://github.com/lvgl/lv_micropython.git
cd lv_micropython
make -C mpy-cross
make -C ports/unix VARIANT=lvgl -j3     # 默认 standard 变体不含 lvgl 模块
```

产物：`ports/unix/build-lvgl/micropython`。

### 开机自启（kiosk）

```bash
sudo ./deploy/install_kiosk.sh    # 关桌面会话 + 注册 nexai-demo.service
```

恢复桌面：`sudo systemctl set-default graphical.target && sudo systemctl enable --now lightdm`

### 电脑端（Windows）

```powershell
# 一次安装：写配置 + 注册 Watcher/Reminders/Metrics 三个任务 + 发测试消息
powershell -ExecutionPolicy Bypass -File D:\app\nexai\win\install_tasks.ps1 -DeviceHost <pi-ip>
```

详细步骤、排错、卸载见 [docs/windows.md](docs/windows.md)。

---

## 数据链路

| Topic | 方向 | QoS | retained | 用途 |
|---|---|---|---|---|
| `nexai/<dev>/msg/in` | 电脑 → 设备 | 1 | 否 | 一条消息（标题/正文/等级/来源） |
| `nexai/<dev>/metrics` | 电脑 → 设备 | 0 | 是 | 仪表盘指标，每 3s |
| `nexai/<dev>/status` | 设备 → 电脑 | 1 | 是 | 在线状态、未读数、固件版本（LWT 兜底） |
| `nexai/<dev>/msg/ack` `cmd` `dnd` | 双向 | 1 | 部分 | 回执 / 远程指令 / 免打扰（预留） |

契约细节见 [docs/mqtt-messages.md](docs/mqtt-messages.md)。

```bash
# 手动发一条
python pc/nexai_push.py --title "构建完成" --body "耗时 2m13s" --level info --source build
```

---

## 真机实测（Pi 3B / 800×480 / fbdev）

| 指标 | 数值 |
|---|---|
| 进程 RSS | ≈ 9 MB |
| 空闲 CPU | ≈ 6%（单核占比，10ms 轮询；旧版信号定时器约 18%） |
| 首帧到可用 | < 1s |
| 触摸响应 | 一次点击即响应（800×480 绝对坐标） |
| 字体占用 | 1.3 MB（界面子集 + 6763 字内容字体） |
| 消息端到端延迟 | 局域网 < 100ms（发布 → 屏幕出现提示） |

**无人值守验证**：`tools/virtual_touch.py` 用 `/dev/uinput` 造虚拟触摸设备，按坐标注入点击；
配合 `deploy/verify_fb.sh` 抓帧比对。页面切换、主题切换、时钟样式切换都可用它回归。

---

## 文档

| 文档 | 内容 |
|---|---|
| [docs/architecture.md](docs/architecture.md) | 分层、线程模型、ADR、配置与消息协议草案 |
| [docs/build.md](docs/build.md) | lv_micropython 构建记录、必须打的补丁、踩过的坑 |
| [docs/ui-design.md](docs/ui-design.md) | 颜色/字号/间距/圆角/动效规范，v1→v2 改版理由 |
| [docs/mqtt-messages.md](docs/mqtt-messages.md) | 消息中心方案：拓扑、载荷、可靠性、分阶段落地 |
| [docs/windows.md](docs/windows.md) | Windows 端部署：计划任务、提醒清单、排错 |
| [docs/incidents/2026-12-22-freeze.md](docs/incidents/2026-12-22-freeze.md) | 卡死事故复盘：信号定时器自锁、欠压、看门狗 |

---

## 已知限制

- **无 Wi-Fi/网络时**：消息与仪表盘会显示「离线」，主页天气用缺省值
- **天气数据是占位值**（`state.py` 可覆盖），未接真实 API
- **历史曲线不持久化**：设备重启后从空开始，约 5 分钟填满
- **Pi 3B 性能边界**：再多加整屏动画会掉帧，当前优先局部刷新
- **broker 无鉴权**：默认只监听局域网且允许匿名，仅适合家庭/实验网络

## 下一步

1. 天气 API（wttr.in 或和风）替换占位数据
2. 语音：Porcupine 唤醒 + Vosk/在线 ASR + TTS
3. 仪表盘第二屏：进程 Top N、磁盘/网络曲线
4. Web 配置后台（FastAPI 独立进程）
5. GitHub Actions：push 时跑 Python/MicroPython 语法检查

## 许可

[Mozilla Public License 2.0](LICENSE)
