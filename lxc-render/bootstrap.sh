#!/usr/bin/env bash
set -euo pipefail

# Bootstrap a Debian 13 LXC into a programmable headless rendering node.
# Installs Xvfb + Kitty + tmux + Neovim + Chromium + screenshot tooling,
# then creates helper scripts in /usr/local/bin.
#
# Usage inside the container as root:
#   bash bootstrap.sh
#
# From your Mac, for the ai-lxc container used in the runbook:
#   scp bootstrap.sh root@192.0.2.20:/root/bootstrap.sh
#   tailscale ssh root@192.0.2.20 'bash /root/bootstrap.sh'

if [[ "${EUID}" -ne 0 ]]; then
  echo "[error] Please run as root" >&2
  exit 1
fi

echo "[1/5] Installing packages..."
export DEBIAN_FRONTEND=noninteractive
apt update
apt install -y \
  xvfb \
  kitty \
  tmux \
  neovim \
  scrot \
  imagemagick \
  x11-apps \
  xdotool \
  dbus-x11 \
  btop \
  chromium \
  fonts-firacode \
  fonts-noto-color-emoji \
  fonts-liberation

echo "[2/5] Writing /usr/local/bin/render-btop..."
cat > /usr/local/bin/render-btop <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
OUT="${1:-/tmp/btop.png}"
DISPLAY_NUM="${DISPLAY_NUM:-99}"
WIDTH="${WIDTH:-1920}"
HEIGHT="${HEIGHT:-1080}"
WAIT="${WAIT:-4}"
export DISPLAY=":${DISPLAY_NUM}"
export LIBGL_ALWAYS_SOFTWARE=1
export KITTY_DISABLE_WAYLAND=1
export XDG_RUNTIME_DIR=/tmp/runtime-root
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

