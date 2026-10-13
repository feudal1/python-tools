"""恢复纯中文讲稿（供中文版重合成/重建用）。merge_ja_math.py 的逆操作。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
zh = json.loads((ROOT / "script.zh.json.bak").read_text(encoding="utf-8"))
zh["meta"]["outfile"] = "格林公式与补线法_考研数学一_中文版.mp4"
zh["meta"]["credit"] = "朗读 · 天津风（GPT-SoVITS）｜板书式字幕"
# 主公式拆两行：\\N 在 ASS 里是换行
zh["formulas"][0]["text"] = "∮L P dx + Q dy" + chr(92) + "N=  ∬D ( ∂Q/∂x − ∂P/∂y ) dxdy"
(ROOT / "script.json").write_text(json.dumps(zh, ensure_ascii=False, indent=1), encoding="utf-8")
print("zh-only script restored,", sum(len(c["sentences"]) for c in zh["chapters"]), "sentences")
