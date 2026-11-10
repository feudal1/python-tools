"""可可萝试听：e10 GPT + 预训练声码器，输出 kokkoro_base_test.wav。

声码器不走微调权重（佩丽卡电音结论）。参照音 48_才能开花_2（3.8s）。
用法: python test_kokkoro.py [ckpt路径]
"""
import os
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent
REPO = TTS.resolve().parents[1] / "third_party" / "GPT-SoVITS"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "GPT_SoVITS"))
os.environ.setdefault("is_half", "False")
CACHE = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
os.environ.setdefault("cnhubert_base_path", str(CACHE / "chinese-hubert-base"))
os.environ.setdefault("bert_path", str(CACHE / "chinese-roberta-wwm-ext-large"))
os.chdir(REPO)

import soundfile as sf  # noqa: E402

from GPT_SoVITS.inference_webui import (  # noqa: E402
    change_gpt_weights,
    change_sovits_weights,
    get_tts_wav,
)

REF_WAV = TTS / "kokkoro_wav" / "48_才能开花_2.wav"  # 3.8s（webui 限 3~10s）
REF_TEXT = "もっともっと、主様の力になります"
TARGET = "主様、今日も良い一日でございますね。何かあれば、いつでもお呼びくださいませ。"
OUT = TTS / "kokkoro_base_test.wav"


def main() -> int:
    gpt = Path(sys.argv[1]) if len(sys.argv) > 1 else TTS / "kokkoro_ckpt" / "kokkoro-e10.ckpt"
    sovits = CACHE / "s2Gv2ProPlus.pth"
    print("GPT   :", gpt)
    print("SoVITS:", sovits)
    # change_gpt 直接执行；change_sovits 是 gradio generator，须耗尽迭代才真正加载。
    # 不传 prompt/text_language 会在末尾 yield 引用未定义变量，必须传上。
    change_gpt_weights(gpt_path=str(gpt))
    list(change_sovits_weights(sovits_path=str(sovits), prompt_language="日文", text_language="日文"))
    res = list(get_tts_wav(
        ref_wav_path=str(REF_WAV),
        prompt_text=REF_TEXT,
        prompt_language="日文",
        text=TARGET,
        text_language="日文",
        top_p=1,
        temperature=1,
    ))
    if not res:
        print("合成失败：无输出")
        return 1
    sr, audio = res[-1]
    sf.write(str(OUT), audio, sr)
    print(f"OK -> {OUT} ({len(audio) / sr:.2f}s, {sr}Hz)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
