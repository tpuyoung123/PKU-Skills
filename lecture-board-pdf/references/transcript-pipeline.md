# transcript-pipeline.md — 转写核查回填、6 类分类、课程讲解整理与存疑处理

> 转写文本阶段的通用流程（可迁移到任意课程；目录默认 `WORK_DIR/lectures`、`OUT_DIR` 下新增 `transcript_check/`、`transcript_class/`）。
> 原则：**每一步都落盘 + 程序校验 + 保留备份**；任何修改前先复制原件。

## 0. 目录布局（新增部分）

```
OUT_DIR/transcript_check/            # 转写逻辑核查
  <date>.md                          # 每讲检查报告（高/中/低问题表、最值得重听时间窗）
  _SOP.md                            # 检查规范
  总览.md                            # 汇总统计 + 系统性问题 + 高优先级清单
  _relisten.md / _relisten_results.json  # 音频重转核实
  _backfill.md                       # 回填记录；_before_backfill/<date>/ 备份
  _before_<tag>/                     # 后续单独补丁的备份
OUT_DIR/transcript_class/            # 分类与整理
  candidates/<date>.txt              # 关键词/低密度候选段（提示用）
  <date>.json                        # 分类结果（rows: idx/cat/sub/note + summary）
  segments.csv / segments.json       # 全部段（date,idx,hms,t0,t1,dur,cat,sub,note,text）
  <date>.classified.txt              # 每行 [HH:MM:SS] [cat_sub] text
  总览.md、作业计划与事务提取.md、课程讲解.md、其他内容.md
  _polish_SOP.md、polish_in/<date>.md
  polished/parts/<date>_{all,h1,h2}_NN.md   # 分批整理输出
  polished/<date>*.fixes.md、polished/修订记录.md、polished/总览.md
  uncertain/items.json、batchN_in.{json,md}、batchN_out.json
  uncertain/keep_relisten.*、keep*_fixes.*、bracket*_fixes.*、处理记录.md
  uncertain/_before_* 备份（整理版与 parts 各自备份）
  transcript_class 最终：总览.md、课程讲解_整理版.md（可迁至笔记库）
```

## 1. 转写核查（问题发现）

**五类问题**：① 句子残缺/断裂（极短无实义段、缺主谓宾）；② 同音/近音误识别致语义反转或关键信息错（术语、定理名、数字、常数、不等式方向、上下标）；③ 衔接/指代错乱、重复循环、Whisper 幻觉；④ 疑似丢内容（段时长 ≥40 s 而正文 <60 字；**须区分课间休息/整段静默与思考静默——重听可确认，勿直接判丢失**）；⑤ 段界错乱（句尾/下句首重叠）。

- 输出每讲 `<date>.md`：标题行写 `检查 segments、结论（高/中/低计数）、备注（休息/静默判断）`，表格列 `# | 时间 | 原文片段 | 问题类型 | 说明/可能原意 | 严重度 | 建议（重听 HH:MM:SS–HH:MM:SS）`。高=影响关键信息（通知/定理/常数），中=讲解逻辑断裂，低=小瑕疵。
- 典型问题：术语/定理名/人名/课程名/符号/不等式方向/上下标/常数等误听，以及重复循环与无意义幻觉句。
- **转写偏短先查音频**：视频音轨若在某时刻后为恒定底噪（`ffmpeg -ss T -t 20 -i video -vn -af volumedetect -f null -`，mean_volume 极低/无语音），则该段无语音可转，**不是 ASR 丢失**，只能靠幻灯片/关键帧；不要反复重跑。转写止于课间处或 duration 偏短时先查音频。

## 2. 重听核实（返工证据）

1. 对每个高/中优先级时间窗，从**原视频**切片：`-ss (ts−4s) -t (dur+10s)` → 16k mono wav（短片段建议 `-i video -ss start -t dur` 输出定位更准，仍留 ±5 s 余量）。
2. faster-whisper large-v3-turbo，`compute_type=float16`（无 GPU 时 `device=cpu, compute_type=int8`），`beam_size=5`，`language=zh`，`condition_on_previous_text=False`，`temperature=[0.0,0.2,0.4]`，`initial_prompt` 塞入**本讲术语表 + 常见误听候选**（长 prompt 若包含目标原句会让模型跳过重复，那种情况改用不含原句的短提示）。
3. **每种窗跑两遍**：`vad_filter=True` 与 `False` 对照；对比结果判定：✅ 重转补齐/修正 / ⚠ 重转仍误听但可按板书/笔记/幻灯片确定原意 / ❌ 需人工再对照。
4. 对关键通知段（如考试/作业说明）可单独切片重转回填；重听仍误听的个别词按语义/上下文修正并记录。

