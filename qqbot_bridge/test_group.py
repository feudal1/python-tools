import asyncio
import base64
import dataclasses
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from qqbot_bridge.batch import Pending
from qqbot_bridge.config import Settings
from qqbot_bridge.group import (
    GroupBridge,
    GroupReply,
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
        qq_health_file=Path(tmp) / "health.json",
        qq_group_profiles=False,  # 画像更新另测，别在群聊单测里调模型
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

    def _face_ev(self, content: str):
        ev = parse_event(payload(content=content))
        text = plain_text(ev)
        self.assertNotIn("<faceType=", text)
        return text

    @staticmethod
    def _face(content: str, ext_json: str | None = '{"text":""}', face_type: int = 6,
              self_closing: bool = False) -> str:
        ext = ""
        if ext_json is not None:
            b64 = base64.b64encode(ext_json.encode("utf-8")).decode("ascii")
            ext = f',ext="{b64}"'
        tail = "/" if self_closing else ""
        return f'<faceType={face_type},faceId="0"{ext}{tail}>'

    def test_face_text_placeholder(self):
        self.assertEqual(self._face_ev(self._face("", '{"text":"微笑"}')), "[表情: 微笑]")

    def test_face_bracketed_text_used_as_is(self):
        self.assertEqual(self._face_ev(self._face("", '{"text":"[安详]"}')), "[安详]")

    def test_face_type_6_empty_text_is_sticker(self):
        self.assertEqual(self._face_ev(self._face("", '{"text":""}', face_type=6)), "[表情包]")

    def test_face_other_type_empty_text(self):
        self.assertEqual(self._face_ev(self._face("", '{"text":""}', face_type=1)), "[表情]")

    def test_face_undecodable_ext(self):
        self.assertEqual(
            self._face_ev('<faceType=6,faceId="0",ext="!!!not-base64!!!">'), "[表情包]"
        )
        self.assertEqual(self._face_ev(self._face("", "not json")), "[表情包]")
        self.assertEqual(self._face_ev(self._face("", '{"foo":"bar"}')), "[表情包]")
        self.assertEqual(self._face_ev('<faceType=6,faceId="0">'), "[表情包]")

    def test_face_self_closing_marker(self):
        self.assertEqual(
            self._face_ev(self._face("", '{"text":"微笑"}', self_closing=True)),
            "[表情: 微笑]",
        )
        self.assertEqual(
            self._face_ev(self._face("", '{"text":""}', self_closing=True)), "[表情包]"
        )
        self.assertEqual(self._face_ev('<faceType=6,faceId="0"/>'), "[表情包]")

    def test_face_mixed_with_text_and_multiple_markers(self):
        content = (
            "哈哈 " + self._face("", '{"text":"微笑"}') + " "
            + self._face("", '{"text":"[安详]"}')
        )
        self.assertEqual(self._face_ev(content), "哈哈 [表情: 微笑] [安详]")

    def test_face_ext_other_keys_and_spaces(self):
        # 参考 KiraAI 的 ext 解析：text 之外还有 name/desc 等键，标签里允许空格
        ev = parse_event(payload(
            content='<faceType=6, faceId="0", ext="' + base64.b64encode(
                json.dumps({"name": "狗头"}).encode("utf-8")
            ).decode("ascii") + '">'
        ))
        self.assertEqual(plain_text(ev), "[表情: 狗头]")

    def test_image_urls_accept_filename_suffix_without_content_type(self):
        ev = parse_event(payload(attachments=[
            {"content_type": "", "filename": "sticker.gif", "url": "https://x/a"},
            {"content_type": "image/png", "filename": "b.png", "url": "https://x/b"},
            {"content_type": "voice", "url": "https://x/c"},
        ]))
        self.assertEqual(ev.image_urls(), ["https://x/a", "https://x/b"])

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
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在"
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
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在的在的～"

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
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "啊" * 450
            asyncio.run(bridge.on_event(payload(role="owner", member=OWNER)))
            self.assertEqual(sent, [1, 2, 3])

    def test_pure_sticker_message_still_replies(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            prompts = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: (
                prompts.append(prompt), "哈哈")[1]
            content = '<faceType=6,faceId="0",ext="eyJ0ZXh0IjoiIn0=">'
            asyncio.run(bridge.on_event(payload(mid="f1", content=content)))
            self.assertEqual(len(sent), 1, "纯表情消息不能被当成空消息丢掉")
            self.assertIn("[表情包]", prompts[0])
            self.assertNotIn("<faceType=", prompts[0])

    def test_group_image_is_saved_and_prompt_gets_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = dataclasses.replace(
                settings(tmp), qq_group_images=True,
                qq_group_image_dir=Path(tmp) / "images")
            bridge = GroupBridge(cfg, None)
            seen = []
            bridge._send = mock.AsyncMock()
            bridge._download_image = lambda url: b"\x89PNG\r\n\x1a\npayload"
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: (
                seen.append((prompt, images)), "看到了")[1]
            raw = payload(
                mid="img1", content="看看这个",
                attachments=[{"url": "https://x/a.png", "content_type": "image/png"}])
            asyncio.run(bridge.on_event(raw))
            files = list((Path(tmp) / "images").glob("*.png"))
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].read_bytes(), b"\x89PNG\r\n\x1a\npayload")
            prompt, images = seen[-1]
            self.assertIn("图片已存盘", prompt)
            self.assertIn(str(files[0]), prompt)
            self.assertEqual(len(images), 1)
            self.assertEqual(GroupBridge._image_suffix(b"\xff\xd8\xffx"), ".jpg")

    def test_answer_fallback_passes_images_to_ask_plain(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(settings(tmp), None)
            seen = []
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: ""
            bridge._ask_plain = lambda prompt, images=None: (seen.append(images), "好的")[1]
            item = Pending("小明", "[表情包]", "m1", extra={"images": ["QUJD", "REVG"]})
            reply = asyncio.run(bridge._answer([item]))
            self.assertEqual(reply, "好的")
            self.assertEqual(seen, [["QUJD", "REVG"]])

    def test_ask_plain_uses_openai_content_array_with_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(settings(tmp), None)
            captured = {}

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return json.dumps({"reply": "好"}).encode("utf-8")

            def fake_urlopen(req, timeout=0):
                captured["body"] = json.loads(req.data.decode("utf-8"))
                return Resp()

            with mock.patch("qqbot_bridge.group.urllib.request.urlopen", fake_urlopen):
                reply = bridge._ask_plain("看看这个", ["QUJD"])
            self.assertEqual(reply, "好")
            body = captured["body"]
            user = body["messages"][1]
            self.assertEqual(
                user["content"],
                [
                    {"type": "text", "text": "看看这个"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/jpeg;base64,QUJD"},
                    },
                ],
            )
            for key in ("plainCompletion", "noMemoryInject", "disableTools", "provider"):
                self.assertIn(key, body)
            self.assertEqual(body["messages"][0]["role"], "system")

            with mock.patch("qqbot_bridge.group.urllib.request.urlopen", fake_urlopen):
                bridge._ask_plain("纯文本")
            self.assertEqual(captured["body"]["messages"][1]["content"], "纯文本")

    def test_reply_ctx_passed_to_ask_buddy(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            seen = []
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: (
                seen.append(reply_ctx), "好")[1]
            asyncio.run(bridge.on_event(payload(mid="m1", content="在吗")))
            self.assertEqual(seen, [{"group_openid": GROUP, "msg_id": "m1"}])
            self.assertEqual(sent, [(GROUP, "m1", "好", 1)])

    def test_ask_buddy_payload_includes_reply_ctx(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(settings(tmp), None)
            captured = {}

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return json.dumps({"ok": True, "reply": "嗯"}).encode("utf-8")

            def fake_urlopen(req, timeout=0):
                captured["body"] = json.loads(req.data.decode("utf-8"))
                return Resp()

            ctx = {"group_openid": GROUP, "msg_id": "m1"}
            with mock.patch("qqbot_bridge.group.urllib.request.urlopen", fake_urlopen):
                reply = bridge._ask_buddy("hi", [], ctx)
            self.assertEqual(reply, "嗯")
            self.assertEqual(captured["body"]["reply_ctx"], ctx)
            with mock.patch("qqbot_bridge.group.urllib.request.urlopen", fake_urlopen):
                bridge._ask_buddy("hi", [])
            self.assertNotIn("reply_ctx", captured["body"])

    def test_ask_buddy_reads_segments_for_group_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(settings(tmp), None)

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return json.dumps({
                        "ok": True,
                        "reply": "在的",
                        "ja": "",
                        "segments": [
                            {"zh": "在的", "ja": "はい"},
                            {"zh": "今天也好热", "ja": "今日も暑いですね"},
                        ],
                    }, ensure_ascii=False).encode("utf-8")

            with mock.patch("qqbot_bridge.group.urllib.request.urlopen",
                            lambda req, timeout=0: Resp()):
                reply = bridge._ask_buddy("hi", [])
            self.assertIsInstance(reply, GroupReply)
            self.assertEqual(reply, "在的")
            self.assertEqual(reply.voice_lines, ["はい", "今日も暑いですね"])

    def test_group_reply_sends_voice_then_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent_text = []
            sent_voice = []
            made = []
            bridge = GroupBridge(settings(tmp), None, None, None)

            async def send(group_openid, msg_id, content, seq):
                sent_text.append((group_openid, msg_id, content, seq))

            async def send_voice(group_openid, msg_id, path, seq):
                sent_voice.append((group_openid, msg_id, path, seq))

            bridge._send = send
            bridge._send_voice = send_voice
            bridge._make_voice = lambda lines: (made.append(lines), str(Path(tmp) / "v.silk"))[1]
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: GroupReply(
                "在的", ["はい"])
            asyncio.run(bridge.on_event(payload(mid="v1", role="owner", member=OWNER)))
            self.assertEqual(made, [["はい"]])
            self.assertEqual(sent_voice, [(GROUP, "v1", str(Path(tmp) / "v.silk"), 1)])
            self.assertEqual(sent_text, [(GROUP, "v1", "在的", 2)])
            self.assertEqual(bridge._seq_used["v1"], 2)
            snap = bridge.health_snapshot()
            self.assertTrue(snap["lastReplyOk"])
            self.assertEqual(snap["lastReplyParts"], 2)

    def test_group_voice_failure_falls_back_to_text_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent_text = []
            bridge = GroupBridge(settings(tmp), None, None, None)

            async def send(group_openid, msg_id, content, seq):
                sent_text.append((group_openid, msg_id, content, seq))

            async def send_voice(*_a):
                raise RuntimeError("voice upload failed")

            bridge._send = send
            bridge._send_voice = send_voice
            bridge._make_voice = lambda lines: str(Path(tmp) / "v.silk")
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: GroupReply(
                "在的", ["はい"])
            asyncio.run(bridge.on_event(payload(mid="v2", role="owner", member=OWNER)))
            self.assertEqual(sent_text, [(GROUP, "v2", "在的", 1)])
            self.assertEqual(bridge._seq_used["v2"], 1)
            snap = bridge.health_snapshot()
            self.assertTrue(snap["lastReplyOk"])

    def test_group_passive_reply_skips_duplicate_seq(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None, None, None)

            async def send(group_openid, msg_id, content, seq):
                if seq == 1:
                    raise RuntimeError("消息被去重，请检查请求msgseq")
                sent.append((msg_id, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在"
            asyncio.run(bridge.on_event(payload(mid="dup1", role="owner", member=OWNER)))
            self.assertEqual(sent, [("dup1", 2)])
            self.assertEqual(bridge._seq_used["dup1"], 2)

    def test_group_voice_passive_reply_skips_duplicate_seq(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            cfg = dataclasses.replace(settings(tmp), qq_group_voice_text=False)
            bridge = GroupBridge(cfg, None, None, None)

            async def send_voice(group_openid, msg_id, path, seq):
                if seq == 1:
                    raise RuntimeError("消息被去重，请检查请求msgseq")
                sent.append((msg_id, seq))

            bridge._send_voice = send_voice
            bridge._make_voice = lambda lines: str(Path(tmp) / "v.silk")
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: GroupReply("在的", ["はい"])
            item = Pending("小明", "在吗", "dup2")
            asyncio.run(bridge._reply_batch(GROUP, [item]))
            self.assertEqual(sent, [("dup2", 2)])
            self.assertEqual(bridge._seq_used["dup2"], 2)

    def test_push_reply_sends_voice_with_passive_reply(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent_text = []
            sent_voice = []
            bridge = GroupBridge(settings(tmp), None, None, None)

            async def send(group_openid, msg_id, content, seq):
                sent_text.append((group_openid, msg_id, content, seq))

            async def send_voice(group_openid, msg_id, path, seq):
                sent_voice.append((group_openid, msg_id, path, seq))

            bridge._send = send
            bridge._send_voice = send_voice
            bridge.group_openid = GROUP
            bridge._last_msg_id = "last1"
            bridge._last_msg_at = time.time()
            bridge._seq_used["m1"] = 5
            bridge._make_voice = lambda lines: str(Path(tmp) / "pv.silk")
            result = asyncio.run(bridge.push_reply(
                GROUP, "m1", "补一句", voice_lines=["はい"]))
            self.assertTrue(result["ok"])
            self.assertTrue(result["voice"])
            self.assertEqual(sent_voice[-1], (GROUP, "last1", str(Path(tmp) / "pv.silk"), 1))
            self.assertEqual(sent_text[-1], (GROUP, "last1", "补一句", 2))

    def test_last_user_message_tracked_for_push_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "在"
            asyncio.run(bridge.on_event(payload(mid="u1", content="hi")))
            self.assertEqual(bridge._last_msg_id, "u1")

            # 自己的 bot 消息不记
            asyncio.run(bridge.on_event(payload(mid="b1", content="bot", bot=True)))
            self.assertEqual(bridge._last_msg_id, "u1")
            # 旧消息跳过
            asyncio.run(bridge.on_event(payload(
                mid="old1", content="old", ts="2026-01-01T00:00:00+08:00")))
            self.assertEqual(bridge._last_msg_id, "u1")
            # 别的群不理
            asyncio.run(bridge.on_event(payload(mid="x1", content="咕", group="OTHER")))
            self.assertEqual(bridge._last_msg_id, "u1")

    def test_push_reply_continues_seq_on_same_msg_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((msg_id, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "啊" * 450
            asyncio.run(bridge.on_event(payload(mid="m1", content="在吗")))
            self.assertEqual(sent, [("m1", 1), ("m1", 2), ("m1", 3)])

            result = asyncio.run(bridge.push_reply(GROUP, "m1", "补一句"))
            self.assertTrue(result["ok"])
            self.assertTrue(result["passive"])
            self.assertEqual(result["parts"], 1)
            self.assertEqual(sent[-1], ("m1", 4))
            self.assertEqual(bridge._seq_used["m1"], 4)

    def test_push_reply_falls_back_to_recent_user_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            bridge.group_openid = GROUP
            bridge._seq_used["m1"] = 5  # 传入 msg_id 额度用完
            bridge._last_msg_id = "last1"
            bridge._last_msg_at = time.time()
            result = asyncio.run(bridge.push_reply(GROUP, "m1", "补一句"))
            self.assertTrue(result["ok"])
            self.assertTrue(result["passive"])
            self.assertEqual(sent[-1][1], "last1")
            self.assertEqual(sent[-1][3], 1)

    def test_push_reply_proactive_when_no_passive_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((group_openid, msg_id, content, seq))

            bridge._send = send
            bridge.group_openid = GROUP
            bridge._seq_used["m1"] = 5
            bridge._last_msg_id = ""
            result = asyncio.run(bridge.push_reply(GROUP, "m1", "补一句"))
            self.assertTrue(result["ok"])
            self.assertFalse(result["passive"])
            self.assertEqual(sent, [(GROUP, "", "补一句", 0)])

            # 最近用户消息超过 60 分钟也不能再当被动锚点
            sent.clear()
            bridge._last_msg_id = "last1"
            bridge._last_msg_at = time.time() - 61 * 60
            result = asyncio.run(bridge.push_reply(GROUP, "m1", "补一句"))
            self.assertTrue(result["ok"])
            self.assertFalse(result["passive"])
            self.assertEqual(sent, [(GROUP, "", "补一句", 0)])

    def test_push_reply_rejects_group_mismatch_and_empty_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(*args):
                sent.append(args)

            bridge._send = send
            bridge.group_openid = GROUP
            self.assertEqual(
                asyncio.run(bridge.push_reply("OTHERGROUP", "m1", "你好")),
                {"ok": False, "error": "group mismatch"},
            )
            self.assertFalse(asyncio.run(bridge.push_reply(GROUP, "m1", "   "))["ok"])
            self.assertEqual(sent, [])

    def test_push_reply_after_five_chunks_goes_proactive(self):
        with tempfile.TemporaryDirectory() as tmp:
            sent = []
            bridge = GroupBridge(settings(tmp), None)

            async def send(group_openid, msg_id, content, seq):
                sent.append((msg_id, seq))

            bridge._send = send
            bridge._ask_buddy = lambda prompt, images, reply_ctx=None: "啊" * 1000
            asyncio.run(bridge.on_event(payload(mid="m1", content="在吗")))
            self.assertEqual([seq for _, seq in sent], [1, 2, 3, 4, 5])
            result = asyncio.run(bridge.push_reply(GROUP, "m1", "补充"))
            self.assertTrue(result["ok"])
            self.assertFalse(result["passive"])
            self.assertEqual(sent[-1], ("", 0))

    def test_push_image_uses_next_passive_seq(self):
        with tempfile.TemporaryDirectory() as tmp:
            images = []
            bridge = GroupBridge(settings(tmp), None)

            async def send_image(group_openid, msg_id, image_path, seq):
                images.append((group_openid, msg_id, image_path, seq))

            bridge._send_image = send_image
            bridge.group_openid = GROUP
            bridge._seq_used["m1"] = 1  # 文字回复已占 seq 1，表情包接着用 2
            img = Path(tmp) / "sticker.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\n")
            result = asyncio.run(bridge.push_image(GROUP, "m1", str(img)))
            self.assertTrue(result["ok"])
            self.assertTrue(result["passive"])
            self.assertEqual(result["seq"], 2)
            self.assertEqual(images, [(GROUP, "m1", str(img), 2)])
            self.assertEqual(bridge._seq_used["m1"], 2)

    def test_push_image_falls_back_to_recent_then_proactive(self):
        with tempfile.TemporaryDirectory() as tmp:
            images = []
            bridge = GroupBridge(settings(tmp), None)
            bridge.group_openid = GROUP

            async def send_image(group_openid, msg_id, image_path, seq):
                images.append((group_openid, msg_id, seq))

            bridge._send_image = send_image
            bridge.group_openid = GROUP
            bridge._seq_used["m1"] = 5
            bridge._last_msg_id = "last1"
            bridge._last_msg_at = time.time()
            result = asyncio.run(bridge.push_image(GROUP, "m1", "sticker.png"))
            self.assertTrue(result["ok"] and result["passive"])
            self.assertEqual(images[-1], (GROUP, "last1", 1))

            images.clear()
            bridge._last_msg_at = time.time() - 61 * 60
            result = asyncio.run(bridge.push_image(GROUP, "m1", "sticker.png"))
            self.assertTrue(result["ok"])
            self.assertFalse(result["passive"])
            self.assertEqual(images[-1], (GROUP, "", 0))

    def test_push_image_requires_sender_and_matching_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge = GroupBridge(settings(tmp), None)
            bridge.group_openid = GROUP
            self.assertFalse(asyncio.run(bridge.push_image(GROUP, "m1", "x.png"))["ok"])
            bridge._send_image = lambda *a: asyncio.sleep(0)
            self.assertEqual(
                asyncio.run(bridge.push_image("OTHER", "m1", "x.png")),
                {"ok": False, "error": "group mismatch"},
            )


class MediaUploadTests(unittest.TestCase):
    def test_send_group_image_uploads_file_data_and_posts_media(self):
        from qqbot_bridge import bot as qqbot_bot

        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "sticker.png"
            raw = b"\x89PNG\r\n\x1a\npayload"
            img.write_bytes(raw)
            calls = {}

            class FakeHttp:
                async def request(self, route, **kwargs):
                    calls["upload"] = kwargs
                    return {"file_info": "FILEINFO"}

            class FakeApi:
                _http = FakeHttp()

                async def post_group_message(self, **kwargs):
                    calls["message"] = kwargs

            asyncio.run(qqbot_bot.send_group_image(FakeApi(), GROUP, "m1", str(img), 2))
            upload = calls["upload"]["json"]
            self.assertEqual(upload["file_type"], 1)
            self.assertEqual(upload["file_name"], "sticker.png")
            self.assertEqual(upload["file_data"], base64.b64encode(raw).decode("ascii"))
            message = calls["message"]
            self.assertEqual(message["msg_type"], 7)
            self.assertEqual(message["media"], {"file_info": "FILEINFO"})
            self.assertEqual(message["msg_id"], "m1")
            self.assertEqual(message["msg_seq"], 2)

    def test_send_group_image_rejects_missing_file(self):
        from qqbot_bridge import bot as qqbot_bot

        class FakeHttp:
            async def request(self, route, **kwargs):
                raise AssertionError("不存在的文件不该上传")

        class FakeApi:
            _http = FakeHttp()

            async def post_group_message(self, **kwargs):
                raise AssertionError("不存在的文件不该发消息")

        with self.assertRaises(RuntimeError):
            asyncio.run(qqbot_bot.send_group_image(
                FakeApi(), GROUP, "m1", "definitely-missing.png", 1))

    def test_send_group_voice_uploads_file_type_3_and_posts_media(self):
        from qqbot_bridge import bot as qqbot_bot

        with tempfile.TemporaryDirectory() as tmp:
            silk = Path(tmp) / "mari.silk"
            raw = b"\x02#!SILK_V3" + b"x" * 40
            silk.write_bytes(raw)
            calls = {}

            class FakeHttp:
                async def request(self, route, **kwargs):
                    calls["upload"] = kwargs
                    return {"file_info": "VOICEINFO"}

            class FakeApi:
                _http = FakeHttp()

                async def post_group_message(self, **kwargs):
                    calls["message"] = kwargs

            asyncio.run(qqbot_bot.send_group_voice(FakeApi(), GROUP, "m1", str(silk), 2))
            upload = calls["upload"]["json"]
            self.assertEqual(upload["file_type"], 3)
            self.assertEqual(upload["file_name"], "mari.silk")
            self.assertEqual(upload["file_data"], base64.b64encode(raw).decode("ascii"))
            message = calls["message"]
            self.assertEqual(message["msg_type"], 7)
            self.assertEqual(message["media"], {"file_info": "VOICEINFO"})
            self.assertEqual(message["msg_id"], "m1")
            self.assertEqual(message["msg_seq"], 2)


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
        bridge._ask_buddy = lambda prompt, images, reply_ctx=None: (
            prompts.append(prompt), "嗯嗯")[1]
        return bridge, sent, prompts

    def test_waits_for_quiet_then_answers_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            bridge, sent, prompts = self._bridge(tmp, 0.3)
            try:
                async def scenario():
                    for mid, text in (("s1", "第一句"), ("s2", "第二句"), ("s3", "第三句")):
                        await bridge.on_event(
                            payload(mid=mid, content=text)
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
                        payload(mid="o1", content="我开个头")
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

    def test_owner_and_at_bot_skip_quiet_window(self):
        """2026-12-23：群主/@机器人/@群主点名找陪玩，不再等 5 分钟攒批。"""
        with tempfile.TemporaryDirectory() as tmp:
            bridge, sent, prompts = self._bridge(tmp, 0.8)
            try:
                async def scenario():
                    await bridge.on_event(
                        payload(mid="own1", role="owner", member=OWNER, content="帮我查个东西")
                    )
                    await asyncio.sleep(0.3)
                    self.assertEqual(len(sent), 1, "群主消息应很快回，不等安静窗口")

                    await bridge.on_event(payload(
                        mid="at1", content="<@BOTOPENID000> 在吗",
                        mentions=[{"member_openid": BOT, "is_you": True}],
                    ))
                    await asyncio.sleep(0.3)
                    self.assertEqual(len(sent), 2, "@机器人也应很快回")

                    await bridge.on_event(payload(
                        mid="at2", content="<@OWNEROPENID123> 问问群主",
                        mentions=[{"member_openid": OWNER, "member_role": "owner"}],
                    ))
                    await asyncio.sleep(0.3)
                    self.assertEqual(len(sent), 3, "@群主也应很快回")

                asyncio.run(scenario())
            finally:
                bridge._batcher.stop()
            self.assertEqual(sent[-1][0], "at2")


if __name__ == "__main__":
    unittest.main()
