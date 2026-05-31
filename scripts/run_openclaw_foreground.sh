#!/usr/bin/env bash
set -euo pipefail

openclaw gateway run >/tmp/openclaw-foreground.log 2>&1 &
