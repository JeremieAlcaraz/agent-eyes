#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
STATE_DIR="$ROOT_DIR/.state"
STATE_FILE="$STATE_DIR/ws6_worker.json"
mkdir -p "$STATE_DIR"

WS="${WS:-6}"
PORT="${PORT:-6699}"

focused_ws() {
  aerospace list-workspaces --focused | tr -d '[:space:]'
}

pane_exists() {
  local pane_id="$1"
  wezterm cli list --format json | python3 - "$pane_id" <<'PY'
import json,sys
pid=int(sys.argv[1])
panes=json.load(sys.stdin)
print("yes" if any(p.get("pane_id")==pid for p in panes) else "no")
PY
}

cmd="${1:-}"
case "$cmd" in
  bootstrap)
    cur="$(focused_ws)"
    if [[ "$cur" != "$WS" ]]; then
      echo "❌ Refus (safe): passe d'abord sur WS$WS puis relance bootstrap."
      exit 2
    fi

    if [[ -f "$STATE_FILE" ]]; then
      pane_id="$(python3 -c "import json;print(json.load(open('$STATE_FILE'))['pane_id'])")"
      if [[ "$(pane_exists "$pane_id")" == "yes" ]]; then
        echo "✅ Worker déjà prêt."
        exit 0
      fi
      rm -f "$STATE_FILE"
    fi

    pane_id="$(wezterm cli spawn --new-window --cwd "$ROOT_DIR" zsh -lc 'exec zsh -l')"

    window_id="$(aerospace list-windows --workspace "$WS" --json | python3 - <<'PY'
import json,sys
wins=json.load(sys.stdin)
wez=[w for w in wins if w.get("app-name")=="WezTerm"]
print(wez[-1]["window-id"] if wez else "")
PY
)"

    python3 - <<PY
import json, pathlib
state={"workspace":"$WS","pane_id":int("$pane_id"),"window_id":int("$window_id"),"port":int("$PORT")}
path=pathlib.Path("$STATE_FILE")
path.write_text(json.dumps(state, indent=2))
print("✅ Worker créé:", path)
PY
    ;;

  capture)
    [[ -f "$STATE_FILE" ]] || { echo "❌ Pas de worker. Lance bootstrap en WS6."; exit 3; }

    pane_id="$(python3 -c "import json;print(json.load(open('$STATE_FILE'))['pane_id'])")"
    window_id="$(python3 -c "import json;print(json.load(open('$STATE_FILE'))['window_id'])")"

    [[ "$(pane_exists "$pane_id")" == "yes" ]] || { echo "❌ Worker mort. cleanup puis bootstrap."; exit 4; }

    wezterm cli send-text --pane-id "$pane_id" --no-paste $'\u0003'
    wezterm cli send-text --pane-id "$pane_id" --no-paste $'cd "'$ROOT_DIR'"\n'
    wezterm cli send-text --pane-id "$pane_id" --no-paste $'nvim -u NONE -N --listen 127.0.0.1:'"$PORT"$'\n'

    "$ROOT_DIR/.venv/bin/python" - <<PY
import time, pynvim
for _ in range(200):
    try:
        n=pynvim.attach("tcp", address="127.0.0.1", port=$PORT); break
    except Exception: time.sleep(0.1)
else: raise SystemExit("nvim rpc not ready")
n.input(":Lsp")
n.command("redraw")
time.sleep(0.25)
PY

    out="${2:-$ROOT_DIR/artifacts/ws6-proof.png}"
    mkdir -p "$(dirname "$out")"
    screencapture -x -l "$window_id" "$out"

    "$ROOT_DIR/.venv/bin/python" - <<PY
import pynvim
n=pynvim.attach("tcp", address="127.0.0.1", port=$PORT)
n.input("\\x1b:qa!\\r")
PY

    echo "✅ Capture: $out"
    ;;

  cleanup)
    [[ -f "$STATE_FILE" ]] || { echo "ℹ️ Rien à cleanup."; exit 0; }
    pane_id="$(python3 -c "import json;print(json.load(open('$STATE_FILE'))['pane_id'])")"
    wezterm cli kill-pane --pane-id "$pane_id" >/dev/null 2>&1 || true
    rm -f "$STATE_FILE"
    echo "✅ Worker supprimé."
    ;;

  *)
    echo "Usage: $0 {bootstrap|capture|cleanup} [capture_path]"
    exit 1
    ;;
esac
