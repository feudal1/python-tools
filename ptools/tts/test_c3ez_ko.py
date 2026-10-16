"""用干净的中文干音做参照，让官方 v2ProPlus 说韩语，听电音会不会跟着参照音走。"""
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


def _weights():
    root = Path(r"C:\Users\Administrator\Downloads")
    hits = [p for p in root.iterdir() if p.is_dir() and "v2pp" in p.name]
    if not hits:
        raise SystemExit("没找到下载的 v2pp 目录")
    base = next(hits[0].iterdir())
    gpt = next(base.glob("*.ckpt"))
    sov = next(base.glob("*.pth"))
    return gpt, sov


GPT, SOV = _weights()
os.environ["gpt_path"] = str(GPT)
os.environ["sovits_path"] = str(SOV)
os.chdir(REPO)

from GPT_SoVITS.inference_webui import change_gpt_weights, change_sovits_weights, get_tts_wav  # noqa: E402

SRC = Path(r"E:\edge下载\perlica\perlica")
REF_NAME = "perlica.m4a_0000000000_0000131840.wav"
REF_TEXT = "我一直坚信你会再一次为我们指明前进的方向。"
LINES = [
    "대기, 언제든지 출발할 수 있어.",
    "관리자, 절대 네 기대를 저버리지 않을게.",
    "오퍼레이터 펠리카, 명령 대기 중.",
    "관리자, 오늘도 좋은 바람이 불고 있어. 함께 나아가자.",
]
OUT = TTS / "perlica_c3ez_ko.wav"
SR = 32000


def _one(text: str) -> np.ndarray:
    res = list(get_tts_wav(
        ref_wav_path=str(SRC / REF_NAME),
        prompt_text=REF_TEXT,
        prompt_language="中文",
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
