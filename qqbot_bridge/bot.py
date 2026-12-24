from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import time
import urllib.request
from pathlib import Path

from .batch import Pending
from .cloudlog import CloudLog, make_msg
from .config import Settings
from .group import (
    GroupBridge,
    attachment_image_urls,
    download_image,
    install_group_parsers,
    save_image,
)
from .harnesses import dispatch, format_reply


LOG = logging.getLogger("qqbot_bridge")

# 单聊一条消息最多被动回复 4 次，超过就发不出去
C2C_MAX_CHUNKS = 4


def publish_chat_lite_image(settings: Settings, image_path: str, text: str = "") -> bool:
    """QQ 推图成功后，同时把图片消息写进陪玩聊天历史（网页 AI 聊天/安卓桌宠聊天页共用）。

    QQ 回传口和 chat-lite 历史是两条链路：只调 /push 发 QQ 时，安卓桌宠聊天页收不到。
    这里按 imagePath 追加一条 assistant 图片消息，聊天页走 /api/chat-artifact 回显并可点击放大。
    """
    path = str(image_path or "").strip()
    if not path:
        return False
    p = Path(path)
    if not p.is_file():
        LOG.warning("聊天图片同步跳过，文件不存在：%s", path)
        return False
    created = int(time.time() * 1000)
    msg = {
        "id": f"img-{created}-{hashlib.sha1(f'{path}-{created}'.encode('utf-8')).hexdigest()[:8]}",
        "role": "assistant",
        "text": str(text or ""),
        "imagePath": str(p.resolve()),
        "backend": "buddy",
        "createdAt": created,
        "kind": "image",
    }
    url = str(getattr(settings, "chat_lite_history_url", "") or "").strip()
    if not url:
        url = "http://127.0.0.1:8787/api/chat-lite/history"
    try:
        body = json.dumps({"messages": [msg]}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=5) as resp:
            resp.read()
        LOG.info("聊天图片已同步到陪玩聊天历史：%s（%s）", p.name, url)
        return True
    except Exception as exc:  # noqa: BLE001 - 同步失败不影响 QQ 发图
        LOG.warning("聊天图片同步到陪玩聊天历史失败（%s）：%s", p.name, exc)
        return False


def _chunks(text: str, size: int, limit: int = C2C_MAX_CHUNKS) -> list[str]:
    parts = [text[i : i + size] for i in range(0, len(text), size)]
    if len(parts) > limit:
        parts = parts[:limit]
        parts[-1] = parts[-1][: max(0, size - 20)].rstrip() + "\n…（后面还有，先说到这）"
    return parts or ["（空回复）"]


def _author_openid(message) -> str:
    author = getattr(message, "author", None)
    return str(
        getattr(author, "user_openid", None)
        or getattr(author, "id", None)
        or ""
    )


def c2c_image_urls(message, limit: int = 2) -> list[str]:
    """私聊消息 attachments 里的图片 URL（与群聊同样的 content_type/后缀判定）。"""
    return attachment_image_urls(getattr(message, "attachments", None) or [], limit=limit)


def save_private_image(settings: Settings, raw: bytes, msg_id: str, index: int) -> str:
    """私聊图片也落盘到 AI 记忆库（images/qqprivate），供 AI 回看/记记忆。"""
    return save_image(
        raw, settings.qq_private_image_dir, msg_id, index, label="私聊图片")


async def collect_c2c_images(settings: Settings, urls: list[str], msg_id: str
                             ) -> tuple[list[str], list[str]]:
    """下载私聊图片，返回 (base64 列表给模型看, 落盘路径列表)。"""
    images: list[str] = []
    paths: list[str] = []
    for index, url in enumerate(urls, start=1):
        raw = await asyncio.to_thread(download_image, url, "私聊图片")
        if not raw:
            continue
        images.append(base64.b64encode(raw).decode("ascii"))
        saved = await asyncio.to_thread(save_private_image, settings, raw, msg_id, index)
        if saved:
            paths.append(saved)
    return images, paths


