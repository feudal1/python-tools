from __future__ import annotations

import base64
import json
import logging
import time
import urllib.request
from pathlib import Path

from qqbot_bridge.screenshot import capture_screen, new_screenshot_path

from .config import Settings
from .wecom import WeCom, WeComError

LOG = logging.getLogger("wxwork_bridge")

# sync_msg origin：3=微信客户发的消息，4=系统事件，5=接待人员发的
ORIGIN_CUSTOMER = 3


def _chunks(text: str, size: int) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)] or ["（空回复）"]


class State:
    def __init__(self, path: Path):
        self.path = path
        self.cursor = ""
        self.seen: list[str] = []
        self.drained = False
        self.load()

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.cursor = str(data.get("cursor") or "")
            self.seen = list(data.get("seen") or [])[-200:]
            self.drained = bool(data.get("drained"))
        except Exception:
            pass

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(
                    {"cursor": self.cursor, "seen": self.seen[-200:], "drained": self.drained},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except Exception:
            LOG.exception("写状态文件失败")


def ask_buddy(settings: Settings, text: str) -> str:
    """截屏 + 发陪玩 8797，返回中文回复。"""
    screenshot = new_screenshot_path(settings.screenshot_dir)
    capture_screen(
        screenshot,
        max_width=settings.screenshot_max_width,
        jpeg_quality=settings.screenshot_jpeg_quality,
    )
    payload: dict = {"text": text, "source": "wechat"}
    try:
        payload["images"] = [base64.b64encode(screenshot.read_bytes()).decode("ascii")]
    except Exception:
        pass
    req = urllib.request.Request(
        settings.buddy_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=settings.buddy_timeout) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return f"连不上陪玩接口（陪玩可能没在跑，开个游戏或手动启动 game-buddy 再试）：{exc}"
    if not result.get("ok"):
        return f"陪玩那边出问题了：{result.get('error') or '回复为空'}"
    return str(result.get("reply") or "（空回复）")


def resolve_kfid(wecom: WeCom, settings: Settings) -> str:
    if settings.open_kfid:
        return settings.open_kfid
    accounts = wecom.kf_accounts()
    if len(accounts) == 1:
        kfid = str(accounts[0].get("open_kfid") or "")
        LOG.info("自动选中唯一的客服账号：%s（%s）", accounts[0].get("name"), kfid)
        return kfid
    names = ", ".join(f"{a.get('name')}={a.get('open_kfid')}" for a in accounts) or "（一个都没有）"
    raise WeComError(f"无法确定客服账号，请在 .env 配 WXWORK_KFID。现有账号：{names}")


def handle_text_message(wecom: WeCom, settings: Settings, kfid: str, msg: dict) -> None:
    external_userid = str(msg.get("external_userid") or "")
    text = str((msg.get("text") or {}).get("content") or "").strip()
    if not external_userid or not text:
        return
    if settings.external_userid and external_userid != settings.external_userid:
        LOG.warning("忽略非授权客户的消息（external_userid 不符）")
        return
    LOG.info("收到微信消息：%s", text[:80])
    reply = ask_buddy(settings, text)
    for part in _chunks(reply, settings.chunk_size):
        wecom.send_text(external_userid, kfid, part)
    LOG.info("已回复 %d 字", len(reply))


def run(settings: Settings) -> None:
    if not settings.corpid or not settings.secret:
        raise RuntimeError("未配置 WXWORK_CORPID / WXWORK_SECRET，请写进 python-tools/.env")
    wecom = WeCom(settings.corpid, settings.secret)
    kfid = resolve_kfid(wecom, settings)
    state = State(settings.state_file)
    LOG.info("微信客服桥已启动：kfid=%s，每 %.0f 秒轮询", kfid, settings.poll_interval)
    if not settings.external_userid:
        LOG.warning("未配置 WXWORK_EXTERNAL_USERID，任何客户的消息都会触发回复（建议首次收到后锁定）")

    while True:
        try:
            result = wecom.sync_msg(state.cursor, kfid)
            messages = list(result.get("msg_list") or [])
            next_cursor = str(result.get("next_cursor") or "")
            fresh: list[dict] = []
            for msg in messages:
                msgid = str(msg.get("msgid") or "")
                if msgid and msgid in state.seen:
                    continue
                if msgid:
                    state.seen.append(msgid)
                fresh.append(msg)
            if next_cursor:
                state.cursor = next_cursor

            if not state.drained:
                # 首次启动：静默吃掉历史积压，不回复三天前的旧消息
                state.drained = True
                if fresh:
                    LOG.info("首次运行，跳过 %d 条历史消息", len(fresh))
                state.save()
            else:
                for msg in fresh:
                    if int(msg.get("origin") or 0) != ORIGIN_CUSTOMER:
                        continue
                    msgtype = str(msg.get("msgtype") or "")
                    if msgtype == "text":
                        handle_text_message(wecom, settings, kfid, msg)
                    elif msgtype == "event":
                        continue
                    else:
                        external_userid = str(msg.get("external_userid") or "")
                        if external_userid and (not settings.external_userid or external_userid == settings.external_userid):
                            try:
                                wecom.send_text(external_userid, kfid, f"（{msgtype} 类消息我暂时看不懂，打字跟我说吧）")
                            except Exception:
                                LOG.exception("回复不支持提示失败")
                state.save()

            if result.get("has_more"):
                continue  # 还有积压，立刻再拉
        except WeComError as exc:
            LOG.error("企业微信接口错误：%s", exc)
        except Exception:
            LOG.exception("轮询循环异常")
        time.sleep(settings.poll_interval)
