import asyncio
import dataclasses
import tempfile
import time
import unittest
from pathlib import Path

from qqbot_bridge.batch import Pending, QuietBatcher
from qqbot_bridge.config import Settings
from qqbot_bridge.group import GroupBridge
from qqbot_bridge.health import GroupHealth, format_selfcheck, load_health

GROUP = "GROUPOPENIDAAA"


def group_payload(mid="m1", content="hello", role="member", member="MEMBER1"):
    return {
        "t": "GROUP_MESSAGE_CREATE",
        "d": {
            "id": mid,
            "content": content,
            "group_openid": GROUP,
            "timestamp": "",
            "author": {
                "member_openid": member,
                "member_role": role,
                "member_nickname": "小明",
                "bot": False,
            },
            "mentions": [],
            "attachments": [],
        },
    }


def group_settings(tmp: str) -> Settings:
    return dataclasses.replace(
        Settings.from_env(),
        qq_group_id="",
        qq_group_owner_openids=(),
        qq_group_context=3,
        qq_group_max_age=600.0,
        qq_group_images=False,
        qq_group_state=Path(tmp) / "state.json",
        qq_health_file=Path(tmp) / "health.json",
        qq_group_profiles=False,
        qq_chunk_size=200,
        qq_batch_quiet=0.0,
        qq_batch_max_wait=0.0,
    )


class HealthStateTests(unittest.TestCase):
    def test_inbound_reply_and_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000.0]
            health = GroupHealth(
                Path(tmp) / "health.json", group_openid=GROUP,
                quiet_sec=300.0, direct_now=True, now=lambda: now[0],
            )
            health.set_push_server(True)
            health.mark_inbound("owner", direct=True)
            now[0] += 5
            snap = health.snapshot()
            self.assertEqual(snap["status"], "ok")
            self.assertTrue(snap["lastInboundDirect"])
            self.assertGreater(snap["unansweredSec"], 0)
            health.mark_reply(True, parts=1, latency_ms=1200)
            snap = health.snapshot()
            self.assertEqual(snap["unansweredSec"], 0.0)
            self.assertTrue(snap["lastReplyOk"])
            self.assertEqual(snap["lastReplyParts"], 1)
            self.assertEqual(snap["lastReplyLatencyMs"], 1200)
            saved = load_health(Path(tmp) / "health.json")
            self.assertEqual(saved["groupOpenid"], GROUP)
            self.assertEqual(saved["lastReplyOk"], True)

    def test_reply_failure_warns_until_next_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            health = GroupHealth(Path(tmp) / "health.json", now=lambda: 1000.0)
            health.set_push_server(True)
            health.mark_inbound("member", direct=False)
            health.mark_reply(False, error="boom")
            health.mark_reply(False, error="boom2")
            snap = health.self_check()
            self.assertEqual(snap["status"], "warn")
            self.assertEqual(snap["consecutiveReplyFailures"], 2)
            self.assertTrue(any("连续失败 2 次" in w for w in snap["warnings"]))
            health.mark_reply(True, parts=1)
            snap = health.self_check()
            self.assertEqual(snap["status"], "ok")
            self.assertEqual(snap["warnings"], [])

    def test_direct_message_timeout_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000.0]
            health = GroupHealth(
                Path(tmp) / "health.json", quiet_sec=300.0,
                direct_now=True, now=lambda: now[0],
            )
            health.set_push_server(True)
            health.mark_inbound("owner", direct=True)
            now[0] += 100
            self.assertEqual(health.self_check()["status"], "ok")
            now[0] += 100  # 200s > 180s grace
            snap = health.self_check()
            self.assertEqual(snap["status"], "warn")
            self.assertTrue(any("点名消息" in w for w in snap["warnings"]))

    def test_member_message_waits_quiet_plus_grace(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000.0]
            health = GroupHealth(
                Path(tmp) / "health.json", quiet_sec=300.0,
                direct_now=True, now=lambda: now[0],
            )
            health.set_push_server(True)
            health.mark_inbound("member", direct=False)
            now[0] += 400  # 安静 300 秒 + 余量内
            self.assertEqual(health.self_check()["status"], "ok")
            now[0] += 100  # 500 > 300 + 180
            snap = health.self_check()
            self.assertEqual(snap["status"], "warn")
            self.assertTrue(any("普通群消息" in w for w in snap["warnings"]))

    def test_deferred_awaiting_push_then_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = [1000.0]
            health = GroupHealth(Path(tmp) / "health.json", now=lambda: now[0])
            health.set_push_server(True)
            health.mark_inbound("owner", direct=True)
            health.mark_deferred()
            snap = health.snapshot()
            self.assertTrue(snap["awaitingPush"])
            self.assertEqual(snap["unansweredSec"], 0.0)
            now[0] += 46 * 60
            snap = health.self_check()
            self.assertTrue(any("后台任务" in w for w in snap["warnings"]))
            health.mark_push(True, kind="text")
            snap = health.self_check()
            self.assertFalse(snap["awaitingPush"])
            self.assertEqual(snap["status"], "ok")

    def test_pending_overdue_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            health = GroupHealth(Path(tmp) / "health.json", quiet_sec=300.0)
            health.set_push_server(True)
            health.set_pending(batches=1, messages=2, oldest_sec=500.0)
            snap = health.self_check()
            self.assertEqual(snap["status"], "warn")
            self.assertTrue(any("攒批已等待" in w for w in snap["warnings"]))

    def test_missing_push_server_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            health = GroupHealth(Path(tmp) / "health.json")
            snap = health.self_check()
            self.assertEqual(snap["status"], "error")
            self.assertFalse(snap["ok"])
            self.assertTrue(any("回传口" in w for w in snap["warnings"]))

    def test_restart_preserves_history_and_increments_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "health.json"
            first = GroupHealth(path, group_openid=GROUP)
            first.mark_inbound("member", direct=False)
            second = GroupHealth(path, group_openid=GROUP)
            snap = second.snapshot()
            self.assertEqual(snap["restartCount"], 1)
            self.assertEqual(snap["groupOpenid"], GROUP)
            self.assertTrue(snap["lastInboundAt"])

    def test_format_selfcheck_lists_rules_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            health = GroupHealth(
                Path(tmp) / "health.json", group_openid=GROUP,
                quiet_sec=300.0, direct_now=True,
            )
            health.set_push_server(True)
            text = format_selfcheck(health.self_check())
            self.assertIn("QQ 群链路自检：ok", text)
            self.assertIn("点名立即回=True", text)
            self.assertIn("普通群友安静 300 秒攒批", text)
            self.assertIn(GROUP, text)

    def test_batcher_pending_snapshot(self):
        batcher = QuietBatcher(300.0, lambda key, items: asyncio.sleep(0))
        batcher.add("g1", Pending("a", "一", "m1"))
        batcher.add("g1", Pending("b", "二", "m2"))
        snap = batcher.pending_snapshot()
        self.assertEqual(snap["batches"], 1)
        self.assertEqual(snap["messages"], 2)
        self.assertGreaterEqual(snap["oldest_sec"], 0.0)


