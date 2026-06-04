#!/usr/bin/env bash
set -euo pipefail

IMAGE="${IMAGE:-localhost/tmux-render:latest}"
OUT_DIR="${OUT_DIR:-$PWD/artifacts/container-render}"
OUT_NAME="${OUT_NAME:-tmux.png}"
OUT="$OUT_DIR/$OUT_NAME"
mkdir -p "$OUT_DIR"

if [[ "${1:-}" == "--build" ]]; then
  shift
  container build --progress plain -t "$IMAGE" "$(dirname "$0")"
fi

if [[ "${1:-}" == "--" ]]; then shift; fi

now_ms() { python3 - <<'PY'
import time
print(int(time.time() * 1000))
PY
}

T0=$(now_ms)
container run --rm --progress none \
  -e WIDTH="${WIDTH:-1400}" \
  -e HEIGHT="${HEIGHT:-900}" \
  -e KITTY_WIDTH="${KITTY_WIDTH:-1200}" \
  -e KITTY_HEIGHT="${KITTY_HEIGHT:-760}" \
  -e WAIT="${WAIT:-2}" \
  -e FONT_SIZE="${FONT_SIZE:-13}" \
  -e LANG="${LANG:-C.UTF-8}" \
  -e LC_ALL="${LC_ALL:-C.UTF-8}" \
  -e TERM="${TERM:-xterm-kitty}" \
  -v "$OUT_DIR:/out" \
  "$IMAGE" "/out/$OUT_NAME" -- "$@"
T1=$(now_ms)

echo "host_total_ms=$((T1-T0))"
echo "out=$OUT"
file "$OUT" || true
