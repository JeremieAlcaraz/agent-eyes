from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RuntimeConfig:
    profile: str
    nvim_appname: str
    xdg_config_root: Path
    xdg_data_root: Path
    xdg_state_root: Path
    xdg_cache_root: Path

    @property
    def config_dir(self) -> Path:
        return self.xdg_config_root / self.nvim_appname

    @property
    def data_dir(self) -> Path:
        return self.xdg_data_root / self.nvim_appname

    @property
    def state_dir(self) -> Path:
        return self.xdg_state_root / self.nvim_appname

    @property
    def cache_dir(self) -> Path:
        return self.xdg_cache_root / self.nvim_appname

    @property
    def runtime_dir(self) -> Path:
        return self.state_dir / "runtime"

    @property
    def instances_dir(self) -> Path:
        return self.runtime_dir / "instances"

    @property
    def logs_dir(self) -> Path:
        return self.runtime_dir / "logs"

    def to_env(self) -> dict[str, str]:
        return {
            "NVIM_APPNAME": self.nvim_appname,
            "XDG_CONFIG_HOME": str(self.xdg_config_root),
            "XDG_DATA_HOME": str(self.xdg_data_root),
            "XDG_STATE_HOME": str(self.xdg_state_root),
            "XDG_CACHE_HOME": str(self.xdg_cache_root),
        }

    def to_dict(self) -> dict[str, object]:
        return {
            "profile": self.profile,
            "nvim_appname": self.nvim_appname,
            "xdg": {
                "config_root": str(self.xdg_config_root),
                "data_root": str(self.xdg_data_root),
                "state_root": str(self.xdg_state_root),
                "cache_root": str(self.xdg_cache_root),
            },
            "resolved": {
                "config_dir": str(self.config_dir),
                "data_dir": str(self.data_dir),
                "state_dir": str(self.state_dir),
                "cache_dir": str(self.cache_dir),
                "runtime_dir": str(self.runtime_dir),
                "instances_dir": str(self.instances_dir),
                "logs_dir": str(self.logs_dir),
            },
        }
