"""逐句合成旁白（伊落玛丽 GPT-SoVITS 社区 v2 模型），落盘 wav + manifest.json。

用法（Python 3.12 全局，需 gsv-tts-lite/torch/soundfile）：
  python tts_batch.py 1      # 只合成第 1 章（校准语速）
  python tts_batch.py        # 全量（断点续跑：已有 wav 自动跳过）

v1 用天津风（amatsukaze e10 + s2Gv2ProPlus，见 git 历史）；
v2 起换蔚蓝档案伊落玛丽（HF UnlimitedBurst 蔚蓝档案包），与线性代数合集同音色。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
# 随仓库走：本文件在 <仓库根>/phil_video/<课>/，ptools 与 phil_video 同级，不写死盘符（两台机器布局不同）
TTS_DIR = ROOT.parent.parent / "ptools" / "tts"
GPT = TTS_DIR / "mari_ckpt" / "mari-e10.ckpt"
SOVITS = TTS_DIR / "mari_ckpt" / "mari_e10_s190.pth"
# 参照音用 SchaleDB 官方语音 27_UILobbyEnter1（4.9s，引擎 3~10s 最佳区间）
SPK = TTS_DIR / "mari_wav" / "27_UILobbyEnter1.wav"
PROMPT = TTS_DIR / "mari_wav" / "27_UILobbyEnter1.wav"
PROMPT_TEXT = "おかえりなさい、先生。今日もお会いできて嬉しいです。"

AUDIO_DIR = ROOT / "audio"


def main(limit_chapter: int | None = None) -> None:
    import torch

    print("cuda:", torch.cuda.is_available(), flush=True)
    from gsv_tts import TTS

    AUDIO_DIR.mkdir(exist_ok=True)
    t0 = time.time()
    tts = TTS(use_bert=False, use_flash_attn=False)
    tts.load_gpt_model(str(GPT))
    tts.load_sovits_model(str(SOVITS))
    print(f"models loaded in {time.time() - t0:.1f}s", flush=True)

    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    mf = ROOT / "manifest.json"
    manifest = (
        json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    )
    manifest.pop("_stretched", None)  # 新一轮合成后允许重新校准拉伸

    def save_manifest() -> None:
        mf.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8"
        )

    for ci, ch in enumerate(script["chapters"]):
        if limit_chapter is not None and ci >= limit_chapter:
            break
        for si, sent in enumerate(ch["sentences"]):
            sent = sent["ja"] if isinstance(sent, dict) else sent  # 日语朗读，中文只做字幕
            key = f"{ch['no']}_{si:02d}"
            wav = AUDIO_DIR / f"{key}.wav"
            if wav.exists() and key in manifest and manifest[key]["text"] == sent:
                continue  # 插句/改稿后序号会平移，文本对不上必须重合成防止音频错位
            t1 = time.time()
            audio = tts.infer(
                spk_audio_path=str(SPK),
                prompt_audio_path=str(PROMPT),
                prompt_audio_text=PROMPT_TEXT,
                text=sent,
                gpt_model=str(GPT),
                sovits_model=str(SOVITS),
            )
            data = np.asarray(audio.audio_data, dtype=np.float32)
            if data.ndim > 1:
                data = data[:, 0]
            data = data.copy()
            sr = int(audio.samplerate)
            n = int(sr * 0.01)  # 10ms 淡入淡出防句间爆音
            if len(data) > 2 * n:
                data[:n] *= np.linspace(0.0, 1.0, n)
                data[-n:] *= np.linspace(1.0, 0.0, n)
            peak = float(np.max(np.abs(data))) or 1.0
            if peak > 1.0:
                data = data / peak
            sf.write(str(wav), data, sr, subtype="PCM_16")
            dur = len(data) / sr
            manifest[key] = {"text": sent, "dur": round(dur, 3), "sr": sr}
            save_manifest()
            print(
                f"{key} {dur:.2f}s rtf={(time.time() - t1) / max(dur, 0.01):.2f} {sent[:20]}",
                flush=True,
            )

    total = sum(v["dur"] for v in manifest.values())
    chars = sum(len(v["text"]) for v in manifest.values())
    print(f"TOTAL speech {total:.1f}s chars {chars} speed {chars / max(total, 1):.2f} c/s")


if __name__ == "__main__":
    main(limit_chapter=int(sys.argv[1]) if len(sys.argv) > 1 else None)
