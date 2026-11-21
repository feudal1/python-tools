# AI 翻唱（RVC 换声管线）

原曲 → 人声/伴奏分离 → RVC 角色换声 → 混音出 mp3。
2026-11-21 部署验证曲：EXO《顺其自然 / Been Through》→ 伊落玛丽，
产物 `ptools/tts/covers/been_through/been_through_mari.mp3`。

## 角色模型

`ptools/tts/rvc_models/<名字>/`：一个 `.pth`（必需）+ `.index`（可选）。
当前有 **IochiMari**（蔚蓝档案 伊落玛丽，RVC **v1** 500epoch，
来源 hf `LordDavis778/BlueArchivevoicemodels`，社区模型非商用，不入库）。
RVC 版本由 `ai_cover.py` 按 `enc_p.emb_phone` 维度自动判（256→v1 / 768→v2），
别写死 v2——玛丽模型标称 v2 实为 v1。

## 环境（两个 venv，复用仓库根）

- **`.venv`（主）**：`yt-dlp`（B站下曲）+ `librosa/soundfile` + `ffmpeg.exe`（venv Scripts 自带）
  + MDX 分离模型 `~/.cache/mdx/UVR-MDX-NET-{Voc_FT,Inst_HQ_4}.pt/.json`
  （hf-mirror.com/mediainbox/uvr-mdx-models，github 不通所以没用 audio-separator 包）。
- **`.venv-rvc`（翻唱专用，py3.10）**：`rvc-python` + `torch 2.4.1+cu121`。
  基座 `Lib/site-packages/rvc_python/base_model/`（hubert_base.pt + rmvpe.pt/onnx，
  hf-mirror `Daswer123/RVC_Base` 预下载，rvc-python 自己下会撞 huggingface.co 墙）。

### 重建 .venv-rvc（换机）

```powershell
py -3.10 -m venv .venv-rvc
.venv-rvc\Scripts\python -m pip install "pip<24.1"      # omegaconf 2.0.6 元数据是 PEP440 前老格式，pip>=24.1 拒装
.venv-rvc\Scripts\python -m pip install rvc-python -i https://pypi.tuna.tsinghua.edu.cn/simple
# torch cu121：pypi.tuna 只有 cpu 版；南大镜像下的轮子链接会指回 download.pytorch.org（不通），
# 直接 urlretrieve 这两个再从本地装：
#   mirrors.nju.edu.cn/pytorch/whl/cu121/torch-2.4.1%2Bcu121-cp310-cp310-win_amd64.whl
#   mirrors.nju.edu.cn/pytorch/whl/cu121/torchaudio-2.4.1%2Bcu121-cp310-cp310-win_amd64.whl
```

## 用法

```powershell
cd E:\code\python-tools
# 一条龙：B站 BV / URL / 本地音频 → mp3
.venv\Scripts\python.exe ptools/tts/ai_cover.py all BV1oV4y1d7CE --name 曲名 --pitch 12
# 分步
... ai_cover.py download <源>
... ai_cover.py separate <src.wav>
... ai_cover.py convert <vocals.wav> [--pitch 12] [--model IochiMari]
... ai_cover.py mix <vocals_IochiMari.wav>
```

产物 `ptools/tts/covers/<name>/`：`src.wav`（原曲）、`vocals.wav`+`inst.wav`（分离）、
`<name>_IochiMari_vocal.wav`（换声）、`<name>.wav/.mp3`（成品）。

## 经验

- **变调**：男声源→女声模型 `--pitch 12`（EXO 实测 f0 245→447Hz）。
- 分离是双模型：Voc_FT 出人声、Inst_HQ_4 出伴奏。**别用 原曲-人声 残差补伴奏**——
  没分干净的原唱会被加回去，成品里原唱人声过大就是踩过这个。
- 混音：换声干声比伴奏低很多，两轨各先 loudnorm（人声 -16 / 伴奏 -19 LUFS）再 amix。
  双输入直接喂 loudnorm 会在 EOF 触发 ffmpeg `best_input` assert，必须分步。
- RVC 推理参数：rmvpe 提取基频、index_rate 0.7、protect 0.5（默认）。
- 网络：HF 走 hf-mirror.com；PyPI 走 tuna；github raw / download.pytorch.org 不通。
