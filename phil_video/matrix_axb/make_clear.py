"""矩阵基础·解矩阵方程 AX=B · 公式清晰版（天津风日语旁白 + 中文字幕）。

板书用 Matplotlib Computer Modern 排版。mathtext 没有矩阵环境，
矩阵由 render_matrix 手绘括号拼装，公式行是 token 列表：
  ("t", tex, color)               纯 mathtext
  ("M", rows, color, delim)       矩阵/行列式，delim: bracket|det
板书定义在 matrix_boards.py，句子下标 at 对齐 script.json。

用法：
  python make_clear.py preview   # 只出板书 PNG
  python make_clear.py           # 合成整片
"""
from __future__ import annotations

import io
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["mathtext.fontset"] = "cm"

import numpy as np
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.mathtext import MathTextParser
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
AUDIO = ROOT / "audio"
OUT = ROOT / "clear"
SLIDE = OUT / "slides"
PREV = OUT / "preview"

FFMPEG = Path(
    r"C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
)
FONT_DIR = Path(r"C:\Windows\Fonts")

SR = 32000
LEAD, GAP, TAIL = 0.5, 0.28, 1.05
TITLE_S, END_S, SHEET_S = 5.5, 6.5, 48.0
FPS = 24
W, H = 1920, 1080

CREAM = (246, 241, 232, 255)
GOLD = (227, 194, 126, 255)
CYAN = (150, 214, 232, 255)
DIM = (176, 184, 204, 255)
RED = (232, 120, 112, 255)
INK = (246, 241, 232)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def gradient() -> Image.Image:
    top = np.array([8, 10, 18], dtype=np.float32)
    bot = np.array([20, 26, 42], dtype=np.float32)
    t = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    arr = top[None, None, :] * (1 - t) + bot[None, None, :] * t
    arr = np.repeat(arr, W, axis=1)
    rng = np.random.default_rng(7)
    arr = arr + rng.normal(0.0, 1.2, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def shadow_text(draw, xy, s, fnt, fill, anchor=None):
    x, y = xy
    draw.text((x, y + 2), s, font=fnt, fill=(0, 0, 0, 150), anchor=anchor)
    draw.text((x, y), s, font=fnt, fill=fill, anchor=anchor)


# ---------------------------------------------------------------------------
# math
# ---------------------------------------------------------------------------

_PARSER = MathTextParser("path")
_MATH_CACHE: dict[tuple, Image.Image] = {}


def render_math(tex: str, fontsize: int, color: tuple[int, int, int, int]) -> Image.Image:
    key = (tex, fontsize, color)
    hit = _MATH_CACHE.get(key)
    if hit is not None:
        return hit
    prop = FontProperties(size=fontsize)
    expr = tex if tex.startswith("$") else f"${tex}$"
    width, height, depth, _, _ = _PARSER.parse(expr, dpi=72, prop=prop)
    pad = 4.0
    fw = width + 2 * pad
    fh = height + 2 * pad
    fig = Figure(figsize=(fw / 72.0, fh / 72.0))
    fig.patch.set_alpha(0)
    fig.text(
        pad / fw,
        (depth + pad) / fh,
        expr,
        fontproperties=prop,
        color=tuple(c / 255 for c in color[:3]),
    )
    buf = io.BytesIO()
    fig.savefig(buf, dpi=160, format="png", transparent=True)
    buf.seek(0)
    im = Image.open(buf).convert("RGBA")
    bb = im.split()[-1].getbbox()
    if bb:
        x0, y0, x1, y1 = bb
        x0 = max(0, x0 - 6)
        y0 = max(0, y0 - 6)
        x1 = min(im.width, x1 + 6)
        y1 = min(im.height, y1 + 6)
        im = im.crop((x0, y0, x1, y1))
    _MATH_CACHE[key] = im
    return im


def render_matrix(rows: list, size: int, color, delim: str = "bracket", bar_after: int | None = None) -> Image.Image:
    """把 rows 的元素逐个用 mathtext 渲染，再手绘方括号/竖线拼成矩阵。

    bar_after：在第 bar_after 列后面画一条内部分隔竖线（增广矩阵 (A|E) 用），从 1 数起。
    """
    color = color or CREAM
    n_r, n_c = len(rows), len(rows[0])
    cells = [[render_math(str(el), size, color) for el in row] for row in rows]
    cell_w = max(im.width for row in cells for im in row) + size * 0.55
    cell_h = max(im.height for row in cells for im in row)
    pitch_h = cell_h * 1.22  # 行距留呼吸感，避免上下两行贴在一起
    pad_x, pad_y = size * 0.42, size * 0.40
    arm = max(6.0, size * 0.32)
    lw = max(3, int(size * 0.055))
    fw = int(n_c * cell_w + 2 * pad_x + 2 * arm)
    fh = int((n_r - 1) * pitch_h + cell_h + 2 * pad_y)
    im = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col_c = tuple(color)[:3] + (255,)
    if delim == "bracket":
        for x, direction in ((arm / 2, 1), (fw - arm / 2, -1)):
            d.line([(x, 1), (x, fh - 1)], fill=col_c, width=lw)
            d.line([(x, 1), (x + direction * arm, 1)], fill=col_c, width=lw)
            d.line([(x, fh - 1), (x + direction * arm, fh - 1)], fill=col_c, width=lw)
    elif delim == "det":
        for x in (arm / 2, fw - arm / 2):
            d.line([(x, 1), (x, fh - 1)], fill=col_c, width=lw)
    else:
        raise ValueError(delim)
    if bar_after is not None and delim == "bracket":
        if not 1 <= bar_after <= n_c - 1:
            raise ValueError(f"bar_after {bar_after} 超出列数 {n_c}")
        bx = arm + pad_x + bar_after * cell_w
        d.line([(bx, 3), (bx, fh - 3)], fill=col_c, width=max(2, lw - 1))
    for i, row in enumerate(cells):
        for j, cell in enumerate(row):
            cx = arm + pad_x + (j + 0.5) * cell_w
            cy = pad_y + cell_h / 2 + i * pitch_h
            im.alpha_composite(cell, (int(cx - cell.width / 2), int(cy - cell.height / 2)))
    return im


def render_row(spec: list, size: int) -> Image.Image:
    """一行 = token 序列：("t",tex[,color]) 或 ("M",rows[,color[,delim]])。垂直居中拼装。"""
    color = CREAM
    parts: list[Image.Image] = []
    for tok in spec:
        kind = tok[0]
        if kind == "t":
            tex = tok[1]
            col = tok[2] if len(tok) > 2 and tok[2] is not None else color
            parts.append(render_math(tex, size, col))
        elif kind == "M":
            rows = tok[1]
            col = tok[2] if len(tok) > 2 and tok[2] is not None else color
            delim = tok[3] if len(tok) > 3 else "bracket"
            bar_after = tok[4] if len(tok) > 4 else None
            parts.append(render_matrix(rows, size, col, delim, bar_after))
        else:
            raise ValueError(f"bad token {tok!r}")
    gap = size * 0.30
    h = max(im.height for im in parts)
    w = int(sum(im.width for im in parts) + gap * (len(parts) - 1))
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x = 0.0
    for im in parts:
        out.alpha_composite(im, (int(x), int((h - im.height) / 2)))
        x += im.width + gap
    return out


def render_any(entry, size: int) -> Image.Image:
    """板书公式行：token 列表 → render_row；(tex, color) 元组 → render_math。"""
    if isinstance(entry, (list, tuple)) and entry and isinstance(entry[0], (list, tuple)) and isinstance(entry[0][0], str) and entry[0][0] in ("t", "M"):
        return render_row(entry, size)
    if isinstance(entry, tuple) and len(entry) == 2 and isinstance(entry[0], str):
        return render_math(entry[0], size, entry[1])
    raise ValueError(f"bad math entry {entry!r}")


def fit_lines(lines, max_w: int, max_h: int, gap: int,
              max_size: int = 72, min_size: int = 28) -> list[Image.Image]:
    size = max_size
    best: list[Image.Image] = []
    while size >= min_size:
        imgs = [render_any(e, size) for e in lines]
        w = max(im.width for im in imgs)
        h = sum(im.height for im in imgs) + gap * (len(imgs) - 1)
        best = imgs
        if w <= max_w and h <= max_h:
            return imgs
        size -= 2
    return best


# build 板书的内容区（compose_board 同一套数字，抽出来共用）
INNER_L, INNER_R, INNER_T, INNER_B = 100, 1816, 310, 860


def fit_fixed_size(lines, max_w: int, max_h: int, gap: int = 18,
                   max_size: int = 68, min_size: int = 22) -> int:
    """build 板用：找出能装下 lines 的字号并原样返回，各阶段共用同一字号，行不跳动。"""
    size = max_size
    while size > min_size:
        imgs = [render_any(e, size) for e in lines]
        w = max(im.width for im in imgs)
        h = sum(im.height for im in imgs) + gap * (len(imgs) - 1)
        if w <= max_w and h <= max_h:
            return size
        size -= 2
    return min_size


# ---------------------------------------------------------------------------
# diagrams (math y-up, drawn 2x then downscaled; labels at final size)
# ---------------------------------------------------------------------------

def _arrow(draw: ImageDraw.ImageDraw, tip, direction, size: float, fill) -> None:
    dx, dy = direction
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    x, y = tip
    p2 = (x - ux * size + px * size * 0.48, y - uy * size + py * size * 0.48)
    p3 = (x - ux * size - px * size * 0.48, y - uy * size - py * size * 0.48)
    draw.polygon([(x, y), p2, p3], fill=fill)


class Mapper:
    """数学坐标，y 向上，x、y 用同一比例，避免椭圆被拉成圆。"""

    def __init__(self, w, h, x0, x1, y0, y1):
        self.w, self.h = w, h
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        margin = w * 0.045
        bottom = h * 0.12
        avail_w = w - 2 * margin
        avail_h = h - margin - bottom
        self.s = min(avail_w / (x1 - x0), avail_h / (y1 - y0))
        used_w = (x1 - x0) * self.s
        used_h = (y1 - y0) * self.s
        self.ox = (w - used_w) / 2
        self.oy = margin + (avail_h - used_h) / 2

    def pt(self, x, y) -> tuple[float, float]:
        return (
            self.ox + (x - self.x0) * self.s,
            self.oy + (self.y1 - y) * self.s,
        )

    def vec(self, vx, vy, length: float) -> tuple[float, float]:
        x0, y0 = self.pt(0, 0)
        x1, y1 = self.pt(vx, vy)
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        return dx / L * length, dy / L * length


def _poly(cx, cy, rx, ry, t0, t1, n, mp: Mapper):
    pts = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        pts.append(mp.pt(cx + rx * math.cos(t), cy + ry * math.sin(t)))
    return pts


def _stroke(draw, pts, fill, width):
    draw.line(pts, fill=fill, width=width, joint="curve")


def _dash(draw, a, b, fill, width, dash=16, gap=12):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy) or 1.0
    ux, uy = dx / L, dy / L
    d = 0.0
    while d < L:
        d2 = min(L, d + dash)
        draw.line([(ax + ux * d, ay + uy * d), (ax + ux * d2, ay + uy * d2)], fill=fill, width=width)
        d += dash + gap


