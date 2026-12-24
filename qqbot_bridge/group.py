"""QQ 群消息接进陪玩 AI（2026-12-13 用户需求）。

用户原话：「我的 ai 陪玩要能接到 767062338 我的群消息，群消息就我发的百分百回复，
别人发的 @ai 或者我才回复。」
2026-12-14 又补了一条：「不要每句话都回复，要等 5 分钟不说话了，上下文一起读一下再一起回复。」
所以群消息先攒进 ``QuietBatcher``（2026-12-23 起默认安静 300 秒，即 5 分钟），整批一起交给陪玩 AI，只回一条。
（2026-12-15 起单聊已改成即时处理，见 ``bot.py``；攒批只用于群消息。）

官方机器人在群里默认只推 @机器人 的消息；群主把「机器人可获取的群聊消息范围」设为
「获取群内全部消息」后，网关会改推 ``GROUP_MESSAGE_CREATE``（全量），本模块两种事件
都接。回复走被动回复（带原消息 msg_id），不占主动消息额度。

判定规则（2026-12-18 用户改）：
- 群里任何人说话都回（不再要求群主先开口，也不再要求 @机器人/@群主）；
- 机器人自己的消息不回、也不进上下文；
- 仍按安静窗口攒批，安静后整批只回一条。
  （2026-12-23 起群主本人、@机器人、@群主这类点名消息不等安静窗口，
  下一轮检查（约 1~2 秒）就把已攒的合并回；普通群友闲聊仍攒批，
  默认安静 300 秒（2026-12-23 用户最终改回 5 分钟），可用 QQBOT_BATCH_QUIET 调整。
  可用 QQBOT_BATCH_DIRECT_NOW=0 恢复全部攒批。）
（2026-12-13 原规则：群主每条都回，别人 @机器人/@群主 才回。）

botpy 1.2.1 没有 ``GROUP_MESSAGE_CREATE`` 的解析器，靠 ``install_group_parsers()``
把两种群事件都改成原样把网关 payload 交给 ``on_group_raw``，字段（member_role、
mentions.is_you、attachments）比 botpy 的 GroupMessage 对象全。

群成员人物画像（2026-12-19 用户要求「从聊天里自动归纳，一天更新一次，有发言的话」）：
``profiles.py`` 把每条群聊记录按天存到状态目录旁的 ``chatlog/``，每天第一次有新发言时
把上次更新之后的记录交给 chat-proxy 归纳有发言成员的画像，写 ``profiles.json``；
群聊 prompt 顶部带上 ``【群成员画像】``。没发言的日期不更新。``QQBOT_GROUP_PROFILES=0`` 可关。
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .batch import Pending, QuietBatcher
from .config import Settings
from .health import GroupHealth
from .profiles import PROFILE_SYSTEM, ProfileBook

LOG = logging.getLogger("qqbot_bridge")

GROUP_EVENTS = ("GROUP_MESSAGE_CREATE", "GROUP_AT_MESSAGE_CREATE")
AT_TAG = re.compile(r"<@!?([^>\s]+)>")
FACE_TAG = re.compile(r"<faceType=([^>]*)>")
FACE_TAG_LEFTOVER = re.compile(r"<faceType=[^>]*>?")
FACE_EXT = re.compile(r'ext="([^"]*)"')
FACE_TEXT_KEYS = ("text", "name", "desc", "description", "prompt", "summary", "title")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
ROLE_OWNER = "owner"
ROLE_ADMIN = "admin"
IMAGE_MAX_BYTES = 4 * 1024 * 1024
# 群被动回复：同一条 msg_id 最多 5 次，60 分钟内有效
GROUP_MAX_PASSIVE = 5
PASSIVE_WINDOW = 60 * 60


class GroupReply(str):
    """群回复文本（str 子类，兼容旧调用/测试）+ 日语朗读行（用于合成群语音）。"""

    def __new__(cls, text: str, voice_lines: list[str] | None = None):
        obj = super().__new__(cls, str(text or ""))
        obj.voice_lines = [str(x).strip() for x in (voice_lines or []) if str(x).strip()]
        return obj


def parse_buddy_reply(result: dict) -> GroupReply:
    """从陪玩 ``/api/chat`` 响应里取中文回复 + 各段日语朗读行。"""
    text = str(result.get("reply") or "").strip()
    voice_lines: list[str] = []
    segments = result.get("segments")
    if isinstance(segments, list):
        for seg in segments:
            if isinstance(seg, dict):
                ja = str(seg.get("ja") or "").strip()
                if ja:
                    voice_lines.append(ja)
    if not voice_lines:
        ja = str(result.get("ja") or "").strip()
        if ja:
            voice_lines = [ja]
    return GroupReply(text, voice_lines)


def _attachment_value(item, key: str) -> str:
    if isinstance(item, dict):
        return str(item.get(key) or "")
    return str(getattr(item, key, None) or "")


def attachment_image_urls(attachments, limit: int = 2) -> list[str]:
    """从群/私聊消息的 attachments 里挑出图片 URL（兼容 botpy 对象和原始 dict）。"""
    urls: list[str] = []
    for item in attachments or []:
        ctype = _attachment_value(item, "content_type").lower()
        url = _attachment_value(item, "url")
        name = _attachment_value(item, "filename")
        suffix = Path(name).suffix.lower()
        # 参考 KiraAI：content_type 缺失/通用二进制时按文件名后缀认图
        is_image = ctype.startswith("image/") or (
            ctype in ("", "application/octet-stream", "binary/octet-stream")
            and suffix in IMAGE_SUFFIXES
        )
        if is_image and url:
            urls.append(url)
        if len(urls) >= limit:
            break
    return urls


def image_suffix(raw: bytes) -> str:
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if raw.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
        return ".webp"
    if raw.startswith(b"BM"):
        return ".bmp"
    return ".jpg"


def download_image(url: str, label: str = "群图片") -> bytes:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(IMAGE_MAX_BYTES + 1)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        LOG.info("%s下载失败：%s", label, exc)
        return b""
    if len(raw) > IMAGE_MAX_BYTES:
        LOG.info("%s太大（>%dKB），跳过", label, IMAGE_MAX_BYTES // 1024)
        return b""
    return raw


def save_image(raw: bytes, directory: Path, msg_id: str, index: int,
               label: str = "群图片") -> str:
    """把消息附带的图片存进 AI 记忆库目录，供以后回看/记记忆。"""
    try:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(msg_id or "msg"))[:60] or "msg"
        name = (
            f"{time.strftime('%Y%m%d-%H%M%S')}-{safe_id}-{index}"
            f"{image_suffix(raw)}"
        )
        path = directory / name
        path.write_bytes(raw)
        LOG.info("%s已存到 AI 记忆库：%s", label, path)
        return str(path)
    except OSError as exc:  # noqa: BLE001 - 存图失败不能影响回复
        LOG.warning("%s存盘失败：%s", label, exc)
        return ""


@dataclass
class GroupEvent:
    event: str
    msg_id: str
    group_openid: str
    member_openid: str
    role: str
    nickname: str
    content: str
    mentions: list[dict] = field(default_factory=list)
    attachments: list[dict] = field(default_factory=list)
    author_bot: bool = False
    ts: float = 0.0
    raw: dict = field(default_factory=dict, repr=False)

    @property
    def is_at_event(self) -> bool:
        return self.event == "GROUP_AT_MESSAGE_CREATE"

    def mentions_bot(self) -> bool:
        return self.is_at_event or any(bool(m.get("is_you")) for m in self.mentions)

    def mentions_owner(self, owner_ids: set[str]) -> bool:
        """@群主：mentions 里带 member_role=owner 的最稳（不依赖先学到 openid）。"""
        for m in self.mentions:
            if str(m.get("member_role") or "") == ROLE_OWNER and str(m.get("scope") or "single") == "single":
                return True
            if str(m.get("member_openid") or "") in owner_ids:
                return True
        return False

    def image_urls(self, limit: int = 2) -> list[str]:
        return attachment_image_urls(self.attachments, limit=limit)

    def has_voice(self) -> bool:
        return any(str(i.get("content_type") or "") == "voice" for i in self.attachments)


def _rfc3339_ts(value: str) -> float:
    if not value:
        return 0.0
    text = str(value).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return 0.0


def _face_text(attrs: str) -> str:
    """解析 ``<faceType=...>`` 的标签体，返回可读占位，绝不保留原始标记。"""
    attrs = attrs.strip()
    if attrs.endswith("/"):
        attrs = attrs[:-1].strip()
    face_type = attrs.split(",", 1)[0].strip()
    match = FACE_EXT.search(attrs)
    text = ""
    if match and match.group(1):
        raw = match.group(1).strip()
        # 兼容标准/URL-safe base64 以及缺 padding 的情况
        for decoder in (
            lambda s: base64.b64decode(s, validate=True),
            base64.urlsafe_b64decode,
        ):
            try:
                padded = raw + "=" * (-len(raw) % 4)
                data = json.loads(decoder(padded).decode("utf-8"))
                if isinstance(data, dict):
                    for key in FACE_TEXT_KEYS:
                        value = data.get(key)
                        if isinstance(value, str) and value.strip():
                            text = value.strip()[:128]
                            break
                if text:
                    break
            except Exception:  # noqa: BLE001 - 解不出就按空 text 处理
                continue
    if text:
        # 已带方括号（如 [安详]）原样用，否则转成可读占位
        if text.startswith("[") and text.endswith("]"):
            return text
        return f"[表情: {text}]"
    if face_type == "6":
        return "[表情包]"
    return "[表情]"


def plain_text(ev: GroupEvent) -> str:
    """把 ``<@openid>`` 换成 ``@昵称``、表情标记换成可读占位，并压掉多余空白。"""
    names = {}
    for m in ev.mentions:
        oid = str(m.get("member_openid") or m.get("id") or "")
        if oid:
            names[oid] = str(m.get("member_nickname") or m.get("username") or "某人")
    text = AT_TAG.sub(lambda mt: "@" + names.get(mt.group(1), "某人"), ev.content or "")
    text = FACE_TAG.sub(lambda mt: _face_text(mt.group(1)), text)
    # 兜底：残缺/变形的标记也不能原样留给 AI
    text = FACE_TAG_LEFTOVER.sub("[表情]", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def should_reply(ev: GroupEvent, owner_ids: set[str]) -> tuple[bool, str]:
    """2026-12-18 用户改：群里任何人说话都回（不再等群主先开口）。"""
    if ev.author_bot:
        return False, "bot"
    if ev.role == ROLE_OWNER:
        return True, "owner"
    if ev.mentions_bot():
        return True, "at_bot"
    if ev.mentions_owner(owner_ids):
        return True, "at_owner"
    return True, "member"


def parse_event(payload: dict) -> GroupEvent | None:
    """网关 payload（``{"t": ..., "d": {...}}``）→ GroupEvent；非群消息返回 None。"""
    if not isinstance(payload, dict):
        return None
    event = str(payload.get("t") or "")
    if event not in GROUP_EVENTS:
        return None
    data = payload.get("d") or {}
    author = data.get("author") or {}
    member_openid = str(author.get("member_openid") or author.get("id") or "")
    mentions = [m for m in (data.get("mentions") or []) if isinstance(m, dict)]
    attachments = [a for a in (data.get("attachments") or []) if isinstance(a, dict)]
    return GroupEvent(
        event=event,
        msg_id=str(data.get("id") or ""),
        group_openid=str(data.get("group_openid") or ""),
        member_openid=member_openid,
        role=str(author.get("member_role") or ""),
        nickname=str(
            author.get("member_nickname") or author.get("username") or member_openid[:8] or "某人"
        ),
        content=str(data.get("content") or ""),
        mentions=mentions,
        attachments=attachments,
        author_bot=bool(author.get("bot")),
        ts=_rfc3339_ts(str(data.get("timestamp") or "")),
        raw=data,
    )


def split_chunks(text: str, size: int, limit: int = 5) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    chunks = [text[i : i + size] for i in range(0, len(text), size)]
    if len(chunks) > limit:
        chunks = chunks[:limit]
        chunks[-1] = chunks[-1][: max(0, size - 12)].rstrip() + "\n…（后面还有，先说到这）"
    return chunks


class GroupBridge:
    """群消息 → 陪玩 AI（game-buddy 8797）→ 回到群里。

    ``send`` 是 async 可调用：``send(group_openid, msg_id, content, seq)``。
    """

    def __init__(self, settings: Settings, send, send_image=None, send_voice=None):
        self.settings = settings
        self._send = send
        self._send_image = send_image
        self._send_voice = send_voice
        self._lock = asyncio.Lock()
        self._seen: dict[str, float] = {}
        self._recent: deque[str] = deque(maxlen=max(0, settings.qq_group_context))
        self.group_openid = settings.qq_group_id
        self.owner_ids: set[str] = set(settings.qq_group_owner_openids)
        self._seq_used: dict[str, int] = {}  # msg_id 已经用掉的被动回复 msg_seq
        self._seq_lock = asyncio.Lock()
        # 最近一条收到的群用户消息（/push 没有可用锚点时兜底用）
        self._last_msg_id = ""
        self._last_msg_at = 0.0
        self._state_path = Path(settings.qq_group_state)
        self._profiles: ProfileBook | None = None
        self._profile_task: asyncio.Task | None = None
        if settings.qq_group_profiles:
            self._profiles = ProfileBook(self._state_path.parent, self._profile_llm)
        self._batcher = QuietBatcher(
            settings.qq_batch_quiet,
            self._flush_batch,
            max_wait=settings.qq_batch_max_wait,
        )
        self._load_state()
        self.health = GroupHealth(
            settings.qq_health_file,
            group_openid=self.group_openid,
            owner_count=len(self.owner_ids),
            quiet_sec=settings.qq_batch_quiet,
            direct_now=settings.qq_batch_direct_now,
            profiles=settings.qq_group_profiles,
        )

    def _sync_health_meta(self) -> None:
        self.health.configure(
            group_openid=self.group_openid,
            owner_count=len(self.owner_ids),
            quiet_sec=self.settings.qq_batch_quiet,
            direct_now=self.settings.qq_batch_direct_now,
            profiles=self.settings.qq_group_profiles,
        )

    def _update_pending_health(self) -> None:
        snap = self._batcher.pending_snapshot()
        self.health.set_pending(
            batches=int(snap.get("batches") or 0),
            messages=int(snap.get("messages") or 0),
            oldest_sec=float(snap.get("oldest_sec") or 0),
        )

    def self_check(self) -> dict:
        """群链路自检：把攒批积压同步进 health 再判定，返回最新快照。"""
        self._update_pending_health()
        return self.health.self_check()

    def health_snapshot(self) -> dict:
        return self.health.snapshot()

    # ---- 学到的群 / 群主 openid 落盘（重启后「@我」也认得）----
    def _load_state(self) -> None:
        try:
            data = json.loads(self._state_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 没有/坏了都当空的
            return
        if not self.group_openid:
            self.group_openid = str(data.get("group_openid") or "")
        for oid in data.get("owner_openids") or []:
            self.owner_ids.add(str(oid))

    def _save_state(self) -> None:
        try:
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            self._state_path.write_text(
                json.dumps(
                    {
                        "group_openid": self.group_openid,
                        "owner_openids": sorted(self.owner_ids),
                        "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
        except Exception as exc:  # noqa: BLE001 - 落盘失败不影响回话
            LOG.warning("群状态落盘失败：%s", exc)

    # ---- 事件入口 ----
    async def on_event(self, payload: dict) -> None:
        ev = parse_event(payload)
        if ev is None or not ev.msg_id:
            return
        if ev.msg_id in self._seen:
            return
        self._seen[ev.msg_id] = time.time()
        if len(self._seen) > 400:
            cutoff = time.time() - 3600
            self._seen = {k: v for k, v in self._seen.items() if v >= cutoff}
        if self.group_openid and ev.group_openid != self.group_openid:
            LOG.info("忽略其它群消息（群 openid 已锁定）")
            return
        if not self.group_openid and ev.group_openid:
            self.group_openid = ev.group_openid
            LOG.info("群 openid 已锁定为 %s（写在 %s，想换群删掉这个文件）",
                     ev.group_openid, self._state_path)
        if ev.role == ROLE_OWNER and ev.member_openid and ev.member_openid not in self.owner_ids:
            self.owner_ids.add(ev.member_openid)
            LOG.info("记下群主 openid=%s（@群主 时认得出是谁）", ev.member_openid)
        self._sync_health_meta()

        text = plain_text(ev)
        if not text and not ev.attachments:
            return
        if ev.ts and (time.time() - ev.ts) > self.settings.qq_group_max_age:
            LOG.info("跳过 %d 秒前的旧群消息", int(time.time() - ev.ts))
            return
        if not ev.author_bot:
            # 只记已锁定群里的最近用户消息，给异步回传当被动回复锚点
            self._last_msg_id = ev.msg_id
            self._last_msg_at = time.time()
            if self._profiles is not None:
                self._profiles.record(
                    ev.member_openid, ev.nickname, ev.role,
                    text or ("[图片]" if ev.attachments else ""),
                    ev.ts or time.time(),
                )
                if self._profiles.due():
                    self._schedule_profile_update()

        ok, reason = should_reply(ev, self.owner_ids)
        if reason == "bot":
            return  # 自己的消息不回，也别把攒批窗口一直顺延
        if reason == "owner":
            self._save_state()
        key = ev.group_openid or self.group_openid or "group"
        if not ok:
            # 仅保留给以后再加过滤条件用：只进上下文，攒着的那批也顺延
            if text:
                self._recent.append(f"{ev.nickname}：{text[:160]}")
            self._batcher.touch(key)
            LOG.info("群消息不进回复（%s）：%s", reason, (text or "（非文本）")[:60])
            return

        item = Pending(
            who=ev.nickname,
            text=text,
            msg_id=ev.msg_id,
            extra={"reason": reason, "voice": ev.has_voice()},
        )
        # 群主/@机器人/@群主是点名找陪玩，不等安静窗口；普通群友闲聊仍攒批
        # （默认 300 秒；QQBOT_BATCH_DIRECT_NOW=0 恢复全部攒批）。
        immediate = (
            self.settings.qq_batch_direct_now
            and reason in ("owner", "at_bot", "at_owner")
        )
        self.health.mark_inbound(reason, direct=immediate)
        if self.settings.qq_group_images:
            images, image_paths = await self._fetch_images(ev)
            item.extra["images"] = images
            item.extra["image_paths"] = image_paths
        if not self._batcher.enabled:
            await self._reply_batch(key, [item])
            return
        n = self._batcher.add(key, item, immediate=immediate)
        self._update_pending_health()
        LOG.info("群消息先攒着（这批第 %d 条）%s，安静 %d 秒后再一起回：%s",
                 n, "（点名直达）" if immediate else "",
                 int(self._batcher.quiet), (text or "（非文本）")[:60])

    @staticmethod
    def _image_suffix(raw: bytes) -> str:
        return image_suffix(raw)

    def _save_image(self, raw: bytes, msg_id: str, index: int) -> str:
        """把群消息附带的图片存进 AI 记忆库的 images/qqgroup（私有仓库），供以后回看/记记忆。"""
        return save_image(
            raw, self.settings.qq_group_image_dir, msg_id, index, label="群图片")

    async def _fetch_images(self, ev: GroupEvent) -> tuple[list[str], list[str]]:
        images: list[str] = []
        paths: list[str] = []
        for index, url in enumerate(ev.image_urls(), start=1):
            raw = await asyncio.to_thread(self._download_image, url)
            if not raw:
                continue
            images.append(base64.b64encode(raw).decode("ascii"))
            saved = await asyncio.to_thread(self._save_image, raw, ev.msg_id, index)
            if saved:
                paths.append(saved)
        return images, paths

    # ---- 攒够一批后一次性回复 ----
    async def _flush_batch(self, group_openid: str, items: list[Pending]) -> None:
        await self._reply_batch(group_openid, items)

    def _make_voice(self, voice_lines: list[str]) -> str:
        if not self.settings.qq_group_voice or not voice_lines or self._send_voice is None:
            return ""
        try:
            from .voice import synthesize_voice

            return str(synthesize_voice(voice_lines, self.settings) or "")
        except Exception as exc:  # noqa: BLE001 - 合成失败退回文字，不影响群回复
            LOG.warning("群语音合成失败（退回文字）：%s", exc)
            return ""

    async def _reply_batch(self, group_openid: str, items: list[Pending]) -> None:
        if not items:
            return
        started = time.time()
        lines = self._batch_lines(items)
        # 锚在这批最新那条的 msg_id 上；game-buddy 异步结果也用同一个 reply_ctx 回传
        anchor = items[-1].msg_id
        reply_ctx = {"group_openid": group_openid, "msg_id": anchor}
        async with self._lock:
            reply = await self._answer(items, reply_ctx)
        if reply is None:
            # 陪玩已派后台任务：中途不回，等完成通知走 /push。
            self.health.mark_deferred()
            self._update_pending_health()
            LOG.info("群消息已派后台任务，中途不回，完成后由 /push 回传（攒了 %d 条）",
                     len(items))
            return
        text = str(reply or "").strip()
        voice_lines = [
            str(x).strip() for x in (getattr(reply, "voice_lines", None) or [])
            if str(x).strip()
        ]
        if not text and not voice_lines:
            self.health.mark_reply(
                False, error="empty reply",
                latency_ms=int((time.time() - started) * 1000),
            )
            self._update_pending_health()
            return
        voice_path = ""
        if voice_lines and self.settings.qq_group_voice and self._send_voice is not None:
            voice_path = await asyncio.to_thread(self._make_voice, voice_lines)
        if not text and not voice_path:
            self.health.mark_reply(
                False, error="voice synth failed and empty text",
                latency_ms=int((time.time() - started) * 1000),
            )
            self._update_pending_health()
            return
        async with self._seq_lock:
            result = await self._send_passive_reply(group_openid, anchor, text, voice_path)
        parts = int(result.get("parts") or 0)
        ok = bool(result.get("ok")) and parts > 0
        error = str(result.get("error") or "")
        if result.get("ok") and parts <= 0:
            error = "passive reply quota exhausted"
        self.health.mark_reply(
            ok, parts=parts, error=error,
            latency_ms=int((time.time() - started) * 1000),
        )
        self._update_pending_health()
        if not ok:
            LOG.warning("群回复发送失败（msg_id=%s）：%s", anchor, error)
        self._recent.extend(lines)
        if text:
            self._recent.append(f"玛丽：{text[:160]}")
        people = {it.who for it in items}
        LOG.info("群消息已回（攒了 %d 条/共 %d 段%s，%s）：%s",
                 len(items), parts, "，含语音" if result.get("voice") else "",
                 "、".join(sorted(people)), (text or "（语音）")[:60])

    def _remaining_seq(self, msg_id: str) -> int:
        used = int(self._seq_used.get(msg_id, 0))
        return max(0, GROUP_MAX_PASSIVE - used)

    async def _send_passive_reply(self, group_openid: str, msg_id: str, text: str,
                                  voice_path: str = "") -> dict:
        """被动回复：先发语音（日语 SILK），再按额度发中文文字；语音失败只发文字。"""
        used = int(self._seq_used.get(msg_id, 0))
        remaining = max(0, GROUP_MAX_PASSIVE - used)
        if remaining <= 0:
            return {"ok": False, "error": "passive reply quota exhausted",
                    "passive": True, "parts": 0, "msg_id": msg_id, "voice": False}
        seq = used
        parts = 0
        voice_sent = False
        if voice_path and remaining > 0 and self._send_voice is not None:
            while remaining > 0 and seq < GROUP_MAX_PASSIVE:
                seq += 1
                try:
                    await self._send_voice(group_openid, msg_id, voice_path, seq)
                except Exception as exc:  # noqa: BLE001 - 语音失败不丢文字
                    msg = str(exc)
                    if "去重" in msg or "duplicate" in msg.lower():
                        # 桥重启后本地 msg_seq 记账清零，原序号已被 QQ 用过：跳下一个
                        LOG.warning("群语音被动回复 msg_seq %d 被去重，改用下一个序号（msg_id=%s）",
                                    seq, msg_id)
                        self._seq_used[msg_id] = seq
                        remaining -= 1
                        continue
                    LOG.warning("群语音被动回复发送失败（msg_id=%s，第 %d 段）：%s",
                                msg_id, seq, exc)
                    seq -= 1
                    break
                else:
                    self._seq_used[msg_id] = seq
                    parts += 1
                    remaining -= 1
                    voice_sent = True
                    break
        text = (text or "").strip()
        text_error = ""
        if text and remaining > 0 and (
                not voice_sent or self.settings.qq_group_voice_text):
            text_result = await self._send_passive(group_openid, msg_id, text)
            parts += int(text_result.get("parts") or 0)
            text_error = str(text_result.get("error") or "")
            ok = bool(text_result.get("ok")) or parts > 0
        else:
            ok = parts > 0
        if not ok and not text_error:
            text_error = "empty reply"
        return {
            "ok": ok,
            "passive": True,
            "parts": parts,
            "msg_id": msg_id,
            "seq_start": used + 1,
            "seq_end": int(self._seq_used.get(msg_id, seq)),
            "voice": voice_sent,
            "error": "" if ok else text_error,
        }

    async def _send_passive(self, group_openid: str, msg_id: str, text: str) -> dict:
        """按 msg_id 记账发被动回复：seq 接着已用次数递增，一条消息最多 5 次。"""
        used = int(self._seq_used.get(msg_id, 0))
        remaining = max(0, GROUP_MAX_PASSIVE - used)
        if remaining <= 0:
            return {"ok": False, "error": "passive reply quota exhausted",
                    "passive": True, "parts": 0, "msg_id": msg_id}
        chunks = split_chunks(text, min(self.settings.qq_chunk_size, 900), limit=remaining)
        if not chunks:
            return {"ok": False, "error": "empty text", "passive": True, "parts": 0}
        seq = used
        parts = 0
        idx = 0
        while idx < len(chunks) and seq < GROUP_MAX_PASSIVE:
            chunk = chunks[idx]
            seq += 1
            try:
                await self._send(group_openid, msg_id, chunk, seq)
            except Exception as exc:  # noqa: BLE001 - 回复失败只记日志，别把监听带掉
                msg = str(exc)
                if "去重" in msg or "duplicate" in msg.lower():
                    # 桥重启后本地 msg_seq 记账清零，原序号已被 QQ 用过：跳过去用下一个
                    LOG.warning("群被动回复 msg_seq %d 被去重，改用下一个序号（msg_id=%s）",
                                seq, msg_id)
                    self._seq_used[msg_id] = seq
                    continue
                LOG.warning("群被动回复发送失败（msg_id=%s，第 %d 段）：%s", msg_id, seq, exc)
                return {
                    "ok": False,
                    "error": msg,
                    "passive": True,
                    "parts": parts,
                    "msg_id": msg_id,
                    "seq": seq,
                }
            self._seq_used[msg_id] = seq
            parts += 1
            idx += 1
        if idx < len(chunks):
            return {
                "ok": False,
                "error": "passive reply quota exhausted",
                "passive": True,
                "parts": parts,
                "msg_id": msg_id,
                "seq": seq,
            }
        return {
            "ok": True,
            "passive": True,
            "parts": parts,
            "msg_id": msg_id,
            "seq_start": used + 1,
            "seq_end": seq,
        }

    def _passive_anchor(self, msg_id: str) -> str:
        """挑一个还能被动回复的 msg_id：优先来电的，其次最近用户消息。"""
        msg_id = (msg_id or "").strip()
        if msg_id and self._remaining_seq(msg_id) > 0:
            return msg_id
        last_id = self._last_msg_id
        fresh = bool(last_id) and (time.time() - self._last_msg_at) <= PASSIVE_WINDOW
        if fresh and self._remaining_seq(last_id) > 0:
            return last_id
        return ""

    async def push_image(self, group_openid: str, msg_id: str, image_path: str) -> dict:
        """把本机图片（表情包）发到群：优先被动回复，其次最近用户消息，最后主动消息。"""
        image_path = (image_path or "").strip()
        if not image_path:
            return {"ok": False, "error": "image_path required"}
        if self._send_image is None:
            return {"ok": False, "error": "image sender not configured"}
        group_openid = (group_openid or "").strip()
        if self.group_openid and group_openid and group_openid != self.group_openid:
            return {"ok": False, "error": "group mismatch"}
        if not group_openid:
            group_openid = self.group_openid
        if not group_openid:
            return {"ok": False, "error": "group_openid required"}
        async with self._seq_lock:
            anchor = self._passive_anchor(msg_id)
            if anchor:
                used = int(self._seq_used.get(anchor, 0))
                seq = used + 1
                try:
                    await self._send_image(group_openid, anchor, image_path, seq)
                except Exception as exc:  # noqa: BLE001 - 发图失败只记日志，别带掉监听
                    LOG.warning("QQ群表情包发送失败（msg_id=%s，第 %d 段）：%s",
                                anchor, seq, exc)
                    self.health.mark_push(False, error=str(exc), kind="image")
                    return {
                        "ok": False, "error": str(exc), "passive": True,
                        "msg_id": anchor, "seq": seq,
                    }
                self._seq_used[anchor] = seq
                self.health.mark_push(True, kind="image")
                LOG.info("QQ群表情包已发（被动回复，msg_id=%s，seq=%d）：%s",
                         anchor, seq, Path(image_path).name)
                return {"ok": True, "passive": True, "msg_id": anchor, "seq": seq}
            try:
                await self._send_image(group_openid, "", image_path, 0)
            except Exception as exc:  # noqa: BLE001
                LOG.warning("QQ群主动表情包发送失败：%s", exc)
                self.health.mark_push(False, error=str(exc), kind="image")
                return {
                    "ok": False, "error": str(exc), "passive": False,
                    "msg_id": "", "seq": 0,
                }
            self.health.mark_push(True, kind="image")
            LOG.info("QQ群表情包已发（主动消息）：%s", Path(image_path).name)
            return {"ok": True, "passive": False, "msg_id": "", "seq": 0}

    async def push_reply(self, group_openid: str, msg_id: str, text: str,
                         voice_lines: list[str] | None = None) -> dict:
        """game-buddy 异步结果回传：优先被动回复，其次最近用户消息，最后主动消息。"""
        text = (text or "").strip()
        lines = [str(x).strip() for x in (voice_lines or []) if str(x).strip()]
        if not text and not lines:
            return {"ok": False, "error": "empty text"}
        group_openid = (group_openid or "").strip()
        if self.group_openid and group_openid and group_openid != self.group_openid:
            return {"ok": False, "error": "group mismatch"}
        if not group_openid:
            group_openid = self.group_openid
        if not group_openid:
            return {"ok": False, "error": "group_openid required"}
        voice_path = ""
        if lines and self.settings.qq_group_voice and self._send_voice is not None:
            voice_path = await asyncio.to_thread(self._make_voice, lines)
        if not text and not voice_path:
            return {"ok": False, "error": "empty text"}
        msg_id = (msg_id or "").strip()
        async with self._seq_lock:
            anchor = self._passive_anchor(msg_id)
            if anchor:
                result = await self._send_passive_reply(group_openid, anchor, text, voice_path)
                if result.get("ok"):
                    kind = "voice" if result.get("voice") else "text"
                    self.health.mark_push(True, kind=kind)
                    LOG.info("群回传（被动回复 %d 段%s，msg_id=%s，seq %s..%s）",
                             result.get("parts", 0),
                             "，含语音" if result.get("voice") else "",
                             anchor,
                             result.get("seq_start"), result.get("seq_end"))
                else:
                    self.health.mark_push(
                        False, error=str(result.get("error") or ""), kind="text")
                return result

            # 没有可用被动回复锚点：发一条主动消息（群 msg_id 为空时不带 msg_id/msg_seq）
            voice_sent = False
            if voice_path and self._send_voice is not None:
                try:
                    await self._send_voice(group_openid, "", voice_path, 0)
                except Exception as exc:  # noqa: BLE001
                    LOG.warning("群主动语音发送失败：%s", exc)
                else:
                    voice_sent = True
            if text and (not voice_sent or self.settings.qq_group_voice_text):
                part = split_chunks(text, min(self.settings.qq_chunk_size, 900), limit=1)[0]
                try:
                    await self._send(group_openid, "", part, 0)
                except Exception as exc:  # noqa: BLE001
                    LOG.warning("群主动消息发送失败：%s", exc)
                    self.health.mark_push(False, error=str(exc), kind="text")
                    return {"ok": False, "error": str(exc), "passive": False, "parts": 0}
                self.health.mark_push(True, kind="text")
                LOG.info("群回传（主动消息）：%s", part[:60])
                return {"ok": True, "passive": False, "parts": 1, "msg_id": "", "seq": 0,
                        "voice": voice_sent}
            if voice_sent:
                self.health.mark_push(True, kind="voice")
                LOG.info("群回传（主动语音消息）：%s", Path(voice_path).name)
                return {"ok": True, "passive": False, "parts": 1, "msg_id": "", "seq": 0,
                        "voice": True}
            return {"ok": False, "error": "empty text", "passive": False, "parts": 0}

    async def _answer(self, items: list[Pending], reply_ctx: dict | None = None) -> str | None:
        images: list[str] = []
        for it in items:
            images.extend(it.extra.get("images") or [])
        prompt = self._build_prompt(items)
        reply = await asyncio.to_thread(self._ask_buddy, prompt, images[-2:], reply_ctx)
        if reply is None:
            # 陪玩已派后台任务：群里也先不回，完成后由 /push 回传最终结果。
            return None
        if reply:
            return reply
        reply = await asyncio.to_thread(self._ask_plain, prompt, images[-2:])
        return reply or "（玛丽这边脑子还没连上，等一下下再跟我说）"

    def _batch_lines(self, items: list[Pending]) -> list[str]:
        lines: list[str] = []
        for it in items:
            text = (it.text or "").strip() or "（发了一张图/表情，没配字）"
            lines.append(f"{it.who}：{text[:200]}")
            for path in it.extra.get("image_paths") or []:
                lines.append(f"  〔图片已存盘：{path}〕")
            if it.extra.get("voice"):
                lines.append("（这条是语音消息，你这边听不到声音）")
        return lines

    def _build_prompt(self, items: list[Pending]) -> str:
        lines: list[str] = []
        if self._profiles is not None:
            profile_lines = self._profiles.profile_lines()
            if profile_lines:
                lines.append(
                    "【群成员画像】（从群聊自动归纳，可能过时，只作了解每个人的参考，不要逐条复述）"
                )
                lines.extend(profile_lines)
                lines.append("")
        if self._recent:
            lines.append("【群聊最近的发言】")
            lines.extend(self._recent)
        if len(items) > 1:
            lines.append("【刚刚这一串（大家都说完了，你一直没插话）】")
        else:
            lines.append("【现在说的】")
        lines.extend(self._batch_lines(items))
        if any(it.extra.get("image_paths") for it in items):
            lines.append("（图片已保存到本机 AI 记忆库；查看图片或写长期记忆时直接用上面的路径）")
        lines.append("")
        if len(items) > 1:
            lines.append(
                "（这几条是连着说的，你先把整段连起来读懂，再合并成一条自然地接话："
                "别一句一句回，别把每句都复述一遍，不要重复你已经说过的话，两三句以内）"
            )
        reason = str(items[-1].extra.get("reason") or "")
        if reason == "owner":
            lines.append("（这是群主、也就是我本人说的，直接自然地接话）")
        elif reason == "at_owner":
            lines.append("（群里有人 @ 了群主，你替群主接一句）")
        elif reason == "at_bot":
            lines.append("（群里有人 @ 了你，回他一句）")
        elif reason == "member":
            lines.append("（群里有人说话，自然地接一句）")
        return "\n".join(lines)

    # ---- 下游：陪玩 AI（带人设+记忆），连不上退回工作助手 plainCompletion ----
    def _ask_buddy(self, prompt: str, images: list[str], reply_ctx: dict | None = None) -> str | None:
        payload: dict = {"text": prompt, "source": "qqgroup"}
        if images:
            payload["images"] = images
        if reply_ctx:
            payload["reply_ctx"] = reply_ctx
        req = urllib.request.Request(
            self.settings.buddy_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.settings.buddy_timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            LOG.warning("陪玩接口不可用（改走 plainCompletion）：%s", exc)
            return ""
        if not result.get("ok"):
            LOG.warning("陪玩回复失败：%s", result.get("error"))
            return ""
        if result.get("deferred"):
            # 中途确认静默：等后台任务完成通知经 /push 发回群。
            LOG.info("群消息已派后台任务，中途不回，完成后由 /push 回传")
            return None
        return parse_buddy_reply(result)

    def _ask_plain(self, prompt: str, images: list[str] | None = None) -> str:
        user_content: object = prompt
        if images:
            user_content = [{"type": "text", "text": prompt}]
            for b64 in images:
                user_content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                    }
                )
        body = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是伊落玛丽，正在 QQ 群里和朋友聊天。用中文口语回复，简短自然，"
                        "两三句以内；不要输出日文、不要写成「日：/中：」两行、"
                        "不要提你是 AI 或模型，不要用 markdown。"
                    ),
                },
                {"role": "user", "content": user_content},
            ],
            "plainCompletion": True,
            "noMemoryInject": True,
            "disableTools": True,
            "chatSessionKey": "qqbot-group",
            "reasoning_effort": "none",
            "provider": self._plain_provider(),
        }
        req = urllib.request.Request(
            self.settings.qq_plain_url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.settings.buddy_timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            LOG.warning("plainCompletion 也不可用：%s", exc)
            return ""
        return str(data.get("reply") or "").strip()

    def _plain_provider(self) -> str:
        """chat-proxy 不点名 provider 时会报缺少 DEEPSEEK_API_KEY；跟着陪玩的 ai_provider 走。"""
        if self.settings.qq_plain_provider:
            return self.settings.qq_plain_provider
        try:
            cfg = json.loads(
                Path(self.settings.qq_plain_config).read_text(encoding="utf-8")
            )
            name = str(cfg.get("ai_provider") or "").strip()
            if name:
                return name
        except Exception:  # noqa: BLE001 - 读不到就用默认
            pass
        return "wawa"

    # ---- 群成员人物画像：一天一次，有发言才更新 ----
    def _profile_llm(self, prompt: str) -> str:
        """画像归纳走 chat-proxy plainCompletion（不带人设/记忆，只要 JSON）。"""
        body = {
            "messages": [
                {"role": "system", "content": PROFILE_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            "plainCompletion": True,
            "noMemoryInject": True,
            "disableTools": True,
            "chatSessionKey": "qqbot-group-profiles",
            "reasoning_effort": "none",
            "provider": self._plain_provider(),
        }
        req = urllib.request.Request(
            self.settings.qq_plain_url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=max(60.0, self.settings.buddy_timeout)) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return str(data.get("reply") or "").strip()

    def _schedule_profile_update(self) -> None:
        if self._profiles is None:
            return
        task = self._profile_task
        if task is not None and not task.done():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._profile_task = loop.create_task(self._run_profile_update())

    async def _run_profile_update(self) -> None:
        if self._profiles is None:
            return
        try:
            await asyncio.to_thread(self._profiles.update)
        except Exception as exc:  # noqa: BLE001 - 画像更新失败不能拖垮群聊
            LOG.warning("群成员画像更新失败：%s", exc)

    def _download_image(self, url: str) -> bytes:
        return download_image(url, label="群图片")


def install_group_parsers() -> None:
    """botpy 1.2.1 缺 GROUP_MESSAGE_CREATE；两种群事件都原样交给 on_group_raw。"""
    from botpy.connection import ConnectionState

    def _raw(self, payload):  # noqa: ANN001 - botpy 解析器签名
        self._dispatch("group_raw", payload)

    ConnectionState.parse_group_message_create = _raw
    ConnectionState.parse_group_at_message_create = _raw
