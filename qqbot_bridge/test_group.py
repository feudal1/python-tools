import asyncio
import dataclasses
import json
import tempfile
import unittest
from pathlib import Path

from qqbot_bridge.config import Settings
from qqbot_bridge.group import (
    GroupBridge,
    parse_event,
    plain_text,
    should_reply,
    split_chunks,
)

OWNER = "OWNEROPENID123"
MARY = "MEMBEROPENID456"
OTHER = "MEMBEROPENID789"
BOT = "BOTOPENID000"
GROUP = "GROUPOPENIDAAA"


def payload(event="GROUP_MESSAGE_CREATE", *, mid="m1", role="member", content="hello",
            mentions=None, bot=False, group=GROUP, ts="",
            member=OTHER, attachments=None):
    return {
        "t": event,
        "d": {
            "id": mid,
            "content": content,
            "group_openid": group,
            "timestamp": ts,
            "author": {"member_openid": member, "member_role": role,
                       "member_nickname": "小明", "username": "小明", "bot": bot},
            "mentions": mentions or [],
            "attachments": attachments or [],
        },
    }


def settings(tmp: str) -> Settings:
    base = Settings.from_env()
    return dataclasses.replace(
        base,
        qq_group_id="",
        qq_group_owner_openids=(),
        qq_group_context=3,
        qq_group_max_age=600.0,
        qq_group_images=False,
        qq_group_state=Path(tmp) / "state.json",
        qq_chunk_size=200,
        # 老用例按「每条都回」验证，攒消息另有 BatchTests
        qq_batch_quiet=0.0,
        qq_batch_max_wait=0.0,
    )


class ParseTests(unittest.TestCase):
    def test_owner_always_replies(self):
        ev = parse_event(payload(role="owner", member=OWNER, content="大家好"))
        self.assertIsNotNone(ev)
        self.assertEqual(should_reply(ev, set()), (True, "owner"))

    def test_any_member_speaking_triggers_reply(self):
        # 2026-12-18：任何人说话都回，不用等群主先开口，也不用 @
        ev = parse_event(payload(content="随便聊聊"))
        self.assertEqual(should_reply(ev, {OWNER}), (True, "member"))

        at_bot = payload(mentions=[{"member_openid": BOT, "is_you": True}])
        self.assertEqual(should_reply(parse_event(at_bot), {OWNER}), (True, "at_bot"))

        at_owner = payload(mentions=[{"member_openid": OWNER, "is_you": False}])
        self.assertEqual(should_reply(parse_event(at_owner), {OWNER}), (True, "at_owner"))

        # mentions 里带 member_role=owner 就不用先学到群主 openid
        at_owner_role = payload(mentions=[{"member_openid": "WHATEVER", "member_role": "owner"}])
        self.assertEqual(should_reply(parse_event(at_owner_role), set()), (True, "at_owner"))

        # @全体成员 也只是普通成员消息，仍然回
        at_all = payload(mentions=[{"member_openid": "WHATEVER", "scope": "all"}])
        self.assertEqual(should_reply(parse_event(at_all), set()), (True, "member"))

        # @ 了群主但还没学到群主 openid：也按普通成员消息回
        self.assertEqual(should_reply(parse_event(at_owner), set()), (True, "member"))

    def test_at_event_counts_as_at_bot(self):
        ev = parse_event(payload(event="GROUP_AT_MESSAGE_CREATE", content="<@BOTOPENID000> 在吗"))
        self.assertTrue(ev.mentions_bot())
        self.assertEqual(should_reply(ev, set()), (True, "at_bot"))

    def test_bot_and_foreign_events_ignored(self):
        self.assertFalse(should_reply(parse_event(payload(bot=True, role="owner")), set())[0])
        self.assertIsNone(parse_event({"t": "C2C_MESSAGE_CREATE", "d": {}}))

    def test_mention_placeholder_becomes_nickname(self):
        ev = parse_event(payload(content="<@OWNEROPENID123> 晚上好", role="member",
                                mentions=[{"member_openid": OWNER, "member_nickname": "群主阿伟"}]))
        self.assertEqual(plain_text(ev), "@群主阿伟 晚上好")

    def test_chunks_capped(self):
        chunks = split_chunks("x" * 1100, 200)
        self.assertEqual(len(chunks), 5)
        self.assertTrue(chunks[-1].endswith("先说到这）"))
        self.assertEqual(split_chunks("  ", 100), [])

    def test_old_message_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(*args):
                sent.append(args)

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images: "在"
            old = payload(role="owner", member=OWNER, ts="2026-01-01T00:00:00+08:00")
            asyncio.run(bridge.on_event(old))
            self.assertEqual(sent, [])


