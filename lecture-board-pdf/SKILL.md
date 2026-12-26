---
name: lecture-board-pdf
description: 从北大教学网课程回放（pku3b video）全流程整理课程：批量下载回放 → 语音转写 → 转写核查与重听回填 → 6 类文本分类（课程讲解 / 互动思考 / 作业计划 / 考试考核 / 课程事务 / 其他）→ 课程讲解整理版与存疑处理 → I 帧关键帧 → 黑板板书快照 → 精编去重与覆盖审计 → 时域中值去遮挡（可选）→ 按实际回放中的黑板块数分块 → 横向纯图片板书 PDF（可附带图注版 / 其他内容文档）。Use when the user wants to download lecture replays, transcribe/clean transcripts, classify lecture vs notices, extract blackboard images, de-occlude boards, or build a board-notes image PDF.
---

# Lecture Board PDF — 课程回放 → 转写整理 + 黑板板书图片 PDF

把教学网 1080p 课程回放（教室实拍黑板 + 投影）整理为：① 清洗后的**课程讲解文稿**；② 一册**纯图片 PDF**（每页 2 张板书图片、横向 A4、无文字）。
全流程 11 个阶段（0 下载 → 1 音频/转写 → 2 转写核查与重听回填 → 3 文本分类 → 4 讲解整理版与存疑处理 → 5 关键帧 → 6 板书快照 → 7 精编+覆盖审计 → 8 去遮挡（可选）→ 9 按实际黑板块数分块 → 10 纯图片 PDF + 归档）；可只跑到某个阶段。
细节参考：`references/pku3b.md`（pku3b 的部署、登录、缓存与回放命令）、`references/pipeline-parameters.md`（参数/目录/操作细节）、`references/transcript-pipeline.md`（转写核查/分类/整理/存疑）、`references/deocclusion.md`（去遮挡）。

## 约定（环境变量；未设置时脚本使用当前目录下的相对默认值）

| 变量 | 默认 | 含义 |
|---|---|---|
| `REPLAY_DIR` | `./replays` | 回放 mp4 目录（文件名需含 `YYYY-MM-DD`；也可显式设为 `$REPLAY_DIR`） |
| `WORK_DIR` | `./work` | 中间产物（`lectures/<date>/{transcript.*,frames/}`、`audio/`、`occ_frames/`） |
| `OUT_DIR` | `./outputs` | 产物（`板书/`、`板书_精编/`、`板书_分块/`、`去遮挡/`、`transcript_check/`、`transcript_class/`、PDF） |
| `CHROME_PATH` | （未设置时在 PATH 中查找 chrome/chromium） | PDF 渲染用的浏览器可执行文件 |
| `PKU3B` | `pku3b`（PATH 中） | 带 `video` 子命令的 pku3b（部署/登录/缓存/用法见 `references/pku3b.md`） |
| `ASR_PY` / `HF_HOME` | （自备独立 venv 的 python）/（模型缓存目录） | 转写/重听环境与模型缓存（large-v3-turbo）；GPU（CUDA）或纯 CPU 均可 |

前提：bash、Node ≥18、**完整版 ffmpeg 在 PATH**、必要路径通过下表环境变量传入（精简版 ffmpeg 不可用；不要用 `-vsync`，用 `-fps_mode`）、`pdfgen/` 里 `npm i puppeteer-core`（浏览器用 `CHROME_PATH` 指定或从 PATH 查找）、**faster-whisper venv**（转写/重听：有 CUDA GPU 用 GPU，无 GPU 用纯 CPU，见 Stage 1；全程本地运行，不依赖远程服务器）、选阶段 8 时 Python 需 numpy+opencv。

---

## Stage 0 · 下载回放（pku3b video）

