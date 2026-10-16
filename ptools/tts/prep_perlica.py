"""佩丽卡韩语 wav -> WAV (32kHz mono s16，v2ProPlus 训练管线) + name2text.list。

源目录 perlica_kr/（48kHz mono，森空岛 wiki 直链），清单 filelist_perlica.txt
（`序号_标题|韩语文本`）。先落到 perlica_wav/，质检后按静音切片到 perlica_sliced/，
训练清单写 perlica_data/name2text.list（指向切片文件名）。

质检：战斗语音带游戏内音效，只保留 SNR≥90dB 且整条≥1.5s 的条目。
切片：比官方默认更碎（-32dB、最短 2s、静音间隔 200ms、切后静音最多留 300ms）。
v4 用官方 4s 门槛，中位仍有 4.6 秒，e10 试听噪声还是重。
文本：整条没切开的沿用原台词；切开的优先按句读标点一一对应，对不上再用
faster-whisper 字级时间戳把原台词对齐到每段，避免整句文本标到 4 秒片段上。
"""
import os
import re
from difflib import SequenceMatcher

import numpy as np
import soundfile as sf

TTS = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(TTS, "perlica_kr")
WAV = os.path.join(TTS, "perlica_wav")
DATA = os.path.join(TTS, "perlica_data")
MIN_SNR_DB = 90.0   # 10% 分位底噪 vs 90% 分位语音。≥90dB = 数字静音底噪
MIN_DUR = 1.5       # 秒；整条门槛，战斗短促吼声既短又脏
MIN_SLICE_SEC = 1.5 # 短于这个的边角丢弃；完整短句（未切开）仍走 MIN_DUR
# v5：比官方 4s 门槛更碎。-32dB 把更轻的气口也当切点
SLICE_THRESHOLD = -32
SLICE_MIN_LENGTH = 2000
SLICE_MIN_INTERVAL = 200
SLICE_HOP = 10
SLICE_MAX_SIL = 300
SLICED = os.path.join(TTS, "perlica_sliced")
HANGUL = re.compile(r"[가-힣]")
os.makedirs(WAV, exist_ok=True)
os.makedirs(DATA, exist_ok=True)
os.makedirs(SLICED, exist_ok=True)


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


def _gsv_root():
    for base in [TTS, os.path.dirname(TTS), os.path.dirname(os.path.dirname(TTS))]:
        cand = os.path.join(base, "third_party", "GPT-SoVITS", "tools", "slicer2.py")
        if os.path.isfile(cand):
            return os.path.dirname(os.path.dirname(cand))
    raise SystemExit("未找到 third_party/GPT-SoVITS/tools/slicer2.py")


