"""逐句合成韩语旁白（佩丽卡 GPT-SoVITS 微调模型，终末地韩语 CV 柳惠知音色），
落盘 wav + manifest.json。

与日语版同思路，但韩语走官方 inference_webui（显式"韩文"语言标签，
gsv_tts 的 LangSegment 自动检测路径未在佩丽卡模型上验收过，不用）。
内置坏样本重抽：cps（去空格字符/秒）> 7.5 或时长异常的句子自动重合成，
参考 COURSES.md 踩坑 1（赶稿快读句是坏样本，尾部静音不等于没截断）。

用法（python-tools .venv，含韩语 G2P + CUDA torch）：
  E:/code/python-tools/.venv/Scripts/python.exe tts_batch.py 1   # 只合成第 1 章（校准语速）
  E:/code/python-tools/.venv/Scripts/python.exe tts_batch.py     # 全量（断点续跑）
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
TTS_DIR = Path(r"E:\code\python-tools\ptools\tts")
AUDIO_DIR = ROOT / "audio"
# 坏样本阈值：去空格字符每秒超过此值视为赶稿快读，重抽
CPS_BAD = 7.5
MAX_RETRY = 4


def _pick_latest(paths: list[Path]) -> Path:
    def key(p: Path) -> int:
        m = re.search(r"e(\d+)", p.stem)
        return int(m.group(1)) if m else 0

    return max(paths, key=key)


GPT = _pick_latest(list((TTS_DIR / "perlica_ckpt").glob("perlica-e*.ckpt")))
SOVITS = _pick_latest(list((TTS_DIR / "perlica_ckpt").glob("perlica_e*_s*.pth")))
# 风格参照：训练集短句 5.5s（test_perlica.py 验收同款）。提示必须短——
# 长提示吃 GPT 生成预算导致长句截尾（天津风管线教训，同适用）
REF_WAV = TTS_DIR / "perlica_wav" / "11_精英化晋升3.wav"
REF_TEXT = "계속 날 믿어줘서 고마워... 관리자, 절대 네 기대를 저버리지 않을게."


def _bootstrap_engine():
    import os

    repo = TTS_DIR.parents[1] / "third_party" / "GPT-SoVITS"
    sys.path.insert(0, str(repo))
    sys.path.insert(0, str(repo / "GPT_SoVITS"))
    os.environ.setdefault("is_half", "False")
    cache = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
    os.environ.setdefault("cnhubert_base_path", str(cache / "chinese-hubert-base"))
    os.environ.setdefault("bert_path", str(cache / "chinese-roberta-wwm-ext-large"))
    # inference_webui import 时就按 gpt_path/sovits_path 加载默认权重，提前指向佩丽卡
    os.environ.setdefault("gpt_path", str(GPT))
    os.environ.setdefault("sovits_path", str(SOVITS))
    # sv.py 等用相对 cwd 的路径找模型，必须在 REPO 根目录跑
    os.chdir(repo)

    from GPT_SoVITS.inference_webui import (  # noqa: F401
        change_gpt_weights,
        change_sovits_weights,
        get_tts_wav,
    )

    return change_gpt_weights, change_sovits_weights, get_tts_wav


def _synthesize(get_tts_wav, text: str) -> tuple[np.ndarray, int]:
    res = list(get_tts_wav(
        ref_wav_path=str(REF_WAV),
        prompt_text=REF_TEXT,
        prompt_language="韩文",
        text=text,
        text_language="韩文",
        top_p=1,
        temperature=1,
    ))
    if not res:
        raise RuntimeError("合成失败：无输出")
    sr, audio = res[-1]
    data = np.asarray(audio, dtype=np.float32)
    if data.ndim > 1:
        data = data[:, 0]
    return data.copy(), int(sr)


def _cps(text: str, dur: float) -> float:
    return len(text.replace(" ", "")) / max(dur, 0.01)


def main(limit_chapter: int | None = None) -> None:
    change_gpt, change_sovits, get_tts_wav = _bootstrap_engine()
    import torch

    print("cuda:", torch.cuda.is_available(), flush=True)
    print("GPT   :", GPT.name, flush=True)
    print("SoVITS:", SOVITS.name, flush=True)
    t0 = time.time()
    change_gpt(gpt_path=str(GPT))
    change_sovits(sovits_path=str(SOVITS))
    print(f"models loaded in {time.time() - t0:.1f}s", flush=True)

    AUDIO_DIR.mkdir(exist_ok=True)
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
            sent = sent["ko"] if isinstance(sent, dict) else sent  # 韩语朗读，中文只做字幕
            key = f"{ch['no']}_{si:02d}"
            wav = AUDIO_DIR / f"{key}.wav"
            if wav.exists() and key in manifest and manifest[key]["text"] == sent:
                continue  # 插句/改稿后序号平移，文本对不上必须重合成防止音频错位
            t1 = time.time()
            data, sr = None, 0
            for attempt in range(1, MAX_RETRY + 1):
                cand, sr = _synthesize(get_tts_wav, sent)
                dur = len(cand) / sr
                cps = _cps(sent, dur)
                if dur >= 0.5 and cps <= CPS_BAD:
                    data = cand
                    break
                print(f"  retry {attempt}: dur {dur:.2f}s cps {cps:.1f} 坏样本", flush=True)
                if data is None or _cps(sent, len(data) / sr) > cps:
                    data = cand  # 全部不合格时保留最慢的一个
            n = int(sr * 0.01)  # 10ms 淡入淡出防句间爆音
            if len(data) > 2 * n:
                data[:n] *= np.linspace(0.0, 1.0, n)
                data[-n:] *= np.linspace(1.0, 0.0, n)
            sf.write(str(wav), data, sr)
            dur = len(data) / sr
            manifest[key] = {"text": sent, "dur": round(dur, 3), "sr": sr}
            save_manifest()
            print(
                f"{key} {dur:.2f}s cps {_cps(sent, dur):.1f} "
                f"rtf={(time.time() - t1) / max(dur, 0.01):.2f} {sent[:20]}",
                flush=True,
            )

    sents = {k: v for k, v in manifest.items() if re.fullmatch(r"\d{2}_\d{2}", k)}
    total = sum(v["dur"] for v in sents.values())
    chars = sum(len(v["text"].replace(" ", "")) for v in sents.values())
    print(f"TOTAL speech {total:.1f}s chars {chars} speed {chars / max(total, 1):.2f} c/s")


if __name__ == "__main__":
    main(limit_chapter=int(sys.argv[1]) if len(sys.argv) > 1 else None)
