# 数学精讲视频（给后续 AI）

日语旁白 + 中文字幕 + 印刷体板书。样板课是格林公式，目录 `E:\code\phil_video_build\green`。新课复制这个目录再改稿，不要从 `make_video.py` 重写。

成品样例：`green\格林公式三题精讲_公式清晰版.mp4`。不要覆盖用户原来的 GLM 成片。

## 两条管线怎么选

- **长课 / 要逐句字幕精确对齐** → 本文档主线（天津风日语 + make_clear 管线），样 板 green/gauss。
- **中文旁白短课（≈3 分钟，基础题快速讲解）** → 简易管线，样板 `phil_video/matrix_axb/`（2026-11-01 首课《矩阵基础·解矩阵方程 AX=B》）。见本文档末节「中文简易管线」。

## 动手顺序

1. 改 `script.json` 的 `chapters`（日语 `ja` 朗读，中文 `zh` 只做字幕）。
2. 改板书，使每张板的 `at` 对准句子下标。格林课的板书在 `geo_boards.py`。
3. 需要新图时，在 `make_clear.py` 的 `render_diagram` / `label_diagram` 加一种 `kind`。
4. 用 **Python 3.12** 跑 `tts_batch.py` 出 wav。
5. 用带 matplotlib 的 `python` 跑 `python make_clear.py preview`，打开 `clear\preview\` 里的 PNG 看公式有没有挤、图有没有变形。
6. 确认后再 `python make_clear.py` 出整片。

只改了某一张静帧（片尾题目页）时，只编码那一段，再用 concat `-c copy` 接上，不要重编各章。

PowerShell 会吃掉 `$` 和引号。不要写带公式的 `python -c`，把命令放进 `.py` 再跑。

## 该改哪个文件

| 文件 | 作用 |
|---|---|
| `script.json` 的 `meta`、`chapters` | 标题、口诀、分节旁白。`make_clear.py` 只读这两块 |
| `geo_boards.py` | 板书。`at` 是句子下标 |
| `make_clear.py` | 排版、示意图、时间轴、编码。片头公式、片尾答案、题目页目前写死在这里 |
| `tts_batch.py` | 天津风 GPT-SoVITS，逐句 wav |
| `audio\{章号}_{句号两位}.wav` | 例如 `01_00.wav` |
| `clear\preview\` | 先看这个，再编码 |

`script.json` 里的 `quotes`、`formulas`、`meta.outfile` 是旧管线残留，`make_clear.py` 不读。成片文件名写在 `make_clear.py` 末尾的 `outfile`。

不要改 `make_video.py`、`edit_formulas.py`、`merge_ja_math.py`、`restore_zh.py`、`stretch_atempo.py`。那是把公式塞进字幕的旧做法，公式看不清。

## 讲稿

`chapters` 每节：

```json
{
  "no": "01",
  "title": "题一：旋转场绕椭圆",
  "sentences": [
    {"ja": "今日は式の前に、図が何を言っているかを見ます。", "zh": "今天先看图在说什么，再动笔。"}
  ]
}
```

- `no` 是两位字符串，和 wav 文件名、`BOARDS` 的键一致。
- 一句日语大约 40 字以内。再长 GPT 会截尾。
- 公式不要念 LaTeX。用口语：マイナス、コサイン、二乗、2分の5π、3分の4。
- 中文字幕是口语，不写分式、偏导、积分号。公式只出现在板书上。
- 插句或删句会让后面的下标整体平移。板书 `at` 和已有 wav 都会错位，必须一起改。

## 板书

`geo_boards.build(m, CREAM, GOLD)` 返回 `{章号: [板, ...]}`。每张板：

```python
{
    "at": 6,                          # 从这句开始显示，直到下一张板
    "step": "参数化",                  # 左上角小标题，金色
    "caption": "不用格林，把椭圆写成 t 的函数",
    "math": [m(r"x=a\cos t,\quad y=b\sin t")],   # 居中公式，可多行
    "rows": [("旋度", r"1-(-1)=2", GOLD)],       # 左标签 + 公式
    "bullets": [("1", "标题", "说明")],          # 纯中文条目
    "diagram": "swirl",               # 可选，画在右侧
    "note": "先写每一项，再相加",       # 面板底部一行
}
```

`m(tex)` 默认奶油色，答案用 `m(tex, GOLD)`。

规则：

- 每章 `at` 严格递增、不重复，且小于该章句子数。`_check_boards` 会拦。
- 第一张板从该章 0 秒显示，不管它的 `at` 是不是 0。后面的板从 `items[at].start` 换上。
- 一张板停到下一张的 `at`。中间讲完的结论如果没单独设 `at`，观众看到的仍是上一张。重要结论要单独一张。
- 推导分步写：代换、符号抵消、合并、积分，各一张。不要一张板塞完整题。
- 公式用 matplotlib mathtext，不要把公式画成 Unicode 字幕。

## 公式能写什么

mathtext，`fontset=cm`。可用：`\dfrac` `\oint` `\iint` `\partial` `\sqrt` `\ell` `\varepsilon` `\mathrm` `\quad` `\left` `\right` `\sin` `\cos`。

不能用，写了直接报错：

- `\displaystyle`
- `\qquad`（改成 `\quad`）
- `\mathbf`（向量写成 `(-y,\ x)`）

分式用 `\dfrac`，积分号用 `\oint_L`，微分写成 `\mathrm{d}x`。英文单词不要放进 `\mathrm`，mathtext 会按数学斜体拆开；方向、条件用板书的中文 `caption` / `note`。

一页题目单上，每题只放一条公式，曲线和方向用中文写在公式下面。公式按行高缩放。两条公式叠在同一行会压到下一题。

## 图

已有 `kind`：`ellipse`、`swirl`、`semi_open`、`semi_closed`、`semi_rev`、`circle_sing`、`annulus`、`annulus_same`、`left_hand`、`parabola`。

新图沿用 `Mapper`：y 向上，x 和 y **同一个比例**。x、y 各拉各的，椭圆会画成圆。标签用数学坐标 `mp.pt`，不要写死像素。方向箭头和区域涂色要和旁白一致（逆时针、补线、挖洞、折返）。

## 语音

只在 **Python 3.12** 里跑 `tts_batch.py`。`gsv_tts` 装在这个解释器里。`E:\code\python-tools\.venv` 有 CUDA torch，但没有 `gsv_tts`，不要换过去。Python 3.12 的 torch 是 CPU 版，能跑，只是慢。

模型：

- GPT：`E:\code\python-tools\ptools\tts\amatsukaze_ckpt\amatsukaze-e60.ckpt`
- SoVITS：`...\amatsukaze_e30_s660.pth`
- 音色：`181-Intro.mp3`
- 风格提示：`181-Sec1.mp3`，文本 `いい風ね。`。提示必须短，长提示会吃掉生成预算，句尾被切掉。

用法：

```text
python tts_batch.py 1     # 只合成前 1 章，先听语速
python tts_batch.py       # 全量。wav 已在且 manifest 文本相同则跳过
```

wav 必须是 16-bit、32000 Hz、单声道。`tts_batch.py` 已做峰值归一和 `PCM_16`。`make_clear.py` 用标准库 `wave` 读，float wav 会直接退出。

改了某句 `ja` 却没重合成，成片会念旧稿。文本不一致时 `tts_batch.py` 会重写该句。

## 字幕和时间轴

字幕只烧中文 `zh`，ASS 底部，微软雅黑。花括号要换成括号，否则 ASS 把它们当特效。

句间参数（`make_clear.py`）：

- 章首空白 `LEAD = 0.5` 秒，句间 `GAP = 0.28`，章尾 `TAIL = 1.05`
- 片头 5.5 秒，答案卡 6.5 秒，题目页 48 秒
- 画面 1920×1080，24 fps，yuv420p，x264 crf 17 stillimage，音频 aac 44100 立体声

各段编码参数必须一致，最后才能 `-c copy` 拼接。静帧段用 `anullsrc` 垫成同样的立体声。

## 三张卡片

顺序：片头 → 各章 → 答案卡 → 题目页。

- 片头：课名、副标题、这条定理的印刷公式。
- 答案卡：口诀 + 各题结果，给看完课的人收束。
- 题目页：本课出现过的题和变式全部列上，**只写题面，不写答案**。停够长，让人暂停手做。每题一行积分，下面一行中文条件（曲线、起终点、方向）。

新课要改这三张，不要沿用格林公式的题面。

## 一节课要讲到什么程度

用户已经明确过的标准：

1. 先讲几何意义，再写公式。场在干什么、曲线怎么走、区域在左手还是右手。
2. 不用这条定理的直接算法也要算完，不能只说「也可以参数化」就跳过。
3. 板书把每一步代数写出来：代换、符号、合并、上下限、反号。
4. 方向反过来时，把负号作用到整个结果上，不要只改一句话。
5. 奇点、开口曲线、补线，要说明定理为什么不能直接用，以及补上之后减掉的是哪一段。
6. 片尾单独一页列出全部题面。

算式先手核再写进板书。方向反了的符号、补线积分的上下限，是最容易错的两处。

## 编码

整片：

```text
python make_clear.py preview
python make_clear.py
```

ffmpeg 在 Python 3.12 的 imageio_ffmpeg 里：

`C:\Users\Administrator\AppData\Local\Programs\Python\Python312\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe`

`ffmpeg -i` 即使打出了 Duration 也常返回退出码 1，这不是失败。看有没有 `Duration:`。

## 验收

- `clear\preview\` 里公式是印刷体，分式、积分号、偏导清楚，没有挤出面板。
- 椭圆看起来是扁的，箭头方向和旁白一致。
- 抽几句 wav，念的是新稿，没有句尾被切。
- 成片最后一帧是题目页，题面齐全、没有答案。
- 改完把成片路径和时长告诉用户，让用户自己看。不要替用户做「看起来没问题」的结论。

## 中文简易管线（2026-11-01 起，样板 `matrix_axb/`）

基础题短课（≈3 分钟）用 `phil_video/matrix_axb/make_video.py`：一条脚本自包含，`tts / render / mux` 三阶段命令行。edge-tts 中文旁白（zh-CN-YunxiNeural，rate +8%，需联网）+ matplotlib 板书 1920×1080 + imageio_ffmpeg 合成。产物在 `E:\code\phil_video_build\matrix_axb\`（frames/audio/out，脚本里 BUILD 写死）。改题：只动 `SCENES`（旁白+最短时长）和对应 `s*_draw` 函数，然后三阶段重跑。

踩坑（首课实测）：

- matplotlib mathtext **没有矩阵环境**，`\begin{bmatrix}`/`\vmatrix` 直接报错——矩阵/行列式用脚本里的 `draw_matrix()` 手绘括号（delim="bracket"/"det"）
- 中文别混进 mathtext 字符串（`$...$ 可逆` 这种会出现 dummy glyph）；中文用 `ctext()`（雅黑 FontProperties），公式单独 `mtext()`
- 雅黑缺字形：⚠ ⟹ ⁻¹ ⏸ 全会变方块/警告，符号一律走 mathtext（`\Rightarrow` `\times` `\neq`），中文文本里用 → ≠ 等雅黑有的字符
- concat 尾帧要在清单末尾重复一次（否则最后一帧时长丢失）；concat 总时长会比音频长出约一个尾帧时长，最终靠 `-shortest` 按音频截断，所以最后一个场景在音频时间轴上多垫 2 秒再截，结尾不突兀
- 中途改场景时长后记得重跑 mux（时间轴在 mux 阶段才算），只重 render 不会改时长

## 矩阵板书渲染（2026-11-01，matrix_axb 引入）

mathtext 没有矩阵环境，matrix_axb 的 `make_clear.py` 新增 `render_matrix`：

- 板书公式行改为 **token 列表**：`("t", tex, color)` 纯 mathtext；`("M", rows, color, delim)` 矩阵/行列式（delim: `bracket` 方括号 / `det` 竖线），由 `render_row` 水平拼装、垂直居中。`matrix_boards.py` 用 `T()` / `M()` 两个帮手构造 token
- `M()` 可加第 5 参 `bar_after=N`：在第 N 列（从 1 数起）后面画内部分隔竖线，画增广矩阵 `(A|E)` 用，如 `M([["2","1","1","0"],["1","1","0","1"]], bar_after=2)`
- `draw_rows` 的行、`card_problems` 的公式位同样接受 token 列表；纯 `(tex, color)` 元组写法仍兼容
- 行距 pitch=1.22×cell_h、pad_y=0.40×size——否则 "−2"（带负号高）和 "5"（矮）两行会贴死
- **PIL 中文文本（caption/note/bullets/卡片标签）里禁用 ⁻¹ 等雅黑缺字形字符**，会渲染成 "∋1" 之类乱码；一律写「A逆」，上标交给 mathtext（`A^{-1}`）。**`⇒` 也是缺字形（出 □）**，PIL 文本里用「就可逆」「即」等文字表达，箭头只放 mathtext
- 课后题数值（板书 docstring 有记录）：A=[[1,2],[2,5]] → X=A逆B=[[-1,2],[1,0]]；XA=B 且 B=diag(2,3) → X=BA逆=[[2,-2],[-3,6]]
- **成片必须 faststart**（2026-11-01 踩坑）：concat `-c copy` 出的 MP4 moov 在文件尾，Windows 自带播放器/照片会"打不开"；最终 concat 命令要带 `-movflags +faststart`（make_clear.py 已加）。修复存量文件用 `ffmpeg -i in -c copy -movflags +faststart out`，秒级不重编

## build 板书：整块计算一张板逐步累积（2026-11-01，matrix_axb 引入）

计算过程（行变换、逐元素乘法、验算）不要一句一板地切，用 **build 板**：整块计算在同一张板上，随旁白一句一行往下写，题目（第一个状态）从头留在板上。

```python
{
    "at": 0, "step": "Step 2", "caption": "...",
    "build_cols": 2,          # 可选，行数多时分左右两栏；缺省单列
    "build": [
        {"at": 0, "math": [[T(r"(A\mid E)="), M(AE0, bar_after=2)]]},   # 阶段1，从第0句起常驻
        {"at": 2, "math": [[T(r"r_1\leftrightarrow r_2:"), M(AE1, bar_after=2)]]},
        {"at": 3, "math": [[T(r"r_2-2r_1:"), M(AE2, bar_after=2)]]},
        ...
    ],
    "note": "...",
}
```

- 每个阶段帧 = 基础 math（如有）+ build 前缀累积；帧名 `chap_{章}_{板}_{阶段}.png`
- 时间轴：阶段 k 从 `build[k].at` 那句话的起点显示到下一阶段，中间不切板
- 字号按**最终阶段**选定后全程固定（`fit_fixed_size`），且各阶段**顶对齐**——先写的行不移动、不缩放，才有「往下写」的效果。普通板不受影响
- build 的 at 必须严格递增、≥ 板 at、< 该章句子数，`_check_boards` 会拦
- 行数超过 ~4 行就用 `build_cols: 2` 分两栏（左栏写满写右栏），否则字号掉到 22 以下
- 同一句里要加两行，就在一个 build 项的 `math` 里放两个行列表

## 概率课示意图与 TTS 补充（2026-11-03，uniform_ex2《均匀分布与平方期望》）

- 新示意图三种：`pdf_rect`（一般区间 [a,b] 矩形密度，常数 PDF_A/B/H 在 make_clear 顶部）、`pdf_unit`（U(0,1) 单位方形）、`mid_point`（数轴+中点标记）。期望/方差类课程直接复用
- **Mapper 数学坐标范围要贴着图形内容给**：范围给宽了，Mapper 居中缩放后图形缩成画布一角（pdf_rect 初版 x 给 −0.9..3.3，矩形只有一角大；收紧到 −0.35..2.95 才正常）。竖直内容少的图（数轴）单独用宽扁画布，`fw, fh = (640, 320) if kind == "mid_point" else (560, 640)`，label_diagram 的 Mapper 用同一对 fw/fh 即可对齐
- **数字体密集句会稳定抢读**：「答えは、a² 足す ab 足す b² 割る 3 です。」连续三次合成 9+ 字/s（阈值 8），重抽无效——**改稿拆句**（「a の二乗 足す ab、足す b の二乗」+「それを 3 で割った形です」）一次过。拆句后板书 `at` 与后续 wav 随下标平移，一起改
- ja 念公式避免直接写 f(x)/E[X²] 等符号：写「密度」「二乗の期待値」，G2P 更稳
