from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import sys
from pathlib import Path

from .errors import error_payload

_FALLBACK_IMAGE_HINT = "if text snapshot is insufficient for diagnosis, try: nvim-puppet snapshot image --out <path>.png --port <port>"


def capture_text_snapshot(host: str, port: int, out_path: str) -> dict[str, object]:
    try:
        import pynvim
    except Exception as exc:
        return error_payload(
            code="SNAPSHOT_TEXT_FAILED",
            message="pynvim is not available",
            hint="install dependencies and retry",
            data={"error": str(exc)},
        )

    try:
        nvim = pynvim.attach("tcp", address=host, port=port)
    except Exception as exc:
        return error_payload(
            code="NVIM_RPC_CONNECT_FAILED",
            message="unable to connect to nvim rpc target",
            hint="start instance and verify host/port, or try snapshot image for visual capture",
            data={"host": host, "port": port, "error": str(exc)},
        )

    try:
        content = nvim.exec_lua(
            """
local lines = {}
local max_lines = vim.o.lines
local max_cols = vim.o.columns
for i = 1, max_lines do
  local row = {}
  for j = 1, max_cols do
    row[#row + 1] = vim.fn.screenstring(i, j)
  end
  lines[#lines + 1] = table.concat(row)
end
return {text = table.concat(lines, "\\n"), lines = max_lines, cols = max_cols}
"""
        )
    except Exception as exc:
        return error_payload(
            code="SNAPSHOT_TEXT_FAILED",
            message="failed to collect screen snapshot from nvim",
            hint="retry with a running buffer, or try snapshot image for visual capture",
            data={"error": str(exc)},
        )

    out = Path(out_path).expanduser()
    if not out.is_absolute():
        out = Path.cwd() / out
    out = out.resolve()

    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        payload_text = str(content["text"]).rstrip("\n") + "\n"
        out.write_text(payload_text, encoding="utf-8")
        byte_count = out.stat().st_size
    except Exception as exc:
        return error_payload(
            code="SNAPSHOT_OUTPUT_INVALID",
            message="failed to write snapshot output file",
            hint="check output path and permissions",
            data={"path": str(out), "error": str(exc)},
        )

    return {
        "ok": True,
        "code": "SNAPSHOT_SAVED",
        "message": "text snapshot saved",
        "hint": _FALLBACK_IMAGE_HINT,
        "data": {
            "path": str(out),
            "bytes": byte_count,
            "lines": int(content.get("lines", 0)),
            "cols": int(content.get("cols", 0)),
            "host": host,
            "port": port,
        },
    }


