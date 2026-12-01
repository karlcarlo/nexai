# lv_micropython 构建记录（Pi 3B / Debian 13 aarch64）

目标：一个带 LVGL 9.3 + SDL + fbdev 驱动的 `micropython` 可执行文件。
`demo/` 只依赖这个二进制，不需要每次改 UI 都重编。

## 1. 依赖

```bash
sudo apt install -y build-essential git pkg-config python3 \
    libsdl2-dev libreadline-dev libffi-dev libsdl2-image-dev
```

`libsdl2-dev` 决定 `MICROPY_SDL` 是否打开（`micropython.mk` 用 `pkg-config sdl2` 探测）。

## 2. 源码与子模块

```bash
git clone --depth 1 --recurse-submodules --shallow-submodules \
    https://github.com/lvgl/lv_micropython.git
cd lv_micropython
git submodule update --init --recursive user_modules/lv_binding_micropython
```

**必须存在的子模块**（缺一个就编不过）：

| 路径 | 缺失报错 |
|---|---|
| `user_modules/lv_binding_micropython` + 其 `lvgl`、`pycparser` | 没有 `lvgl` 模块 |
| `lib/oofatfs`、`lib/littlefs`、`lib/uzlib`、`lib/re1.5` | 这些是主仓库**普通目录**，`git checkout -- lib/` 可恢复 |
| `lib/micropython-lib` | `micropython-lib submodule is not initialized` |
| `lib/mbedtls`、`lib/berkeley-db-1.xx` | unix 标准变体默认启用 SSL/BTree |

## 3. 两处关键修改

### 3.1 `lv_conf.h`（user_modules/lv_binding_micropython 下）

```c
#define LV_MEM_SIZE (512 * 1024U)   /* 默认 64KB，800x480 多页面不够 */
#define LV_FONT_MONTSERRAT_48 1     /* 大号时钟数字 */
```

`LV_USE_SDL` / `LV_USE_LINUX_FBDEV` 由 `-DMICROPY_SDL` / `-DMICROPY_FB` 自动映射，不用手改。

### 3.2 让绑定生成包含公开头

绑定默认只预处理 `lvgl_private.h`，因此 **`lv.sdl_window_create`、`lv.linux_fbdev_create`、
`lv.binfont_create` 都不会被生成**。加一个合并入口：

`user_modules/lv_binding_micropython/lv_binding_all.h`

```c
#ifndef LV_BINDING_ALL_H
#define LV_BINDING_ALL_H
#include "lvgl/lvgl_private.h"
#include "lvgl/lvgl.h"
#endif
```

再把 `user_modules/lv_binding_micropython/micropython.mk` 里预处理规则改成这个文件：

```diff
-		$(LVGL_DIR)/lvgl_private.h | $(LV_PP_FILTER) > $(LVGL_PP)
+		$(LVGL_BINDING_DIR)/lv_binding_all.h | $(LV_PP_FILTER) > $(LVGL_PP)
```

并把 `lv_binding_all.h` 加进 `ALL_LVGL_SRC` 依赖，改完删掉旧的
`build-lvgl/lvgl/lvgl.pp.c`、`lv_mpy.c` 强制重新生成。

> 注意：`#include "lvgl/..."` 是相对 `lv_binding_micropython/` 的路径，
> 写成 `#include "lvgl_private.h"` 会因为包含路径不同而找不到头文件。

## 4. 编译

```bash
make -C mpy-cross                      # 一次即可
make -C ports/unix VARIANT=lvgl -j3     # 不要用默认 standard 变体：它不含 lvgl 模块
```

Pi 3B 上首次约 20–30 分钟；只改 Python UI 时不需要重编。

产物：`ports/unix/build-lvgl/micropython`（约 2.3MB）。

## 5. 验证

```bash
cd ~/nexai/demo
~/nexai_src/ports/unix/build-lvgl/micropython -c "
import lvgl as lv; lv.init()
print(lv.version_major(), lv.version_minor())
print(hasattr(lv,'linux_fbdev_create'), hasattr(lv,'sdl_window_create'), hasattr(lv,'binfont_create'))
"
```

## 6. 踩过的坑

| 现象 | 原因 / 处理 |
|---|---|
| `no module named 'lvgl'` | 用了默认 `standard` 变体，必须 `VARIANT=lvgl` |
| `lib/oofatfs/ff.h: No such file` | 主仓库普通目录被删，`git checkout -- lib/` |
| `micropython-lib submodule is not initialized` | `git submodule update --init lib/micropython-lib` |
| 没有 `sdl_window_create` | 未打 3.2 的补丁，或构建时缺 `libsdl2-dev` |
| 中文显示方框 | `demo/assets/fonts/nexai_*.bin` 没生成/没同步，见 `tools/make_fonts.sh` |