def _load_slicer():
    import importlib.util

    path = os.path.join(_gsv_root(), "tools", "slicer2.py")
    spec = importlib.util.spec_from_file_location("slicer2", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Slicer(
        sr=32000,
        threshold=SLICE_THRESHOLD,
        min_length=SLICE_MIN_LENGTH,
        min_interval=SLICE_MIN_INTERVAL,
        hop_size=SLICE_HOP,
        max_sil_kept=SLICE_MAX_SIL,
    )


def _hangul_n(text):
    return len(HANGUL.findall(text))


def _rate_ok(text, dur, floor=MIN_SLICE_SEC, lo=1.0, hi=12.0):
    n = _hangul_n(text)
    if n < 2 or dur < floor:
        return False
    rate = n / max(dur, 1e-3)
    return lo <= rate <= hi


def split_sentences(text):
    """按句末标点切开，省略号先收成一个分隔符。"""
    t = text.replace("...", "…")
    parts = re.split(r"(?<=[\.!?…])\s*", t)
    out = []
    for p in parts:
        p = p.strip()
        if _hangul_n(p):
            out.append(p)
    return out


def _save_slice(chunk, path):
    """与官方 slice_audio.py 相同的轻度归一化，再落 16bit。"""
    chunk = np.asarray(chunk, dtype=np.float64)
    tmp_max = float(np.abs(chunk).max())
    if tmp_max < 1e-8:
        return False
    if tmp_max > 1:
        chunk = chunk / tmp_max
        tmp_max = 1.0
    _max, alpha = 0.9, 0.25
    chunk = (chunk / tmp_max * (_max * alpha)) + (1 - alpha) * chunk
    data = np.clip(chunk * 32767, -32768, 32767).astype(np.int16)
    sf.write(path, data, 32000, subtype="PCM_16")
    return True


def _whisper_words(model, audio):
    segments, _info = model.transcribe(
        audio,
        language="ko",
        word_timestamps=True,
        vad_filter=False,
        beam_size=5,
        condition_on_previous_text=False,
    )
    words = []
    for seg in segments:
        if seg.words:
            words.extend(seg.words)
    return words


def _align_tokens(original, words):
    """把原台词的空格分词对齐到 whisper 字级时间。返回 (tokens, ratio) 或 (None, ratio)。"""
    wh_chars = []
    for w in words:
        chars = [c for c in w.word if not c.isspace()]
        if not chars:
            continue
        t0, t1 = float(w.start), float(w.end)
        if t1 <= t0:
            t1 = t0 + 0.05
        for i, c in enumerate(chars):
            wh_chars.append((c, t0 + (t1 - t0) * (i + 0.5) / len(chars)))
    orig_ns = [(i, c) for i, c in enumerate(original) if not c.isspace()]
    if not orig_ns or not wh_chars:
        return None, 0.0
    a = "".join(c for _, c in orig_ns)
    b = "".join(c for c, _ in wh_chars)
    sm = SequenceMatcher(a=a, b=b, autojunk=False)
    times = [None] * len(orig_ns)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 > i1 and j2 > j1):
            span_j = j2 - j1
            span_i = i2 - i1
            for k in range(span_i):
                j = j1 + min(span_j - 1, k * span_j // span_i)
                times[i1 + k] = wh_chars[j][1]
    known = [i for i, t in enumerate(times) if t is not None]
    if len(known) < max(3, int(0.4 * len(times))):
        return None, sm.ratio()
    for i in range(len(times)):
        if times[i] is not None:
            continue
        prevs = [k for k in known if k < i]
        nexts = [k for k in known if k > i]
        if prevs and nexts:
            p, n = prevs[-1], nexts[0]
            alpha = (i - p) / (n - p)
            times[i] = times[p] * (1 - alpha) + times[n] * alpha
        elif prevs:
            times[i] = times[prevs[-1]]
        else:
            times[i] = times[nexts[0]]
    full = [None] * len(original)
    oi = 0
    for i, ch in enumerate(original):
        if ch.isspace():
            continue
        full[i] = times[oi]
        oi += 1
    tokens = []
    i = 0
    while i < len(original):
        if original[i].isspace():
            i += 1
            continue
        j = i
        while j < len(original) and not original[j].isspace():
            j += 1
        ts = [full[k] for k in range(i, j) if full[k] is not None]
        tokens.append([original[i:j], sum(ts) / len(ts) if ts else None])
        i = j
    known_t = [k for k, tok in enumerate(tokens) if tok[1] is not None]
    if not known_t:
        return None, sm.ratio()
    for k, tok in enumerate(tokens):
        if tok[1] is not None:
            continue
        prevs = [p for p in known_t if p < k]
        nexts = [n for n in known_t if n > k]
        if prevs and nexts:
            p, n = prevs[-1], nexts[0]
            alpha = (k - p) / (n - p)
            tok[1] = tokens[p][1] * (1 - alpha) + tokens[n][1] * alpha
        elif prevs:
            tok[1] = tokens[prevs[-1]][1]
        else:
            tok[1] = tokens[nexts[0]][1]
    return tokens, sm.ratio()


def _assign(tokens, spans):
    groups = [[] for _ in spans]
    for txt, t in tokens:
        best, bestd = 0, 1e9
        for i, (a, b) in enumerate(spans):
            if a <= t <= b:
                best, bestd = i, 0
                break
            d = a - t if t < a else t - b
            if d < bestd:
                best, bestd = i, d
        groups[best].append(txt)
    return [" ".join(g).strip() for g in groups]


def _proportional(original, durs):
    """识别对不齐时，按每段时长把原台词顺序摊开，保证用的还是原文。"""
    tokens = [t for t in original.split() if t]
    if not tokens:
        return [""] * len(durs)
    weights = [max(d, 0.3) for d in durs]
    total_c = sum(len(HANGUL.findall(t)) or 1 for t in tokens)
    total_d = sum(weights)
    groups = [[] for _ in durs]
    gi = 0
    acc = 0.0
    budget = total_c * weights[0] / total_d
    for tok in tokens:
        groups[gi].append(tok)
        acc += len(HANGUL.findall(tok)) or 1
        if gi < len(durs) - 1 and acc >= budget:
            gi += 1
            budget += total_c * weights[gi] / total_d
    return [" ".join(g).strip() for g in groups]


def _enough(texts, durs):
    flags = [_rate_ok(t, d) for t, d in zip(texts, durs)]
    return sum(flags) >= 1 and sum(flags) * 2 >= len(flags)


def _texts_for(original, spans, durs, words):
    """返回 (texts, method)。字速不合格的段由调用方丢掉，文本一律来自原台词。"""
    if len(spans) == 1:
        return [original.strip()], "whole"
    sents = split_sentences(original)
    if len(sents) == len(spans):
        short = [d < MIN_SLICE_SEC for d in durs]
        flags = [_rate_ok(s, d) for s, d in zip(sents, durs)]
        if any(flags) and all(ok or sh for ok, sh in zip(flags, short)):
            return sents, "punct"
    tokens, ratio = _align_tokens(original, words) if words else (None, 0.0)
    if tokens is not None and ratio >= 0.45:
        aligned = _assign(tokens, spans)
        if _enough(aligned, durs):
            return aligned, "align %.2f" % ratio
    spread = _proportional(original, durs)
    if _enough(spread, durs):
        return spread, "spread"
    return spread, "spread"


def _load_whisper():
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "0")
    import torch
    from faster_whisper import WhisperModel

    if torch.cuda.is_available():
        try:
            print("loading faster-whisper medium on cuda float16", flush=True)
            return WhisperModel("medium", device="cuda", compute_type="float16")
        except Exception as e:
            print("cuda whisper failed, fallback cpu:", type(e).__name__, e, flush=True)
    print("loading faster-whisper medium on cpu int8", flush=True)
    return WhisperModel("medium", device="cpu", compute_type="int8")