**部署/登录/缓存/全部选项见 `references/pku3b.md`**；最少只需：
```bash
cargo install --locked pku3b     # 或 Windows 官方安装脚本 windows_install.bat <版本号> / macOS brew / Linux release；装完重开终端
pku3b init                       # 首次登录教学网（IAAA；OTP 账号按提示输入，或命令加 --otp-code <OTP>）
pku3b --version                  # 检查版本；pku3b --help 里须有 video/v 子命令
```
- 另需**完整版 ffmpeg**在 PATH（下载后合并 mp4 用；精简版不可用）；`pku3b` 非 PATH 二进制用 `PKU3B=<path>` 指定。
- 缓存目录默认在系统目录 → 用 `--cache-dir <dir>` 或 `PKU3B_CACHE_DIR=<dir>` 指到大容量磁盘（`pku3b cache show` / `pku3b cache clean`；纯缓存可整体删，自动重建）。

```bash
"$PKU3B" video list --all-term            # 列课程/日期/16 位回放 ID（别名 v ls；列表缓存 1h，刷新用 pku3b v -f ls）
REPLAY_DIR="<replay_dir>" CACHE_DIR="<big_disk_cache_dir>" IDS="id1 id2 ..." \
  bash scripts/download_replays.sh        # 逐个下载并清分片临时 + 结尾 rm -rf cache
```
- **直连，不走代理**（不要给下载设 HTTP(S)_PROXY）。
- `--cache-dir` 与 `TMP/TEMP` **必须放在空间充足的大容量磁盘**；默认会落到系统盘，空间不足会导致下载/合并失败。缓存 pku3b 会自动重建，纯缓存可删。
- pku3b 不会自动清 `$CACHE_DIR/video_download/<id>/`（≈2× mp4）→ 脚本每讲下完即 `rm -rf`；下载完成后清 `$CACHE_DIR`（脚本结尾已自动）。
- mp4 命名含 `YYYY-MM-DD`（例如 `<课程>_<date>xxx.mp4`）；后续补充的讲次用同一脚本补下并入。

## Stage 1 · 音频与转写（可选；供后续文稿/笔记/字幕）

```bash
node scripts/audio_extract.js    # REPLAY_DIR → WORK_DIR/audio/<name>.mp3 (16k mono 48k)
# GPU（CUDA）
"$ASR_PY" scripts/transcribe.py <mp3> <outdir> --model large-v3-turbo --compute float16 --batched --batch-size 8 --device cuda \
  --prompt "以下是<课程名>课堂录音，涉及：<课程术语表>"
# 无 GPU（纯 CPU）
"$ASR_PY" scripts/transcribe.py <mp3> <outdir> --model large-v3-turbo --device cpu --compute int8 \
  --prompt "以下是<课程名>课堂录音，涉及：<课程术语表>"
```
- 输出 `transcript.{json,txt,srt}`（json: `{"duration":秒,"segments":[{"t0","t1","text"}]}`）；放到 `$WORK_DIR/lectures/<date>/`。
- **转写环境**：自备独立 venv（如 `uv venv <ASR_VENV> --python 3.12`）；GPU 装 `faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12`，**纯 CPU 只装 `faster-whisper`**（不需要 nvidia 包；另需与 faster-whisper 兼容的 `av`）；`HF_HOME=<模型缓存目录>`（可设 `HF_ENDPOINT` 使用镜像）；`--prompt` 传课程的术语表（不传则用通用提示）。
- 速度与显存（GPU）：`float16 --batched` 下可用 `--batch-size` 16（显存不足降 8）或 `int8_float16`；可 `--max-seconds 60` 试跑；OOM 降 batch 或 `int8_float16`。
- **无 GPU（纯 CPU）**：`--device cpu --compute int8`（推荐，省内存）或 `float32`；**不要用 `float16`**（CPU 不支持）；不加 `--batched`（需要时用很小的 `--batch-size`）；`--cpu-threads 0`（默认占满全部核）可显式限核避免卡机；速度明显慢于 GPU，先用 `--max-seconds 60` 试跑估时；时间/内存紧张可换更小模型（`--model medium`/`small`，精度下降）或只对重点讲次转写/重听。
- 坑：faster-whisper 与 `av` 版本需匹配（出现解码/metadata 报错时检查 `av` 版本）；Windows GPU 需让 CUDA DLL 可被找到（transcribe.py 已处理；纯 CPU 自动跳过）。
- **转写偏短先查原因**：mp3 大小应与音频时长匹配（截断→重抽/重传）；或**视频音轨本身静音**（`ffmpeg -ss T -t 20 -i video -vn -af volumedetect -f null -`，mean_volume 极低即无语音 → 该段只能靠幻灯片/关键帧，重跑无用）。

