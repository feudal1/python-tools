# AI 翻唱（RVC 换声管线）

原曲 → RoFormer 分离 → 主/和声拆分 → 去混响 → RVC 角色换声 → 人声效果 → 混音出 mp3。
对齐 AICoverGen 流程（deepwiki.com/SociallyIneptWeeb/AICoverGen）。
2026-11-21 部署验证曲：EXO《顺其自然 / Been Through》→ 伊落玛丽，
产物 `ptools/tts/covers/been_through/been_through_mari.mp3`。

## 管线要点（「唱不清词」的修法）

- **多人团歌必须把和声拆开**：EXO 九人和声层叠，整个 vocal stem 进 RVC 出来就是含糊哼唱。
  karaoke 模型吃人声轨 → `(vocals)`=主唱、另一轨=和声；只转主唱，和声原版混回（还保住合唱厚度）。
- **主唱先去混响再进 RVC**：混响会糊咬字。
- **换声干声要挂效果链**：高通 90Hz + 压缩 4:1(-15dB) + 轻混响（room 0.2/wet 0.22），
  纯干声贴伴奏上很假（pedalboard）。

## 角色模型

`ptools/tts/rvc_models/<名字>/`：一个 `.pth`（必需）+ `.index`（可选）。
当前有 **IochiMari**（蔚蓝档案 伊落玛丽，RVC **v1** 500epoch，
来源 hf `LordDavis778/BlueArchivevoicemodels`，社区模型非商用，不入库）。
RVC 版本由 `ai_cover.py` 按 `enc_p.emb_phone` 维度自动判（256→v1 / 768→v2），
别写死 v2——玛丽模型标称 v2 实为 v1。

## 环境（两个 venv，复用仓库根）

- **`.venv`（主）**：`yt-dlp`（B站下曲）+ `audio-separator` + `pedalboard` + `ffmpeg.exe`
  + RoFormer 模型 `~/.cache/audio-separator/`：
    `mel_band_roformer_{vocals,instrumental}_becruily`（分离）、
    `bs_roformer_karaoke_frazer_becruily`（主唱/和声拆分）、
    `deverb_bs_roformer_8_384dim_10depth`（去混响）。
    全部手动 hf-mirror 下载（github 不通）；目录里 `download_checks.json`
    是**全键空壳**（vr/mdx/demucs/mdx23c/roformer 各 download_list 给 `{}`），
    防它联网查表报 KeyError。旧 MDX torchscript 版在 `~/.cache/mdx/`（mdx_stems.py 备用）。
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
... ai_cover.py convert <lead_dry.wav> [--pitch 12] [--model IochiMari]
... ai_cover.py fx <*_vocal.wav>
... ai_cover.py mix <*_vocal_fx.wav> --name <曲名>
```

产物 `ptools/tts/covers/<name>/`：`src.wav`（原曲）、`inst.wav`、
`vocals.wav`/`lead.wav`/`backing.wav`/`lead_dry.wav`（分离链）、
`<name>_IochiMari_vocal.wav`（换声）→ `_vocal_fx.wav`（效果）→ `<name>.wav/.mp3`。

## 经验

- **变调**：男声源→女声模型 `--pitch 12`（EXO 实测 f0 245→447Hz）。
- RVC 参数按 AICoverGen 默认：rmvpe、index_rate 0.5、protect 0.33、rms_mix 0.25。
- **别用 原曲-人声 残差补伴奏**——没分干净的原唱会被加回去（成品原唱过大踩过）。
- 混音：换声主唱 -16 / 和声 -19 / 伴奏 -19 LUFS 各自 loudnorm 再 amix；
  双输入直接喂 loudnorm 会在 EOF 触发 ffmpeg `best_input` assert，必须分步。
- 网络：HF 走 hf-mirror.com；PyPI 走 tuna；github raw / download.pytorch.org 不通。

## 成片硬性要求（2026-12-12）

- **翻唱成片必须有歌词**：歌词烧录进画面（ASS + ffmpeg `subtitles`），不能只放壁纸/封面。
- 排版：歌词底部居中（白字 + 黑描边），标题/角色名放左上角，避免前 7 秒和第一句歌词打架。
- 滤镜链：`scale/crop → zoompan 缓慢推近 → drawtext 标题 → subtitles=xx.ass → fade → yuv420p`；音频 `aformat + afade`。
- 时间轴：优先用网易云 LRC；整曲加前奏/移调的版本按人声起点校准 offset。本次《11》+0.85s，《不值得 DJ》+0.05s。
- 成片命名 `<角色> - <曲名>【AI翻唱】_歌词版.mp4`；渲染完抽 3~4 帧检查歌词、标题、末尾淡出再投。

## B 站投稿约定

- **翻唱统一投合集**。两种做法都验证过：
  - 单稿件多 P：`BV1YnyGzpE9L`（aid `117657659509404`，tid 31 音乐-翻唱），伊落玛丽旧例；追加分 P 用 `bili_upload.py --append`。
  - 两条独立稿件 + 一个合集：2026-12-12 高松灯《11》《不值得 DJ》新例；合集 season_id `9785844`。
- 追加分 P：`py -3.10 E:\tools\biliup\bili_upload.py cookies.txt --set cover --append <aid> <mp4>`，**P 标题=文件名**，按「角色 - 曲名 [版本注].mp4」命名。
- 新 preset 在 `bili_upload.py` PRESETS 加（曲名定制标题/标签用）；追加时稿件标题仍用 `cover` preset。
- **等 mp4 渲染完再传**——传了渲染中的文件 B 站收残档转码失败（BV13fyJz6EQJ 死稿教训），上传前 `-i` 验 Duration。
- **换视频源（补歌词重投）**：`POST https://member.bilibili.com/x/vu/web/edit?csrf=<bili_jct>`，`videos` 里把同一 aid 的 `filename`/`cid` 换成新上传的，`web_os=1`；BVID 不变，重新进审核。2026-12-12 两条实测成功。
- 删稿件无可用 API，网页创作中心手动删。

