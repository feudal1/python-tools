"""DDSP-SVC 6.2 一条龙翻唱 CLI（走 RoFormer 分离，绕开缺失的 MSST 依赖）。

复用两支环境：
  - python-tools/.venv        ：audio-separator 做 RoFormer 分离（roformer_stems.py）
  - DDSP-SVC-6.2-Win/app/runtime：main_reflow.py 做 DDSP 换声 + ffmpeg 混音

用高松灯（Tomori）等 DDSP 模型把带伴奏原曲做成翻唱成品：
人声/伴奏 -> 主唱/和声 -> 去混响 -> DDSP 换声 -> 混音。

必须用 DDSP runtime 运行本脚本：
  H:\\othercode\\DDSP-SVC-6.2-Win\\app\\runtime\\python.exe ^
      E:\\code\\python-tools\\ptools\\tts\\ddsp_cover.py <源音频> ^
      --model 高松灯 --key 0 --name 小半

分离产物写回源音频同目录（inst/vocals/lead/backing/lead_dry.wav，存在则跳过）。
成品 <曲名>_ddsp_<模型>.wav/.mp3 也写同目录，并归档到
DDSP-SVC-6.2-Win/app/results/02_一条龙翻唱/<曲名>_<时间戳>/。
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

APP = Path(os.environ.get("DDSP_APP_DIR", r"H:\othercode\DDSP-SVC-6.2-Win\app"))
PT_VENV_PY = Path(os.environ.get("PT_VENV_PY", r"E:\code\python-tools\.venv\Scripts\python.exe"))
ROFORMER = Path(os.environ.get("DDSP_ROFORMER", r"E:\code\python-tools\ptools\tts\roformer_stems.py"))
STEMS = ["inst", "vocals", "lead", "backing", "lead_dry"]


def prepare_env(app: Path):
    runtime = app / "runtime"
    os.environ["PATH"] = os.pathsep.join([
        str(runtime), str(runtime / "Scripts"), str(runtime / "Library" / "bin"),
        os.environ.get("PATH", ""),
    ])
    cache = app / "cache"
    os.environ.update({
        "MSST_DIR": str(app / "MSST"),
        "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1",
        "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1",
        "HF_HOME": str(cache / "hf"), "TORCH_HOME": str(cache / "torch"),
        "NUMBA_CACHE_DIR": str(cache / "numba"), "MPLCONFIGDIR": str(cache / "mpl"),
        "GRADIO_ANALYTICS_ENABLED": "False", "GRADIO_TEMP_DIR": str(cache / "gradio"),
    })
    cache.mkdir(parents=True, exist_ok=True)


def ensure_stems(src: Path, outdir: Path):
    missing = [s for s in STEMS if not (outdir / f"{s}.wav").exists()]
    if not missing:
        print("[stem] 已有分离音轨，跳过 RoFormer", flush=True)
        return
    print(f"[stem] 缺少 {missing}，运行 RoFormer 分离…", flush=True)
    r = subprocess.run([str(PT_VENV_PY), str(ROFORMER), str(src), str(outdir)],
                       cwd=str(ROFORMER.parent))
    if r.returncode != 0:
        raise SystemExit("RoFormer 分离失败")
    still = [s for s in STEMS if not (outdir / f"{s}.wav").exists()]
    if still:
        raise SystemExit(f"分离后仍缺音轨：{still}")


def encode_mp3(src_wav: Path, dst_mp3: Path):
    r = subprocess.run(["ffmpeg", "-y", "-i", str(src_wav), "-codec:a", "libmp3lame",
                        "-b:a", "320k", str(dst_mp3)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode != 0:
        print("[mp3] 编码失败:", r.stderr.decode("utf-8", "replace")[-400:], flush=True)


def shift_stem(src: Path, dst: Path, semitones: int) -> Path:
    """整轨移调（时长不变）：asetrate*R + aresample + atempo=1/R。"""
    r = 2 ** (semitones / 12)
    af = f"asetrate=44100*{r:.10f},aresample=44100,atempo={1 / r:.10f}"
    res = subprocess.run(["ffmpeg", "-y", "-i", str(src), "-af", af, str(dst)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if res.returncode != 0 or not dst.exists():
        raise SystemExit(f"移调失败：{src.name}\n{res.stderr.decode('utf-8', 'replace')[-400:]}")
    return dst


def vocal_fx(src: Path, dst: Path) -> Path:
    """模拟 AU 人声链：高通 90Hz + 压缩 + 较湿大房间混响（“完全混响”）。"""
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
    Reverb(room_size=0.78, wet_level=0.32, dry_level=0.8, damping=0.5),
])
out = board(y.T, sr).T
sf.write(dst, out, sr)
print("fx ->", dst)
'''
    res = subprocess.run([sys.executable, "-c", code, str(src), str(dst)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if res.returncode != 0 or not dst.exists():
        raise SystemExit(f"人声效果链失败：{res.stderr.decode('utf-8', 'replace')[-400:]}")
    return dst


def main():
    ap = argparse.ArgumentParser(description="DDSP-SVC 一条龙翻唱（RoFormer 分离版）")
    ap.add_argument("src", help="带伴奏原曲（wav/mp3/flac/m4a）")
    ap.add_argument("--model", default="高松灯", help="models/ 下的模型目录名")
    ap.add_argument("--step", default="model_30000.pt", help="模型权重文件名")
    ap.add_argument("--key", type=int, default=0, help="变调半音（男声源→女声常用 +12）")
    ap.add_argument("--harmony", choices=["keep", "strip"], default="keep",
                    help="keep=原曲和声混回伴奏；strip=只留纯伴奏")
    ap.add_argument("--name", default=None, help="曲名（默认取源文件名）")
    ap.add_argument("--outdir", default=None, help="输出目录（默认源文件所在目录）")
    ap.add_argument("--vocal-db", type=float, default=0.0)
    ap.add_argument("--harmony-db", type=float, default=-4.0)
    ap.add_argument("--inst-db", type=float, default=-2.0)
    ap.add_argument("--pe", default="rmvpe")
    ap.add_argument("--method", default="auto")
    ap.add_argument("--infer-step", default="50")
    ap.add_argument("--t-start", type=float, default=0.0, help="RectifiedFlow 起始时间（教程用 0.7）")
    ap.add_argument("--tag", default="", help="输出文件名后缀，如 _k12")
    ap.add_argument("--convert-harmony", action="store_true", help="和声也过一遍 DDSP（教程做法）")
    ap.add_argument("--full-reverb", action="store_true", help="人声挂高通+压缩+较大混响（模拟 AU 完全混响）")
    ap.add_argument("--no-reverb", action="store_true")
    ap.add_argument("--skip-separate", action="store_true")
    ap.add_argument("--lead", default=None, help="主唱干声 wav（默认 lead_dry.wav）")
    ap.add_argument("--inst", default=None, help="伴奏 wav（默认 inst.wav）")
    ap.add_argument("--backing", default=None, help="和声 wav（默认 backing.wav）")
    ap.add_argument("--transpose", type=int, default=0,
                    help="整曲（干声/伴奏/和声）先整体升调 N 半音再 DDSP -k 0，做女调版")
    a = ap.parse_args()

    if not (APP / "webui.py").exists():
        raise SystemExit(f"找不到 DDSP 应用目录：{APP}")
    prepare_env(APP)
    os.chdir(APP)
    sys.path.insert(0, str(APP))
    import webui as W

    src = Path(a.src).resolve()
    if not src.exists():
        raise SystemExit(f"源文件不存在：{src}")
    name = a.name or src.stem
    outdir = Path(a.outdir).resolve() if a.outdir else src.parent
    outdir.mkdir(parents=True, exist_ok=True)
    model_rel = f"models/{a.model}/{a.step}"
    if not (APP / model_rel).exists():
        raise SystemExit(f"模型不存在：{APP / model_rel}")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    task_dir = APP / "results" / "02_一条龙翻唱" / f"{name}_{ts}"
    task_dir.mkdir(parents=True, exist_ok=True)
    logs = [f"=== DDSP 一条龙翻唱（RoFormer 分离版） ===",
            f"源文件: {src}", f"模型: {model_rel}", f"变调: {a.key} 半音",
            f"和声: {a.harmony}  主唱={a.vocal_db}dB 和声={a.harmony_db}dB 伴奏={a.inst_db}dB",
            f"任务目录: {task_dir}"]

    def log(line):
        print("[ddsp]", line, flush=True)
        logs.append(f"[{datetime.now().strftime('%H:%M:%S')}] {line}")
        (task_dir / "run_log.txt").write_text("\n".join(logs), encoding="utf-8")

    if not a.skip_separate and not (a.lead and a.inst):
        log("开始/复用 RoFormer 分离")
        ensure_stems(src, outdir)
    for s in STEMS:
        if (outdir / f"{s}.wav").exists():
            shutil.copy2(outdir / f"{s}.wav", task_dir / f"0_{s}.wav")
    log("分离音轨就绪")

    lead_path = Path(a.lead).resolve() if a.lead else outdir / "lead_dry.wav"
    inst_path = Path(a.inst).resolve() if a.inst else outdir / "inst.wav"
    back_path = Path(a.backing).resolve() if a.backing else outdir / "backing.wav"
    if not lead_path.exists():
        raise SystemExit(f"主唱干声不存在：{lead_path}")

    infer_key = a.key
    suffix = ""
    if a.transpose:
        infer_key = 0
        suffix = f"_f{a.transpose}"
        log(f"干声/伴奏/和声整体 +{a.transpose} 半音（DDSP -k 0）")
        lead_path = shift_stem(lead_path, outdir / f"_t{a.transpose}_lead.wav", a.transpose)
        if inst_path.exists():
            inst_path = shift_stem(inst_path, outdir / f"_t{a.transpose}_inst.wav", a.transpose)
        if back_path.exists():
            back_path = shift_stem(back_path, outdir / f"_t{a.transpose}_backing.wav", a.transpose)

    suffix = a.tag or suffix
    log("开始 DDSP 换声（主唱）")
    vconv, msg, _ = W.run_inference(str(lead_path), model_rel, infer_key, 0, 0, a.pe,
                                    a.method, a.infer_step, a.t_start, -60, 50, 1100)
    if not vconv:
        raise SystemExit(f"DDSP 推理失败：{msg}")
    ddsp_wav = outdir / f"lead_ddsp_{a.model}{suffix}.wav"
    shutil.copy2(vconv, ddsp_wav)
    shutil.copy2(vconv, task_dir / "04_翻唱主唱干声.wav")
    log(f"DDSP 换声完成 -> {ddsp_wav.name}")

    if a.convert_harmony and a.harmony == "keep" and back_path.exists():
        log("开始 DDSP 换声（和声）")
        hconv, hmsg, _ = W.run_inference(str(back_path), model_rel, infer_key, 0, 0, a.pe,
                                         a.method, a.infer_step, a.t_start, -60, 50, 1100)
        if hconv:
            new_back = outdir / f"backing_ddsp_{a.model}{suffix}.wav"
            shutil.copy2(hconv, new_back)
            shutil.copy2(hconv, task_dir / "04_翻唱和声干声.wav")
            back_path = new_back
            log("和声换声完成")
        else:
            log(f"和声换声失败，保留原和声：{hmsg}")

    final_inst = inst_path
    if a.harmony == "keep" and back_path.exists():
        merged, mmsg = W.merge_harmony_with_inst(str(back_path), str(inst_path),
                                                 a.harmony_db, 0)
        if merged:
            final_inst = Path(merged)
            log("原曲和声已合入伴奏")
        else:
            log(f"和声合入失败，用纯伴奏：{mmsg}")
    shutil.copy2(final_inst, task_dir / "03_伴奏含和声.wav")

    mix_vocal = ddsp_wav
    if a.full_reverb:
        log("人声挂完全混响效果链（高通+压缩+Reverb）")
        mix_vocal = vocal_fx(ddsp_wav, outdir / f"lead_ddsp_{a.model}{suffix}_fx.wav")

    log("开始混音")
    mix, mmsg = W.run_mix_audio(str(mix_vocal), str(final_inst), a.vocal_db, a.inst_db,
                                True, (not a.no_reverb) and (not a.full_reverb),
                                not a.full_reverb, "wav")
    if not mix:
        raise SystemExit(f"混音失败：{mmsg}")
    out_wav = outdir / f"{name}{suffix}_ddsp_{a.model}.wav"
    out_mp3 = outdir / f"{name}{suffix}_ddsp_{a.model}.mp3"
    shutil.copy2(mix, out_wav)
    encode_mp3(out_wav, out_mp3)
    shutil.copy2(mix, task_dir / "05_最终混音成品.wav")
    if out_mp3.exists():
        shutil.copy2(out_mp3, task_dir / "05_最终混音成品.mp3")
    (task_dir / "run_log.txt").write_text("\n".join(logs), encoding="utf-8")
    log(f"完成 -> {out_mp3 if out_mp3.exists() else out_wav}")
    print("[ddsp] DONE", out_mp3, flush=True)


if __name__ == "__main__":
    main()
