"""RoFormer 翻唱前端分离（AICoverGen 同款链）：

  src → vocals(roformer vocals) + inst(roformer instrumental)
      → karaoke(vocals) → lead + backing（和声分离，只转 lead，backing 混回去保留合唱厚度）
      → deverb(lead) → lead_dry（去混响，换声咬字才清楚）

模型目录 ~/.cache/audio-separator/（github 不通，hf-mirror 手动下好，文件名按
audio-separator models.json 映射；download_checks.json 放全键空壳防联网查表）。
用法: python roformer_stems.py <src.wav> <out_dir>
产物: inst.wav / vocals.wav / lead.wav / backing.wav / lead_dry.wav
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("AUDIO_SEPARATOR_MODEL_DIR",
                      str(Path.home() / ".cache" / "audio-separator"))
# ffmpeg 在 venv Scripts 里（audio-separator 启动时要查）
os.environ["PATH"] = os.environ.get("PATH", "") + os.pathsep + str(
    Path(sys.executable).parent)

from audio_separator.separator import Separator  # noqa: E402

MODEL_DIR = Path(os.environ["AUDIO_SEPARATOR_MODEL_DIR"])
VOC_CKPT = "mel_band_roformer_vocals_becruily.ckpt"
INST_CKPT = "mel_band_roformer_instrumental_becruily.ckpt"
KARA_CKPT = "bs_roformer_karaoke_frazer_becruily.ckpt"
DEV_CKPT = "deverb_bs_roformer_8_384dim_10depth.ckpt"


def _sep(outdir: Path) -> Separator:
    return Separator(output_dir=str(outdir), output_format="wav",
                     model_file_dir=str(MODEL_DIR), use_soundfile=True)


def _stem(outputs, outdir: Path, *keys):
    """按文件名里括号包裹的 stem 名匹配，如 src_(vocals)_model.wav。"""
    for f in outputs:
        p = Path(f)
        if not p.is_absolute():
            p = outdir / p
        n = p.name.lower()
        if any(f"({k})" in n for k in keys):
            return p
    raise RuntimeError(f"stem not found: {outputs}")


def _rest(outputs, outdir: Path, *picked):
    """outputs 里没被挑走的那个（当第二轨用）。"""
    ps = [Path(f) if Path(f).is_absolute() else outdir / f for f in outputs]
    rest = [p for p in ps if p not in picked]
    return rest[0] if rest else None


def _save(p: Path, dst: Path):
    dst = Path(dst)
    if dst.exists():
        dst.unlink()
    p.rename(dst)


def _run_one(model: str, src: Path, outdir: Path):
    s = _sep(outdir)
    s.load_model(model)
    return s.separate(str(src))


def run(src: Path, outdir: Path):
    outdir = Path(outdir)
    # 1) 人声/伴奏
    outs = _run_one(VOC_CKPT, src, outdir)
    _save(_stem(outs, outdir, "vocals"), outdir / "vocals.wav")
    _stem(outs, outdir, "instrumental", "other", "karaoke")  # 另一轨丢掉
    outs = _run_one(INST_CKPT, src, outdir)
    _save(_stem(outs, outdir, "instrumental", "inst"), outdir / "inst.wav")
    # 2) 和声分离：karaoke 模型吃进人声轨 → (vocals)=lead主唱 + 另一轨=backing和声
    outs = _run_one(KARA_CKPT, outdir / "vocals.wav", outdir)
    lead = _stem(outs, outdir, "vocals", "vocal")
    _save(lead, outdir / "lead.wav")
    back = _rest(outs, outdir, lead)
    if back:
        _save(back, outdir / "backing.wav")
    # 3) 主唱去混响（stem 名 noreverb）→ RVC 输入
    outs = _run_one(DEV_CKPT, outdir / "lead.wav", outdir)
    dry = None
    try:
        dry = _stem(outs, outdir, "noreverb", "no reverb", "dereverb", "vocals")
    except RuntimeError:
        for f in outs:
            p = Path(f)
            if not p.is_absolute():
                p = outdir / p
            if "(reverb)" not in p.name.lower() and "(other)" not in p.name.lower():
                dry = p
    assert dry, f"deverb 输出认不出: {outs}"
    _save(dry, outdir / "lead_dry.wav")
    print("done ->", outdir)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
