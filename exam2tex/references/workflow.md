# 完整流程与 IR 规范

## 0. 环境准备

- Python ≥ 3.10，安装依赖：

```bash
pip install -r <skill>/scripts/requirements.txt
# 或：uv pip install pymupdf pillow pyyaml jinja2 pypandoc-binary
```

- TeX Live（XeLaTeX + ctex；模板需 `geometry`、`amsmath`、`amssymb`、`booktabs`、`enumitem`、`tasks`、`changepage`、`fancyhdr`、`pgfkeys`、`graphicx`、`fancyvrb`、`tikz`）
- Word（可选）：仅把旧版二进制 `.doc` 转 `.docx` 时需要（Windows + `scripts/doc2docx.ps1`）
- 让 Python 找到本 skill 的包：

```bash
export PYTHONPATH="<skill>/scripts${PYTHONPATH:+:$PYTHONPATH}"   # Windows PowerShell: $env:PYTHONPATH="<skill>\scripts"
export XELATEX="/path/to/xelatex"   # 若 xelatex 已在 PATH 中可省略
python -m exam2tex --help
```

## 1. 流程总览

```
试卷集
  │
  ├─① scan     按魔数+探针+文件名线索盘点 → inventory.md / inventory.json
  │
  ├─② extract  源文件归一化 + 机器初稿
  │    ├─ Word: docx / 改名 docx / 旧 .doc（Word COM）→ pandoc → source.md、clean.md、media/
  │    ├─ PDF:  文字层 → PyMuPDF 逐行抽取（等宽+缩进判代码行）；扫描版 → 200dpi PNG
  │    └─ 图片: EXIF 转正 → page.png；--crop/--mask 裁图去杂迹
  │
  ├─③ 结构化   依据初稿/页面图 编写 exam.yaml（IR）：切题、配分、公式、
  │            小问、图片/tikz 重绘
  ├─④ render   校验 IR → exam-paper.cls → exam.tex/pdf（若含答案 → exam-answers.cls → answers.tex/pdf）
  └─⑤ compile  XeLaTeX ×2 → exam.pdf + build.log + render.json；抽检 PDF
```

唯一版式：**统一模板试卷**（`assets/exam-paper/exam-paper.cls`，版面文字默认黑色；插图可保留原图颜色标记）。卷头只保留标题（由 `year/term/course/exam_type` 拼出）及有值时的“考试时间/总分”；题目全卷连续编号 `1. 【x 分】`；不渲染 `meta.notes/scope/status/source_file`、大题标题/说明、图片 caption。答案不写入试卷：`solution` 中的内容经答案模板 `exam-answers.cls` 整理输出为 `answers.tex` / `answers.pdf`。答案中的图示可在 `solution` 中直接使用 `tikzpicture`（模板已加载 TikZ/xcolor）。

## 2. 命令速查

```bash
# 盘点：--container 的一级分组视作试卷分组；--unit "路径|分组名|来源群" 指定单个位置
python -m exam2tex scan --container "/path/to/往年题=来源群" \
    --unit "/path/to/ICS/往年题|ICS|补充试卷" --out out/inventory

# 探测伪装扩展名/文字层/OMML 等
python -m exam2tex probe "/path/to/file" [--json]

# 归一化与机器初稿（输出 manifest.json）
python -m exam2tex extract "/path/to/file.docx" --out work/case/raw
python -m exam2tex extract "/path/to/file.pdf"  --out work/case/raw --dpi 200
python -m exam2tex extract "/path/to/photo.jpg" --out work/case/raw \
    --crop "fig1:980,1715,1465,1925" --mask "fig1:140,2440,220,2520" \
    --asset-dir work/case/assets

# IR → 统一模板 TeX → PDF（--no-compile 只生成 tex）
python -m exam2tex render work/case/exam.yaml --out work/case

# 单独编译已有 tex
python -m exam2tex compile work/case/exam.tex
```

## 3. IR（`exam.yaml`，schema `exam2tex-ir/1`）

