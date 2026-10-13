"""MDX 人声分离清洗佩丽卡韩语语音（UVR-MDX-NET-Voc_FT, TorchScript）。

流程: 48k wav -> 44.1k -> STFT(n_fft=6144, hop=1024) -> 幅度谱按 (4, 3072, 256) 分块
-> 模型出人声幅度谱 -> 混合相位 istft -> 人声 wav -> 重采样 48k。
模型: ~/.cache/mdx/UVR-MDX-NET-Voc_FT.pt（hf-mirror.com/mediainbox/uvr-mdx-models）

用法:
  python mdx_wash.py <单个文件测试>
  python mdx_wash.py --all  （清洗 perlica_kr/ 全部到 perlica_kr_mdx/）
"""
import sys
import types
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

TTS = Path(__file__).resolve().parent
MODEL = Path.home() / ".cache" / "mdx" / "UVR-MDX-NET-Voc_FT.pt"
SRC_DIR = TTS / "perlica_kr"
DST_DIR = TTS / "perlica_kr_mdx"
SR_MODEL = 44100
N_FFT, HOP, DIM_C, DIM_F, DIM_T = 6144, 1024, 4, 3072, 256


def _load():
    m = torch.jit.load(str(MODEL), map_location="cuda" if torch.cuda.is_available() else "cpu")
    m.eval()
    return m


def _resample(x, sr_from, sr_to):
    if sr_from == sr_to:
        return x
    import librosa

    return librosa.resample(x, orig_sr=sr_from, target_sr=sr_to, res_type="soxr_hq")


def mdx_vocal(model, wav: np.ndarray) -> np.ndarray:
    """wav: float32 mono @ SR_MODEL；返回同长度人声。"""
    device = next(model.parameters()).device
    x = torch.from_numpy(wav.astype(np.float32))
    window = torch.hann_window(N_FFT).to(device)
    spec = torch.stft(x.to(device), N_FFT, HOP, window=window, return_complex=True)  # (F, T)
    mag = spec.abs()[:DIM_F]  # (3073→3072, 丢 Nyquist bin 对齐 dim_f)
    T = mag.shape[-1]
    # 短条目补齐到 4*256 帧的整数倍，输出后再裁回
    need = DIM_C * DIM_T
    n_chunks = (T + DIM_T - 1) // DIM_T
    n_groups = max(1, n_chunks // DIM_C)
    pad_t = n_groups * DIM_C * DIM_T
    mag = torch.cat([mag, torch.zeros(DIM_F, pad_t - T, device=mag.device)], dim=1)
    # (F, pad_t) -> (n_groups, 4, 3072, 256)：连续 4 个时间块进通道维
    chunks = mag.reshape(DIM_F, -1, DIM_T).permute(1, 0, 2)  # (n_chunks', F, 256)
    groups = chunks.reshape(-1, DIM_C, DIM_F, DIM_T)  # (n_groups, 4, F, 256)
    outs = []
    with torch.no_grad():
        for i in range(0, groups.shape[0], 8):
            outs.append(model(groups[i : i + 8]))
    voc = torch.cat(outs, 0)  # (n_groups, 4, F, 256)
    voc = voc.reshape(-1, DIM_F, DIM_T).permute(1, 0, 2).reshape(DIM_F, -1)[:, :T]  # (F, T)
    voc = torch.cat([voc, torch.zeros(1, T, device=voc.device)], dim=0)  # 补回 Nyquist bin（置零）
    phase = torch.exp(torch.angle(spec) * 1j)
    vocal_spec = (voc * phase).cpu()
    voc_wav = torch.istft(vocal_spec, N_FFT, HOP, window=window.cpu(), length=len(wav))
    return voc_wav.numpy()


def process_file(model, src: Path, dst: Path):
    a, sr = sf.read(str(src), dtype="float32")
    if a.ndim > 1:
        a = a.mean(1)
    a44 = _resample(a, sr, SR_MODEL)
    out = mdx_vocal(model, a44)
    peak = np.abs(out).max() or 1.0
    if peak > 1.0:
        out = out / peak
    out48 = _resample(out, SR_MODEL, 48000)
    sf.write(str(dst), out48, 48000)
    return len(out48) / 48000


def snr_db(x: np.ndarray, sr: int) -> float:
    win = int(0.05 * sr)
    n = len(x) // win
    if n < 2:
        return 0.0
    r = np.sqrt((x[: n * win].reshape(n, win) ** 2).mean(1))
    return 20 * np.log10(np.percentile(r, 90) / max(np.percentile(r, 10), 1e-6))


def main():
    model = _load()
    if len(sys.argv) > 1 and sys.argv[1] != "--all":
        src = Path(sys.argv[1])
        dst = Path(sys.argv[2]) if len(sys.argv) > 2 else TTS / (src.stem + "_mdx.wav")
        process_file(model, src, dst)
        print("done ->", dst)
        return
    DST_DIR.mkdir(exist_ok=True)
    for f in sorted(SRC_DIR.glob("*.wav")):
        dst = DST_DIR / f.name
        if dst.exists():
            continue
        a, sr = sf.read(str(f), dtype="float32")
        if a.ndim > 1:
            a = a.mean(1)
        process_file(model, f, dst)
        b, _ = sf.read(str(dst), dtype="float32")
        print(f"{f.stem}: {snr_db(a, 48000):.0f}dB -> {snr_db(b, 48000):.0f}dB", flush=True)
    print("ALL DONE ->", DST_DIR)


if __name__ == "__main__":
    main()
