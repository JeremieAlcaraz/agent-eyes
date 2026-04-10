#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$ROOT_DIR/artifacts"
OUT_FILE="${1:-$OUT_DIR/nvim-lsp.png}"

mkdir -p "$OUT_DIR"

osascript <<APPLESCRIPT
tell application "Terminal"
  activate
  do script "cd $ROOT_DIR && nvim"
end tell
delay 1.2
tell application "System Events"
  keystroke ":Lsp"
end tell
delay 0.5
APPLESCRIPT

screencapture -x "$OUT_FILE"

echo "Screenshot saved: $OUT_FILE"
