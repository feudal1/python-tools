"""LRC(含翻译) -> 双语 ASS. 用法: make_subs.py <out.ass> --sid <网易云ID> [--shift 秒]"""
import argparse, re, sys
import requests

def fetch(sid):
    h = {"User-Agent": "Mozilla/5.0", "Referer": "https://music.163.com"}
    d = requests.get("https://music.163.com/api/song/lyric",
                     params={"id": sid, "lv": 1, "tv": 1}, headers=h, timeout=15).json()
    return d.get("lrc", {}).get("lyric", ""), d.get("tlyric", {}).get("lyric", "")

def parse(lrc):
    out = []
    for line in lrc.splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)", line)
        if m:
            t = int(m.group(1)) * 60 + float(m.group(2))
            txt = m.group(3).strip()
            if txt and not re.match(r"^(作词|作曲|编曲|by|作词 :|作曲 :)", txt, re.I):
                out.append((t, txt))
    return out

def ts(t):
    if t < 0: t = 0
    return "%d:%02d:%05.2f" % (t // 3600, t % 3600 // 60, t % 60)

HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: OG,Microsoft YaHei,50,&H00FFFFFF,&H000000FF,&H00101010,&H64000000,1,0,0,0,100,100,0,0,1,2.5,1,2,60,60,120,1
Style: CN,Microsoft YaHei,42,&H00CCE5FF,&H000000FF,&H00101010,&H64000000,0,0,0,0,100,100,0,0,1,2.5,1,2,60,60,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--sid", type=int, required=True)
    ap.add_argument("--shift", type=float, default=0.0)
    a = ap.parse_args()
    lrc, tly = fetch(a.sid)
    og, cn = parse(lrc), {t: x for t, x in parse(tly)}
    evts = []
    for i, (t, txt) in enumerate(og):
        t0, t1 = t + a.shift, (og[i + 1][0] if i + 1 < len(og) else t + 4) + a.shift
        evts.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},OG,,0,0,0,,{txt}")
        if t in cn:
            evts.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},CN,,0,0,0,,{cn[t]}")
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(HEAD + "\n".join(evts) + "\n")
    print(len(og), "lines ->", a.out)

main()
