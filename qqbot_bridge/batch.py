"""攒消息再回：等一段时间没人说话，把这段上下文一起读了一起回（2026-12-14 用户需求）。

用户原话：「我的 qq 群消息和普通消息，ai 陪玩不要每句话都回复，
要等 5 分钟不说话了，上下文一起读一下再一起回复。」
2026-12-15 用户又定：「我的陪玩ai qq私聊即时处理就行了」——
所以现在只有**群消息**走这个攒批（group.py），单聊在 bot.py 里每条即时处理。

做法：每条该回的消息先丢进 ``QuietBatcher``，安静满 ``quiet`` 秒（默认 300）才把这一串
一起交给回调，只回一条。期间只要又有人说话（哪怕是不用回的人），计时就重新开始，
让 AI 听到整段对话再开口。

QQ 被动回复的有效期：群聊 / 单聊都是 60 分钟（2026-11-17 起），一条消息最多回 4~5 次；
回复时锚在**这批里最新那条**的 ``msg_id`` 上，所以攒多久都不会过期。
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

LOG = logging.getLogger("qqbot_bridge")


@dataclass
class Pending:
    """一条攒着没回的消息。"""

    who: str
    text: str
    msg_id: str
    ts: float = field(default_factory=time.time)
    extra: dict[str, Any] = field(default_factory=dict)


Flush = Callable[[str, list[Pending]], Awaitable[None]]


class QuietBatcher:
    """按会话 key 攒消息，安静够久才 flush 一次。"""

    def __init__(
        self,
        quiet_seconds: float,
        flush: Flush,
        *,
        tick: float | None = None,
        max_wait: float = 0.0,
    ) -> None:
        self.quiet = max(0.0, float(quiet_seconds or 0))
        self._flush = flush
        # 检查间隔：安静 300 秒时每 2 秒看一眼就够；小测试里自动变细
        self._tick = max(0.02, min(10.0, float(tick) if tick else min(2.0, max(0.05, self.quiet / 4))))
        self._max_wait = max(0.0, float(max_wait or 0))
        self._items: dict[str, list[Pending]] = {}
        self._last: dict[str, float] = {}
        self._first: dict[str, float] = {}
        self._tasks: set[asyncio.Task] = set()
        self._loop_task: asyncio.Task | None = None
        self._stopped = False

    @property
    def enabled(self) -> bool:
        return self.quiet > 0

    # ---------------- 入队 ----------------

    def add(self, key: str, item: Pending, *, immediate: bool = False) -> int:
        """收下一条；返回这个会话攒了几条。

        ``immediate=True`` 用于群主/@机器人/@群主这类点名消息：不等安静窗口，
        下一轮定时检查（最多 _tick 秒）就把已攒的这批一起交给回调，
        同一 _tick 内连发的几条仍会自然合并。
        """
        self._items.setdefault(key, []).append(item)
        now = time.monotonic()
        self._last[key] = now - self.quiet if immediate else now
        self._first.setdefault(key, now)
        self._ensure_loop()
        return len(self._items[key])

    def touch(self, key: str) -> None:
        """有人说话但不用回：只把计时往后推（攒着的那批等大家说完再回）。"""
        if self._items.get(key):
            self._last[key] = time.monotonic()

    def count(self, key: str) -> int:
        return len(self._items.get(key) or [])

    def pending_snapshot(self) -> dict:
        """给群链路自检用：当前攒了几批/几条、最老的一条等了多久。"""
        now = time.monotonic()
        batches = 0
        messages = 0
        oldest = 0.0
        for key, items in self._items.items():
            if not items:
                continue
            batches += 1
            messages += len(items)
            first = self._first.get(key)
            if first is not None:
                oldest = max(oldest, now - first)
        return {"batches": batches, "messages": messages, "oldest_sec": oldest}

    def drop(self, key: str) -> list[Pending]:
        self._last.pop(key, None)
        self._first.pop(key, None)
        return self._items.pop(key, None) or []

    # ---------------- 出队 ----------------

    async def flush_now(self, key: str) -> None:
        items = self.drop(key)
        if items:
            await self._flush(key, items)

    def stop(self) -> None:
        self._stopped = True
        task = self._loop_task
        if task is not None and not task.done():
            task.cancel()
        self._loop_task = None

    def _ensure_loop(self) -> None:
        if self._stopped:
            return
        if self._loop_task is not None and not self._loop_task.done():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:  # 没有事件循环（单测里同步调 add）就不用起定时器
            return
        self._loop_task = loop.create_task(self._watch())

    async def _watch(self) -> None:
        while not self._stopped:
            await asyncio.sleep(self._tick)
            now = time.monotonic()
            ready: list[str] = []
            for key, last in list(self._last.items()):
                if not self._items.get(key):
                    continue
                waited = now - last
                total = now - self._first.get(key, last)
                if waited >= self.quiet or (self._max_wait and total >= self._max_wait):
                    ready.append(key)
            for key in ready:
                items = self.drop(key)
                if not items:
                    continue
                task = asyncio.get_running_loop().create_task(self._guard(key, items))
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)

    async def _guard(self, key: str, items: list[Pending]) -> None:
        try:
            await self._flush(key, items)
        except Exception:  # noqa: BLE001 - 一批回失败不能把监听带掉
            LOG.exception("攒着的消息回复失败（%s，%d 条）", key, len(items))
