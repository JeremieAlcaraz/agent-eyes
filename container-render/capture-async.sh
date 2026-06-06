#!/usr/bin/env bash
set -euo pipefail

# Launch a container-render capture in the background and return immediately.
# By default this runs benchmark CASES. With `-- <command>`, it captures an
# arbitrary command through container-render/run.sh.
#
# Usage:
#   container-render/capture-async.sh
#   RUN_ID=my-shot CASES=btop container-render/capture-async.sh
#   RUN_ID=my-btop container-render/capture-async.sh -- btop
#   RUN_ID=my-shell container-render/capture-async.sh -- bash -lc 'printf "hello\\n"; sleep 10'

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BENCHMARK="$ROOT_DIR/container-render/benchmark.sh"
RUN_SH="$ROOT_DIR/container-render/run.sh"

MODE="cases"
CMD_DISPLAY=""
CMD_SLUG="command"
if [[ "${1:-}" == "--" ]]; then
  shift
  if [[ $# -eq 0 ]]; then
    echo "[error] missing command after --" >&2
    exit 2
  fi
  MODE="command"
  printf -v CMD_DISPLAY '%q ' "$@"
  CMD_DISPLAY="${CMD_DISPLAY% }"
  CMD_SLUG="${ASYNC_CASE_NAME:-$(printf '%s' "${1##*/}" | tr -cs '[:alnum:]_.-' '-' | sed 's/^-//; s/-$//' | cut -c1-48)}"
  CMD_SLUG="${CMD_SLUG:-command}"
fi

RUN_ID="${RUN_ID:-${STAMP:-$(python3 - <<'PY'
from datetime import datetime, timezone
print(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
PY
)}}"
OUT_ROOT="${OUT_ROOT:-$ROOT_DIR/artifacts/container-render/baseline-$RUN_ID}"
ASYNC_LOG="$OUT_ROOT/async.log"
STATUS="$OUT_ROOT/status.env"
SUMMARY="$OUT_ROOT/summary.tsv"
MANIFEST="$OUT_ROOT/manifest.env"

if [[ "$MODE" == "command" ]] && ! command -v identify >/dev/null; then
  echo "[error] ImageMagick identify is required to validate screenshot quality" >&2
  exit 5
fi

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
    printf 'mode=%q\n' "$MODE"
    printf 'command=%q\n' "$CMD_DISPLAY"
    printf 'out_root=%q\n' "$OUT_ROOT"
    printf 'async_log=%q\n' "$ASYNC_LOG"
    printf 'summary=%q\n' "$SUMMARY"
    printf 'manifest=%q\n' "$MANIFEST"
  } >"$STATUS"
}

CREATED_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
: >"$ASYNC_LOG"
write_status running "" "" ""

export RUN_ID OUT_ROOT ASYNC_LOG STATUS CREATED_UTC BENCHMARK RUN_SH MODE CMD_DISPLAY CMD_SLUG SUMMARY MANIFEST
export CASES="${CASES:-hello,btop}"
export RUNS="${RUNS:-1}"
if [[ -z "${WAIT:-}" ]]; then
  if [[ "$MODE" == "command" ]]; then
    export WAIT=8
  else
    export WAIT=6
  fi
else
  export WAIT
fi
export WIDTH="${WIDTH:-1400}"
export HEIGHT="${HEIGHT:-900}"
export KITTY_WIDTH="${KITTY_WIDTH:-1200}"
export KITTY_HEIGHT="${KITTY_HEIGHT:-760}"
export FONT_SIZE="${FONT_SIZE:-13}"

nohup bash -c '
set -u
write_final_status() {
  local state="$1"
  local code="$2"
  local finished_utc="$3"
  local tmp="$STATUS.tmp"
  {
    printf "schema=%q\n" "container-render-async-status-v1"
    printf "run_id=%q\n" "$RUN_ID"
    printf "status=%q\n" "$state"
    printf "pid=%q\n" "$$"
    printf "exit_code=%q\n" "$code"
    printf "created_utc=%q\n" "$CREATED_UTC"
    printf "finished_utc=%q\n" "$finished_utc"
    printf "mode=%q\n" "$MODE"
    printf "command=%q\n" "$CMD_DISPLAY"
    printf "out_root=%q\n" "$OUT_ROOT"
    printf "async_log=%q\n" "$ASYNC_LOG"
    printf "summary=%q\n" "$SUMMARY"
    printf "manifest=%q\n" "$MANIFEST"
  } >"$tmp"
  mv "$tmp" "$STATUS"
}

