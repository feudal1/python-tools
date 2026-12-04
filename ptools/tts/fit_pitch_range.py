import argparse
import subprocess
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from rvc_python.lib.rmvpe import RMVPE

FFMPEG = Path(__file__).resolve().parents[2] / ".venv" / "Scripts" / "ffmpeg.exe"
RMVPE_MODEL = Path(__file__).resolve().parents[2] / ".venv-rvc" / "lib" / "site-packages" / "rvc_python" / "base_model" / "rmvpe.pt"


def octave_shift_for(f0, lo, hi):
    k = 0
    while f0 * (2 ** k) < lo:
        k += 1
    while f0 * (2 ** k) >= hi:
        k -= 1
    return k


def smooth_octave_path(f0, lo, hi, switch_penalty, max_octave=1):
    states = np.arange(-max_octave, max_octave + 1, dtype=np.int8)
    n = len(f0)
    raw = np.zeros(n, dtype=np.int8)
    voiced = f0 > 0
    for i in np.flatnonzero(voiced):
        raw[i] = np.clip(octave_shift_for(float(f0[i]), lo, hi), -max_octave, max_octave)

    emission = np.zeros((n, len(states)), dtype=np.float32)
    for i in np.flatnonzero(voiced):
        emission[i, :] = (states != raw[i]).astype(np.float32)

    cost = np.zeros((n, len(states)), dtype=np.float32)
    back = np.zeros((n, len(states)), dtype=np.int8)
    cost[0] = emission[0]
    for i in range(1, n):
        transition = cost[i - 1][:, None] + switch_penalty * (states[:, None] != states[None, :])
        back[i] = np.argmin(transition, axis=0)
        cost[i] = emission[i] + transition[back[i], np.arange(len(states))]

    labels = np.zeros(n, dtype=np.int8)
    state = int(np.argmin(cost[-1]))
    labels[-1] = states[state]
    for i in range(n - 1, 0, -1):
        state = int(back[i, state])
        labels[i - 1] = states[state]
    return labels, raw, voiced, states


def label_runs(labels, duration, hop=0.01):
    runs = []
    start = 0
    for i in range(1, len(labels)):
        if labels[i] != labels[start]:
            runs.append((start * hop, i * hop, int(labels[start])))
            start = i
    runs.append((start * hop, duration, int(labels[start])))
    return [(s, e, k) for s, e, k in runs if e > s]


def analyze(f0, labels, lo, hi, voiced):
    if not np.any(voiced):
        return {}
    fitted = f0[voiced] * (2.0 ** labels[voiced].astype(np.float32))
    original = f0[voiced]
    return {
        "voiced": round(float(np.mean(voiced)), 3),
        "src_p10": round(float(np.percentile(original, 10)), 1),
        "src_p50": round(float(np.percentile(original, 50)), 1),
        "src_p90": round(float(np.percentile(original, 90)), 1),
        "fit_p10": round(float(np.percentile(fitted, 10)), 1),
        "fit_p50": round(float(np.percentile(fitted, 50)), 1),
        "fit_p90": round(float(np.percentile(fitted, 90)), 1),
        "fit_in_range": round(float(np.mean((fitted >= lo) & (fitted < hi))), 3),
        "shift_down": round(float(np.mean(labels[voiced] < 0)), 3),
        "shift_same": round(float(np.mean(labels[voiced] == 0)), 3),
        "shift_up": round(float(np.mean(labels[voiced] > 0)), 3),
    }