def render_diagram(kind: str) -> Image.Image:
    ss = 2
    fw, fh = 560, 640
    canvas = Image.new("RGBA", (fw * ss, fh * ss), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # shared style at 2x
    axis_c = (150, 162, 190, 150)
    stroke = (150, 214, 232, 255)
    stroke_w = 7
    fill_c = (120, 186, 214, 48)
    gold_c = (227, 194, 126, 255)

    def axes(mp: Mapper):
        o = mp.pt(0, 0)
        # x axis
        _stroke(draw, [mp.pt(mp.x0 + 0.08, 0), mp.pt(mp.x1 - 0.06, 0)], axis_c, 3)
        _arrow(draw, mp.pt(mp.x1 - 0.06, 0), mp.vec(1, 0, 28), 22, axis_c)
        # y axis
        _stroke(draw, [mp.pt(0, mp.y0 + 0.06), mp.pt(0, mp.y1 - 0.08)], axis_c, 3)
        _arrow(draw, mp.pt(0, mp.y1 - 0.08), mp.vec(0, 1, 28), 22, axis_c)
        return o

    def shoot(mp, x, y, dx, dy, length, fill, head=26, w=6):
        """从数学坐标 (x, y) 沿 (dx, dy) 方向画一支箭，长度按像素。"""
        sx, sy = mp.pt(x, y)
        vx, vy = mp.vec(dx, dy, length)
        tx, ty = sx + vx, sy + vy
        _stroke(draw, [(sx, sy), (tx, ty)], fill, w)
        _arrow(draw, (tx, ty), (vx, vy), head, fill)

    def ell(mp, cx, cy, rx, ry):
        x0, ytop = mp.pt(cx - rx, cy + ry)
        x1, ybot = mp.pt(cx + rx, cy - ry)
        return (x0, ytop, x1, ybot)

    if kind in ("radial", "point_field"):
        mp = Mapper(fw * ss, fh * ss, -1.6, 1.6, -1.35, 1.35)
        axes(mp)
        if kind == "radial":
            for ri, r in enumerate((0.45, 0.85, 1.25)):
                for i in range(10):
                    ang = 2 * math.pi * i / 10 + 0.31 * ri
                    fx, fy = r * math.cos(ang), r * math.sin(ang)
                    shoot(mp, fx, fy, fx, fy, 50 * r, gold_c, 22, 5)
            o = mp.pt(0, 0)
            draw.ellipse((o[0] - 7, o[1] - 7, o[0] + 7, o[1] + 7), fill=CREAM)
        else:
            for ri, r in enumerate((0.45, 0.8, 1.2)):
                for i in range(8):
                    ang = 2 * math.pi * i / 8 + 0.39 * (ri + 1)
                    fx, fy = r * math.cos(ang), r * math.sin(ang)
                    shoot(mp, fx, fy, fx, fy, max(22.0, 26.0 / r ** 2), gold_c, 20, 5)
            o = mp.pt(0, 0)
            draw.ellipse((o[0] - 11, o[1] - 11, o[0] + 11, o[1] + 11), fill=RED)
    elif kind in ("sphere", "sphere_in"):
        mp = Mapper(fw * ss, fh * ss, -1.75, 1.75, -1.5, 1.5)
        axes(mp)
        R = 1.15
        circ = _poly(0, 0, R, R, 0, 2 * math.pi, 140, mp)
        shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shade).polygon(circ, fill=fill_c)
        canvas.alpha_composite(shade)
        draw = ImageDraw.Draw(canvas)
        _stroke(draw, circ, stroke, stroke_w)
        if kind == "sphere":
            for i in range(8):
                ang = 2 * math.pi * i / 8
                c, s = math.cos(ang), math.sin(ang)
                shoot(mp, R * c, R * s, c, s, 52, gold_c, 26, 6)
            _stroke(draw, [mp.pt(0, 0), mp.pt(R, 0)], (227, 194, 126, 180), 3)
        else:
            for i in range(8):
                ang = 2 * math.pi * i / 8 + math.pi / 8
                c, s = math.cos(ang), math.sin(ang)
                shoot(mp, (R + 0.15) * c, (R + 0.15) * s, -c, -s, 48, RED, 24, 6)
    elif kind == "outward":
        mp = Mapper(fw * ss, fh * ss, -1.7, 1.7, -1.45, 1.45)
        axes(mp)
        a, b, cx0, cy0 = 1.18, 0.88, 0.06, 0.08
        blob = _poly(cx0, cy0, a, b, 0, 2 * math.pi, 120, mp)
        shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shade).polygon(blob, fill=fill_c)
        canvas.alpha_composite(shade)
        draw = ImageDraw.Draw(canvas)
        _stroke(draw, blob, stroke, stroke_w)
        for i in range(8):
            ang = 2 * math.pi * i / 8 + 0.19
            c, s = math.cos(ang), math.sin(ang)
            px, py = cx0 + a * c, cy0 + b * s
            shoot(mp, px, py, b * c, a * s, 46, gold_c, 24, 6)
    elif kind in ("cone_open", "cone_closed"):
        mp = Mapper(fw * ss, fh * ss, -1.6, 1.6, -0.3, 1.78)
        axes(mp)
        if kind == "cone_closed":
            tri = [mp.pt(0, 0), mp.pt(-1, 1), mp.pt(1, 1)]
            shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            sd = ImageDraw.Draw(shade)
            sd.polygon(tri, fill=fill_c)
            sd.ellipse(ell(mp, 0, 1, 1, 0.15), fill=(227, 194, 126, 60))
            canvas.alpha_composite(shade)
            draw = ImageDraw.Draw(canvas)
        _stroke(draw, [mp.pt(0, 0), mp.pt(-1, 1)], stroke, stroke_w)
        _stroke(draw, [mp.pt(0, 0), mp.pt(1, 1)], stroke, stroke_w)
        if kind == "cone_open":
            draw.ellipse(ell(mp, 0, 1, 1, 0.15), outline=stroke, width=4)
            # 场：沿母线向外
            for t in (0.45, 0.82):
                shoot(mp, t, t, 1, 1, 44, gold_c, 24, 6)
                shoot(mp, -t, t, -1, 1, 44, gold_c, 24, 6)
            # 法线：朝斜下
            shoot(mp, 0.66, 0.66, 1, -1, 40, CREAM, 22, 5)
            shoot(mp, -0.66, 0.66, -1, -1, 40, CREAM, 22, 5)
        else:
            draw.ellipse(ell(mp, 0, 1, 1, 0.15), outline=gold_c, width=5)
            shoot(mp, 0, 1.06, 0, 1, 36, gold_c, 24, 6)
            shoot(mp, 0.62, 0.62, 1, -1, 36, stroke, 22, 5)
            shoot(mp, -0.62, 0.62, -1, -1, 36, stroke, 22, 5)
    elif kind == "shell":
        mp = Mapper(fw * ss, fh * ss, -1.65, 1.65, -1.55, 1.55)
        axes(mp)
        R, r = 1.15, 0.42
        outer = _poly(0, 0, R, R, 0, 2 * math.pi, 140, mp)
        inner = _poly(0, 0, r, r, 0, 2 * math.pi, 80, mp)
        shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shade).polygon(outer, fill=fill_c)
        canvas.alpha_composite(shade)
        hole = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(hole).polygon(inner, fill=(16, 22, 38, 255))
        canvas.alpha_composite(hole)
        draw = ImageDraw.Draw(canvas)
        _stroke(draw, inner, gold_c, stroke_w)
        _stroke(draw, outer, stroke, stroke_w)
        for i in range(4):
            ang = 2 * math.pi * i / 4 + math.pi / 4
            c, s = math.cos(ang), math.sin(ang)
            shoot(mp, R * c, R * s, c, s, 38, gold_c, 24, 6)
            shoot(mp, r * c, r * s, -c, -s, 24, gold_c, 18, 5)
        o = mp.pt(0, 0)
        draw.ellipse((o[0] - 11, o[1] - 11, o[0] + 11, o[1] + 11), fill=RED)
    elif kind == "hemi":
        mp = Mapper(fw * ss, fh * ss, -1.7, 1.7, -0.55, 1.55)
        axes(mp)
        R = 1.05
        arc = _poly(0, 0, R, R, 0, math.pi, 100, mp)
        shade = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shade).polygon(arc + [mp.pt(-R, 0)], fill=fill_c)
        canvas.alpha_composite(shade)
        draw = ImageDraw.Draw(canvas)
        _stroke(draw, arc, stroke, stroke_w)
        _dash(draw, mp.pt(-R, 0), mp.pt(R, 0), gold_c, 5, dash=18, gap=12)
        for ang in (0.95, 2.19):
            c, s = math.cos(ang), math.sin(ang)
            shoot(mp, R * c, R * s, c, s, 40, gold_c, 24, 6)
        shoot(mp, 0.42, -0.02, 0, -1, 34, gold_c, 22, 5)
        for pt in (mp.pt(-R, 0), mp.pt(R, 0)):
            draw.ellipse((pt[0] - 8, pt[1] - 8, pt[0] + 8, pt[1] + 8), fill=gold_c)
    else:
        raise ValueError(kind)

    small = canvas.resize((fw, fh), Image.Resampling.LANCZOS)
    label_diagram(small, kind, Mapper(fw, fh, mp.x0, mp.x1, mp.y0, mp.y1))
    return small


