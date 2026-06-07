# container-render

Local macOS ghost renderer for TUI/tmux screenshots using Apple `container`.

Goal: reproduce the `lxc-render` stack locally without stealing macOS focus:

```text
Apple container Linux VM -> Xvfb -> Kitty -> tmux -> TUI -> scrot PNG
```

## Setup

```bash
brew install container
container system start --enable-kernel-install
container system kernel set --recommended # if prompted/setup did not finish
```

## Build

```bash
container-render/run.sh --build -- btop
```

This builds `localhost/tmux-render:latest`, runs `btop`, captures a PNG into
`artifacts/container-render/tmux.png`, and prints timing metrics.

## Run

```bash
WAIT=6 container-render/run.sh -- btop
OUT_NAME=nvim.png WAIT=8 container-render/run.sh -- nvim --clean
OUT_NAME=demo.png WAIT=8 container-render/run.sh -- bash -lc 'printf "hello\\n"; sleep 10'
```

Shorter waits can produce valid but fully black screenshots on this stack. For
validated captures with non-black checks and isolated outputs, prefer
`container-render/benchmark.sh`.

## Baseline benchmark

Use the benchmark wrapper to record a repeatable baseline without changing the
render stack:

```bash
container-render/benchmark.sh
RUNS=3 WAIT=6 container-render/benchmark.sh
CASES=hello RUNS=5 container-render/benchmark.sh
```

It runs the `hello` and `btop` cases by default, writes PNGs and per-run logs
under `artifacts/container-render/baseline-<run_id>/`, then prints a compact
`summary.tsv` with host timings, in-container timings, and ImageMagick
`image_mean`/`image_max` values. A run fails if the screenshot is fully black
(`image_max=0`). The default benchmark `WAIT=6` is the current fast-safe
profile for `hello`/`btop`: it removes about two seconds from the previous
conservative `WAIT=8` while keeping validated non-black captures in benchmark
runs. Arbitrary command captures remain more conservative by default because
shell/custom commands showed more startup variance.

Artifact contract:

- `manifest.env`: run parameters and schema marker
- `summary.tsv`: one row per capture with timings and quality metrics
- `<case>-<run>.png`: screenshot
- `<case>-<run>.log`: raw render log

The run directory is created with a microsecond UTC `RUN_ID` by default and is
not overwritten unless `ALLOW_OVERWRITE=1` is set. See
[`ARTIFACTS.md`](ARTIFACTS.md) for the full contract.

## Agent workflow end-to-end

Use this path when an agent needs a screenshot without blocking the active user
workflow:

```bash
WAIT=12 ASYNC_CASE_NAME=doc-demo RUN_ID=doc-demo \
  container-render/capture-async.sh -- bash -lc 'printf "hello\\n"; sleep 15'
```

The wrapper returns immediately with the expected paths:

```text
run_id=doc-demo
pid=<background-pid>
status=.../artifacts/container-render/baseline-doc-demo/status.env
out_root=.../artifacts/container-render/baseline-doc-demo
summary=.../summary.tsv
manifest=.../manifest.env
async_log=.../async.log
```

Then poll and inspect the result:

```bash
source artifacts/container-render/baseline-doc-demo/status.env
printf 'status=%s exit_code=%s\n' "$status" "$exit_code"

# When status=done, inspect the capture metadata:
column -t -s $'\t' artifacts/container-render/baseline-doc-demo/summary.tsv
source artifacts/container-render/baseline-doc-demo/manifest.env
printf 'wait=%s\n' "$wait"
```

Success criteria for agents:

- `status=done`
- `exit_code=0`
- `manifest.env` records the intended `wait=<value>`
- `summary.tsv` has `image_max > 0`
- the PNG listed in `summary.tsv` exists and is visually useful

If `status=failed` with `exit_code=3` or `image_max=0`, retry with a larger
`WAIT` and/or make the command stay alive longer.

## Async capture

Use the async wrapper when you want the render to continue in the background and
get the artifact paths immediately:

