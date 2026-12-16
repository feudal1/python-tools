from __future__ import annotations

import asyncio
import base64
import json
import os
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .config import Settings


@dataclass(frozen=True)
class HarnessResult:
    name: str
    ok: bool
    text: str


def _clean_output(value: bytes | None, limit: int = 7000) -> str:
    text = (value or b"").decode("utf-8", "replace").strip()
    if len(text) > limit:
        return text[-limit:]
    return text


def _prompt(user_text: str, screenshot: Path | None) -> str:
    has_shot = screenshot is not None
    return (
        "你是 QQ 远程助手。用户通过 QQ 发来下面这句话；"
        + ("附件是当前桌面截图。\n" if has_shot else "这轮没有截图。\n")
        + "请结合"
        + ("截图和" if has_shot else "")
        + "当前工作区回答，先给结论，再给最少必要的操作建议。\n"
        "默认只分析和规划，不要修改文件、删除数据或启动外部服务；只有用户明确要求执行时才说明需要执行的步骤。\n\n"
        f"【用户消息】\n{user_text}"
        + (f"\n\n【截图文件】\n{screenshot}" if has_shot else "")
    )


async def _run(argv: list[str], *, cwd: Path, timeout: float) -> HarnessResult:
    label = argv[0]
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=os.environ.copy(),
        )
    except Exception as exc:
        return HarnessResult(label, False, f"启动失败：{exc}")
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return HarnessResult(label, False, f"超时（>{timeout:.0f}s）")
    text = _clean_output(out)
    if proc.returncode:
        detail = _clean_output(err) or text or f"退出码 {proc.returncode}"
        return HarnessResult(label, False, detail)
    return HarnessResult(label, True, text or "（没有文本输出）")


async def run_glm(settings: Settings, user_text: str, screenshot: Path | None) -> HarnessResult:
    if not settings.glm_cli.is_file():
        return HarnessResult("glm", False, f"找不到 ZCode/GLM CLI：{settings.glm_cli}")
    mode = settings.glm_mode if settings.allow_edit else "plan"
    argv = [
        "node",
        str(settings.glm_cli),
        "--prompt",
        _prompt(user_text, screenshot),
    ]
    if screenshot is not None:
        argv.extend(["--attach", str(screenshot)])
    argv.extend([
        "--cwd",
        str(settings.glm_cwd),
        "--mode",
        mode,
        "--no-color",
    ])
    result = await _run(argv, cwd=settings.glm_cwd, timeout=settings.glm_timeout)
    return HarnessResult("glm", result.ok, result.text)


async def run_codex(settings: Settings, user_text: str, screenshot: Path | None) -> HarnessResult:
    argv = [settings.codex_cli, "exec"]
    if screenshot is not None:
        argv.extend(["--image", str(screenshot)])
    argv.extend([
        "--cd",
        str(settings.codex_cwd),
        "--ephemeral",
        "--sandbox",
        settings.codex_sandbox,
        _prompt(user_text, screenshot),
    ])
    result = await _run(argv, cwd=settings.codex_cwd, timeout=settings.codex_timeout)
    return HarnessResult("codex", result.ok, result.text)


async def run_cursor(settings: Settings, user_text: str, screenshot: Path | None) -> HarnessResult:
    cli = settings.cursor_cli
    executable = cli if Path(cli).is_file() else shutil.which(cli)
    if not executable:
        return HarnessResult("cursor", False, f"找不到 Cursor Agent CLI：{cli}")
    argv = [
        executable,
        "--print",
        "--output-format",
        "text",
        "--mode",
        settings.cursor_mode,
        "--workspace",
        str(settings.cursor_cwd),
        "--trust",
        _prompt(user_text, screenshot),
    ]
    result = await _run(argv, cwd=settings.cursor_cwd, timeout=settings.cursor_timeout)
    return HarnessResult("cursor", result.ok, result.text)


async def run_buddy(settings: Settings, user_text: str, screenshot: Path | None,
                    reply_ctx: dict | None = None) -> HarnessResult:
    """QQ 消息直连 game-buddy 陪玩 AI（8797 /api/chat），附带桌面截图（截不到图就纯文本）。"""
    payload: dict = {"text": user_text, "source": "qq"}
    if reply_ctx:
        payload["reply_ctx"] = reply_ctx
    if screenshot is not None:
        try:
            payload["images"] = [base64.b64encode(screenshot.read_bytes()).decode("ascii")]
        except Exception:
            pass

    def _post() -> dict:
        req = urllib.request.Request(
            settings.buddy_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=settings.buddy_timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    try:
        result = await asyncio.to_thread(_post)
    except Exception as exc:
        return HarnessResult("buddy", False, f"连不上陪玩接口（陪玩可能没在跑）：{exc}")
    if not result.get("ok"):
        return HarnessResult("buddy", False, str(result.get("error") or "陪玩回复为空"))
    return HarnessResult("buddy", True, str(result.get("reply") or "（空回复）"))


async def dispatch(settings: Settings, user_text: str, screenshot: Path | None,
                   reply_ctx: dict | None = None) -> list[HarnessResult]:
    runners = {
        "buddy": run_buddy,
        "glm": run_glm,
        "codex": run_codex,
        "cursor": run_cursor,
    }
    selected = [name for name in settings.harnesses if name in runners]
    if not selected:
        return [HarnessResult("dispatcher", False, "QQBOT_HARNESSES 没有可用后端")]

    async def _call(name: str) -> HarnessResult:
        if name == "buddy":
            return await run_buddy(settings, user_text, screenshot, reply_ctx)
        return await runners[name](settings, user_text, screenshot)

    results = await asyncio.gather(*(_call(name) for name in selected))
    return list(results)


def format_reply(results: list[HarnessResult], *, max_chars: int = 6000) -> str:
    chunks: list[str] = []
    for result in results:
        title = {"glm": "GLM/ZCode", "buddy": "AI陪玩"}.get(result.name, result.name.upper())
        state = "完成" if result.ok else "失败"
        chunks.append(f"【{title}｜{state}】\n{result.text}")
    text = "\n\n".join(chunks)
    if len(text) > max_chars:
        text = text[: max_chars - 40].rstrip() + "\n…（回复已截短）"
    return text
