from __future__ import annotations

import argparse
import json

from .runtime import resolve_runtime_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nvim-puppet",
        description="AI-first CLI for isolated Neovim debug workflows (scaffold v1)",
    )

    parser.add_argument("--json", action="store_true", help="Output compact JSON")
    parser.add_argument("--json-full", action="store_true", help="Output full JSON debug context")
    parser.add_argument("--verbose", action="store_true", help="Verbose human logs")

    parser.add_argument("--profile", default="nvim-puppet", help="Isolated runtime profile name (default: nvim-puppet)")
    parser.add_argument("--nvim-appname", help="Override NVIM_APPNAME (defaults to profile)")
    parser.add_argument("--xdg-config-home", help="Override XDG_CONFIG_HOME root")
    parser.add_argument("--xdg-data-home", help="Override XDG_DATA_HOME root")
    parser.add_argument("--xdg-state-home", help="Override XDG_STATE_HOME root")
    parser.add_argument("--xdg-cache-home", help="Override XDG_CACHE_HOME root")

    sub = parser.add_subparsers(dest="command")

    for name in ("start", "status", "stop", "run", "doctor"):
        sub.add_parser(name, help=f"{name} command (placeholder)")

    snapshot = sub.add_parser("snapshot", help="Snapshot commands")
    snapshot_sub = snapshot.add_subparsers(dest="snapshot_command")
    snapshot_sub.add_parser("text", help="Capture textual snapshot (placeholder)")
    snapshot_sub.add_parser("image", help="Capture image snapshot (placeholder)")

    scenario = sub.add_parser("scenario", help="Scenario commands")
    scenario_sub = scenario.add_subparsers(dest="scenario_command")
    scenario_run = scenario_sub.add_parser("run", help="Run a debug scenario (placeholder)")
    scenario_run.add_argument("level", nargs="?", choices=["level1", "level2", "level3"], help="Scenario level")

    return parser


def _print_human(args, payload: dict[str, object]) -> None:
    runtime = payload["data"]["runtime"]
    print(
        "OK RUNTIME_RESOLVED "
        f"command={payload['data']['command']} "
        f"profile={runtime['profile']} "
        f"app={runtime['nvim_appname']}"
    )

    if args.verbose:
        resolved = runtime["resolved"]
        print(f"  config_dir={resolved['config_dir']}")
        print(f"  data_dir={resolved['data_dir']}")
        print(f"  state_dir={resolved['state_dir']}")
        print(f"  cache_dir={resolved['cache_dir']}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    runtime = resolve_runtime_config(args)
    payload = {
        "ok": True,
        "code": "RUNTIME_RESOLVED",
        "message": "runtime isolation resolved",
        "hint": None,
        "data": {
            "command": args.command,
            "runtime": runtime.to_dict(),
        },
    }

    if args.json or args.json_full:
        print(json.dumps(payload, indent=2 if args.json_full else None, ensure_ascii=False))
    else:
        _print_human(args, payload)

    return 0