def _pieces(slicer, audio):
    pieces = []
    for c in slicer.slice(audio):
        if isinstance(c, list):
            wav, start, end = c
            t0, t1 = start / 32000.0, end / 32000.0
        else:
            wav = c
            t0, t1 = 0.0, len(np.asarray(wav)) / 32000.0
        pieces.append((wav, t0, t1, len(np.asarray(wav)) / 32000.0))
    return pieces


def slice_kept(kept, slicer):
    """kept: [(stem, text, audio float32)]。返回 name2text 行和报告行。"""
    for f in os.listdir(SLICED):
        if f.endswith(".wav"):
            os.remove(os.path.join(SLICED, f))
    model = None
    lines, report = [], []
    for stem, text, audio in kept:
        pieces = _pieces(slicer, audio)
        if not pieces:
            report.append(f"DROP {stem}\tempty")
            continue
        spans = [(p[1], p[2]) for p in pieces]
        durs = [p[3] for p in pieces]
        sents = split_sentences(text)
        short = [d < MIN_SLICE_SEC for d in durs]
        flags = [_rate_ok(s, d) for s, d in zip(sents, durs)] if len(sents) == len(pieces) else []
        punct_ok = len(pieces) == 1 or (
            len(flags) == len(pieces) and any(flags) and all(ok or sh for ok, sh in zip(flags, short))
        )
        words = []
        if not punct_ok:
            if model is None:
                model = _load_whisper()
            words = _whisper_words(model, audio)
        texts, method = _texts_for(text, spans, durs, words)
        kept_n = 0
        for idx, ((wav, t0, t1, dur), slice_text) in enumerate(zip(pieces, texts)):
            slice_text = slice_text.strip()
            if method.startswith("align"):
                # 时间戳把后文堆进短切片时字速会飙到 9 以上，这种段对不齐，丢掉
                ok = _rate_ok(slice_text, dur, lo=1.0, hi=9.2)
            elif method == "whole":
                ok = _rate_ok(slice_text, dur, floor=MIN_DUR)
            else:
                ok = _rate_ok(slice_text, dur)
            if not ok:
                report.append(f"SKIP {stem}_{idx:02d}\t{dur:.1f}s\t{method}\t{slice_text[:40]}")
                continue
            name = f"{stem}_{idx:02d}.wav"
            if not _save_slice(wav, os.path.join(SLICED, name)):
                continue
            lines.append(f"{name}|perlica|ko|{slice_text}")
            report.append(f"OK   {name}\t{dur:.1f}s\t{t0:.1f}-{t1:.1f}\t{method}\t{slice_text}")
            kept_n += 1
        if kept_n == 0:
            report.append(f"DROP {stem}\tall slices rejected ({method})")
    return lines, report


list_path = os.path.join(DATA, "name2text.list")
filelist = os.path.join(TTS, "filelist_perlica.txt")
if not os.path.exists(filelist):
    raise SystemExit("缺少 filelist_perlica.txt，请先运行 download_voices_perlica.py")

kept = []
dropped = []
with open(filelist, encoding="utf-8") as fh:
    for line in fh:
        line = line.strip()
        if not line or line.endswith(".txt") or "\\" in line:
            continue
        name, text = line.split("|", 1)
        wav_file = os.path.join(WAV, name + ".wav")
        if not os.path.exists(wav_file):
            dropped.append(f"{name}\tmissing wav")
            continue
        snr, dur = quality(wav_file)
        if snr < MIN_SNR_DB or dur < MIN_DUR:
            dropped.append(f"{name}\tsnr={snr:.0f}dB dur={dur:.1f}s")
            continue
        audio, sr = sf.read(wav_file, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(1)
        if sr != 32000:
            dropped.append(f"{name}\tunexpected sr {sr}")
            continue
        kept.append((name, text, audio))

print(f"quality keep {len(kept)} drop {len(dropped)}", flush=True)
lines, report = slice_kept(kept, _load_slicer())
with open(list_path, "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
with open(os.path.join(TTS, "perlica_dropped.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(dropped) + "\n")
with open(os.path.join(TTS, "perlica_slice_report.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(report) + "\n")
print("wrote", list_path, len(lines), "slices; quality-dropped", len(dropped))

total = 0.0
for line in lines:
    name = line.split("|", 1)[0]
    with sf.SoundFile(os.path.join(SLICED, name)) as s:
        total += len(s) / s.samplerate
print("TOTAL", round(total, 1), "s", len(lines), "slices")
