# Windows 端部署（计划任务 + 后台脚本）

桌宠在 Pi 上跑，Windows 只负责"什么时候推什么消息"。整套东西是**纯 Python 标准库**，
不需要装 paho、不需要管理员权限、不需要装服务。

## 1. 前置

- Python 3.9+，装官方安装包（python.org），安装时勾 **Add Python to PATH**
- ⚠️ 不要用 Microsoft Store 版 Python：它的 `pythonw.exe` 是应用别名，计划任务里经常起不来
- 电脑和 Pi 在同一个局域网

## 2. 安装（一条命令）

把仓库拷到电脑（比如 `D:\nexai`），然后双击：

```
pc\win\install_tasks.bat
```

或者用 PowerShell 指定地址：

```powershell
powershell -ExecutionPolicy Bypass -File pc\win\install_tasks.ps1 -DeviceHost 192.168.31.181
```

脚本会做四件事：

1. 写 `%APPDATA%\nexai\config.json`（broker 地址、设备名）
2. 复制一份提醒清单到 `%APPDATA%\nexai\reminders.json`
3. 注册三个**登录自启**的后台任务：`NexaiWatcher`、`NexaiReminders`、`NexaiMetrics`
4. 发一条「安装完成」到桌宠，确认链路通

> 任务用 `pythonw.exe` 跑，没有黑窗口；崩溃后每分钟自动重启（最多 999 次）。

## 3. 验证

- 桌宠屏幕应弹出「安装完成」
- 任务计划程序 → 任务计划程序库 → 看到 `NexaiWatcher`、`NexaiReminders`、`NexaiMetrics`，状态"正在运行"
- 手动看指标：

```powershell
python pc\watcher.py --list
# /      可用  83.2%   838.1 GB
# mem    23%
# cpu    5%
```

### 仪表盘数据

`NexaiMetrics` 每 3 秒把 CPU/内存/GPU/磁盘/网络/温度推到设备端「仪表盘」页。
依赖 `psutil`（已装就不用管）与 `nvidia-smi`（N 卡自带）；没有 N 卡时 GPU 只显示型号。

单独手动跑：

```powershell
python pc\metrics.py --once --dry-run   # 看一眼采样结果
python pc\metrics.py --loop             # 前台跑，Ctrl+C 停
```

只补注册这一个任务（不动另外两个）：`powershell -File D:\app\nexai\win\add_metrics_task.ps1`

## 4. 日常使用

### 定时提醒

编辑 `%APPDATA%\nexai\reminders.json`（安装时已复制一份示例）：

```json
[
  {"at": "09:30", "title": "站会",     "body": "准备昨天进度", "days": [1,2,3,4,5]},
  {"at": "18:10", "title": "写日报",   "days": [1,2,3,4,5]},
  {"at": "20:00", "title": "提醒吃药", "level": "warn", "days": [1,2,3,4,5,6,7]}
]
```

`days` 里 1=周一 … 7=周日；省略就是每天。改完不用重启，30 秒内生效。
`level` 可选 `info`/`warn`/`urgent`，决定桌宠上的颜色和提示强度。

### 手动推一条

```powershell
python pc\nexai_push.py --title "构建完成" --body "耗时 2m13s" --source build
python pc\nexai_push.py --title "磁盘告警" --body "C 盘 6%" --level urgent
```

标题/正文支持任意中文（设备端用 6763 字的 GB2312 内容字体渲染，含二级生僻字）。

### 接到自己的脚本里

任何构建/批处理脚本末尾加一行即可：

```bat
python D:\nexai\pc\nexai_push.py --title "构建结束" --body "%ERRORLEVEL%" --source build
```

Python 里：

```python
import sys; sys.path.insert(0, r"D:\nexai\pc")
from nexai_push import push
push("训练完成", "loss=0.12", level="info", source="ai")
```

## 5. 告警阈值

`NexaiWatcher` 默认：磁盘可用 < 10%、内存 > 90%、CPU > 92%，同一告警 30 分钟内不重复。
要改就改任务参数（任务计划程序 → 右键属性 → 操作）：

```
"E:\...\watcher.py" --loop --disk-min 15 --mem-max 85 --cooldown 3600
```

或者干脆再装一个任务跑 `--once`，用触发器设定频率。

## 6. 排错

| 现象 | 原因 / 处理 |
|---|---|
| 桌宠没反应，`python pc\nexai_push.py ...` 报 "推送失败" | 先确认 Pi 在线：`ping 192.168.31.181`；再确认 broker：`Test-NetConnection 192.168.31.181 -Port 1883` |
| 计划任务"上次运行结果"是 0x1 / 0x2 | 多半是 Store 版 Python；换成 python.org 安装包，重跑安装脚本 |
| 任务在跑但从不推送 | 看 `%APPDATA%\nexai\watch_state.json` 的冷却时间戳；或手动 `python pc\watcher.py --once --dry-run --disk-min 99` 验证逻辑 |
| 提醒重复弹 | 状态文件 `%APPDATA%\nexai\reminders_state.json` 被删了；保留即可 |
| 中文乱码（旧版控制台） | 脚本已强制 UTF-8 输出；若仍有问题在 cmd 里先 `chcp 65001` |
| 公司电脑有代理/防火墙 | 只用到**出站** TCP 1883，一般不需要放行；确有问题时在防火墙里放行 pythonw.exe 出站 |

## 7. 卸载

```
pc\win\uninstall_tasks.bat
```

只删两个计划任务，配置和提醒清单保留在 `%APPDATA%\nexai\`。