## 3. 回填 transcript（`scripts/splice_transcript.py`）

```bash
python scripts/splice_transcript.py <lectures_root> <windows.json> [--apply] [--tag splice] \
       [--raw-dir <OUT_DIR/raw>] [--tol 0.5] [--backup-root DIR]
```
- `windows.json`：`[{"date","label","window":["HH:MM:SS","HH:MM:SS"],"segments":[{"t0":绝对秒,"t1":绝对秒,"text":"…"}]}]`。
- **只删「中点落在 window±0.5s 内」的原 segments**（不要用时间重叠判断：原时间戳有小数，边界上会误删前一段导致窗外内容丢失）；新段取中点落在 `[R0−2,R1+2]` 者并裁剪到 `[R0,R1]`，空/过短丢弃；替换后按 `t0` 排序。
- 重写 `transcript.json`、`transcript.txt`（`[HH:MM:SS] text`）、`transcript.srt`（`HH:MM:SS,mmm --> ...`）；若 `OUT_DIR/raw/<date>.transcript.{txt,srt}` 存在则同步（缺失日期自动跳过）。
- 首次 `--apply` 自动备份到 `<lectures_root>/_before_<tag>/<date>/`（已存在不覆盖）。
- 重听仍误听的个别词可在该段重转后做词级替换（记录依据）；该段分类/整理索引随后要同步平移（见下）。
- 回填后必检：JSON 可解析/按 t0 有序/无空段；txt 与 json 逐段对齐；srt 条数=段数；`raw` 副本与工作副本一致；窗外原段与备份逐条比对缺 0；总段数变化=删+插。

## 4. 文本分类（6 类）

**类别（顶层 cat）**：
| 类别 | 说明 |
|---|---|
| 讲解 | 默认（不列）：定义/定理/证明/推导/算法/例题/直觉/知识性问答/学术讨论 |
| 互动思考 | 教学环节但不含具体知识：想一想/举手/有没有问题/听懂了吗/思考静默/简短应答 |
| 作业计划 | 作业与 Term Project 布置、选题、组队、deadline、提交、评审、答疑、token 说明 |
| 考试考核 | 考试形式（开卷/闭卷等）、成绩构成、考核方式、往年题/范围、成绩观 |
| 课程事务 | 排课/代讲/客座讲座安排、推荐资源、补退选、录播拍摄、建群、下次课预告 |
| 其他 | 课间休息、寒暄、下课、设备杂音、无关闲聊 |

流程：生成 `candidates/<date>.txt`（关键词/低密度/超长段提示）→ 逐讲通读分段 → 只把**非讲解**段写入 `<date>.json`：
```json
{"date":"YYYY-MM-DD","n_segments":"<该讲实际段数>",
 "rows":[{"idx":"<段序号>","cat":"<非讲解类别>","sub":"<子类>","note":"…"}],
 "summary":{"作业计划":"…","考试考核":"…","课程事务":"…"}}
```
（`idx` 0-based，对应 `transcript.txt` 第 idx+1 行；同段双类取主类、note 记次要；行尾泛泛的「有没有问题」不单列；混合段按主体意图归类；`n_segments` 填该讲实际段数；`rows` 只列非「讲解」段）。
合并脚本产出：`segments.csv`/`segments.json`、`<date>.classified.txt`（`[HH:MM:SS] [cat_sub] text`）、`总览.md`（类别定义/总体统计/逐讲统计/作业考试事务全文/互动其他索引/摘要）、`作业计划与事务提取.md`、`课程讲解.md`（只含讲解；连续讲解段合并为 ≤~280 字的段落，每段前 `[HH:MM:SS]`）、`其他内容.md`（五类按类别→讲次列出，合并同 sub 连续段，带 note）。

## 5. 课程讲解整理（polish）→ `课程讲解_整理版.md`

**整理规则**：加合适中文标点与断句；删口头禅/重复/明显幻觉；修复听写错误词汇（术语、人名、课程名、符号公式、数字/不等式方向/上下标）；再查逻辑做最小修正（只补连接词/纠明显错接，**不增删知识点、不臆造**）；不可确定的保留原文并加 `〔?〕` 写入 fixes。

