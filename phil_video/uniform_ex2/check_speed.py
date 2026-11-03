"""manifest 语速离群检查：>8 字/s 即坏样本（赶稿/截尾），列出后删 wav 重抽。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
m = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
sents = {k: v for k, v in m.items() if not k.startswith("_")}
bad = {k: round(len(v["text"]) / v["dur"], 1) for k, v in sents.items()
       if v["dur"] > 0 and len(v["text"]) / v["dur"] > 8}
total = sum(v["dur"] for v in sents.values())
chars = sum(len(v["text"]) for v in sents.values())
print(f"wav {len(sents)}  speech {total:.1f}s  chars {chars}  speed {chars/total:.2f} c/s  stretched={m.get('_stretched')}")
print(f"outliers>8: {bad if bad else 'none'}")
sys.exit(1 if bad else 0)