async def _reply_message(listener, message, text: str, chunk_size: int, *,
                         seq_start: int = 1, max_parts: int = C2C_MAX_CHUNKS) -> None:
    """被动回复：同一 msg_id 递增 msg_seq，别把后面的段落成主动消息（主动消息有月额度）。"""
    parts = _chunks(text, chunk_size, limit=max_parts)
    msg_id = str(getattr(message, "id", "") or "")
    last_seq = seq_start - 1
    for idx, part in enumerate(parts, start=seq_start):
        last_seq = idx
        try:
            await message.reply(content=part, msg_seq=str(idx))
        except Exception:  # noqa: BLE001 - 被动回复失败才退回主动消息
            LOG.exception("被动回复失败（第 %d 段），改用主动消息", idx)
            await listener.send(_author_openid(message), part)
    if msg_id:
        seq_map = getattr(listener, "_c2c_seq", None)
        if isinstance(seq_map, dict):
            seq_map[msg_id] = max(int(seq_map.get(msg_id, 0)), last_seq)


async def send_group_image(api, group_openid: str, msg_id: str,
                           image_path: str, seq: int) -> None:
    """上传本机图片并用媒体消息（msg_type=7）发到群；msg_id 为空时发主动消息。"""
    path = Path(str(image_path or ""))
    if not path.is_file():
        raise RuntimeError(f"图片不存在：{path}")
    raw = path.read_bytes()
    if not raw:
        raise RuntimeError("图片是空文件")
    # QQ 群富媒体二进制直传上限 5MB；表情包远小于这个，超了宁可报错也别乱传。
    if len(raw) > 5 * 1024 * 1024:
        raise RuntimeError(f"图片太大（{len(raw)} 字节，QQ 二进制直传上限 5MB）")
    if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise RuntimeError(f"QQ 群图片只支持 png/jpg：{path.name}")
    from botpy.http import Route

    media = await api._http.request(
        Route("POST", "/v2/groups/{group_openid}/files", group_openid=group_openid),
        json={
            "file_type": 1,
            "file_name": path.name,
            "file_data": base64.b64encode(raw).decode("ascii"),
        },
    )
    file_info = str((media or {}).get("file_info") or "")
    if not file_info:
        raise RuntimeError(f"上传图片没拿到 file_info：{str(media)[:120]}")
    kwargs = {
        "group_openid": group_openid,
        "msg_type": 7,
        "media": {"file_info": file_info},
    }
    if msg_id:
        kwargs.update(msg_id=msg_id, msg_seq=seq)
    await api.post_group_message(**kwargs)


async def send_group_voice(api, group_openid: str, msg_id: str,
                           voice_path: str, seq: int) -> None:
    """上传 SILK 语音并用媒体消息（msg_type=7，file_type=3）发到群。"""
    path = Path(str(voice_path or ""))
    if not path.is_file():
        raise RuntimeError(f"语音文件不存在：{path}")
    if path.suffix.lower() != ".silk":
        raise RuntimeError(f"QQ 群语音只支持 silk：{path.name}")
    raw = path.read_bytes()
    if not raw:
        raise RuntimeError("语音是空文件")
    if len(raw) > 5 * 1024 * 1024:
        raise RuntimeError(f"语音太大（{len(raw)} 字节，QQ 群二进制直传上限 5MB）")
    from botpy.http import Route

    media = await api._http.request(
        Route("POST", "/v2/groups/{group_openid}/files", group_openid=group_openid),
        json={
            "file_type": 3,
            "file_name": path.name,
            "file_data": base64.b64encode(raw).decode("ascii"),
        },
    )
    file_info = str((media or {}).get("file_info") or "")
    if not file_info:
        raise RuntimeError(f"上传语音没拿到 file_info：{str(media)[:120]}")
    kwargs = {
        "group_openid": group_openid,
        "msg_type": 7,
        "media": {"file_info": file_info},
    }
    if msg_id:
        kwargs.update(msg_id=msg_id, msg_seq=seq)
    await api.post_group_message(**kwargs)


C2C_IMAGE_EXTS = (".png", ".jpg", ".jpeg")
# 单聊富媒体二进制直传上限 5M；超过走官方分片上传（upload_prepare + PUT + part_finish + 合并）。
C2C_DIRECT_UPLOAD_LIMIT = 5 * 1024 * 1024
C2C_MEDIA_HARD_LIMIT = 200 * 1024 * 1024