- **输入**：`polish_in/<date>.md`（由 `课程讲解.md` 按讲切出，`[HH:MM:SS] 原文`，一行一段；**不改时间戳、不改段数/顺序**）。
- **分批写**：按讲/半讲分批；每块 8–15 段写 `polished/parts/<date>_{all,h1,h2}_NN.md`（每行 `[HH:MM:SS] 整理后文本`，part 内不要标题说明；大讲拆 h1/h2）。每讲完成写 `polished/<date>*.fixes.md`（主要修正按术语/断句/逻辑列代表性条目 + 仍存疑）。
- **合并校验**：`assemble_polished.py`（读 `polish_in`、`polished/parts`、fixes）逐讲核对 **时间戳序列与原文完全一致、段数不变**；统计字符比应在合理范围（如 0.95–1.2，异常段落需复查）、BAD 误听模式计数须为 0（清单见 reference/脚本），生成 `课程讲解_整理版.md`、`修订记录.md`、`_verify.json`、`总览.md`。
- **整理版正文无残留 `〔?〕`**时完成；原 `课程讲解.md` 与 `polish_in/` 保留可追溯；改完 parts 必须重跑 assemble 保持一致（原文件各自备份）。

## 6. 存疑标记 `〔?〕` 的处理模板

1. **抽取**：从整理版每讲段落提取含 `〔?〕` 项 → `uncertain/items.json`（id=M001…、date、ts、para_text、prev/next、raw_text 来自整理前 `课程讲解.md`）；按讲序切批 `batchN_in.{json,md}`。
2. **判定**：每批读上下文 + `polished/*fixes.md` + `modules/` + `lectures/` + 板书索引 + `transcript.json`（细时间戳）→ 输出 `batchN_out.json`：
   `{"batch":N,"results":[{"id":"M001","verdict":"resolved|keep","new_text":"<不含时间戳的完整段落>","note":"依据/置信度"}]}`
   - 允许同段多标记：同一 `date+ts` 的多个 id 给同一份 new_text；`new_text` 不得改动标记外内容；能删的停顿/碎片可删；`keep` 留空并写原因/猜测。
3. **回填**：`apply_uncertain.py` 通用规则：
   - 先用旧段整行 `[HH:MM:SS] old_para` 在整理版对应讲节内匹配替换 → 同一行也替换对应 `polished/parts/<date>_*.md` 里包含该旧行的文件（每处恰好 1 个 part）；
   - 冲突时优先不含 `〔?〕` 的 new_text；记录长度异常（>1.6×/0.4×）、未找到、冲突；备份 `_before_<tag>.md` 与 `_before_<tag>_parts/`；
   - 重跑 assemble 验证时间戳/段数一致；统计正文 `〔?〕` 剩余。
4. **keep 的第二轮**：对该段时间窗再做定向重听（`keep_relisten.*`，vad 两种+多 prompt；必要时看关键帧幻灯片/课程笔记/参考资料或专业资料）→ 形成新 `new_text` 回填；仍无法确定的保留并写清原因/置信度。
5. **第三轮（带猜测括注/旁注）**：去掉带问号的括注与整理者旁注，同样靠关键帧/重转/资料确定；无法确定则删去猜测内容并保留正文可确认部分。
- 要求：交付时整理版正文 `〔` 计数为 **0**；所有原文备份在 `uncertain/_before_*`。
- 归档：完整版 `课程讲解_整理版.md` 可移到笔记库（如 `<vault>/<课程目录>/课程讲解（整理版）.md`，任意 Markdown 笔记库）；无 wikilink/图片嵌入/相对链接即可直接渲染（`$...$` 行内公式）。移动后在 `polished/总览.md` 注记新路径。

## 7. 复核清单（每阶段收尾）

- [ ] `transcript.json` 有序/非空；`txt` 逐段一致；`srt` 条数一致；`raw/` 同步；窗外原段与备份一致。
- [ ] 分类：所有 `<date>.json` 均有；`rows` idx 唯一且在范围；`segments.csv` 无警告；`总览.md` 各类统计和=总段数。
- [ ] 整理：`assemble_polished.py` 打印 `ALL OK`；全部讲次段数/时间戳一致；BAD 模式=0；`〔`=0；`修订记录.md` 含全部 fixes。
- [ ] 改动精编图/分块图（去遮挡/裁切/分块）后重跑 PDF builder 并做页数/图片数/`pdftotext`=0 校验；文档记录处理结果。
