#!/usr/bin/env bash
set -euo pipefail

# Capture a small, repeatable performance baseline for container-render.
# This script does not change the render stack; it only wraps run.sh, stores
# logs/PNGs under artifacts/container-render, and summarizes timing lines.
#
# Usage:
#   container-render/benchmark.sh
#   RUNS=3 WAIT=8 container-render/benchmark.sh
#   CASES=hello RUNS=5 container-render/benchmark.sh
#   RUN_ID=my-run CASES=btop container-render/benchmark.sh

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RENDER_DIR="$ROOT_DIR/container-render"
RUN_SH="$RENDER_DIR/run.sh"

RUNS="${RUNS:-1}"
WAIT="${WAIT:-8}"
CASES="${CASES:-hello,btop}"
RUN_ID="${RUN_ID:-${STAMP:-$(python3 - <<'PY'
from datetime import datetime, timezone
print(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
PY
)}}"
OUT_ROOT="${OUT_ROOT:-$ROOT_DIR/artifacts/container-render/baseline-$RUN_ID}"
SUMMARY="$OUT_ROOT/summary.tsv"
MANIFEST="$OUT_ROOT/manifest.env"

if ! command -v identify >/dev/null; then
  echo "[error] ImageMagick identify is required to validate screenshot quality" >&2
  exit 5
fi

if [[ -e "$OUT_ROOT" && "${ALLOW_OVERWRITE:-0}" != "1" ]]; then
  echo "[error] artifact directory already exists: $OUT_ROOT" >&2
  echo "[error] choose another RUN_ID/OUT_ROOT or set ALLOW_OVERWRITE=1" >&2
  exit 4
fi
mkdir -p "$OUT_ROOT"

{
  printf 'schema=%q\n' 'container-render-artifacts-v1'
  printf 'run_id=%q\n' "$RUN_ID"
  printf 'created_utc=%q\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  printf 'cases=%q\n' "$CASES"
  printf 'runs=%q\n' "$RUNS"
  printf 'wait=%q\n' "$WAIT"
  printf 'width=%q\n' "${WIDTH:-1400}"
  printf 'height=%q\n' "${HEIGHT:-900}"
  printf 'kitty_width=%q\n' "${KITTY_WIDTH:-1200}"
  printf 'kitty_height=%q\n' "${KITTY_HEIGHT:-760}"
  printf 'font_size=%q\n' "${FONT_SIZE:-13}"
  printf 'summary=%q\n' "$SUMMARY"
} >"$MANIFEST"

printf 'case\trun\tout\tlog\thost_total_ms\tcontainer_total_ms\txvfb_ms\ttmux_ms\tkitty_launch_ms\twait_ms\tscrot_ms\timage_mean\timage_max\n' >"$SUMMARY"

run_case() {
  local case_name="$1"
  local run_idx="$2"
  local out_name="${case_name}-${run_idx}.png"
  local log="$OUT_ROOT/${case_name}-${run_idx}.log"
  local status=0

  local -a cmd
  case "$case_name" in
    hello)
      cmd=(bash -lc 'printf "hello from container-render\\n"; sleep 10')
      ;;
    btop)
      cmd=(btop)
      ;;
    *)
      echo "[error] unknown benchmark case: $case_name" >&2
      return 2
      ;;
  esac

  echo "[benchmark] case=$case_name run=$run_idx out=$OUT_ROOT/$out_name"
  if OUT_DIR="$OUT_ROOT" OUT_NAME="$out_name" WAIT="$WAIT" "$RUN_SH" -- "${cmd[@]}" >"$log" 2>&1; then
    status=0
  else
    status=$?
  fi

  local host_total="" container_total="" xvfb="" tmux="" kitty="" wait_ms="" scrot="" image_mean="" image_max=""
  host_total="$(awk -F= '/^host_total_ms=/{print $2}' "$log" | tail -1)"
  if grep -q 'metrics_ms' "$log"; then
    container_total="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* total=\([0-9][0-9]*\).*/\1/p')"
    xvfb="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* xvfb=\([0-9][0-9]*\).*/\1/p')"
    tmux="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* tmux=\([0-9][0-9]*\).*/\1/p')"
    kitty="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* kitty_launch=\([0-9][0-9]*\).*/\1/p')"
    wait_ms="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* wait=\([0-9][0-9]*\).*/\1/p')"
    scrot="$(grep 'metrics_ms' "$log" | tail -1 | sed -n 's/.* scrot=\([0-9][0-9]*\).*/\1/p')"
  fi

  if [[ -f "$OUT_ROOT/$out_name" ]]; then
    image_mean="$(identify -format '%[mean]' "$OUT_ROOT/$out_name")"
    image_max="$(identify -format '%[max]' "$OUT_ROOT/$out_name")"
  fi

  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$case_name" "$run_idx" "$OUT_ROOT/$out_name" "$log" "${host_total:-}" "${container_total:-}" \
    "${xvfb:-}" "${tmux:-}" "${kitty:-}" "${wait_ms:-}" "${scrot:-}" "${image_mean:-}" "${image_max:-}" >>"$SUMMARY"

  if [[ "$status" -ne 0 ]]; then
    echo "[benchmark] failed case=$case_name run=$run_idx status=$status log=$log" >&2
    return "$status"
  fi
  if [[ "${image_max:-0}" == "0" ]]; then
    echo "[benchmark] failed case=$case_name run=$run_idx: screenshot is fully black (image_max=0)" >&2
    echo "[benchmark] log=$log out=$OUT_ROOT/$out_name" >&2
    return 3
  fi
}

IFS=',' read -r -a case_list <<<"$CASES"
for case_name in "${case_list[@]}"; do
  for ((i = 1; i <= RUNS; i++)); do
    run_case "$case_name" "$i"
  done
done

echo "summary=$SUMMARY"
column -t -s $'\t' "$SUMMARY" || cat "$SUMMARY"