## Stage 2 · 转写核查与重听回填（新增；产出 `transcript_check/`）

1. **逐讲通读分段找问题**：五类——① 句子残缺/断裂；② 同音/近音误识别致义变（术语/定理/数字/常数/不等式方向/上下标）；③ 衔接/指代/重复/幻觉；④ 疑似丢内容（段 ≥40 s 而文本 <60 字；**先区分课间休息/整段静默与思考静默——重听/上下文确认，勿直接判丢**）；⑤ 段界错乱。每讲写 `<date>.md`（高/中/低分级表 + 建议重听时间窗），汇总 `总览.md`。
2. **音频重听**：对高/中优先级时间窗切片（±4–6 s 余量；短片段建议 `-i video -ss start -t dur` 更准）→ faster-whisper large-v3-turbo f16（无 GPU：`device=cpu, compute_type=int8`，短窗开销小）、beam 5、`initial_prompt` 带本讲术语表与常见误听候选、`condition_on_previous_text=False`、`temperature=[0,.2,.4]`；**跑 `vad_filter=True` 与 `False` 两遍对照**。结论分 ✅ 重转补齐/修正、⚠ 重转仍误听但按板书/笔记/幻灯片可定、❌ 需再对照。结果写 `_relisten.md` / `_relisten_results.json`。
3. **回填 transcript**：用 `scripts/splice_transcript.py`（见下）——只删「中点落在 window±0.5s」的原 segments（**不要按 overlap**，否则误删擦边邻段）、新段中点∈[R0−2,R1+2] 裁到 [R0,R1]、按 t0 排序；重写 json/txt/srt，若 `OUT_DIR/raw/<date>.transcript.{txt,srt}` 存在同步；备份 `_before_<tag>/`；回填后校验（有序/非空、txt↔json、srt 条数=段数、窗外原段与备份逐条一致、段数变化=删+插）。
4. 额外补丁：关键通知段可单独切片重转回填，重听仍误听的个别词按语义修正并记录；该段分类 idx 同步平移。
5. 核查报告与重听结果留档；完整规则 `references/transcript-pipeline.md`。

```bash
"$PY" scripts/splice_transcript.py "$WORK_DIR/lectures" wins.json --apply --tag backfill --raw-dir "$OUT_DIR/raw"
```

## Stage 3 · 文本分类（新增；产出 `transcript_class/`）

**6 类**：`讲解`（默认，不列）/`互动思考`/`作业计划`/`考试考核`/`课程事务`/`其他`。
- 定义：讲解=定义/定理/证明/算法/例题/直觉/知识性问答；互动思考=想一想/举手/有没有问题/思考静默/简短应答；作业计划=作业与 Term Project 布置/选题/组队/deadline/提交/评审/答疑/token；考试考核=考试形式（开卷/闭卷等）/成绩构成/考核方式/成绩观；课程事务=排课/代讲/讲座/推荐资源/补退选/录播/建群/下次课预告；其他=课间/寒暄/下课/闲聊。
- 流程：关键词+低密度候选 `candidates/<date>.txt`（提示）→ 逐讲通读全文，只把**非讲解**段写入 `<date>.json`（`rows:[{idx,cat,sub,note}]` + `summary{作业计划,考试考核,课程事务}`；`idx` 0-based=transcript.txt 行号−1；同段多义取主类 note 记次）；再合并为 `segments.csv/json`、`<date>.classified.txt`、`总览.md`、`作业计划与事务提取.md`、`课程讲解.md`（只含讲解，连续段合并 ≤~280 字段落，段前 `[HH:MM:SS]`）、`其他内容.md`（五类按类别→讲次）。
- 规则：行尾一句「有没有问题」不单列；讲解段里夹带的通知按主体意图归类；已修复回调的段落索引需同步（见第 4 点）。

