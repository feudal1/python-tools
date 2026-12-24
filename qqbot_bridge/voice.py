"""QQ 群语音消息：把陪玩 AI 的日语台词合成 WAV 再转成 QQ 语音用的 SILK。

流程（2026-12-24 用户要求「下次你在群里发语音就行」）：
  日语行 → gsv-tts-lite（陪玩 TTS 同款 8791 服务，默认 mari 音色）
        → 多段 WAV 按顺序拼接（中间留短暂停顿）
        → pilk 编码成腾讯 SILK（文件头 ``\\x02#!SILK_V3``）
        → qqbot_bridge 上传群富媒体 file_type=3，再以 msg_type=7 被动回复。

这里只负责本地合成 + 落盘，不依赖 botpy；发送在 ``bot.py`` / ``group.py``。
桌面「陪玩 AI 语音朗读(TTS)」总开关只管电脑/手机播放，不拦群语音（群语音只在
QQ 群里作为回复消息发出）。可用环境变量覆盖：
  QQBOT_GROUP_VOICE=0        关闭群语音（退回纯文字）
  QQBOT_TTS_URL=...          gsv-tts-lite 地址（默认读 game-buddy config 的 tts.gsv_url）
  QQBOT_TTS_PRESET=...       音色预设（默认读 tts.gsv_preset，再退回 mari）
  QQBOT_VOICE_DIR=...        生成的 .silk 落盘目录
"""
from __future__ import annotations

import io
import json
import logging
import os
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

from .config import Settings

LOG = logging.getLogger("qqbot_bridge")

DEFAULT_TTS_URL = "http://127.0.0.1:8791"
DEFAULT_TTS_PRESET = "mari"
DEFAULT_VOICE_DIR = Path(r"E:\my_data\qqbot_group\voice")
DEFAULT_TTS_TIMEOUT = 60.0
MAX_LINES = 8
SILK_RATE = 24000
SILENCE_SEC = 0.35
KEEP_SILK = 120
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _tts_settings(settings: Settings) -> tuple[str, str, float]:
    """返回 (gsv_url, preset, timeout)。环境变量优先，其次 game-buddy config。"""
    url = str(getattr(settings, "qq_tts_url", "") or "").strip()
    preset = str(getattr(settings, "qq_tts_preset", "") or "").strip()
    timeout = float(getattr(settings, "qq_tts_timeout", 0) or DEFAULT_TTS_TIMEOUT)
    if not url or not preset:
        cfg_path = Path(str(getattr(settings, "qq_plain_config", "") or ""))
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            tts = data.get("tts") if isinstance(data, dict) else {}
            if isinstance(tts, dict):
                url = url or str(tts.get("gsv_url") or "").strip()
                preset = preset or str(tts.get("gsv_preset") or "").strip()
        except (OSError, ValueError):
            pass
    return (url or DEFAULT_TTS_URL).rstrip("/"), (preset or DEFAULT_TTS_PRESET), timeout


def _error_body(exc: urllib.error.HTTPError) -> str:
    try:
        raw = exc.read()
        obj = json.loads(raw.decode("utf-8", errors="replace"))
        return str(obj.get("error") or raw[:200])
    except Exception:  # noqa: BLE001
        return ""


def _gsv_infer(text: str, base: str, preset: str, timeout: float) -> bytes:
    body = json.dumps({"text": text, "preset": preset}, ensure_ascii=False).encode("utf-8")
    for attempt in range(3):
        req = urllib.request.Request(
            base + "/infer", data=body, method="POST",
            headers={"Content-Type": "application/json"})
        try:
            with _OPENER.open(req, timeout=timeout) as resp:
                raw = resp.read()
                ctype = resp.headers.get("Content-Type", "")
            if raw and (raw[:4] == b"RIFF" or "wav" in ctype.lower()):
                return raw
            raise RuntimeError(f"gsv-tts-lite 返回的不是 WAV（Content-Type={ctype}）")
        except urllib.error.HTTPError as exc:
            if exc.code == 503 and attempt < 2:
                time.sleep(2.0)
                continue
            raise RuntimeError(
                f"gsv-tts-lite /infer HTTP {exc.code}: {_error_body(exc)[:160]}") from exc
        except urllib.error.URLError as exc:
            if attempt < 2:
                time.sleep(2.0)
                continue
            raise RuntimeError(f"gsv-tts-lite 不可达：{exc.reason}") from exc
    raise RuntimeError("gsv-tts-lite /infer 重试仍失败")


