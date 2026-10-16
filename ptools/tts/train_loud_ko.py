"""用抬高 6 dB 的韩语原声，从没有电音的底模声码器再训 2 轮。"""
import shutil
import subprocess

import train_perlica as t

SRC = t.TTS / "perlica_train"
OPT = t.TTS / "perlica_loud_ft"
OUT = t.TTS / "perlica_loud_ckpt"


def _link(name: str):
    dst = OPT / name
    if dst.exists():
        return
    subprocess.check_call(["cmd", "/c", "mklink", "/J", str(dst), str(SRC / name)])


def main():
    OPT.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in ("2-name2text.txt", "6-name2semantic.tsv"):
        dst = OPT / name
        if not dst.exists():
            shutil.copy2(SRC / name, dst)
    for name in ("4-cnhubert", "7-sv_cn"):
        _link(name)
    wavs = OPT / "5-wav32k"
    n = len(list(wavs.glob("*.wav"))) if wavs.is_dir() else 0
    if n < 100:
        raise SystemExit(f"抬音量后的 wav 只有 {n} 条，先跑 boost_perlica.py")

    t.OPT = OPT
    t.OUT = OUT
    t.EXP = "perlica_loud"
    t.EPOCHS = 2
    t.SAVE_EVERY = 1
    t.BATCH = 2
    print(f"s2 from base on louder wavs, epochs {t.EPOCHS}, batch {t.BATCH}", flush=True)
    t.stage_s2()
    print("training done", flush=True)


if __name__ == "__main__":
    main()
