# TTS 模型训练（GPT-SoVITS）· 使用说明（跨机器）

## ✅ 可可萝日语训练完成（2026-11-11，本机 GPU RTX 4060 Ti）

- 数据：公主连结 BWIKI 可可萝页 76 条语音 mp3（patchwiki.biligame.com 直链），
  `kokkoro_raw.json` 入库（api `action=parse&prop=text` 取 HTML 再按 `<tr>` 提取
  `th` 标签 + `<audio src>` + `td` 中文台词）；`download_voices_kokkoro.py` 下载
  （校验按 ID3/帧头不按大小——普攻吼声只有 4KB）
- 转写：`transcribe_kokkoro.py` faster-whisper medium ja → 73 条（3 条纯受击音
  无台词剔除），留档 `kokkoro_transcript.json` 人工修了 5 处误听
- 8.6 分钟，中位 5.1s、最长 20.5s，未切片（分布已接近佩丽卡 v4 验收标准）
- 训练：`train_kokkoro.py`（train_amatsukaze.py 复刻改名），GPU 10 epoch 约 4 分钟
  产物 `kokkoro_ckpt/kokkoro-e{2,4,6,8,10}.ckpt`；声码器沿用预训练 s2Gv2ProPlus.pth
- 试听 `kokkoro_base_test.wav`（e10）：频谱平坦度 0.278 ≈ 天津风成片 0.276，
  whisper 回听全文无截断
- 接入：`gsv.py` PRESETS 加 `kokkoro`（参照音 `kokkoro_wav/48_才能开花_2.wav` 3.8s
  「もっともっと、主様の力になります」），调用时传 `gpt_model=kokkoro_ckpt/kokkoro-e10.ckpt`
- **坑**：① GTA5 占 12GB 显存时 s1 GPU 训练 OOM + 0xC0000005 闪退（老教训复现）；
  `CUDA_VISIBLE_DEVICES=""`/`-1` 都拦不住——train 脚本 `_base_env` 的
  `setdefault("_CUDA_VISIBLE_DEVICES","0")` 会覆盖，GPU 被占时只能等空再训
  ② inference_webui 的 `change_sovits_weights` 是 **generator**，必须
  `list(...)` 耗尽才加载权重，且结尾 yield 引用 `prompt_text_update`，
  调用时必须传 `prompt_language/text_language` 否则 UnboundLocalError

## 天津风日语：按佩丽卡电音结论重训 GPT（2026-10-18）

电音出在微调声码器上。旧成片用 `amatsukaze-e60.ckpt` + `amatsukaze_e30_s660.pth`。
这次只从底模重训 GPT 10 轮，不续 `logs_s1` 里的 e59，也不训 SoVITS：

- GPT：`ptools/tts/amatsukaze_ckpt/e10/amatsukaze-e10.ckpt`（日志 `amatsukaze_train_e10/`）
- 声码器：预训练 `~/.cache/gsv/s2Gv2ProPlus.pth`
- 旧 60 轮权重仍在 `amatsukaze_ckpt/` 根目录，没有覆盖

`train_amatsukaze.py all` 默认停在 s1。要训声码器须 `GSV_TRAIN_S2=1`。

## 佩丽卡韩语：电音结论（2026-10-14，用户已验收前两章）

成片用这套，不再微调声码器：韩语 GPT `perlica_ckpt/v4/perlica-e10.ckpt` + 预训练声码器 `~/.cache/gsv/s2Gv2ProPlus.pth`。参照音 `perlica_sliced/27_信赖对话1_00.wav`（「관리자, 정기적으로 건강검진 받는 거 잊지 마.」）。有一点中文味，没有电音。全文视频 `ptools/tts/perlica_base_full.mp4`，前两章试听 `perlica_base_listen.mp4`。

电音出在用韩语原声训出来的声码器上，不是播放器音量，也不是 wiki 转码。游戏 `E:\Arknights Endfield` 的韩语包（`Persistent\VFS\E9D31017`，AudioKorean）解出来和 wiki 的 84 条逐样本一致。官方中文干音训的 v2ProPlus（C3EZ，GPT e20 + SoVITS e10）说中文没有电音，拿它说韩语中文味太重。韩语 GPT 配这个中文声码器，中文味还是重。韩语 GPT 配预训练声码器，中文味轻一档，电音没有，用户接受。

