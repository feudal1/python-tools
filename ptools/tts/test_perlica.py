"""佩丽卡韩语模型合成验收：用微调产物合成一段韩语，输出 perlica_ft_test.wav。

参考音频用训练集里的短句（32kHz perlica_wav/），语言标记"韩文"（all_ko）。
用法: python test_perlica.py  （在 python-tools 根目录跑，或任意目录均可）
"""
import os
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent
REPO = TTS.resolve().parents[1] / "third_party" / "GPT-SoVITS"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "GPT_SoVITS"))
os.environ.setdefault("is_half", "False")
# 底模在 ~/.cache/gsv/，inference_webui 默认找 REPO/GPT_SoVITS/pretrained_models/，用环境变量指过去
CACHE = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
os.environ.setdefault("cnhubert_base_path", str(CACHE / "chinese-hubert-base"))
os.environ.setdefault("bert_path", str(CACHE / "chinese-roberta-wwm-ext-large"))
# inference_webui 在 import 时就会按 gpt_path/sovits_path 加载默认权重，提前指定成微调产物；
# sv.py 等模块用相对 cwd 的路径找模型，进程必须在 REPO 根目录跑
def _pick_latest(paths):
    """按 epoch、再按 step 取最新。同为 e30 时 s1770 要盖过旧的 s930。"""
    import re

    def key(p):
        ep = re.search(r"e(\d+)", p.stem)
        step = re.search(r"_s(\d+)", p.stem)
        return (int(ep.group(1)) if ep else 0, int(step.group(1)) if step else 0)

    return max(paths, key=key)


_gpt = _pick_latest(list((TTS / "perlica_ckpt").glob("perlica-e*.ckpt")))
_sov = _pick_latest(list((TTS / "perlica_ckpt").glob("perlica_e*_s*.pth")))
os.environ.setdefault("gpt_path", str(_gpt))
os.environ.setdefault("sovits_path", str(_sov))
os.chdir(REPO)

import soundfile as sf  # noqa: E402

from GPT_SoVITS.inference_webui import (  # noqa: E402
    change_gpt_weights,
    change_sovits_weights,
    get_tts_wav,
)

TARGET = "관리자, 오늘도 좋은 바람이 불고 있어. 함께 나아가자."
OUT = TTS / "perlica_ft_test.wav"


def _pick_ref():
    """参照音必须 3~10 秒。从切片清单里挑最接近 5.5 秒、且来自精英化晋升3 的一条。"""
    import soundfile as sf

    list_path = TTS / "perlica_data" / "name2text.list"
    wav_dir = TTS / "perlica_sliced"
    best = None
    for line in list_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        name, _spk, _lang, text = line.split("|", 3)
        path = wav_dir / name
        if not path.exists():
            continue
        with sf.SoundFile(path) as s:
            dur = len(s) / s.samplerate
        if not 3.0 <= dur <= 10.0:
            continue
        score = abs(dur - 5.5) + (0 if name.startswith("11_") else 3)
        if best is None or score < best[0]:
            best = (score, path, text)
    if best is None:
        raise SystemExit(f"切片清单里没有 3~10 秒的参照音: {list_path}")
    return best[1], best[2]


def _pick_latest(paths):
    """按 epoch、再按 step 取最新。同为 e30 时 s1770 要盖过旧的 s930。"""
    import re

    def key(p):
        ep = re.search(r"e(\d+)", p.stem)
        step = re.search(r"_s(\d+)", p.stem)
        return (int(ep.group(1)) if ep else 0, int(step.group(1)) if step else 0)

    return max(paths, key=key)


def main() -> int:
    gpt = _pick_latest(list((TTS / "perlica_ckpt").glob("perlica-e*.ckpt")))
    sovits = _pick_latest(list((TTS / "perlica_ckpt").glob("perlica_e*_s*.pth")))
    print("GPT   :", gpt)
    print("SoVITS:", sovits)
    ref_wav, ref_text = _pick_ref()
    print("REF   :", ref_wav)
    print("REF文 :", ref_text)
    change_gpt_weights(gpt_path=str(gpt))
    change_sovits_weights(sovits_path=str(sovits))
    res = list(get_tts_wav(
        ref_wav_path=str(ref_wav),
        prompt_text=ref_text,
        prompt_language="韩文",
        text=TARGET,
        text_language="韩文",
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
