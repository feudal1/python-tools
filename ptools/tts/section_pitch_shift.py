import argparse
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

FFMPEG = Path(__file__).resolve().parents[2] / ".venv" / "Scripts" / "ffmpeg.exe"


def parse_sections(text):
    sections = []
    for part in text.split(","):
        if not part.strip():
            continue
        start, end, semitones = part.split(":")
        sections.append((float(start), float(end), float(semitones)))
    sections.sort()
    for i, (start, end, _) in enumerate(sections):
        if end <= start:
            raise ValueError(f"bad section: {part}")
        if i and start < sections[i - 1][1]:
            raise ValueError("sections overlap")
    return sections


def render_variant(src, path, semitones):
    factor = 2.0 ** (semitones / 12.0)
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


def mix_sections(variants, sections, sr, fade=0.03):
    base = variants[0.0]
    n = len(base)
    selection = np.zeros(n, dtype=np.float32)
    for start, end, semitones in sections:
        a = max(0, min(n, int(round(start * sr))))
        b = max(0, min(n, int(round(end * sr))))
        selection[a:b] = semitones

    out = np.empty_like(base)
    keys = sorted(variants)
    chunk = sr * 5
    for start in range(0, n, chunk):
        end = min(n, start + chunk)
        sel = selection[start:end]
        dst = np.zeros_like(base[start:end])
        for key in keys:
            mask = sel == key
            if np.any(mask):
                dst[mask] = variants[key][start:end][mask]
        out[start:end] = dst

    changes = np.flatnonzero(selection[1:] != selection[:-1]) + 1
    half = max(1, int(fade * sr / 2))
    for center in changes:
        old = float(selection[center - 1])
        new = float(selection[center])
        if old not in variants or new not in variants:
            continue
        start = max(0, int(center) - half)
        end = min(n, int(center) + half)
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
    ap.add_argument("sections", help="start:end:semitones,start:end:semitones")
    ap.add_argument("--fade", type=float, default=0.03)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    src = Path(a.src)
    dst = Path(a.dst)
    sections = parse_sections(a.sections)
    y, sr = sf.read(src, dtype="float32")
    keys = sorted({0.0} | {s for _, _, s in sections})
    variants = {0.0: y}
    for key in keys:
        if key == 0.0:
            continue
        vp = dst.with_name(src.stem + f"_sec{key:+g}.wav")
        if not vp.exists() or a.force:
            print("render", key, "semitones ->", vp)
            render_variant(src, vp, key)
        vy, vsr = sf.read(vp, dtype="float32")
        if vsr != sr:
            raise RuntimeError(f"sample rate mismatch: {vp}")
        variants[key] = fit_shape(vy, y.shape)

    out = mix_sections(variants, sections, sr, a.fade)
    sf.write(dst, out, sr, subtype="PCM_16")
    print("sections ->", dst)


if __name__ == "__main__":
    main()
