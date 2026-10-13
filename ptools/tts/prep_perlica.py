"""佩丽卡 84 条韩语 wav (48kHz mono) -> WAV (32kHz mono s16，v2ProPlus 训练管线) + name2text.list。

源目录 perlica_kr/，清单 filelist_perlica.txt（`序号_标题|韩语文本`）。
产出 perlica_wav/ 与 perlica_data/name2text.list（`文件.wav|perlica|ko|文本`）。
路径全部相对本文件所在目录，跨机器可用。
"""
import os
import re

import numpy as np
import soundfile as sf

TTS = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TTS, "perlica_kr")
WAV = os.path.join(TTS, "perlica_wav")
DATA = os.path.join(TTS, "perlica_data")
os.makedirs(WAV, exist_ok=True)
os.makedirs(DATA, exist_ok=True)


def to_wav32k(src, dst, target_sr=32000):
    data, sr = sf.read(src, dtype="float64")
    if data.ndim == 2:
        data = data.mean(axis=1)
    if sr != target_sr:
        import librosa

        data = librosa.resample(data, orig_sr=sr, target_sr=target_sr, res_type="soxr_hq")
    peak = np.abs(data).max() or 1.0
    data = np.clip(data / peak * 32767, -32768, 32767).astype(np.int16)
    sf.write(dst, data, target_sr, subtype="PCM_16")
    return len(data) / target_sr


n = 0
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".wav"):
        continue
    src = os.path.join(SRC, f)
    dst = os.path.join(WAV, f)
    if os.path.exists(dst):
        continue
    try:
        d = to_wav32k(src, dst)
        n += 1
        print("OK", f, round(d, 2), "s")
    except Exception as e:
        print("FAIL", f, type(e).__name__, str(e)[:120])
print("converted", n, "wav")

# name2text.list（首列必须是带 .wav 扩展名的文件名，2-get-hubert 按它找文件）
list_path = os.path.join(DATA, "name2text.list")
filelist = os.path.join(TTS, "filelist_perlica.txt")
if os.path.exists(filelist):
    lines = []
    with open(filelist, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.endswith(".txt") or "\\" in line:
                continue
            name, text = line.split("|", 1)
            lines.append(f"{name}.wav|perlica|ko|{text}")
    with open(list_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", list_path, len(lines), "lines")
elif os.path.exists(list_path):
    print("filelist_perlica.txt 不存在，复用现有", list_path)
else:
    raise SystemExit("缺少 filelist_perlica.txt 且无 name2text.list，请先运行 download_voices_perlica.py")

# durations
total = 0.0
for f in sorted(os.listdir(WAV)):
    if not f.endswith(".wav"):
        continue
    with sf.SoundFile(os.path.join(WAV, f)) as s:
        d = len(s) / s.samplerate
    total += d
print("TOTAL", round(total, 1), "s")