class BridgeTests(unittest.TestCase):
    def test_replies_once_and_learns_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images: "在的在的～"

            # 别人闲聊也回（任何人说话都能触发），并锁定群 openid
            asyncio.run(bridge.on_event(payload(mid="m1", content="今天好热")))
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0][0], GROUP)
            self.assertEqual(sent[0][1], "m1")
            self.assertEqual(sent[0][3], 1)
            self.assertEqual(bridge.group_openid, GROUP)

            # 群主说话也回，并记下群主 openid
            asyncio.run(bridge.on_event(payload(mid="m2", role="owner", member=OWNER,
                                               content="玛丽在吗")))
            self.assertEqual(len(sent), 2)
            self.assertEqual(sent[1][1], "m2")
            self.assertIn(OWNER, bridge.owner_ids)

            state = json.loads((Path(tmp) / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["group_openid"], GROUP)
            self.assertIn(OWNER, state["owner_openids"])

            # 同一 msg_id 重复推送只回一次
            asyncio.run(bridge.on_event(payload(mid="m2", role="owner", member=OWNER,
                                               content="玛丽在吗")))
            self.assertEqual(len(sent), 2)

            # 学到的群主被 @ 也会回
            asyncio.run(bridge.on_event(payload(mid="m3",
                                               mentions=[{"member_openid": OWNER}])))
            self.assertEqual(len(sent), 3)

            # 别的群一律不理
            asyncio.run(bridge.on_event(payload(mid="m4", role="owner", member=OWNER,
                                               group="OTHERGROUP")))
            self.assertEqual(len(sent), 3)

    def test_long_reply_is_chunked_with_rising_seq(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append(seq)

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images: "啊" * 450
            asyncio.run(bridge.on_event(payload(role="owner", member=OWNER)))
            self.assertEqual(sent, [1, 2, 3])


class BatchTests(unittest.TestCase):
    """2026-12-14：别一句一句回，等安静下来把这一串一起读了一起回。"""

    def _bridge(self, tmp: str, quiet: float):
        cfg = dataclasses.replace(settings(tmp), qq_batch_quiet=quiet)
        bridge = GroupBridge(cfg, None)
        sent: list[tuple[str, int, str]] = []
        prompts: list[str] = []

        async def send(group_openid, msg_id, content, seq):
            sent.append((msg_id, seq, content))

        bridge._send = send
        bridge._ask_buddy = lambda prompt, images: (prompts.append(prompt), "嗯嗯")[1]
        return bridge, sent, prompts

    def test_waits_for_quiet_then_answers_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge, sent, prompts = self._bridge(tmp, 0.3)
            try:
                async def scenario():
                    for mid, text in (("s1", "第一句"), ("s2", "第二句"), ("s3", "第三句")):
                        await bridge.on_event(
                            payload(mid=mid, role="owner", member=OWNER, content=text)
                        )
                        await asyncio.sleep(0.1)
                    self.assertEqual(sent, [], "还没安静下来就不该回")
                    await asyncio.sleep(1.2)

                asyncio.run(scenario())
            finally:
                bridge._batcher.stop()
            self.assertEqual(len(sent), 1, "整批只回一条")
            self.assertEqual(sent[0][0], "s3", "锚在最新那条消息上")
            for word in ("第一句", "第二句", "第三句"):
                self.assertIn(word, prompts[0])

    def test_other_people_talking_extends_the_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge, sent, prompts = self._bridge(tmp, 0.3)
            try:
                async def scenario():
                    await bridge.on_event(
                        payload(mid="o1", role="owner", member=OWNER, content="我开个头")
                    )
                    await asyncio.sleep(0.2)
                    for i in range(3):
                        await bridge.on_event(payload(mid=f"x{i}", content=f"插话{i}"))
                        await asyncio.sleep(0.2)
                    self.assertEqual(sent, [], "别人还在说话，先别插话")
                    await asyncio.sleep(1.2)

                asyncio.run(scenario())
            finally:
                bridge._batcher.stop()
            self.assertEqual(len(sent), 1)
            self.assertIn("我开个头", prompts[0])
            self.assertIn("插话2", prompts[0])


if __name__ == "__main__":
    unittest.main()
