# 小智 AI 工业桌宠 · nexai

树莓派 3B + 5 寸 800×480 触摸屏的工业极简风 AI 桌面终端。
当前仓库处于 **v0.1 demo** 阶段：跑通 LVGL 9 UI 框架、三套主题、触摸交互与动画。

```
800×480 横屏 · LVGL 9.3 · lv_micropython · 树莓派 OS (64bit)
```

## 现状

| 模块 | 状态 |
|---|---|
| 渲染与输入（fbdev + evdev 触摸） | ✅ demo 可用 |
| 三套主题（经典 / 猫系 / 暖调）实时切换 | ✅ |
| 主页：时钟 / 农历 / 每日一句 / 桌宠动画 | ✅ |
| 工具页：番茄钟 / 沙漏 / 骰子 / 日历 | ✅ demo 级 |
| 设置页：主题 / 音量 / 唤醒开关 | ✅ demo 级 |
| 中文字体子集（16/24/48，约 480KB） | ✅ |
| 语音、音乐、相册、游戏、Web 配置、OTA | ⏳ 未开始 |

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
tools/            charset.txt + make_fonts.sh（字体子集化）
deploy/           同步 / 运行 / 抓帧脚本
docs/             架构与接口设计
```

## 在真机上跑

前置：树莓派上已编译好 lv_micropython（带 `MICROPY_FB` 与 SDL 支持的 unix 端口）。

```bash
# 1) 开发机同步
./deploy/deploy.sh rasp@192.168.31.181

# 2) 树莓派上运行（桌面会话内，走 SDL 窗口）
~/nexai/deploy/run_demo.sh

# 3) 纯 kiosk：停掉桌面，直接占 /dev/fb0
sudo ~/nexai/deploy/run_kiosk.sh
```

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
