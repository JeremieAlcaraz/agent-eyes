from __future__ import annotations

import shutil
import socket
from pathlib import Path

from .config import RuntimeConfig
from .errors import error_payload


def _check_nvim_binary() -> dict[str, object]:
    nvim_path = shutil.which("nvim")
    ok = nvim_path is not None
    return {
        "name": "nvim_binary",
        "ok": ok,
        "code": None if ok else "NVIM_BINARY_NOT_FOUND",
        "message": "nvim binary found" if ok else "nvim binary not found in PATH",
        "hint": None if ok else "install neovim and ensure it is available in PATH",
        "data": {"path": nvim_path},
    }


def _check_pynvim_import() -> dict[str, object]:
    try:
        import pynvim  # noqa: F401

        return {
            "name": "pynvim_import",
            "ok": True,
            "code": None,
            "message": "pynvim import ok",
            "hint": None,
            "data": {},
        }
    except Exception as exc:
        return {
            "name": "pynvim_import",
            "ok": False,
            "code": "DOCTOR_CHECK_FAILED",
            "message": "pynvim import failed",
            "hint": "install dependencies and retry",
            "data": {"error": str(exc)},
        }


def _ensure_dir(path: Path) -> tuple[bool, str | None]:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".doctor-write-check"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True, None
    except Exception as exc:
        return False, str(exc)


def _check_runtime_paths(runtime: RuntimeConfig) -> dict[str, object]:
    targets = {
        "config_dir": runtime.config_dir,
        "data_dir": runtime.data_dir,
        "state_dir": runtime.state_dir,
        "cache_dir": runtime.cache_dir,
        "runtime_dir": runtime.runtime_dir,
        "instances_dir": runtime.instances_dir,
        "logs_dir": runtime.logs_dir,
    }

    failures: dict[str, str] = {}
    for name, path in targets.items():
        ok, err = _ensure_dir(path)
        if not ok and err:
            failures[name] = err

    ok = not failures
    return {
        "name": "runtime_paths",
        "ok": ok,
        "code": None if ok else "XDG_PROFILE_INIT_FAILED",
        "message": "runtime paths writable" if ok else "runtime paths are not writable",
        "hint": None if ok else "check XDG path permissions and retry",
        "data": {
            "paths": {k: str(v) for k, v in targets.items()},
            "failures": failures,
        },
    }


def _check_port_available(host: str, port: int) -> dict[str, object]:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind((host, port))
        return {
            "name": "rpc_port_available",
            "ok": True,
            "code": None,
            "message": "rpc port is available",
            "hint": None,
            "data": {"host": host, "port": port},
        }
    except OSError as exc:
        return {
            "name": "rpc_port_available",
            "ok": False,
            "code": "PORT_IN_USE",
            "message": "rpc port is already in use",
            "hint": "choose another --port or stop the conflicting process",
            "data": {"host": host, "port": port, "error": str(exc)},
        }
    finally:
        sock.close()


def run_doctor(runtime: RuntimeConfig, host: str, port: int) -> dict[str, object]:
    checks = [
        _check_nvim_binary(),
        _check_pynvim_import(),
        _check_runtime_paths(runtime),
        _check_port_available(host, port),
    ]

    failed = [c for c in checks if not c["ok"]]
    summary = {
        "checks_total": len(checks),
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "host": host,
        "port": port,
        "profile": runtime.profile,
        "checks": checks,
    }

    if failed:
        first = failed[0]
        return error_payload(
            code="DOCTOR_CHECK_FAILED",
            message="one or more doctor checks failed",
            hint=str(first.get("hint") or "inspect failed checks"),
            data=summary,
        )

    return {
        "ok": True,
        "code": "DOCTOR_READY",
        "message": "all doctor checks passed",
        "hint": None,
        "data": summary,
    }
