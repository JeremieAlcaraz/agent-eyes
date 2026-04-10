#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$ROOT_DIR/artifacts"
OUT_FILE="${1:-$OUT_DIR/nvim-lsp-rpc-ws6.png}"
TARGET_WS="${2:-6}"
PORT="${3:-6677}"

mkdir -p "$OUT_DIR"

ORIG_WS="$(aerospace list-workspaces --focused | head -n1 | tr -d '[:space:]')"

cleanup() {
  # Ferme la fenêtre Terminal ouverte pour ce run (si encore en avant-plan)
  osascript <<'APPLESCRIPT' >/dev/null 2>&1 || true
tell application "Terminal"
  if (count of windows) > 0 then
    try
      close front window saving no
    end try
  end if
end tell
APPLESCRIPT

  # Retourne à l'espace initial
  if [[ -n "${ORIG_WS:-}" ]]; then
    aerospace workspace "$ORIG_WS" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

# 1) Isoler l'opération sur le workspace cible
aerospace workspace "$TARGET_WS"

# 2) Ouvrir Terminal + Neovim visible avec serveur RPC
osascript <<APPLESCRIPT
tell application "Terminal"
  activate
  do script "cd '$ROOT_DIR' && nvim --listen 127.0.0.1:$PORT"
end tell
APPLESCRIPT

# 3) Attendre que le serveur RPC soit prêt
for _ in $(seq 1 30); do
  if "$ROOT_DIR/.venv/bin/python" - <<PY >/dev/null 2>&1
import pynvim
pynvim.attach('tcp', address='127.0.0.1', port=$PORT)
print('ok')
PY
  then
    break
  fi
  sleep 0.2
done

# 4) Envoyer :Lsp via RPC (sans simulation clavier OS)
"$ROOT_DIR/.venv/bin/python" - <<PY
import time
import pynvim
nvim = pynvim.attach('tcp', address='127.0.0.1', port=$PORT)
nvim.input(':Lsp')
nvim.command('redraw')
time.sleep(0.3)
PY

# 5) Capture d'écran
sleep 0.2
screencapture -x "$OUT_FILE"

# 6) Quitter Neovim proprement via RPC
"$ROOT_DIR/.venv/bin/python" - <<PY >/dev/null 2>&1 || true
import pynvim
nvim = pynvim.attach('tcp', address='127.0.0.1', port=$PORT)
nvim.input('\x1b:qa!\r')
PY

echo "Screenshot saved: $OUT_FILE"
