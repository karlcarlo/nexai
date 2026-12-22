#!/bin/sh
# nexai 心跳看门狗
# 应用活着但界面冻住时（例如事件循环死锁），systemd 不会重启它。
# 这里按心跳文件的年龄兜底：超过 LIMIT 秒没更新就重启服务。
set -u
HB="${NEXAI_HEARTBEAT:-/run/nexai/heartbeat}"
LAST=/run/nexai-watchdog.last
SVC=nexai-demo
LIMIT=60        # 心跳超过 60 秒没更新 → 认为卡死
COOLDOWN=120    # 两次重启至少间隔 120 秒

systemctl is-active --quiet "$SVC" || exit 0

now=$(date +%s)
age=-1
if [ -f "$HB" ]; then
    age=$(( now - $(stat -c %Y "$HB") ))
else
    # 文件还不存在：按服务启动时长判断（刚启动的前 60 秒不算）
    enter=$(systemctl show -p ActiveEnterTimestampMonotonic --value "$SVC" 2>/dev/null || echo 0)
    up=$(cut -d. -f1 /proc/uptime)
    since=$(( up - enter / 1000000 ))
    [ "$since" -gt "$LIMIT" ] && age=$since
fi
[ "$age" -ge 0 ] || exit 0
[ "$age" -le "$LIMIT" ] && exit 0

if [ -f "$LAST" ]; then
    last=$(cat "$LAST" 2>/dev/null || echo 0)
    [ $(( now - last )) -lt "$COOLDOWN" ] && exit 0
fi
logger -t nexai-watchdog "心跳停在 ${age}s 前，重启 ${SVC}"
echo "$now" > "$LAST"
systemctl restart "$SVC"
