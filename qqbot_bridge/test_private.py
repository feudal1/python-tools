import asyncio
import base64
import dataclasses
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from qqbot_bridge import bot as qqbot_bot
from qqbot_bridge import harnesses
from qqbot_bridge.config import Settings
from qqbot_bridge.harnesses import HarnessResult

OPENID = "PRIVATEOPENID123"
PNG = b"\x89PNG\r\n\x1a\nprivate-image"


def settings(tmp: str) -> Settings:
    return dataclasses.replace(
        Settings.from_env(),
        qq_appid="appid",
        qq_secret="secret",
        qq_allowed_openid=OPENID,
        qq_private_images=True,
        qq_private_image_dir=Path(tmp) / "images",
        cloud_url="",
        cloud_key="",
        qq_group_state=Path(tmp) / "state.json",
        qq_health_file=Path(tmp) / "health.json",
        qq_group_images=False,
        qq_group_profiles=False,
        qq_reply_timeout=30.0,
        qq_chunk_size=200,
    )


class FakeMessage:
    def __init__(self, mid="p1", content="", attachments=None, openid=OPENID):
        self.id = mid
        self.content = content
        self.attachments = attachments or []
        self.author = SimpleNamespace(user_openid=openid)
        self.replies = []

    async def reply(self, **kwargs):
        self.replies.append(kwargs)


def attachment(content_type, filename, url):
    return SimpleNamespace(content_type=content_type, filename=filename, url=url)


