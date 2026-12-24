import dataclasses
import io
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path

from qqbot_bridge.config import Settings
from qqbot_bridge.voice import synthesize_voice


def _wav(freq: float = 440.0, sec: float = 0.2, rate: int = 32000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(3000 * math.sin(2 * math.pi * freq * i / rate)))
            for i in range(int(rate * sec))
        )
        wf.writeframes(frames)
    return buf.getvalue()


class VoiceTests(unittest.TestCase):
    def test_synthesize_voice_concatenates_lines_and_encodes_tencent_silk(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = dataclasses.replace(
                Settings.from_env(), qq_voice_dir=Path(tmp) / "voice")
            calls = []

            def synth(text):
                calls.append(text)
                return _wav(freq=440.0 if len(calls) == 1 else 660.0)

            path = synthesize_voice(
                ["はい", "こんにちは"], cfg, synth=synth, out_dir=Path(tmp) / "voice")
            p = Path(path)
            self.assertTrue(p.is_file())
            self.assertEqual(p.suffix, ".silk")
            raw = p.read_bytes()
            self.assertTrue(raw.startswith(b"\x02#!SILK_V3"), raw[:16])
            self.assertGreater(len(raw), 100)
            self.assertEqual(calls, ["はい", "こんにちは"])

    def test_synthesize_voice_requires_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = dataclasses.replace(
                Settings.from_env(), qq_voice_dir=Path(tmp) / "voice")
            with self.assertRaises(ValueError):
                synthesize_voice([], cfg, synth=lambda text: _wav())


if __name__ == "__main__":
    unittest.main()
