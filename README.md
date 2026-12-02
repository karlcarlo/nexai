# 小智 AI 工业桌宠 · nexai

树莓派 3B + 5 寸 800×480 触摸屏的工业极简风 AI 桌面终端。
当前仓库处于 **v0.3 demo** 阶段：LVGL 9 工业仪表盘界面、三套主题、图标系统、双字重、真实状态（WiFi/供电/天气）、按压反馈、可切换表盘时钟。

```
800×480 横屏 · LVGL 9.3 · lv_micropython · 树莓派 OS (64bit)
```

## 真机效果

| 主页（Classic） | 表盘时钟 |
|---|---|
| ![home](docs/screenshots/home.png) | ![analog](docs/screenshots/analog.png) |

| 工具页 | 设置页 |
|---|---|
| ![tools](docs/screenshots/tools.png) | ![settings](docs/screenshots/settings.png) |

| 消息中心（真实 MQTT 消息） | 仪表盘（Windows 实时参数） |
|---|---|
| ![messages](docs/screenshots/messages.png) | ![dash](docs/screenshots/dash.png) |

| 设置页 | Cat 主题 | Tupi Warm 主题 |
|---|---|---|
| ![settings](docs/screenshots/settings.png) | ![cat](docs/screenshots/theme-cat.png) | ![tupi](docs/screenshots/theme-tupi.png) |

![boot](docs/screenshots/boot.png)

> 以上均为 Pi 3B + 5 寸 800×480 屏、`/dev/fb0` 直接输出、从帧缓冲抓取的真实截图。
> 最后一张是 `sudo reboot` 之后自动进入的画面。

## 现状

| 模块 | 状态 |
|---|---|
| 渲染与输入（fbdev + evdev 触摸） | ✅ demo 可用 |
| 界面 v2：仪表盘风格（网格/角标/微标签/Dock/声波） | ✅ |
| 界面 v3：图元图标 / 中黑字重 / 真实 WiFi 与供电 / 按压反馈 / 表盘时钟 | ✅ |
| 三套主题（经典 / 猫系 / 暖调）实时切换 | ✅ |
| 主页：时钟 / 农历 / 每日一句 / 桌宠动画 | ✅ |
| 工具页：番茄钟 / 沙漏 / 骰子 / 日历 | ✅ demo 级 |
| 设置页：主题 / 音量 / 唤醒开关 | ✅ demo 级 |
| 中文字体子集（16/24/48，约 480KB） | ✅ |
| 真机 kiosk 自启（systemd + 关闭桌面会话） | ✅ 已装，重启后直接进桌宠 |
| 消息中心（MQTT 接收电脑端推送） | ✅ 已接通（broker 在 Pi + 零依赖发布器） |
| 仪表盘（Windows 的 CPU/内存/GPU/磁盘/网络/温度 + 5 分钟曲线） | ✅ 电脑端每 3s 采集经 MQTT 上报 |
| Windows 端告警 / 定时提醒（计划任务） | ✅ 脚本已备，按 docs/windows.md 一键安装 |
| 语音、相册、游戏、Web 配置、OTA | ⏳ 未开始 |

## 真机实测（Pi 3B / 800×480 / fbdev）

| 指标 | 数值 |
|---|---|
| 进程 RSS | ≈ 9.0 MB |
| 空闲 CPU | ≈ 18%（单核占比，含 25fps 定时器、眨眼、声波、图标描边） |
| 首帧到可用 | < 1s |
| 触摸 | ft5x06 `/dev/input/event2`，绝对坐标，一次点击即响应 |

验证方式（无需人工点屏）：`tools/virtual_touch.py` 用 `/dev/uinput` 造一个 800×480 虚拟触摸设备，
按坐标注入点击，再抓 `/dev/fb0` 一帧比对：

```bash
cd ~/nexai && python3 tools/virtual_touch.py --wait 7 --gap 4 --tap 551,424 --tap 705,424
# 另开一个终端用 NEXAI_TOUCH=<上一条命令打印的 NODE> 启动 demo，即可看到页面切换
```

## 目录

```
demo/            运行在设备上的 MicroPython 应用
  main.py          入口：初始化显示 → 构建 UI → 事件循环
  app/display.py   SDL / fbdev 显示后端
  app/touch.py     evdev 绝对坐标触摸
  app/theme.py     三套主题令牌
  app/kit.py       组件工厂
  app/pet.py       桌宠（眨眼 / 呼吸灯 / 点按反馈）
  app/pages/       主页 / 工具 / 设置
  vendor/          lv_utils + lv_timer（从 lv_micropython 复制）
  assets/fonts/    LVGL binfont 子集字体
pc/               电脑端：nexai_push.py（零依赖发布器）+ watcher.py（告警）+ reminders.py（提醒）
  win/            Windows 计划任务安装脚本（一键注册开机自启）
tools/            charset.txt + make_fonts.sh（字体子集化）+ virtual_touch.py
deploy/           同步 / 运行 / 抓帧脚本
docs/             架构、构建记录、界面规范、截图
```

## 在真机上跑

前置：树莓派上已编译好 lv_micropython（带 `MICROPY_FB` 与 SDL 支持的 unix 端口）。

