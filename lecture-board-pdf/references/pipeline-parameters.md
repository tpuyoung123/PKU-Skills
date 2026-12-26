# pipeline-parameters.md — 参数、目录布局与操作细节

> 汇总流水线各阶段的默认参数、目录约定与踩坑处理。**不写死任何绝对路径**：所有路径通过 `REPLAY_DIR / WORK_DIR / OUT_DIR` 等环境变量或占位符表示；换课程/换学期时把 env 指到新位置即可，数值参数可沿用作为起点。
> 相关参考：`pku3b.md`（部署/登录/下载）、`transcript-pipeline.md`（转写核查/分类/整理/存疑）、`deocclusion.md`（去遮挡）。

## 1. 目录布局（默认值）

```
$REPLAY_DIR/                                        ← 回放 mp4（文件名含 YYYY-MM-DD）
$WORK_DIR/                                          ← 中间产物
  audio/<…>.mp3                                    audio_extract.js 输出
  lectures/<date>/transcript.{json,txt,srt}        ASR 输出（json: segments[{t0,t1,text}]）
  lectures/<date>/frames/{k_*.jpg, frames.json}    keyframes4 输出
  occ_frames/<date>/f_*.jpg                        deocc.py 采样缓存（可删）
  board_tmp/、scripts/、pdfgen/{node_modules, build_img_pdf.js, imgbook.html}
$OUT_DIR/                                           ← 产物
  transcript_check/{<date>.md, 总览.md, _relisten.*, _backfill.md, _before_*…}
  transcript_class/{candidates/, <date>.json, segments.csv/json, <date>.classified.txt,
                    总览.md, 作业计划与事务提取.md, 课程讲解.md, 其他内容.md,
                    polish_in/, polished/{parts/, *.fixes.md, 修订记录.md, 总览.md},
                    uncertain/{items.json, batch*, keep*, bracket*, 处理记录.md, _before_*}}
  raw/<date>.transcript.{txt,srt}                  转写稿副本（可选）
  板书/<date>/b_*.jpg + manifest.json + index.md
  板书_精编/<date>/r_*.jpg、s_*.jpg + index.md + manifest.json + blocks.json + coverage.md
  板书_分块/<date>/<label>__<block>_<time>.jpg + manifest.json
  去遮挡/<date>/{<label>_clean.jpg, orig/<r_file>, report.json, check.md} + 总览.md
  <课程名>_<学期>_板书.pdf                           ← 纯图片 PDF
  <课程名>_<学期>_板书_带图注.pdf
  （整理版《课程讲解》定稿可归档到笔记库：`<vault>/<课程目录>/课程讲解（整理版）.md`）
```

## 2. 环境 / 安装要点

- **ffmpeg**：用完整版（放 PATH）。精简版 ffmpeg（缺 mp4/mpegts/hls 等组件）会让 pku3b 报 `execute ffmpeg: program not found` 或无法合并。新版 ffmpeg 已移除 `-vsync`，用 `-fps_mode vfr|passthrough`。
- **pku3b**：用带 `video` 子命令的新版（可用 `PKU3B=<path>` 指定；版本过旧可能无 `video` 子命令或登录失败）。`pku3b video list --all-term` 列 ID；下载**直连不走代理**。部署/登录/缓存/FAQ 详见 `pku3b.md`。
- **磁盘**：pku3b 分片/缓存/uv/pip 临时目录默认写系统盘，空间不足会报错 → 全指向大容量磁盘（`CACHE_DIR`、`TMP/TEMP`、`UV_CACHE_DIR`）；pku3b 成功后会留下 `video_download/<id>/`（≈2×）需清理；下载后整体删 cache。
- **faster-whisper（GPU 或纯 CPU）**：独立 venv（`<asr-venv>`，用 `ASR_PY` 指定）；`av` 需与 faster-whisper 版本匹配（解码/metadata 报错时检查版本）。
  - **GPU（CUDA）**：装 `faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12`；Windows 需让 CUDA DLL 可被找到（transcribe.py 已处理）；`--device cuda --compute float16`（或 `int8_float16`）；`--batched --batch-size 16`（显存不足降 batch）或改 `int8_float16`。
  - **无 GPU（纯 CPU）**：只装 `faster-whisper`（无需 nvidia-* / CUDA 库，Windows 的 DLL 目录逻辑会自动跳过）；`--device cpu --compute int8`（推荐，省内存）或 `float32`（**不要用 `float16`**）；不加 `--batched`（或极小 batch）；`--cpu-threads 0` 默认占满全部核，可显式指定核数限流；速度明显慢于 GPU，先 `--max-seconds 60` 试跑估时；时间/内存紧张可换更小模型（`--model medium`/`small`，精度下降）或只处理重点讲次；重听短窗同样用 `device=cpu, compute_type=int8`。
  - 模型缓存 `HF_HOME=<模型缓存目录>`。**音频是被截断还是音轨静音**：mp3 大小应与时长匹配；视频音轨静音用 `ffmpeg -ss T -t 20 -i video -vn -af volumedetect -f null -` 看 mean_volume（极低/无语音即静音）。
