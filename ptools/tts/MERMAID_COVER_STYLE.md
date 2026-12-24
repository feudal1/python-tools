# 用 NoobAI-XL + ComfyUI 复刻高松灯《美人鱼》式电影感翻唱封面（附提示词、排版与踩坑）

> CSDN 发布地址：https://blog.csdn.net/njsgcs/article/details/173004505


> 起因：给一首 AI 翻唱重做封面时，我参考了本机保存的高松灯《美人鱼》翻唱封面（`H:\video\imggen\covers\with_text\mermaid_cover_1920x1080.png`）。那张图不是简单“AI 画一张再加个字”，而是一套很稳定的流程：**NoobAI-XL 两步出画 → 局部修整 → 满版 16:9 裁切 → 左下角白色细宋体排版**。  
> 环境：Windows + 本机 ComfyUI（`127.0.0.1:8199`，GPU 推理）+ Python + Pillow；模型为 `NoobAI-XL-v1.1.safetensors`。  
> 下面把这套流程完整拆开，换成自己的角色也能直接复用。文中的角色示例是《蔚蓝档案》伊落玛丽（橘发蓝眼、光环、古风男装书生），成图在最后。

---

## 一、先拆参考图：它为什么“像封面”

参考的是 1920×1080 的《美人鱼》翻唱封面，核心特征有 6 条：

1. **满版插画，没有左右分栏、没有色块、没有边框**：画面四边直接出血，人物和场景占满整张 16:9。
2. **构图给人留出负空间**：人物在中间偏右，左边和左下方是较暗的水下空间，给大标题留位置。
3. **色彩有主调也有暖点**：整体深蓝/青色，左上水面透光形成亮区，人物白裙和气泡做浅色点缀；暗部不是死黑，而是有层次的深海蓝。
4. **字体克制**：左下角超大白色细宋体标题，上方一行拉开字距的小号英文大写，标题下放一条细线，再下面是小号“翻唱”；右上角只有一个小小的 `COVER`。
5. **文字不靠“黑底白字”**：没有底框，靠画面本身的暗部 + 轻微局部压暗 + 很柔的阴影保证可读性，所以文字像长在画面里。
6. **留白与呼吸感**：标题、细线、副标题之间距离舒展，字距明显大于普通排版，标点少。

中文主标题“美人鱼”在 1920×1080 图中大约占 `x=131~817, y=673~885`；左下角从上到下依次是：英文小标 → 超大标题 → 细线 → 中文小字。这个“左下角四级排版”是最值得抄的部分。

---

## 二、反推参考图：ComfyUI PNG 里存着完整工作流

ComfyUI 保存的 PNG 会在 `prompt` 文本块里写进整张图的工作流。用 Pillow 一行就能把参数翻出来：

```python
from PIL import Image
import json

im = Image.open(r"H:\video\imggen\ilomari\cover_mermaid_00001_.png")
meta = json.loads(im.info["prompt"])
print(im.size)              # (1880, 1072)
print(len(meta), "nodes")   # 9 nodes

for k, v in meta.items():
    ct, inp = v["class_type"], v.get("inputs", {})
    if ct in ("CheckpointLoaderSimple", "KSampler", "LatentUpscaleBy",
              "CLIPTextEncode", "EmptyLatentImage"):
        print("---", k, ct)
        for kk, vv in inp.items():
            s = str(vv)
            print("  ", kk, ":", s[:1500])
```

关键结果（2026-12-10 本机参考图元数据）：

| 项目 | 参数 |
|---|---|
| 底模 | `NoobAI-XL-v1.1.safetensors` |
| 初始尺寸 | `1344×768`（16:9 附近，SDXL 原生档） |
| 第一步采样 | 28 步，CFG 5，`euler_ancestral` + `karras`，seed `20270103` |
| 放大 | `LatentUpscaleBy`，`nearest-exact`，`scale_by=1.4` |
| 第二步采样 | 20 步，CFG 5，`euler_ancestral` + `karras`，同 seed，`denoise=0.4` |
| 最终画幅 | 1880×1072，再裁成 1920×1080 并加字 |