class PrivateImageTests(unittest.TestCase):
    def test_c2c_image_urls_accepts_objects_and_dicts(self):
        urls = qqbot_bot.c2c_image_urls(FakeMessage(attachments=[
            attachment("image/png", "a.png", "https://x/a"),
            attachment("application/octet-stream", "b.JPG", "https://x/b"),
            attachment("voice", "v.silk", "https://x/v"),
            {"content_type": "image/webp", "filename": "c.webp", "url": "https://x/c"},
        ]))
        self.assertEqual(urls, ["https://x/a", "https://x/b"])

    def test_collect_c2c_images_downloads_and_saves_to_memory(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            with mock.patch.object(qqbot_bot, "download_image", return_value=PNG):
                images, paths = asyncio.run(qqbot_bot.collect_c2c_images(
                    cfg, ["https://x/a.png"], "msg-1"))
            self.assertEqual(images, [base64.b64encode(PNG).decode("ascii")])
            self.assertEqual(len(paths), 1)
            path = Path(paths[0])
            self.assertEqual(path.parent, Path(tmp) / "images")
            self.assertTrue(path.name.endswith(".png"))
            self.assertEqual(path.read_bytes(), PNG)

    def _listener(self, cfg):
        import botpy

        captured = {}

        def fake_run(self, **kwargs):
            captured["listener"] = self

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            with mock.patch.object(botpy.Client, "run", fake_run):
                qqbot_bot.run(cfg)
        finally:
            asyncio.set_event_loop(None)
            loop.close()
        return captured["listener"]

    def test_private_image_message_reaches_buddy_and_saves_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            listener = self._listener(cfg)
            message = FakeMessage(
                mid="img-1",
                content="",
                attachments=[attachment("image/png", "a.png", "https://x/a.png")],
            )
            calls = []

            async def fake_dispatch(config, text, screenshot, reply_ctx=None, *,
                                     user_images=None):
                calls.append((config, text, screenshot, reply_ctx, user_images))
                return [HarnessResult("buddy", True, "看到了")]

            with mock.patch.object(qqbot_bot, "download_image", return_value=PNG), \
                    mock.patch.object(qqbot_bot, "dispatch", fake_dispatch):
                asyncio.run(listener.on_c2c_message_create(message))

            self.assertEqual(len(calls), 1)
            _, prompt, screenshot, reply_ctx, images = calls[0]
            self.assertIsNone(screenshot)
            self.assertEqual(reply_ctx, {"openid": OPENID, "msg_id": "img-1"})
            self.assertEqual(images, [base64.b64encode(PNG).decode("ascii")])
            self.assertIn("发了一张图", prompt)
            saved = list((Path(tmp) / "images").glob("*.png"))
            self.assertEqual(len(saved), 1)
            self.assertEqual(saved[0].read_bytes(), PNG)
            self.assertIn(str(saved[0]), prompt)
            self.assertIn("图片已存盘", prompt)
            self.assertEqual(len(message.replies), 1)
            self.assertIn("看到了", message.replies[0]["content"])

    def test_private_text_message_still_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            listener = self._listener(cfg)
            message = FakeMessage(mid="txt-1", content="在吗")
            calls = []

            async def fake_dispatch(config, text, screenshot, reply_ctx=None, *,
                                     user_images=None):
                calls.append((text, user_images))
                return [HarnessResult("buddy", True, "在的")]

            with mock.patch.object(qqbot_bot, "dispatch", fake_dispatch):
                asyncio.run(listener.on_c2c_message_create(message))

            self.assertEqual(calls, [("在吗", [])])
            self.assertEqual(len(message.replies), 1)
            self.assertIn("在的", message.replies[0]["content"])

    def test_private_deferred_task_sends_no_interim_reply(self):
        """任务已派给后台时，QQ 私聊不发中途确认；完成通知由 game-buddy /push 回来。"""
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            listener = self._listener(cfg)
            message = FakeMessage(mid="task-1", content="把图片发我")

            async def fake_dispatch(config, text, screenshot, reply_ctx=None, *,
                                     user_images=None):
                return [HarnessResult("buddy", True, "", deferred=True)]

            with mock.patch.object(qqbot_bot, "dispatch", fake_dispatch):
                asyncio.run(listener.on_c2c_message_create(message))

            self.assertEqual(message.replies, [], message.replies)
            self.assertEqual(
                harnesses.format_reply([HarnessResult("buddy", True, "", deferred=True)]),
                "",
            )

    def test_run_buddy_deferred_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return json.dumps({"ok": True, "reply": "", "deferred": True}).encode("utf-8")

            with mock.patch.object(harnesses, "_ensure_buddy_online_sync", return_value=True), \
                    mock.patch.object(harnesses.urllib.request, "urlopen", lambda *_a, **_k: Resp()):
                result = asyncio.run(harnesses.run_buddy(cfg, "把图片发我", None))
            self.assertTrue(result.ok)
            self.assertTrue(result.deferred)
            self.assertEqual(result.text, "")

    def test_run_buddy_payload_includes_user_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            captured = {}

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return json.dumps({"ok": True, "reply": "看到了"}).encode("utf-8")

            def fake_urlopen(req, timeout=0):
                captured["body"] = json.loads(req.data.decode("utf-8"))
                return Resp()

            with mock.patch.object(harnesses, "_ensure_buddy_online_sync", return_value=True), \
                    mock.patch.object(harnesses.urllib.request, "urlopen", fake_urlopen):
                result = asyncio.run(harnesses.run_buddy(
                    cfg, "看看图", None, user_images=["QUJD"]))
            self.assertTrue(result.ok)
            self.assertEqual(captured["body"]["images"], ["QUJD"])


class FakeMediaApi:
    """单聊富媒体上传/发消息桩：_http.request 按路由返回，post_c2c_message 记录。"""

    def __init__(self, *, upload_responses=None, fail_first_message=False):
        self.upload_responses = upload_responses or {}
        self.calls = []
        self.messages = []
        self.fail_first_message = fail_first_message
        self._http = self

    async def request(self, route, **kwargs):
        self.calls.append((route.path, route.parameters, kwargs.get("json")))
        for suffix, response in self.upload_responses.items():
            if route.path.endswith(suffix):
                return response
        raise AssertionError(f"意外路由：{route.path}")

    async def post_c2c_message(self, **kwargs):
        self.messages.append(kwargs)
        if self.fail_first_message:
            self.fail_first_message = False
            if kwargs.get("msg_type") == 7:
                raise RuntimeError("消息被去重，请检查请求msgseq")
        return {"id": "sent"}


class FakePushRequest:
    def __init__(self, data):
        self._data = data

    async def json(self):
        return self._data


class PrivateMediaTests(unittest.TestCase):
    def _listener(self, cfg):
        return PrivateImageTests._listener(self, cfg)

    def test_media_file_type_by_suffix_and_kind(self):
        self.assertEqual(qqbot_bot.media_file_type(Path("a.mp4")), 2)
        self.assertEqual(qqbot_bot.media_file_type(Path("a.PNG")), 1)
        self.assertEqual(qqbot_bot.media_file_type(Path("a.silk")), 3)
        self.assertEqual(qqbot_bot.media_file_type(Path("a.pdf")), 4)
        self.assertEqual(qqbot_bot.media_file_type(Path("a.mp4"), "video"), 2)
        with self.assertRaises(RuntimeError):
            qqbot_bot.media_file_type(Path("a.mp4"), "image")
        with self.assertRaises(RuntimeError):
            qqbot_bot.media_file_type(Path("a.png"), "video")

    def test_upload_small_image_uses_file_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "small.png"
            raw = b"\x89PNG\r\n\x1a\nsmall"
            img.write_bytes(raw)
            api = FakeMediaApi(upload_responses={"/files": {"file_info": "FI_SMALL"}})
            file_info = asyncio.run(qqbot_bot.upload_c2c_media(api, OPENID, img))
            self.assertEqual(file_info, "FI_SMALL")
            self.assertEqual(len(api.calls), 1)
            path, params, body = api.calls[0]
            self.assertEqual(path, "/v2/users/{openid}/files")
            self.assertEqual(params, {"openid": OPENID})
            self.assertEqual(body["file_type"], 1)
            self.assertEqual(body["file_name"], "small.png")
            self.assertEqual(body["file_data"], base64.b64encode(raw).decode("ascii"))

    def test_upload_large_video_uses_chunked_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            mp4 = Path(tmp) / "big.mp4"
            size = 5 * 1024 * 1024 + 321
            payload = (b"0123456789abcdef" * ((size // 16) + 1))[:size]
            mp4.write_bytes(payload)
            api = FakeMediaApi(upload_responses={
                "/upload_prepare": {
                    "upload_id": "UP1",
                    "block_size": "5242880",
                    "parts": [
                        {"index": 0, "presigned_url": "https://put/0", "block_size": "5242880"},
                        {"index": 1, "presigned_url": "https://put/1", "block_size": "321"},
                    ],
                },
                "/upload_part_finish": {},
                "/files": {"file_info": "FI_BIG"},
            })
            puts = []

            async def fake_put(url, data):
                puts.append((url, data))

            file_info = asyncio.run(qqbot_bot.upload_c2c_media(
                api, OPENID, mp4, put=fake_put))
            self.assertEqual(file_info, "FI_BIG")
            self.assertEqual([u for u, _ in puts], ["https://put/0", "https://put/1"])
            self.assertEqual(puts[0][1], payload[:5242880])
            self.assertEqual(puts[1][1], payload[5242880:])

            paths = [c[0] for c in api.calls]
            self.assertEqual(paths, [
                "/v2/users/{openid}/upload_prepare",
                "/v2/users/{openid}/upload_part_finish",
                "/v2/users/{openid}/upload_part_finish",
                "/v2/users/{openid}/files",
            ])
            prep = api.calls[0][2]
            self.assertEqual(prep["file_type"], 2)
            self.assertEqual(prep["file_size"], str(size))
            self.assertEqual(prep["file_name"], "big.mp4")
            self.assertEqual(prep["md5"], hashlib.md5(payload).hexdigest())
            self.assertEqual(prep["sha1"], hashlib.sha1(payload).hexdigest())
            self.assertEqual(prep["md5_10m"], hashlib.md5(payload[:10002432]).hexdigest())
            finish0 = api.calls[1][2]
            self.assertEqual(finish0["upload_id"], "UP1")
            self.assertEqual(finish0["part_index"], 0)
            self.assertEqual(finish0["block_size"], "5242880")
            self.assertEqual(finish0["md5"], hashlib.md5(payload[:5242880]).hexdigest())
            finish1 = api.calls[2][2]
            self.assertEqual(finish1["part_index"], 1)
            self.assertEqual(finish1["block_size"], "321")
            merge = api.calls[3][2]
            self.assertEqual(merge["upload_id"], "UP1")
            self.assertEqual(merge["file_name"], "big.mp4")
            self.assertEqual(merge["file_type"], 2)

    def test_send_c2c_media_posts_msg_type_7(self):
        with tempfile.TemporaryDirectory() as tmp:
            mp4 = Path(tmp) / "v.mp4"
            mp4.write_bytes(b"not-really-mp4")
            api = FakeMediaApi(upload_responses={
                "/upload_prepare": {
                    "upload_id": "UP2",
                    "block_size": "1048576",
                    "parts": [{"index": 0, "presigned_url": "https://put/x", "block_size": "13"}],
                },
                "/upload_part_finish": {},
                "/files": {"file_info": "FI_V"},
            })

            async def fake_put(url, data):
                return None

            asyncio.run(qqbot_bot.send_c2c_media(
                api, OPENID, mp4, put=fake_put, msg_id="m1", msg_seq=3))
            self.assertEqual(len(api.messages), 1)
            msg = api.messages[0]
            self.assertEqual(msg["openid"], OPENID)
            self.assertEqual(msg["msg_type"], 7)
            self.assertEqual(msg["media"], {"file_info": "FI_V"})
            self.assertEqual(msg["msg_id"], "m1")
            self.assertEqual(msg["msg_seq"], "3")

    def test_push_c2c_media_passive_skips_dedup_then_active_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            mp4 = Path(tmp) / "clip.mp4"
            mp4.write_bytes(b"clip")

            async def fake_upload(api, openid, path, **kwargs):
                return "FI_CLIP"

            listener = self._listener(cfg)
            api = FakeMediaApi(fail_first_message=True)
            listener.api = api
            listener._c2c_seen["m1"] = time.time()
            listener._c2c_seq["m1"] = 0
            with mock.patch.object(qqbot_bot, "upload_c2c_media", fake_upload):
                result = asyncio.run(listener._push_c2c_media(
                    OPENID, "m1", str(mp4), "video"))
            self.assertTrue(result["ok"])
            self.assertTrue(result["passive"])
            self.assertEqual(result["file_type"], 2)
            self.assertEqual(listener._c2c_seq["m1"], 2)
            self.assertEqual([m.get("msg_seq") for m in api.messages], ["1", "2"])
            for m in api.messages:
                self.assertEqual(m["msg_type"], 7)
                self.assertEqual(m["media"], {"file_info": "FI_CLIP"})

            # 被动额度用完之后改发主动消息（不带 msg_id/msg_seq）
            api2 = FakeMediaApi()
            listener.api = api2
            listener._c2c_seq["m1"] = 4
            with mock.patch.object(qqbot_bot, "upload_c2c_media", fake_upload):
                result2 = asyncio.run(listener._push_c2c_media(
                    OPENID, "m1", str(mp4), "video"))
            self.assertFalse(result2["passive"])
            self.assertEqual(len(api2.messages), 1)
            self.assertNotIn("msg_id", api2.messages[0])
            self.assertEqual(api2.messages[0]["msg_type"], 7)

    def test_handle_push_accepts_private_video_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            mp4 = Path(tmp) / "clip.mp4"
            mp4.write_bytes(b"clip")

            async def fake_upload(api, openid, path, **kwargs):
                self.assertEqual(openid, OPENID)
                return "FI_HANDLE"

            listener = self._listener(cfg)
            api = FakeMediaApi()
            listener.api = api
            with mock.patch.object(qqbot_bot, "upload_c2c_media", fake_upload), \
                    mock.patch.object(qqbot_bot, "publish_chat_lite_image") as sync_img:
                resp = asyncio.run(listener._handle_push(
                    FakePushRequest({"openid": OPENID, "video_path": str(mp4)})))
                bad = asyncio.run(listener._handle_push(
                    FakePushRequest({"openid": OPENID})))
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.text)
            self.assertTrue(body["ok"])
            self.assertEqual(body["media"]["media"], "clip.mp4")
            self.assertEqual(api.messages[0]["msg_type"], 7)
            self.assertEqual(api.messages[0]["media"], {"file_info": "FI_HANDLE"})
            self.assertNotIn("msg_id", api.messages[0])
            self.assertEqual(bad.status, 400)
            sync_img.assert_not_called()

    def test_publish_chat_lite_image_posts_image_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = dataclasses.replace(
                settings(tmp), chat_lite_history_url="http://127.0.0.1:8787/api/chat-lite/history")
            img = Path(tmp) / "图 1.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\nbody")
            captured = {}

            class Resp:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    return False

                def read(self):
                    return b'{"ok":true}'

            class Opener:
                def open(self, req, timeout=0):
                    captured["url"] = req.full_url
                    captured["body"] = json.loads(req.data.decode("utf-8"))
                    captured["timeout"] = timeout
                    return Resp()

            with mock.patch.object(
                    qqbot_bot.urllib.request, "build_opener", lambda *_a: Opener()):
                ok = qqbot_bot.publish_chat_lite_image(cfg, str(img), "有限元结果图")
            self.assertTrue(ok)
            self.assertEqual(captured["url"], "http://127.0.0.1:8787/api/chat-lite/history")
            msg = captured["body"]["messages"][0]
            self.assertEqual(msg["role"], "assistant")
            self.assertEqual(msg["kind"], "image")
            self.assertEqual(msg["text"], "有限元结果图")
            self.assertEqual(Path(msg["imagePath"]).resolve(), img.resolve())
            with mock.patch.object(
                    qqbot_bot.urllib.request, "build_opener", lambda *_a: Opener()):
                self.assertFalse(qqbot_bot.publish_chat_lite_image(
                    cfg, str(Path(tmp) / "missing.png")))

    def test_handle_push_image_mirrors_to_chat_lite_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = settings(tmp)
            png = Path(tmp) / "result.png"
            png.write_bytes(b"\x89PNG\r\n\x1a\nbody")

            async def fake_upload(api, openid, path, **kwargs):
                return "FI_IMG"

            listener = self._listener(cfg)
            listener.api = FakeMediaApi()
            synced = []

            def fake_sync(config, image_path, text=""):
                synced.append((str(config.chat_lite_history_url), str(image_path), text))
                return True

            with mock.patch.object(qqbot_bot, "upload_c2c_media", fake_upload), \
                    mock.patch.object(qqbot_bot, "publish_chat_lite_image", fake_sync):
                resp = asyncio.run(listener._handle_push(FakePushRequest({
                    "openid": OPENID, "image_path": str(png), "text": "看看图"})))
                resp_skip = asyncio.run(listener._handle_push(FakePushRequest({
                    "openid": OPENID, "image_path": str(png), "skip_chat_lite": True})))
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp_skip.status, 200)
            self.assertEqual(len(synced), 1, synced)
            self.assertEqual(synced[0][1], str(png))
            self.assertEqual(synced[0][2], "看看图")
            self.assertIn("/api/chat-lite/history", synced[0][0])

    def test_config_derives_chat_lite_history_url(self):
        from qqbot_bridge.config import _chat_lite_history_url
        self.assertEqual(
            _chat_lite_history_url("http://127.0.0.1:8787/api/chat"),
            "http://127.0.0.1:8787/api/chat-lite/history",
        )
        self.assertEqual(
            _chat_lite_history_url("http://192.168.1.230:8787"),
            "http://192.168.1.230:8787/api/chat-lite/history",
        )


if __name__ == "__main__":
    unittest.main()
