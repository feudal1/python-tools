"""从公主连结 BWIKI 下载可可萝语音 mp3 到 ptools/tts/kokkoro/。

数据来源: kokkoro_raw.json —— 由
https://wiki.biligame.com/pcr/可可萝 页面 api parse prop=text 的 HTML
提取的 76 条 {title, text, audio}（音频是 patchwiki.biligame.com 直链 mp3，
text 是页面上的中文台词/说明，仅作参考，训练文本走 whisper 日语转写）。

同时生成 filelist_kokkoro.txt（每行 `序号_标题|中文参考`，日语转写后
由 transcribe_kokkoro.py 覆盖为日语文本）。已存在的文件跳过。
用法: python download_voices_kokkoro.py
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

TTS = Path(__file__).resolve().parent
RAW = TTS / "kokkoro_raw.json"
OUT_DIR = TTS / "kokkoro"
FILELIST = TTS / "filelist_kokkoro.txt"
UA = {"User-Agent": "Mozilla/5.0 (voice-downloader)"}


def _is_audio(p: Path) -> bool:
    """有 ID3/mp3 帧头即为真音频（普攻吼声只有 ~4KB，不能按大小判）。"""
    head = p.read_bytes()[:4]
    return p.stat().st_size > 1000 and (head[:3] == b"ID3" or head[0] == 0xFF)


def safe_name(title: str) -> str:
    return re.sub(r'[\\/:*?"<>|—]', "_", title).strip("_")


def main() -> int:
    if not RAW.exists():
        print("缺少", RAW)
        return 1
    rows = json.loads(RAW.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(exist_ok=True)

    ok = fail = 0
    fl_lines = []
    for i, r in enumerate(rows, 1):
        base = f"{i:02d}_{safe_name(r['title'])}"
        dst = OUT_DIR / f"{base}.mp3"
        fl_lines.append(f"{base}|{r['text']}")
        if dst.exists() and _is_audio(dst):
            ok += 1
            continue
        try:
            req = urllib.request.Request(r["audio"], headers=UA)
            with urllib.request.urlopen(req, timeout=60) as resp, open(dst, "wb") as f:
                f.write(resp.read())
            if not _is_audio(dst):
                raise RuntimeError(f"bad content {dst.stat().st_size}B")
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
