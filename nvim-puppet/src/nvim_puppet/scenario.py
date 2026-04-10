from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .config import RuntimeConfig
from .errors import error_payload
from .lifecycle import start_instance, status_instance, stop_instance
from .snapshot import capture_text_snapshot


def _fixture_for_level(level: str) -> Path:
    root = Path.cwd() / "training" / "fixtures"
    mapping = {
        "level1": root / "level1" / "broken_runtime.lua",
        "level2": root / "level2" / "completion_overlay.lua",
        "level3": root / "level3" / "statusline_drift.lua",
    }
    return mapping[level]


def _default_snapshot_path(level: str) -> Path:
    return (Path.cwd() / "training" / "runs" / f"scenario-{level}.txt").resolve()


def _level1_assert(nvim, fixture: Path) -> tuple[bool, dict[str, object]]:
    nvim.exec_lua("vim.o.swapfile = false")
    nvim.command(f"silent! edit! {fixture}")
    time.sleep(0.2)
    messages = str(nvim.funcs.execute("messages"))
    ok = "missing_runtime_module" in messages
    return ok, {
        "assertion": "messages contain missing_runtime_module",
        "ok": ok,
        "excerpt": messages[-800:],
    }


def _level2_assert(nvim, fixture: Path) -> tuple[bool, dict[str, object]]:
    nvim.exec_lua("vim.o.swapfile = false")
    nvim.command(f"silent! edit! {fixture}")
    nvim.command("startinsert")
    time.sleep(0.2)
    has_overlay = bool(
        nvim.exec_lua(
            """
for _, win in ipairs(vim.api.nvim_list_wins()) do
  local cfg = vim.api.nvim_win_get_config(win)
  if cfg.relative and cfg.relative ~= "" then
    local buf = vim.api.nvim_win_get_buf(win)
    local first = (vim.api.nvim_buf_get_lines(buf, 0, 1, false)[1] or "")
    if first:find("BUG: Overlay should NOT cover completion menu", 1, true) then
      return true
    end
  end
end
return false
"""
        )
    )
    has_command = bool(nvim.exec_lua("return vim.fn.exists(':PuppetOverlayClose') == 2"))
    nvim.command("stopinsert")
    ok = has_overlay or has_command
    return ok, {
        "assertion": "overlay bug hooks are active",
        "ok": ok,
        "has_overlay_window": has_overlay,
        "has_overlay_command": has_command,
    }


def _level3_assert(nvim, fixture: Path) -> tuple[bool, dict[str, object]]:
    nvim.exec_lua("vim.o.swapfile = false")
    nvim.command(f"silent! edit! {fixture}")
    nvim.command("startinsert")
    nvim.input("typing")
    time.sleep(1.2)
    statusline = str(nvim.exec_lua("return vim.o.statusline"))
    has_fix_command = bool(nvim.exec_lua("return vim.fn.exists(':PuppetStatusFix') == 2"))
    nvim.command("stopinsert")
    has_drift_marker = ("[DRIFT BUG]" in statusline) or ("[drift]" in statusline)
    ok = has_drift_marker or has_fix_command
    return ok, {
        "assertion": "statusline drift hooks are active",
        "ok": ok,
        "statusline": statusline,
        "has_drift_marker": has_drift_marker,
        "has_fix_command": has_fix_command,
    }


def _write_report(path: Path, fmt: str, payload: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "text":
        lines = [
            f"scenario={payload.get('scenario')}",
            f"ok={payload.get('ok')}",
            f"snapshot_path={payload.get('snapshot_path')}",
            f"assert_ok={payload.get('assertion', {}).get('ok')}",
            f"assertion={payload.get('assertion', {}).get('assertion')}",
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return

    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _lab_runtime() -> RuntimeConfig:
    cwd = Path.cwd().resolve()
    return RuntimeConfig(
        profile="kickstart-puppet",
        nvim_appname="kickstart-puppet",
        xdg_config_root=(cwd / "nvim").resolve(),
        xdg_data_root=(cwd / ".state" / "kickstart-puppet" / "data").resolve(),
        xdg_state_root=(cwd / ".state" / "kickstart-puppet" / "state").resolve(),
        xdg_cache_root=(cwd / ".state" / "kickstart-puppet" / "cache").resolve(),
    )


def run_scenario(
    runtime: RuntimeConfig,
    *,
    host: str,
    port: int,
    level: str,
    report_path: str | None,
    report_format: str,
) -> dict[str, object]:
    if level not in {"level1", "level2", "level3"}:
        return error_payload(
            code="SCENARIO_UNKNOWN",
            message="unknown scenario level",
            hint="use level1, level2, or level3",
            data={"level": level},
        )

    fixture = _fixture_for_level(level)
    lab_runtime = _lab_runtime()
    if not fixture.exists():
        return error_payload(
            code="SCENARIO_EXEC_FAILED",
            message="scenario fixture not found",
            hint="check training fixtures",
            data={"level": level, "fixture": str(fixture)},
        )

    previous_bug_level = os.environ.get("PUPPET_BUG_LEVEL")
    os.environ["PUPPET_BUG_LEVEL"] = level.replace("level", "")
    start = start_instance(lab_runtime, host=host, port=port)
    if not start.get("ok"):
        return start

    started_here = start.get("code") == "INSTANCE_STARTED"

    try:
        status = status_instance(lab_runtime, host=host, port=port)
        if not status.get("ok"):
            return status

        try:
            import pynvim

            nvim = pynvim.attach("tcp", address=host, port=port)
        except Exception as exc:
            return error_payload(
                code="SCENARIO_EXEC_FAILED",
                message="unable to attach to scenario rpc target",
                hint="verify nvim instance and rpc reachability",
                data={"host": host, "port": port, "error": str(exc)},
            )

        if level == "level1":
            passed, assertion = _level1_assert(nvim, fixture)
        elif level == "level2":
            passed, assertion = _level2_assert(nvim, fixture)
        else:
            passed, assertion = _level3_assert(nvim, fixture)

        snapshot_out = _default_snapshot_path(level)
        snap = capture_text_snapshot(host=host, port=port, out_path=str(snapshot_out))
        if not snap.get("ok"):
            return error_payload(
                code="SCENARIO_EXEC_FAILED",
                message="scenario ran but snapshot capture failed",
                hint="retry and inspect rpc/snapshot state",
                data={"scenario": level, "snapshot_error": snap},
            )

        result_data = {
            "scenario": level,
            "passed": passed,
            "assertion": assertion,
            "snapshot_path": snap["data"]["path"],
            "snapshot_bytes": snap["data"]["bytes"],
            "host": host,
            "port": port,
            "profile": lab_runtime.profile,
        }

        if report_path:
            report = Path(report_path).expanduser()
            if not report.is_absolute():
                report = (Path.cwd() / report).resolve()
            _write_report(report, report_format, result_data)
            result_data["report_path"] = str(report)
            result_data["report_format"] = report_format

        if not passed:
            return error_payload(
                code="SCENARIO_EXEC_FAILED",
                message="scenario assertion failed",
                hint="inspect snapshot/report and reproduce manually with run --bug-level",
                data=result_data,
            )

        return {
            "ok": True,
            "code": "SCENARIO_PASSED",
            "message": "scenario passed",
            "hint": None,
            "data": result_data,
        }
    finally:
        if started_here:
            stop_instance(lab_runtime, host=host, port=port)
        if previous_bug_level is None:
            os.environ.pop("PUPPET_BUG_LEVEL", None)
        else:
            os.environ["PUPPET_BUG_LEVEL"] = previous_bug_level