别再走的路：DeepFilterNet / MDX / 去混响洗训练集；把原声再抬 6 dB 重训（峰值本来就接近满刻度，生成只响了约 1 dB）；从底模再训 1～2 轮韩语；零样本预训练 GPT；v2ProPlus 没有采样步数可调。RipX 能按谐波修干音，但是付费软件，这台机器没装；自动降噪替代不了它。

## ✅ 佩丽卡（韩语）v4 切片重训（2026-10-13，短段）
- v3 试听仍比天津风吵。数据没做切片：36 条里中位 **18 秒**、17 条 ≥20 秒；天津风中位 **3.7 秒**。
  SoVITS 训练里的 `segment_size=20480`（0.64 秒随机裁切）只给声码器算损失，GPT 仍按整条长独白学。
- v4：官方 slicer2 默认参数（-34 dB、最短 4 秒、静音间隔 300 ms、切后静音最多留 500 ms）
  把质检通过的长条切开 → **115 段 / 9.3 分钟**，中位 **4.6 秒**，最长 8.8 秒。
- 文本不用识别结果（faster-whisper 会把「제강호」听成别的词，还会在半句截断）。
  整段没切开的沿用原台词；句数和切片数一致的按句读切开；其余用 whisper 字级时间戳把**原台词**对齐到每段。
  对齐后字速 >9.2 字/秒的段是时间戳把后文堆进短切片，丢掉。音素/秒过滤再剔除 2 条（115→112 参与 s1）。
- 产物: `perlica-e30.ckpt` + `perlica_e30_s1770.pth`（batch 2）。v3 权重备份在 `perlica_ckpt/v3/`。
- 试听: `ptools/tts/perlica_ft_test.wav` 是 e30。同一句、同一参照音还导出了 e5/e10/e15/e20
  （`perlica_ft_e5.wav` … `perlica_ft_e20.wav`）。人声段频谱平坦度越低越接近原声：
  原声 1.07，e10 1.22，e5 1.51，e30 1.91，e15 2.55。小数据 SoVITS 不必跟到 30 轮，优先试 e10。
- v4 的 e10 用户仍觉噪声重。v5 把切片再切碎（-32dB、最短 2s）→ **174 段 / 8.6 分钟，中位 2.8 秒**，
  只训 10 轮（权重 `perlica_ckpt/`，v4 备份在 `perlica_ckpt/v4/`）。
  太短的切片让部分轮次提前收声（e2/e6/e8 只有 1 秒出头）；整句出来的是
  `perlica_v5_e4.wav`、`perlica_v5_e10.wav`。

## ✅ 佩丽卡（韩语）v3 重训完成（2026-10-13 深夜，90dB 严过滤版）
- **v2 仍被判噪音大**: 40dB 门槛建的 56 条里有 17 条落在 40-69dB（轻度底噪/混响尾），
  模型照样学了。提到 **SNR≥90dB**（数字静音底噪，与天津风数据同级）→ **36 条 / 11.8 分钟**
- 对比试听样本（同推理路径同参数，`test_amatsukaze.py` / `test_perlica.py` 生成）:
  `ptools/tts/amatsukaze_ft_test.wav`（干净基准） vs `ptools/tts/perlica_ft_test.wav`（当前模型）
- v3 产物: `perlica-e30.ckpt` + `perlica_e30_s930.pth`
- 推理环境补遗: fast_langdetect 首跑会要求
  `GPT_SoVITS/pretrained_models/fast_langdetect/` 缓存目录存在（mkdir 即可）；
  amatsukaze 走 inference_webui 时参照音须 3~10s（Sec1 1.4s 会被拦，用 181-Intro 7.5s）

### 「洗」数据实验（2026-10-13，全部负结果，别再重试）
针对"把脏数据洗回训练集"试了四条路，结论是**这批韩语配音的噪声洗不掉**：
1. **DeepFilterNet3**（pip deepfilternet，权重 ghproxy.net 拉的 zip）:
   干净条不伤（99→99dB）、轻度底噪略好（42→46dB）、battle 条无效（8→10dB）。
   踩坑: df 包 import 需 shim `torchaudio.backend.common.AudioMetaData`（torchaudio 2.11 已删）
2. **MDX 人声分离**（audio-separator pip 包 + UVR-MDX-NET-Voc_FT.onnx，HF 走 hf-mirror）:
   **负优化**——干净条 99→57dB（模型对纯人声加处理伪影），battle 条纹丝不动（8→8dB）