def label_diagram(im: Image.Image, kind: str, mp: Mapper) -> None:
    d = ImageDraw.Draw(im)
    f_cn = font("msyh.ttc", 26)
    f_sm = font("msyh.ttc", 22)
    f_it = font("timesi.ttf", 32)
    f_it_s = font("timesi.ttf", 26)

    def put(x, y, s, fnt, fill, anchor="mm"):
        shadow_text(d, mp.pt(x, y), s, fnt, fill, anchor=anchor)

    def footer(s, fill=GOLD):
        shadow_text(d, (im.width / 2, im.height - 24), s, f_sm, fill, anchor="mm")

    if kind == "radial":
        put(0.06, -0.10, "O", f_it_s, GOLD, anchor="lt")
        footer("源场 (x, y, z)：越远越长")
    elif kind == "point_field":
        footer("点源：近强远弱（1/r²）")
    elif kind == "sphere":
        put(0.62, -0.16, "a", f_it, GOLD)
        put(0.80, 0.86, "Σ", f_it, CYAN)
        footer("球面外侧 · 场沿法线")
    elif kind == "sphere_in":
        put(0.80, 0.86, "Σ", f_it, CYAN)
        footer("内侧 · 法线全部掉头", RED)
    elif kind == "outward":
        put(0.06, 0.08, "Ω", f_it, CREAM)
        footer("法线指向区域外 = 外侧")
    elif kind == "cone_open":
        put(-0.60, 0.82, "母线", f_sm, GOLD)
        put(1.06, 0.40, "法线", f_sm, CREAM)
        put(1.14, 1.04, "z=1", f_sm, DIM)
        footer("场沿母线 · 与法线垂直")
    elif kind == "cone_closed":
        put(0.74, 1.20, "D", f_it, GOLD)
        put(-0.94, 0.64, "Σ", f_it, CYAN)
        footer("补盖 z=1 上侧 · 围成外侧闭曲面")
    elif kind == "shell":
        put(0, 0.26, "奇点", f_sm, RED)
        put(1.02, 0.98, "外 朝外", f_sm, CYAN)
        put(0.60, 0.30, "内 朝里", f_sm, GOLD)
        footer("挖掉小球 · 球壳上用高斯")
    elif kind == "hemi":
        put(-0.80, 0.68, "Σ", f_it, CYAN)
        put(0.56, -0.12, "D", f_it, GOLD)
        footer("上半球上侧 + 底面下侧")


