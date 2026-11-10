"""faster-whisper 转写可可萝语音 -> filelist_kokkoro.txt（`名字|日语台词`）。

kokkoro/ 下的 mp3 按文件名排序与 kokkoro_raw.json 顺序一致。
GPU 被占用时自动跑 CPU int8。转写结果写入 kokkoro_transcript.json 留档，
方便人工校对后重生成 filelist（带 --from-json 时直接用留档文本）。
"""
import json
import sys
from pathlib import Path

TTS = Path(__file__).resolve().parent
SRC = TTS / "kokkoro"
FILELIST = TTS / "filelist_kokkoro.txt"
DUMP = TTS / "kokkoro_transcript.json"


def main() -> int:
    mp3s = sorted(SRC.glob("*.mp3"))
    if not mp3s:
        print("缺少", SRC)
        return 1

    if "--from-json" in sys.argv:
        data = json.loads(DUMP.read_text(encoding="utf-8"))
    else:
        import torch
        from faster_whisper import WhisperModel

        device = "cuda" if torch.cuda.is_available() and _gpu_free() else "cpu"
        kw = dict(device=device, compute_type="float16" if device == "cuda" else "int8")
        print("whisper device:", device)
        model = WhisperModel("medium", **kw)
        data = {}
        for i, p in enumerate(mp3s, 1):
            segs, _ = model.transcribe(str(p), language="ja", beam_size=5,
                                     vad_filter=True)
            text = "".join(s.text for s in segs).strip()
            data[p.stem] = text
            print(f"[{i}/{len(mp3s)}] {p.stem}: {text}")
        DUMP.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = []
    missing = []
    for p in mp3s:
        t = data.get(p.stem, "").strip()
        if not t:
            missing.append(p.stem)
            continue
        lines.append(f"{p.stem}|{t}")
    FILELIST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {FILELIST.name}: {len(lines)} 行", f"空转写: {missing}" if missing else "")
    return 0


def _gpu_free() -> bool:
    import torch
    try:
        free, _ = torch.cuda.mem_get_info()
        return free > 2.5 * 1024**3
    except Exception:
        return False


if __name__ == "__main__":
    sys.exit(main())
