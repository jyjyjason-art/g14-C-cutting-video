#!/bin/zsh
set -euo pipefail

ROOT="/Users/jun/Desktop/automatic_tool/douyin-downloader"
CONFIG="$ROOT/config.yml"
if [[ ! -f "$CONFIG" ]]; then
  CONFIG="$ROOT/config.audio_only.yml"
fi

"$ROOT/.venv/bin/python" "$ROOT/run.py" -c "$CONFIG" --audio-only "$@"