# ---------------------------------------------------------------------------
# slides
# ---------------------------------------------------------------------------

def _m(tex: str, color=CREAM) -> tuple[str, tuple]:
    return tex, color


from matrix_boards import (
    A_M,
    AINV_M,
    B_M,
    BA_M,
    X_M,
    M as _MK,
    T as T2,
    build as _build_geo,
)

BOARDS = _build_geo(_m, CREAM, GOLD)


def _check_boards(script: dict) -> None:
    for ch in script["chapters"]:
        no = ch["no"]
        n = len(ch["sentences"])
        ats = [b["at"] for b in BOARDS[no]]
        if ats != sorted(set(ats)):
            raise SystemExit(f"章 {no} 板书顺序重复或乱了: {ats}")
        if ats[-1] >= n:
            raise SystemExit(f"章 {no} 板书下标 {ats[-1]} 超出句子 {n}")
        for b in BOARDS[no]:
            build = b.get("build") or []
            bats = [e["at"] for e in build]
            if bats != sorted(set(bats)):
                raise SystemExit(f"章 {no} 板「{b['step']}」build 阶段顺序重复或乱了: {bats}")
            if bats and (bats[0] < b["at"] or bats[-1] >= n):
                raise SystemExit(f"章 {no} 板「{b['step']}」build 下标 {bats} 越界（板 at={b['at']}，句子 {n}）")