run_command_capture() {
  local out_name="${CMD_SLUG}-1.png"
  local log="$OUT_ROOT/${CMD_SLUG}-1.log"
  local status=0
  echo "[async] command=$CMD_DISPLAY"

  {
    printf "schema=%q\n" "container-render-artifacts-v1"
    printf "run_id=%q\n" "$RUN_ID"
    printf "created_utc=%q\n" "$CREATED_UTC"
    printf "mode=%q\n" "$MODE"
    printf "command=%q\n" "$CMD_DISPLAY"
    printf "runs=%q\n" "1"
    printf "wait=%q\n" "$WAIT"
    printf "width=%q\n" "$WIDTH"
    printf "height=%q\n" "$HEIGHT"
    printf "kitty_width=%q\n" "$KITTY_WIDTH"
    printf "kitty_height=%q\n" "$KITTY_HEIGHT"
    printf "font_size=%q\n" "$FONT_SIZE"
    printf "summary=%q\n" "$SUMMARY"
  } >"$MANIFEST"
  printf "case\trun\tout\tlog\thost_total_ms\tcontainer_total_ms\txvfb_ms\ttmux_ms\tkitty_launch_ms\twait_ms\tscrot_ms\timage_mean\timage_max\n" >"$SUMMARY"

  if OUT_DIR="$OUT_ROOT" OUT_NAME="$out_name" WAIT="$WAIT" WIDTH="$WIDTH" HEIGHT="$HEIGHT" KITTY_WIDTH="$KITTY_WIDTH" KITTY_HEIGHT="$KITTY_HEIGHT" FONT_SIZE="$FONT_SIZE" "$RUN_SH" -- "$@" >"$log" 2>&1; then
    status=0
  else
    status=$?
  fi

  local host_total="" container_total="" xvfb="" tmux="" kitty="" wait_ms="" scrot="" image_mean="" image_max=""
  host_total="$(awk -F= "/^host_total_ms=/{print \$2}" "$log" | tail -1)"
  if grep -q "metrics_ms" "$log"; then
    local metrics
    metrics="$(grep "metrics_ms" "$log" | tail -1)"
    container_total="$(printf "%s\n" "$metrics" | sed -n "s/.* total=\([0-9][0-9]*\).*/\1/p")"
    xvfb="$(printf "%s\n" "$metrics" | sed -n "s/.* xvfb=\([0-9][0-9]*\).*/\1/p")"
    tmux="$(printf "%s\n" "$metrics" | sed -n "s/.* tmux=\([0-9][0-9]*\).*/\1/p")"
    kitty="$(printf "%s\n" "$metrics" | sed -n "s/.* kitty_launch=\([0-9][0-9]*\).*/\1/p")"
    wait_ms="$(printf "%s\n" "$metrics" | sed -n "s/.* wait=\([0-9][0-9]*\).*/\1/p")"
    scrot="$(printf "%s\n" "$metrics" | sed -n "s/.* scrot=\([0-9][0-9]*\).*/\1/p")"
  fi

  if command -v identify >/dev/null && [[ -f "$OUT_ROOT/$out_name" ]]; then
    image_mean="$(identify -format "%[mean]" "$OUT_ROOT/$out_name")"
    image_max="$(identify -format "%[max]" "$OUT_ROOT/$out_name")"
  fi

  printf "%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n" \
    "$CMD_SLUG" "1" "$OUT_ROOT/$out_name" "$log" "${host_total:-}" "${container_total:-}" \
    "${xvfb:-}" "${tmux:-}" "${kitty:-}" "${wait_ms:-}" "${scrot:-}" "${image_mean:-}" "${image_max:-}" >>"$SUMMARY"

  if [[ "$status" -ne 0 ]]; then
    echo "[async] command failed status=$status log=$log"
    return "$status"
  fi
  if [[ "${image_max:-0}" == "0" ]]; then
    echo "[async] command screenshot is fully black (image_max=0) log=$log out=$OUT_ROOT/$out_name"
    return 3
  fi
}

{
  echo "[async] started run_id=$RUN_ID mode=$MODE out_root=$OUT_ROOT"
  if [[ "$MODE" == "command" ]]; then
    if run_command_capture "$@"; then
      code=0
      state=done
    else
      code=$?
      state=failed
    fi
  else
    # capture-async already created OUT_ROOT and performed the overwrite guard;
    # allow benchmark.sh to reuse that directory for the actual artifact files.
    if ALLOW_OVERWRITE=1 RUN_ID="$RUN_ID" OUT_ROOT="$OUT_ROOT" CASES="$CASES" RUNS="$RUNS" WAIT="$WAIT" "$BENCHMARK"; then
      code=0
      state=done
    else
      code=$?
      state=failed
    fi
  fi
  finished_utc="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  write_final_status "$state" "$code" "$finished_utc"
  echo "[async] finished status=$state exit_code=$code"
  exit "$code"
} >>"$ASYNC_LOG" 2>&1
' _ "$@" >/dev/null 2>&1 &
PID=$!

write_status running "$PID" "" ""

cat <<EOF
run_id=$RUN_ID
pid=$PID
status=$STATUS
out_root=$OUT_ROOT
summary=$SUMMARY
manifest=$MANIFEST
async_log=$ASYNC_LOG
EOF
