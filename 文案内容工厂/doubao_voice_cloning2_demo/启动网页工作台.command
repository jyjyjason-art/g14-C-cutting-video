#!/bin/zsh
set -e

BASE_DIR="$(cd "$(dirname "$0")" && pwd)"
SCRIPT_PATH="$BASE_DIR/scripts/web_app.py"
PORT="${1:-8787}"
URL="http://127.0.0.1:${PORT}"

cd "$BASE_DIR"

echo "正在启动豆包声音复刻网页工作台..."
echo "项目目录: $BASE_DIR"
echo "访问地址: $URL"
echo ""

python3 "$SCRIPT_PATH" "$PORT" &
SERVER_PID=$!

sleep 1

open "$URL"

echo "网页工作台已打开。"
echo "如果要停止服务，请关闭这个终端窗口，或按 Ctrl+C。"
echo ""

wait $SERVER_PID