def board_stages(board: dict) -> list[dict]:
    """build 板 → 每个阶段一份等效板书（math = 静态行 + build 前缀累积）；无 build 原样返回。"""
    build = board.get("build") or []
    if not build:
        return [board]
    stages = []
    for k in range(len(build)):
        eff = {key: val for key, val in board.items() if key != "build"}
        lines = list(board.get("math") or [])
        for entry in build[: k + 1]:
            lines.extend(entry.get("math") or [])
        eff["math"] = lines
        stages.append(eff)
    return stages


def bottom_bar(img: Image.Image) -> None:
    bar = Image.new("RGBA", (W, 170), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    for i in range(170):
        a = int(175 * (i / 170) ** 1.15)
        bd.line([(0, i), (W, i)], fill=(5, 7, 12, a))
    img.alpha_composite(bar, (0, H - 170))


def panel(img: Image.Image, box) -> None:
    x0, y0, x1, y1 = box
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.rounded_rectangle((x0 + 6, y0 + 8, x1 + 6, y1 + 8), radius=28, fill=(0, 0, 0, 70))
    d.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=(14, 18, 32, 235))
    d.rounded_rectangle((x0, y0, x1, y1), radius=28, outline=(201, 169, 97, 210), width=2)
    d.rectangle((x0 + 36, y0 + 18, x0 + 168, y0 + 22), fill=(201, 169, 97, 230))
    img.alpha_composite(overlay)