## Stage 4 · 课程讲解整理版（polish）与存疑处理（新增）

- **输入**：`polish_in/<date>.md`（由 `课程讲解.md` 按讲切出，`[HH:MM:SS] 原文`，一行一段；**不改时间戳/段数/顺序**）。
- **整理**：加合适中文标点与断句；删口头禅/重复/明显幻觉；修复听写错误词汇（术语/人名/课程名/符号公式/数字/方向/上下标，依据板书、`modules/`、`lectures/`、`transcript_check`）；再查逻辑，最小修正，**不增删知识点、不臆造**；拿不准保留并标 `〔?〕`。
- **分批写**：按讲/半讲分批，每块 8–15 段写 `polished/parts/<date>_{all,h1,h2}_NN.md`（只含整理后的 `[HH:MM:SS] text` 行，一行对应一段；大讲拆 h1/h2 并接续编号）；每讲写 `polished/<date>*.fixes.md`（主要修正 + 仍存疑）。
- **合并校验**：`assemble_polished.py` 核对全部讲次时间戳序列与原文完全一致、段数不变（ALL OK）；字符比在合理区间（如 0.95–1.2）、BAD 误听模式命中为 0；产出 `课程讲解_整理版.md`、`修订记录.md`、`_verify.json`、`polished/总览.md`。**改任何 part 后重跑 assemble 保持一致**。
- **`〔?〕` 三轮模板**（详见 `transcript-pipeline.md` §6）：
  1. 从整理版抽取含 `〔?〕` 项 → `uncertain/items.json`；按讲序分 `batchN_in.{json,md}`（含整理前后文本、前后段）；
  2. 分批判定写 `batchN_out.json`（`id, verdict: resolved|keep, new_text(完整段落不含时间戳), note`；同段多标记给同一份 new_text）；`apply_uncertain.py` 用整行 `[ts] old`→`[ts] new` 同时替换整理版与对应 `parts` 文件，备份 `_before_*`，重跑 assemble 验证；
  3. 对 keep 再重听（两模式+多 prompt）+ 关键帧幻灯片/笔记/资料核实后回填；剩余带猜测括注/整理者旁注同样清理 → 正文 `〔〕` 计数 **0**；全部备份在 `uncertain/_before_*`。
- 归档（可选）：整理版可移至笔记库（如 `<vault>/<课程目录>/课程讲解（整理版）.md`，任意 Markdown 笔记库）——无 wikilink/图片/相对链接可直接渲染（`$...$` 公式）；移动后在 `polished/总览.md` 注记新路径。

## Stage 5 · 关键帧（keyframes4.js，只解码 I 帧）

```bash
node scripts/kf4_all.js          # POOL=3 并行处理 REPLAY_DIR 全部 mp4（已有 frames.json 的跳过）
# 单讲：node scripts/keyframes4.js <video.mp4> <outdir> [thr=6.0] [maxgap=75] [mindt=13]
```
- 只解 I 帧（`-skip_frame nokey`）比全帧快很多（I 帧间隔数秒）。
- 单次 `-filter_complex split` 同时出 32×18 gray thumb（rawvideo→stdout；pts 从 showinfo stderr 逐行解析）与 1280px 候选 jpg；按 thumb diff 选帧：`diff≥6.0 或 间隔≥75s`，且 `间隔≥13s 或 diff≥12` → 保留帧 `k_%04d.jpg` + `frames.json`（`[{idx,t,diff,file}]`）。
- `-fps_mode passthrough` 必须加（默认 CFR 会补帧成假数据）。产物 `$WORK_DIR/lectures/<date>/frames/`。