**正向提示词（参考原图）：**

```text
masterpiece, best quality, very aesthetic, absurdres, newest, year 2025, scenery, 1girl, solo,
takamatsu tomori, bang dream!, mygo!!!!!, grey hair, short hair, pink eyes, expressionless,
mermaid, fish tail, floating underwater, deep blue water, light rays from surface, bubbles,
flowing hair, white dress, ethereal, cinematic lighting, detailed background,
(rella:0.8), (ciloranko:0.7), (yoneyama mai:0.6), (sincos:0.7)
```

**负向提示词：**

```text
worst quality, low quality, score_1, score_2, score_3, artist name, blurry, jpeg artifacts,
chromatic aberration, bad anatomy, bad hands, text, watermark, signature, multiple girls, 2girls
```

拆开看，结构非常清楚：

```text
质量词 + 场景词 + 角色特征/服装/动作 + 场景氛围/光效 + 画师风格标签
```

画师串 `(rella:0.8), (ciloranko:0.7), (yoneyama mai:0.6), (sincos:0.7)` 是这套图“电影感 + 细节光效”的关键之一。注意它是 **NoobAI / SDXL 的 Danbooru 标签体系**，不要拿 SD1.5 的写法套。另：参考图成图后还做过手部/胸口修整（本机能看到 `mermaid_orig_chestfix.png`、`mermaid_clean_1920x1080.png` 这样的中间版本），最后才加文字，所以人物身上不会出现“AI 顺手画歪的字”。

---

## 三、换成自己的角色：提示词改写与选图

给伊落玛丽做《那时雨》封面时，思路不是重写一套，而是**保留参考图的风格骨架，只换角色与场景**：

- 保留：质量词、画师串、电影感/逆光/雨夜氛围、单人构图；
- 换角色：`iochi mari, blue archive, orange hair, long hair, blue eyes, halo, golden halo...`；
- 换服装：`chinese clothes, hanfu, male hanfu, scholar robe, white inner robe, light blue outer robe...`；
- 换场景：`rain, heavy rain, stone bridge, ancient chinese town, willow tree, paper lantern, blue hour...`；
- 加动作：`holding fan, closed folding fan, hand up, looking at viewer`；
- 负向词增加防干扰项：`nun, habit, veil, skirt, dress, modern clothes`（不写的话，角色默认会带修女服/裙子）。

**最终用于《那时雨》的正向词：**

```text
masterpiece, best quality, very aesthetic, absurdres, newest, year 2025, cinematic, scenery,
1girl, solo, iochi mari, blue archive, orange hair, long hair, blue eyes, halo, golden halo,
hair bun, hair ornament, white ribbon, chinese clothes, hanfu, male hanfu, scholar robe,
white inner robe, light blue outer robe, wide sleeves, cross-collar, dark blue sash, braided belt, jade pendant,
holding fan, closed folding fan, hand up, looking at viewer, gentle expression, wistful,
standing, rain, heavy rain, rain streaks, wet, puddle, reflection, stone bridge, ancient chinese town,
willow tree, willow leaves, paper lantern, glowing lantern, warm light, eaves, tiled roof, dusk, blue hour,
dark blue sky, deep blue atmosphere, teal palette, cinematic lighting, light rays, volumetric lighting,
backlighting, rim light, lens flare, bloom, bokeh, detailed background, depth of field,
(rella:0.8), (ciloranko:0.7), (yoneyama mai:0.6), (sincos:0.7)
```

**负向词：**

```text
worst quality, low quality, score_1, score_2, score_3, artist name, blurry, jpeg artifacts,
chromatic aberration, bad anatomy, bad hands, text, watermark, signature, multiple girls, 2girls,
nun, habit, veil, skirt, dress, modern clothes
```

