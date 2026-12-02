#Requires -Version 5.1
# 卸载 nexai 的两个计划任务（保留配置文件）
foreach ($name in @("NexaiWatcher", "NexaiReminders")) {
  Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
  Write-Host "已移除任务: $name"
}
