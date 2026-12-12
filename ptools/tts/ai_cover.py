"""AI 翻唱管线（对齐 AICoverGen）：原曲 → 分离 → 主/和声拆分 → 去混响 → RVC 换声
→ 人声效果（高通+压缩+轻混响）→ 混音（和声轨混回）出片。

用法（在 python-tools 目录下）：
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py all <歌曲源> [--name 曲名] [--pitch 12]
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py separate <src.wav>
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py convert <lead_dry.wav> [--pitch 12] [--model IochiMari]
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py mix <*_vocal_fx.wav>

歌曲源支持：B站 BV 号 / bilibili URL / 本地音频文件。
默认角色模型 ptools/tts/rvc_models/IochiMari/（蔚蓝档案 伊落玛丽 RVC v1）。

依赖两个 venv：
- .venv    ：yt-dlp 下载 + roformer_stems.py 分离 + pedalboard 效果 + ffmpeg 混音
- .venv-rvc：rvc-python 推理（fairseq 老依赖要 pip<24.1 装，独立环境）

产物目录 ptools/tts/covers/<name>/：
  src.wav / vocals.wav / inst.wav / lead.wav / backing.wav / lead_dry.wav /
  <name>_<model>_vocal.wav / <name>_<model>_vocal_fx.wav / <name>.wav / <name>.mp3
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent
ROOT = TTS.parent.parent  # python-tools/
PY_MAIN = ROOT / ".venv" / "Scripts" / "python.exe"
PY_RVC = ROOT / ".venv-rvc" / "Scripts" / "python.exe"
FFMPEG = ROOT / ".venv" / "Scripts" / "ffmpeg.exe"
MODELS_DIR = TTS / "rvc_models"
COVERS = TTS / "covers"
SR = 44100

STEMS = ["inst", "vocals", "lead", "backing", "lead_dry"]


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def step_download(src: str, outdir: Path) -> Path:
    """B站 BV/URL → wav；本地文件直接转 wav。"""
    out = outdir / "src.wav"
    if out.exists():
        return out
    if re.fullmatch(r"BV\w+", src):
        src = f"https://www.bilibili.com/video/{src}"
    if src.startswith("http"):
        run([PY_MAIN, "-m", "yt_dlp", "-x", "--audio-format", "wav",
             "--ffmpeg-location", str(PY_MAIN.parent),
             "-o", str(outdir / "src_raw.%(ext)s"), src])
        (outdir / "src_raw.wav").rename(out)
    else:
        run([FFMPEG, "-y", "-i", src, "-ar", str(SR), str(out)])
    print("src ->", out)
    return out


def step_separate(src: Path, outdir: Path) -> dict:
    """RoFormer 链：inst / vocals / lead+backing / lead_dry（见 roformer_stems.py）。"""
    if not all((outdir / f"{s}.wav").exists() for s in STEMS):
        run([PY_MAIN, TTS / "roformer_stems.py", src, outdir])
    stems = {s: outdir / f"{s}.wav" for s in STEMS}
    print("separate ->", stems)
    return stems


def _rvc_version(pth: Path) -> str:
    """按 emb_phone 维度判 v1(256)/v2(768)，写死 v2 会挂（玛丽模型实为 v1）。"""
    code = ("import torch; sd=torch.load(r'%s',map_location='cpu',weights_only=False)"
            "; w=sd['weight'] if 'weight' in sd else sd"
            "; print('v2' if w['enc_p.emb_phone.weight'].shape[1]==768 else 'v1')" % pth)
    r = subprocess.run([str(PY_RVC), "-c", code], capture_output=True, text=True)
    return r.stdout.strip() or "v2"


def step_convert(voc: Path, outdir: Path, model: str,
                 pitch: int, index_rate: float, out_name: str) -> Path:
    out = outdir / out_name
    if out.exists():
        return out
    model_dir = MODELS_DIR / model
    pth = model_dir / f"{model}.pth"
    ver = _rvc_version(pth)
    cmd = [PY_RVC, "-m", "rvc_python", "cli",
           "-i", voc, "-o", out,
           "-mp", pth,
           "-de", "cuda:0", "-me", "rmvpe", "-v", ver,
           "-pi", str(pitch), "-ir", str(index_rate)]
    idx = next(model_dir.glob("*.index"), None)
    if idx:
        cmd += ["-ip", idx]
    run(cmd)
    print("convert ->", out)
    return out


def step_fx(voc_mari: Path) -> Path:
    """换声干声上效果：afftdn 降噪 → 高通 90Hz → 压缩 4:1 → 轻混响。
    RVC 输出自带嘶嘶底噪，先降噪；混响让它坐进伴奏里。"""
    out = voc_mari.with_name(voc_mari.stem + "_fx.wav")
    if out.exists():
        return out
    dn = voc_mari.with_name(voc_mari.stem + "_dn.wav")
    if not dn.exists():
        run([FFMPEG, "-y", "-i", str(voc_mari), "-af", "afftdn=nf=-25", str(dn)])
    code = r'''
import sys
import numpy as np
import soundfile as sf
from pedalboard import Pedalboard, HighpassFilter, Compressor, Reverb

src, dst = sys.argv[1], sys.argv[2]
y, sr = sf.read(src)
if y.ndim == 1:
    y = y[:, None]
board = Pedalboard([
    HighpassFilter(cutoff_frequency_hz=90),
    Compressor(threshold_db=-15, ratio=4),
    Reverb(room_size=0.2, wet_level=0.22, dry_level=0.85, damping=0.7),
])
out = board(y.T, sr).T
sf.write(dst, out, sr)
print("fx ->", dst)
'''
    run([PY_MAIN, "-c", code, str(dn), str(out)])
    return out


def step_mix(voc_fx: Path, inst: Path, backing: Path, outdir: Path, name: str) -> Path:
    """换声主唱 + 原版和声 + 伴奏 → wav + mp3。"""
    mp3 = outdir / f"{name}.mp3"
    if mp3.exists():
        return mp3
    mix = outdir / f"{name}.wav"
    # 换声干声 RMS 远低于伴奏：三轨先各自 loudnorm 再 amix。
    # 双输入直接喂 loudnorm 会在 EOF 触发 ffmpeg assert，必须分步跑。
    voc_n = outdir / "_voc_n.wav"
    inst_n = outdir / "_inst_n.wav"
    back_n = outdir / "_back_n.wav"
    inputs = [voc_fx]
    vols = ["-16"]  # 主唱最响
    if backing and Path(backing).exists():
        inputs.append(backing)
        vols.append("-19")  # 和声略低于主唱
    inputs.append(inst)
    vols.append("-19")
    ns = []
    for i, (f, v) in enumerate(zip(inputs, vols)):
        n = outdir / f"_n{i}.wav"
        run([FFMPEG, "-y", "-i", str(f), "-af",
             f"loudnorm=I={v}:TP=-2:LRA=11", "-ar", str(SR), str(n)])
        ns.append(n)
    cmd = [FFMPEG, "-y"]
    for n in ns:
        cmd += ["-i", str(n)]
    labels = "".join(f"[{i}:a]" for i in range(len(ns)))
    raw = outdir / "_mix_raw.wav"
    run(cmd + ["-filter_complex",
               f"{labels}amix=inputs={len(ns)}:duration=first:normalize=0",
               "-ar", str(SR), str(raw)])
    run([FFMPEG, "-y", "-i", str(raw),
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), str(mix)])
    run([FFMPEG, "-y", "-i", str(mix), "-codec:a", "libmp3lame", "-b:a", "320k", str(mp3)])
    for t in ns + [raw, voc_n, inst_n, back_n]:
        Path(t).unlink(missing_ok=True)
    print("mix ->", mp3)
    return mp3


def main():
    ap = argparse.ArgumentParser(description="AI 翻唱管线")
    ap.add_argument("step", choices=["all", "download", "separate", "convert", "fx", "mix"])
    ap.add_argument("src", help="BV号/bilibili URL/本地音频(convert 传 lead_dry.wav, mix 传 *_fx.wav)")
    ap.add_argument("--name", default=None, help="曲名（默认源文件名）")
    ap.add_argument("--model", default="IochiMari")
    ap.add_argument("--pitch", type=int, default=12, help="变调半音（男声源→女声默认+12）")
    ap.add_argument("--index-rate", type=float, default=0.5)
    ap.add_argument("--inst", default=None, help="mix：伴奏 wav（默认同目录 inst.wav）")
    ap.add_argument("--backing", default=None, help="mix：和声 wav（默认同目录 backing.wav）")
    a = ap.parse_args()

    if a.step in ("convert", "all"):
        assert (MODELS_DIR / a.model / f"{a.model}.pth").exists(), f"模型缺失: {a.model}"

    if a.step == "convert":
        voc = Path(a.src)
        out = voc.parent / (voc.stem + f"_{a.model}.wav")
        step_convert(voc, voc.parent, a.model, a.pitch, a.index_rate, out.name)
        return
    if a.step == "fx":
        step_fx(Path(a.src))
        return

    name = a.name or Path(a.src).stem
    outdir = COVERS / name
    outdir.mkdir(parents=True, exist_ok=True)

    if a.step == "download":
        step_download(a.src, outdir)
        return
    if a.step == "separate":
        step_separate(Path(a.src), outdir)
        return
    if a.step == "mix":
        voc_fx = Path(a.src)
        inst = Path(a.inst) if a.inst else voc_fx.parent / "inst.wav"
        backing = Path(a.backing) if a.backing else voc_fx.parent / "backing.wav"
        step_mix(voc_fx, inst, backing, voc_fx.parent, name)
        return

    src_wav = step_download(a.src, outdir)
    stems = step_separate(src_wav, outdir)
    voc_mari = step_convert(stems["lead_dry"], outdir, a.model, a.pitch,
                            a.index_rate, f"{name}_{a.model}_vocal.wav")
    voc_fx = step_fx(voc_mari)
    mp3 = step_mix(voc_fx, stems["inst"], stems["backing"], outdir, name)
    print("DONE ->", mp3)


if __name__ == "__main__":
    main()