用同样的两步采样、seed `20261230`，一次性跑多个 seed 选图，最终选的是 `cover_art_noobai_a.png`：雨夜古街、暖灯笼逆光、橘发蓝眼、光环、折扇、古风长袍都在，人物偏右，左侧留出暗部给标题。中途也试过另一版“书生在桥边回望、人物更小、负空间更多”的提示词，但人物不够主导、男性感也弱，最后没采用——**封面主角还是要一眼看到脸和服装**。

> 经验：角色服饰冲突时，负向词比堆正向词更有效；`nun, habit, veil` 一定要压掉。  
> 经验：同一组 seed 下用两步流程，先跑 3~5 张再挑，比反复改提示词快。

---

## 四、ComfyUI API 两步采样（可直接复制的核心工作流）

不必手点 ComfyUI 界面，直接 POST 工作流到 `127.0.0.1:8199` 即可。核心节点结构：

```python
workflow = {
    "1": {"class_type": "CheckpointLoaderSimple",
          "inputs": {"ckpt_name": "NoobAI-XL-v1.1.safetensors"}},
    "2": {"class_type": "CLIPTextEncode", "inputs": {"text": POS, "clip": ["1", 1]}},
    "3": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["1", 1]}},
    "4": {"class_type": "EmptyLatentImage", "inputs": {"width": 1344, "height": 768, "batch_size": 1}},
    "5": {"class_type": "KSampler", "inputs": {
        "model": ["1", 0], "seed": 20261230, "steps": 28, "cfg": 5.0,
        "sampler_name": "euler_ancestral", "scheduler": "karras",
        "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0], "denoise": 1.0}},
    "12": {"class_type": "LatentUpscaleBy", "inputs": {
        "samples": ["5", 0], "upscale_method": "nearest-exact", "scale_by": 1.4}},
    "13": {"class_type": "KSampler", "inputs": {
        "model": ["1", 0], "seed": 20261230, "steps": 20, "cfg": 5.0,
        "sampler_name": "euler_ancestral", "scheduler": "karras",
        "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["12", 0], "denoise": 0.4}},
    "6": {"class_type": "VAEDecode", "inputs": {"samples": ["13", 0], "vae": ["1", 2]}},
    "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": "nashiyu_noobai", "images": ["6", 0]}},
}
```

调用流程：`POST /prompt` → 拿 `prompt_id` → 轮询 `GET /history/{prompt_id}` → 取输出图片信息 → `GET /view?filename=...&type=output` 下载。完整可运行脚本见本机 `E:\code\python-tools\ptools\tts\covers\nashiyu\gen_cover_noobai.py`。

两个容易忽略的细节：

- 第二步 KSampler 的 `denoise=0.4` 不要调到 0.6 以上，否则构图和脸会变；1.4 倍放大也足够从 1344×768 到 1880×1072；
- 两步用**同一个 seed**，第一步决定结构，第二步只是去噪补细节。

---

## 五、文字排版：用 PIL 后期，不要让 AI 画字

AI 直接生成中文字几乎必翻车，正确做法是：**生成无字底图 → Pillow 后期叠加文字**。参考图是这样，重画的《那时雨》封面也是这样。

### 1. 裁切与比例

- **方形封面 1024×1024**：从 1880×1072 底图里裁 `x=220..1292`、`y=0..1072` 的正方形（高 1072，宽 1072），再缩到 1024。这样人物保留在偏右位置，左侧暗街留给文字。
- **视频/横版底图 1920×1080**：用 `ImageOps.fit(art, (1920, 1080))` 居中裁切，保持满版无黑边。

### 2. 字体与字号

使用 Windows 自带的思源字体可变字重版本：

- 大标题：`C:\Windows\Fonts\NotoSerifSC-VF.ttf`，字重 500（细宋体感，但不会细到断笔）；
- 小字/英文：`C:\Windows\Fonts\NotoSansSC-VF.ttf`，字重 400~500；
- 兜底：`msyh.ttc` / `msyhbd.ttc`，防止别的机器没有 Noto 字体时直接报错。

