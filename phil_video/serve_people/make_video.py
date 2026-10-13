"""课程视频合成（参数化版）：PIL 背景 + ASS 字幕（含金句卡）+ ffmpeg。

课程元信息、金句卡（quotes）、公式卡（formulas，本课无）全部来自 script.json，
公式卡自动选体：含中文 → Microsoft YaHei（FormulaC），纯符号 → Cambria Math（Formula）。
用法：python make_video.py [probe]
（Python 3.12 全局，需 PIL/numpy/soundfile）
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

FFMPEG = Path(
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
)
FONT_DIR = Path(r"C:\Windows\Fonts")

SR = 32000
LEAD, GAP, TAIL = 0.5, 0.28, 1.05
TITLE_S, END_S = 5.5, 6.5
FPS = 24
W, H = 1920, 1080
TARGET_TOTAL = 598.0

META_DEFAULT = {
    "title": "课程标题",
    "subtitle": "副标题",
    "credit": "朗读 · 佩丽卡（GPT-SoVITS）",
    "kicker": "COURSE KICKER",
    "endquote": "「完」",
    "endattr": "",
    "outfile": "course.mp4",
}


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _gradient() -> Image.Image:
    top = np.array([10, 13, 22], dtype=np.float32)
    bottom = np.array([21, 27, 44], dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    rows = top[None, None, :] * (1 - t) + bottom[None, None, :] * t
    arr = np.repeat(rows, W, axis=1)
    rng = np.random.default_rng(42)
    arr += rng.normal(0.0, 1.6, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def _boulder(img: Image.Image, cx: int, cy: int, r: int) -> None:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 38, 60, 110))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(90, 104, 142, 150), width=3)
    d.ellipse((cx - r // 3, cy - r // 3, cx + r // 4, cy + r // 4), outline=(70, 82, 116, 90), width=2)
    img.alpha_composite(overlay)


def _text_sh(draw, xy, s, font, fill, anchor=None, sh=(0, 3)):
    x, y = xy
    draw.text((x + sh[0], y + sh[1]), s, font=font, fill=(0, 0, 0, 140), anchor=anchor)
    draw.text((x, y), s, font=font, fill=fill, anchor=anchor)


def _is_hangul(ch: str) -> bool:
    return "\uac00" <= ch <= "\ud7a3" or "\u1100" <= ch <= "\u11ff"


def _text_mixed_center(draw, y, s, size, fill, sh=(0, 3)):
    """按谚文分段选体的居中绘制：韩文段用 Malgun Gothic（雅黑无谚文字形），其余用雅黑。"""
    runs, cur, ko = [], "", None
    for ch in s:
        k = _is_hangul(ch)
        if ko is None or k == ko:
            cur, ko = cur + ch, k
        else:
            runs.append((cur, ko))
            cur, ko = ch, k
    if cur:
        runs.append((cur, ko))
    fonts = [_font("malgun.ttf" if ko else "msyh.ttc", size) for _, ko in runs]
    x = (W - sum(f.getlength(t) for (t, _), f in zip(runs, fonts))) / 2
    for (t, _), f in zip(runs, fonts):
        draw.text((x + sh[0], y + sh[1]), t, font=f, fill=(0, 0, 0, 140))
        draw.text((x, y), t, font=f, fill=fill)
        x += f.getlength(t)


def chapter_bg(meta: dict, no: str, title: str) -> Path:
    img = _gradient().convert("RGBA")
    _boulder(img, cx=1510, cy=430, r=250)
    f_num = _font("msyh.ttc", 340)
    d = ImageDraw.Draw(img)
    d.text((1740, 120), no, font=f_num, fill=(255, 255, 255, 14), anchor="ra")
    f_kicker = _font("msyh.ttc", 27)
    _text_sh(d, (118, 84), meta["kicker"], f_kicker, (138, 147, 168, 255))
    d.rectangle((118, 132, 462, 133), fill=(120, 130, 158, 120))
    f_label = _font("msyh.ttc", 30)
    _text_sh(d, (118, 176), f"第 {no} 节", f_label, (154, 163, 184, 255))
    f_title = _font("msyhbd.ttc", 74)
    _text_sh(d, (114, 224), title, f_title, (232, 234, 240, 255), sh=(0, 4))
    d.rectangle((118, 340, 238, 343), fill=(201, 169, 97, 220))
    out = BG_DIR / f"chap_{no}.png"
    img.convert("RGB").save(out)
    return out


def card_bg(meta: dict, kind: str) -> Path:
    img = _gradient().convert("RGBA")
    _boulder(img, cx=960, cy=520, r=330)
    d = ImageDraw.Draw(img)
    if kind == "title":
        f1 = _font("msyhbd.ttc", 132)
        _text_sh(d, (960, 395), meta["title"], f1, (238, 236, 228, 255), anchor="mm", sh=(0, 5))
        f2 = _font("msyh.ttc", 42)
        _text_sh(d, (960, 540), meta["subtitle"], f2, (190, 183, 160, 255), anchor="mm")
        f3 = _font("msyh.ttc", 27)
        _text_mixed_center(d, 621, meta["credit"], 27, (120, 128, 150, 255))
        d.rectangle((870, 700, 1050, 703), fill=(201, 169, 97, 200))
    else:
        f1 = _font("simkai.ttf", 80)
        _text_sh(d, (960, 455), meta["endquote"], f1, (227, 194, 126, 255), anchor="mm", sh=(0, 4))
        if meta["endattr"]:
            f2 = _font("msyh.ttc", 36)
            _text_sh(d, (960, 590), meta["endattr"], f2, (170, 160, 140, 255), anchor="mm")
        f3 = _font("msyh.ttc", 30)
        _text_sh(d, (960, 690), "完", f3, (120, 128, 150, 255), anchor="mm")
    out = BG_DIR / f"card_{kind}.png"
    img.convert("RGB").save(out)
    return out


def chapter_timeline(script: dict) -> list[dict]:
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    chapters = []
    for ch in script["chapters"]:
        items, chunks = [], [np.zeros(int(LEAD * SR), dtype=np.float32)]
        t = LEAD
        sents = ch["sentences"]
        for si in range(len(sents)):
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


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Microsoft YaHei,46,&H00FFFFFF,&H00FFFFFF,&H96000000,&H96000000,0,0,0,0,100,100,0,0,1,1.6,2.0,2,200,200,66,1
Style: Quote,KaiTi,72,&H007EC2E3,&H007EC2E3,&H96000000,&H96000000,0,0,0,0,100,100,0,0,1,2.2,2.6,5,120,120,0,1
Style: Formula,Cambria Math,96,&H00FAF0E8,&H00FAF0E8,&H96000000,&H82000E18,0,0,0,0,100,100,0,0,3,16,0,5,120,120,0,1
Style: FormulaC,Microsoft YaHei,66,&H00FAF0E8,&H00FAF0E8,&H96000000,&H82000E18,0,0,0,0,100,100,0,0,3,14,0,5,120,120,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _has_cjk(s: str) -> bool:
    return any("\u4e00" <= c <= "\u9fff" for c in s)


def write_ass(script: dict, ch: dict) -> Path:
    lines = [ASS_HEADER]
    zh = {
        f"{c['no']}_{i:02d}": (s["zh"] if isinstance(s, dict) else s)
        for c in script["chapters"]
        for i, s in enumerate(c["sentences"])
    }
    for it in ch["items"]:
        text = zh[f"{ch['no']}_{it['si']:02d}"].replace("\n", " ")
        lines.append(
            f"Dialogue: 0,{_ts(it['start'])},{_ts(it['end'] + 0.06)},Sub,,0,0,0,,{{\\fad(120,70)}}{text}"
        )

    def window(ev: dict) -> tuple[float, float]:
        si_end = ev.get("si_end", ev["si"])
        a = next(x for x in ch["items"] if x["si"] == ev["si"])
        b = next(x for x in ch["items"] if x["si"] == si_end)
        return a["start"], b["end"] + 0.25

    def _fit_formula_size(text: str, style: str) -> int:
        # 用真实字体量宽，从大到小取第一个能放进的字号（内容宽 ≤1780px，近乎全幅）
        fname = "cambria.ttc" if style == "Formula" else "msyh.ttc"
        ls = text.split("\\N")
        ladder = [170, 160, 150, 140, 130, 120] if style == "Formula" else [140, 130, 120, 110, 100]
        if len(ls) > 1:  # 多行块限高，避免顶到章节头
            ladder = [s for s in ladder if s <= 150] if style == "Formula" else [s for s in ladder if s <= 130]
        for size in ladder:
            f = _font(fname, size)
            if max(f.getlength(ln) for ln in ls) <= 1780:
                return size
        return ladder[-1]

    for ev in script.get("quotes", []):
        if ev["no"] != ch["no"]:
            continue
        a, b = window(ev)
        lines.append(
            f"Dialogue: 1,{_ts(a)},{_ts(b)},Quote,,0,0,0,,"
            f"{{\\fad(300,320)\\an5\\pos(960,690)\\fsp8}}「{ev['text']}」"
        )
    # 公式板书：章首即挂出，一直保持到下一个公式接替（本课无 formulas，机制保留）
    fmls = sorted(
        (ev for ev in script.get("formulas", []) if ev["no"] == ch["no"]),
        key=lambda e: e["si"],
    )
    for idx, ev in enumerate(fmls):
        ev_start, ev_end = window(ev)
        a = LEAD if idx == 0 else ev_start
        if idx + 1 < len(fmls):
            b = window(fmls[idx + 1])[0] - 0.15
        else:
            b = ev_end
        style = "FormulaC" if _has_cjk(ev["text"]) else "Formula"
        fs = _fit_formula_size(ev["text"], style)
        y = 500 if "\\N" not in ev["text"] else 545
        lines.append(
            f"Dialogue: 1,{_ts(a)},{_ts(b)},{style},,0,0,0,,"
            f"{{\\fad(260,60)\\an5\\pos(960,{y})\\fs{fs}\\fsp3}}{ev['text']}"
        )
    out = SUBS_DIR / f"chap_{ch['no']}.ass"
    out.write_text("\n".join(lines), encoding="utf-8-sig")
    return out


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        print(p.stderr[-3000:])
        sys.exit(f"ffmpeg 失败: {' '.join(cmd[:6])}…")


def encode_segment(png: Path, audio_src: str, ass: Path | None, dur: float, out: Path, fade_out_d: float = 0.7) -> None:
    vf = ["fade=t=in:st=0:d=0.5", f"fade=t=out:st={max(dur - fade_out_d - 0.05, 0):.3f}:d={fade_out_d}"]
    if ass:
        ass_arg = str(ass).replace("\\", "/").replace(":", r"\:")
        fonts_arg = str(FONT_DIR).replace("\\", "/").replace(":", r"\:")
        vf.append(f"ass=filename='{ass_arg}':fontsdir='{fonts_arg}'")
    cmd = [str(FFMPEG), "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", str(png)]
    if audio_src == "anull":
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    else:
        cmd += ["-i", audio_src]
    cmd += ["-vf", ",".join(vf)]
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
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    meta = {**META_DEFAULT, **script.get("meta", {})}
    out_mp4 = ROOT / meta["outfile"]
    for d in (BG_DIR, SUBS_DIR, SEG_DIR):
        d.mkdir(exist_ok=True)
    chapters = chapter_timeline(script)
    speech_total = sum(c["dur"] for c in chapters)
    total = TITLE_S + speech_total + END_S
    print(f"朗读 {speech_total:.1f}s = {speech_total/60:.2f} min；成片预计 {total:.1f}s = {total/60:.2f} min")
    if probe_only:
        return

    card_bg(meta, "title")
    card_bg(meta, "end")
    segs = []
    encode_segment(BG_DIR / "card_title.png", "anull", None, TITLE_S, SEG_DIR / "card_title.mp4", fade_out_d=1.0)
    segs.append(SEG_DIR / "card_title.mp4")
    for ch in chapters:
        wav = ROOT / "audio" / f"chap_{ch['no']}.wav"
        sf.write(str(wav), ch["audio"], SR, subtype="PCM_16")
        ass = write_ass(script, ch)
        chapter_bg(meta, ch["no"], ch["title"])
        out = SEG_DIR / f"chap_{ch['no']}.mp4"
        encode_segment(BG_DIR / f"chap_{ch['no']}.png", str(wav), ass, ch["dur"], out)
        segs.append(out)
        print(f"chap {ch['no']} done ({ch['dur']:.1f}s)")
    encode_segment(BG_DIR / "card_end.png", "anull", None, END_S, SEG_DIR / "card_end.mp4", fade_out_d=1.5)
    segs.append(SEG_DIR / "card_end.mp4")

    lst = SEG_DIR / "list.txt"
    lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
    _run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_mp4)])
    d = probe_duration(out_mp4)
    print(f"成片 {out_mp4.name}  时长 {d:.1f}s = {d/60:.2f} min  大小 {out_mp4.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    main(probe_only=sys.argv[1:] == ["probe"])