def _merge_wavs(parts: list[bytes]) -> tuple[bytes, int]:
    """把多段同格式 WAV 拼成一段，段间插短静音；返回 (PCM 数据, 采样率)。"""
    if not parts:
        raise RuntimeError("没有可拼接的 WAV")
    params = None
    frames = bytearray()
    for raw in parts:
        with wave.open(io.BytesIO(raw), "rb") as wf:
            p = wf.getparams()
            key = (p.nchannels, p.sampwidth, p.framerate)
            if params is None:
                params = key
            elif key != params:
                raise RuntimeError(f"WAV 格式不一致：{key} != {params}")
            if frames:
                gap = int(p.framerate * SILENCE_SEC)
                frames.extend(b"\x00" * (gap * p.nchannels * p.sampwidth))
            frames.extend(wf.readframes(wf.getnframes()))
    if params is None:
        raise RuntimeError("没有可拼接的 WAV")
    return bytes(frames), int(params[2])


def _encode_silk(pcm: bytes, rate: int, out_path: Path) -> Path:
    try:
        from pilk import SilkEncoder
    except ImportError as exc:  # pragma: no cover - 依赖缺失时退回文字
        raise RuntimeError("缺少 pilk（pip install pilk）无法编码 QQ 语音") from exc
    fd, pcm_path = tempfile.mkstemp(prefix="gb_qqvoice_", suffix=".pcm")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(pcm)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        enc = SilkEncoder(
            pcm_rate=rate, silk_rate=SILK_RATE, max_rate=SILK_RATE,
            complexity=2, packet_size=20)
        enc.encode(pcm_path, str(out_path), tencent=True)
    finally:
        try:
            os.unlink(pcm_path)
        except OSError:
            pass
    if not out_path.is_file() or out_path.stat().st_size < 16:
        raise RuntimeError("SILK 编码结果为空")
    with out_path.open("rb") as fh:
        head = fh.read(10)
    if b"#!SILK" not in head:
        raise RuntimeError(f"SILK 文件头不对：{head!r}")
    return out_path


def _prune(directory: Path) -> None:
    try:
        files = sorted(directory.glob("*.silk"), key=lambda p: p.stat().st_mtime)
        for old in files[:-KEEP_SILK]:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def synthesize_voice(lines: list[str], settings: Settings, *,
                     synth=None, out_dir: Path | None = None) -> str:
    """把日语台词合成 QQ 群语音 SILK 文件，返回绝对路径；失败抛 RuntimeError/ValueError。"""
    cleaned = [str(x or "").strip() for x in (lines or [])]
    cleaned = [x for x in cleaned if x][:MAX_LINES]
    if not cleaned:
        raise ValueError("没有日语台词")
    base, preset, timeout = _tts_settings(settings)
    infer = synth or (lambda text: _gsv_infer(text, base, preset, timeout))
    wavs: list[bytes] = []
    for line in cleaned:
        wav = infer(line)
        if not wav:
            raise RuntimeError(f"语音合成返回空：{line[:24]}")
        wavs.append(wav)
    pcm, rate = _merge_wavs(wavs)
    directory = Path(out_dir or getattr(settings, "qq_voice_dir", "") or DEFAULT_VOICE_DIR)
    directory.mkdir(parents=True, exist_ok=True)
    name = f"mari-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{int(time.time() * 1000) % 1000}.silk"
    out_path = directory / name
    _encode_silk(pcm, rate, out_path)
    _prune(directory)
    LOG.info("群语音已合成：%s（%d 段日语，%d 字节）",
             out_path, len(cleaned), out_path.stat().st_size)
    return str(out_path)
