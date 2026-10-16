"""从没有电音的 v2ProPlus 底模声码器接着训 2 轮韩语佩丽卡。

新目录，不读 perlica_train/logs_s2，避免续上已经有电音的旧声码器。
"""
import shutil
import subprocess
from pathlib import Path

import train_perlica as t

SRC = t.TTS / "perlica_train"
OPT = t.TTS / "perlica_base_ft"
OUT = t.TTS / "perlica_base_ckpt"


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
    for name in ("4-cnhubert", "5-wav32k", "7-sv_cn"):
        _link(name)

    t.OPT = OPT
    t.OUT = OUT
    t.EXP = "perlica_base"
    t.EPOCHS = 2
    t.SAVE_EVERY = 1
    t.BATCH = 2
    print(f"s2 from base, epochs {t.EPOCHS}, batch {t.BATCH}", flush=True)
    t.stage_s2()
    print("training done", flush=True)


if __name__ == "__main__":
    main()