def _rpc_reachable(host: str, port: int, timeout: float = 0.3) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _wait_for_rpc(host: str, port: int, timeout_s: float = 8.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if _rpc_reachable(host, port):
            return True
        time.sleep(0.15)
    return False


def _run_peekaboo(args: list[str]) -> tuple[bool, dict[str, object]]:
    try:
        result = subprocess.run(
            ["peekaboo"] + args + ["--json"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except FileNotFoundError:
        return False, {"error": "peekaboo not found in PATH"}
    except Exception as exc:
        return False, {"error": str(exc)}

    try:
        parsed = json.loads(result.stdout)
    except Exception:
        return False, {"error": f"peekaboo returned non-JSON: {result.stdout[:200]}"}

    if not parsed.get("success"):
        err = parsed.get("error", {})
        return False, {"error": err.get("message", str(err))}

    return True, parsed.get("data", {})


def _image_unique_colors(path: Path) -> int | None:
    try:
        if subprocess.run(["which", "magick"], capture_output=True).returncode != 0:
            return None
        result = subprocess.run(
            ["magick", str(path), "-format", "%k", "info:"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None
        raw = (result.stdout or "").strip()
        return int(raw) if raw else None
    except Exception:
        return None


def _image_luma_mean(path: Path) -> float | None:
    try:
        if subprocess.run(["which", "magick"], capture_output=True).returncode != 0:
            return None
        result = subprocess.run(
            ["magick", str(path), "-colorspace", "gray", "-format", "%[fx:mean]", "info:"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None
        raw = (result.stdout or "").strip()
        return float(raw) if raw else None
    except Exception:
        return None


def _peekaboo_window_list_by_pid(pid: int) -> list[dict[str, object]]:
    ok, data = _run_peekaboo(["window", "list", "--pid", str(pid)])
    if not ok or not isinstance(data, dict):
        return []
    windows = data.get("windows")
    if not isinstance(windows, list):
        return []
    return [w for w in windows if isinstance(w, dict)]


def _peekaboo_window_list(app_name: str) -> list[dict[str, object]]:
    ok, data = _run_peekaboo(["window", "list", "--app", app_name])
    if not ok or not isinstance(data, dict):
        return []
    windows = data.get("windows")
    if not isinstance(windows, list):
        return []
    return [w for w in windows if isinstance(w, dict)]


def _peekaboo_window_ids(app_name: str) -> set[int]:
    ids: set[int] = set()
    for win in _peekaboo_window_list(app_name):
        wid = win.get("window_id")
        try:
            if wid is not None:
                ids.add(int(wid))
        except Exception:
            continue
    return ids


def _window_area(win: dict[str, object]) -> float:
    bounds = win.get("bounds", {})
    try:
        return float(bounds.get("width", 0) * bounds.get("height", 0))
    except Exception:
        return 0.0


def _kill_tree(pid: int) -> None:
    try:
        subprocess.run(["pkill", "-P", str(pid)], capture_output=True, timeout=3)
    except Exception:
        pass
    try:
        os.kill(pid, 9)
    except Exception:
        pass


def _launch_nvim_for_image(
    host: str,
    port: int,
    bug_level: int | None,
) -> tuple[dict[str, object] | None, dict[str, object]]:
    """
    Launch nvim in WezTerm. Returns (session, error) where session contains:
      - terminal_pid, terminal, host, port, window_id (if detected)
    """
    # NOTE: XDG_CONFIG_HOME is deliberately NOT set here. WezTerm has its own
    # config in ~/.config/wezterm/ and must not inherit the nvim-puppet config.
    # Neovim is isolated via NVIM_APPNAME (looks in ~/.config/nvim/kickstart-puppet/).
    lab_env = {
        "NVIM_APPNAME": "kickstart-puppet",
        "XDG_DATA_HOME": str((Path.cwd() / ".state" / "kickstart-puppet" / "data").resolve()),
        "XDG_STATE_HOME": str((Path.cwd() / ".state" / "kickstart-puppet" / "state").resolve()),
        "XDG_CACHE_HOME": str((Path.cwd() / ".state" / "kickstart-puppet" / "cache").resolve()),
    }
    if bug_level is not None:
        lab_env["PUPPET_BUG_LEVEL"] = str(bug_level)

    nvim_args = ["nvim", "--listen", f"{host}:{port}"]
    if bug_level is not None:
        fixture_root = Path.cwd() / "training" / "fixtures"
        fixture_map = {
            1: "level1/broken_runtime.lua",
            2: "level2/completion_overlay.lua",
            3: "level3/statusline_drift.lua",
        }
        fixture = fixture_root / fixture_map.get(bug_level, "")
        if fixture.exists():
            nvim_args.append(str(fixture))

    env_prefix = ["env"] + [f"{k}={v}" for k, v in lab_env.items()]
    nvim_cmd = env_prefix + nvim_args

    forced_term = os.environ.get("NVIM_PUPPET_TERMINAL", "").strip().lower()
    if forced_term == "ghostty":
        forced_term = ""

    term = None
    for cmd in (["wezterm"] if not forced_term else [forced_term, "wezterm"]):
        if subprocess.run(["which", cmd], capture_output=True).returncode == 0:
            term = cmd
            break

    if term is None:
        return None, {"error": f"wezterm not found (tried: {forced_term or 'wezterm'})"}

    term_env = os.environ.copy()
    for key in ["NVIM_APPNAME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"]:
        term_env.pop(key, None)

    try:
        if term == "wezterm":
            proc = subprocess.Popen(
                ["wezterm", "start", "--always-new-process", "--"] + nvim_cmd,
                env=term_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            if sys.platform == "darwin":
                ghostty_args = ["open", "-na", "Ghostty.app", "--args", "-e"] + nvim_cmd
            else:
                ghostty_args = ["ghostty", "-e"] + nvim_cmd
            proc = subprocess.Popen(
                ghostty_args,
                env=term_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except Exception as exc:
        return None, {"error": f"failed to launch terminal: {exc}"}

    if not _wait_for_rpc(host, port):
        try:
            proc.terminate()
        except Exception:
            pass
        return None, {"error": "nvim started but RPC did not become reachable in time"}

    window_id: int | None = None

    if term == "wezterm":
        # Poll for window with --pid (finds windows of the new process).
        for _ in range(60):  # up to 6s
            time.sleep(0.1)
            wins = _peekaboo_window_list_by_pid(proc.pid)
            large_wins = sorted(
                [w for w in wins if bool(w.get("is_on_screen", False))],
                key=_window_area,
                reverse=True,
            )
            if large_wins:
                wid = large_wins[0].get("window_id")
                if wid is not None:
                    window_id = int(wid)
                    break
    else:
        app_name = "Ghostty"
        before_ids = _peekaboo_window_ids(app_name)
        for _ in range(20):
            time.sleep(0.1)
            after_ids = _peekaboo_window_ids(app_name)
            new_ids = after_ids - before_ids
            if new_ids:
                window_id = sorted(new_ids)[-1]
                break

    return {
        "terminal_pid": proc.pid,
        "terminal": term,
        "window_id": window_id,
        "host": host,
        "port": port,
    }, {}


def _try_capture(
    target: str,
    window_id: int | None,
    out: Path,
    *,
    max_retries: int = 3,
) -> tuple[int, str]:
    """
    Attempt screenshot capture with retries.
    Returns (byte_count, target) — byte_count=0 on failure.
    """
    if target == "window" and window_id is not None:
        args = [
            "image", "--mode", "window",
            "--window-id", str(window_id),
            "--path", str(out),
            "--format", "png",
        ]
    else:
        args = [
            "image", "--mode", "screen",
            "--screen-index", "0",
            "--path", str(out),
            "--format", "png",
        ]

    for attempt in range(max_retries):
        ok, _ = _run_peekaboo(args)
        if ok and out.exists():
            size = out.stat().st_size
            if size > 0:
                # Quality check for window captures.
                if target == "window" and size < 12_000:
                    unique_colors = _image_unique_colors(out)
                    luma = _image_luma_mean(out)
                    if unique_colors is not None and unique_colors <= 2 or luma is not None and luma < 0.01:
                        # Blank/black — retry or fall back.
                        if attempt < max_retries - 1:
                            time.sleep(0.1)
                            continue
                        return 0, target
                return size, target
        if attempt < max_retries - 1:
            time.sleep(0.1)

    return 0, target


def capture_image_snapshot(
    host: str,
    port: int,
    out_path: str,
    *,
    pid: int | None = None,
    bug_level: int | None = None,
) -> dict[str, object]:
    out = Path(out_path).expanduser()
    if not out.is_absolute():
        out = Path.cwd() / out
    out = out.resolve()
    if not str(out).endswith(".png"):
        out = out.with_suffix(".png")

    if subprocess.run(["which", "peekaboo"], capture_output=True).returncode != 0:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="peekaboo is not installed",
            hint="install peekaboo: brew install steipete/tap/peekaboo",
            data={"backend": "peekaboo"},
        )

    owns_instance = False
    session = None

    if not _rpc_reachable(host, port):
        if bug_level is None:
            return error_payload(
                code="NVIM_RPC_CONNECT_FAILED",
                message="no nvim instance found on target port and no --bug-level provided",
                hint="start an instance first, or use --bug-level to auto-launch a visible session",
                data={"host": host, "port": port},
            )
        session, err = _launch_nvim_for_image(host, port, bug_level)
        if session is None:
            return error_payload(
                code="SNAPSHOT_IMAGE_FAILED",
                message="failed to launch visible nvim session",
                hint="ensure wezterm is installed and retry",
                data={"host": host, "port": port, **err},
            )
        owns_instance = True

    # Give the terminal a moment to render.
    time.sleep(0.5)

    target = "screen"
    target_window_id: int | None = None
    target_terminal: str | None = None

    if owns_instance and session:
        target_terminal = str(session.get("terminal", "")) or None
        wid = session.get("window_id")
        if wid is not None:
            try:
                target_window_id = int(wid)
                target = "window"
            except Exception:
                target_window_id = None

    # Try window capture first (more targeted), fall back to screen.
    byte_count, final_target = _try_capture(target, target_window_id, out)

    if byte_count == 0 and target == "window":
        # Window capture failed — try screen as fallback.
        byte_count, final_target = _try_capture("screen", None, out)
        target_window_id = None

    if owns_instance and session:
        _kill_tree(session["terminal_pid"])

    if byte_count == 0:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="screenshot capture failed",
            hint="check peekaboo permissions (Screen Recording in System Settings)",
            data={
                "backend": "peekaboo",
                "target": final_target,
                "window_id": target_window_id,
                "terminal": target_terminal,
                "host": host,
                "port": port,
            },
        )

    return {
        "ok": True,
        "code": "SNAPSHOT_SAVED",
        "message": "image snapshot saved",
        "hint": None,
        "data": {
            "path": str(out),
            "bytes": byte_count,
            "backend": "peekaboo",
            "target": final_target,
            "host": host,
            "port": port,
            "owns_instance": owns_instance,
            "terminal": target_terminal,
            "window_id": target_window_id,
        },
    }
