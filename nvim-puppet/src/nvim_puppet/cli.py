from __future__ import annotations

import argparse
import json
import time
import uuid

from .doctor import run_doctor
from .errors import normalize_error_payload
from .lifecycle import start_instance, status_instance, stop_instance
from .run import run_interactive
from .runtime import resolve_runtime_config
from .scenario import run_scenario
from .snapshot import capture_image_snapshot, capture_text_snapshot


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

    run = sub.add_parser("run", help="Launch isolated visible nvim with bug-level")
    _add_target_options(run)
    run.add_argument("--bug-level", type=int, choices=[1, 2, 3], default=1, help="Bug level to reproduce (1|2|3)")
    run.add_argument("--headless", action="store_true", help="Run headless (automation-friendly)")
    run.add_argument("--duration-ms", type=int, default=0, help="Auto-quit after N ms (useful for tests)")

    doctor = sub.add_parser("doctor", help="doctor command (placeholder)")
    _add_target_options(doctor)

    snapshot = sub.add_parser("snapshot", help="Snapshot commands")
    snapshot_sub = snapshot.add_subparsers(dest="snapshot_command")

    snapshot_text = snapshot_sub.add_parser("text", help="Capture textual snapshot")
    _add_target_options(snapshot_text)
    snapshot_text.add_argument("--out", required=True, help="Output file path for text snapshot")

    snapshot_image = snapshot_sub.add_parser("image", help="Capture image snapshot (PNG, uses peekaboo)")
    _add_target_options(snapshot_image)
    snapshot_image.add_argument("--out", required=True, help="Output file path for image snapshot (PNG)")
    snapshot_image.add_argument("--bug-level", type=int, choices=[1, 2, 3], help="Auto-launch visible nvim with this bug level if no instance running")

    scenario = sub.add_parser("scenario", help="Scenario commands")
    scenario_sub = scenario.add_subparsers(dest="scenario_command")
    scenario_run = scenario_sub.add_parser("run", help="Run a debug scenario")
    _add_target_options(scenario_run)
    scenario_run.add_argument("level", choices=["level1", "level2", "level3"], help="Scenario level")
    scenario_run.add_argument("--report", help="Optional report path (json or text)")
    scenario_run.add_argument("--format", dest="report_format", choices=["json", "text"], default="json", help="Scenario report format")

    return parser


def _kv_pairs(data: dict[str, object]) -> str:
    keys = (
        "path",
        "bytes",
        "lines",
        "cols",
        "port",
        "pid",
        "profile",
        "host",
        "checks_passed",
        "checks_failed",
        "checks_total",
        "bug_level",
        "exit_code",
        "scenario",
        "passed",
        "snapshot_path",
        "report_path",
    )
    parts: list[str] = []
    for k in keys:
        if k in data and data[k] is not None:
            v = str(data[k]).replace(" ", "_")
            parts.append(f"{k}={v}")
    return " ".join(parts)


def _compact_human(payload: dict[str, object]) -> None:
    prefix = "OK" if payload.get("ok") else "ERR"
    code = str(payload.get("code") or "UNKNOWN")
    message = str(payload.get("message") or "")
    hint = payload.get("hint")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}

    if payload.get("ok"):
        kv = _kv_pairs(data)
        line = f"{prefix} {code}"
        if kv:
            line += f" {kv}"
        elif message:
            line += f" {message}"
    else:
        line = f"{prefix} {code} {message}".strip()

    if hint:
        line += f' hint="{hint}"'

    print(line)


def _verbose_human(payload: dict[str, object]) -> None:
    _compact_human(payload)

    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    if data:
        for k, v in data.items():
            print(f"  {k}={v}")

    debug = payload.get("debug") if isinstance(payload.get("debug"), dict) else {}
    if debug:
        print("  -- debug --")
        for k, v in debug.items():
            print(f"  {k}={v}")


def _render_output(args, payload: dict[str, object]) -> None:
    if args.json or args.json_full:
        print(json.dumps(payload, indent=2 if args.json_full else None, ensure_ascii=False))
        return

    if args.verbose:
        _verbose_human(payload)
    else:
        _compact_human(payload)


