#!/usr/bin/env bash
set -euo pipefail

/usr/bin/openclaw config set gateway.mode local
/usr/bin/openclaw config set gateway.bind loopback

mkdir -p /home/jun/.openclaw/logs
nohup /usr/bin/openclaw gateway run >/home/jun/.openclaw/logs/gateway-run.log 2>&1 &