## Stage 6 · 板书快照（board_extract.js）

先判断哪些讲次是**黑板授课**（联系表通览/抽看；纯 PPT/录屏/讲座跳过）。然后：

```bash
MIN_CHALK=0.095 DIFF_KEEP=4.5 GAP_KEEP=110 MIN_GAP=30 BIG_DIFF=12 \
  node scripts/board_extract.js <date> [<date> ...]
node scripts/board_index.js      # 各讲 index.md 与 板书/总览.md
```
- 7 张样本帧绿板分布自动求 `y0,h` → 每关键帧 `-ss t` 从原视频 `crop=1920:h:0:y0`（`-frames:v 1`）。
- 过滤：chalk 占比 ≥ `MIN_CHALK`；与上一保留帧 thumb diff ≥ `DIFF_KEEP` 且间隔 ≥ `MIN_GAP`（或 diff ≥ `BIG_DIFF` 破最小间隔）。个别讲按需微调 `MIN_CHALK`/crop。
- 产物：`$OUT_DIR/板书/<date>/b_<NNN>_<HH-MM-SS>.jpg` + `manifest.json`（含 `crop:{y0,h}`）+ `index.md`。

## Stage 7 · 板书精编 + 覆盖审计

**7a 精编**（`$OUT_DIR/板书_精编/<date>/`）：`sheet_from.js`（4×3 联系表）通览 → 排除空白/近空白 → 合并「内容互相包含」（A⊂B 删 A 留 B；同内容遮挡取清晰者；擦改重写不算包含）→ `tightcrop.js src dst 28 0.3` 紧裁（**逐张 Read 核对不切字**，切了加大 margin 或回退）→ `r_001_<time>.jpg` + `index.md` + `manifest.json`。
**7b 覆盖审计**：`node scripts/gaps.js <date>` 给建议时刻 → `node scripts/grab_board.js <date> HH:MM:SS out.jpg` 取原视频黑板帧 → 通览判断是否被某 `r_*` 包含；成块缺漏回补 `s_001_<time>.jpg`（在 index 追加「覆盖检查补充」）；抽查被排除 `b_*` 验证；写 `coverage.md`。校验：原快照数=保留+排除。

## Stage 8 · 板书去遮挡（可选；时域中值，`scripts/deocc.py`）

```bash
"$PY" scripts/deocc.py <date> [--apply] [--step 8] [--min-frames 8] [--max-win 1800]
```
- 对每个 `r_*` 在「内容时代窗口」`[t_i, 下一 r_*/s_* 时间)`（≤ max-win）内按 `fps=1/step` 采样（裁黑板区）；与目标 `b_*` 算 160×40 灰度缩略图差 `d`：`min_d>10` 跳过；`p90−p10<1.5` 或 `median≤6` 用整窗帧；否则 `d ≤ min_d+max(2.0,0.5·min_d)`；选帧 <8 跳过；≤120 帧等间隔；逐像素中值 → `去遮挡/<date>/<label>_clean.jpg`；`--apply` 用干净整板替换 `板书_精编/<date>/<r_file>`，原图备份 `orig/<r_file>`；写 `report.json`（`min_d/thr/n_used/ghost_frac/sel_time/replaced`）。
- **核验（宁严勿松）**：逐张比 `orig/` 与当前精编图 `r_*`：无人物残留 + 内容同一时刻一致（不缺字/不多字/无 ghosting/不错位，且符合 index 描述）；对齐后残差（允许 1 px；推拉板整体小幅位移（数 px）且内容一致可 △）+ 新增/缺失笔画簇 + 目视；`✔` 保留 / `△` 保留但注瑕疵 / `✘` 回滚 `cp orig/<file> 板书_精编/<date>/<file>`（`cmp` 校验）。每讲 `check.md`，汇总 `去遮挡/总览.md`。
- 未替换/跳过的精编图保持原样；去遮挡缓存 `WORK_DIR/occ_frames/` 可删；**改精编图后必须重跑 PDF**。详见 `references/deocclusion.md`。

