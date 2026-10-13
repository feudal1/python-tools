"""逐句 atempo 自动校准总时长：按目标成片 598s 反推速率，只跑一次（_stretched 标记）。

对 manifest 里全部韩语句生效。用法：
  python stretch_atempo.py          # 计算并应用
  python stretch_atempo.py 0.986    # 强制指定速率
（Python 3.12 全局，只需 soundfile）
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
FFMPEG = Path(
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
)
# 与 make_video.py 的节奏常量保持一致
TITLE_S, END_S, LEAD, GAP, TAIL = 5.5, 6.5, 0.5, 0.28, 1.05
TARGET_TOTAL = 598.0


def main() -> None:
    m = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    if m.get("_stretched"):
        print("已拉伸过，跳过（要重来就删 manifest 里的 _stretched）")
        return
    sents = {k: v for k, v in m.items() if re.fullmatch(r"\d{2}_\d{2}", k)}
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    n_ch = len(script["chapters"])
    n_sent = sum(len(c["sentences"]) for c in script["chapters"])
    assert n_sent == len(sents), f"script {n_sent} 句 != manifest {len(sents)} 句"
    speech = sum(v["dur"] for v in sents.values())
    overhead = n_ch * (LEAD + TAIL) + GAP * (n_sent - n_ch) + TITLE_S + END_S
    target_speech = TARGET_TOTAL - overhead
    rate = speech / target_speech
    if len(sys.argv) > 1:
        rate = float(sys.argv[1])
    rate = max(0.90, min(1.10, rate))
    print(f"speech {speech:.1f}s + fixed {overhead:.1f}s -> rate {rate:.4f}")
    if 0.995 <= rate <= 1.005:
        print("无需校准")
        m["_stretched"] = True
        (ROOT / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    for k, v in sents.items():
        wav = ROOT / "audio" / f"{k}.wav"
        tmp = ROOT / "audio" / f"{k}_t.wav"
        r = subprocess.run(
            [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(wav),
             "-af", f"atempo={rate:.4f}", "-c:a", "pcm_s16le", str(tmp)],
        )
        if r.returncode != 0:
            sys.exit(f"stretch 失败 {k}")
        info = sf.info(str(tmp))
        wav.write_bytes(tmp.read_bytes())
        tmp.unlink()
        v["dur"] = round(info.frames / info.samplerate, 3)
    m["_stretched"] = True
    (ROOT / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"done, speech now {sum(v['dur'] for v in sents.values()):.1f}s")


if __name__ == "__main__":
    main()
