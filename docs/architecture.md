# 架构与关键决策（v0.1 demo 版）

## 1. 分层

```
┌──────────────────────────────────────────────────────────┐
│  demo/app/pages          页面：home / tools / settings    │
│  demo/app/pet.py         动画与角色行为                   │
│  demo/app/kit.py + theme 组件工厂 + 主题令牌               │
├──────────────────────────────────────────────────────────┤
│  demo/app/app.py         App：主题状态 / 导航 / tick 调度 │
├──────────────────────────────────────────────────────────┤
│  demo/app/display.py     显示后端：fbdev | SDL            │
│  demo/app/touch.py       输入后端：evdev 绝对坐标          │
├──────────────────────────────────────────────────────────┤
│  LVGL 9.3（C） + lv_micropython（unix port）              │
│  主循环（main.py）—— lv.timer_handler() + 10ms 轮询        │
└──────────────────────────────────────────────────────────┘
```

**铁律**：只有主线程调用 LVGL API；后台线程只写配置/投递状态。
（2026-12-22 起不再用 `lv_utils.event_loop`：信号定时器的 ffi 回调会重入自锁，详见 docs/incidents/2026-12-22-freeze.md）
demo 阶段所有动画都挂在 `App.tick_cbs` / `App.second_cbs`，由同一个 LVGL timer 统一驱动，
天然满足这条约束，后续接入天气、语音、MPD 时也必须遵守。

## 2. 关键决策

### ADR-1 显示走 fbdev，不走 DRM
lv_micropython 的 unix port 没有 DRM 绑定，只有 `linux_fbdev` 与 SDL。
树莓派 OS 默认 `vc4-kms-v3d` 会以 fbdev 模拟方式暴露 `/dev/fb0`（800×480，RGB565，stride 1600），
LVGL 用 `LV_LINUX_FBDEV_RENDER_MODE=PARTIAL` + 60 行 draw buffer，只重绘脏区，
对 Pi 3B 的 1.2GHz A53 足够。

**真机注意**：fb0 会被桌面会话（labwc）占用，kiosk 模式下必须先 `systemctl stop lightdm`。

### ADR-2 UI 用 lv_micropython，配置后台用独立 CPython 进程
文档要求 FastAPI 配置后台，而 lv_micropython 是独立解释器、pip 装不进包。
因此拆成两个进程，通过 `/run/nexai/config.json` + Unix socket 通信，配置单写者归 web 进程。
（demo 阶段尚未接入 web 进程，配置全部来自环境变量与代码常量。）

### ADR-3 触摸自己实现 evdev 解析
`lv_conf.h` 默认 `LV_USE_EVDEV=0`，且 unix 端自带的 `evdev.py` 只支持 `/dev/input/mice` 相对坐标。
`app/touch.py` 直接解析 `struct input_event`，取 `ABS_MT_POSITION_X/Y` + `BTN_TOUCH`，
坐标映射（交换/翻转/裁剪）完全可控，也方便以后校准。

### ADR-4 中文字体做子集
全量思源黑体 20MB+，Pi 3B 只有 1GB 内存。`tools/make_fonts.sh` 按 demo 源码里实际出现的字符
（`tools/charset.txt`，自动提取）生成 14/16/24 三档 `binfont`，加上 6763 字的消息正文内容字体，合计约 1.3MB，
运行时 `lv_binfont_create()` 加载，缺字回落 Montserrat（英文照常显示）。

### ADR-5 demo 与正式栈同源
`app/` 下所有页面代码不依赖 SDL 特有 API，只是 `display.py` 决定后端；
同一份代码在开发机是 SDL 窗口，在 Pi 上是 fb0 全屏。避免"演示一套、真机另一套"。

## 3. 配置 schema（草案，未实现）

```json
{
  "version": 1,
  "device": { "name": "小智", "theme": "classic" },
  "weather": { "city": "杭州", "provider": "qweather", "key": "" },
  "audio":   { "volume": 65, "ap_ssid": "nexai-xxxx" },
  "voice":   { "wake": true, "wake_word": "小智小智", "asr": "online" },
  "radio":   [ { "name": "MusicRadio", "url": "http://..." } ],
  "photo":   { "interval_s": 8, "shuffle": false }
}
```
落盘位置：`~/.config/nexai/config.json`（demo 用 `NEXAI_CONFIG` 覆盖）。
写操作统一走 web 进程，UI 进程只读 + 监听 inotify/mtime。

## 4. 消息协议（草案）

UI 线程与后台之间只传纯 dict，不传对象：

| channel | 方向 | 示例 |
|---|---|---|
| `weather.update` | worker → UI | `{"city":"杭州","temp":24,"cond":"晴","hum":52}` |
| `audio.state` | worker → UI | `{"playing":true,"title":"…","pos":42}` |
| `ui.command` | UI → worker | `{"cmd":"play","uri":"http://…"}` |
| `voice.wake` | worker → UI | `{"word":"小智小智"}` |
| `msg.in` | 电脑 → 设备（MQTT） | 见 docs/mqtt-messages.md |
| `msg.ack` | 设备 → 电脑（MQTT） | `{"id":...,"state":"read"}` |

在 MicroPython 内用 `queue`? unix port 没有 `_thread` 以外的队列，demo 阶段用 LVGL timer 轮询共享 dict 即可，
正式版换成 `/run/nexai/ipc.sock` 上的换行 JSON。

## 5. 已知风险 / 待办

| 项 | 说明 |
|---|---|
| 控制台残影 | fbcon 会在 fb0 上画光标/文字，已通过 kiosk 服务里 `ExecStartPre` 解绑 `vtcon1` 解决 |
| fbdev 双缓冲 | `FBIOPAN_DISPLAY` 在 KMS 模拟层可能不支持，表现为整屏拷贝；已在 LVGL 侧接受，实测帧率待定 |
| 全屏动画开销 | 主题切换/页面切换若做整屏淡入，需要逐帧重绘 800×480，Pi 3B 上可能掉帧；优先用局部动画 |
| SDL 窗口装饰 | 桌面会话内调试时窗口带标题栏，不影响真机 kiosk |
| 语音 / 相册 / OTA | 尚未开始，见 README 的模块表 |
| 触摸校准 | ft5x06 默认 1:1 映射；若某批屏坐标系不同，用 `NEXAI_TOUCH_*` 环境变量或改 `touch.py` 的映射 |
