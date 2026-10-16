"""韩语 GPT（v4 e10）配官方干净声码器。参照音用高信噪比韩语句，提示也走韩文。"""
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

TTS = Path(__file__).resolve().parent
REPO = TTS.resolve().parents[1] / "third_party" / "GPT-SoVITS"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "GPT_SoVITS"))
os.environ.setdefault("is_half", "False")
CACHE = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
os.environ.setdefault("cnhubert_base_path", str(CACHE / "chinese-hubert-base"))
os.environ.setdefault("bert_path", str(CACHE / "chinese-roberta-wwm-ext-large"))


def _official_sovits():
    root = Path(r"C:\Users\Administrator\Downloads")
    hits = [p for p in root.iterdir() if p.is_dir() and "v2pp" in p.name]
    if not hits:
        raise SystemExit("没找到下载的 v2pp 目录")
    base = next(hits[0].iterdir())
    return next(base.glob("*.pth"))


GPT = TTS / "perlica_ckpt" / "v4" / "perlica-e10.ckpt"
SOV = _official_sovits()
os.environ["gpt_path"] = str(GPT)
os.environ["sovits_path"] = str(SOV)
os.chdir(REPO)

from GPT_SoVITS.inference_webui import change_gpt_weights, change_sovits_weights, get_tts_wav  # noqa: E402

REF_WAV = TTS / "perlica_sliced" / "27_信赖对话1_00.wav"
REF_TEXT = "관리자, 정기적으로 건강검진 받는 거 잊지 마."
LINES = [
    "대기, 언제든지 출발할 수 있어.",
    "관리자, 절대 네 기대를 저버리지 않을게.",
    "오퍼레이터 펠리카, 명령 대기 중.",
    "관리자, 오늘도 좋은 바람이 불고 있어. 함께 나아가자.",
]
OUT = TTS / "perlica_mix_ko2.wav"
SR = 32000


def _one(text: str) -> np.ndarray:
    res = list(get_tts_wav(
        ref_wav_path=str(REF_WAV),
        prompt_text=REF_TEXT,
        prompt_language="韩文",
        text=text,
        text_language="韩文",
        top_p=1,
        temperature=1,
    ))
    audio = np.asarray(res[-1][1])
    if audio.ndim > 1:
        audio = audio[:, 0]
    if np.issubdtype(audio.dtype, np.integer):
        audio = audio.astype(np.float32) / 32768.0
    else:
        audio = audio.astype(np.float32)
    return np.ascontiguousarray(audio)


def main():
    print("GPT   ", GPT, flush=True)
    print("SoVITS", SOV, flush=True)
    change_gpt_weights(gpt_path=str(GPT))
    change_sovits_weights(sovits_path=str(SOV))
    chunks = []
    gap = np.zeros(int(0.35 * SR), dtype=np.float32)
    for text in LINES:
        data = _one(text)
        print(f"{len(data) / SR:.2f}s  {text}", flush=True)
        chunks.append(data)
        chunks.append(gap)
    audio = np.concatenate(chunks)
    sf.write(str(OUT), audio, SR, subtype="PCM_16")
    print(f"OK {OUT} {len(audio) / SR:.1f}s", flush=True)


if __name__ == "__main__":
    main()
