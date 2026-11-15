"""伊落玛丽试听：社区 v2 模型（UnlimitedBurst/GPT-SoVITS HF）+ SchaleDB 官方语音参照音。

GPT mari-e10.ckpt + SoVITS mari_e10_s190.pth（都是 GSV v2 格式，gsv-tts-lite
Loader 自动识别 version=v2）。参照音用 SchaleDB 官方语音
27_UILobbyEnter1（4.9s「おかえりなさい、先生」）。
用法: py -3.12 test_mari.py   （PYTHONPATH 指向 python-tools 根）
"""
import os
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TTS.resolve().parents[1]))

from ptools.tts.gsv import synth_wav  # noqa: E402

GPT = TTS / "mari_ckpt" / "mari-e10.ckpt"
SOVITS = TTS / "mari_ckpt" / "mari_e10_s190.pth"
REF_WAV = "mari_wav/27_UILobbyEnter1.wav"  # 4.9s（引擎参照音 3~10s 最佳）
REF_TEXT = "おかえりなさい、先生。今日もお会いできて嬉しいです。"
TARGET = "先生、今日も良い一日になりますように、祈っておりますね。辛いときは、私に頼ってください。"
OUT = TTS / "mari_base_test.wav"


def main() -> int:
    wav = synth_wav(
        TARGET,
        preset="bu_hez",  # 不走预设参照音，下面直接给路径
        spk_audio_path=REF_WAV,
        prompt_audio_path=REF_WAV,
        prompt_audio_text=REF_TEXT,
        use_bert=False,
        gpt_model=str(GPT),
        sovits_model=str(SOVITS),
    )
    OUT.write_bytes(wav)
    print(f"OK -> {OUT} ({len(wav)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