def render_variant(src, path, octave):
    factor = 2.0 ** octave
    af = f"rubberband=pitch={factor:.9f}:pitchq=quality:formant=preserved:smoothing=on:transients=smooth"
    subprocess.run([str(FFMPEG), "-y", "-i", str(src.resolve()), "-af", af, str(path.resolve())],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def fit_shape(y, shape):
    if y.shape == shape:
        return y
    n = shape[0]
    if len(y) < n:
        pad = [(0, n - len(y))] + [(0, 0)] * (y.ndim - 1)
        y = np.pad(y, pad)
    else:
        y = y[:n]
    if y.ndim != len(shape):
        if y.ndim == 1 and len(shape) == 2:
            y = np.repeat(y[:, None], shape[1], axis=1)
        elif y.ndim == 2 and len(shape) == 1:
            y = y.mean(axis=1)
    if y.ndim == 2 and len(shape) == 2 and y.shape[1] != shape[1]:
        y = y[:, :shape[1]] if y.shape[1] > shape[1] else np.repeat(y, shape[1], axis=1)[:, :shape[1]]
    return y


def mix_variants(labels, variants, sr, hop=0.01, fade=0.02):
    keys = sorted(variants)
    base = variants[0]
    n = len(base)
    out = np.empty_like(base)
    positions = np.clip((np.arange(n, dtype=np.float64) / (sr * hop)).astype(np.int32), 0, len(labels) - 1)
    sample_labels = labels[positions]
    chunk = sr * 5
    for start in range(0, n, chunk):
        end = min(n, start + chunk)
        sl = sample_labels[start:end]
        dst = np.empty_like(base[start:end])
        dst[:] = 0
        for k in keys:
            mask = sl == k
            if np.any(mask):
                dst[mask] = variants[k][start:end][mask]
        out[start:end] = dst

    boundaries = np.flatnonzero(labels[1:] != labels[:-1]) + 1
    half = max(1, int(fade * sr / 2))
    for b in boundaries:
        center = int(round(b * hop * sr))
        old = int(labels[b - 1])
        new = int(labels[b])
        if old not in variants or new not in variants:
            continue
        start = max(0, center - half)
        end = min(n, center + half)
        if end <= start:
            continue
        alpha = np.linspace(0.0, 1.0, end - start, dtype=np.float32)
        if base.ndim == 2:
            alpha = alpha[:, None]
        out[start:end] = (1 - alpha) * variants[old][start:end] + alpha * variants[new][start:end]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--lo", type=float, default=240.0)
    ap.add_argument("--hi", type=float, default=500.0)
    ap.add_argument("--switch-penalty", type=float, default=2.0)
    ap.add_argument("--max-octave", type=int, default=1)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    src = Path(a.src)
    dst = Path(a.dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cache = dst.with_suffix(".f0.npz")

    y, sr = sf.read(src, dtype="float32")
    y_mono = y.mean(axis=1) if y.ndim > 1 else y
    duration = len(y_mono) / sr

    if cache.exists() and not a.force:
        z = np.load(cache)
        f0 = z["f0"]
    else:
        y16 = librosa.resample(y_mono.astype(np.float32), orig_sr=sr, target_sr=16000)
        model = RMVPE(str(RMVPE_MODEL), is_half=False, device="cuda")
        f0 = model.infer_from_audio(y16, thred=0.03).astype(np.float32)
        np.savez(cache, f0=f0)

    labels, raw, voiced, states = smooth_octave_path(f0, a.lo, a.hi, a.switch_penalty, a.max_octave)
    runs = label_runs(labels, duration)
    stats = analyze(f0, labels, a.lo, a.hi, voiced)
    stats["runs"] = len(runs)
    stats["switches_per_min"] = round((len(runs) - 1) / duration * 60, 1)

    needed = sorted(int(x) for x in np.unique(labels))
    variants = {0: y}
    for k in needed:
        if k == 0:
            continue
        vp = dst.with_name(dst.stem + f"_rb{k:+d}.wav")
        if not vp.exists() or a.force:
            print("render octave", k, "->", vp)
            render_variant(src, vp, k)
        vy, vsr = sf.read(vp, dtype="float32")
        if vsr != sr:
            raise RuntimeError(f"sample rate mismatch: {vp}")
        variants[k] = fit_shape(vy, y.shape)

    out = mix_variants(labels, variants, sr)
    sf.write(dst, out, sr, subtype="PCM_16")
    print("fit ->", dst)
    print(stats)


if __name__ == "__main__":
    main()
