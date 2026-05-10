#!/usr/bin/env python3
"""Compliance check: validates nvim-puppet against SPEC-CLI.md, ERRORS.md, OUTPUT-CONTRACT.md."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

PORT = 16870  # dedicated port to avoid conflicts
CHECKS: list[dict] = []
PASS = 0
FAIL = 0


def _run(args: list[str], expect_exit_zero: bool = True) -> tuple[int, str, str | None]:
    result = subprocess.run(
        ["nvim-puppet"] + args,
        capture_output=True,
        text=True,
        timeout=30,
    )
    ok = (result.returncode == 0) == expect_exit_zero
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def _run_json(args: list[str]) -> tuple[dict | None, int]:
    result = subprocess.run(
        ["nvim-puppet", "--json"] + args,
        capture_output=True,
        text=True,
        timeout=30,
    )
    try:
        return json.loads(result.stdout), result.returncode
    except Exception:
        return None, result.returncode


def _run_json_full(args: list[str]) -> tuple[dict | None, int]:
    result = subprocess.run(
        ["nvim-puppet", "--json-full"] + args,
        capture_output=True,
        text=True,
        timeout=30,
    )
    try:
        return json.loads(result.stdout), result.returncode
    except Exception:
        return None, result.returncode


def check(name: str, ok: bool, detail: str = ""):
    global PASS, FAIL
    if ok:
        PASS += 1
        CHECKS.append({"name": name, "status": "PASS", "detail": detail})
    else:
        FAIL += 1
        CHECKS.append({"name": name, "status": "FAIL", "detail": detail})


# ── SPEC 5: Commandes V1 exist ──

def check_commands_exist():
    _, out, _ = _run(["--help"])
    for cmd in ["start", "status", "stop", "run", "doctor", "snapshot", "scenario"]:
        check(f"SPEC 5.x command '{cmd}' in --help", cmd in out, f"'{cmd}' {'found' if cmd in out else 'NOT found'} in help output")


# ── SPEC 4: Runtime isolation ──

def check_runtime_isolation():
    payload, _ = _run_json(["start", "--port", str(PORT)])
    if payload:
        data = payload.get("data", {})
        appname = data.get("nvim_appname", "")
        check("SPEC 4 NVIM_APPNAME isolated", appname == "nvim-puppet", f"got appname={appname}")
        # Also verify in json-full debug.runtime
        payload_full, _ = _run_json_full(["status", "--port", str(PORT)])
        debug = (payload_full or {}).get("debug", {})
        env_subset = debug.get("env_subset", {})
        check("SPEC 4 XDG roots present", bool(env_subset.get("XDG_CONFIG_HOME")), f"env_subset={env_subset}")
        _run(["stop", "--port", str(PORT)])
    else:
        check("SPEC 4 runtime isolation", False, "no JSON payload from start")
        _run(["stop", "--port", str(PORT)])


# ── SPEC 5.1: Lifecycle ──

def check_lifecycle():
    # start
    payload, rc = _run_json(["start", "--port", str(PORT)])
    check("SPEC 5.1 start returns ok=true", payload is not None and payload.get("ok") is True, f"rc={rc}")
    code = (payload or {}).get("code", "")
    check("SPEC 5.1 start code=INSTANCE_STARTED", code == "INSTANCE_STARTED", f"got code={code}")

    # status
    payload, rc = _run_json(["status", "--port", str(PORT)])
    check("SPEC 5.1 status returns ok=true", payload is not None and payload.get("ok") is True, f"rc={rc}")
    code = (payload or {}).get("code", "")
    check("SPEC 5.1 status code=INSTANCE_RUNNING", code == "INSTANCE_RUNNING", f"got code={code}")

    # start idempotent
    payload, rc = _run_json(["start", "--port", str(PORT)])
    check("SPEC 8 start idempotent", payload is not None and payload.get("ok") is True, f"rc={rc}")
    code = (payload or {}).get("code", "")
    check("SPEC 8 start idempotent code=INSTANCE_ALREADY_RUNNING", code == "INSTANCE_ALREADY_RUNNING", f"got code={code}")

    # stop
    payload, rc = _run_json(["stop", "--port", str(PORT)])
    check("SPEC 5.1 stop returns ok=true", payload is not None and payload.get("ok") is True, f"rc={rc}")
    code = (payload or {}).get("code", "")
    check("SPEC 5.1 stop code=INSTANCE_STOPPED", code == "INSTANCE_STOPPED", f"got code={code}")

    # stop idempotent
    payload, rc = _run_json(["stop", "--port", str(PORT)])
    check("SPEC 8 stop idempotent", payload is not None and payload.get("ok") is True, f"rc={rc}")
    code = (payload or {}).get("code", "")
    check("SPEC 8 stop idempotent code=INSTANCE_ALREADY_STOPPED", code == "INSTANCE_ALREADY_STOPPED", f"got code={code}")

    # status after stop → error
    payload, rc = _run_json(["status", "--port", str(PORT)])
    check("SPEC 5.1 status after stop returns ok=false", payload is not None and payload.get("ok") is False, f"rc={rc}")
    check("SPEC 8 status after stop exit code != 0", rc != 0, f"rc={rc}")


# ── OUTPUT-CONTRACT 1: Output modes ──

def check_output_modes():
    _run(["start", "--port", str(PORT)])
    time.sleep(0.5)

    # default (compact human)
    rc, out, _ = _run(["status", "--port", str(PORT)])
    is_ok_line = out.startswith("OK ") and "INSTANCE_RUNNING" in out
    check("OUTPUT 1.1 default compact human OK", is_ok_line, f"got: {out[:120]}")

    # --json
    payload, rc = _run_json(["status", "--port", str(PORT)])
    check("OUTPUT 1.2 --json parseable", payload is not None, f"rc={rc}")
    has_fields = all(k in (payload or {}) for k in ("ok", "code", "message", "hint", "data", "context"))
    check("OUTPUT 1.2 --json has required fields", has_fields, f"keys={list((payload or {}).keys())}")

    # --json-full
    payload_full, rc = _run_json_full(["status", "--port", str(PORT)])
    check("OUTPUT 1.3 --json-full parseable", payload_full is not None, f"rc={rc}")
    has_debug = "debug" in (payload_full or {})
    check("OUTPUT 1.3 --json-full has debug block", has_debug, f"keys={list((payload_full or {}).keys())}")
    if has_debug:
        debug = payload_full["debug"]
        for key in ("timings_ms", "resolved_paths", "env_subset", "runtime"):
            check(f"OUTPUT 1.3 debug has '{key}'", key in debug, f"debug keys={list(debug.keys())}")

    _run(["stop", "--port", str(PORT)])


# ── OUTPUT-CONTRACT 2: Exit codes ──

def check_exit_codes():
    # success → exit 0
    rc, _, _ = _run(["doctor", "--port", str(PORT)])
    check("OUTPUT 2 exit 0 on success", rc == 0, f"rc={rc}")

    # error → exit non-0
    rc, _, _ = _run(["status", "--port", str(PORT)], expect_exit_zero=False)
    check("OUTPUT 2 exit non-0 on error", rc != 0, f"rc={rc}")


# ── OUTPUT-CONTRACT 3: context.run_id ──

def check_run_id():
    payload, _ = _run_json(["doctor", "--port", str(PORT)])
    has_run_id = "run_id" in (payload or {}).get("context", {})
    check("OUTPUT 3 context.run_id present", has_run_id, f"context={payload.get('context') if payload else 'None'}")


# ── ERRORS: Stable error codes ──

def check_error_codes():
    codes_to_test = [
        ("NVIM_INSTANCE_NOT_FOUND", ["status", "--port", str(PORT)]),
    ]

    for expected_code, args in codes_to_test:
        payload, rc = _run_json(args)
        if payload and not payload.get("ok"):
            got = payload.get("code", "")
            check(f"ERRORS code '{expected_code}'", got == expected_code, f"got code={got}")
        else:
            check(f"ERRORS code '{expected_code}'", False, "expected error but got ok=true or no payload")


# ── SPEC 5.3: Snapshot text ──

def check_snapshot_text():
    _run(["start", "--port", str(PORT)])
    time.sleep(0.5)

    snap_path = "/tmp/nvim-puppet-compliance-snap.txt"
    payload, rc = _run_json(["snapshot", "text", "--port", str(PORT), "--out", snap_path])
    check("SPEC 5.3 snapshot text ok", payload is not None and payload.get("ok") is True, f"rc={rc}")

    if payload and payload.get("ok"):
        data = payload.get("data", {})
        check("OUTPUT 4.1 snapshot has path", "path" in data, f"data keys={list(data.keys())}")
        check("OUTPUT 4.1 snapshot has bytes", "bytes" in data and data["bytes"] > 0, f"bytes={data.get('bytes')}")
        check("OUTPUT 4.1 snapshot has lines", "lines" in data and data["lines"] > 0, f"lines={data.get('lines')}")
        check("OUTPUT 4.1 snapshot has cols", "cols" in data and data["cols"] > 0, f"cols={data.get('cols')}")
        check("OUTPUT 4.1 snapshot hint suggests image fallback", "snapshot image" in str(payload.get("hint", "")), f"hint={payload.get('hint')}")

        # verify file is not empty
        content = Path(snap_path).read_text() if Path(snap_path).exists() else ""
        check("OUTPUT 4.1 snapshot file non-empty", len(content) > 0, f"len={len(content)}")

    _run(["stop", "--port", str(PORT)])
    Path(snap_path).unlink(missing_ok=True)


# ── SPEC 5.5: Doctor ──

def check_doctor():
    payload, rc = _run_json(["doctor", "--port", str(PORT)])
    check("SPEC 5.5 doctor ok", payload is not None and payload.get("ok") is True, f"rc={rc}")
    if payload and payload.get("ok"):
        data = payload.get("data", {})
        check("SPEC 5.5 doctor has checks_total", "checks_total" in data, f"data keys={list(data.keys())}")
        check("SPEC 5.5 doctor all checks pass", data.get("checks_failed", 1) == 0, f"checks_failed={data.get('checks_failed')}")


# ── SPEC 10: Security ──

def check_security():
    payload, _ = _run_json(["start", "--port", str(PORT)])
    if payload and payload.get("ok"):
        host = payload.get("data", {}).get("host", "")
        check("SPEC 10 bind localhost only", host == "127.0.0.1", f"host={host}")
    else:
        check("SPEC 10 bind localhost only", False, "could not start instance")
    _run(["stop", "--port", str(PORT)])


# ── Main ──

def main():
    print("nvim-puppet compliance check")
    print("=" * 60)

    # Cleanup any stale instance
    _run(["stop", "--port", str(PORT)])
    time.sleep(0.3)

    check_commands_exist()
    check_runtime_isolation()
    check_lifecycle()
    check_output_modes()
    check_exit_codes()
    check_run_id()
    check_error_codes()
    check_snapshot_text()
    check_doctor()
    check_security()

    # Generate report
    total = PASS + FAIL
    report_lines = [
        "# Compliance Report — nvim-puppet v1",
        "",
        f"**Date:** {time.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"**Result:** {PASS}/{total} checks passed",
        f"**Status:** {'PASS ✅' if FAIL == 0 else 'FAIL ❌'}",
        "",
        "## Checks",
        "",
        "| Status | Check | Detail |",
        "|--------|-------|--------|",
    ]
    for c in CHECKS:
        icon = "✅" if c["status"] == "PASS" else "❌"
        report_lines.append(f"| {icon} {c['status']} | {c['name']} | {c['detail'][:80]} |")

    report_lines.append("")
    report_lines.append("## Coverage")
    report_lines.append("")
    report_lines.append("- SPEC-CLI.md: commands V1, runtime isolation, security, idempotence")
    report_lines.append("- OUTPUT-CONTRACT.md: compact/json/json-full modes, exit codes, run_id, snapshot metadata")
    report_lines.append("- ERRORS.md: stable error codes on failure paths")
    report_lines.append("")

    report_text = "\n".join(report_lines)
    out_path = Path("training/runs/compliance-report.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report_text, encoding="utf-8")

    print(report_text)
    print(f"\nReport saved to {out_path}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
