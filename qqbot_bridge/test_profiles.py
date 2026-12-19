import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from qqbot_bridge.profiles import (
    FAIL_RETRY_SEC,
    ProfileBook,
    parse_profiles_reply,
)


def ts(day: str, hour: int = 10) -> float:
    return datetime.strptime(f"{day} {hour:00d}:00:00", "%Y-%m-%d %H:%M:%S").timestamp()


class ParseReplyTests(unittest.TestCase):
    def test_json_with_code_fence(self):
        self.assertEqual(
            parse_profiles_reply('```json\n{"M1": "爱发狗头"}\n```'), {"M1": "爱发狗头"}
        )

    def test_json_with_object_value(self):
        self.assertEqual(
            parse_profiles_reply('{"M1": {"summary": "话多"}, "M2": "安静"}'),
            {"M1": "话多", "M2": "安静"},
        )

    def test_bad_reply(self):
        self.assertIsNone(parse_profiles_reply("不是 JSON"))
        self.assertIsNone(parse_profiles_reply("{broken"))
        self.assertIsNone(parse_profiles_reply('{"M1": ""}'))


class ProfileBookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = ts("2026-12-19")
        self.today = "2026-12-19"
        self.prompts = []

        def complete(prompt: str) -> str:
            self.prompts.append(prompt)
            return json.dumps({"M1": "爱发狗头，话多"})

        self.book = ProfileBook(
            Path(self.tmp.name),
            complete,
            today=lambda: self.today,
            now=lambda: self.now,
        )

    def test_only_updates_once_per_day_and_only_with_new_messages(self):
        self.assertFalse(self.book.due())
        self.book.record("A", "梁山kne", "member", "今天好热", self.now)
        self.assertTrue(self.book.due())
        self.assertTrue(self.book.update())
        self.assertFalse(self.book.due(), "同一天已更新过不再更新")
        self.assertIn("梁山kne", self.prompts[-1])
        self.assertIn("今天好热", self.prompts[-1])
        lines = self.book.profile_lines()
        self.assertEqual(lines, ["梁山kne（群友）：爱发狗头，话多"])

        # 同一天再说也不更新
        self.book.record("A", "梁山kne", "member", "再来一句", self.now + 60)
        self.assertFalse(self.book.due())

        # 第二天有发言才更新（前一天没来得及归纳的「再来一句」也一起带上）
        self.today = "2026-12-20"
        self.now = ts("2026-12-20", 9)
        self.book.record("A", "梁山kne", "member", "早安", self.now)
        self.assertTrue(self.book.due())
        self.assertTrue(self.book.update())
        self.assertIn("现有画像", self.prompts[-1])
        self.assertIn("再来一句", self.prompts[-1])
        self.assertIn("早安", self.prompts[-1])

        # 没发言的日期跳过
        self.today = "2026-12-21"
        self.now = ts("2026-12-21", 9)
        self.assertFalse(self.book.due())

    def test_only_speakers_are_updated_and_others_kept(self):
        self.book._complete = lambda prompt: json.dumps(
            {"M1": "群主，话少", "M2": "新人，爱问问题"}
        )
        self.book.record("A", "梁山kne", "owner", "我是群主", ts("2026-12-19"))
        self.book.record("B", "小明", "member", "我来了", ts("2026-12-19") + 1)
        self.book.record("A", "梁山kne", "owner", "欢迎", ts("2026-12-19") + 2)
        self.assertTrue(self.book.update())
        self.assertEqual(len(self.book._data["members"]), 2)
        owner = self.book._data["members"]["A"]
        self.assertEqual(owner["role"], "owner")
        self.assertEqual(owner["messageCount"], 2)
        self.assertEqual(owner["summary"], "群主，话少")
        self.assertEqual(self.book._data["members"]["B"]["summary"], "新人，爱问问题")

        # 第二天只有 B 说话：A 的画像保留、C 新出现
        self.today = "2026-12-20"
        self.now = ts("2026-12-20", 9)
        self.book._complete = lambda prompt: json.dumps({"M1": "小明，今天聊吃饭"})
        self.book.record("B", "小明", "member", "今天吃啥", self.now)
        self.assertTrue(self.book.update())
        self.assertEqual(self.book._data["members"]["A"]["summary"], "群主，话少")
        self.assertEqual(self.book._data["members"]["B"]["summary"], "小明，今天聊吃饭")

        self.book.record("C", "新来的", "member", "大家好", self.now + 1)
        self.today = "2026-12-21"
        self.now = ts("2026-12-21", 9)
        self.book._complete = lambda prompt: json.dumps({"M1": "新来的，话多"})
        self.assertTrue(self.book.update())
        self.assertIn("C", self.book._data["members"])
        self.assertEqual(self.book._data["members"]["C"]["summary"], "新来的，话多")
        self.assertEqual(self.book._data["members"]["A"]["summary"], "群主，话少")

    def test_bad_llm_reply_does_not_mark_day_done(self):
        self.book.record("A", "梁山kne", "member", "在吗", self.now)
        self.book._complete = lambda prompt: "不是 JSON"
        self.assertFalse(self.book.update())
        self.assertFalse(self.book.due(), "失败后先冷却，别每句话重试")
        self.now += FAIL_RETRY_SEC + 1
        self.assertTrue(self.book.due())
        self.book._complete = lambda prompt: '{"M1": "话少"}'
        self.assertTrue(self.book.update())
        self.assertEqual(self.book._data["members"]["A"]["summary"], "话少")

    def test_manual_pinned_profile_and_openid_link(self):
        self.book.set_manual(
            "bilibili:36024018", "梁山kne", "B站UP主，做RE4的MOD，喜欢明日方舟",
            role="member", source="https://space.bilibili.com/36024018",
        )
        lines = self.book.profile_lines()
        self.assertEqual(lines, ["梁山kne（群友）：B站UP主，做RE4的MOD，喜欢明日方舟"])
        self.assertEqual(self.book._data["members"]["bilibili:36024018"]["key_type"], "manual")

        oid = "A" * 32
        self.book.record(oid, "梁山kne", "member", "大家好", self.now)
        self.book._complete = lambda prompt: json.dumps({"M1": "自动总结不应覆盖"})
        self.assertTrue(self.book.update())
        members = self.book._data["members"]
        self.assertNotIn("bilibili:36024018", members)
        self.assertIn(oid, members)
        self.assertEqual(members[oid]["summary"], "B站UP主，做RE4的MOD，喜欢明日方舟")
        self.assertTrue(members[oid]["pinned"])
        self.assertEqual(members[oid]["key_type"], "openid")
        self.assertEqual(members[oid]["messageCount"], 1)


if __name__ == "__main__":
    unittest.main()