def media_file_type(path: Path, kind: str = "") -> int:
    """按扩展名/显式 kind 决定 QQ 富媒体 file_type：1 图片 2 视频 3 语音 4 文件。"""
    suffix = path.suffix.lower()
    if kind == "video":
        if suffix != ".mp4":
            raise RuntimeError(f"QQ 视频只支持 mp4：{path.name}")
        return 2
    if kind == "image":
        if suffix not in C2C_IMAGE_EXTS:
            raise RuntimeError(f"QQ 图片只支持 png/jpg：{path.name}")
        return 1
    if suffix == ".mp4":
        return 2
    if suffix in C2C_IMAGE_EXTS:
        return 1
    if suffix == ".silk":
        return 3
    return 4


async def _http_put_bytes(url: str, data: bytes) -> None:
    """把分片 PUT 到 upload_prepare 返回的预签名地址。"""
    import aiohttp

    timeout = aiohttp.ClientTimeout(total=120)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.put(url, data=data) as resp:
            text = await resp.text()
            if resp.status < 200 or resp.status >= 300:
                raise RuntimeError(f"分片上传失败 HTTP {resp.status}：{text[:180]}")


async def upload_c2c_media(api, openid: str, path: Path, *,
                           file_type: int | None = None,
                           put=None) -> str:
    """上传单聊富媒体，返回 file_info。

    <=5MB 走 file_data 直传；超过 5MB 走官方分片上传：
    upload_prepare → 分片 PUT → upload_part_finish → 携带 upload_id 调 files 合并。
    put 可注入（测试用）。
    """
    from botpy.http import Route

    path = Path(str(path or ""))
    if not path.is_file():
        raise RuntimeError(f"文件不存在：{path}")
    size = path.stat().st_size
    if size <= 0:
        raise RuntimeError("文件是空文件")
    if size > C2C_MEDIA_HARD_LIMIT:
        raise RuntimeError(f"文件太大（{size} 字节，QQ 富媒体硬上限 200MB）")
    if file_type is None:
        file_type = media_file_type(path)
    else:
        # 显式类型也按后缀校验，避免把非 mp4 标成视频。
        media_file_type(path, {1: "image", 2: "video"}.get(file_type, ""))

    if size <= C2C_DIRECT_UPLOAD_LIMIT:
        raw = path.read_bytes()
        media = await api._http.request(
            Route("POST", "/v2/users/{openid}/files", openid=openid),
            json={
                "file_type": file_type,
                "file_name": path.name,
                "file_data": base64.b64encode(raw).decode("ascii"),
            },
        )
        file_info = str((media or {}).get("file_info") or "")
        if not file_info:
            raise RuntimeError(f"上传文件没拿到 file_info：{str(media)[:120]}")
        return file_info

    md5 = hashlib.md5()
    sha1 = hashlib.sha1()
    with path.open("rb") as fh:
        md5_10m = hashlib.md5(fh.read(10002432)).hexdigest()
        fh.seek(0)
        while True:
            block = fh.read(1024 * 1024)
            if not block:
                break
            md5.update(block)
            sha1.update(block)
    prep = await api._http.request(
        Route("POST", "/v2/users/{openid}/upload_prepare", openid=openid),
        json={
            "file_type": file_type,
            "file_size": str(size),
            "file_name": path.name,
            "md5": md5.hexdigest(),
            "sha1": sha1.hexdigest(),
            "md5_10m": md5_10m,
        },
    )
    upload_id = str((prep or {}).get("upload_id") or "")
    parts = list((prep or {}).get("parts") or [])
    if not upload_id or not parts:
        raise RuntimeError(f"预上传没拿到 upload_id/parts：{str(prep)[:160]}")
    default_block = int((prep or {}).get("block_size") or 0) or C2C_DIRECT_UPLOAD_LIMIT
    put = put or _http_put_bytes
    offset = 0
    for part in sorted(parts, key=lambda p: int(p.get("index") or 0)):
        index = int(part.get("index") or 0)
        part_size = int(part.get("block_size") or default_block)
        with path.open("rb") as fh:
            fh.seek(offset)
            chunk = fh.read(part_size)
        if not chunk:
            raise RuntimeError(f"分片 {index} 读不到数据（offset={offset}）")
        presigned = str(part.get("presigned_url") or "")
        if not presigned:
            raise RuntimeError(f"分片 {index} 没有预签名地址")
        await put(presigned, chunk)
        await api._http.request(
            Route("POST", "/v2/users/{openid}/upload_part_finish", openid=openid),
            json={
                "upload_id": upload_id,
                "part_index": index,
                "block_size": str(len(chunk)),
                "md5": hashlib.md5(chunk).hexdigest(),
            },
        )
        offset += len(chunk)
    if offset != size:
        raise RuntimeError(f"分片合并大小对不上：{offset}/{size}")
    merged = await api._http.request(
        Route("POST", "/v2/users/{openid}/files", openid=openid),
        json={
            "file_type": file_type,
            "srv_send_msg": False,
            "file_name": path.name,
            "upload_id": upload_id,
        },
    )
    file_info = str((merged or {}).get("file_info") or "")
    if not file_info:
        raise RuntimeError(f"合并上传没拿到 file_info：{str(merged)[:160]}")
    return file_info


