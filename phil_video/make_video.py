"""西西弗神话视频合成：PIL 章节背景 + ASS 字幕 + ffmpeg 编码拼接。

前置：tts_batch.py 已合成 audio/NN_II.wav 并写好 manifest.json。
产物：seg/*.mp4 → 西西弗神话_加缪与荒诞.mp4

用法（Python 3.12 全局）：
  python make_video.py            # 全流程
  python make_video.py probe      # 只算时间轴/总时长
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
AUDIO_DIR = ROOT / "audio"
BG_DIR = ROOT / "bg"
SUBS_DIR = ROOT / "subs"
SEG_DIR = ROOT / "seg"
OUT_MP4 = ROOT / "西西弗神话_加缪与荒诞.mp4"

FFMPEG = Path(
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
)
FONT_DIR = Path(r"C:\Windows\Fonts")

SR = 32000
LEAD, GAP, TAIL = 0.5, 0.28, 1.05  # 章内节奏（秒）
TITLE_S, END_S = 5.5, 6.5  # 片头/片尾卡时长
FPS = 24
W, H = 1920, 1080

# 名句卡片：（章号，句序号，展示文本）——在该句朗读期间浮现
QUOTES: list[tuple[str, int, str]] = [
    ("01", 3, "真正严肃的哲学问题只有一个：自杀。"),
    ("02", 7, "人的呼唤，与世界不合理的沉默之间的对抗。"),
    ("06", 6, "重要的不是活得最好，而是活得最多。"),
    ("07", 10, "没有不能被蔑视战胜的命运。"),
    ("07", 11, "攀登山顶的搏斗本身，足以充实人的心灵。"),
    ("07", 12, "应当想象，西西弗是幸福的。"),
]

# 若总时长偏离目标，用 atempo 微调朗读速度（1.0 = 不调）
# 注意：-t 会把变长音频截回原长，此路不通；微调用 stretch_atempo.py 逐句拉伸
TUNE_ATEMPO = 1.0


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _gradient() -> Image.Image:
    """深蓝夜色纵向渐变 + 抖动噪声（防 x264 色带）。"""
    top = np.array([10, 13, 22], dtype=np.float32)
    bottom = np.array([21, 27, 44], dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    rows = top[None, None, :] * (1 - t) + bottom[None, None, :] * t
    arr = np.repeat(rows, W, axis=1)
    rng = np.random.default_rng(42)
    arr += rng.normal(0.0, 1.6, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _boulder(img: Image.Image, cx: int, cy: int, r: int) -> None:
    """淡出的圆——既是月亮也是那块石头。"""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 38, 60, 110))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(90, 104, 142, 150), width=3)
    d.ellipse((cx - r // 3, cy - r // 3, cx + r // 4, cy + r // 4), outline=(70, 82, 116, 90), width=2)
    img.alpha_composite(overlay)


def _text_sh(draw: ImageDraw.ImageDraw, xy, s, font, fill, anchor=None, sh=(0, 3)):
    x, y = xy
    draw.text((x + sh[0], y + sh[1]), s, font=font, fill=(0, 0, 0, 140), anchor=anchor)
    draw.text((x, y), s, font=font, fill=fill, anchor=anchor)


def chapter_bg(no: str, title: str) -> Path:
    img = _gradient().convert("RGBA")
    _boulder(img, cx=1510, cy=430, r=250)
    # 右上角巨大的幽灵章节数字
    f_num = _font("msyh.ttc", 340)
    d = ImageDraw.Draw(img)
    d.text((1740, 120), no, font=f_num, fill=(255, 255, 255, 14), anchor="ra")
    # 顶部小刊头
    f_kicker = _font("msyh.ttc", 27)
    _text_sh(d, (118, 84), "西 西 弗 神 话   ·   LE MYTHE DE SISYPHE", f_kicker, (138, 147, 168, 255))
    d.rectangle((118, 132, 462, 133), fill=(120, 130, 158, 120))
    # 章节标题
    f_label = _font("msyh.ttc", 30)
    _text_sh(d, (118, 176), f"第 {no} 节", f_label, (154, 163, 184, 255))
    f_title = _font("simkai.ttf", 84)
    _text_sh(d, (114, 222), title, f_title, (232, 234, 240, 255), sh=(0, 4))
    d.rectangle((118, 346, 238, 349), fill=(201, 169, 97, 220))  # 金色短线
    out = BG_DIR / f"chap_{no}.png"
    img.convert("RGB").save(out)
    return out


def card_bg(kind: str) -> Path:
    img = _gradient().convert("RGBA")
    _boulder(img, cx=960, cy=520, r=330)
    d = ImageDraw.Draw(img)
    if kind == "title":
        f1 = _font("simkai.ttf", 168)
        _text_sh(d, (960, 400), "西西弗神话", f1, (238, 236, 228, 255), anchor="mm", sh=(0, 6))
        f2 = _font("msyh.ttc", 42)
        _text_sh(d, (960, 545), "阿尔贝·加缪 · 荒诞与反抗 · 十分钟细读", f2, (190, 183, 160, 255), anchor="mm")
        f3 = _font("msyh.ttc", 27)
        _text_sh(d, (960, 640), "日本語ナレーション · 天津風（GPT-SoVITS）｜中文字幕", f3, (120, 128, 150, 255), anchor="mm")
        d.rectangle((870, 705, 1050, 708), fill=(201, 169, 97, 200))
    else:
        f1 = _font("simkai.ttf", 92)
        _text_sh(d, (960, 460), "「应当想象，西西弗是幸福的。」", f1, (227, 194, 126, 255), anchor="mm", sh=(0, 4))
        f2 = _font("msyh.ttc", 38)
        _text_sh(d, (960, 600), "—— 加缪《西西弗神话》", f2, (170, 160, 140, 255), anchor="mm")
        f3 = _font("msyh.ttc", 30)
        _text_sh(d, (960, 700), "完", f3, (120, 128, 150, 255), anchor="mm")
    out = BG_DIR / f"card_{kind}.png"
    img.convert("RGB").save(out)
    return out


# ---------- 时间轴 / 音频 ----------

def chapter_timeline() -> list[dict]:
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    chapters = []
    for ch in script["chapters"]:
        items, chunks = [], [np.zeros(int(LEAD * SR), dtype=np.float32)]
        t = LEAD
        sents = ch["sentences"]
        for si, _sent in enumerate(sents):
            key = f"{ch['no']}_{si:02d}"
            if key not in manifest:
                sys.exit(f"manifest 缺 {key}，先跑 tts_batch.py")
            data, r = sf.read(str(AUDIO_DIR / f"{key}.wav"), dtype="float32")
            assert r == SR, f"{key} 采样率 {r} != {SR}"
            chunks.append(data)
            items.append({"si": si, "start": round(t, 3), "end": round(t + len(data) / SR, 3)})
            t += len(data) / SR
            if si < len(sents) - 1:
                chunks.append(np.zeros(int(GAP * SR), dtype=np.float32))
                t += GAP
        chunks.append(np.zeros(int(TAIL * SR), dtype=np.float32))
        audio = np.concatenate(chunks)
        chapters.append({"no": ch["no"], "title": ch["title"], "items": items, "audio": audio, "dur": len(audio) / SR})
    return chapters


def _ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(ch: dict) -> Path:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei,46,&H00FFFFFF,&H00FFFFFF,&H96000000,&H96000000,0,0,0,0,100,100,0,0,1,1.6,2.0,2,200,200,66,1
Style: Quote,KaiTi,72,&H007EC2E3,&H007EC2E3,&H96000000,&H96000000,0,0,0,0,100,100,0,0,1,2.2,2.6,5,120,120,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    zh = {
        f"{c['no']}_{i:02d}": (s["zh"] if isinstance(s, dict) else s)
        for c in script["chapters"]
        for i, s in enumerate(c["sentences"])
    }
    lines = [header]
    for it in ch["items"]:
        key = f"{ch['no']}_{it['si']:02d}"
        text = zh[key].replace("\n", " ")
        lines.append(
            f"Dialogue: 0,{_ts(it['start'])},{_ts(it['end'] + 0.06)},Sub,,0,0,0,,{{\\fad(120,70)}}{text}"
        )
    for qno, qsi, qtext in QUOTES:
        if qno != ch["no"]:
            continue
        it = next(x for x in ch["items"] if x["si"] == qsi)
        lines.append(
            f"Dialogue: 1,{_ts(it['start'])},{_ts(it['end'] + 0.25)},Quote,,0,0,0,,"
            f"{{\\fad(300,320)\\an5\\pos(960,505)\\fsp8}}「{qtext}」"
        )
    out = SUBS_DIR / f"chap_{ch['no']}.ass"
    out.write_text("\n".join(lines), encoding="utf-8-sig")
    return out


# ---------- ffmpeg ----------

def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        print(p.stderr[-3000:])
        sys.exit(f"ffmpeg 失败: {' '.join(cmd[:6])}…")


def encode_segment(png: Path, audio_src: str, ass: Path | None, dur: float, out: Path, fade_out_d: float = 0.7) -> None:
    vf = [f"fade=t=in:st=0:d=0.5", f"fade=t=out:st={max(dur - fade_out_d - 0.05, 0):.3f}:d={fade_out_d}"]
    if ass:
        ass_arg = str(ass).replace("\\", "/").replace(":", r"\:")
        fonts_arg = str(FONT_DIR).replace("\\", "/").replace(":", r"\:")
        vf.append(f"ass=filename='{ass_arg}':fontsdir='{fonts_arg}'")
    af = []
    if TUNE_ATEMPO != 1.0:
        af.append(f"atempo={TUNE_ATEMPO}")
    cmd = [
        str(FFMPEG), "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-i", str(png),
    ]
    if audio_src == "anull":
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    else:
        cmd += ["-i", audio_src]
    cmd += [
        "-vf", ",".join(vf),
    ]
    if af:
        cmd += ["-af", ",".join(af)]
    cmd += [
        "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "19",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out),
    ]
    _run(cmd)


def probe_duration(path: Path) -> float:
    p = subprocess.run(
        [str(FFMPEG), "-hide_banner", "-i", str(path)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.?\d*)", p.stdout)
    if not m:
        sys.exit(f"读不到时长: {path}\n{p.stdout[-1500:]}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def main(probe_only: bool = False) -> None:
    for d in (BG_DIR, SUBS_DIR, SEG_DIR):
        d.mkdir(exist_ok=True)
    chapters = chapter_timeline()
    speech_total = sum(c["dur"] for c in chapters)
    total = TITLE_S + speech_total + END_S
    print(f"朗读 {speech_total:.1f}s = {speech_total/60:.2f} min；成片预计 {total:.1f}s = {total/60:.2f} min")
    if probe_only:
        return

    card_bg("title")
    card_bg("end")
    segs = []
    encode_segment(BG_DIR / "card_title.png", "anull", None, TITLE_S, SEG_DIR / "card_title.mp4", fade_out_d=1.0)
    segs.append(SEG_DIR / "card_title.mp4")
    for ch in chapters:
        wav = ROOT / "audio" / f"chap_{ch['no']}.wav"
        sf.write(str(wav), ch["audio"], SR, subtype="PCM_16")
        ass = write_ass(ch)
        chapter_bg(ch["no"], ch["title"])
        out = SEG_DIR / f"chap_{ch['no']}.mp4"
        encode_segment(BG_DIR / f"chap_{ch['no']}.png", str(wav), ass, ch["dur"], out)
        segs.append(out)
        print(f"chap {ch['no']} done ({ch['dur']:.1f}s)")
    encode_segment(BG_DIR / "card_end.png", "anull", None, END_S, SEG_DIR / "card_end.mp4", fade_out_d=1.5)
    segs.append(SEG_DIR / "card_end.mp4")

    lst = SEG_DIR / "list.txt"
    lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
    _run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(OUT_MP4)])
    d = probe_duration(OUT_MP4)
    print(f"成片 {OUT_MP4}  时长 {d:.1f}s = {d/60:.2f} min  大小 {OUT_MP4.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    main(probe_only=sys.argv[1:] == ["probe"])
