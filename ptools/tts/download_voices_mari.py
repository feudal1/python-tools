"""从 SchaleDB 下载伊落玛丽（蔚蓝档案）日语语音 mp3 到 ptools/tts/mari/。

数据来源: https://schaledb.com/data/jp/voice.json —— SchaleDB 按学生整理的
语音清单，条目 {Group, AudioClip, Transcription}；AudioClip 以 jp_mari/ 开头
的是玛丽（jp_marina 是玛丽娜，注意排除），音频直链在
https://r2.schaledb.com/voice/ 下。清单入库 mari_raw.json，文本直接用
官方日语转写，不需要 whisper。

同时生成 filelist_mari.txt（每行 `序号_标题|日语台词`）。已存在的文件跳过。
用法: python download_voices_mari.py
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

TTS = Path(__file__).resolve().parent
RAW = TTS / "mari_raw.json"
OUT_DIR = TTS / "mari"
FILELIST = TTS / "filelist_mari.txt"
VOICE_JSON = "https://schaledb.com/data/jp/voice.json"
AUDIO_BASE = "https://r2.schaledb.com/voice/"
UA = {"User-Agent": "Mozilla/5.0 (voice-downloader)"}


def _is_audio(p: Path) -> bool:
    """有 ID3/mp3 帧头即为真音频（不能按大小判，吼声只有几 KB）。"""
    head = p.read_bytes()[:4]
    return p.stat().st_size > 1000 and (head[:3] == b"ID3" or head[0] == 0xFF)


def safe_name(title: str) -> str:
    return re.sub(r'[\\/:*?"<>|—]', "_", title).strip("_")


def fetch_rows() -> list[dict]:
    req = urllib.request.Request(VOICE_JSON, headers=UA)
    data = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))
    rows = []
    for _cid, cats in data.items():
        for _cat, groups in (cats or {}).items():
            for g in groups or []:
                clip = str(g.get("AudioClip") or "")
                if not clip.startswith("jp_mari/"):
                    continue  # jp_marina 是玛丽娜，别混进来
                text = re.sub(r"\s+", "", str(g.get("Transcription") or ""))
                rows.append(
                    {
                        "title": str(g.get("Group") or Path(clip).stem),
                        "text": text,
                        "audio": AUDIO_BASE + clip,
                    }
                )
    return rows


def main() -> int:
    if RAW.exists():
        rows = json.loads(RAW.read_text(encoding="utf-8"))
    else:
        rows = fetch_rows()
        RAW.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} 条 -> {RAW.name}")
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