## 合集（新版 season）API

- 建合集：`POST https://member.bilibili.com/x2/creative/web/season/add?csrf=<bili_jct>`，JSON `{"title","cover","desc","captcha_token":""}` → `data` 是 season_id。封面用 `BiliUploader.cover_up()` 返回的 URL。
- 查默认分组：`GET /x2/creative/web/seasons?pn=1&ps=30&order=desc&sort=mtime&filter=1` → `seasons[].sections.sections[].id` 是 sectionId（「正片」）。
- 加稿件：`POST /x2/creative/web/season/section/episodes/add?csrf=`，JSON `{"sectionId", "episodes":[{"title","cid","aid","charging_pay":0}], "csrf"}`。**`charging_pay` 必须是 0/1 整数，传 `false` 会 -400**。
- 稿件 cid 用 `/x/client/archive/view?aid=<aid>` 查。

## Pixiv 投稿（2026-12-12 实战）

- 本机直连 Pixiv 超时，走 Clash `127.0.0.1:7890`；Playwright + Edge 可用。
- 登录 `https://accounts.pixiv.net/login`：填邮箱/密码后点「登录」。reCAPTCHA 偶尔返回 `common:error.recaptcha.invalid`，**重开页面/隔一会儿重试**即可；成功后保存 `storageState`。
- 投稿页 `https://www.pixiv.net/illustration/create`：
  - 文件 `input[type=file][name="files[]"]`；标题 `input[name=title]`；说明 `textarea[name=comment]`。
  - 标签 `input[placeholder=标签]`，逐条输入 + Enter。**Pixiv 按空格拆标签**，`BanG Dream!` 会变成 `BanG` + `Dream!`；站内正解是 `BanG_Dream!`（约 7.9 万件）。
  - 必填：`x_restrict=general`（全年龄）、`sexual=false`（无性描写）、`ai_type=aiGenerated`（AI生成作品）、`restrict=public`。
  - 第二个作品可能弹「安全检查」reCAPTCHA；等 10~20 秒/重开页面通常会消失。
  - 提交：最后一个可见的 `投稿` 按钮；成功后跳个人页。
