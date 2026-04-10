from __future__ import annotations

import os
from pathlib import Path

from .config import RuntimeConfig


def _resolve_path(raw: str) -> Path:
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = Path.cwd() / p
    return p.resolve()


def _env_or_default(name: str, fallback: str) -> str:
    return os.environ.get(name) or fallback


def resolve_runtime_config(args) -> RuntimeConfig:
    profile = (getattr(args, "profile", None) or "nvim-puppet").strip()
    if not profile:
        profile = "nvim-puppet"

    nvim_appname = (getattr(args, "nvim_appname", None) or os.environ.get("NVIM_APPNAME") or profile).strip()
    if not nvim_appname:
        nvim_appname = profile

    config_raw = getattr(args, "xdg_config_home", None) or _env_or_default("XDG_CONFIG_HOME", "~/.config")
    data_raw = getattr(args, "xdg_data_home", None) or _env_or_default("XDG_DATA_HOME", "~/.local/share")
    state_raw = getattr(args, "xdg_state_home", None) or _env_or_default("XDG_STATE_HOME", "~/.local/state")
    cache_raw = getattr(args, "xdg_cache_home", None) or _env_or_default("XDG_CACHE_HOME", "~/.cache")

    return RuntimeConfig(
        profile=profile,
        nvim_appname=nvim_appname,
        xdg_config_root=_resolve_path(config_raw),
        xdg_data_root=_resolve_path(data_raw),
        xdg_state_root=_resolve_path(state_raw),
        xdg_cache_root=_resolve_path(cache_raw),
    )