```yaml
schema: exam2tex-ir/1
meta:
  id: word_junli_2023
  course: 军事理论
  year: "2023"                 # 4 位年份 + term 可自动拼学年；也支持 "2023--2024"
  term: 秋季                    # 秋季/春季 → 自动推导学年
  exam_type: 期末               # 期中/期末 自动补“考试”；其他文本原样
  duration: null               # 有值才在标题下显示“考试时间：…”
  total_score: "100 分"        # 有值才显示“总分：…”
  source_file: "source.a"      # 只保留文件名，不写本机路径
  source_format: word
  scope: …                     # 不渲染
  status: …                    # 不渲染
  notes: [ … ]                 # 不渲染
sections:
  - title: 一、简答题          # 仅作 IR 分组，不渲染标题
    instruction: ""            # 不渲染
    start: 1
    items:                     # 有序：question 或 context
      - type: question
        score: 5               # 数字 → 【5 分】；null/"" → 仅显示题号
        blocks: [...]
      - type: context          # 无编号共享材料/过渡段落
        title: 共享材料        # 可省略；有则加粗显示
        blocks: [...]
    solution: |                # 节级答案；渲染时为独立 answers.tex/pdf
      …
```

### blocks 类型（全部按统一模板样式渲染；版面文字默认黑色，插图可保留原图颜色）

| type | 字段 | 渲染为 |
|---|---|---|
| `text` | `tex`（LaTeX 正文，可含 `$...$`、`\[...\]`、`\\` 换行） | 段落 + `\par` |
| `image` | `path`、`width`(0–1，默认 0.6)、`caption`（不显示） | `\examfigure[width]{path}{}` |
| `tikz` | `code`（`tikzpicture` 环境）、`width`(可选，行宽比例) | 居中；给定 `width` 时等比 `\resizebox` |
| `code` | `content`、`lang` | `examcode` 等宽代码块（细黑框线） |
| `choices` | `items`（TeX 列表）、`columns`(默认 4) | `tasks` 选项 A/B/C… |
| `subquestions` | `items`、`label`(默认 `(\arabic*)`，可 `(\roman*)`) | 嵌套 enumerate |
| `table` | `tex`（`tabular` 内容，通常 booktabs） | `examtable` 居中 |
| `note` | `tex` | 普通小字（黑色） |
| `tex` | `tex` | 原样输出（复杂布局/自定义 TikZ 环境） |
| `solution` | `tex` | 不写入试卷；整理到独立 `answers.tex` / `answers.pdf` |

校验规则（`render` 自动检查）：schema 必须为 `exam2tex-ir/1`；`meta.course` 与 `sections` 非空；每节有 `title`；`image` 的 `path` 存在（相对 `exam.yaml` 所在位置）；`tikz` 必须有 `code`；`code` 有 `content`；`text/table/solution/note/tex` 有 `tex`。

### 常用宏/环境速查（exam-paper.cls）

| 宏/环境 | 用途 |
|---|---|
| `examquestion{分值}` | 自动连续编号，题号行 `1. 【x 分】`；`{}` 留空只显示题号；整题不跨页拆分 |
| `choices[列数]` + `\task` | 选项 A/B/C…，左缩进 2em |
| `subquestions[(label)]` | 小问 |
| `\answerbox` | 句末作答括号 `（　　）` |
| `\blank[宽度]` | 填空横线；`\blank[⑥]` 等标号会被渲染器自动转为带标号横线 |
| `\answerspace{高度}` | 简答题纯白留空（无边框/提示字） |
| `\code{...}` | 行内等宽代码 |
| `examcode` 环境 | 代码块（`fancyvrb` 细黑框线，支持中文注释） |
| `examtable` 环境 | 居中表格容器 |
| `\examfigure[width]{path}{caption}` | 居中插图（IR 渲染时不显示 caption） |
| `tikz` block | 居中 TikZ 图；可选 `width` 等比缩放 |

## 4. 各环节要点

### 4.1 scan / probe

- 永远按**文件头魔数**判定真实格式，不信任扩展名：`.a/.wjf/.dus/.hhd` 可能是 docx；`.doc` 可能是纯文本；`.docx` 可能是旧 doc。
- 统计 PDF 文字层（字符数/有文字页占比）、docx 的 OMML/媒体/表格/高亮数量、图片尺寸与 EXIF。
- 文件名线索只做提示（年份、学期、含/无答案、回忆版、统考），最终以内容为准。