3. **手写 MDX 推理**（`mdx_wash.py`，TorchScript 权重直接加载）: 同样负优化，
   留作工具备用；关键坑: STFT 频 bin 3073 要裁到 3072（丢 Nyquist）、短条补齐 4×256 帧
4. **去混响**（UVR-DeEcho-DeReverb.pth）: 无效果（RMS 完全不变）——这批录音本身没有混响
- 战斗语音的 SFX 与人声同源同谱，分离/降噪模型都无能为力；**90dB 严过滤（v3）即最优**

## ✅ 佩丽卡（韩语）v2 重训完成（2026-10-13 晚，质检过滤版）
- **v1 问题**: 合成噪音大——84 条里混着 28 条带游戏内音效的战斗/动作语音
  （底噪 SNR 8~37dB）和超短吼声（<1.5s），模型把噪声学进去了
- **v2 修复**: `prep_perlica.py` 加质检过滤（滑动 50ms 窗 RMS，10%/90% 分位估 SNR），
  只留 SNR≥40dB 且 ≥1.5s 的 **56 条 / 13.6 分钟**（对齐天津风全干净的数据标准），
  剔除清单 `perlica_dropped.txt` 留档
- **换源结论（fz.wiki / warfarin.wiki，都不用换）**:
  - `https://www.fz.wiki/wiki/干员/佩丽卡` 的韩语音频（`https://voice.fz.wiki/79712628085ef35f/<行hash>.wav`，
    语言=URL 第一段目录，表格文本恒为中文只有音频切语言）与 skland 的韩语文件**字节级相同**
  - `https://warfarin.wiki/cn/operators/perlica`（服务端渲染，音频是游戏原生资源
    `https://static.warfarin.wiki/v3/audio/kr/char/chr_0004_pelica/chr_0004_pelica_<事件>.mp3`，
    84 行场景→事件映射入库 `wf_voice_rows.json`）的韩语战斗语音 SNR 与 skland **逐条一致**
    （小队激励2 均 8dB、战技1 均 16dB、更换武器 均 15dB）
  - 即三家挂的都是同一批官方韩语配音提取文件，「噪音」是配音本身带的（战斗语音含效果音），
    换源不会更干净；**质检过滤才是正解**（v2）
- v2 训练坑：① 显存碎片（batch1 在 7.2GB 上限内 OOM）→ `PYTORCH_CUDA_ALLOC_CONF=
  expandable_segments:True`（train_perlica.py 默认设）；② 断点续训被 torch 新默认
  `weights_only=True` 挡住（ckpt 存了 WindowsPath）→ s1_train.py 补丁 5 加
  `trainer.fit(..., weights_only=False)`

## ✅ 佩丽卡（韩语）训练完成（2026-10-13，本机 GPU RTX 4060 Ti）
- 数据: 森空岛终末地 WIKI 佩丽卡（gameEntryId=5）韩语语音 84 条（柳惠知 CV），共 862.5s ≈ 14.4 分钟
  - 抓取方式: wiki 是 SPA 且 `zonai.skland.com/web/v1/wiki/item/info` 接口要设备签名头，
    用浏览器打开角色页 → 点「韩语：柳惠知」tab → hook DOM 翻 9 页提取 {title, text, audio}，
    音频是 bbs.hycdn.cn 直链 wav（48kHz mono），直接 curl 可下。产物入库 `ptools/tts/perlica_kr_raw.json`
  - `download_voices_perlica.py` 下载到 `perlica_kr/` 并生成 `filelist_perlica.txt`（`序号_标题|韩语文本`）
  - `prep_perlica.py` 转 32kHz + `perlica_data/name2text.list`（`文件.wav|perlica|ko|文本`）
  - `train_perlica.py` 全阶段编排（prep/get_text/get_hubert/get_semantic/s1/s2/all/status）
- 本机 venv 依赖补充: `jamo ko_pron g2pk2 eunjeon`（韩语 G2P；g2pk2 会在导入时自动 pip 装
  eunjeon 到系统 Python——必须手动装进 venv）、`setuptools<81`（eunjeon 要 pkg_resources）、
  `imageio-ffmpeg`（其 ffmpeg.exe 已拷到 `.venv/Scripts/`，官方 prepare 脚本 shell 出 ffmpeg CLI）
- **torch 换成 CUDA 版**: `torch==2.14.0+cu126 torchaudio==2.11.0+cu126`
  （--index-url https://download.pytorch.org/whl/cu126；原来是 CPU 轮子，4060 Ti 16GB 白瞎了）