def _build_envelope(
    base_payload: dict[str, object],
    *,
    args,
    run_id: str,
    command_label: str,
    runtime_dict: dict[str, object],
    duration_ms: int,
) -> dict[str, object]:
    data = base_payload.get("data") if isinstance(base_payload.get("data"), dict) else {}

    envelope: dict[str, object] = {
        "ok": bool(base_payload.get("ok", False)),
        "code": base_payload.get("code") or "INTERNAL_ERROR",
        "message": base_payload.get("message") or "internal error",
        "hint": base_payload.get("hint"),
        "data": data,
        "context": {
            "run_id": run_id,
        },
    }

    if args.json_full:
        envelope["debug"] = {
            "command": command_label,
            "timings_ms": {"total": duration_ms},
            "resolved_paths": runtime_dict.get("resolved", {}),
            "env_subset": {
                "NVIM_APPNAME": runtime_dict.get("nvim_appname"),
                "XDG_CONFIG_HOME": runtime_dict.get("xdg", {}).get("config_root"),
                "XDG_DATA_HOME": runtime_dict.get("xdg", {}).get("data_root"),
                "XDG_STATE_HOME": runtime_dict.get("xdg", {}).get("state_root"),
                "XDG_CACHE_HOME": runtime_dict.get("xdg", {}).get("cache_root"),
            },
            "runtime": runtime_dict,
        }

    return envelope


def _resolve_command_label(args) -> str:
    if args.command == "snapshot" and getattr(args, "snapshot_command", None):
        return f"snapshot.{args.snapshot_command}"
    if args.command == "scenario" and getattr(args, "scenario_command", None):
        return f"scenario.{args.scenario_command}"
    return str(args.command)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    started = time.monotonic()
    run_id = f"{time.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"

    runtime = resolve_runtime_config(args)

    command = args.command
    command_label = _resolve_command_label(args)
    host = getattr(args, "host", "127.0.0.1")
    port = int(getattr(args, "port", 6670))

    if command == "start":
        base = start_instance(runtime, host=host, port=port)
    elif command == "status":
        base = status_instance(runtime, host=host, port=port)
    elif command == "stop":
        base = stop_instance(runtime, host=host, port=port)
    elif command == "snapshot" and args.snapshot_command == "text":
        current = status_instance(runtime, host=host, port=port)
        if not current.get("ok"):
            base = current
        else:
            base = capture_text_snapshot(host=host, port=port, out_path=args.out)
    elif command == "snapshot" and args.snapshot_command == "image":
        current = status_instance(runtime, host=host, port=port)
        pid = int((current.get("data") or {}).get("pid", -1)) if current.get("ok") else None
        bug_level_raw = getattr(args, "bug_level", None)
        bug_level = int(bug_level_raw) if bug_level_raw is not None else None
        base = capture_image_snapshot(host=host, port=port, out_path=args.out, pid=pid, bug_level=bug_level)
    elif command == "run":
        base = run_interactive(
            runtime,
            host=host,
            port=port,
            bug_level=int(getattr(args, "bug_level", 1)),
            headless=bool(getattr(args, "headless", False)),
            duration_ms=max(0, int(getattr(args, "duration_ms", 0))),
        )
    elif command == "doctor":
        base = run_doctor(runtime, host=host, port=port)
    elif command == "scenario" and args.scenario_command == "run":
        base = run_scenario(
            runtime,
            host=host,
            port=port,
            level=str(args.level),
            report_path=getattr(args, "report", None),
            report_format=str(getattr(args, "report_format", "json")),
        )
    else:
        base = {
            "ok": True,
            "code": "RUNTIME_RESOLVED",
            "message": "runtime isolation resolved",
            "hint": None,
            "data": {"command": command_label},
        }

    if not base.get("ok"):
        base = normalize_error_payload(base)

    duration_ms = int((time.monotonic() - started) * 1000)
    payload = _build_envelope(
        base,
        args=args,
        run_id=run_id,
        command_label=command_label,
        runtime_dict=runtime.to_dict(),
        duration_ms=duration_ms,
    )
    _render_output(args, payload)
    return 0 if payload.get("ok") else 1
