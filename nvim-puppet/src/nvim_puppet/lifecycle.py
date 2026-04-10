from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from .config import RuntimeConfig
from .errors import error_payload


def _instance_key(host: str, port: int) -> str:
    safe_host = host.replace(".", "_").replace(":", "_")
    return f"{safe_host}_{port}"


def instance_file(runtime: RuntimeConfig, host: str, port: int) -> Path:
    return runtime.instances_dir / f"{_instance_key(host, port)}.json"


def _log_file(runtime: RuntimeConfig, host: str, port: int) -> Path:
    return runtime.logs_dir / f"nvim-{_instance_key(host, port)}.log"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _rpc_reachable(host: str, port: int, timeout: float = 0.2) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _wait_for_rpc(host: str, port: int, timeout_s: float = 5.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if _rpc_reachable(host, port):
            return True
        time.sleep(0.1)
    return False


def _read_instance(path: Path) -> dict[str, object] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _write_instance(path: Path, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _remove_instance(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except TypeError:
        if path.exists():
            path.unlink()


def _ensure_runtime_dirs(runtime: RuntimeConfig) -> None:
    runtime.instances_dir.mkdir(parents=True, exist_ok=True)
    runtime.logs_dir.mkdir(parents=True, exist_ok=True)


def _build_state(runtime: RuntimeConfig, host: str, port: int, pid: int, log_file: Path) -> dict[str, object]:
    return {
        "profile": runtime.profile,
        "nvim_appname": runtime.nvim_appname,
        "host": host,
        "port": port,
        "pid": pid,
        "started_at": _utc_now(),
        "log_file": str(log_file),
    }


def start_instance(runtime: RuntimeConfig, host: str, port: int) -> dict[str, object]:
    _ensure_runtime_dirs(runtime)
    state_file = instance_file(runtime, host, port)
    previous = _read_instance(state_file)

    if previous:
        pid = int(previous.get("pid", -1))
        if pid > 0 and _pid_alive(pid) and _rpc_reachable(host, port):
            return {
                "ok": True,
                "code": "INSTANCE_ALREADY_RUNNING",
                "message": "instance already running",
                "hint": "use status or stop before starting a new one",
                "data": previous,
            }

        if pid > 0 and _pid_alive(pid) and not _rpc_reachable(host, port):
            return error_payload(
                code="NVIM_RPC_CONNECT_FAILED",
                message="process exists but RPC is not reachable",
                hint="run stop, then start again",
                data=previous,
            )

        _remove_instance(state_file)

    if _rpc_reachable(host, port):
        return error_payload(
            code="PORT_IN_USE",
            message="requested rpc port is already in use",
            hint="choose another --port or stop the conflicting process",
            data={"host": host, "port": port},
        )

    cmd = ["nvim", "--headless", "--listen", f"{host}:{port}"]
    log_file = _log_file(runtime, host, port)

    env = os.environ.copy()
    env.update(runtime.to_env())

    try:
        with log_file.open("ab") as out:
            proc = subprocess.Popen(cmd, stdout=out, stderr=out, env=env, cwd=os.getcwd())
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
            message="failed to start nvim",
            hint="retry with --json-full for details",
            data={"error": str(exc), "command": cmd},
        )

    if not _wait_for_rpc(host, port):
        try:
            proc.terminate()
        except Exception:
            pass
        return error_payload(
            code="NVIM_RPC_TIMEOUT",
            message="nvim started but rpc did not become reachable in time",
            hint="check logs and try another port",
            data={"log_file": str(log_file), "host": host, "port": port},
        )

    state = _build_state(runtime, host, port, proc.pid, log_file)
    _write_instance(state_file, state)

    return {
        "ok": True,
        "code": "INSTANCE_STARTED",
        "message": "instance started",
        "hint": None,
        "data": state,
    }


def status_instance(runtime: RuntimeConfig, host: str, port: int) -> dict[str, object]:
    state_file = instance_file(runtime, host, port)
    state = _read_instance(state_file)

    if not state:
        return error_payload(
            code="NVIM_INSTANCE_NOT_FOUND",
            message="no instance metadata found",
            hint="run start first",
            data={"state_file": str(state_file)},
        )

    pid = int(state.get("pid", -1))
    alive = pid > 0 and _pid_alive(pid)
    rpc_ok = _rpc_reachable(host, port)

    if alive and rpc_ok:
        return {
            "ok": True,
            "code": "INSTANCE_RUNNING",
            "message": "instance is running",
            "hint": None,
            "data": {**state, "alive": True, "rpc_reachable": True},
        }

    if alive and not rpc_ok:
        return error_payload(
            code="NVIM_RPC_CONNECT_FAILED",
            message="process is alive but rpc endpoint is unreachable",
            hint="run stop then start to recover",
            data={**state, "alive": True, "rpc_reachable": False},
        )

    _remove_instance(state_file)
    return error_payload(
        code="NVIM_INSTANCE_NOT_FOUND",
        message="stale instance metadata removed",
        hint="run start to create a new instance",
        data={**state, "alive": False, "rpc_reachable": False},
    )


def stop_instance(runtime: RuntimeConfig, host: str, port: int) -> dict[str, object]:
    state_file = instance_file(runtime, host, port)
    state = _read_instance(state_file)

    if not state:
        return {
            "ok": True,
            "code": "INSTANCE_ALREADY_STOPPED",
            "message": "instance already stopped",
            "hint": None,
            "data": {"state_file": str(state_file)},
        }

    pid = int(state.get("pid", -1))
    alive = pid > 0 and _pid_alive(pid)

    forced_kill = False
    if alive:
        try:
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass

        deadline = time.time() + 3.0
        while time.time() < deadline and _pid_alive(pid):
            time.sleep(0.1)

        if _pid_alive(pid):
            forced_kill = True
            try:
                os.kill(pid, signal.SIGKILL)
            except Exception:
                pass

    if pid > 0 and _pid_alive(pid):
        return error_payload(
            code="NVIM_STOP_FAILED",
            message="unable to stop nvim instance",
            hint="stop process manually then retry",
            data={**state, "forced_kill": forced_kill},
        )

    _remove_instance(state_file)

    return {
        "ok": True,
        "code": "INSTANCE_STOPPED",
        "message": "instance stopped",
        "hint": None,
        "data": {**state, "forced_kill": forced_kill},
    }
