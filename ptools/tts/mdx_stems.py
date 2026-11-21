"""MDX 双模型人声/伴奏分离（UVR-MDX-NET-Voc_FT + UVR-MDX-NET-Inst_HQ_4, TorchScript）。

模型: ~/.cache/mdx/*.pt + 同名 .json（含 n_fft/dim_f 等，两模型参数不同）
      （hf-mirror.com/mediainbox/uvr-mdx-models）
用法:
  python mdx_stems.py <src.wav> <out_dir>   # 出 vocals.wav + inst.wav
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

MODEL_DIR = Path.home() / ".cache" / "mdx"
VOC = "UVR-MDX-NET-Voc_FT"
INST = "UVR-MDX-NET-Inst_HQ_4"


def _load(name):
    cfg = json.loads((MODEL_DIR / f"{name}.json").read_text())
    m = torch.jit.load(str(MODEL_DIR / f"{name}.pt"),
                       map_location="cuda" if torch.cuda.is_available() else "cpu")
    m.eval()
    return m, cfg


def _resample(x, sr_from, sr_to):
    if sr_from == sr_to:
        return x
    import librosa
    return librosa.resample(x, orig_sr=sr_from, target_sr=sr_to, res_type="soxr_hq")


def mdx_stem(model, cfg, wav: np.ndarray) -> np.ndarray:
    """wav: float32 mono @ cfg sample_rate → 同长度目标 stem。"""
    n_fft, hop = cfg["n_fft"], cfg["hop"]
    dim_c, dim_f, dim_t = cfg["dim_c"], cfg["dim_f"], cfg["dim_t"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    x = torch.from_numpy(wav.astype(np.float32))
    window = torch.hann_window(n_fft).to(device)
    spec = torch.stft(x.to(device), n_fft, hop, window=window, return_complex=True)
    mag = spec.abs()[:dim_f]
    T = mag.shape[-1]
    n_groups = max(1, (T + dim_c * dim_t - 1) // (dim_c * dim_t))
    pad_t = n_groups * dim_c * dim_t
    mag = torch.cat([mag, torch.zeros(dim_f, pad_t - T, device=device)], dim=1)
    chunks = mag.reshape(dim_f, -1, dim_t).permute(1, 0, 2)
    groups = chunks.reshape(-1, dim_c, dim_f, dim_t)
    outs = []
    with torch.no_grad():
        for i in range(0, groups.shape[0], 8):
            outs.append(model(groups[i : i + 8]))
    out_mag = torch.cat(outs, 0)
    out_mag = out_mag.reshape(-1, dim_f, dim_t).permute(1, 0, 2).reshape(dim_f, -1)[:, :T]
    n_bins = spec.shape[0]
    out_mag = torch.cat([out_mag, torch.zeros(n_bins - dim_f, T, device=device)], dim=0)
    phase = torch.exp(torch.angle(spec) * 1j)
    out = torch.istft((out_mag * phase).cpu(), n_fft, hop, window=window.cpu(), length=len(wav))
    return out.numpy()


def run(src: Path, outdir: Path):
    a, sr = sf.read(str(src), dtype="float32")
    if a.ndim > 1:
        a = a.mean(1)
    voc_m, voc_cfg = _load(VOC)
    a44 = _resample(a, sr, voc_cfg["sample_rate"])
    voc = mdx_stem(voc_m, voc_cfg, a44)
    inst_m, inst_cfg = _load(INST)
    inst = mdx_stem(inst_m, inst_cfg, a44)
    # Inst 直出 + 原曲-人声残差 取平均，补 Inst 模型漏掉的尾音
    resid = a44 - voc
    inst = (inst + resid) * 0.5
    for name, x in [("vocals", voc), ("inst", inst)]:
        p = np.abs(x).max() or 1.0
        if p > 1.0:
            x = x / p
        sf.write(str(outdir / f"{name}.wav"), _resample(x, voc_cfg["sample_rate"], sr), sr)
    print("done ->", outdir)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
