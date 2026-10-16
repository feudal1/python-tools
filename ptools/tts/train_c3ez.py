"""用 C3EZ 的佩丽卡中文干音切片重训 v2ProPlus，不碰韩语那套权重。

数据: E:\\edge下载\\perlica\\perlica（一条干声整轨切出的 176 段，list 语言 ZH）。
产物: perlica_c3ez_ckpt/。默认 8 轮、每 2 轮存一次，避免再把声码器训出金属噪声。
"""
import os
from pathlib import Path

import train_perlica as t

SRC = Path(os.environ.get("C3EZ_SRC", r"E:\edge下载\perlica\perlica"))


def main():
    data = t.TTS / "perlica_c3ez_data"
    data.mkdir(parents=True, exist_ok=True)
    rows = []
    for line in (SRC / "perlica.list").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        wav, spk, _lang, text = line.split("|", 3)
        rows.append(f"{Path(wav).name}|{spk}|zh|{text}")
    list_path = data / "name2text.list"
    list_path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    t.DATA = data
    t.WAV = SRC
    t.OPT = t.TTS / "perlica_c3ez_train"
    t.OUT = t.TTS / "perlica_c3ez_ckpt"
    t.LIST = list_path
    t.EXP = "perlica_c3ez"
    t.EPOCHS = int(os.environ.get("GSV_EPOCHS", "8"))
    t.SAVE_EVERY = int(os.environ.get("GSV_SAVE_EVERY", "2"))
    t.BATCH = int(os.environ.get("GSV_BATCH", "2"))
    os.environ["bert_path"] = str(t.BERT)
    print(f"clips {len(rows)}  epochs {t.EPOCHS}  batch {t.BATCH}", flush=True)
    stages = [t.stage_get_text]
    if not (t.OPT / "4-cnhubert").is_dir():
        stages.append(t.stage_get_hubert)
    stages += [t.stage_get_semantic, t.stage_s1, t.stage_s2]
    for fn in stages:
        print(f"\n===== {fn.__name__} =====", flush=True)
        fn()
        if fn is t.stage_get_text:
            n = sum(1 for line in (t.OPT / "2-name2text.txt").read_text(encoding="utf-8").splitlines() if line.strip())
            if n < len(rows) // 2:
                raise SystemExit(f"音素只写出 {n} 行，中文 G2P 没跑通，停止训练")
    print("training done", flush=True)


if __name__ == "__main__":
    main()
