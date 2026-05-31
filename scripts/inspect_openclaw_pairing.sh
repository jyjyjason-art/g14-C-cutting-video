#!/usr/bin/env bash
set -euo pipefail

find /root/.openclaw -maxdepth 4 -type f | sort
echo "===GREP==="
grep -RIn "pair\|device\|pending" /root/.openclaw 2>/dev/null || true
