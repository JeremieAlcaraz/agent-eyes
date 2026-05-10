from __future__ import annotations

ERROR_CODES: set[str] = {
    "NVIM_BINARY_NOT_FOUND",
    "NVIM_START_FAILED",
    "NVIM_RPC_TIMEOUT",
    "NVIM_RPC_CONNECT_FAILED",
    "NVIM_RPC_COMMAND_FAILED",
    "NVIM_INSTANCE_ALREADY_RUNNING",
    "NVIM_INSTANCE_NOT_FOUND",
    "NVIM_STOP_FAILED",
    "SNAPSHOT_TEXT_FAILED",
    "SNAPSHOT_IMAGE_FAILED",
    "SNAPSHOT_OUTPUT_INVALID",
    "SCENARIO_UNKNOWN",
    "SCENARIO_EXEC_FAILED",
    "DOCTOR_CHECK_FAILED",
    "XDG_PROFILE_INIT_FAILED",
    "CONFIG_OVERRIDE_INVALID",
    "PORT_IN_USE",
    "SOCKET_PATH_INVALID",
    "PERMISSION_DENIED",
    "INTERNAL_ERROR",
}


def error_payload(code: str, message: str, hint: str | None = None, data: dict[str, object] | None = None) -> dict[str, object]:
    if code not in ERROR_CODES:
        code = "INTERNAL_ERROR"
        message = "internal error"
        hint = "retry with --json-full and inspect debug output"

    return {
        "ok": False,
        "code": code,
        "message": message,
        "hint": hint,
        "data": data or {},
    }


def normalize_error_payload(payload: dict[str, object]) -> dict[str, object]:
    if payload.get("ok"):
        return payload

    code = str(payload.get("code") or "INTERNAL_ERROR")
    message = str(payload.get("message") or "internal error")
    hint = payload.get("hint")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}

    return error_payload(code=code, message=message, hint=hint if isinstance(hint, str) or hint is None else str(hint), data=data)
