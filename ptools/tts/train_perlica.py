"""佩丽卡（韩语）GPT-SoVITS (v2ProPlus) 训练编排。仿 train_amatsukaze.py，跨机器可用。

阶段:
  prep         perlica_kr/*.wav(48k) -> WAV(32k) + perlica_data/name2text.list（lang=ko）
  get_text     1-get-text.py   -> 2-name2text.txt（韩语 jamo 音素；BERT 仅中文需要）
  get_hubert   2-get-hubert-wav32k.py + 2-get-sv.py -> 4-cnhubert/5-wav32k/7-sv_cn
  get_semantic 3-get-semantic.py -> 6-name2semantic.tsv
  s1           GPT 微调   -> perlica_ckpt/perlica-e*.ckpt
  s2           SoVITS 微调 -> perlica_ckpt/perlica_e*_s*.pth
  all          依次执行以上全部
  status       打印各阶段产物状态

质检后的长独白按静音切成约 2–3 秒再训（见 prep_perlica.py）。默认 10 epoch：
30 轮会把 SoVITS 训出金属噪声（可用 GSV_EPOCHS 覆盖）。显存紧时 GSV_BATCH=1。
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent                    # python-tools/ptools/tts


def _find_repo() -> Path:
    """向上找 third_party/GPT-SoVITS（仓库拆分后根目录层级变了，不再写死 parents[N]）。"""
    for base in [TTS, *TTS.parents]:
        cand = base / "third_party" / "GPT-SoVITS"
        if (cand / "GPT_SoVITS").is_dir():
            return cand
    raise SystemExit("未找到 third_party/GPT-SoVITS（从 %s 向上）" % TTS)


REPO = _find_repo()
GPT = REPO / "GPT_SoVITS"
DATA = TTS / "perlica_data"
WAV = TTS / "perlica_sliced"                        # prep 按静音切开后的短段
OPT = TTS / "perlica_train"                              # 特征产物 + 日志
OUT = TTS / "perlica_ckpt"                               # 模型产物
CACHE = Path(os.environ.get("GSV_CACHE", str(Path.home() / ".cache" / "gsv")))
VENV_PY = sys.executable

EXP = "perlica"
VERSION = os.environ.get("GSV_VERSION", "v2ProPlus")
LIST = DATA / "name2text.list"
def _n_rows():
    """name2text.list 的行数，切片后条数不固定。"""
    if not LIST.exists():
        return 0
    return sum(1 for line in LIST.read_text(encoding="utf-8").splitlines() if line.strip())
EPOCHS = int(os.environ.get("GSV_EPOCHS", "10"))
SAVE_EVERY = int(os.environ.get("GSV_SAVE_EVERY", "2"))
BATCH = int(os.environ.get("GSV_BATCH", "4"))  # 显存吃紧(比如游戏占用)可 GSV_BATCH=2

BERT = CACHE / "chinese-roberta-wwm-ext-large"
CNHUBERT = CACHE / "chinese-hubert-base"
SV_CKPT = CACHE / "sv" / "pretrained_eres2netv2w24s4ep4.ckpt"
S1_PRETRAINED = CACHE / "s1v3.ckpt"
if VERSION == "v2":
    S2G_PRETRAINED = CACHE / "s2G2333k.pth"
    S2D_DEFAULT = CACHE / "s2D2333k.pth"
else:
    S2G_PRETRAINED = CACHE / "s2Gv2ProPlus.pth"
    S2D_DEFAULT = CACHE / "s2Dv2ProPlus.pth"
S2D_PRETRAINED = Path(os.environ.get("GSV_S2D", str(S2D_DEFAULT)))


def _s2_template() -> str:
    """官方 v2 的 SoVITS 训练模板就叫 s2.json，其余版本是 s2<版本>.json。"""
    return "s2.json" if VERSION == "v2" else f"s2{VERSION}.json"


def _require(*paths):
    missing = [str(p) for p in paths if not Path(p).exists()]
    if missing:
        raise SystemExit("缺少预训练/输入文件:\n  " + "\n  ".join(missing))


def _base_env():
    env = dict(os.environ)
    # prepare 阶段官方脚本 shell 出 ffmpeg CLI；本机用 imageio-ffmpeg 的二进制放在
    # .venv/Scripts/ffmpeg.exe，这里把 venv Scripts 目录前置进 PATH
    venv_scripts = Path(sys.executable).parent
    env["PATH"] = os.pathsep.join([str(venv_scripts), env.get("PATH", "")])
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(GPT), str(REPO), env.get("PYTHONPATH", "")) if p
    )
    env["is_half"] = "False"
    env.setdefault("_CUDA_VISIBLE_DEVICES", "0")
    # GPU 训练限制显存占比，避免吃满整卡把游戏/桌面挤死（2026-10-13 实测死机教训）；
    # expandable_segments 消除分配器碎片——batch1 在 7.2GB 上限内仍会因 ~1GB 碎片 OOM
    env.setdefault("GSV_MEM_FRACTION", "0.45")
    env.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    return env


def run(cmd, env=None):
    cmd = [str(c) for c in cmd]
    print("$ " + " ".join(cmd), flush=True)
    p = subprocess.run(cmd, env=env or _base_env(), cwd=str(REPO))
    if p.returncode != 0:
        raise SystemExit(f"FAILED rc={p.returncode}: {' '.join(cmd)}")


def _merge(src: Path, dst: Path):
    """官方 prepare 脚本按 i_part 落盘分片，webui 负责合并——这里做同样的事。"""
    if not src.exists():
        raise SystemExit(f"缺少分片产物: {src}")
    dst.write_text(src.read_text(encoding="utf-8").strip("\n") + "\n", encoding="utf-8")
    src.unlink()
    print(f"merged {src.name} -> {dst.name}")


def _dataset_env(with_wav_dir=True):
    env = _base_env()
    env.update({
        "inp_text": str(LIST),
        "inp_wav_dir": str(WAV) if with_wav_dir else "",
        "exp_name": EXP,
        "i_part": "0",
        "all_parts": "1",
        "opt_dir": str(OPT),
    })
    return env


def stage_prep():
    _require(TTS / "filelist_perlica.txt", TTS / "download_voices_perlica.py")
    run([VENV_PY, TTS / "prep_perlica.py"])


def stage_get_text():
    _require(LIST, BERT)
    env = _dataset_env()
    env["bert_pretrained_dir"] = str(BERT)
    run([VENV_PY, GPT / "prepare_datasets" / "1-get-text.py"], env)
    _merge(OPT / "2-name2text-0.txt", OPT / "2-name2text.txt")


def stage_get_hubert():
    _require(LIST, CNHUBERT, SV_CKPT)
    env = _dataset_env()
    env["cnhubert_base_dir"] = str(CNHUBERT)
    env["sv_path"] = str(SV_CKPT)
    run([VENV_PY, GPT / "prepare_datasets" / "2-get-hubert-wav32k.py"], env)
    if "Pro" in VERSION:  # v2Pro 系列还要提说话人嵌入
        run([VENV_PY, GPT / "prepare_datasets" / "2-get-sv.py"], env)


def stage_get_semantic():
    _require(LIST, S2G_PRETRAINED)
    env = _dataset_env(with_wav_dir=False)
    env["pretrained_s2G"] = str(S2G_PRETRAINED)
    env["s2config_path"] = str(GPT / "configs" / _s2_template())
    run([VENV_PY, GPT / "prepare_datasets" / "3-get-semantic.py"], env)
    _merge(OPT / "6-name2semantic-0.tsv", OPT / "6-name2semantic.tsv")


def stage_s1():
    import yaml

    _require(OPT / "2-name2text.txt", OPT / "6-name2semantic.tsv", S1_PRETRAINED)
    OUT.mkdir(parents=True, exist_ok=True)  # lightning 保存 e*.ckpt 时目录必须已存在
    with open(GPT / "configs" / "s1longer-v2.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["train"].update({
        "epochs": EPOCHS,
        "batch_size": BATCH,
        "precision": "32",  # CPU 训练必须 32
        "save_every_n_epoch": SAVE_EVERY,
        "if_save_latest": True,
        "if_save_every_weights": True,
        "if_dpo": False,
        "half_weights_save_dir": str(OUT),
        "exp_name": EXP,
    })
    cfg["data"]["num_workers"] = 0
    cfg["pretrained_s1"] = str(S1_PRETRAINED)
    cfg["train_semantic_path"] = str(OPT / "6-name2semantic.tsv")
    cfg["train_phoneme_path"] = str(OPT / "2-name2text.txt")
    cfg["output_dir"] = str(OPT / "logs_s1")
    OPT.mkdir(parents=True, exist_ok=True)
    tmp = OPT / "tmp_s1.yaml"
    with open(tmp, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True)
    env = _base_env()
    env["hz"] = "25hz"
    run([VENV_PY, GPT / "s1_train.py", "--config_file", tmp], env)


def stage_s2():
    _require(OPT / "2-name2text.txt", OPT / "6-name2semantic.tsv", S2G_PRETRAINED)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(GPT / "configs" / _s2_template(), encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["train"].update({
        "epochs": EPOCHS,
        "batch_size": BATCH,
        "fp16_run": False,
        "pretrained_s2G": str(S2G_PRETRAINED),
        "pretrained_s2D": str(S2D_PRETRAINED) if S2D_PRETRAINED.exists() else "",
        "if_save_latest": True,
        "if_save_every_weights": True,
        "save_every_epoch": SAVE_EVERY,
        "gpu_numbers": "0",
        "grad_ckpt": False,
    })
    cfg["model"]["version"] = VERSION
    cfg["data"]["exp_dir"] = str(OPT)
    cfg["s2_ckpt_dir"] = str(OPT)
    cfg["save_weight_dir"] = str(OUT)
    cfg["name"] = EXP
    cfg["version"] = VERSION
    OPT.mkdir(parents=True, exist_ok=True)
    (OPT / f"logs_s2_{VERSION}").mkdir(exist_ok=True)
    tmp = OPT / "tmp_s2.json"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    run([VENV_PY, GPT / "s2_train.py", "--config", tmp])


def stage_status():
    def count(glob):
        return len(list(Path(glob[0]).glob(glob[1]))) if Path(glob[0]).exists() else 0

    print(f"REPO   : {REPO}  exists={REPO.exists()}")
    print(f"CACHE  : {CACHE}")
    print(f"wav    : {count((WAV, '*.wav'))} / wav dir {WAV}")
    if LIST.exists():
        print(f"list   : {len(LIST.read_text(encoding='utf-8').strip().splitlines())} 行")
    else:
        print("list   : 缺少", LIST)
    for name, path in (
        ("2-name2text.txt", OPT / "2-name2text.txt"),
        ("4-cnhubert", OPT / "4-cnhubert"),
        ("5-wav32k", OPT / "5-wav32k"),
        ("7-sv_cn", OPT / "7-sv_cn"),
        ("6-name2semantic.tsv", OPT / "6-name2semantic.tsv"),
    ):
        n = count((path.parent, path.name)) if path.suffix else count((path, "*"))
        ok = "OK " if _n_rows() and n >= _n_rows() else "缺 "
        print(f"{ok}{name}: {n}")
    print(f"产物目录 {OUT}:")
    if OUT.exists():
        for f in sorted(OUT.iterdir()):
            print("   ", f.name, f.stat().st_size if f.is_file() else "<dir>")


STAGES = {
    "prep": stage_prep,
    "get_text": stage_get_text,
    "get_hubert": stage_get_hubert,
    "get_semantic": stage_get_semantic,
    "s1": stage_s1,
    "s2": stage_s2,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=list(STAGES) + ["all", "status"])
    args = ap.parse_args()
    if args.stage == "status":
        stage_status()
        return
    if args.stage == "all":
        for fn in (stage_prep, stage_get_text, stage_get_hubert,
                   stage_get_semantic, stage_s1, stage_s2):
            print(f"\n===== {fn.__name__} =====", flush=True)
            fn()
        return
    STAGES[args.stage]()


if __name__ == "__main__":
    main()
