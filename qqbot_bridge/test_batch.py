import asyncio
import os
import types
import unittest
from pathlib import Path
from unittest import mock

from qqbot_bridge.batch import Pending, QuietBatcher
from qqbot_bridge.bot import _chunks, C2C_MAX_CHUNKS, _reply_message
from qqbot_bridge.config import Settings
from qqbot_bridge.harnesses import _prompt, _buddy_health_url, _buddy_start_url


class SettingsDefaultsTests(unittest.TestCase):
    def test_default_group_batch_quiet_is_300_seconds(self):
        """2026-12-23 用户改回：普通群消息攒批安静窗口默认 300 秒；点名消息仍直接回。"""
        env = os.environ.copy()
        env.pop("QQBOT_BATCH_QUIET", None)
        env.pop("QQBOT_BATCH_DIRECT_NOW", None)
        with mock.patch.dict(os.environ, env, clear=True):
            cfg = Settings.from_env()
        self.assertEqual(cfg.qq_batch_quiet, 300.0)
        self.assertTrue(cfg.qq_batch_direct_now)


class QuietBatcherTests(unittest.TestCase):
    def test_disabled_when_quiet_is_zero(self):
        batcher = QuietBatcher(0, lambda key, items: asyncio.sleep(0))
        self.assertFalse(batcher.enabled)

    def test_quiet_window_flushes_once_with_all_items(self):
        flushed: list[tuple[str, list[Pending]]] = []

        async def flush(key, items):
            flushed.append((key, items))

        async def scenario():
            batcher = QuietBatcher(0.2, flush)
            try:
                batcher.add("g1", Pending("我", "一", "m1"))
                await asyncio.sleep(0.1)
                batcher.add("g1", Pending("我", "二", "m2"))
                self.assertEqual(batcher.count("g1"), 2)
                await asyncio.sleep(0.1)
                self.assertEqual(flushed, [], "安静时间还没到")
                await asyncio.sleep(0.6)
            finally:
                batcher.stop()

        asyncio.run(scenario())
        self.assertEqual(len(flushed), 1)
        key, items = flushed[0]
        self.assertEqual(key, "g1")
        self.assertEqual([i.text for i in items], ["一", "二"])
        self.assertEqual(items[-1].msg_id, "m2")

    def test_touch_extends_the_wait(self):
        flushed: list[str] = []

        async def flush(key, items):
            flushed.append(key)

        async def scenario():
            batcher = QuietBatcher(0.25, flush)
            try:
                batcher.add("g1", Pending("我", "一", "m1"))
                await asyncio.sleep(0.15)
                batcher.touch("g1")  # 别人插话
                await asyncio.sleep(0.15)
                self.assertEqual(flushed, [], "插话后要重新计时")
                await asyncio.sleep(0.6)
            finally:
                batcher.stop()

        asyncio.run(scenario())
        self.assertEqual(flushed, ["g1"])

    def test_flush_failure_does_not_leak(self):
        calls: list[int] = []

        async def flush(key, items):
            calls.append(len(items))
            raise RuntimeError("boom")

        async def scenario():
            batcher = QuietBatcher(0.1, flush)
            try:
                batcher.add("g1", Pending("我", "一", "m1"))
                await asyncio.sleep(0.5)
            finally:
                batcher.stop()

        asyncio.run(scenario())
        self.assertEqual(calls, [1])


class PromptTests(unittest.TestCase):
    def test_prompt_without_screenshot_says_so(self):
        text = _prompt("在吗", None)
        self.assertIn("这轮没有截图", text)
        self.assertNotIn("【截图文件】", text)

    def test_prompt_with_screenshot_attaches_path(self):
        text = _prompt("在吗", Path("shot.jpg"))
        self.assertIn("附件是当前桌面截图", text)
        self.assertIn("【截图文件】\nshot.jpg", text)


class ChunkTests(unittest.TestCase):
    def test_chunks_capped_for_one_passive_message(self):
        parts = _chunks("字" * 5000, 1000)
        self.assertEqual(len(parts), C2C_MAX_CHUNKS)
        self.assertTrue(parts[-1].endswith("先说到这）"))

    def test_empty_still_replies(self):
        self.assertEqual(_chunks("", 100), ["（空回复）"])


class BuddyEnsureUrlTests(unittest.TestCase):
    def test_health_and_start_urls_derive_from_settings(self):
        settings = types.SimpleNamespace(
            buddy_url="http://127.0.0.1:8797/api/chat",
            qq_plain_url="http://127.0.0.1:8787/api/chat",
        )
        self.assertEqual(_buddy_health_url(settings), "http://127.0.0.1:8797/api/idle-cam")
        self.assertEqual(_buddy_start_url(settings), "http://127.0.0.1:8787/api/game-buddy/start")


class ReplySeqTests(unittest.TestCase):
    def test_reply_tracks_used_msg_seq_for_async_push(self):
        class Message:
            id = "m1"

            def __init__(self):
                self.author = types.SimpleNamespace(user_openid="u1")
                self.sent = []

            async def reply(self, content, msg_seq=None):
                self.sent.append((content, msg_seq))

        class Listener:
            _c2c_seq = {}

            async def send(self, *args):
                pass

        listener = Listener()
        msg = Message()

        async def scenario():
            await _reply_message(listener, msg, "x" * 250, 100)
            self.assertEqual(len(msg.sent), 3)
            self.assertEqual(listener._c2c_seq["m1"], 3)
            # 异步结果回传从 4 开始（同一 msg_id 最多 4 次被动回复）
            await _reply_message(listener, msg, "补充", 100, seq_start=4, max_parts=1)
            self.assertEqual(listener._c2c_seq["m1"], 4)

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
