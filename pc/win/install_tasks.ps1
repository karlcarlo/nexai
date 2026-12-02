#Requires -Version 5.1
<#
  nexai 桌宠 · Windows 计划任务安装器

  做三件事：
    1. 写入 %APPDATA%\nexai\config.json（broker 地址）
    2. 注册两个登录自启的后台任务：NexaiWatcher（磁盘/内存/CPU 告警）、NexaiReminders（定时提醒）
    3. 发一条测试消息，确认链路通

  用法：
    powershell -ExecutionPolicy Bypass -File install_tasks.ps1 -DeviceHost 192.168.31.181
#>

param(
  [string]$DeviceHost = "192.168.31.181",
  [int]$Port = 1883,
  [string]$Device = "rasp3b"
)

$ErrorActionPreference = "Stop"
$PcDir = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path (Join-Path $PcDir "watcher.py"))) {
  throw "没找到 watcher.py，请确认 pc\win\ 和 pc\ 的相对位置没变"
}

# ---------- 找 Python ----------
$pyExe = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
$pyConsole = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $pyExe) { $pyExe = $pyConsole }
if (-not $pyExe) {
  throw "没找到 Python。请先安装 Python 3.9+，安装时勾选 Add Python to PATH"
}
if ($pyExe -like "*WindowsApps*") {
  Write-Warning "检测到 Microsoft Store 版 Python（WindowsApps）。计划任务里它经常启动失败，建议换成 python.org 的安装包。"
}
Write-Host "Python(后台): $pyExe"

# ---------- 写配置 ----------
$cfgDir = Join-Path $env:APPDATA "nexai"
New-Item -ItemType Directory -Force -Path $cfgDir | Out-Null
$cfgPath = Join-Path $cfgDir "config.json"
if (-not (Test-Path $cfgPath)) {
  $cfg = @{
    mqtt      = @{ host = $DeviceHost; port = $Port }
    device_id = $Device
  } | ConvertTo-Json -Depth 4
  Set-Content -Path $cfgPath -Value $cfg -Encoding UTF8
  Write-Host "已写配置: $cfgPath"
} else {
  Write-Host "配置已存在，保持不动: $cfgPath"
}

# ---------- 复制提醒清单 ----------
$remSrc = Join-Path $PcDir "reminders.json"
$remDst = Join-Path $cfgDir "reminders.json"
if ((Test-Path $remSrc) -and -not (Test-Path $remDst)) {
  Copy-Item $remSrc $remDst
  Write-Host "已复制提醒清单: $remDst"
}

# ---------- 注册任务 ----------
function Register-NexaiTask {
  param([string]$Name, [string]$Script, [string]$ScriptArgs)

  $action = New-ScheduledTaskAction -Execute $pyExe `
    -Argument ('"{0}" {1}' -f $Script, $ScriptArgs) -WorkingDirectory $PcDir
  $trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
  $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

  Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
  Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger `
    -Settings $settings -RunLevel Limited `
    -Description "nexai 桌宠：$Name" | Out-Null
  Write-Host "已注册任务: $Name"
}

Register-NexaiTask -Name "NexaiWatcher"   -Script (Join-Path $PcDir "watcher.py")   -ScriptArgs "--loop"
Register-NexaiTask -Name "NexaiReminders" -Script (Join-Path $PcDir "reminders.py") -ScriptArgs "--loop"
Register-NexaiTask -Name "NexaiMetrics"   -Script (Join-Path $PcDir "metrics.py")   -ScriptArgs "--loop"

Start-ScheduledTask -TaskName "NexaiWatcher"
Start-ScheduledTask -TaskName "NexaiReminders"
Start-ScheduledTask -TaskName "NexaiMetrics"

# ---------- 测试推送 ----------
Write-Host "发送测试消息…"
$testArgs = @((Join-Path $PcDir "nexai_push.py"), "--title", "安装完成",
              "--body", "Windows 计划任务已就绪：告警 + 定时提醒",
              "--source", "system", "--host", $DeviceHost, "--port", $Port, "--device", $Device)
$testExe = $pyConsole
if (-not $testExe) { $testExe = $pyExe }
try {
  & $testExe @testArgs
} catch {
  Write-Warning "测试推送失败：$($_.Exception.Message)"
}

Write-Host ""
Write-Host "完成。桌面端应该已经收到「安装完成」。" -ForegroundColor Green
Write-Host "查看指标: python `"$(Join-Path $PcDir 'watcher.py')`" --list"
Write-Host "编辑提醒: $(Join-Path $cfgDir 'reminders.json')（首次请从 pc\reminders.json 复制）"
