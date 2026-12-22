import asyncio
import base64
import dataclasses
import json
import tempfile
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


if __name__ == "__main__":
    unittest.main()