- **中文文件名**：bash 的 `ls *.mp4 | while read f` 可能截断 → 用 Node 脚本或 `for f in *.mp4`；Python 读写中文路径图片用 `np.fromfile + cv2.imdecode` / `cv2.imencode(...)[1].tofile()`。
- **批处理**：每完成一讲或一块立即写盘；每块用独立文件避免覆盖；上游产物就绪后再处理下游；长任务中断后已落盘结果不丢失。
- **路径约定**：skill 与脚本不写死绝对路径；所有路径通过 `REPLAY_DIR/WORK_DIR/OUT_DIR/CHROME_PATH/PKU3B/ASR_PY/HF_HOME` 等环境变量或 `<...>` 占位符给出，默认相对目录 `./replays` `./work` `./outputs`。

## 3. 关键参数表（可调 env）

| 阶段 | 脚本 | 参数（默认） |
|---|---|---|
| 音频 | audio_extract.js | 16k mono 48kbps mp3；`REPLAY_DIR` `WORK_DIR` |
| 转写 | transcribe.py | GPU：`--model large-v3-turbo --compute float16 --batched --batch-size 8 --device cuda`；CPU：`--model large-v3-turbo --device cpu --compute int8 [--cpu-threads N]`（不加 `--batched`）；`--max-seconds` 试跑；`--prompt "<课程术语表>"`（不传用通用提示） |
| 重听 | 参考 `transcript-pipeline.md` §2 | 片段 ±4–6 s；`vad_filter=True/False` 两模式；`beam=5`、`temperature=[0,.2,.4]`、`condition_on_previous_text=False`；无 GPU 时 `device=cpu, compute_type=int8` |
| 回填 | splice_transcript.py | 中点规则 ±0.5 s；新段中点∈[R0−2,R1+2] 并裁剪；失败段跳过；`--apply` 才写；备份 `_before_<tag>` |
| 关键帧 | keyframes4.js | `thr=6.0`、`maxgap=75`s、`mindt=13`s；输出 1280px jpg + 32×18 thumb；`kf4_all.js` POOL=3 |
| 板书快照 | board_extract.js | `MIN_CHALK=0.095`、`DIFF_KEEP=4.5`、`GAP_KEEP=110`、`MIN_GAP=30`、`BIG_DIFF=12`；crop=1920:h:0:y0；个别讲按需微调 |
| 精编 | tightcrop.js | `margin=28`、`minWfrac=0.30`；切字就加 margin 或回退 |
| 覆盖审计 | gaps.js / grab_board.js | `gaps.js <date> [step=420]`；`grab_board.js <date> HH:MM:SS out.jpg` |
| 去遮挡 | deocc.py | `--step 8 --min-frames 8 --max-win 1800`；窗口 `[t_i, 下一 r_*/s_*)`；min_d>10 skip；p90−p10<1.5 或 median≤6 用整窗；否则 d≤min_d+max(2,0.5·min_d)；≤120 帧；中值；`--apply` 替换精编 `r_*` 并备份 `orig/` |
| 分块 | block_split.js | 按该讲实际回放中的黑板块数/边界：`板书_精编/<date>/blocks.json`（归一化 `box:[x,y,w,h]` 块列表，或规则时 `cols/rows`；未配置=整板 1 块）；输出 `板书_分块/<date>/<label>__<block>_<time>.jpg` |
| PDF | build_img_pdf.js | 优先读 `板书_分块`，否则读 `板书_精编`；A4 横向；每页 2 图；宽 287 mm；可用高 200 mm；gap 2.5 mm；边距 5 mm；超高超比缩小；默认输出 `板书.pdf` |

