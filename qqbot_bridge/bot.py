from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from .batch import Pending, QuietBatcher
from .cloudlog import CloudLog, make_msg
from .config import Settings
from .group import GroupBridge, install_group_parsers
from .harnesses import dispatch, format_reply
from .screenshot import capture_screen, new_screenshot_path


LOG = logging.getLogger("qqbot_bridge")

# 单聊一条消息最多被动回复 4 次，超过就发不出去
C2C_MAX_CHUNKS = 4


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


async def _reply_message(listener, message, text: str, chunk_size: int) -> None:
    """被动回复：同一 msg_id 递增 msg_seq，别把后面的段落成主动消息（主动消息有月额度）。"""
    parts = _chunks(text, chunk_size)
    for idx, part in enumerate(parts, start=1):
        try:
            await message.reply(content=part, msg_seq=str(idx))
        except Exception:  # noqa: BLE001 - 被动回复失败才退回主动消息
            LOG.exception("被动回复失败（第 %d 段），改用主动消息", idx)
            await listener.send(_author_openid(message), part)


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
            # 群消息：群主每条都回、别人 @机器人 或 @群主 才回（group.py）
            self.group = GroupBridge(settings, self._send_group)
            # 单聊也攒着：安静 5 分钟再一起回（2026-12-14 用户要求，别一句一句回）
            self.c2c = QuietBatcher(
                settings.qq_batch_quiet,
                self._flush_c2c,
                max_wait=settings.qq_batch_max_wait,
            )

        async def _send_group(self, group_openid: str, msg_id: str, content: str, seq: int) -> None:
            await self.api.post_group_message(
                group_openid=group_openid,
                content=content,
                msg_id=msg_id,
                msg_seq=seq,
            )

        async def on_group_raw(self, payload):
            try:
                await self.group.on_event(payload)
            except Exception:  # noqa: BLE001 - 群消息出错不能把整个监听带掉
                LOG.exception("处理群消息失败")

        async def _flush_c2c(self, openid: str, items: list[Pending]) -> None:
            """攒够一批单聊消息：截一次屏，把所有句一起交给陪玩，只回一条。"""
            texts = [it.text for it in items if it.text]
            if not texts:
                return
            if len(texts) == 1:
                user_text = texts[0]
            else:
                user_text = (
                    f"（我连着发了 {len(texts)} 条，都还没等到你回，一起看）\n"
                    + "\n".join(texts)
                )
            message = items[-1].extra.get("message")
            if message is None:
                LOG.warning("单聊这批缺原消息，跳过回复（%d 条）", len(items))
                return
            async with self.busy:
                screenshot = new_screenshot_path(settings.screenshot_dir)
                try:
                    await asyncio.to_thread(
                        capture_screen,
                        screenshot,
                        max_width=settings.screenshot_max_width,
                        jpeg_quality=settings.screenshot_jpeg_quality,
                    )
                    LOG.info("已为本轮消息截取一次屏幕：%s", screenshot)
                    results = await asyncio.wait_for(
                        dispatch(settings, user_text, screenshot),
                        timeout=settings.qq_reply_timeout,
                    )
                    reply = format_reply(results)
                except asyncio.TimeoutError:
                    reply = "这轮处理超时了，我先停在这里；可以稍后重试。"
                except Exception as exc:  # noqa: BLE001
                    LOG.exception("处理 QQ 消息失败")
                    reply = f"处理失败：{exc}"
                await _reply_message(self, message, reply, settings.qq_chunk_size)
            LOG.info("单聊已回（攒了 %d 条）：%s", len(texts), reply[:60])

            if cloud.enabled:
                items_to_push = [make_msg("user", text) for text in texts]
                items_to_push.append(make_msg("assistant", reply))
                await asyncio.to_thread(_push_cloud, cloud, items_to_push)

        async def on_ready(self):
            LOG.info("QQ C2C 监听已启动；等待用户 %s 发消息", settings.qq_allowed_openid or "（未限制）")
            LOG.info(
                "QQ 群监听已启用：%s（群主每条都收，别人 @机器人/@群主 才收）",
                ("锁定 " + settings.qq_group_id) if settings.qq_group_id else "首次收到群消息时自动锁定",
            )
            if settings.qq_batch_quiet > 0:
                LOG.info(
                    "回复节奏：攒消息，安静 %d 秒后把这一串一起看、只回一条（QQBOT_BATCH_QUIET=0 可恢复每条都回）",
                    int(settings.qq_batch_quiet),
                )
            else:
                LOG.info("回复节奏：每条消息都回（QQBOT_BATCH_QUIET=0）")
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

        async def on_c2c_message_create(self, message: C2CMessage):
            author = _author_openid(message)
            if settings.qq_allowed_openid and author != settings.qq_allowed_openid:
                LOG.warning("忽略未授权 C2C 用户（openid 已隐藏）")
                return
            if not settings.qq_allowed_openid:
                LOG.info("收到消息，openid=%s（可写入 QQBOT_ALLOWED_OPENID 做白名单）", author)
            user_text = (getattr(message, "content", "") or "").strip()
            if not user_text:
                return

            item = Pending(
                who="先生",
                text=user_text,
                msg_id=str(getattr(message, "id", "") or ""),
                extra={"message": message},
            )
            if not self.c2c.enabled:
                await self._flush_c2c(author, [item])
                return
            n = self.c2c.add(author, item)
            LOG.info("单聊消息先攒着（这批第 %d 条），安静 %d 秒后再一起回：%s",
                     n, int(self.c2c.quiet), user_text[:60])

    Listener().run(appid=settings.qq_appid, secret=settings.qq_secret)
