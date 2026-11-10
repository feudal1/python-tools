"""可可萝 73 条 MP3 -> WAV (32kHz mono s16，v2ProPlus 训练管线) + name2text.list。

输入: kokkoro/*.mp3 + filelist_kokkoro.txt（`名字|日语台词`）
输出: kokkoro_wav/*.wav + kokkoro_data/name2text.list
"""
import os

TTS = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TTS, "kokkoro")
WAV = os.path.join(TTS, "kokkoro_wav")
DATA = os.path.join(TTS, "kokkoro_data")
os.makedirs(WAV, exist_ok=True)
os.makedirs(DATA, exist_ok=True)

import numpy as np
import av
import soundfile as sf


def mp3_to_wav(src, dst, target_sr=32000):
    container = av.open(src)
    try:
        astream = next(s for s in container.streams if s.type == "audio")
        frames = []
        for frame in container.decode(astream):
            arr = frame.to_ndarray()
            if arr.ndim == 2:
                arr = arr.mean(axis=0)
            frames.append(arr)
        if not frames:
            raise RuntimeError("no audio frames")
        data = np.concatenate(frames, axis=0).astype(np.float64)
        if astream.sample_rate != target_sr:
            import librosa

            data = librosa.resample(
                data, orig_sr=astream.sample_rate, target_sr=target_sr, res_type="soxr_hq"
            )
        peak = np.abs(data).max() or 1.0
        data = np.clip(data / peak * 32767, -32768, 32767).astype(np.int16)
        sf.write(dst, data, target_sr, subtype="PCM_16")
        return len(data) / target_sr
    finally:
        container.close()


n = 0
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".mp3"):
        continue
    src = os.path.join(SRC, f)
    dst = os.path.join(WAV, f.replace(".mp3", ".wav"))
    if os.path.exists(dst):
        continue
    try:
        d = mp3_to_wav(src, dst)
        n += 1
        print("OK", f, round(d, 2), "s")
    except Exception as e:
        print("FAIL", f, type(e).__name__, str(e)[:120])
print("converted", n, "wav")

# name2text.list（首列必须是带 .wav 扩展名的文件名）
list_path = os.path.join(DATA, "name2text.list")
filelist = os.path.join(TTS, "filelist_kokkoro.txt")
if os.path.exists(filelist):
    lines = []
    with open(filelist, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.endswith(".txt") or "\\" in line:
                continue
            name, text = line.split("|", 1)
            base = name[:-4] if name.lower().endswith(".mp3") else name
            if not os.path.exists(os.path.join(WAV, base + ".wav")):
                print("无 wav 跳过:", base)
                continue
            lines.append(f"{base}.wav|kokkoro|ja|{text}")
    with open(list_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", list_path, len(lines), "lines")
elif os.path.exists(list_path):
    print("filelist_kokkoro.txt 不存在，复用现有", list_path)
else:
    raise SystemExit("缺少 filelist_kokkoro.txt 且无 name2text.list")

# durations
total = 0.0
ds = []
for f in sorted(os.listdir(WAV)):
    if not f.endswith(".wav"):
        continue
    with sf.SoundFile(os.path.join(WAV, f)) as s:
        d = len(s) / s.samplerate
    ds.append((d, f))
    total += d
ds.sort()
print("median %.2fs  max %.2fs (%s)" % (ds[len(ds)//2][0], ds[-1][0], ds[-1][1]))
print("long >15s:", [f"{f} {d:.1f}s" for d, f in ds if d > 15])
print("TOTAL", round(total, 1), "s,", len(ds), "clips")