## 4. 整理经验（去重 / 覆盖审计 / 顺序 / 去遮挡 / 文本）

- 先用联系表（`sheet_from.js`）通览全部候选再逐张核对疑点；修改任何数据后跑程序校验（数量守恒、缺口、txt↔json↔srt）。
- 覆盖审计：在保留帧之间时间空档抽原视频黑板帧，查「写了又擦且未被任何保留帧收录」的片段；成块缺漏回补 `s_*`。
- **去遮挡（deocc.py）**：不改变内容才是第一位的——长窗口/换板/擦改都会带入后一状态或丢字；任何疑点 `orig/` 回滚；改精编图后重建 PDF 并校验。
- **分块（block_split.js）**：**按实际回放中的黑板块数进行分块处理**——先在关键帧/联系表上看清该讲实际有几块板面及各块边界，写入 `blocks.json`；块数因讲而异，不固定行列；单块整板作为 1 块；核对块数、块号、时间与 index 一致，无漏块/重块。
- **文本阶段**（详见 `transcript-pipeline.md`）：转写核查只信证据；重听两模式；回填中点规则；分类 6 类默认讲解；整理版用 parts + assemble 校验（时间戳/段数/字符比/BAD 模式=0）；`〔?〕` 先批量判定再重听/幻灯片/资料核实。

## 5. PDF 生成细节

- 环境：`pdfgen/` 里 `npm init -y && npm install puppeteer-core`（用 `CHROME_PATH` 指定的浏览器可执行文件，无需下 Chromium）。
- 纯图片版：`build_img_pdf.js` 读各讲 `$OUT_DIR/板书_分块`（若有按实际黑板块数分块）否则 `$OUT_DIR/板书_精编`（`manifest.json` + `r_*/s_*` 图按日期与时间排序）→ HTML；`page.pdf({format:'A4', landscape:true, printBackground:true, displayHeaderFooter:false, margin:0, preferCSSPageSize:true})`；CSS `@page{size:297mm 210mm; margin:0}`、`.pg{width:297mm;height:210mm;padding:5mm;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2.5mm;break-after:page;overflow:hidden}`、`img{width:287mm;height:auto}`（放不下等比缩）。
- 校验：raw PDF 数 `/Type /Page`（应等于期望页数）与 `/Subtype /Image`（应等于图片数）；`pdftotext … | tr -d '[:space:]\f' | wc -c` 应为 0；`MediaBox [0 0 841.92 594.96]`=横向 A4；带图注版纵向（封面+目录+分讲分节+每图图注，页码居中）。
- 重建触发：**修改任何精编图/分块图（去遮挡/回滚/分块）或 manifest 后必须重跑 `build_img_pdf.js`（及可选带图注版）并复验**。

## 6. 其他产物（同流程顺带）

- `transcript_check/`：各讲检查报告 + `总览.md` + `_relisten.*` + `_backfill.md`。
- `transcript_class/`：分类/整理全套（见 `transcript-pipeline.md`）；最终 `课程讲解_整理版.md` 可归档到笔记库（如 `<vault>/<课程目录>/课程讲解（整理版）.md`；`polished/总览.md` 记录归档路径）。
- `lectures/<date>.md` 讲次笔记（模块标注）、`modules/Mx.md` 模块汇总、`raw/` 转写稿；以及由文本衍生的通知/考点等可选汇总文档。
- 若只要「板书 PDF」，可跳过文本阶段；若要「课程讲解文稿」，重点跑 Stage 1–4。
