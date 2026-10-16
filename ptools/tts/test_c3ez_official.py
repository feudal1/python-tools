"""用 C3EZ 发布的 v2ProPlus 权重合成一段中文，检查电音是不是模型本身。"""
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

TTS = Path(__file__).resolve().parent
REPO = TTS.resolve().parents[1] / "third_party" / "GPT-SoVITS"
WEIGHTS = Path(r"C:\Users\Administrator\Downloads") 
# 目录名含括号，运行时再定位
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
    "全员待命，随时可以出发。终末地危机处理小组已经准备好了。",
    "管理员，这件武器适合什么样的作战，还得再研究一下。",
    "谢谢你又一次选择相信我。我不会辜负这份期待。",
    "只有走在这片土地上，才能感觉到生命的气息。",
]
OUT = TTS / "perlica_c3ez_official.wav"
SR = 32000


def _one(text: str) -> np.ndarray:
    res = list(get_tts_wav(
        ref_wav_path=str(SRC / REF_NAME),
        prompt_text=REF_TEXT,
        prompt_language="中文",
        text=text,
        text_language="中文",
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
