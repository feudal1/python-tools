"""B 站讲课视频批量 RVC 换声（默认伊落玛丽）。

流程：按分 P 下载视频+音频 → 提取 16kHz 单声道人声 → 低能量点切 2 分钟左右
片段 → RVC 常驻模型批量转换 → 样本级拼回 → 降噪/响度/时长校准 → 视频流 copy 混回 mp4。

长音频不能整段进 rvc-python：RMVPE 会把整段一次性送进 cuDNN GRU，50 分钟
讲课会触发 CUDNN_STATUS_NOT_SUPPORTED。这里先在低能量点切段；rvc-python 内部
仍会继续按静音细分，模型和 HuBERT 在一个 worker 进程里常驻，不为每段重复加载。

媒体产物默认放 E:\\media\\linear_algebra_mari\\，不进仓库。
用法（在 python-tools 目录）：
  .venv\\Scripts\\python.exe ptools/tts/lecture_voice_swap.py --start 4 --end 4
  .venv\\Scripts\\python.exe ptools/tts/lecture_voice_swap.py --start 4          # 4 到 42
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

TTS = Path(__file__).resolve().parent
ROOT = TTS.parent.parent
PY_MAIN = ROOT / ".venv" / "Scripts" / "python.exe"
PY_RVC = ROOT / ".venv-rvc" / "Scripts" / "python.exe"
FFMPEG = ROOT / ".venv" / "Scripts" / "ffmpeg.exe"
MODELS_DIR = TTS / "rvc_models"

BVID = "BV1zkcsz9E7t"
MEDIA_ROOT = Path(r"E:\media\linear_algebra_mari")
SRC_DIR = MEDIA_ROOT / "src"
WORK_DIR = MEDIA_ROOT / "work"
OUT_DIR = MEDIA_ROOT / "out"
INPUT_SR = 16000
HOP = 160  # RVC 10ms 帧；切点和补齐都对齐它，拼回时不丢样本
TAIL_PAD = INPUT_SR // 2  # 每段尾补 0.5s 静音；HuBERT 少出的末尾帧只吃静音，不咬掉讲课声
CHUNK_FORMAT = 2


def run(cmd, **kw) -> None:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def capture(cmd) -> str:
    return subprocess.run(
        [str(c) for c in cmd], check=True, capture_output=True, text=True
    ).stdout.strip()


def duration(path: Path) -> float:
    # venv 里只有 ffmpeg.exe 没有 ffprobe.exe；ffmpeg -i 的 stderr 已够用。
    p = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-i", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    if not m:
        raise RuntimeError(f"cannot parse duration for {path}: {p.stderr[-300:]}")
    h, mnt, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mnt * 60 + sec


def src_path(part: int) -> Path:
    return SRC_DIR / f"p{part:02d}.mp4"


def work_path(part: int) -> Path:
    return WORK_DIR / f"p{part:02d}"


def out_path(part: int) -> Path:
    return OUT_DIR / f"p{part:02d}_mari.mp4"


def done_path(part: int) -> Path:
    return OUT_DIR / f"p{part:02d}_mari.done.json"


def step_download(part: int, force: bool = False) -> Path:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    dst = src_path(part)
    part_file = dst.with_suffix(dst.suffix + ".part")
    if dst.exists() and not part_file.exists() and not force:
        print(f"p{part:02d} source exists -> {dst}", flush=True)
        return dst
    url = f"https://www.bilibili.com/video/{BVID}?p={part}"
    run(
        [
            PY_MAIN,
            "-m",
            "yt_dlp",
            "--no-playlist",
            "-f",
            "bv*+ba/b",
            "--merge-output-format",
            "mp4",
            "--ffmpeg-location",
            PY_MAIN.parent,
            "-o",
            str(SRC_DIR / f"p{part:02d}.%(ext)s"),
            url,
        ]
    )
    if not dst.exists():
        raise RuntimeError(f"download missing: {dst}")
    return dst


def step_extract(src: Path, work: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    wav = work / "input16.wav"
    if wav.exists() and wav.stat().st_mtime >= src.stat().st_mtime:
        print("extract exists ->", wav, flush=True)
        return wav
    run([FFMPEG, "-y", "-i", src, "-vn", "-ac", "1", "-ar", str(INPUT_SR), "-c:a", "pcm_s16le", wav])
    return wav


def rvc_version(pth: Path) -> str:
    code = (
        "import torch; sd=torch.load(r'%s',map_location='cpu',weights_only=False)"
        "; w=sd['weight'] if 'weight' in sd else sd"
        "; print('v2' if w['enc_p.emb_phone.weight'].shape[1]==768 else 'v1')" % pth
    )
    r = subprocess.run([str(PY_RVC), "-c", code], capture_output=True, text=True)
    return r.stdout.strip() or "v2"


def smooth_energy(y, hop: int = HOP):
    import numpy as np

    n_frames = len(y) // hop
    frames = y[: n_frames * hop].reshape(n_frames, hop)
    energy = np.empty(n_frames, dtype=np.float32)
    block = 4096
    for s in range(0, n_frames, block):
        x = frames[s : s + block].astype(np.float32) / 32768.0
        energy[s : s + len(x)] = np.mean(x * x, axis=1)
    kernel = np.ones(30, dtype=np.float32) / 30.0  # 0.3s 平滑，找真正安静的缝隙
    return np.convolve(energy, kernel, mode="same")


def choose_cuts(y, sr: int, target_sec: float = 120.0, max_sec: float = 180.0) -> list[int]:
    """在低能量处切 45~180 秒的段。切点按 10ms 帧对齐。"""
    import numpy as np

    n = len(y)
    energy = smooth_energy(y)
    cuts = [0]
    pos = 0
    min_len = int(45 * sr)
    target = int(target_sec * sr)
    max_len = int(max_sec * sr)
    search = int(25 * sr)
    while n - pos > max_len:
        ideal = pos + target
        lo = max(pos + min_len, ideal - search)
        hi = min(pos + max_len, ideal + search, n - int(5 * sr))
        if hi <= lo:
            cut = min(pos + target, n)
        else:
            lo_f = max(1, lo // HOP)
            hi_f = min(len(energy) - 1, hi // HOP)
            cut = int((lo_f + int(np.argmin(energy[lo_f:hi_f]))) * HOP)
        if cut <= pos + int(5 * sr):
            cut = min(pos + target, n)
        cut = (cut // HOP) * HOP
        cuts.append(cut)
        pos = cut
    cuts.append(n)
    return sorted(set(cuts))


def prepare_chunks(input_wav: Path, work: Path) -> Path:
    import numpy as np
    import soundfile as sf

    chunk_dir = work / "chunks"
    conv_dir = work / "conv"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    conv_dir.mkdir(parents=True, exist_ok=True)
    manifest = work / "chunks.json"
    reuse_outputs = False
    if manifest.exists():
        try:
            reuse_outputs = json.loads(manifest.read_text(encoding="utf-8")).get("format") == CHUNK_FORMAT
        except Exception:
            reuse_outputs = False

    y, sr = sf.read(str(input_wav), dtype="int16")
    if sr != INPUT_SR:
        raise RuntimeError(f"unexpected input sr: {sr}")
    if y.ndim != 1:
        raise RuntimeError(f"unexpected input channels: {y.shape}")
    pad = (-len(y)) % HOP
    if pad:
        y = np.pad(y, (0, pad), mode="constant")
    cuts = choose_cuts(y, sr)
    items = []
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        inp = chunk_dir / f"c{i:04d}.wav"
        out = conv_dir / f"c{i:04d}.wav"
        if not reuse_outputs:
            out.unlink(missing_ok=True)
        seg = np.pad(y[a:b], (0, TAIL_PAD), mode="constant")
        sf.write(str(inp), seg, sr, subtype="PCM_16")
        items.append(
            {
                "index": i,
                "start": int(a),
                "end": int(b),
                "samples": int(b - a),
                "tail_pad": int(TAIL_PAD),
                "input": str(inp),
                "output": str(out),
            }
        )
    manifest.write_text(
        json.dumps(
            {
                "format": CHUNK_FORMAT,
                "sr": sr,
                "padded_samples": int(len(y)),
                "items": items,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    durs = [(b - a) / sr for a, b in zip(cuts, cuts[1:])]
    print(
        f"chunks: {len(items)} x avg {sum(durs) / len(durs):.1f}s "
        f"min {min(durs):.1f}s max {max(durs):.1f}s",
        flush=True,
    )
    return manifest


def rvc_worker(args) -> int:
    from rvc_python.infer import RVCInference

    items = json.loads(Path(args.manifest).read_text(encoding="utf-8"))["items"]
    rvc = RVCInference(
        device="cuda:0",
        model_path=args.model_path,
        index_path=args.index_path,
        version=args.version,
    )
    rvc.set_params(
        f0method="rmvpe",
        f0up_key=args.pitch,
        index_rate=args.index_rate,
        filter_radius=3,
        resample_sr=0,
        rms_mix_rate=0.25,
        protect=0.33,
    )
    total = len(items)
    for n, item in enumerate(items, 1):
        out = Path(item["output"])
        if out.exists() and out.stat().st_size > 1000:
            print(f"[{n}/{total}] skip {out.name}", flush=True)
            continue
        t0 = time.time()
        rvc.infer_file(item["input"], str(out))
        dur = item["samples"] / INPUT_SR
        cost = time.time() - t0
        print(f"[{n}/{total}] {out.name} {dur:.1f}s cost {cost:.1f}s rtf {cost / max(dur, 0.1):.2f}", flush=True)
    return 0


def assemble_chunks(manifest: Path, raw: Path, keep_chunks: bool = False) -> Path:
    import numpy as np
    import soundfile as sf

    data = json.loads(manifest.read_text(encoding="utf-8"))
    items = data["items"]
    if not items:
        raise RuntimeError("empty chunk manifest")
    first = sf.info(items[0]["output"])
    out_sr = first.samplerate
    total = sum(int(round(i["samples"] * out_sr / data["sr"])) for i in items)
    merged = np.empty(total, dtype=np.int16)
    pos = 0
    corrections = []
    for item in items:
        y, sr = sf.read(item["output"], dtype="int16")
        if sr != out_sr:
            raise RuntimeError(f"sample rate mismatch in {item['output']}: {sr}")
        expected = int(round(item["samples"] * out_sr / data["sr"]))
        diff = len(y) - expected
        if diff < 0 and -diff > max(8, int(out_sr * 0.005)):
            raise RuntimeError(f"chunk too short {item['output']}: got {len(y)}, expect {expected}")
        if diff:
            corrections.append({"chunk": item["index"], "diff_samples": diff})
            if diff < 0:
                y = np.pad(y, (0, -diff), mode="constant")
            else:
                # 尾部额外静音只是防止 HuBERT 末尾帧截断咬掉讲课声；拼回时裁掉。
                y = y[:expected]
        merged[pos : pos + expected] = y
        pos += expected
    if pos != total:
        raise RuntimeError("internal assemble length error")
    sf.write(str(raw), merged, out_sr, subtype="PCM_16")
    print(f"assembled -> {raw} ({total / out_sr:.3f}s, corrections {corrections})", flush=True)
    if not keep_chunks:
        for item in items:
            Path(item["input"]).unlink(missing_ok=True)
            Path(item["output"]).unlink(missing_ok=True)
    return raw


def step_convert(input_wav: Path, work: Path, model: str, pitch: int, index_rate: float, keep_chunks: bool = False) -> Path:
    raw = work / "mari_raw.wav"
    if raw.exists() and raw.stat().st_size > 1000 and raw.stat().st_mtime >= input_wav.stat().st_mtime:
        print("convert exists ->", raw, flush=True)
        return raw
    model_dir = MODELS_DIR / model
    pth = model_dir / f"{model}.pth"
    if not pth.exists():
        raise RuntimeError(f"model missing: {pth}")
    manifest = prepare_chunks(input_wav, work)
    idx = next(model_dir.glob("*.index"), None)
    cmd = [
        PY_RVC,
        Path(__file__).resolve(),
        "--rvc-worker",
        "--manifest",
        manifest,
        "--model-path",
        pth,
        "--index-path",
        idx if idx else "",
        "--version",
        rvc_version(pth),
        "--pitch",
        str(pitch),
        "--index-rate",
        str(index_rate),
    ]
    run(cmd, cwd=ROOT)
    return assemble_chunks(manifest, raw, keep_chunks=keep_chunks)


def step_finish(raw: Path, src: Path, work: Path, out: Path) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    src_dur = duration(src)
    # RVC 输出末尾可能有极少样本差；apad+atrim 固定到源视频时长，避免 mux 后音画尾部错位。
    # loudnorm 很慢（50 分钟音频约 4 分钟），而 RVC 原电平已与源讲课接近；
    # 改用固定 -2dB 防 AAC 削波，整条链约快 5 倍。音频过滤和 AAC 封装同一遍完成。
    filt = (
        "afftdn=nf=-25,highpass=f=80,volume=-2dB,aresample=44100,"
        f"apad,atrim=duration={src_dur:.3f}"
    )
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            src,
            "-i",
            raw,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-af",
            filt,
            "-c:a",
            "aac_mf",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            out,
        ]
    )
    return out


def verify(src: Path, out: Path) -> dict:
    sd = duration(src)
    od = duration(out)
    result = {"src_duration": sd, "out_duration": od, "delta": od - sd}
    print("verify:", json.dumps(result), flush=True)
    if abs(result["delta"]) > 0.35:
        raise RuntimeError(f"duration mismatch: {result}")
    return result


def config_of(args) -> dict:
    return {"model": args.model, "pitch": args.pitch, "index_rate": args.index_rate}


def already_done(part: int, args) -> bool:
    done = done_path(part)
    if not done.exists() or not out_path(part).exists() or args.remux:
        return False
    try:
        data = json.loads(done.read_text(encoding="utf-8"))
    except Exception:
        return False
    return data.get("config") == config_of(args)


def cleanup_intermediates(work: Path) -> None:
    # 中间 WAV 都可由源视频快速重建；39 讲全保留会多吃几十 GB。
    for name in ("input16.wav", "mari_raw.wav", "mari_fixed.wav"):
        (work / name).unlink(missing_ok=True)


def process_part(part: int, args) -> Path:
    t0 = time.time()
    print(f"\n===== p{part:02d} =====", flush=True)
    src = step_download(part, force=args.redownload)
    out = out_path(part)
    if already_done(part, args):
        print("done config exists, skip convert ->", out, flush=True)
        verify(src, out)
        return out
    work = work_path(part)
    wav = step_extract(src, work)
    raw = step_convert(wav, work, args.model, args.pitch, args.index_rate, keep_chunks=args.keep_chunks)
    step_finish(raw, src, work, out)
    result = verify(src, out)
    done_path(part).write_text(
        json.dumps({"config": config_of(args), "verify": result}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    if not args.keep_intermediates:
        cleanup_intermediates(work)
    print(f"p{part:02d} done in {(time.time() - t0) / 60:.1f} min -> {out}", flush=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="线性代数讲课视频玛丽 RVC 批量换声")
    ap.add_argument("--start", type=int, default=4)
    ap.add_argument("--end", type=int, default=42)
    ap.add_argument("--model", default="IochiMari")
    ap.add_argument("--pitch", type=int, default=12)
    ap.add_argument("--index-rate", type=float, default=0.5)
    ap.add_argument("--redownload", action="store_true")
    ap.add_argument("--remux", action="store_true")
    ap.add_argument("--keep-chunks", action="store_true")
    ap.add_argument("--keep-intermediates", action="store_true")
    ap.add_argument("--rvc-worker", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--manifest", default="", help=argparse.SUPPRESS)
    ap.add_argument("--model-path", default="", help=argparse.SUPPRESS)
    ap.add_argument("--index-path", default="", help=argparse.SUPPRESS)
    ap.add_argument("--version", default="v1", help=argparse.SUPPRESS)
    args = ap.parse_args()

    if args.rvc_worker:
        return rvc_worker(args)
    if not 1 <= args.start <= args.end <= 42:
        ap.error("require 1 <= start <= end <= 42")
    failures = []
    for part in range(args.start, args.end + 1):
        try:
            process_part(part, args)
        except Exception as e:
            failures.append({"part": part, "error": repr(e)})
            print(f"ERROR p{part:02d}: {e!r}", flush=True)
            break  # 顺序批处理时先停下修，避免后半全坏；修好可从同一讲续跑
    if failures:
        print("FAILED:", failures, flush=True)
        return 1
    print("ALL DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
