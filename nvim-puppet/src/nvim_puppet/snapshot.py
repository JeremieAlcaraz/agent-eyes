from __future__ import annotations

from pathlib import Path


def capture_text_snapshot(host: str, port: int, out_path: str) -> dict[str, object]:
    try:
        import pynvim
    except Exception as exc:
        return {
            "ok": False,
            "code": "SNAPSHOT_TEXT_FAILED",
            "message": "pynvim is not available",
            "hint": "install dependencies and retry",
            "data": {"error": str(exc)},
        }

    try:
        nvim = pynvim.attach("tcp", address=host, port=port)
    except Exception as exc:
        return {
            "ok": False,
            "code": "NVIM_RPC_CONNECT_FAILED",
            "message": "unable to connect to nvim rpc target",
            "hint": "start instance and verify host/port",
            "data": {"host": host, "port": port, "error": str(exc)},
        }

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
        return {
            "ok": False,
            "code": "SNAPSHOT_TEXT_FAILED",
            "message": "failed to collect screen snapshot from nvim",
            "hint": "retry with a running interactive buffer state",
            "data": {"error": str(exc)},
        }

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
        return {
            "ok": False,
            "code": "SNAPSHOT_OUTPUT_INVALID",
            "message": "failed to write snapshot output file",
            "hint": "check output path and permissions",
            "data": {"path": str(out), "error": str(exc)},
        }

    return {
        "ok": True,
        "code": "SNAPSHOT_SAVED",
        "message": "text snapshot saved",
        "hint": None,
        "data": {
            "path": str(out),
            "bytes": byte_count,
            "lines": int(content.get("lines", 0)),
            "cols": int(content.get("cols", 0)),
            "host": host,
            "port": port,
        },
    }