- 查作品 ID：`/ajax/user/<uid>/profile/top`；改标签在作品页点标签编辑按钮，删掉错误标签，`追加标签` 输入 `BanG_Dream!`。
- 发布后核对：`aiType=2`（AI生成）、`xRestrict=0`、`visibilityScope=0`。
- 2026-12-12 实测作品：
  - 高松灯 · 白花田 https://www.pixiv.net/artworks/153144844
  - 高松灯 · 湖边 https://www.pixiv.net/artworks/153145116

## DDSP-SVC（路边墨缇斯 / H 盘整合包）

- 推理 **`main_reflow.py` 固定 `-k 0 -f 0`**：不用 DDSP 做升调/降调（`-k`/`-f` 易哑、和伴奏跑调）。
- **要做女调 / 低 key 等版本**：与 RVC 同一套 stem——干声、和声、伴奏先 rubberband（或复用 `lead_f3.wav`、`inst_f3.wav`、`backing_f3.wav`），再 DDSP 换声；混音也用同移调档伴奏/和声。
- 对照 B 站分 P 时：P 标题写「女调+3」就用 `*_f3` 原曲分离链，**不要**拿 `lead_dry` + DDSP `-k 3`。
- CLI 示例：`H:\othercode\DDSP-SVC-6.2-Win\app\runtime\python.exe main_reflow.py -m models\...\model.pt -i <已对齐移调的 lead.wav> -o out.wav -k 0 -f 0 -pe rmvpe`
- 批处理脚本：`E:\code\--karaoke\run_ddsp_mari_songs.ps1`（按曲配置 lead/inst/back 路径）。

## 女调版做法（BTS 验证）

- 干声/和声/伴奏**先整体 +N 半音**（`asetrate*2^(N/12),aresample,atempo=1/r`），RVC `-pi 0` 不变音转换——音色纯、不哑
- **别分段拼**！分段转调拼接出过时间轴错位（人声早 ~5.5s）和跑调（段内 +9 对伴奏 +3 小三度离调）。整曲一遍过最稳
- 验对齐：转换后人声 `first_energy` 应等于源干声起点（±0.1s）；成品 onset-strength vs src 全局 lag 应为 0

## 升调幅度规律（多曲实测）

- **说唱/念白主导的歌**（如《爱到飞起来》）：人声可大幅拉高（+9~+12 女声感强、不哑、无旋律不跑调），伴奏建议留原调避免移调失真
- **旋律歌**：**+3 是甜点**；+5 副歌顶音就有哑/夹的风险，+7 必哑（精卫实测）。原唱顶音高的（悬溺假声钩子）连 +5 都不稳
- 结论：旋律歌维持 +3 即当前最优，别硬拉

## 最佳音域版（改旋律实验，2026-12-04）

- `ptools/tts/fit_pitch_range.py`：RMVPE 逐 10ms 测干声音高，动态规划选择 **整八度**上下搬移，把主旋律压进目标带（当前默认 240~500Hz），再用 rubberband 分别渲染 ±1 八度整曲版本并按时间轴交叉淡入混回；不用 ffmpeg `asendcmd` 动态改 rubberband pitch（实测会漂长出 ~2.3s）
- 用法：`.venv-rvc\Scripts\python.exe ptools/tts/fit_pitch_range.py lead_f2.wav lead_best.wav`，然后照常 `ai_cover.py convert lead_best.wav --pitch 0`、fx、用 +2 的和声/伴奏 mix
- 八度搬移不改 pitch class，和伴奏/和声不打架，但会改变旋律高低走向；`--switch-penalty` 越大越少跳八度、越多音留在界外。忘不掉的你用 penalty 2：换声后 p10/p50/p90≈253/337/468Hz，>500Hz 只剩零散短帧，有声保留率和普通 +2 基本持平
- **教训：逐音/短片段自动搬八度会把词唱得听不清**（用户试听否定）。要改就整段改：`ptools/tts/section_pitch_shift.py <src> <dst> start:end:semitones,...` 用 rubberband 渲染整曲各固定移调版本，再按段交叉拼接，时长保持样本级一致。忘不掉的你折中方案：低主歌整段 +12（只人声，八度不撞伴奏）、两段高副歌整段 -3（人声/和声/伴奏一起移，保和声），其余不动；换声后 p10/p50/p90≈257/349/444Hz