cleanup() {
  pkill -P $$ 2>/dev/null || true
  if [[ -n "${XVFB_PID:-}" ]]; then kill "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

rm -f "/tmp/.X${DISPLAY_NUM}-lock"
Xvfb "$DISPLAY" -screen 0 "${WIDTH}x${HEIGHT}x24" -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 1

kitty \
  --override linux_display_server=x11 \
  --override initial_window_width=1600 \
  --override initial_window_height=900 \
  --override font_family="Fira Code" \
  --override font_size=14 \
  --hold sh -lc "TERM=xterm-kitty btop" &

sleep "$WAIT"
scrot "$OUT"
identify "$OUT"
EOF
chmod +x /usr/local/bin/render-btop

echo "[3/5] Writing /usr/local/bin/render-nvim..."
cat > /usr/local/bin/render-nvim <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
OUT="${1:-/tmp/nvim.png}"
DISPLAY_NUM="${DISPLAY_NUM:-99}"
WIDTH="${WIDTH:-1920}"
HEIGHT="${HEIGHT:-1080}"
WAIT="${WAIT:-3}"
export DISPLAY=":${DISPLAY_NUM}"
export LIBGL_ALWAYS_SOFTWARE=1
export KITTY_DISABLE_WAYLAND=1
export XDG_RUNTIME_DIR=/tmp/runtime-root
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"

cleanup() {
  pkill -P $$ 2>/dev/null || true
  if [[ -n "${XVFB_PID:-}" ]]; then kill "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

rm -f "/tmp/.X${DISPLAY_NUM}-lock"
Xvfb "$DISPLAY" -screen 0 "${WIDTH}x${HEIGHT}x24" -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 1

cat > /tmp/demo.lua <<'LUA'
vim.cmd("set number relativenumber")
vim.cmd("colorscheme habamax")
vim.api.nvim_buf_set_lines(0, 0, -1, false, {
  "-- Headless render node demo",
  "local stack = { 'Xvfb', 'Kitty', 'tmux', 'Neovim', 'scrot' }",
  "for _, tool in ipairs(stack) do",
  "  print('rendering with ' .. tool)",
  "end",
  "",
  "-- Screenshot generated inside Proxmox LXC, no desktop needed ✨",
})
LUA

kitty \
  --override linux_display_server=x11 \
  --override initial_window_width=1600 \
  --override initial_window_height=900 \
  --override font_family="Fira Code" \
  --override font_size=16 \
  --hold sh -lc "TERM=xterm-kitty nvim --clean +'luafile /tmp/demo.lua'" &

sleep "$WAIT"
scrot "$OUT"
identify "$OUT"
EOF
chmod +x /usr/local/bin/render-nvim

echo "[4/5] Writing /usr/local/bin/render-url and render-url-click..."
cat > /usr/local/bin/render-url <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
URL="${1:-https://www.leboncoin.fr}"
OUT="${2:-/tmp/browser.png}"
DISPLAY_NUM="${DISPLAY_NUM:-98}"
WIDTH="${WIDTH:-1920}"
HEIGHT="${HEIGHT:-1080}"
WAIT="${WAIT:-8}"
export DISPLAY=":${DISPLAY_NUM}"
export LIBGL_ALWAYS_SOFTWARE=1
export XDG_RUNTIME_DIR=/tmp/runtime-root
PROFILE="${CHROME_PROFILE:-/tmp/chromium-render-profile}"
mkdir -p "$XDG_RUNTIME_DIR" "$PROFILE"
chmod 700 "$XDG_RUNTIME_DIR"

cleanup() {
  pkill -P $$ 2>/dev/null || true
  if [[ -n "${XVFB_PID:-}" ]]; then kill "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

rm -f "/tmp/.X${DISPLAY_NUM}-lock"
Xvfb "$DISPLAY" -screen 0 "${WIDTH}x${HEIGHT}x24" -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 1

chromium \
  --no-sandbox \
  --disable-dev-shm-usage \
  --disable-gpu \
  --window-size="${WIDTH},${HEIGHT}" \
  --window-position=0,0 \
  --user-data-dir="$PROFILE" \
  --no-first-run \
  --disable-default-apps \
  --disable-extensions \
  --disable-infobars \
  --lang=fr-FR \
  "$URL" &

sleep "$WAIT"
scrot "$OUT"
identify "$OUT"
EOF
chmod +x /usr/local/bin/render-url

cat > /usr/local/bin/render-url-click <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
URL="${1:-https://www.leboncoin.fr}"
OUT="${2:-/tmp/browser-click.png}"
DISPLAY_NUM="${DISPLAY_NUM:-97}"
WIDTH="${WIDTH:-1920}"
HEIGHT="${HEIGHT:-1080}"
WAIT="${WAIT:-8}"
AFTER_CLICK_WAIT="${AFTER_CLICK_WAIT:-4}"
CLICK_X="${CLICK_X:-1235}"
CLICK_Y="${CLICK_Y:-900}"
export DISPLAY=":${DISPLAY_NUM}"
export LIBGL_ALWAYS_SOFTWARE=1
export XDG_RUNTIME_DIR=/tmp/runtime-root
PROFILE="${CHROME_PROFILE:-/tmp/chromium-render-profile-click}"
mkdir -p "$XDG_RUNTIME_DIR" "$PROFILE"
chmod 700 "$XDG_RUNTIME_DIR"

cleanup() {
  pkill -P $$ 2>/dev/null || true
  if [[ -n "${XVFB_PID:-}" ]]; then kill "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

rm -f "/tmp/.X${DISPLAY_NUM}-lock"
Xvfb "$DISPLAY" -screen 0 "${WIDTH}x${HEIGHT}x24" -ac +extension GLX +render -noreset &
XVFB_PID=$!
sleep 1

chromium \
  --no-sandbox \
  --disable-dev-shm-usage \
  --disable-gpu \
  --window-size="${WIDTH},${HEIGHT}" \
  --window-position=0,0 \
  --user-data-dir="$PROFILE" \
  --no-first-run \
  --disable-default-apps \
  --disable-extensions \
  --disable-infobars \
  --lang=fr-FR \
  "$URL" &

sleep "$WAIT"
xdotool mousemove "$CLICK_X" "$CLICK_Y" click 1 || true
sleep "$AFTER_CLICK_WAIT"
scrot "$OUT"
identify "$OUT"
EOF
chmod +x /usr/local/bin/render-url-click

echo "[5/5] Smoke test package versions..."
Xvfb -version 2>&1 | head -n 1 || true
kitty --version || true
nvim --version | head -n 1 || true
tmux -V || true
chromium --version || true
scrot --version || true

echo ""
echo "[ok] Headless render node bootstrapped. Try:"
echo "  render-nvim /tmp/nvim.png"
echo "  render-btop /tmp/btop.png"
echo "  render-url https://www.leboncoin.fr /tmp/leboncoin.png"
echo "  render-url-click https://www.leboncoin.fr /tmp/leboncoin-accepted.png"