async def send_c2c_media(api, openid: str, path: Path, *,
                         file_type: int | None = None, put=None,
                         msg_id: str = "", msg_seq: int = 1) -> str:
    """上传并发送单聊富媒体（msg_type=7），返回 file_info。"""
    file_info = await upload_c2c_media(
        api, openid, path, file_type=file_type, put=put)
    kwargs = {
        "openid": openid,
        "msg_type": 7,
        "media": {"file_info": file_info},
    }
    if msg_id:
        kwargs.update(msg_id=msg_id, msg_seq=str(msg_seq))
    await api.post_c2c_message(**kwargs)
    return file_info


def _cloud(settings: Settings) -> CloudLog:
    return CloudLog(
        settings.cloud_url,
        settings.cloud_key,
        device="pc",
        ftp_host=settings.cloud_ftp_host,
        ftp_user=settings.cloud_ftp_user,
        ftp_pass=settings.cloud_ftp_pass,
        ftp_path=settings.cloud_ftp_path,
        log=lambda msg: LOG.info("%s", msg),
    )


def _push_cloud(cloud: CloudLog, items: list[dict]) -> None:
    """失败只记日志：聊天记录同步不能挡住 QQ 回复。"""
    try:
        count = cloud.push(items)
        LOG.info("云端已同步 %d 条（共 %d 条）", len(items), count)
    except Exception as exc:  # noqa: BLE001
        LOG.warning("云端同步失败：%s", exc)


