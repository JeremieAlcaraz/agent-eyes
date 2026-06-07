# Artifact contract — container-render

`container-render` writes generated files under `artifacts/container-render/`, which is intentionally ignored by Git.

## Benchmark run directory

`container-render/benchmark.sh` creates one directory per run:

```text
artifacts/container-render/baseline-<run_id>/
├── manifest.env
├── summary.tsv
├── status.env          # async runs only
├── async.log           # async runs only
├── <case>-<run>.png
└── <case>-<run>.log
```

Default `run_id` is a UTC timestamp with microseconds, for example `20260604T073211.123456Z`. Override it when a stable name is useful:

```bash
RUN_ID=my-baseline CASES=hello,btop container-render/benchmark.sh
```

If the target directory already exists, the benchmark fails instead of overwriting it. Use a different `RUN_ID`/`OUT_ROOT`, or explicitly opt in:

```bash
ALLOW_OVERWRITE=1 RUN_ID=my-baseline container-render/benchmark.sh
```

## Files

| File | Purpose |
|---|---|
| `manifest.env` | Run-level parameters: schema, run id, cases, run count, wait, dimensions, font size and summary path. Values are shell-escaped with `printf %q`. The `wait` field records the agent-chosen render wait for that run. |
| `summary.tsv` | One row per capture with paths, timing metrics and image quality metrics. |
| `<case>-<run>.png` | Screenshot captured from the virtual display. |
| `<case>-<run>.log` | Raw output from `container-render/run.sh`, including inner metrics and host timing. |
| `status.env` | Async status: `running`, `done`, or `failed`, with PID, exit code and paths. |
| `async.log` | Async wrapper log containing the benchmark stdout/stderr and completion line. |

## Required summary columns

`summary.tsv` uses schema `container-render-artifacts-v1` and contains:

```text
case, run, out, log,
host_total_ms, container_total_ms,
xvfb_ms, tmux_ms, kitty_launch_ms, wait_ms, scrot_ms,
image_mean, image_max
```

`image_mean` and `image_max` come from ImageMagick `identify`. A fully black screenshot has `image_max=0` and is considered a failed capture. If a command needs longer to render useful content, retry with a larger explicit `WAIT`; the chosen value is preserved in `manifest.env`.

## Direct render output

`container-render/run.sh` still supports direct one-off captures:

```bash
OUT_NAME=btop.png WAIT=6 container-render/run.sh -- btop
```

Direct runs write to `artifacts/container-render/<OUT_NAME>` by default and may overwrite the same `OUT_NAME`. For repeatable or multi-run work, prefer `benchmark.sh` because it creates an isolated run directory and preserves logs plus summary metadata.

## Reading a completed run

For a completed async run, agents should read files in this order:

1. `status.env` — decide whether the run is `running`, `done`, or `failed`.
2. `manifest.env` — confirm the intended parameters such as `wait`, dimensions and command.
3. `summary.tsv` — find the PNG/log paths and verify `image_max > 0`.
4. `<case>-<run>.png` — final screenshot artifact.
5. `<case>-<run>.log` / `async.log` — debug timing or failure details.

A minimal success check is:

```bash
source artifacts/container-render/baseline-<run_id>/status.env
test "$status" = done
test "$exit_code" = 0
awk -F '\t' 'NR == 2 && $13 > 0 { ok=1 } END { exit ok ? 0 : 1 }' "$summary"
```

## Async status

`container-render/capture-async.sh` starts a capture in the background and returns the expected artifact paths immediately. Without `--`, it delegates to `benchmark.sh` and uses `CASES`. With `-- <command>`, it delegates directly to `run.sh` and captures that arbitrary command. It adds:

```text
status.env
async.log
```

`status.env` uses schema `container-render-async-status-v1` and shell-escaped values. Relevant fields:

```text
status=running|done|failed
pid=<background pid>
exit_code=<capture workflow exit code once finished>
mode=cases|command
command=<shell-escaped command display, command mode only>
out_root=<run directory>
summary=<summary.tsv path>
manifest=<manifest.env path>
async_log=<async.log path>
```

`exit_code` is the capture workflow exit code: `0` means the capture produced a
validated non-black screenshot, `3` means the screenshot was fully black, and
other non-zero values come from the wrapper or render command. It is not a
reliable application exit code for the command running inside tmux.

In command mode, `ASYNC_CASE_NAME` overrides the default basename derived from
the first command argument:

```bash
ASYNC_CASE_NAME=my-shell RUN_ID=demo container-render/capture-async.sh -- bash -lc 'printf "hello\n"; sleep 10'
```

This produces `my-shell-1.png` and `my-shell-1.log` in the run directory.