```bash
container-render/capture-async.sh
RUN_ID=my-btop CASES=btop container-render/capture-async.sh
RUN_ID=my-command container-render/capture-async.sh -- btop
ASYNC_CASE_NAME=my-shell RUN_ID=demo-shell container-render/capture-async.sh -- bash -lc 'printf "hello\\n"; sleep 10'
```

Without `--`, it runs benchmark `CASES`. With `-- <command>`, it captures that
arbitrary command through `container-render/run.sh`. Async `CASES` mode defaults
to `WAIT=6`; async command mode defaults to `WAIT=8`. Short-lived commands must
stay alive longer than the wait window to be visible.

Use `ASYNC_CASE_NAME` in command mode to choose the PNG/log basename. For
example, `ASYNC_CASE_NAME=my-shell` produces `my-shell-1.png` and
`my-shell-1.log` instead of a generic `bash-1.*`.

It prints `run_id`, `pid`, `status`, `out_root`, `summary`, `manifest`, and
`async_log`, then returns without waiting for the container render to finish.
Poll `status.env` to know when the run is `done` or `failed`. `exit_code` is the
capture workflow exit code, not necessarily the real exit code of the command
running inside tmux:

```bash
source artifacts/container-render/baseline-my-btop/status.env
echo "$status $exit_code $summary"
```

## Agent-driven WAIT strategy

`WAIT` is an agent decision, not a fixed truth. Defaults are chosen to be useful
starting points, but the right value depends on how long the target command takes
to render useful content.

Current defaults:

- `WAIT=6` for benchmark/`CASES` captures and simple TUI commands like `btop`.
- `WAIT=8` for arbitrary async command captures, because shell/custom commands
  showed more startup variance.

Suggested ranges:

| Command type | Suggested `WAIT` | Notes |
|---|---:|---|
| Fast TUI like `btop` | 6-8s | Use `WAIT=6` first, raise if black/flaky. |
| Simple shell text | 8-10s | The command must keep running long enough to be captured. |
| Simple `nvim` | 10-15s | Allows terminal + editor UI to settle. |
| Heavy TUI, plugins, LSP, bootstrap | 15-30s | Prefer explicit larger waits for first capture. |

For command captures, make the command stay alive longer than the wait window:

```bash
WAIT=12 ASYNC_CASE_NAME=wait-doc RUN_ID=wait-doc \
  container-render/capture-async.sh -- bash -lc 'printf "hello\\n"; sleep 15'
```

The chosen wait is recorded in `manifest.env` as `wait=<value>`. If a capture is
fully black, the `image_max=0` guard fails the run so the agent can retry with a
larger wait or a longer-lived command.

## Fast-safe profile

The current default profile was validated with:

- `RUN_ID=perf-w6-benchmark WAIT=6 CASES=hello,btop RUNS=2 container-render/benchmark.sh`
- `WAIT=6 container-render/capture-async.sh -- btop`
- `WAIT=8 container-render/capture-async.sh -- bash -lc 'printf "hello\\n"; sleep 10'`

Observed validated ranges on this machine:

| Profile | Cases | container_total_ms | host_total_ms | image_max |
|---|---|---:|---:|---:|
| `WAIT=6` benchmark | `hello`, `btop` x2 | ~6290-6344 | ~7535-9689 | > 0 |
| `WAIT=6` async command | `btop` | ~6439 | ~10033 | > 0 |
| `WAIT=8` async command | shell | ~8370-8388 | ~22563-25956 | > 0 |

`WAIT=8` remains the safer override for command captures or when the host is
under heavy load. `WAIT=5` and lower have repeatedly produced black captures, so
keep the non-black `image_max` guard enabled.

## Metrics

The container entrypoint prints inner timings:

- `xvfb`: virtual display startup
- `tmux`: tmux session creation
- `kitty_launch`: Kitty process launch handoff
- `wait`: render wait window before screenshot
- `scrot`: screenshot capture
- `total`: inside-container total

The host wrapper prints `host_total_ms`, including Apple container startup/action overhead. `benchmark.sh` preserves these values in its per-run logs and `summary.tsv`.
