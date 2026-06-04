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
WAIT=1 container-render/run.sh -- btop
OUT_NAME=nvim.png WAIT=1 container-render/run.sh -- nvim --clean
OUT_NAME=demo.png container-render/run.sh -- bash -lc 'printf "hello\\n"; sleep 2'
```

## Metrics

The container entrypoint prints inner timings:

- `xvfb`: virtual display startup
- `tmux`: tmux session creation
- `kitty_launch`: Kitty process launch handoff
- `wait`: render wait window before screenshot
- `scrot`: screenshot capture
- `total`: inside-container total

The host wrapper prints `host_total_ms`, including Apple container startup/action overhead.