## Stage 9 · 按实际黑板块数分块（`scripts/block_split.js`）

**块数与各块边界以该讲实际回放画面为准**：先通览关键帧联系表/回放画面，确认黑板在实际视频中由几块板面组成、每块边界在哪（每讲可不同：单整板、左右分栏、上下推拉、多块拼接等）；**不预设固定块数/网格**。

- 把该讲实际块布局写入 `$OUT_DIR/板书_精编/<date>/blocks.json`：
  ```json
  {"blocks":[{"id":"B1","box":[0,0,0.5,1]},{"id":"B2","box":[0.5,0,1,1]}]}
  ```
  `box=[x,y,w,h]` 为相对每张精编整板图的归一化坐标（0–1）；实际为规则网格时也可写 `{"cols":C,"rows":R}`；单块整板讲次可不写（默认整板作为 1 块 `B1`）。
- 运行 `node scripts/block_split.js <date> [layout.json]`：按实际块数把每张精编图裁成对应块（`$OUT_DIR/板书_分块/<date>/<label>__<block>_<time>.jpg` + `manifest.json`）；逐块核对无漏块/重块、块号/时间与 index 一致；单块整板讲次保持整板。
- 分块只按实际黑板结构裁切，不改动内容；后续 PDF 以分块图为单元（每页 2 张）。

## Stage 10 · 纯图片 PDF + 归档

```bash
cd <pdfgen dir> && npm init -y && npm i puppeteer-core   # 只需一次
node scripts/build_img_pdf.js [out.pdf]
```
- 读 `$OUT_DIR/板书_分块/<date>/`（若该讲已按实际块数分块）否则读 `$OUT_DIR/板书_精编/<date>/` 下的 `r_*.jpg`、`s_*.jpg`（按讲次日期升序、时间升序）→ HTML：A4 横向 297×210 mm，`.pg` 每页 flex 竖排 2 图（宽 287 mm、超高按 200 mm 等比缩），边距 5 mm/间距 2.5 mm，`break-after:page`；`page.pdf({format:'A4', landscape:true, printBackground:true, displayHeaderFooter:false, margin:0, preferCSSPageSize:true})`；无任何文字/封面/目录/页码。
- 校验：`/Type /Page`=页数、`/Subtype /Image`=图片数、`MediaBox [0 0 841.92 594.96]`、`pdftotext … | tr -d '[:space:]\f' | wc -c`=0；带图注版另存 `_带图注.pdf`（纵向，封面+目录+分讲分节+每图 时间/内容 图注，`displayHeaderFooter:true` + pageNumber/totalPages）。
- **修改任何精编图/分块图（去遮挡/回滚/分块）或 manifest 后必须重建并复验**；同步更新 `总览.md`、`板书_精编/总览.md`、`板书_分块/总览.md` 统计。
- 归档：整理版文稿可移入笔记库（见 Stage 4）；板书 PDF 保持 `OUT_DIR/` 下；必要时在总览中记录归档位置。

## 常见坑速查

