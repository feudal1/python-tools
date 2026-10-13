# phil_video · 哲学细讲视频生成管线（文字+朗读）

2026-10-13 出片：《西西弗神话——加缪与荒诞》9 分 55 秒 / 1080p24 / 118MB。
**日语旁白 + 中文字幕**：朗读 = 天津风（`ptools/tts` 的 GPT-SoVITS 微调模型，母语日语合成），
讲稿 `script.json` 每句 `{"ja": 朗读, "zh": 字幕}` 一一对应，字幕时间轴由日语音频逐句时长推出。
第一版为中文朗读（同讲稿），后按需求改为日语。

产物在仓库外：`E:\code\phil_video_build\`（含逐句 wav、章节背景、ass、分段 mp4）。

## 管线（Python 3.12 全局，非仓库 .venv）

1. `script.json` — 双语讲稿；改稿后句序号平移会触发逐句重合成（tts_batch 校验文本一致才跳过）
2. `merge_ja.py` — 日文稿改稿/压缩用：把 JA 字典合并进 script.json（先恢复 `script.zh.json.bak` 纯中文版）
3. `tts_batch.py [N]` — 逐句合成 wav + `manifest.json`；参数 N 只合成前 N 章用于语速外推
4. `stretch_atempo.py [rate]` — 自动把成片校准到 598s（反推 atempo，逐句拉伸防字幕漂移；`_stretched` 标记只跑一次）。
   注意不能用 `-af atempo` + `-t`：视频按原时长截断，等于白拉
5. `make_video.py [probe]` — PIL 章节/片头片尾卡 + ASS 逐句中文字幕与名句卡 + ffmpeg 逐章编码拼接

## 语速参考（同内容同目标时长）

- 中文 ≈ 4.4 字/s；日语 ≈ 5.0 字/s（按含标点原文字符）
- **同内容日语直译比中文长约 38%**：中文 2453 字稿直译日语 4065 字 → 12.5 分钟。
  压缩 26%（体言止め、砍冗余修饰）到 2908 字才回到 10 分钟档

## 本机踩坑（2026-10-13）

- py312 缺 `torchaudio`：官方最高 2.11.0（库已停更），`pip install torchaudio==2.11.0 --no-deps`
  配 torch 2.12 可用；推理另需 `psutil onnxruntime`；日语链路 `pyopenjtalk` 已随包可用
- `~/.cache/gsv/chinese-roberta-wwm-ext-large/cnroberta_int8_dynamic.onnx` 损坏
  （onnxruntime INVALID_PROTOBUF）→ 改名 `.corrupt`，CNRoberta 自动回退缓存的
  `pytorch_model.bin`，推理正常
- ffmpeg 用 `imageio-ffmpeg` 静态包（自带 libass/字体走 `fontsdir=C:/Windows/Fonts`，
  中文用 Microsoft YaHei + KaiTi）
- 训练文档在 `ptools/tts/TRAINING.md`；风格提示必须短（181-Sec1「いい風ね。」），
  长 LibIntro 会吃 GPT 预算导致截尾——amatsukaze_preset.py 的预设已修正，别用 gsv.py 里的旧预设

## 换一部视频

改 `script.json`（章节/双语句子/QUOTES 句号映射）→ `tts_batch.py` → `stretch_atempo.py`
→ `make_video.py`。只做中文版就把 sentences 写成纯字符串。

## 韩语课（2026-10-13 起，首部：serve_people《为人民服务》）

- 讲稿句对改 `{"ko": 朗读, "zh": 字幕}`，朗读用**佩丽卡**（终末地韩语 CV 柳惠知，
  `ptools/tts/perlica_ckpt/`，训练见 `ptools/tts/TRAINING.md`）
- `serve_people/tts_batch.py` 不走 gsv_tts（LangSegment 自动断语言未验收），直接
  `inference_webui.get_tts_wav` 显式「韩文」标签，跑 python-tools `.venv`
  （韩语 G2P + CUDA torch 都在那边）；参照音 `perlica_wav/11_精英化晋升3.wav`
- 韩语语速 ≈ **5.2 字/s**（去空格字符；日语 5.0、中文 4.4）；阿拉伯数字会过不了
  韩语 G2P，年份一律写成谚文（천구백사십사 년）
- `make_video.py` credit 行谚文分段用 malgun.ttf（雅黑无谚文字形会出方块），
  `_text_mixed_center` 已参数化，中文字幕/金句卡不受影响

