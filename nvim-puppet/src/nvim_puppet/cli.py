from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nvim-puppet",
        description="AI-first CLI for isolated Neovim debug workflows (scaffold v1)",
    )

    parser.add_argument("--json", action="store_true", help="Output compact JSON (placeholder)")
    parser.add_argument("--json-full", action="store_true", help="Output full JSON debug context (placeholder)")
    parser.add_argument("--verbose", action="store_true", help="Verbose human logs (placeholder)")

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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    print(f"OK CLI_SCAFFOLD command={args.command}")
    return 0