### 4.2 Word 抽取

1. 原样 `.docx` 直接交给 pandoc；改名 docx 复制为 `_normalized.docx`；旧 `.doc` 先复制为纯 ASCII 临时名，再走 `scripts/doc2docx.ps1`（Word COM）。
2. `pandoc -f docx -t markdown+tex_math_dollars-smart --wrap=none --extract-media=...`：OMML 公式→`$...$`/math 代码块；图片导出到 `media/`（路径自动改写为相对路径）；高亮/下划线保留在 `source.md`，`clean.md` 去掉 `.mark/.underline` 标记仅留文本。
3. 结构化时：高亮/独立答案/题后解析等答案内容整理进 `solution`（题内块或节级），渲染后经 `exam-answers.cls` 输出为独立 `answers.tex` / `answers.pdf`，不混入试卷；原题无答案时，先询问用户是否需要模型生成解答，同意后再生成并写入 `solution`；解答需要图示时可用 TikZ 绘图（`tikzpicture`，保留原图彩色标记）；表格/长公式逐项核对；多节试卷可只取一节做测试并注明 `scope`（不渲染）。

### 4.3 PDF 抽取

- **有文字层**：PyMuPDF 逐行读取；代码行判定 = 等宽字体占比 ≥ 0.65 且（相对页左边缩进 > 8pt 或 行尾 `; { }` 或行首 `# // /* *` 或含 `printf(`）。原因：有些 PDF 所有 ASCII（含 A./B. 选项）都用 Courier，必须结合缩进/句法避免把选项当代码。
- **无文字层（扫描/照片）**：渲染 200 dpi PNG 到 `raw/pages/`，用视觉转写（VLM/人工）写入 IR；公式密集时逐题放大核对上下标、符号、正负号、积分/求和限。
- 卷头答题纸、考场纪律、页码、考生信息栏属于噪声，默认不纳入 IR。

### 4.4 图片抽取

- `Pillow EXIF 转正` → `page.png`；`--crop name:x0,y0,x1,y1` 按原图像素坐标裁剪示意图/表格；`--mask name:x0,y0,x1,y1` 用邻域中位色抹去手写题号/杂迹（只作用于对应裁剪图）。
- 印刷体/手写照片：VLM 或人工转写；手写内容准确率有限，转换完成后请提示用户自行核对题目、公式与符号。
- 裁剪图优先重绘为 TikZ（见 `figure-redraw.md`）；保留原裁剪图用于对照与溯源。

### 4.5 编译与校验

- `compile.py` 定位 `xelatex`：优先环境变量 `XELATEX`，否则查 `PATH`；都没有则报错并提示安装 TeX Live / 设置 `XELATEX`。
- 每个编译任务在输出位置下创建 `._textmp` 并设为子进程 `TEMP/TMP`（部分环境系统临时路径不可写会导致 xdvipdfmx 崩溃）；结束后清理。
- 连续编译两遍；保留 `build.log`；清理 `.aux/.out/.toc/.log`。
- 排版质检：缺字（`Missing character`）、`Overfull`、图片缺失、公式溢出、跨页断裂；必要时在 IR 内用 `\\` 强制换行、缩短选项或调整列数。

### 4.6 兼容与容错

- **Word COM 在受限沙箱中可能挂起**：先由正常终端运行 `scripts/doc2docx.ps1 -Source x.doc -Dest out/raw/normalized/_normalized.docx`；`extract` 发现已有 `_normalized.docx` 且不旧于源文件时会自动复用，不再启动 Word。
- **TeX 字体**：`exam-paper.cls` 使用 `ctexart` 的 `fontset=fandol`（FandolSong 宋体，跨平台可用），已把 ①–⑩ 等带圈字符归入 CJK 字符类。
- **敏感信息**：`meta.source_file` 仅保留文件名；公开分发时清理 `manifest.json` / `render.json` 中的本机路径。
