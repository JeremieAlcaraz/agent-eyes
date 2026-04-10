from __future__ import annotations

import json
import subprocess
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


def _find_window_id_for_pid(pid: int) -> int | None:
    try:
        result = subprocess.run(
            [
                "osascript", "-e",
                f'tell application "System Events" to get id of every window of every process whose unix id is {pid}',
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except Exception:
        return None

    if result.returncode != 0 or not result.stdout.strip():
        return None

    try:
        raw = result.stdout.strip()
        if not raw:
            return None
        first = raw.split(",")[0].strip()
        return int(first)
    except (ValueError, IndexError):
        return None


def capture_image_snapshot(host: str, port: int, out_path: str, pid: int | None = None) -> dict[str, object]:
    out = Path(out_path).expanduser()
    if not out.is_absolute():
        out = Path.cwd() / out
    out = out.resolve()

    if not str(out).endswith(".png"):
        out = out.with_suffix(".png")

    if pid is None or pid <= 0:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="no valid pid provided for image capture",
            hint="image capture requires a visible (non-headless) nvim instance with a known pid",
            data={"host": host, "port": port},
        )

    window_id = _find_window_id_for_pid(pid)
    if window_id is None:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="could not find terminal window for nvim process",
            hint="ensure nvim is running in a visible terminal (not headless) and retry",
            data={"pid": pid, "host": host, "port": port},
        )

    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            ["screencapture", "-l", str(window_id), "-o", str(out)],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except FileNotFoundError:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="screencapture not found (macOS only)",
            hint="image capture is only supported on macOS",
            data={"backend": "screencapture"},
        )
    except Exception as exc:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="screencapture failed",
            hint="check permissions (Screen Recording) and retry",
            data={"backend": "screencapture", "error": str(exc)},
        )

    if result.returncode != 0:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="screencapture returned non-zero",
            hint="check Screen Recording permissions in System Settings > Privacy & Security",
            data={"backend": "screencapture", "stderr": result.stderr.strip(), "window_id": window_id},
        )

    if not out.exists() or out.stat().st_size == 0:
        return error_payload(
            code="SNAPSHOT_IMAGE_FAILED",
            message="screencapture produced no output file",
            hint="check permissions and ensure the terminal window is visible",
            data={"path": str(out), "window_id": window_id},
        )

    byte_count = out.stat().st_size
    return {
        "ok": True,
        "code": "SNAPSHOT_SAVED",
        "message": "image snapshot saved",
        "hint": None,
        "data": {
            "path": str(out),
            "bytes": byte_count,
            "backend": "screencapture",
            "target": "window",
            "window_id": window_id,
            "pid": pid,
            "host": host,
            "port": port,
        },
    }
