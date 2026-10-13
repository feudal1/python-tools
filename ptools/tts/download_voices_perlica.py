"""从森空岛终末地 WIKI 下载佩丽卡韩语语音到 ptools/tts/perlica_kr/。

数据来源: perlica_kr_raw.json —— 用浏览器在
https://wiki.skland.com/endfield/detail?mainTypeId=1&subTypeId=1&gameEntryId=5
切到「韩语：柳惠知」tab 后翻页抓取的 84 条 {title, text, audio}。
音频是 bbs.hycdn.cn 直链 wav（48kHz mono），无需签名。

同时生成 filelist_perlica.txt（每行 `序号_标题|韩语文本`，仿 filelist_amatsukaze.txt）。
已存在的 wav 跳过。用法: python download_voices_perlica.py
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

TTS = Path(__file__).resolve().parent
RAW = TTS / "perlica_kr_raw.json"
OUT_DIR = TTS / "perlica_kr"
FILELIST = TTS / "filelist_perlica.txt"
UA = {"User-Agent": "Mozilla/5.0 (voice-downloader)"}


def safe_name(title: str) -> str:
    return re.sub(r'[\\/:*?"<>|—]', "_", title).strip("_")


def main() -> int:
    if not RAW.exists():
        print("缺少", RAW)
        return 1
    rows = json.loads(RAW.read_text(encoding="utf-8"))
    # 按抓取时的 title 去重后稳定排序，序号前缀保证顺序稳定、可重跑
    seen = {}
    for r in rows:
        seen.setdefault(r["title"], r)
    rows = [seen[t] for t in sorted(seen, key=lambda t: [r["title"] for r in rows].index(t))]
    OUT_DIR.mkdir(exist_ok=True)

    ok = fail = 0
    fl_lines = []
    for i, r in enumerate(rows, 1):
        base = f"{i:02d}_{safe_name(r['title'])}"
        dst = OUT_DIR / f"{base}.wav"
        fl_lines.append(f"{base}|{r['text']}")
        if dst.exists() and dst.stat().st_size > 10000:
            ok += 1
            continue
        try:
            req = urllib.request.Request(r["audio"], headers=UA)
            with urllib.request.urlopen(req, timeout=60) as resp, open(dst, "wb") as f:
                f.write(resp.read())
            size = dst.stat().st_size
            if size < 10000:
                raise RuntimeError(f"suspicious size {size}")
            ok += 1
            time.sleep(0.2)
        except Exception as e:
            print("FAIL", base, type(e).__name__, str(e)[:100])
            fail += 1
    FILELIST.write_text("\n".join(fl_lines) + "\n", encoding="utf-8")
    print(f"done: {ok} ok, {fail} failed -> {FILELIST.name}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