- 训练参数: GSV_EPOCHS=30（14 分钟数据不需要天津风的 60）；**s1 必须 GSV_BATCH=1**
  （fp32 batch2 需 >7.2GB 显存，见下条）；s2 GSV_BATCH=2
- **显存保护（重要教训）**: 2026-10-13 实测边玩终末地边训练 → torch 分配器吃满 16GB →
  游戏把系统搞死机。现在 s1/s2_train.py 读 `GSV_MEM_FRACTION`（train_perlica.py 默认设 0.45
  ≈7.2GB 上限）。以后任何 GPU 训练都别裸跑
- 韩语管线注意: `1-get-text.py` 对 ko 只出 jamo 音素、不出 BERT 特征（bert_feature=None），
  官方 s1 collate 会补零张量，正常；数据集会按音素/秒 过滤掉 1 条（84→83）
- 产物: `ptools/tts/perlica_ckpt/perlica-e30.ckpt`（GPT）+ `perlica_e30_s*.pth`（SoVITS）

## ✅ 天津风训练完成（2026-09-17）
- 在远程 192.168.1.10（WIN-OMD7FBORB2F，CPU）完成 60 epoch 全流程，产物已拉回本机：
  - `ptools/tts/amatsukaze_ckpt/amatsukaze-e60.ckpt`（GPT，155MB）
  - `ptools/tts/amatsukaze_ckpt/amatsukaze_e60_s1320.pth`（SoVITS，173MB）
- 验收: `ptools/tts/amatsukaze_ft_test.wav`（6.23s，微调模型合成）
- 已接入 `game_buddy/config.yaml`（gsv_gpt_model/gsv_sovits_model，gsv_character=amatsukaze），
  gsv_lite / say.bat 即用专属模型。
- 远程重训入口: `E:\code\code\my_python\launch_train.bat`（WMI 启动，断 SSH 不中断）

## 架构
- 训练仓库: `third_party/GPT-SoVITS/` —— 官方 RVC-Boss/GPT-SoVITS main 分支整树入库（含 2 处本地补丁，见文末）
- 编排脚本: `my_python/ptools/tts/train_amatsukaze.py` —— 路径全部自适应，阶段化驱动官方 prepare/train 脚本
- 常驻服务: `my_python/game_buddy/gsv_lite_server.py` —— `/train/start|status|stop`，推理训练共进程
- 模型线: **v2ProPlus**（32kHz、eres2net 说话人嵌入；GPT 底模 s1v3.ckpt；SoVITS 底模 s2Gv2ProPlus.pth）
- 预训练模型缓存: `~/.cache/gsv/`（可用环境变量 `GSV_CACHE` 覆盖）:
  - `s1v3.ckpt`(155MB)、`s2Gv2ProPlus.pth`(200MB)、`s2Dv2ProPlus.pth`(可选，判别器底模)
  - `chinese-hubert-base/`、`chinese-roberta-wwm-ext-large/`、`sv/pretrained_eres2netv2w24s4ep4.ckpt`
- 硬件: 无 GPU 也能跑（s2_train 在 Windows/CPU 自动走 gloo），但慢——本机实测 CPU:
  `s1 ≈ 2.2 分钟/epoch`、`s2 ≈ 4.4 分钟/epoch`，60 epochs 全流程约 6~7 小时
- SoVITS-D 底模: 各镜像均无 `s2Dv2ProPlus.pth` 可下（HF/ModelScope 均 404），当前判别器从零训练，
  28 条小数据影响有限

## 训练数据
- `ptools/tts/filelist_amatsukaze.txt`（入库）—— 28 条台词对照（名字|日文台词）
- `ptools/tts/download_voices.py`（入库）—— 从 kcwiki 拉取 `181-*.mp3` 到 `ptools/tts/`
- 本地生成、不入库: `amatsukaze_wav/`(32k wav)、`amatsukaze_data/`、`amatsukaze_train/`(特征+日志)、`amatsukaze_ckpt/`(模型)

## 远程机器部署（首次）
1. 从 git-pull-server pull 本仓库
2. 预训练模型放入 `~/.cache/gsv/`（两台机器间可直接拷，或从 HF/ModelScope 的 lj1995/GPT-SoVITS 下载）
3. `python ptools/tts/download_voices.py` 下载 28 条 mp3
4. venv 补装训练依赖（国内建议清华镜像）:
   `pip install -i https://pypi.tuna.tsinghua.edu.cn/simple ffmpeg-python matplotlib tensorboard`
   （ffmpeg CLI 也需在 PATH）
