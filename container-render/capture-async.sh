#!/usr/bin/env bash
set -euo pipefail

# Launch container-render/benchmark.sh in the background and return immediately.
# The background run writes the normal artifact contract plus async status files.
#
# Usage:
#   container-render/capture-async.sh
#   RUN_ID=my-shot CASES=btop container-render/capture-async.sh
#   WAIT=0.5 RUN_ID=black-check CASES=hello container-render/capture-async.sh

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BENCHMARK="$ROOT_DIR/container-render/benchmark.sh"

RUN_ID="${RUN_ID:-${STAMP:-$(python3 - <<'PY'
from datetime import datetime, timezone
print(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
PY
)}}"
OUT_ROOT="${OUT_ROOT:-$ROOT_DIR/artifacts/container-render/baseline-$RUN_ID}"
ASYNC_LOG="$OUT_ROOT/async.log"
STATUS="$OUT_ROOT/status.env"

if [[ -e "$OUT_ROOT" && "${ALLOW_OVERWRITE:-0}" != "1" ]]; then
  echo "[error] artifact directory already exists: $OUT_ROOT" >&2
  echo "[error] choose another RUN_ID/OUT_ROOT or set ALLOW_OVERWRITE=1" >&2
  exit 4
fi
mkdir -p "$OUT_ROOT"

write_status() {
  local status="$1"
  local pid="$2"
  local exit_code="$3"
  local finished_utc="$4"
  {
    printf 'schema=%q\n' 'container-render-async-status-v1'
    printf 'run_id=%q\n' "$RUN_ID"
    printf 'status=%q\n' "$status"
    printf 'pid=%q\n' "$pid"
    printf 'exit_code=%q\n' "$exit_code"
    printf 'created_utc=%q\n' "$CREATED_UTC"
    printf 'finished_utc=%q\n' "$finished_utc"
    printf 'out_root=%q\n' "$OUT_ROOT"
    printf 'async_log=%q\n' "$ASYNC_LOG"
    printf 'summary=%q\n' "$OUT_ROOT/summary.tsv"
    printf 'manifest=%q\n' "$OUT_ROOT/manifest.env"
  } >"$STATUS"
}

CREATED_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
: >"$ASYNC_LOG"
write_status running "" "" ""

export RUN_ID OUT_ROOT ASYNC_LOG STATUS CREATED_UTC BENCHMARK
export CASES="${CASES:-hello,btop}"
export RUNS="${RUNS:-1}"
export WAIT="${WAIT:-5}"

nohup bash -c '
set -u
{
  echo "[async] started run_id=$RUN_ID out_root=$OUT_ROOT"
  if ALLOW_OVERWRITE=1 RUN_ID="$RUN_ID" OUT_ROOT="$OUT_ROOT" CASES="$CASES" RUNS="$RUNS" WAIT="$WAIT" "$BENCHMARK"; then
    code=0
    state=done
  else
    code=$?
    state=failed
  fi
  finished_utc="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  tmp="$STATUS.tmp"
  {
    printf "schema=%q\n" "container-render-async-status-v1"
    printf "run_id=%q\n" "$RUN_ID"
    printf "status=%q\n" "$state"
    printf "pid=%q\n" "$$"
    printf "exit_code=%q\n" "$code"
    printf "created_utc=%q\n" "$CREATED_UTC"
    printf "finished_utc=%q\n" "$finished_utc"
    printf "out_root=%q\n" "$OUT_ROOT"
    printf "async_log=%q\n" "$ASYNC_LOG"
    printf "summary=%q\n" "$OUT_ROOT/summary.tsv"
    printf "manifest=%q\n" "$OUT_ROOT/manifest.env"
  } >"$tmp"
  mv "$tmp" "$STATUS"
  echo "[async] finished status=$state exit_code=$code"
  exit "$code"
} >>"$ASYNC_LOG" 2>&1
' >/dev/null 2>&1 &
PID=$!

write_status running "$PID" "" ""

cat <<EOF
run_id=$RUN_ID
pid=$PID
status=$STATUS
out_root=$OUT_ROOT
summary=$OUT_ROOT/summary.tsv
manifest=$OUT_ROOT/manifest.env
async_log=$ASYNC_LOG
EOF