```bash
# 0) 注意：内容字体较大，启动必须带 -X heapsize=16M（脚本已内置）
# 1) 开发机同步
./deploy/deploy.sh rasp@192.168.31.181

# 2) 树莓派上运行（桌面会话内，走 SDL 窗口）
~/nexai/deploy/run_demo.sh

# 3) 纯 kiosk：停掉桌面，直接占 /dev/fb0
sudo ~/nexai/deploy/run_kiosk.sh

# 4) 装成开机自启服务（会关闭桌面会话，省 250-300MB）
sudo ~/nexai/deploy/install_kiosk.sh
```

> 这台机器上已经执行过第 4 步：默认启动目标为 `multi-user.target`，`nexai-demo.service` 开机自启，
> 并且 `ExecStartPre` 会把 fbcon 从 fb0 解绑，避免控制台残影盖住界面。
> 想恢复桌面：`sudo systemctl set-default graphical.target && sudo systemctl enable --now lightdm`。

抓一帧看效果（真机 kiosk 模式）：

```bash
~/nexai/deploy/capture.sh /tmp/shot.raw && scp rasp@…:/tmp/shot.raw .
ffmpeg -f rawvideo -pix_fmt rgb565le -s 800x480 -i shot.raw shot.png
```

## 在开发机上跑（不占真机）

需要先在本机编译带 SDL 的 lv_micropython：

```bash
cd <lv_micropython>
make -C ports/unix -j4        # 自动探测 pkg-config sdl2，启用 MICROPY_SDL
cd -                          # 回到本仓库
<lv_micropython>/ports/unix/build-standard/micropython demo/main.py
```

## 编译 lv_micropython（一次性的准备工作，Pi 3B 上约 15–25 分钟）

```bash
git clone --depth 1 --recurse-submodules --shallow-submodules \
    https://github.com/lvgl/lv_micropython.git
cd lv_micropython
# 内存加到 512KB（800×480 多页面 UI 需要），并打开 48px 兜底字体
sed -i 's/#define LV_MEM_SIZE (64 \* 1024U)/#define LV_MEM_SIZE (512 * 1024U)/' \
    user_modules/lv_binding_micropython/lv_conf.h
sed -i 's/#define LV_FONT_MONTSERRAT_48 0/#define LV_FONT_MONTSERRAT_48 1/' \
    user_modules/lv_binding_micropython/lv_conf.h
make -C ports/unix -j3
```

## 重新生成中文字体

```bash
npm i -g lv_font_conv
./tools/make_fonts.sh /path/to/NotoSansSC.ttf   # 默认用黑体
```

只打包 `tools/charset.txt` 里的字符（由 demo 源码自动提取），三档字号合计不到 0.5MB。

## 界面规范

改界面前先看 [docs/ui-design.md](docs/ui-design.md)：颜色/字号/间距/圆角/动效的 token 与规则，
以及 v1「显得简陋」的原因和 v2 的对应处理。

## 消息中心（Dock「消息」）

电脑端通过 MQTT 推送通知，设备侧已有列表页、未读角标与分级提示（信息/提醒/紧急）。
完整方案见 [docs/mqtt-messages.md](docs/mqtt-messages.md)：拓扑、主题与载荷契约、重连与去重、电脑端 publisher、分阶段落地。

UI 侧预留了接口：工作线程调用 `app.push_message(dict)`，UI 线程在 40ms tick 内消费并刷新。
无 MQTT 时可用 `NEXAI_PUSH_TEST=2500` 注入一条测试消息验证链路，`NEXAI_DEMO_MSGS=1` 可填充三条示例数据。

## 消息中心（已接通 MQTT）

Pi 上跑 mosquitto 作为 broker，电脑端任何脚本用 `pc/nexai_push.py` 推一条消息即可：

```bash
python3 pc/nexai_push.py --host 192.168.31.181 \
    --title "构建完成" --body "耗时 2m13s" --level info --source build

# 也可以当库用
python3 -c "from pc.nexai_push import push; push('磁盘告警','C 盘剩余 6%', level='urgent', source='system')"
```

- 设备端订阅 `nexai/rasp3b/msg/in`（QoS1），保留 `nexai/rasp3b/status`（retained + LWT）
- 断线自动重连（2s 起，指数退避到 60s），消息落盘 `~/.config/nexai/messages.json`
- 未读角标、分级提示（info/warn/urgent）、进入列表即已读
- 消息正文用 GB2312 一级字库（3755 字）字体，任意推送内容都能显示
- 关掉 MQTT：`NEXAI_MQTT=0`；改 broker 地址：`~/.config/nexai/config.json` 或 `NEXAI_MQTT_HOST`

## Windows 端：告警与定时提醒

```powershell
# 一次安装：写配置 + 注册两个登录自启任务 + 发测试消息
powershell -ExecutionPolicy Bypass -File pc\win\install_tasks.ps1 -DeviceHost 192.168.31.181
```

- `NexaiWatcher`：磁盘可用 <10% / 内存 >90% / CPU >92% 时告警，同一条 30 分钟内不重复
- `NexaiReminders`：读 `%APPDATA%\nexai\reminders.json`，到点推送（支持按星期重复、三级强度）
- `NexaiMetrics`：每 3 秒采集 CPU/内存/GPU/磁盘/网络/温度，推给设备端「仪表盘」页
- 详细步骤、排错、卸载见 [docs/windows.md](docs/windows.md)
