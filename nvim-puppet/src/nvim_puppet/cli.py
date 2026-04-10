from __future__ import annotations

import argparse
import json

from .lifecycle import start_instance, status_instance, stop_instance
from .runtime import resolve_runtime_config
from .snapshot import capture_text_snapshot


def _add_target_options(parser: argparse.ArgumentParser, default_port: int = 6670) -> None:
    parser.add_argument("--host", default="127.0.0.1", help="RPC host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=default_port, help=f"RPC port (default: {default_port})")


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

    start = sub.add_parser("start", help="Start isolated headless nvim instance")
    _add_target_options(start)

    status = sub.add_parser("status", help="Show instance status")
    _add_target_options(status)

    stop = sub.add_parser("stop", help="Stop isolated instance")
    _add_target_options(stop)

    run = sub.add_parser("run", help="run command (placeholder)")
    _add_target_options(run)

    doctor = sub.add_parser("doctor", help="doctor command (placeholder)")
    _add_target_options(doctor)

    snapshot = sub.add_parser("snapshot", help="Snapshot commands")
    snapshot_sub = snapshot.add_subparsers(dest="snapshot_command")

    snapshot_text = snapshot_sub.add_parser("text", help="Capture textual snapshot")
    _add_target_options(snapshot_text)
    snapshot_text.add_argument("--out", required=True, help="Output file path for text snapshot")

    snapshot_image = snapshot_sub.add_parser("image", help="Capture image snapshot (placeholder)")
    _add_target_options(snapshot_image)

    scenario = sub.add_parser("scenario", help="Scenario commands")
    scenario_sub = scenario.add_subparsers(dest="scenario_command")
    scenario_run = scenario_sub.add_parser("run", help="Run a debug scenario (placeholder)")
    scenario_run.add_argument("level", nargs="?", choices=["level1", "level2", "level3"], help="Scenario level")

    return parser


def _compact_human(payload: dict[str, object]) -> None:
    prefix = "OK" if payload.get("ok") else "ERR"
    code = payload.get("code")
    message = payload.get("message")
    hint = payload.get("hint")

    line = f"{prefix} {code} {message}"
    if hint:
        line += f' hint="{hint}"'
    print(line)


def _verbose_human(payload: dict[str, object]) -> None:
    _compact_human(payload)

    data = payload.get("data") or {}
    if isinstance(data, dict):
        runtime = data.get("runtime")
        if isinstance(runtime, dict):
            resolved = runtime.get("resolved", {})
            print(f"  profile={runtime.get('profile')}")
            print(f"  app={runtime.get('nvim_appname')}")
            for k in ("config_dir", "data_dir", "state_dir", "cache_dir", "runtime_dir", "instances_dir", "logs_dir"):
                if k in resolved:
                    print(f"  {k}={resolved[k]}")

        for k in ("pid", "host", "port", "log_file", "started_at", "path", "bytes", "lines", "cols"):
            if k in data:
                print(f"  {k}={data[k]}")


def _render_output(args, payload: dict[str, object]) -> None:
    if args.json or args.json_full:
        print(json.dumps(payload, indent=2 if args.json_full else None, ensure_ascii=False))
        return

    if args.verbose:
        _verbose_human(payload)
    else:
        _compact_human(payload)


def _attach_runtime(payload: dict[str, object], runtime_dict: dict[str, object], command: str) -> dict[str, object]:
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    merged = {"command": command, "runtime": runtime_dict}
    merged.update(data)
    payload["data"] = merged
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    runtime = resolve_runtime_config(args)

    command = args.command
    host = getattr(args, "host", "127.0.0.1")
    port = int(getattr(args, "port", 6670))

    if command == "start":
        payload = start_instance(runtime, host=host, port=port)
    elif command == "status":
        payload = status_instance(runtime, host=host, port=port)
    elif command == "stop":
        payload = stop_instance(runtime, host=host, port=port)
    elif command == "snapshot" and args.snapshot_command == "text":
        current = status_instance(runtime, host=host, port=port)
        if not current.get("ok"):
            payload = current
        else:
            payload = capture_text_snapshot(host=host, port=port, out_path=args.out)
    else:
        payload = {
            "ok": True,
            "code": "RUNTIME_RESOLVED",
            "message": "runtime isolation resolved",
            "hint": None,
            "data": {"command": command},
        }

    payload = _attach_runtime(payload, runtime.to_dict(), command)
    _render_output(args, payload)
    return 0 if payload.get("ok") else 1
