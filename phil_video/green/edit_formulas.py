"""公式文本拆行升级（配合实测宽度自适应字号）。改完同时同步进中文备份稿。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NL = chr(92) + "N"

# (no, si) -> 新文本：拆行以解锁 120~130px 大字号
NEW = {
    ("02", 6): "正向：沿 L 前进" + NL + "区域 D 始终在左手边",
    ("03", 3): "∂Q/∂x − ∂P/∂y" + NL + "= 1 − (−1) = 2",
    ("04", 9): "水平线段上 dy = 0" + NL + "竖直线段上 dx = 0",
    ("05", 2): "L: y = √(1−x²)" + NL + "B(1,0) → A(−1,0)",
    ("05", 4): "∂Q/∂x − ∂P/∂y" + NL + "= 3 − (−2) = 5",
    ("07", 3): "∂Q/∂x − ∂P/∂y = 常数" + NL + "→ 积分变面积",
    ("08", 1): "∫L (x−y)dx + (x+y)dy" + NL + "L: y = x²",
}

sp = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
hit = set()
for ev in sp["formulas"]:
    key = (ev["no"], ev["si"])
    if key in NEW:
        ev["text"] = NEW[key]
        hit.add(key)
assert hit == set(NEW), f"没匹配到: {set(NEW) - hit}"
(ROOT / "script.json").write_text(json.dumps(sp, ensure_ascii=False, indent=1), encoding="utf-8")

# 同步 formulas 到中文备份稿（restore_zh.py 回退时保留新版公式板书）
bak = json.loads((ROOT / "script.zh.json.bak").read_text(encoding="utf-8"))
bak["formulas"] = sp["formulas"]
(ROOT / "script.zh.json.bak").write_text(json.dumps(bak, ensure_ascii=False, indent=1), encoding="utf-8")
print("formulas upgraded:", len(NEW))