Pillow 用可变字体要记得设字重：

```python
from PIL import ImageFont

def load_font(path, size, weight, fallback):
    try:
        f = ImageFont.truetype(path, size)
        f.set_variation_by_axes([weight])
        return f
    except Exception:
        return ImageFont.truetype(fallback, size)
```

### 3. 两套版面参数（实测可用）

**方形封面 1024×1024：**

| 元素 | 内容 | 左上角坐标 | 字号 | 字距 | 说明 |
|---|---|---|---|---|---|
| 角标 | `AI COVER` | (64, 52) | 21 | 7 | 放左上避开人物光环亮部 |
| 英文小标 | `THAT RAIN` | (66, 622) | 22 | 8 | 拉开字距 |
| 中文大标题 | `那时雨` | (62, 662) | 132 | 7 | Noto Serif SC，字重 500 |
| 细线 | — | (68, 832) 到 (318, 832) | 2px | — | 白色半透明 |
| 中文副标题 | `伊落玛丽 AI 翻唱` | (68, 850) | 25 | 3 | 无衬线 |
| 署名 | `原唱 徐良 · 副歌客串 歌住樱子` | (68, 890) | 18 | 1 | 小一号、透明度略低 |

**视频底图 1920×1080：**

| 元素 | 内容 | 坐标/对齐 | 字号 | 字距 |
|---|---|---|---|---|
| 左上署名 | 原唱/客串 | (130, 72) | 23 | 2 |
| 右上角标 | `AI COVER` | 右对齐到 x=1792，y=82 | 29 | 10 |
| 英文小标 | `THAT RAIN` | (130, 552) | 29 | 11 |
| 中文大标题 | `那时雨` | (122, 590) | 186 | 9 |
| 细线 | — | (130, 840) 到 (520, 840) | 3px | — |
| 副标题 | `伊落玛丽 AI 翻唱` | (130, 856) | 33 | 4 |

> 歌词字幕在底部时，要给字幕留出安全带：本机 ASS 歌词用 `MarginL=40, MarginR=990, MarginV=96`，所以标题和署名都放在 y≈840 以上，字幕只占最底部中间偏左，不会压到标题。

### 4. 可读性：柔影 + 局部压暗，不做黑框

白色文字直接叠在灯笼亮部会糊，解决办法不是加黑底，而是：

1. 给文字加两层阴影：大半径高斯模糊（8~12px、低透明度）+ 1~2px 紧贴阴影；
2. 底图左下做一块椭圆形局部压暗，右上只压很轻的一层顶边，强度 0.95~1.05；
3. 字距拉开，用半透明白（约 230~248），标题纯白但保留一点点透明度。

核心文字绘制函数（支持字距、右对齐、双阴影）：

```python
def shadow_text(base, xy, text, font, fill=(255, 255, 255, 248), blur=8,
                shadow=(0, 0, 0, 170), offset=(0, 4), tracking=0, right_align=False):
    x, y = xy
    d0 = ImageDraw.Draw(base)
    w = sum(d0.textlength(ch, font=font) + tracking for ch in text) - tracking if tracking else d0.textlength(text, font=font)
    if right_align:
        x -= w
    for b, sh, off in ((blur, shadow, offset), (2, (0, 0, 0, 150), (1, 1))):
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        cx = x + off[0]
        for ch in text:
            d.text((cx, y + off[1]), ch, font=font, fill=sh)
            cx += d.textlength(ch, font=font) + tracking
        if b:
            layer = layer.filter(ImageFilter.GaussianBlur(b))
        base.alpha_composite(layer)
    fg = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(fg)
    cx = x
    for ch in text:
        d.text((cx, y), ch, font=font, fill=fill)
        cx += d.textlength(ch, font=font) + tracking
    base.alpha_composite(fg)
```

