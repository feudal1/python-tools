"""AI 翻唱管线：原曲 → 人声分离 → RVC 换声 → 混音出片。

用法（在 python-tools 目录下）：
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py all <歌曲源> [--name 曲名] [--pitch 12]
  .venv\\Scripts\\python.exe ptools/tts/ai_cover.py separate <wav>   # 只分离
  .venv-rvc\\Scripts\\python.exe ptools/tts/ai_cover.py convert <vocal.wav> [--pitch 12] [--model IochiMari]

歌曲源支持：B站 BV 号 / bilibili URL / 本地音频文件。
默认角色模型 ptools/tts/rvc_models/IochiMari/（蔚蓝档案 伊落玛丽 RVC v2）。

依赖两个 venv：
- .venv    ：yt-dlp 下载 + mdx_stems.py 分离 + ffmpeg 混音（已装）
- .venv-rvc：rvc-python 推理（fairseq 老依赖要 pip<24.1 装，独立环境）

产物目录 ptools/tts/covers/<name>/：src.wav / vocals.wav / inst.wav / <name>_mari.wav / <name>_mari.mp3
"""
import argparse
import os
import re
import shutil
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


def run(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def step_download(src: str, outdir: Path, name: str) -> Path:
    """B站 BV/URL → wav；本地文件直接转 wav。"""
    out = outdir / "src.wav"
    if out.exists():
        return out
    if re.fullmatch(r"BV\w+", src):
        src = f"https://www.bilibili.com/video/{src}"
    if src.startswith("http"):
        raw = outdir / "src_raw"
        run([PY_MAIN, "-m", "yt_dlp", "-x", "--audio-format", "wav",
             "-o", str(raw) + ".%(ext)s", src])
        cand = outdir / "src_raw.wav"
        cand.rename(out)
    else:
        run([FFMPEG, "-y", "-i", src, "-ar", str(SR), str(out)])
    print("src ->", out)
    return out


def step_separate(src: Path, outdir: Path) -> tuple[Path, Path]:
    """MDX 双模型分离出 (vocals.wav, inst.wav)。github 不通所以不用 audio-separator。"""
    voc, inst = outdir / "vocals.wav", outdir / "inst.wav"
    if voc.exists() and inst.exists():
        return voc, inst
    run([PY_MAIN, TTS / "mdx_stems.py", src, outdir])
    print("separate ->", voc, inst)
    return voc, inst


def _rvc_version(pth: Path) -> str:
    """按 emb_phone 维度判 v1(256)/v2(768)，写死 v2 会挂（玛丽模型实为 v1）。"""
    code = ("import torch; sd=torch.load(r'%s',map_location='cpu',weights_only=False)"
            "; w=sd['weight'] if 'weight' in sd else sd"
            "; print('v2' if w['enc_p.emb_phone.weight'].shape[1]==768 else 'v1')" % pth)
    r = subprocess.run([str(PY_RVC), "-c", code], capture_output=True, text=True)
    return r.stdout.strip() or "v2"


def step_convert(voc: Path, outdir: Path, name: str, model: str,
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


def step_mix(voc_mari: Path, inst: Path, outdir: Path, name: str) -> Path:
    """人声增益对齐 + 叠加伴奏 → wav + mp3。"""
    mp3 = outdir / f"{name}.mp3"
    if mp3.exists():
        return mp3
    mix = outdir / f"{name}.wav"
    # 换声干声 RMS 远低于伴奏：两轨先各自 loudnorm 到目标响度（人声高 ~3dB）再 amix。
    # 双输入直接喂 loudnorm 会在 EOF 触发 ffmpeg assert，必须分步跑。
    voc_n, inst_n = outdir / "_voc_n.wav", outdir / "_inst_n.wav"
    run([FFMPEG, "-y", "-i", str(voc_mari), "-af",
         "loudnorm=I=-16:TP=-2:LRA=11", "-ar", str(SR), str(voc_n)])
    run([FFMPEG, "-y", "-i", str(inst), "-af",
         "loudnorm=I=-19:TP=-2:LRA=11", "-ar", str(SR), str(inst_n)])
    run([FFMPEG, "-y", "-i", str(voc_n), "-i", str(inst_n),
         "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0",
         "-ar", str(SR), str(outdir / "_mix_raw.wav")])
    run([FFMPEG, "-y", "-i", str(outdir / "_mix_raw.wav"),
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), str(mix)])
    run([FFMPEG, "-y", "-i", str(mix), "-codec:a", "libmp3lame", "-b:a", "320k", str(mp3)])
    for t in (voc_n, inst_n, outdir / "_mix_raw.wav"):
        t.unlink(missing_ok=True)
    print("mix ->", mp3)
    return mp3


def main():
    ap = argparse.ArgumentParser(description="AI 翻唱管线")
    ap.add_argument("step", choices=["all", "download", "separate", "convert", "mix"])
    ap.add_argument("src", help="BV号/bilibili URL/本地音频(convert|mix 时传 vocal/inst wav)")
    ap.add_argument("--name", default=None, help="曲名（默认源文件名）")
    ap.add_argument("--model", default="IochiMari")
    ap.add_argument("--pitch", type=int, default=12, help="变调半音（男声源→女声默认+12）")
    ap.add_argument("--index-rate", type=float, default=0.7)
    a = ap.parse_args()

    model_dir = MODELS_DIR / a.model
    assert (model_dir / f"{a.model}.pth").exists(), f"模型缺失: {model_dir}"

    if a.step == "convert":
        voc = Path(a.src)
        out = voc.parent / (voc.stem + f"_{a.model}.wav")
        step_convert(voc, voc.parent, voc.stem, a.model, a.pitch, a.index_rate, out.name)
        return

    name = a.name or Path(a.src).stem
    outdir = COVERS / name
    outdir.mkdir(parents=True, exist_ok=True)

    if a.step == "download":
        step_download(a.src, outdir, name)
        return
    if a.step == "separate":
        step_separate(Path(a.src), outdir)
        return
    if a.step == "mix":
        voc_mari = Path(a.src)
        inst = voc_mari.parent / "inst.wav"
        step_mix(voc_mari, inst, outdir, name)
        return

    src_wav = step_download(a.src, outdir, name)
    voc, inst = step_separate(src_wav, outdir)
    voc_mari = step_convert(voc, outdir, name, a.model, a.pitch, a.index_rate,
                            f"{name}_{a.model}_vocal.wav")
    mp3 = step_mix(voc_mari, inst, outdir, name)
    print("DONE ->", mp3)


if __name__ == "__main__":
    main()
