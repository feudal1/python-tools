from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
MY_PYTHON_ROOT = REPO_ROOT / "my_python"
DEFAULT_SCREENSHOT_DIR = Path(r"E:\my_data\qqbot_screenshots")
DEFAULT_GROUP_STATE = Path(r"E:\my_data\qqbot_group\state.json")
DEFAULT_HEALTH_FILE = Path(r"E:\my_data\qqbot_group\health.json")
DEFAULT_GROUP_IMAGE_DIR = Path(r"E:\my_data\ai_memory\images\qqgroup")
DEFAULT_PRIVATE_IMAGE_DIR = Path(r"E:\my_data\ai_memory\images\qqprivate")
DEFAULT_ZCODE_CLI = Path(r"D:\zcode\resources\glm\zcode.cjs")
DEFAULT_CURSOR_CLI = Path(os.environ.get("LOCALAPPDATA", "")) / "cursor-agent" / "agent.cmd"


def _chat_lite_history_url(plain_url: str) -> str:
    """由 chat-proxy 的 /api/chat 地址推导「陪玩聊天」共享历史写入地址。"""
    base = str(plain_url or "").strip().rstrip("/")
    if base.endswith("/api/chat"):
        base = base[: -len("/api/chat")]
    elif "/api/" in base:
        base = base.split("/api/", 1)[0]
    return (base or "http://127.0.0.1:8787").rstrip("/") + "/api/chat-lite/history"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name)
    if not raw:
        return default
    return raw.lower() in {"1", "true", "yes", "on", "y"}


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    qq_appid: str
    qq_secret: str
    qq_allowed_openid: str
    screenshot_dir: Path
    screenshot_max_width: int
    screenshot_jpeg_quality: int
    harnesses: tuple[str, ...]
    glm_cli: Path
    glm_cwd: Path
    glm_mode: str
    cursor_cli: str
    cursor_cwd: Path
    cursor_mode: str
    codex_cli: str
    codex_cwd: Path
    codex_sandbox: str
    codex_timeout: float
    glm_timeout: float
    cursor_timeout: float
    qq_reply_timeout: float
    qq_chunk_size: int
    allow_edit: bool
    buddy_url: str
    buddy_timeout: float
    cloud_url: str
    cloud_key: str
    cloud_ftp_host: str
    cloud_ftp_user: str
    cloud_ftp_pass: str
    cloud_ftp_path: str
    qq_group_id: str
    qq_group_owner_openids: tuple[str, ...]
    qq_group_context: int
    qq_group_max_age: float
    qq_group_images: bool
    qq_group_state: Path
    qq_health_file: Path
    qq_group_image_dir: Path
    qq_private_images: bool
    qq_private_image_dir: Path
    qq_group_profiles: bool
    qq_batch_quiet: float
    qq_batch_max_wait: float
    qq_batch_direct_now: bool
    qq_push_port: int
    qq_plain_url: str
    qq_plain_provider: str
    qq_plain_config: str
    chat_lite_history_url: str
    qq_group_voice: bool = True
    qq_group_voice_text: bool = True
    qq_tts_url: str = ""
    qq_tts_preset: str = ""
    qq_tts_timeout: float = 60.0
    qq_voice_dir: Path = Path(r"E:\my_data\qqbot_group\voice")

    @classmethod
    def from_env(cls) -> "Settings":
        harnesses = tuple(
            x.strip().lower()
            for x in _env("QQBOT_HARNESSES", "buddy").split(",")
            if x.strip()
        )
        glm_mode = _env("QQBOT_GLM_MODE", "plan").lower()
        if glm_mode not in {"plan", "build", "edit", "yolo"}:
            glm_mode = "plan"
        cursor_mode = _env("QQBOT_CURSOR_MODE", "plan").lower()
        if cursor_mode not in {"plan", "ask"}:
            cursor_mode = "plan"
        codex_sandbox = _env("QQBOT_CODEX_SANDBOX", "read-only").lower()
        if codex_sandbox not in {"read-only", "workspace-write", "danger-full-access"}:
            codex_sandbox = "read-only"

        return cls(
            qq_appid=_env("QQBOT_APPID", _env("QQ_APPID")),
            qq_secret=_env("QQBOT_SECRET", _env("QQ_SECRET")),
            qq_allowed_openid=_env("QQBOT_ALLOWED_OPENID"),
            screenshot_dir=Path(_env("QQBOT_SCREENSHOT_DIR", str(DEFAULT_SCREENSHOT_DIR))),
            screenshot_max_width=max(640, _env_int("QQBOT_SCREENSHOT_MAX_WIDTH", 1600)),
            screenshot_jpeg_quality=min(95, max(50, _env_int("QQBOT_SCREENSHOT_JPEG_QUALITY", 82))),
            harnesses=harnesses,
            glm_cli=Path(_env("QQBOT_GLM_CLI", str(DEFAULT_ZCODE_CLI))),
            glm_cwd=Path(_env("QQBOT_GLM_CWD", str(REPO_ROOT))),
            glm_mode=glm_mode,
            cursor_cli=_env(
                "QQBOT_CURSOR_CLI",
                str(DEFAULT_CURSOR_CLI) if DEFAULT_CURSOR_CLI.is_file() else "agent",
            ),
            cursor_cwd=Path(_env("QQBOT_CURSOR_CWD", str(REPO_ROOT))),
            cursor_mode=cursor_mode,
            codex_cli=_env("QQBOT_CODEX_CLI", "codex"),
            codex_cwd=Path(_env("QQBOT_CODEX_CWD", str(REPO_ROOT))),
            codex_sandbox=codex_sandbox,
            codex_timeout=max(10.0, _env_float("QQBOT_CODEX_TIMEOUT", 180.0)),
            glm_timeout=max(10.0, _env_float("QQBOT_GLM_TIMEOUT", 240.0)),
            cursor_timeout=max(10.0, _env_float("QQBOT_CURSOR_TIMEOUT", 240.0)),
            qq_reply_timeout=max(30.0, _env_float("QQBOT_REPLY_TIMEOUT", 300.0)),
            qq_chunk_size=min(1800, max(200, _env_int("QQBOT_CHUNK_SIZE", 1500))),
            allow_edit=_env_bool("QQBOT_ALLOW_EDIT", False),
            buddy_url=_env("QQBOT_BUDDY_URL", "http://127.0.0.1:8797/api/chat"),
            buddy_timeout=max(10.0, _env_float("QQBOT_BUDDY_TIMEOUT", 120.0)),
            cloud_url=_env("QQBOT_CLOUD_URL", ""),
            cloud_key=_env("QQBOT_CLOUD_KEY", ""),
            cloud_ftp_host=_env("QQBOT_CLOUD_FTP_HOST", "ftpupload.net"),
            cloud_ftp_user=_env("QQBOT_CLOUD_FTP_USER", ""),
            cloud_ftp_pass=_env("QQBOT_CLOUD_FTP_PASS", ""),
            cloud_ftp_path=_env(
                "QQBOT_CLOUD_FTP_PATH", "/feudal.ifree.page/htdocs/qqbot/messages.json"
            ),
            qq_group_id=_env("QQBOT_GROUP_ID"),
            qq_group_owner_openids=tuple(
                x.strip() for x in _env("QQBOT_GROUP_OWNER_OPENIDS").split(",") if x.strip()
            ),
            qq_group_context=max(0, min(30, _env_int("QQBOT_GROUP_CONTEXT", 6))),
            qq_group_max_age=max(60.0, _env_float("QQBOT_GROUP_MAX_AGE", 600.0)),
            qq_group_images=_env_bool("QQBOT_GROUP_IMAGES", True),
            qq_group_state=Path(_env("QQBOT_GROUP_STATE", str(DEFAULT_GROUP_STATE))),
            qq_health_file=Path(_env("QQBOT_HEALTH_FILE", str(DEFAULT_HEALTH_FILE))),
            qq_group_image_dir=Path(
                _env("QQBOT_GROUP_IMAGE_DIR", str(DEFAULT_GROUP_IMAGE_DIR))
            ),
            qq_private_images=_env_bool("QQBOT_PRIVATE_IMAGES", True),
            qq_private_image_dir=Path(
                _env("QQBOT_PRIVATE_IMAGE_DIR", str(DEFAULT_PRIVATE_IMAGE_DIR))
            ),
            # 群成员人物画像：从群聊自动归纳，一天最多更新一次（有发言才更新）
            qq_group_profiles=_env_bool("QQBOT_GROUP_PROFILES", True),
            # 只用于群消息；单聊始终即时处理（2026-12-15 用户要求）
            # 2026-12-23 用户最终改回：普通群消息安静窗口默认 300 秒（5 分钟）
            qq_batch_quiet=max(0.0, _env_float("QQBOT_BATCH_QUIET", 300.0)),
            qq_batch_max_wait=max(0.0, _env_float("QQBOT_BATCH_MAX_WAIT", 0.0)),
            # 群主自己/@机器人/@群主这类点名消息不等安静窗口，下一轮检查就合并回
            qq_batch_direct_now=_env_bool("QQBOT_BATCH_DIRECT_NOW", True),
            # 异步任务结果回传口（只绑 127.0.0.1；game-buddy 的 qq_push_url 要一致）
            qq_push_port=max(1024, min(65535, _env_int("QQBOT_PUSH_PORT", 8795))),
            qq_plain_url=_env("QQBOT_PLAIN_URL", "http://127.0.0.1:8787/api/chat"),
            qq_plain_provider=_env("QQBOT_PLAIN_PROVIDER"),
            qq_plain_config=_env(
                "QQBOT_PLAIN_CONFIG", str(REPO_ROOT / "game-buddy" / "app" / "config.json")
            ),
            chat_lite_history_url=_env(
                "QQBOT_CHAT_LITE_HISTORY_URL",
                _chat_lite_history_url(_env("QQBOT_PLAIN_URL", "http://127.0.0.1:8787/api/chat")),
            ),
            # 群回复语音消息（2026-12-24）：日语台词合成 SILK，以 QQ 群语音发出；
            # 桌面 TTS 开关只管电脑/手机朗读，不影响群语音。
            qq_group_voice=_env_bool("QQBOT_GROUP_VOICE", True),
            qq_group_voice_text=_env_bool("QQBOT_GROUP_VOICE_TEXT", True),
            qq_tts_url=_env("QQBOT_TTS_URL"),
            qq_tts_preset=_env("QQBOT_TTS_PRESET"),
            qq_tts_timeout=max(10.0, _env_float("QQBOT_TTS_TIMEOUT", 60.0)),
            qq_voice_dir=Path(
                _env("QQBOT_VOICE_DIR", r"E:\my_data\qqbot_group\voice")
            ),
        )


def load_local_env() -> None:
    """Load local env files without overwriting a process-level secret."""
    python_tools = Path(__file__).resolve().parents[1]
    candidates = [
        python_tools / ".env",
        python_tools / "game_buddy" / ".env",
        MY_PYTHON_ROOT / ".env",
        MY_PYTHON_ROOT / "game_buddy" / ".env",
    ]
    for env_file in candidates:
        if not env_file.is_file():
            continue
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and value and not os.environ.get(key):
                os.environ[key] = value