完整代码见 `E:\code\python-tools\ptools\tts\covers\nashiyu\make_art_ref.py`：它一次产出 `那时雨_封面.png/.jpg` 和 `mv_base.png`。

---

## 六、踩坑清单（省时间版）

1. **不写负向词 `nun, habit, veil`，玛丽会穿着修女服出来**；要古风男装就必须压掉默认服装，同时正向写 `male hanfu, scholar robe, hanfu, chinese clothes`。
2. **不要让 AI 生成文字**：提示词里写 `text, watermark, signature` 进负向；所有标题、署名都靠后期。
3. **`multiple girls, 2girls` 一定要在负向里**，否则封面容易出现第二个人。
4. **别直接放大成品**：NoobAI 两阶段 `LatentUpscaleBy 1.4 + denoise 0.4` 能得到 1880×1072 的细节，比一次性 1344×768 再插值清楚得多。
5. **`nearest-exact` 是 SDXL latent 放大常用档**，第二步 `denoise` 控制在 0.4；再高容易把脸和折扇重画坏。
6. **方形封面裁切要移动裁切窗**：`x=220` 是为了让人物在右侧、左侧留出暗部；固定居中裁会切到光环或手臂。
7. **亮部与文字冲突**：方图把 `AI COVER` 从右上改到左上，避开人物头顶光环；横版图光环在中间，右上 `AI COVER` 才安全。
8. **局部压暗不是全图压黑**：只压左下标题区和顶边一小条，保留中间人物和灯笼的暖光，否则画面会发闷。
9. **可变字体要 `set_variation_by_axes([weight])`**：只传字体文件不设字重，Pillow 可能拿到默认字重，标题会偏粗。
10. **封面、MP3 内嵌图、视频里的署名和版本名要一致**：这次《那时雨》有原唱与客串署名，方形封面、横版底图署名、歌词视频和 MP3 标签都同步修改；后面如果换版本或去掉客串，要同步改图、再重新内嵌，不能只改其中一个。
11. **字幕与封面字别打架**：先把歌词 ASS 的边距定好，再决定标题高度；标题、细线、副标题统一放在画面左下，歌词压到最底部。
12. **发布到 CSDN 时**：正文用 `markdown` 渲染成 HTML 再交给接口，不要直接把 Markdown 原文塞进 `content`；中文脚本经 PowerShell 管道容易被替换成 `?`，脚本存成 UTF-8 文件执行更稳。

---

## 七、复现清单

1. 装好 NoobAI-XL v1.1，ComfyUI 监听 `8199`；
2. 跑 `gen_cover_noobai.py <seed> <输出名>`，一次多个 seed，挑人物、服装、雨夜氛围都对的；
3. 把选中的 `cover_art_noobai_a.png`（1880×1072）交给 `make_art_ref.py`；
4. 检查方形封面 1024×1024 与视频底图 1920×1080；
5. 用同一张底图重新封装 MP3 封面与歌词视频，核对署名、字幕位置；
6. 如果发现不能压住亮部，只调局部压暗和阴影，别恢复黑底框。

本机对照材料：

- 参考原图：`H:\video\imggen\ilomari\cover_mermaid_00001_.png`（内含工作流元数据）
- 参考带字封面：`H:\video\imggen\covers\with_text\mermaid_cover_1920x1080.png`
- 生成脚本：`E:\code\python-tools\ptools\tts\covers\nashiyu\gen_cover_noobai.py`
- 排版脚本：`E:\code\python-tools\ptools\tts\covers\nashiyu\make_art_ref.py`
- 本次成图：`E:\code\python-tools\ptools\tts\covers\nashiyu\cover_art_noobai_a.png`、`那时雨_封面.png`、`mv_base.png`

---

## 标签建议

`AI绘画` `NoobAI` `ComfyUI` `封面设计` `提示词` `PIL`