class BridgeHealthIntegrationTests(unittest.TestCase):
    def test_deferred_reply_marks_awaiting_push(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(group_settings(tmp), None)
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: None
            asyncio.run(bridge.on_event(group_payload(mid="d1", role="owner")))
            snap = bridge.health_snapshot()
            self.assertTrue(snap["awaitingPush"])
            self.assertTrue(snap["lastInboundDirect"])
            self.assertEqual(snap["unansweredSec"], 0.0)
            self.assertEqual(snap["pendingMessages"], 0)

    def test_reply_send_failure_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(group_settings(tmp), None)
            bridge.health.set_push_server(True)

            async def send(*args):
                raise RuntimeError("send failed")

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在"
            asyncio.run(bridge.on_event(group_payload(mid="f1", role="owner")))
            snap = bridge.health_snapshot()
            self.assertFalse(snap["lastReplyOk"])
            self.assertEqual(snap["consecutiveReplyFailures"], 1)
            self.assertIn("send failed", snap["lastReplyError"])
            checked = bridge.self_check()
            self.assertEqual(checked["status"], "warn")

    def test_successful_reply_clears_unanswered(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(group_settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                return None

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在"
            asyncio.run(bridge.on_event(group_payload(mid="ok1", role="owner")))
            snap = bridge.health_snapshot()
            self.assertTrue(snap["lastReplyOk"])
            self.assertEqual(snap["unansweredSec"], 0.0)
            self.assertEqual(snap["lastReplyParts"], 1)
            self.assertEqual(snap["lastInboundReason"], "owner")


if __name__ == "__main__":
    unittest.main()
