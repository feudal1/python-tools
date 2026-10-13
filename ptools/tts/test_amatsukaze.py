"""天津风（日语）模型合成验收/对比样本：输出 amatsukaze_ft_test.wav。

与 test_perlica.py 同条件（同推理路径、同参数），方便人耳 A/B 对比两个模型的底噪。
参照音用 amatsukaze_preset.py 的结论：短提示 181-Sec1「いい風ね。」。
用法: python test_amatsukaze.py
"""
import os
import sys
from pathlib import Path


def _pick_latest(paths):
    import re

    def key(p):
        m = re.search(r"e(\d+)", p.stem)
        return int(m.group(1)) if m else 0

    return max(paths, key=key)


TTS = Path(__file__).resolve().parent
REPO = TTS.resolve().parents[1] / "third_party" / "GPT-SoVITS"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "GPT_SoVITS"))
os.environ.setdefault("is_half", "False")
CACHE = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
os.environ.setdefault("cnhubert_base_path", str(CACHE / "chinese-hubert-base"))
os.environ.setdefault("bert_path", str(CACHE / "chinese-roberta-wwm-ext-large"))

_gpt = _pick_latest(list((TTS / "amatsukaze_ckpt").glob("amatsukaze-e*.ckpt")))
_sov = _pick_latest(list((TTS / "amatsukaze_ckpt").glob("amatsukaze_e*_s*.pth")))
os.environ.setdefault("gpt_path", str(_gpt))
os.environ.setdefault("sovits_path", str(_sov))
os.chdir(REPO)

import soundfile as sf  # noqa: E402

from GPT_SoVITS.inference_webui import (  # noqa: E402
    change_gpt_weights,
    change_sovits_weights,
    get_tts_wav,
)

REF_WAV = TTS / "amatsukaze_wav" / "181-Intro.wav"  # 7.5s（webui 限 3~10s；Sec1 1.4s 会被拦）
REF_TEXT = "いい風来てる。次世代型駆逐艦のプロトタイプ。あたし、天津風の出番ね。"
TARGET = "今日もいい風が吹いているね。一緒に海へ出よう。"
OUT = TTS / "amatsukaze_ft_test.wav"


def main() -> int:
    gpt = _pick_latest(list((TTS / "amatsukaze_ckpt").glob("amatsukaze-e*.ckpt")))
    sovits = _pick_latest(list((TTS / "amatsukaze_ckpt").glob("amatsukaze_e*_s*.pth")))
    print("GPT   :", gpt)
    print("SoVITS:", sovits)
    change_gpt_weights(gpt_path=str(gpt))
    change_sovits_weights(sovits_path=str(sovits))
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
