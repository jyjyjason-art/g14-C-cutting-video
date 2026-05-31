#!/bin/zsh

set -euo pipefail

ROOT_DIR="${1:-/Users/jun/Desktop/automatic_tool}"
FACTORY_DIR="$ROOT_DIR/文案内容工厂"
DOWNLOADER_DIR="$ROOT_DIR/douyin-downloader"
ASR_DIR="$ROOT_DIR/macmini_api_bundle"

print_item() {
  local label="$1"
  local result="$2"
  local detail="$3"
  printf "%-24s %-6s %s\n" "$label" "$result" "$detail"
}

echo "文案内容工厂环境检查"
echo "ROOT_DIR=$ROOT_DIR"
echo

if [ -d "$FACTORY_DIR" ]; then
  print_item "文案内容工厂目录" "OK" "$FACTORY_DIR"
else
  print_item "文案内容工厂目录" "MISS" "$FACTORY_DIR"
fi

if [ -d "$DOWNLOADER_DIR" ]; then
  print_item "douyin-downloader" "OK" "$DOWNLOADER_DIR"
else
  print_item "douyin-downloader" "MISS" "$DOWNLOADER_DIR"
fi

if [ -d "$ASR_DIR" ]; then
  print_item "macmini_api_bundle" "OK" "$ASR_DIR"
else
  print_item "macmini_api_bundle" "MISS" "$ASR_DIR"
fi

if command -v python3 >/dev/null 2>&1; then
  print_item "python3" "OK" "$(command -v python3)"
else
  print_item "python3" "MISS" "未找到"
fi

if [ -x "$DOWNLOADER_DIR/.venv/bin/python" ]; then
  print_item "下载器虚拟环境" "OK" "$DOWNLOADER_DIR/.venv/bin/python"
else
  print_item "下载器虚拟环境" "MISS" "$DOWNLOADER_DIR/.venv/bin/python"
fi

if [ -x "$ASR_DIR/.venv/bin/python" ]; then
  print_item "转录虚拟环境" "OK" "$ASR_DIR/.venv/bin/python"
else
  print_item "转录虚拟环境" "MISS" "$ASR_DIR/.venv/bin/python"
fi

if command -v ffmpeg >/dev/null 2>&1; then
  print_item "ffmpeg" "OK" "$(command -v ffmpeg)"
elif [ -x "$ASR_DIR/.venv/lib/python3.9/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1" ]; then
  print_item "ffmpeg" "OK" "$ASR_DIR/.venv/lib/python3.9/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
else
  print_item "ffmpeg" "MISS" "未找到系统 ffmpeg 或 imageio-ffmpeg 二进制"
fi

if [ -f "$ASR_DIR/doubao_asr_stream_demo.py" ]; then
  print_item "ASR Demo" "OK" "$ASR_DIR/doubao_asr_stream_demo.py"
else
  print_item "ASR Demo" "MISS" "$ASR_DIR/doubao_asr_stream_demo.py"
fi

if [ -f "$ASR_DIR/scripts/asr_client.py" ]; then
  print_item "ASR Client" "OK" "$ASR_DIR/scripts/asr_client.py"
else
  print_item "ASR Client" "MISS" "$ASR_DIR/scripts/asr_client.py"
fi

if [ -f "$DOWNLOADER_DIR/run_audio_only.sh" ]; then
  print_item "音频下载脚本" "OK" "$DOWNLOADER_DIR/run_audio_only.sh"
else
  print_item "音频下载脚本" "MISS" "$DOWNLOADER_DIR/run_audio_only.sh"
fi

echo
echo "建议："
echo "1. 直播或口播转录优先使用 MP4 原音轨，不要默认使用 *_music.mp3。"
echo "2. 当前 ASR 链路优先使用 wav/PCM 16k 单声道。"
echo "3. 搬到其他电脑后，先运行本脚本，再执行正式流程。"
