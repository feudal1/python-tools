# phil_video · 哲学细讲视频生成管线（文字+朗读）

2026-10-13 出片：《西西弗神话——加缪与荒诞》9 分 56 秒 / 1080p24 / 118MB，
朗读音色 = 天津风（`ptools/tts` 已训练的 GPT-SoVITS 微调模型，GPT e60 + SoVITS e30）。

产物在仓库外：`E:\code\phil_video_build\`（含逐句 wav、章节背景、ass、分段 mp4）。

## 管线（Python 3.12 全局，非仓库 .venv）

1. `script.json` — 讲稿：8 章 × 逐句文本（句子是合成与字幕的最小单位）
2. `tts_batch.py [N]` — 逐句合成 wav + `manifest.json`（断点续跑；**文本变了会重合成该句**，
   插句/改稿后序号平移靠这个防音频错位）。参数 `N` 只合成前 N 章用于校准语速
3. `stretch_atempo.py` — 总时长微调用：逐句 atempo 拉伸（只跑一次，写 `_stretched` 标记）。
   注意不能用 `-af atempo` + `-t`：视频按原时长截断，等于白拉
4. `make_video.py [probe]` — PIL 章节背景/片头片尾卡 + ASS 逐句字幕与名句卡（句时长推时间轴）
   + ffmpeg（imageio-ffmpeg 自带二进制，含 libass）逐章编码拼接。
   `probe` 只算总时长

## 本机踩坑（2026-10-13）

- py312 缺 `torchaudio`：官方最高 2.11.0（库已停更），`pip install torchaudio==2.11.0 --no-deps`
  配 torch 2.12 可用；推理另需 `psutil onnxruntime`
- `~/.cache/gsv/chinese-roberta-wwm-ext-large/cnroberta_int8_dynamic.onnx` 损坏
  （onnxruntime INVALID_PROTOBUF）→ 改名 `.corrupt`，CNRoberta 自动回退缓存的
  `pytorch_model.bin`，推理正常
- ffmpeg 用 `imageio-ffmpeg` 静态包（自带 libass/字体走 `fontsdir=C:/Windows/Fonts`，
  中文用 Microsoft YaHei + KaiTi）
- 训练文档在 `ptools/tts/TRAINING.md`；风格提示必须短（181-Sec1「いい風ね。」），
  长 LibIntro 会吃 GPT 预算导致截尾——amatsukaze_preset.py 的预设已修正，别用 gsv.py 里的旧预设

## 换一部视频

改 `script.json`（章名/句子/QUOTES 句号映射）→ `tts_batch.py` → `stretch_atempo.py`（如需微调总时长，
先删旧 `audio/` 与 `_stretched` 标记）→ `make_video.py`。
