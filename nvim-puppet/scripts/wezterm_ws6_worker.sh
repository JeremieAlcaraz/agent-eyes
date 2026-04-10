#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
STATE_DIR="$ROOT_DIR/.state"
STATE_FILE="$STATE_DIR/ws6_wezterm_worker.json"
mkdir -p "$STATE_DIR"

WS="${WS:-6}"
PORT="${PORT:-6699}"
OUT_FILE_DEFAULT="$ROOT_DIR/artifacts/nvim-lsp-rpc-ws6-wezterm-worker.png"

cmd="${1:-}"
if [[ -z "$cmd" ]]; then
  echo "Usage: $0 <bootstrap|capture|cleanup> [out_file]"
  exit 1
fi

json_val() {
  local key="$1"
  python3 - "$STATE_FILE" "$key" <<'PY'
import json,sys
p=sys.argv[1];k=sys.argv[2]
with open(p) as f:
    d=json.load(f)
print(d.get(k, ""))
PY
}

pane_exists() {
  local pane_id="$1"
  wezterm cli list --format json | python3 - "$pane_id" <<'PY'
import json,sys
pid=int(sys.argv[1])
panes=json.load(sys.stdin)
print('yes' if any(p.get('pane_id')==pid for p in panes) else 'no')
PY
}

focused_ws() {
  aerospace list-workspaces --focused | head -n1 | tr -d '[:space:]'
}

case "$cmd" in
  bootstrap)
    # idempotent: ne crée pas de nouvelle fenêtre si un worker valide existe déjà
    if [[ -f "$STATE_FILE" ]]; then
      existing_pane="$(json_val pane_id)"
      existing_window="$(json_val window_id)"
      if [[ -n "$existing_pane" ]] && [[ "$(pane_exists "$existing_pane")" == "yes" ]]; then
        echo "Worker déjà prêt (workspace=$WS, pane=$existing_pane, window=$existing_window)."
        echo "Utilise: $0 capture"
        exit 0
      fi
      rm -f "$STATE_FILE"
    fi

    current_ws="$(focused_ws)"
    if [[ "$current_ws" != "$WS" ]]; then
      echo "Refus: pour éviter le flash sur ton workspace courant, lance bootstrap depuis le workspace $WS."
      echo "Workspace actuel: $current_ws"
      exit 2
    fi

    before_json="$(aerospace list-windows --workspace "$WS" --json)"
    pane_id="$(wezterm cli spawn --new-window --cwd "$ROOT_DIR" zsh -lc 'exec zsh -l')"

    window_id="$(python3 - "$before_json" "$WS" <<'PY'
import json, subprocess, sys, time
before = json.loads(sys.argv[1])
ws = sys.argv[2]
before_ids = {w['window-id'] for w in before if w.get('app-name') == 'WezTerm'}
for _ in range(60):
    out = subprocess.check_output(['aerospace','list-windows','--workspace',ws,'--json'], text=True)
    wins = json.loads(out)
    cands = [w for w in wins if w.get('app-name') == 'WezTerm' and w['window-id'] not in before_ids]
    if cands:
        print(cands[-1]['window-id'])
        raise SystemExit(0)
    time.sleep(0.1)
raise SystemExit(1)
PY
)"

    python3 - <<PY
import json, pathlib
state = {
  'workspace': '$WS',
  'pane_id': int('$pane_id'),
  'window_id': int('$window_id'),
  'root_dir': '$ROOT_DIR',
}
path = pathlib.Path('$STATE_FILE')
path.write_text(json.dumps(state, indent=2))
print(path)
PY

    echo "Worker prêt (workspace=$WS, pane=$pane_id, window=$window_id)"
    ;;

  capture)
    out_file="${2:-$OUT_FILE_DEFAULT}"

    if [[ ! -f "$STATE_FILE" ]]; then
      echo "State absent. Lance d'abord: $0 bootstrap"
      exit 3
    fi

    pane_id="$(json_val pane_id)"
    window_id="$(json_val window_id)"

    ws_windows_json="$(aerospace list-windows --workspace "$WS" --json)"
    on_ws="$(python3 - "$window_id" "$ws_windows_json" <<'PY'
import json,sys
wid=int(sys.argv[1])
wins=json.loads(sys.argv[2])
print('yes' if any(w.get('window-id')==wid for w in wins) else 'no')
PY
)"
    if [[ "$on_ws" != "yes" ]]; then
      echo "La fenêtre worker ($window_id) n'est pas sur workspace $WS."
      exit 4
    fi

    # vérifie que le pane existe encore
    pane_exists_val="$(pane_exists "$pane_id")"
    if [[ "$pane_exists_val" != "yes" ]]; then
      echo "Pane $pane_id introuvable. Lance: $0 cleanup puis $0 bootstrap"
      exit 5
    fi

    # reset shell and run nvim clean in full screen pane
    wezterm cli send-text --pane-id "$pane_id" --no-paste $'\u0003'
    wezterm cli send-text --pane-id "$pane_id" --no-paste $'cd "'$ROOT_DIR'"\n'
    wezterm cli send-text --pane-id "$pane_id" --no-paste $'nvim -u NONE -N --listen 127.0.0.1:'"$PORT"$'\n'

    "$ROOT_DIR/.venv/bin/python" - <<PY
import time, pynvim
for _ in range(200):
    try:
        nvim = pynvim.attach('tcp', address='127.0.0.1', port=$PORT)
        break
    except Exception:
        time.sleep(0.1)
else:
    raise SystemExit('nvim rpc not ready (essaie cleanup + bootstrap)')

nvim.input(':Lsp')
nvim.command('redraw')
time.sleep(0.25)
PY

    mkdir -p "$(dirname "$out_file")"
    screencapture -x -l "$window_id" "$out_file"

    # close nvim only; worker shell remains for next run (no flash)
    "$ROOT_DIR/.venv/bin/python" - <<PY
import pynvim
nvim = pynvim.attach('tcp', address='127.0.0.1', port=$PORT)
nvim.input('\\x1b:qa!\\r')
PY

    echo "Screenshot saved: $out_file"
    ;;

  cleanup)
    if [[ ! -f "$STATE_FILE" ]]; then
      echo "Rien à nettoyer (pas de state)."
      exit 0
    fi

    pane_id="$(json_val pane_id)"
    wezterm cli kill-pane --pane-id "$pane_id" >/dev/null 2>&1 || true
    rm -f "$STATE_FILE"
    echo "Worker supprimé + state nettoyé"
    ;;

  *)
    echo "Commande inconnue: $cmd"
    exit 1
    ;;
esac