- **系统盘满**：pku3b 分片 / uv cache / pip tmp 默认写系统盘 → 全指向大容量目录（`CACHE_DIR`、`TMP/TEMP`、`UV_CACHE_DIR`），避免写入失败。
- **中文文件名**：bash `ls *.mp4 | while read f` 会截断 → 用 Node 或 `for f in *.mp4`；图片读写用 `np.fromfile + cv2.imdecode` / `cv2.imencode(...)[1].tofile()`。
- **音频**：转写偏短先查截断/音轨静音（`volumedetect` 的 mean_volume 极低 = 静音；静音段重跑无用，只能靠幻灯片/关键帧）。
- **重听切片段**：短片段建议用 `-i video -ss start -t dur` 定位并留 ±5 s 余量；prompt 包含目标原句可能令模型跳过（截断），换不含原句的提示或关闭 prompt 对照。
- **回填**：只删「中点落在窗内」的原 segments（overlap 判定会误删邻段 → 窗外内容丢失）；新段裁到 [R0,R1]；重写 json/txt/srt 并同步 raw；备份后校验（窗外原段与备份一致）。
- **幻觉/误听**：明显重复、无意义或脱离上下文的幻觉句直接删或按上下文修；同音/近音误听以板书、笔记、术语表与上下文为准；低密度长段多为课间/思考静默。
- **整理版/存疑**：一行对应一段并保留 `[ts]`；改 part 必重跑 assemble；替换行要同时在 `课程讲解_整理版.md` 与对应 `parts` 文件中做整行替换；先备份；`〔?〕` 清零前不要交付。
- **去遮挡**：窗口内容必须一致（换板/擦改/长窗口 → 后一状态或丢字）；`ghost_frac` 仅参考；逐张目视+对齐残差；有疑点回滚 `orig/`；改精编图后重建 PDF。
- **分块**：块数与块边界按**实际回放中的黑板块数**确定（每讲可能不同，见 Stage 9 `blocks.json`），不要套用固定行列；单块整板不切分；改分块布局后重跑 `block_split.js` 并重建 PDF。
- **ffmpeg 滤镜/引号**：命令行转义复杂时改用简单滤镜（如 `drawgrid`）或把命令写入脚本文件。
- **无 GPU**：全流程可纯 CPU 跑（转写/重听用 faster-whisper `--device cpu --compute int8`，不装 nvidia/CUDA 依赖、不加 `--batched`）；先 `--max-seconds 60` 试速，必要时减小模型或只转重点讲次。
- **批处理**：联系表通览→疑点读原图；「拿不准包含就都留、拿不准裁剪切字就回退」；每批立即写盘；改动后跑程序校验（数量守恒、txt↔json↔srt、PDF 计数）；`occ_frames` 等缓存跑完即删。

## Bundled resources

- `scripts/download_replays.sh` — pku3b 批量下载 + 清分片 + 清 cache
- `scripts/audio_extract.js` — mp4 → 16k mp3
- `scripts/transcribe.py` — faster-whisper 转写（CUDA / CPU，可选 batched）
- `scripts/splice_transcript.py` — **重听结果回填 transcript**（json/txt/srt/raw；中点规则+备份+校验）
- `scripts/kf4_all.js`, `scripts/keyframes4.js` — I 帧关键帧抽取（pool runner / 单讲）
- `scripts/board_extract.js`, `scripts/board_index.js` — 板书快照抽取 + index/总览
- `scripts/tightcrop.js`, `scripts/sheet_from.js` — 内容紧裁 / 联系表
- `scripts/gaps.js`, `scripts/grab_board.js` — 覆盖审计采样点 / 从原视频取黑板区帧
- `scripts/deocc.py` — **时域中值去遮挡**（Stage 8 可选，读写精编整板图）
- `scripts/block_split.js` — **按实际回放中的黑板块数分块**（Stage 9，读取每讲 `blocks.json` 布局）
- `scripts/build_img_pdf.js` — 横向纯图片 PDF（A4 landscape，2 图/页，优先读分块图）
- `references/pku3b.md` — pku3b 部署（cargo/官方脚本/release、完整版 ffmpeg）、`init`/OTP/配置/缓存、`video list|download` 用法、FAQ
- `references/pipeline-parameters.md` — 参数表、目录布局、环境坑
- `references/transcript-pipeline.md` — 转写核查/重听回填、6 类分类、课程讲解整理版、`〔?〕` 存疑处理流程
- `references/deocclusion.md` — 去遮挡算法、核验 SOP与注意事项