def run(settings: Settings) -> None:
    try:
        import botpy
        from botpy.message import C2CMessage
    except ImportError as exc:
        raise RuntimeError(
            "缺少 QQ Bot SDK，请在 my_python/.venv 中安装 qq-botpy==1.2.1"
        ) from exc

    if not settings.qq_appid or not settings.qq_secret:
        raise RuntimeError(
            "未配置 QQBot 凭据。请在本机环境设置 QQBOT_APPID 和 QQBOT_SECRET，"
            "不要把 secret 粘贴到聊天里。"
        )

    cloud = _cloud(settings)
    install_group_parsers()

    class Listener(botpy.Client):
        def __init__(self):
            super().__init__(intents=botpy.Intents(public_messages=True))
            self.busy = asyncio.Lock()
            # 群消息：任何人说话都回（group.py，2026-12-18）；普通群消息攒 5 分钟再一起回
            self.group = GroupBridge(
                settings, self._send_group, self._send_group_image, self._send_group_voice)
            # 单聊不攒：收到就立刻处理（2026-12-15 用户要求「qq 私聊即时处理」）
            self._c2c_seq: dict[str, int] = {}   # msg_id 已用掉几个被动回复 msg_seq
            self._c2c_seen: dict[str, float] = {}  # msg_id 收到时间（被动回复 60 分钟窗口）
            self._push_runner = None
            self._selfcheck_task = None
            self._last_selfcheck_key = None

        async def _send_group(self, group_openid: str, msg_id: str, content: str, seq: int) -> None:
            if not msg_id:
                # 主动消息：不带 msg_id/msg_seq
                await self.api.post_group_message(
                    group_openid=group_openid,
                    content=content,
                )
                return
            await self.api.post_group_message(
                group_openid=group_openid,
                content=content,
                msg_id=msg_id,
                msg_seq=seq,
            )

        async def _send_group_image(self, group_openid: str, msg_id: str,
                                    image_path: str, seq: int) -> None:
            await send_group_image(self.api, group_openid, msg_id, image_path, seq)

        async def _send_group_voice(self, group_openid: str, msg_id: str,
                                    voice_path: str, seq: int) -> None:
            await send_group_voice(self.api, group_openid, msg_id, voice_path, seq)

        async def on_group_raw(self, payload):
            try:
                await self.group.on_event(payload)
            except Exception as exc:  # noqa: BLE001 - 群消息出错不能把整个监听带掉
                self.group.health.mark_exception("on_group_raw", exc)
                LOG.exception("处理群消息失败")

        async def _flush_c2c(self, openid: str, items: list[Pending]) -> None:
            """即时处理单聊消息：不截图，只把文字和用户发来的图片交给陪玩，只回一条。"""
            texts = [it.text for it in items if it.text]
            images: list[str] = []
            image_paths: list[str] = []
            for it in items:
                images.extend(it.extra.get("images") or [])
                image_paths.extend(it.extra.get("image_paths") or [])
            if not texts and not images:
                return
            if len(texts) == 1:
                user_text = texts[0]
            elif len(texts) > 1:
                user_text = (
                    f"（我连着发了 {len(texts)} 条，都还没等到你回，一起看）\n"
                    + "\n".join(texts)
                )
            else:
                user_text = "（发了一张图/表情，没配字）"
            prompt_text = user_text
            if image_paths:
                notes = "\n".join(f"〔图片已存盘：{path}〕" for path in image_paths)
                prompt_text += (
                    f"\n{notes}\n"
                    "（用户发的图片已保存到本机 AI 记忆库；查看图片或写长期记忆时直接用上面的路径）"
                )
            message = items[-1].extra.get("message")
            if message is None:
                LOG.warning("单聊这批缺原消息，跳过回复（%d 条）", len(items))
                return
            msg_id = str(getattr(message, "id", "") or "")
            reply_ctx = {"openid": openid, "msg_id": msg_id} if msg_id else {"openid": openid}
            async with self.busy:
                try:
                    # QQ 私聊不强制截图（2026-12-15 用户要求）；只要用户自己发的图
                    results = await asyncio.wait_for(
                        dispatch(settings, prompt_text, None, reply_ctx=reply_ctx,
                                 user_images=images),
                        timeout=settings.qq_reply_timeout,
                    )
                    reply = format_reply(results)
                except asyncio.TimeoutError:
                    reply = "这轮处理超时了，我先停在这里；可以稍后重试。"
                except Exception as exc:  # noqa: BLE001
                    LOG.exception("处理 QQ 消息失败")
                    reply = f"处理失败：{exc}"
                if reply.strip():
                    await _reply_message(self, message, reply, settings.qq_chunk_size)
                    LOG.info("单聊已回（%d 条）：%s", len(texts) or len(items), reply[:60])
                else:
                    LOG.info("单聊暂不回复（已派后台任务，完成后一次性回传）")

            if cloud.enabled:
                cloud_texts = [
                    it.text or ("[图片]" if (it.extra.get("images") or it.extra.get("image_paths")) else "")
                    for it in items
                ]
                items_to_push = [make_msg("user", text) for text in cloud_texts if text]
                if reply.strip():
                    items_to_push.append(make_msg("assistant", reply))
                if items_to_push:
                    await asyncio.to_thread(_push_cloud, cloud, items_to_push)

        async def _start_push_server(self) -> None:
            """起本地回传口：/push 收 game-buddy 异步结果，/health 给自检和监控页读。"""
            if self._push_runner is not None:
                return
            from aiohttp import web

            app = web.Application()
            app.router.add_post("/push", self._handle_push)
            app.router.add_get("/health", self._handle_health)
            app.router.add_get("/status", self._handle_health)
            runner = web.AppRunner(app, access_log=None)
            await runner.setup()
            site = web.TCPSite(runner, "127.0.0.1", settings.qq_push_port)
            try:
                await site.start()
            except OSError as exc:
                await runner.cleanup()
                self.group.health.set_push_server(False)
                LOG.error("QQ 回传口启动失败（端口 %s）：%s", settings.qq_push_port, exc)
                return
            self._push_runner = runner
            self.group.health.set_push_server(True)
            LOG.info("QQ 回传口已启动：http://127.0.0.1:%d/push（自检：/health）",
                     settings.qq_push_port)

        async def _handle_health(self, request):
            from aiohttp import web

            return web.json_response(self.group.health_snapshot())

        async def _selfcheck_loop(self) -> None:
            """每 60 秒跑一次群链路自检；状态变化才写日志，避免刷屏。"""
            while True:
                try:
                    snap = self.group.self_check()
                    key = (snap.get("status"), tuple(snap.get("warnings") or []))
                    if key != self._last_selfcheck_key:
                        if snap.get("status") == "ok":
                            LOG.info(
                                "群链路自检正常：群=%s，最近回复=%s，等待回传=%s，攒批=%s",
                                snap.get("groupOpenid") or "未锁定",
                                snap.get("lastReplyAt") or "无",
                                bool(snap.get("awaitingPush")),
                                snap.get("pendingMessages", 0),
                            )
                        else:
                            LOG.warning(
                                "群链路自检 %s：%s",
                                snap.get("status"),
                                "；".join(snap.get("warnings") or []) or "未知问题",
                            )
                        self._last_selfcheck_key = key
                except Exception:  # noqa: BLE001 - 自检失败不能带掉监听
                    LOG.exception("群链路自检失败")
                await asyncio.sleep(60)

        async def _handle_push(self, request):
            from aiohttp import web

            try:
                data = await request.json()
            except Exception:  # noqa: BLE001
                return web.json_response({"ok": False, "error": "bad json"}, status=400)
            if not isinstance(data, dict):
                return web.json_response({"ok": False, "error": "bad body"}, status=400)
            group_openid = str(data.get("group_openid") or "").strip()
            openid = str(data.get("openid") or "").strip()
            msg_id = str(data.get("msg_id") or "").strip()
            text = str(data.get("text") or "").strip()
            ja = str(data.get("ja") or "").strip()
            image_path = str(data.get("image_path") or "").strip()
            video_path = str(data.get("video_path") or "").strip()
            file_path = str(data.get("file_path") or "").strip()
            media_path = video_path or image_path or file_path
            media_kind = "video" if video_path else ("image" if image_path else "")
            if not openid and not group_openid:
                return web.json_response(
                    {"ok": False, "error": "openid/group_openid required"}, status=400)
            if not text and not media_path and not ja:
                return web.json_response(
                    {"ok": False, "error": "text or ja or image_path/video_path/file_path required"},
                    status=400)
            if group_openid:
                if media_path and not image_path:
                    return web.json_response(
                        {"ok": False, "error": "QQ 群目前只支持 image_path 图片"}, status=400)
                try:
                    if image_path:
                        result = await self.group.push_image(
                            group_openid, msg_id, image_path)
                        if result.get("ok") and not data.get("skip_chat_lite"):
                            await asyncio.to_thread(
                                publish_chat_lite_image, settings, image_path, text)
                    else:
                        voice_lines = [ja] if ja else None
                        result = await self.group.push_reply(
                            group_openid, msg_id, text, voice_lines=voice_lines)
                except Exception as exc:  # noqa: BLE001
                    LOG.exception("QQ 群异步回传失败")
                    return web.json_response({"ok": False, "error": str(exc)}, status=500)
                return web.json_response(result)
            if media_path:
                try:
                    result: dict = {}
                    if text:
                        result["text"] = await self._push_c2c(openid, msg_id, text)
                    result["media"] = await self._push_c2c_media(
                        openid, msg_id, media_path, media_kind)
                    result["ok"] = True
                    if media_kind != "video" and not data.get("skip_chat_lite"):
                        try:
                            is_image = media_kind == "image" or media_file_type(Path(media_path)) == 1
                        except Exception:  # noqa: BLE001
                            is_image = False
                        if is_image:
                            await asyncio.to_thread(
                                publish_chat_lite_image, settings, media_path, text)
                except Exception as exc:  # noqa: BLE001
                    LOG.exception("QQ 媒体回传失败")
                    return web.json_response({"ok": False, "error": str(exc)}, status=500)
                return web.json_response(result)
            try:
                result = await self._push_c2c(openid, msg_id, text)
            except Exception as exc:  # noqa: BLE001
                LOG.exception("QQ 异步回传失败")
                return web.json_response({"ok": False, "error": str(exc)}, status=500)
            return web.json_response(result)

        async def _push_c2c_media(self, openid: str, msg_id: str,
                                  media_path: str, kind: str = "") -> dict:
            """私聊回传视频/图片/文件：上传拿 file_info，再发 msg_type=7 媒体消息。"""
            if settings.qq_allowed_openid and openid != settings.qq_allowed_openid:
                raise RuntimeError("openid 不在白名单")
            path = Path(str(media_path or ""))
            if not path.is_file():
                raise RuntimeError(f"文件不存在：{path}")
            file_type = media_file_type(path, kind)
            file_info = await upload_c2c_media(
                self.api, openid, path, file_type=file_type)
            async with self.busy:
                if msg_id:
                    seen = float(self._c2c_seen.get(msg_id, 0.0))
                    used = int(self._c2c_seq.get(msg_id, 0))
                    remaining = max(0, C2C_MAX_CHUNKS - used)
                    fresh = not seen or (time.time() - seen) < 55 * 60
                    if remaining > 0 and fresh:
                        for idx in range(used + 1, C2C_MAX_CHUNKS + 1):
                            try:
                                await self.api.post_c2c_message(
                                    openid=openid, msg_type=7,
                                    media={"file_info": file_info},
                                    msg_id=msg_id, msg_seq=str(idx))
                            except Exception as exc:  # noqa: BLE001
                                msg = str(exc)
                                if "去重" in msg or "duplicate" in msg.lower():
                                    LOG.warning(
                                        "QQ 媒体回传 msg_seq %d 被去重，改用下一个序号（msg_id=%s）",
                                        idx, msg_id)
                                    continue
                                LOG.warning(
                                    "QQ 媒体被动回复失败（msg_seq=%d）：%s；改用主动消息",
                                    idx, exc)
                                break
                            self._c2c_seq[msg_id] = idx
                            LOG.info("QQ 媒体回传（被动回复，msg_seq=%d，%s）",
                                     idx, path.name)
                            return {"ok": True, "passive": True, "parts": 1,
                                    "media": path.name, "file_type": file_type}
                    LOG.warning("QQ 媒体被动回复额度/窗口用完，改发主动消息（msg_id=%s）", msg_id)
                await self.api.post_c2c_message(
                    openid=openid, msg_type=7, media={"file_info": file_info})
                LOG.info("QQ 媒体回传（主动消息，%s，file_type=%d）",
                         path.name, file_type)
                return {"ok": True, "passive": False, "parts": 1,
                        "media": path.name, "file_type": file_type}

        async def _push_c2c(self, openid: str, msg_id: str, text: str) -> dict:
            """异步任务结果回传：优先用原消息的被动回复额度，用完/过期才发主动消息。"""
            if settings.qq_allowed_openid and openid != settings.qq_allowed_openid:
                raise RuntimeError("openid 不在白名单")
            async with self.busy:
                if msg_id:
                    seen = float(self._c2c_seen.get(msg_id, 0.0))
                    used = int(self._c2c_seq.get(msg_id, 0))
                    remaining = max(0, C2C_MAX_CHUNKS - used)
                    fresh = not seen or (time.time() - seen) < 55 * 60
                    if remaining > 0 and fresh:
                        parts = _chunks(text, settings.qq_chunk_size, limit=remaining)
                        last = used
                        sent = 0
                        for idx, part in enumerate(parts, start=used + 1):
                            try:
                                await self.api.post_c2c_message(
                                    openid=openid, content=part,
                                    msg_id=msg_id, msg_seq=str(idx))
                            except Exception as exc:  # noqa: BLE001
                                msg = str(exc)
                                if "去重" in msg or "duplicate" in msg.lower():
                                    # 桥重启后本地 msg_seq 记账清零，原 seq 已被 QQ 用过：
                                    # 跳过这个序号接着用下一个，别把异步结果整条丢掉。
                                    LOG.warning("QQ 回传 msg_seq %d 被去重，改用下一个序号（msg_id=%s）",
                                                idx, msg_id)
                                    continue
                                raise
                            last = idx
                            sent += 1
                        if sent:
                            self._c2c_seq[msg_id] = last
                            LOG.info("QQ 回传（被动回复 %d 段，msg_seq %d..%d）",
                                     sent, used + 1, last)
                            return {"ok": True, "passive": True, "parts": sent}
                    LOG.warning("QQ 被动回复额度/窗口用完，改发主动消息（msg_id=%s）", msg_id)
                # 主动消息有月额度，只发一段
                part = _chunks(text, settings.qq_chunk_size, limit=1)[0]
                await self.api.post_c2c_message(openid=openid, content=part)
                LOG.info("QQ 回传（主动消息）：%s", part[:60])
                return {"ok": True, "passive": False, "parts": 1}

        async def on_ready(self):
            LOG.info("QQ C2C 监听已启动；等待用户 %s 发消息", settings.qq_allowed_openid or "（未限制）")
            LOG.info(
                "QQ 群监听已启用：%s（群里任何人说话都收）",
                ("锁定 " + self.group.group_openid)
                if self.group.group_openid else "首次收到群消息时自动锁定",
            )
            if settings.qq_batch_quiet > 0:
                LOG.info(
                    "回复节奏：单聊即时回；群消息攒 %d 秒后把这一串一起看、只回一条"
                    "（群主/@机器人/@群主点名消息%s；QQBOT_BATCH_QUIET=0 群消息每条都回）",
                    int(settings.qq_batch_quiet),
                    "不等窗口直接回" if settings.qq_batch_direct_now else "也等窗口",
                )
            else:
                LOG.info("回复节奏：单聊、群消息都每条即时回（QQBOT_BATCH_QUIET=0）")
            LOG.info(
                "群链路自检：GET http://127.0.0.1:%d/health（health.json=%s）",
                settings.qq_push_port, settings.qq_health_file,
            )
            if cloud.enabled:
                LOG.info("聊天记录同步：%s（FTP 兜底 %s）", settings.cloud_url, settings.cloud_ftp_host)
                try:
                    items = await asyncio.to_thread(cloud.fetch, 1)
                    LOG.info("云端可达，现有记录可用")
                    del items
                except Exception as exc:  # noqa: BLE001
                    LOG.warning("云端暂时读不到（不影响聊天）：%s", exc)
            else:
                LOG.info("未配置云端同步（QQBOT_CLOUD_URL / QQBOT_CLOUD_KEY）")
            await self._start_push_server()
            self.group.self_check()
            if self._selfcheck_task is None:
                self._selfcheck_task = asyncio.create_task(self._selfcheck_loop())

        async def on_c2c_message_create(self, message: C2CMessage):
            author = _author_openid(message)
            if settings.qq_allowed_openid and author != settings.qq_allowed_openid:
                LOG.warning("忽略未授权 C2C 用户（openid 已隐藏）")
                return
            if not settings.qq_allowed_openid:
                LOG.info("收到消息，openid=%s（可写入 QQBOT_ALLOWED_OPENID 做白名单）", author)
            user_text = (getattr(message, "content", "") or "").strip()
            msg_id = str(getattr(message, "id", "") or "")
            image_urls = c2c_image_urls(message) if settings.qq_private_images else []
            if not user_text and not image_urls:
                return

            if msg_id and msg_id not in self._c2c_seen:
                self._c2c_seen[msg_id] = time.time()
                self._c2c_seq.pop(msg_id, None)
                if len(self._c2c_seen) > 200:  # 只留两小时内的，别无限涨
                    cutoff = time.time() - 7200
                    self._c2c_seen = {k: v for k, v in self._c2c_seen.items() if v >= cutoff}
                    self._c2c_seq = {k: v for k, v in self._c2c_seq.items()
                                     if k in self._c2c_seen}
            images, image_paths = await collect_c2c_images(settings, image_urls, msg_id)
            if image_urls:
                LOG.info("私聊附带 %d 张图片：下载成功 %d 张", len(image_urls), len(images))
            item = Pending(
                who="先生",
                text=user_text,
                msg_id=msg_id,
                extra={
                    "message": message,
                    "images": images,
                    "image_paths": image_paths,
                },
            )
            # 单聊不攒，收到就处理
            await self._flush_c2c(author, [item])

    Listener().run(appid=settings.qq_appid, secret=settings.qq_secret)
