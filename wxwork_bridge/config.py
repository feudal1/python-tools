from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_STATE_FILE = Path(r"E:\my_data\wxwork_bridge_state.json")
DEFAULT_SCREENSHOT_DIR = Path(r"E:\my_data\qqbot_screenshots")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    corpid: str
    secret: str
    open_kfid: str
    external_userid: str
    buddy_url: str
    buddy_timeout: float
    poll_interval: float
    screenshot_dir: Path
    screenshot_max_width: int
    screenshot_jpeg_quality: int
    state_file: Path
    chunk_size: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            corpid=_env("WXWORK_CORPID"),
            secret=_env("WXWORK_SECRET"),
            open_kfid=_env("WXWORK_KFID"),
            external_userid=_env("WXWORK_EXTERNAL_USERID"),
            buddy_url=_env("WXWORK_BUDDY_URL", "http://127.0.0.1:8797/api/chat"),
            buddy_timeout=max(10.0, _env_float("WXWORK_BUDDY_TIMEOUT", 120.0)),
            poll_interval=max(3.0, _env_float("WXWORK_POLL_INTERVAL", 8.0)),
            screenshot_dir=Path(_env("WXWORK_SCREENSHOT_DIR", str(DEFAULT_SCREENSHOT_DIR))),
            screenshot_max_width=max(640, _env_int("WXWORK_SCREENSHOT_MAX_WIDTH", 1600)),
            screenshot_jpeg_quality=min(95, max(50, _env_int("WXWORK_SCREENSHOT_JPEG_QUALITY", 82))),
            state_file=Path(_env("WXWORK_STATE_FILE", str(DEFAULT_STATE_FILE))),
            chunk_size=min(1800, max(200, _env_int("WXWORK_CHUNK_SIZE", 1000))),
        )


def load_local_env() -> None:
    """复用 qqbot_bridge 的 .env 加载（python-tools/.env）。"""
    from qqbot_bridge.config import load_local_env as _load

    _load()
