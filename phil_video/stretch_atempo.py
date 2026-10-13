"""逐句 atempo 拉伸（字幕时间轴由句时长推算，逐句拉伸不漂移）。只跑一次。"""
import json
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
FFMPEG = Path(
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
)
RATE = 0.986  # 慢 1.4%：543s 朗读 → ≈551s，成片精确 ≈10:00

m = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
if m.get("_stretched"):
    print("已拉伸过，跳过")
    sys.exit(0)
for k, v in m.items():
    if not (isinstance(k, str) and len(k) == 5 and k[2] == "_"):
        continue
    wav = ROOT / "audio" / f"{k}.wav"
    tmp = ROOT / "audio" / f"{k}_t.wav"
    r = subprocess.run(
        [str(FFMPEG), "-y", "-loglevel", "error", "-i", str(wav),
         "-af", f"atempo={RATE}", "-c:a", "pcm_s16le", str(tmp)],
    )
    if r.returncode != 0:
        sys.exit(f"stretch 失败 {k}")
    info = sf.info(str(tmp))
    wav.write_bytes(tmp.read_bytes())
    tmp.unlink()
    v["dur"] = round(info.frames / info.samplerate, 3)
m["_stretched"] = True
(ROOT / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
print("done")
