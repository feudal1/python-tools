"""佩丽卡韩语 wav -> WAV (32kHz mono s16，v2ProPlus 训练管线) + name2text.list。

源目录 perlica_kr/（48kHz mono，森空岛 wiki 直链），清单 filelist_perlica.txt
（`序号_标题|韩语文本`）。产出 perlica_wav/ 与 perlica_data/name2text.list。

质检过滤（2026-10-13 重训加，对齐天津风的数据干净度）：wiki 的战斗/动作类语音
带游戏内音效（底噪 SNR 8~37dB），全量训练会把噪声学进模型（合成电流声/杂音）。
只保留 SNR≥40dB 且时长≥1.5s 的条目（≈56/84 条，13.6 分钟），被剔除的在
perlica_dropped.txt 留档。
"""
import os

import numpy as np
import soundfile as sf

TTS = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TTS, "perlica_kr")
WAV = os.path.join(TTS, "perlica_wav")
DATA = os.path.join(TTS, "perlica_data")
MIN_SNR_DB = 90.0   # 10% 分位底噪 vs 90% 分位语音。v3 提到 90：40dB 门槛建的 v2 仍被用户判
                    # 定噪音大（40-69dB 段的轻度底噪/混响尾也被学了）；≥90dB=数字静音底噪，
                    # 与天津风数据同级。过滤后 36 条 / 11.8 分钟，数据量仍充足
MIN_DUR = 1.5       # 秒；战斗短促吼声既短又脏
os.makedirs(WAV, exist_ok=True)
os.makedirs(DATA, exist_ok=True)


def quality(path):
    """返回 (snr_db, dur_s)；滑动 50ms 窗 RMS 的分位数估计。"""
    a, sr = sf.read(path, dtype="float32")
    if a.ndim > 1:
        a = a.mean(1)
    win = int(0.05 * sr)
    n = len(a) // win
    if n < 2:
        return 0.0, len(a) / sr
    rms = np.sqrt((a[: n * win].reshape(n, win) ** 2).mean(1))
    floor, speech = np.percentile(rms, 10), np.percentile(rms, 90)
    return 20 * np.log10(speech / max(floor, 1e-6)), len(a) / sr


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
    dropped = []
    with open(filelist, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.endswith(".txt") or "\\" in line:
                continue
            name, text = line.split("|", 1)
            wav_file = os.path.join(WAV, name + ".wav")
            if os.path.exists(wav_file):
                snr, dur = quality(wav_file)
                if snr < MIN_SNR_DB or dur < MIN_DUR:
                    dropped.append(f"{name}\tsnr={snr:.0f}dB dur={dur:.1f}s")
                    continue
            lines.append(f"{name}.wav|perlica|ko|{text}")
    with open(list_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(TTS, "perlica_dropped.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(dropped) + "\n")
    print("wrote", list_path, len(lines), "lines; dropped", len(dropped),
          f"(quality <{MIN_SNR_DB}dB or <{MIN_DUR}s, see perlica_dropped.txt)")
elif os.path.exists(list_path):
    print("filelist_perlica.txt 不存在，复用现有", list_path)
else:
    raise SystemExit("缺少 filelist_perlica.txt 且无 name2text.list，请先运行 download_voices_perlica.py")

# durations（只统计入选训练的条目）
kept = set()
if os.path.exists(list_path):
    with open(list_path, encoding="utf-8") as fh:
        kept = {line.split("|", 1)[0] for line in fh if line.strip()}
total = 0.0
for f in sorted(os.listdir(WAV)):
    if not f.endswith(".wav") or f not in kept:
        continue
    with sf.SoundFile(os.path.join(WAV, f)) as s:
        d = len(s) / s.samplerate
    total += d
print("TOTAL", round(total, 1), "s")
