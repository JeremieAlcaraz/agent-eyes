from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .config import RuntimeConfig
from .errors import error_payload


def _fixture_for_level(level: int) -> Path:
    root = Path.cwd() / "training" / "fixtures"
    mapping = {
        1: root / "level1" / "broken_runtime.lua",
        2: root / "level2" / "completion_overlay.lua",
        3: root / "level3" / "statusline_drift.lua",
    }
    return mapping[level]


def _lab_env() -> dict[str, str]:
    cwd = Path.cwd()
    state_root = cwd / ".state" / "kickstart-puppet"
    return {
        "NVIM_APPNAME": "kickstart-puppet",
        "XDG_CONFIG_HOME": str((cwd / "nvim").resolve()),
        "XDG_DATA_HOME": str((state_root / "data").resolve()),
        "XDG_STATE_HOME": str((state_root / "state").resolve()),
        "XDG_CACHE_HOME": str((state_root / "cache").resolve()),
    }


def run_interactive(
    runtime: RuntimeConfig,
    *,
    host: str,
    port: int,
    bug_level: int,
    headless: bool,
    duration_ms: int,
) -> dict[str, object]:
    fixture = _fixture_for_level(bug_level)
    if not fixture.exists():
        return error_payload(
            code="CONFIG_OVERRIDE_INVALID",
            message="fixture file for selected bug level does not exist",
            hint="check training fixtures and retry",
            data={"bug_level": bug_level, "fixture": str(fixture)},
        )

    env = os.environ.copy()
    env.update(runtime.to_env())
    env.update(_lab_env())
    env["PUPPET_BUG_LEVEL"] = str(bug_level)

    cmd = ["nvim"]
    if headless:
        cmd.append("--headless")
    cmd.extend(["--listen", f"{host}:{port}", str(fixture)])

    if duration_ms > 0:
        cmd.append(f"+lua vim.defer_fn(function() vim.cmd('qa!') end, {duration_ms})")

    try:
        result = subprocess.run(cmd, env=env, cwd=os.getcwd())
    except FileNotFoundError:
        return error_payload(
            code="NVIM_BINARY_NOT_FOUND",
            message="nvim binary not found",
            hint="install neovim and ensure it is available in PATH",
            data={"command": cmd},
        )
    except Exception as exc:
        return error_payload(
            code="NVIM_START_FAILED",
            message="failed to launch interactive nvim run",
            hint="retry with --json-full for details",
            data={"command": cmd, "error": str(exc)},
        )

    if result.returncode != 0:
        return error_payload(
            code="NVIM_START_FAILED",
            message="nvim run exited with non-zero status",
            hint="check terminal availability and runtime config",
            data={
                "command": cmd,
                "exit_code": result.returncode,
                "bug_level": bug_level,
                "fixture": str(fixture),
            },
        )

    return {
        "ok": True,
        "code": "RUN_COMPLETED",
        "message": "interactive run completed",
        "hint": None,
        "data": {
            "bug_level": bug_level,
            "fixture": str(fixture),
            "headless": headless,
            "duration_ms": duration_ms,
            "host": host,
            "port": port,
            "profile": "kickstart-puppet",
            "exit_code": result.returncode,
        },
    }
