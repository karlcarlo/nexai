#!/usr/bin/env bash
# 从开发机把 demo 同步到树莓派
# 用法: ./deploy/deploy.sh [用户@主机]
set -euo pipefail
cd "$(dirname "$0")/.."
TARGET="${1:-rasp@192.168.31.181}"
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' \
  demo tools deploy docs README.md \
  "$TARGET:~/nexai/"
echo "已同步到 $TARGET:~/nexai/"