def paste_center(base: Image.Image, im: Image.Image, cx: int, cy: int) -> None:
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def stack_math(lines, max_w, max_h, max_size=74, fixed_size: int | None = None) -> Image.Image:
    gap = 18
    if fixed_size is not None:
        imgs = [render_any(e, fixed_size) for e in lines]
    else:
        imgs = fit_lines(lines, max_w, max_h, gap, max_size=max_size)
    w = max(im.width for im in imgs)
    h = sum(im.height for im in imgs) + gap * (len(imgs) - 1)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = 0
    for im in imgs:
        out.alpha_composite(im, ((w - im.width) // 2, y))
        y += im.height + gap
    return out


def draw_bullets(items: list[tuple[str, str, str]], width: int) -> Image.Image:
    f_no = font("msyhbd.ttc", 36)
    f_t = font("msyhbd.ttc", 40)
    f_d = font("msyh.ttc", 28)
    row_h = 108
    h = row_h * len(items)
    im = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, (no, title, desc) in enumerate(items):
        y = i * row_h
        d.rounded_rectangle((0, y + 10, width - 8, y + row_h - 10), radius=16, fill=(255, 255, 255, 12))
        d.ellipse((22, y + 30, 78, y + 86), outline=GOLD, width=2)
        shadow_text(d, (50, y + 58), no, f_no, GOLD, anchor="mm")
        shadow_text(d, (100, y + 36), title, f_t, CREAM, anchor="lt")
        shadow_text(d, (100, y + 82), desc, f_d, DIM, anchor="lt")
    return im


def draw_rows(rows: list, max_w: int, max_h: int) -> Image.Image:
    """rows 元素：(label, spec_or_tex[, color])。spec 为 token 列表时颜色已内含。"""
    f_lab = font("msyhbd.ttc", 34)
    label_w = 220
    math_w = max_w - label_w - 24
    gap = 22
    blocks = []
    size = 64
    while size >= 30:
        blocks = []
        ok = True
        total_h = 0
        for row in rows:
            lab, spec = row[0], row[1]
            col = row[2] if len(row) > 2 else CREAM
            im = render_math(spec, size, col) if isinstance(spec, str) else render_row(spec, size)
            if im.width > math_w:
                ok = False
                break
            blocks.append((lab, im, col))
            total_h += max(im.height, 72)
        total_h += gap * (len(rows) - 1)
        if ok and total_h <= max_h:
            break
        size -= 2
    h = sum(max(im.height, 78) for _, im, _ in blocks) + gap * (len(blocks) - 1)
    out = Image.new("RGBA", (max_w, max(h, 10)), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    y = 0
    for lab, im, col in blocks:
        rh = max(im.height, 78)
        d.rounded_rectangle((0, y + 6, max_w - 4, y + rh - 6), radius=14, fill=(255, 255, 255, 12))
        shadow_text(d, (28, y + rh / 2), lab, f_lab, GOLD, anchor="lm")
        out.alpha_composite(im, (label_w, y + (rh - im.height) // 2))
        y += rh + gap
    return out


def compose_board(chap_no: str, chap_title: str, board: dict,
                  fixed_math_size: int | None = None, top_align: bool = False) -> Image.Image:
    img = gradient()
    d = ImageDraw.Draw(img)
    f_kick = font("msyh.ttc", 26)
    f_title = font("msyhbd.ttc", 48)
    shadow_text(d, (88, 48), "考研数学一  ·  矩阵基础", f_kick, DIM, anchor="lt")
    shadow_text(d, (84, 92), f"第 {chap_no} 节    {chap_title}", f_title, CREAM, anchor="lt")

    box = (64, 168, 1856, 900)
    panel(img, box)
    d = ImageDraw.Draw(img)
    f_step = font("msyhbd.ttc", 28)
    f_cap = font("msyh.ttc", 32)
    f_note = font("msyh.ttc", 26)
    shadow_text(d, (108, 206), board["step"], f_step, GOLD, anchor="lt")
    # caption may be long; keep it on one line by using the full inner width
    shadow_text(d, (108, 252), board.get("caption", ""), f_cap, CREAM, anchor="lt")

    diagram = board.get("diagram")
    inner_left, inner_right = INNER_L, INNER_R
    inner_top, inner_bot = INNER_T, INNER_B
    if diagram:
        dimg = render_diagram(diagram)
        # fit diagram into the right column
        max_dh = inner_bot - inner_top
        scale = min(1.0, max_dh / dimg.height, 520 / dimg.width)
        if scale != 1.0:
            dimg = dimg.resize((int(dimg.width * scale), int(dimg.height * scale)), Image.Resampling.LANCZOS)
        dx = inner_right - dimg.width
        dy = inner_top + (max_dh - dimg.height) // 2
        img.alpha_composite(dimg, (dx, dy))
        inner_right = dx - 28

    max_w = inner_right - inner_left
    max_h = inner_bot - inner_top - (48 if board.get("note") else 0)

    # math_cols：build 双列板。两列各自 stack，顶对齐摆在左右两半，行随旁白逐步出现
    if board.get("math_cols") is not None:
        col_w = (max_w - 70) // 2
        col_imgs = [stack_math(col, col_w, max_h, max_size=68, fixed_size=fixed_math_size)
                    if col else None
                    for col in board["math_cols"]]
        shown = [im for im in col_imgs if im is not None]
        y = inner_top if top_align else inner_top + max(0, (max_h - sum(im.height for im in shown)) // 2)
        for k, im in enumerate(shown):
            x = inner_left + k * (col_w + 70) + (col_w - im.width) // 2
            img.alpha_composite(im, (max(inner_left, x), y))
        if board.get("note"):
            d = ImageDraw.Draw(img)
            shadow_text(d, ((inner_left + inner_right) // 2, 868), board["note"], f_note, GOLD, anchor="mm")
        bottom_bar(img)
        return img.convert("RGB")

    blocks: list[Image.Image] = []
    if board.get("math"):
        blocks.append(stack_math(board["math"], max_w, max_h if not board.get("bullets") and not board.get("rows") else max_h // 2, max_size=68, fixed_size=fixed_math_size))
    if board.get("rows"):
        blocks.append(draw_rows(board["rows"], max_w, max_h // (2 if blocks else 1)))
    if board.get("bullets"):
        blocks.append(draw_bullets(board["bullets"], min(max_w, 980 if diagram else 1400)))

    gap_b = 16
    total_h = sum(b.height for b in blocks) + gap_b * (len(blocks) - 1 if blocks else 0)
    # if overflow, scale the whole stack down
    avail = inner_bot - inner_top - (40 if board.get("note") else 0)
    if blocks and total_h > avail:
        s = avail / total_h
        blocks = [b.resize((max(1, int(b.width * s)), max(1, int(b.height * s))), Image.Resampling.LANCZOS) for b in blocks]
        total_h = sum(b.height for b in blocks) + gap_b * (len(blocks) - 1)

    if top_align:
        y = inner_top
    else:
        y = inner_top + max(0, (avail - total_h) // 2)
    cx = (inner_left + inner_right) // 2
    for b in blocks:
        img.alpha_composite(b, (cx - b.width // 2, y))
        y += b.height + gap_b

    if board.get("note"):
        d = ImageDraw.Draw(img)
        shadow_text(d, ((inner_left + inner_right) // 2, 868), board["note"], f_note, GOLD, anchor="mm")

    bottom_bar(img)
    return img.convert("RGB")


def card_title(meta: dict) -> Image.Image:
    img = gradient()
    d = ImageDraw.Draw(img)
    f1 = font("msyhbd.ttc", 84)
    f2 = font("msyh.ttc", 36)
    f3 = font("msyh.ttc", 26)
    shadow_text(d, (960, 250), meta["title"], f1, CREAM, anchor="mm")
    shadow_text(d, (960, 345), meta["subtitle"], f2, GOLD, anchor="mm")
    formula = stack_math(
        [
            [T2(r"AX=B")],
            [T2(r"X=A^{-1}B")],
        ],
        1600,
        420,
        max_size=54,
    )
    img.alpha_composite(formula, (960 - formula.width // 2, 420))
    shadow_text(d, (960, 960), meta["credit"], f3, DIM, anchor="mm")
    d.rectangle((860, 1000, 1060, 1004), fill=(201, 169, 97, 220))
    bottom_bar(img)
    return img.convert("RGB")


def card_end(meta: dict) -> Image.Image:
    img = gradient()
    d = ImageDraw.Draw(img)
    f1 = font("simkai.ttf", 46)
    f2 = font("msyh.ttc", 28)
    shadow_text(d, (960, 150), meta["endquote"], f1, GOLD, anchor="mm")
    rows = draw_rows(
        [
            ("主题  X=A逆B", [_MK(X_M, GOLD)]),
            ("右乘陷阱  BA逆", [_MK(BA_M, GOLD)]),
            ("XA=B 型", [T2(r"X=BA^{-1}", GOLD)]),
        ],
        1280,
        620,
    )
    img.alpha_composite(rows, (960 - rows.width // 2, 250))
    shadow_text(d, (960, 960), "下期  ·  矩阵的秩与线性方程组", f2, DIM, anchor="mm")
    bottom_bar(img)
    return img.convert("RGB")


def card_problems() -> Image.Image:
    """片尾一页：只列题面，方便暂停后手做。"""
    img = gradient()
    d = ImageDraw.Draw(img)
    shadow_text(d, (96, 48), "本课题目", font("msyhbd.ttc", 52), CREAM, anchor="lt")
    shadow_text(d, (96, 112), "暂停在这一页，自己做一遍。这里不写答案。", font("msyh.ttc", 28), GOLD, anchor="lt")
    items = [
        ("主题", [T2(r"AX=B,"), _MK(A_M), T2(","), _MK(B_M)], "求 X：先判可逆，再左乘 A逆"),
        ("变式一", [T2(r"BA^{-1}")], "同一组 A、B，右乘得多少？和 X 相等吗？"),
        ("变式二", [T2(r"XA=B")], "同一组 A、B，改为 XA=B，求 X（右乘）"),
        ("课后一", [T2(r"AX=B,"), _MK([["1", "2"], ["2", "5"]]), T2(","), _MK(B_M)], "新 A，B 同主题，求 X"),
        ("课后二", [T2(r"XA=B,"), _MK(A_M), T2(","), _MK([["2", "0"], ["0", "3"]])], "对角阵 B，A 同主题，求 X"),
    ]
    top, bot = 162, 1052
    row_h = (bot - top) // len(items)
    f_lab = font("msyhbd.ttc", 30)
    f_cond = font("msyh.ttc", 26)
    max_w, max_h = 1540, row_h - 46
    for i, (lab, tex, cond_zh) in enumerate(items):
        y0 = top + i * row_h
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.rounded_rectangle((56, y0 + 4, 1864, y0 + row_h - 6), radius=16, fill=(255, 255, 255, 16))
        img.alpha_composite(overlay)
        d = ImageDraw.Draw(img)
        shadow_text(d, (88, y0 + 28), lab, f_lab, GOLD, anchor="lt")
        formula = render_any(tex, 32) if not isinstance(tex, str) else render_math(tex, 32, CREAM)
        scale = min(1.0, max_w / formula.width, max_h / formula.height)
        if scale < 1.0:
            formula = formula.resize(
                (max(1, int(formula.width * scale)), max(1, int(formula.height * scale))),
                Image.Resampling.LANCZOS,
            )
        img.alpha_composite(formula, (250, y0 + 8))
        shadow_text(d, (250, y0 + row_h - 16), cond_zh, f_cond, DIM, anchor="ls")
    return img.convert("RGB")


# ---------------------------------------------------------------------------
# timeline / ass / encode
# ---------------------------------------------------------------------------

def wav_frames(path: Path) -> tuple[bytes, int]:
    with wave.open(str(path), "rb") as w:
        if w.getframerate() != SR or w.getnchannels() != 1 or w.getsampwidth() != 2:
            raise SystemExit(f"unexpected wav {path.name}: {w.getframerate()} {w.getnchannels()} {w.getsampwidth()}")
        return w.readframes(w.getnframes()), w.getnframes()


def build_chapter_audio(no: str, nsent: int) -> tuple[Path, list[dict], float]:
    lead_n = int(round(LEAD * SR))
    gap_n = int(round(GAP * SR))
    tail_n = int(round(TAIL * SR))
    silence = b"\x00\x00"
    chunks = [silence * lead_n]
    items = []
    cursor = lead_n
    for si in range(nsent):
        pcm, n = wav_frames(AUDIO / f"{no}_{si:02d}.wav")
        chunks.append(pcm)
        items.append({"si": si, "start": cursor / SR, "end": (cursor + n) / SR})
        cursor += n
        if si < nsent - 1:
            chunks.append(silence * gap_n)
            cursor += gap_n
    chunks.append(silence * tail_n)
    cursor += tail_n
    out = OUT / "audio" / f"chap_{no}.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(chunks))
    return out, items, cursor / SR


def ass_ts(sec: float) -> str:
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
Style: Sub,Microsoft YaHei,42,&H00FFFFFF,&H000000FF,&H00000000,&HA0000000,0,0,0,0,100,100,0,0,1,0,0,2,120,120,54,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def write_ass(no: str, items: list[dict], sentences: list) -> Path:
    lines = [ASS_HEADER]
    for it in items:
        raw = sentences[it["si"]]
        text = raw["zh"] if isinstance(raw, dict) else raw
        text = text.replace("\n", " ").replace("{", "(").replace("}", ")")
        lines.append(
            f"Dialogue: 0,{ass_ts(it['start'])},{ass_ts(it['end'] + 0.05)},Sub,,0,0,0,,{{\\fad(80,60)}}{text}"
        )
    path = OUT / "subs" / f"chap_{no}.ass"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8-sig")
    return path


def board_spans(boards: list[dict], items: list[dict], dur: float) -> list[tuple[dict, float]]:
    starts = []
    for i, b in enumerate(boards):
        if i == 0:
            starts.append(0.0)
        else:
            starts.append(items[b["at"]]["start"])
    spans = []
    for i, b in enumerate(boards):
        end = starts[i + 1] if i + 1 < len(boards) else dur
        spans.append((b, end - starts[i]))
    # absorb rounding into the last span
    spans[-1] = (spans[-1][0], spans[-1][1] + (dur - sum(s for _, s in spans)))
    return spans


def chapter_pieces(no: str, boards: list[dict], items: list[dict], dur: float) -> list[tuple[Path, float]]:
    """每章的 (静帧, 时长)。普通板一块一帧；build 板从 build[k].at 那句话起换到第 k 阶段帧，
    阶段之间不切板，同一张板书逐步多出几行。"""
    pieces = []
    for i, b in enumerate(boards):
        start = 0.0 if i == 0 else items[b["at"]]["start"]
        end = items[boards[i + 1]["at"]]["start"] if i + 1 < len(boards) else dur
        build = b.get("build") or []
        if not build:
            pieces.append((SLIDE / f"chap_{no}_{i:02d}.png", end - start))
            continue
        cuts = [start] + [items[e["at"]]["start"] for e in build[1:]] + [end]
        for k in range(len(build)):
            pieces.append((SLIDE / f"chap_{no}_{i:02d}_{k:02d}.png", max(0.08, cuts[k + 1] - cuts[k])))
    return pieces


def esc_filter(path: Path) -> str:
    return str(path).replace("\\", "/").replace(":", r"\:")


def run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.stderr.write(p.stderr[-4000:])
        raise SystemExit(f"ffmpeg failed: {cmd[0]}")


def encode_stills(pieces: list[tuple[Path, float]], wav: Path | None, ass: Path | None, dur: float, out: Path) -> None:
    cmd = [str(FFMPEG), "-y", "-loglevel", "error"]
    for png, d in pieces:
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{max(d, 0.08):.3f}", "-i", str(png)]
    if wav is None:
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    else:
        cmd += ["-i", str(wav)]
    n = len(pieces)
    ins = "".join(f"[{i}:v]" for i in range(n))
    chain = f"{ins}concat=n={n}:v=1:a=0,fps={FPS},format=yuv420p"
    if ass is not None:
        chain += f",ass=filename='{esc_filter(ass)}':fontsdir='{esc_filter(FONT_DIR)}'"
    chain += "[vout]"
    cmd += [
        "-filter_complex", chain,
        "-map", "[vout]", "-map", f"{n}:a",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "17",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
        "-t", f"{dur:.3f}", "-movflags", "+faststart", str(out),
    ]
    run(cmd)


def render_board_frames(no: str, chap_title: str, i: int, board: dict) -> None:
    """渲染一块板的全部帧：静态板一帧；build 板每个阶段一帧（前缀累积、字号全程固定、顶对齐）。"""
    stages = board_stages(board)
    if len(stages) == 1:
        im = compose_board(no, chap_title, board)
        for d in (SLIDE, PREV):
            im.save(d / f"chap_{no}_{i:02d}.png", quality=95)
        print(f"slide {no}_{i:02d} {board['step']}", flush=True)
        return
    cols = int(board.get("build_cols") or 1)
    gap = 18
    note_h = 48 if board.get("note") else 0
    max_h = INNER_B - INNER_T - note_h
    final_lines = stages[-1]["math"]
    if cols == 2:
        half = math.ceil(len(final_lines) / 2)
        col_w = (INNER_R - INNER_L - 70) // 2
        size = min(
            fit_fixed_size(final_lines[:half], col_w, max_h, gap),
            fit_fixed_size(final_lines[half:], col_w, max_h, gap),
        )
    else:
        size = fit_fixed_size(final_lines, INNER_R - INNER_L, max_h, gap)
    for k, st in enumerate(stages):
        sb = dict(st)
        if cols == 2:
            half = math.ceil(len(final_lines) / 2)
            sb.pop("math", None)
            sb["math_cols"] = [st["math"][:half], st["math"][half:]]
        im = compose_board(no, chap_title, sb, fixed_math_size=size, top_align=True)
        name = f"chap_{no}_{i:02d}_{k:02d}.png"
        for d in (SLIDE, PREV):
            im.save(d / name, quality=95)
        print(f"slide {name[:-4]} {board['step']} #{k + 1}/{len(stages)} size={size}", flush=True)


def render_all(script: dict) -> None:
    SLIDE.mkdir(parents=True, exist_ok=True)
    PREV.mkdir(parents=True, exist_ok=True)
    meta = script["meta"]
    title = card_title(meta)
    title.save(SLIDE / "card_title.png")
    title.save(PREV / "card_title.png")
    end = card_end(meta)
    end.save(SLIDE / "card_end.png")
    end.save(PREV / "card_end.png")
    sheet = card_problems()
    sheet.save(SLIDE / "card_problems.png")
    sheet.save(PREV / "card_problems.png")
    for ch in script["chapters"]:
        no = ch["no"]
        for i, board in enumerate(BOARDS[no]):
            render_board_frames(no, ch["title"], i, board)


def main(preview: bool) -> None:
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    _check_boards(script)
    meta = script["meta"]
    render_all(script)
    if preview:
        print(f"preview -> {PREV}")
        return

    seg = OUT / "seg"
    seg.mkdir(parents=True, exist_ok=True)
    segs = []
    encode_stills([(SLIDE / "card_title.png", TITLE_S)], None, None, TITLE_S, seg / "card_title.mp4")
    segs.append(seg / "card_title.mp4")
    print("title card encoded", flush=True)
    for ch in script["chapters"]:
        no = ch["no"]
        wav, items, dur = build_chapter_audio(no, len(ch["sentences"]))
        ass = write_ass(no, items, ch["sentences"])
        pieces = chapter_pieces(no, BOARDS[no], items, dur)
        out = seg / f"chap_{no}.mp4"
        encode_stills(pieces, wav, ass, dur, out)
        segs.append(out)
        print(f"chap {no} encoded {dur:.1f}s ({len(pieces)} frames)", flush=True)
    encode_stills([(SLIDE / "card_end.png", END_S)], None, None, END_S, seg / "card_end.mp4")
    segs.append(seg / "card_end.mp4")
    encode_stills([(SLIDE / "card_problems.png", SHEET_S)], None, None, SHEET_S, seg / "card_problems.mp4")
    segs.append(seg / "card_problems.mp4")

    lst = seg / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs), encoding="utf-8")
    outfile = ROOT / meta.get("outfile", "矩阵基础解矩阵方程AXB_公式清晰版.mp4")
    # faststart 把 moov 挪到文件头：concat -c copy 的成片不放这个，部分播放器会打不开
    run([str(FFMPEG), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(outfile)])
    print(f"wrote {outfile}  {outfile.stat().st_size/1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main(preview="preview" in sys.argv)
