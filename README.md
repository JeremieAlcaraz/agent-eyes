# agent-eyes

Tools that give AI coding agents eyes on interfaces they cannot read: terminal UIs, Neovim, anything rendered on a screen instead of a DOM.

A browser agent can query the page. A terminal agent cannot: bugs are visual (a float covering completion, a flickering statusline, a black screenshot), and poking at the user's real session is risky. These tools let an agent launch an isolated target, capture what it really looks like, as text or as a PNG, and check the result on its own.

## What's inside

| Folder | What it does |
|---|---|
| [`nvim-puppet/`](nvim-puppet) | AI-first CLI to start, observe and debug isolated Neovim instances, with stable JSON output, text and image snapshots, deterministic scenarios and three training bugs |
| [`container-render/`](container-render) | Headless screenshots of any terminal command on macOS, inside an Apple `container` Linux VM (Xvfb → Kitty → tmux → PNG), without stealing focus. Async runner, artifact contract, benchmarks, black-frame detection |
| [`mac-render/`](mac-render) | "Ghost" renderer: runs a command in a minimized Kitty window and captures it, for when a Linux stack is overkill |
| [`lxc-render/`](lxc-render) | Runbook and bootstrap for a headless render node in a Proxmox LXC container (Xvfb, Kitty, Neovim, Chromium, xdotool), no desktop environment |

## nvim-puppet

```bash
cd nvim-puppet && uv tool install .
nvim-puppet doctor --port 6670
nvim-puppet start --port 6670
nvim-puppet --json snapshot text --port 6670 --out snap.txt
nvim-puppet scenario run level1 --port 6670
nvim-puppet stop --port 6670
```

- **Isolated**: dedicated `NVIM_APPNAME` and XDG roots; `~/.config/nvim` is never touched.
- **Agent-friendly**: every command returns `ok`, a stable `code` (`INSTANCE_STARTED`, `SNAPSHOT_SAVED`…), a `message`, a `hint` on failure, `data` and a `run_id`.
- **Snapshots**: UI grid as text (headless), or PNG on macOS via [Peekaboo](https://github.com/steipete/Peekaboo).
- **Training bugs**: L1 Lua runtime error, L2 floating overlay covering completion, L3 statusline drift in insert mode.

Specs: `SPEC-CLI.md`, `OUTPUT-CONTRACT.md`, `ERRORS.md` (in French). Companion agent skill: [nvim-puppet-debug](https://github.com/JeremieAlcaraz/skills/tree/main/nvim-puppet-debug).

## container-render

```bash
brew install container && container system start
container-render/run.sh --build -- btop

# non-blocking capture: the agent keeps working, then polls status.env
WAIT=12 container-render/capture-async.sh -- bash -lc 'printf "hello\n"; sleep 15'
```

Each run writes a manifest, a `summary.tsv` with timings and an `image_max` check (a fully black capture fails), logs and the PNG. See `container-render/README.md` and `ARTIFACTS.md`.

## Related

Two open-source TUI drivers I evaluated alongside these: [agent-tui](https://github.com/pproenca/agent-tui) and [tui-use](https://github.com/onesuper/tui-use).

## License

[MIT](LICENSE)