5. 对外开放常驻服务: `set GSV_LITE_HOST=0.0.0.0 && gsv_lite.bat 8790`（或 `python -m game_buddy.gsv_lite_server 0.0.0.0:8790`）

## HTTP 触发训练
```
POST /train/start  {"stage":"all"}   # stage: prep|get_text|get_hubert|get_semantic|s1|s2|all
GET  /train/status                  # {running, stage, rc, log, tail}
POST /train/stop
GET  /health                        # 含 train 字段
```
- 冒烟测试: 先给服务进程设 `GSV_EPOCHS=1` 环境变量再 start，能走通全流程再改回 60
- 训练日志: `ptools/tts/amatsukaze_train/train_<stage>.log`（status.tail 是末尾 3KB）

## 手动跑（不用 HTTP）
```bash
cd my_python
.venv/Scripts/python.exe ptools/tts/train_amatsukaze.py status   # 看产物状态
.venv/Scripts/python.exe ptools/tts/train_amatsukaze.py all      # 一键到底
```

## 产物与启用
- GPT:   `ptools/tts/amatsukaze_ckpt/amatsukaze-e60.ckpt`
- SoVITS: `ptools/tts/amatsukaze_ckpt/amatsukaze_e60_s*.pth`
- zero-shot 推理验证（无训练模型）: `ptools/tts/amatsukaze_test.wav` ✅ 已验证音色正确
- 训练完成后把上面两个文件路径填进 `game_buddy/config.yaml` 的 `gsv_gpt_model` / `gsv_sovits_model`，重启 gsv-lite 即用专属模型合成

## vendored 仓库相对官方 main 的本地补丁
1. `GPT_SoVITS/feature_extractor/cnhubert.py` —— `from_pretrained` 显式 `torch_dtype=torch.float32`。
   transformers v5 默认按 checkpoint dtype 加载，缓存的 chinese-hubert-base 是 fp16，CPU 前向直接报
   `expected scalar type Float but found Half`。
2. `GPT_SoVITS/prepare_datasets/2-get-sv.py` —— `torchaudio.load` 改 soundfile 读取。
   torchaudio 2.14 起音频解码依赖 torchcodec（Windows/CPU 上没有），纯 wav 场景 soundfile 等价替换。
3. `GPT_SoVITS/AR/data/data_module.py` —— `num_workers=0` 时不再传 `persistent_workers/prefetch_factor`
   （官方硬编码 16/True，与 0 worker 组合直接 ValueError；小数据集单进程更快）。
4. `GPT_SoVITS/tools/my_utils.py` —— gradio 改为可选导入（纯训练环境不需要为了 UI 告警装整个 gradio）。
5. `GPT_SoVITS/s1_train.py` —— Windows 单卡 CUDA 不再强制 DDP(gloo)（首个 batch 原生崩溃
   0xC0000005），strategy=auto 单设备直跑；另读 `GSV_MEM_FRACTION` 设 `set_per_process_memory_fraction`
   显存上限，防止训练吃满整卡把游戏/桌面挤死（2026-10-13 死机教训）；
   `trainer.fit` 加 `weights_only=False`（断点续训反序列化 WindowsPath 需要）。
6. `GPT_SoVITS/AR/data/bucket_sampler.py` —— `dist.get_world_size()/get_rank()` 加 `dist.is_initialized()`
   守护，非分布式单进程也能构造 sampler（配合补丁 5）。
7. `GPT_SoVITS/s2_train.py` —— 同补丁 5：Windows 单卡 CUDA 跳过 mp.spawn + init_process_group +
   DDP 包裹直跑（spawn 出的 gloo+CUDA 子进程同样 0xC0000005）；`.module` 引用按 DIST 分支；
   同样读 `GSV_MEM_FRACTION`。

## 经验教训（远程部署实测）
- kcwiki 的 mp3 直链在部分机器会返回 ~985 字节的错误页（反爬），`download_voices.py` 显示 OK 但文件是假的。
  校验方法：单文件应 >50KB；中招就直接从能下的机器拷 `181-*.mp3`。
- `1-get-text.py` **启动时无条件加载** roberta 的 tokenizer + BertModel——哪怕训练数据全是日语。
  所以 `~/.cache/gsv/chinese-roberta-wwm-ext-large/` 必须完整（含 pytorch_model.bin）。
- roberta 缺 sentencepiece/tiktoken 时 tokenizer 会回退转换失败，补装即可。
