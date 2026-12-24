from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
import urllib.request
from pathlib import Path

from .cloudlog import CloudLog, render_html
from .config import Settings, load_local_env
from .harnesses import _buddy_health_url, dispatch, format_reply
from .health import format_selfcheck, load_health
from .screenshot import capture_screen, new_screenshot_path


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _probe_json(url: str, timeout: float = 2.0) -> dict | None:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with _OPENER.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def _cloud(settings: Settings) -> CloudLog:
    return CloudLog(
        settings.cloud_url,
        settings.cloud_key,
        device="pc",
        ftp_host=settings.cloud_ftp_host,
        ftp_user=settings.cloud_ftp_user,
        ftp_pass=settings.cloud_ftp_pass,
        ftp_path=settings.cloud_ftp_path,
    )


def doctor(settings: Settings) -> int:
    print("QQBot bridge 检查")
    print(f"  QQ AppID: {'已配置' if settings.qq_appid else '未配置'}")
    print(f"  QQ Secret: {'已配置' if settings.qq_secret else '未配置'}")
    print(f"  后端: {', '.join(settings.harnesses) or '未配置'}")
    print(f"  AI陪玩接口: {settings.buddy_url}")
    print(f"  GLM/ZCode: {'可用' if settings.glm_cli.is_file() else '找不到 CLI'}")
    print(f"  Codex: {settings.codex_cli}")
    print(f"  截图目录: {settings.screenshot_dir}")
    if settings.cloud_url and settings.cloud_key:
        print(f"  聊天记录云同步: {settings.cloud_url}（FTP 兜底 {settings.cloud_ftp_host}）")
    else:
        print("  聊天记录云同步: 未配置（QQBOT_CLOUD_URL / QQBOT_CLOUD_KEY）")
    print(f"  QQ 群: {'锁定 ' + settings.qq_group_id if settings.qq_group_id else '首次收到群消息自动锁定'}")
    print(f"  群主 openid: {', '.join(settings.qq_group_owner_openids) or '按 member_role=owner 自动认'}")
    print(f"  群状态文件: {settings.qq_group_state}")
    print(f"  群健康自检文件: {settings.qq_health_file}")
    print(f"  群兜底模型口: {settings.qq_plain_url}")
    if settings.qq_batch_quiet > 0:
        direct = (
            "群主/@机器人/@群主点名不等窗口立即回"
            if settings.qq_batch_direct_now else "所有群消息都等安静窗口"
        )
        print(f"  回复节奏: 私聊每条即时回；{direct}；其它群友安静 "
              f"{int(settings.qq_batch_quiet)} 秒后合并回一条")
    else:
        print("  回复节奏: 私聊、群消息都每条即时回（QQBOT_BATCH_QUIET=0）")
    print(f"  私聊异步回传口: http://127.0.0.1:{settings.qq_push_port}/push"
          "（game-buddy 的 qq_push_url 要一致）")
    print(f"  群链路健康口: http://127.0.0.1:{settings.qq_push_port}/health"
          "（自检命令: python -m qqbot_bridge selfcheck）")
    print(f"  群语音消息: {'开' if settings.qq_group_voice else '关'}"
          f"（{'语音+中文文字' if settings.qq_group_voice_text else '只发语音'}"
          f"，TTS={settings.qq_tts_url or '读 game-buddy config'}，"
          f"目录={settings.qq_voice_dir}）")
    try:
        import botpy  # noqa: F401
        print("  QQ Bot SDK: 已安装")
    except ImportError:
        print("  QQ Bot SDK: 未安装")
    return 0 if settings.qq_appid and settings.qq_secret else 2


async def dry_run(settings: Settings, text: str) -> int:
    screenshot = new_screenshot_path(settings.screenshot_dir)
    capture_screen(
        screenshot,
        max_width=settings.screenshot_max_width,
        jpeg_quality=settings.screenshot_jpeg_quality,
    )
    print(f"截图：{screenshot}")
    results = await dispatch(settings, text, screenshot)
    print(format_reply(results))
    return 0 if any(item.ok for item in results) else 1


def selfcheck(settings: Settings) -> int:
    """群消息收发链路自检：优先读 8795 /health，失败退回 health.json。"""
    url = f"http://127.0.0.1:{settings.qq_push_port}/health"
    live = _probe_json(url)
    if live is not None:
        snapshot = live
        source = url
    else:
        snapshot = load_health(settings.qq_health_file)
        source = str(settings.qq_health_file)
        if snapshot:
            snapshot = dict(snapshot)
            warnings = list(snapshot.get("warnings") or [])
            msg = f"回传口 {url} 不可达（进程可能没在跑/没监听）"
            if msg not in warnings:
                warnings.insert(0, msg)
            snapshot["warnings"] = warnings
            snapshot["status"] = "error"
            snapshot["ok"] = False
        else:
            print(f"群链路自检失败：{url} 不可达，且没有健康记录 {settings.qq_health_file}")
            return 1
    print(f"数据来源：{source}")
    print(format_selfcheck(snapshot))
    buddy_ok = _probe_json(_buddy_health_url(settings)) is not None
    print(f"陪玩 8797：{'在线' if buddy_ok else '不在线（收到消息会经 chat-proxy 自动拉起）'}")
    status = str(snapshot.get("status") or "unknown")
    return 0 if status == "ok" else (2 if status == "warn" else 1)


def history(settings: Settings, limit: int, html_path: str) -> int:
    cloud = _cloud(settings)
    if not cloud.enabled:
        print("未配置云同步：在 python-tools/.env 写 QQBOT_CLOUD_URL / QQBOT_CLOUD_KEY", file=sys.stderr)
        return 2
    try:
        items, source = cloud.read(limit)
    except Exception as exc:  # noqa: BLE001
        print(f"读取失败：{exc}", file=sys.stderr)
        return 1
    print(f"来源 {source}，最近 {len(items)} 条：\n")
    for m in items:
        ts = int(m.get("ts") or 0) / 1000
        stamp = time.strftime("%m-%d %H:%M", time.localtime(ts)) if ts else "--"
        who = ("我" if m.get("role") == "assistant" else "先生") + (
            "·电脑" if m.get("device") == "pc" else ("·手机" if m.get("device") == "phone" else "")
        )
        text = str(m.get("text") or "").replace("\n", " ")
        print(f"[{stamp}] {who}: {text}")
    if html_path:
        out = Path(html_path).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(items, "QQ 聊天记录（本地导出）"), encoding="utf-8")
        print(f"\nHTML 已写入 {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    load_local_env()
    parser = argparse.ArgumentParser(description="QQ C2C → 截图 → GLM/Codex harness bridge")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="检查本地配置和依赖")
    sub.add_parser("selfcheck", help="检查 QQ 群消息收发链路健康状态（读 8795 /health 与 health.json）")
    dry = sub.add_parser("dry-run", help="不连接 QQ，截屏并测试 harness")
    dry.add_argument("text")
    sub.add_parser("start", help="启动 QQ C2C 监听")
    hist = sub.add_parser("history", help="读云端聊天记录（HTTP 不通自动走 FTP）")
    hist.add_argument("--limit", type=int, default=100)
    hist.add_argument("--html", default="", help="另存成本地 HTML 页面")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    if args.command == "doctor":
        return doctor(settings)
    if args.command == "selfcheck":
        return selfcheck(settings)
    if args.command == "dry-run":
        return asyncio.run(dry_run(settings, args.text))
    if args.command == "history":
        return history(settings, max(1, args.limit), args.html)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from .bot import run

    try:
        run(settings)
    except KeyboardInterrupt:
        return 130
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
