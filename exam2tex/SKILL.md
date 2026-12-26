---
name: exam2tex
description: Convert exam papers in various formats (image, Word, PDF) into a unified LaTeX template. Use when the user wants to convert, transcribe, or normalize exam papers into a unified LaTeX template/PDF.
---

# exam2tex — 试卷转统一模板 LaTeX

## 概述

将各种格式的试卷（图片 / Word / PDF 等）抽取、结构化为 `exam.yaml`（IR），再渲染为统一模板的 LaTeX / PDF（`assets/exam-paper/exam-paper.cls`）。

## 资源位置

- `scripts/exam2tex/`：命令行包（`python -m exam2tex ...`），子命令 `scan / probe / extract / render / compile`
- `scripts/requirements.txt`：Python 依赖（pymupdf、pillow、pyyaml、jinja2、pypandoc-binary）
- `scripts/doc2docx.ps1`：旧版 `.doc` → `.docx`（Windows Word COM）
- `assets/tex/template.tex.j2`、`answers.tex.j2`：试卷模板与答案模板的 Jinja2 模板
- `assets/exam-paper/exam-paper.cls`、`exam-answers.cls`、`sample_exam.tex`、`fig_spring_tikz.tex`：试卷模板/答案模板文档类、样卷与 TikZ 重绘示例
- `references/workflow.md`：完整流程、命令、IR schema、校验/容错
- `references/format-playbook.md`：各载体特征、抽取启发式、常见坑
- `references/figure-redraw.md`：插图手动重绘方法（TikZ 配方、嵌入、验证清单）
- `references/exam-template.md`：统一模板用法

## 环境准备

```bash
pip install -r <skill>/scripts/requirements.txt
export PYTHONPATH="<skill>/scripts${PYTHONPATH:+:$PYTHONPATH}"
export XELATEX="/path/to/xelatex"   # 若 xelatex 已在 PATH 可省略
python -m exam2tex --help
```

需要 XeLaTeX（TeX Live + ctex + 模板所需宏包）；旧版 `.doc` 还需 Windows + Word（可选）。

## 工作流程（按序执行）

1. **盘点**：`python -m exam2tex scan --container "<试卷集>=<来源群>" --unit "<位置>|<分组名>|<来源群>" --out <out>/inventory`
   - 按魔数识别真实格式（不信任扩展名：`.a/.wjf/.dus/.hhd` 常是 docx，`.doc` 可能是文本），输出 `inventory.md/json`。
2. **探测**：不确定时 `python -m exam2tex probe <file>`，查看文字层、OMML、媒体、表格、图片尺寸。
3. **抽取**：`python -m exam2tex extract <file> --out <case>/raw [--dpi 200] [--crop name:x0,y0,x1,y1] [--mask ...] [--asset-dir <case>/assets]`
   - Word：docx / 改名 docx / 旧 doc → pandoc → `source.md`、`clean.md`、`media/`（OMML→LaTeX）
   - PDF 文字层：PyMuPDF 逐行抽取（等宽字体 + 缩进/句法识别代码行）
   - PDF 扫描版：渲染 `raw/pages/page-XX.png`（200dpi）
   - 图片：EXIF 转正 `page.png`；`--crop` 裁图、`--mask` 抹去手写题号/杂迹到 `assets/`
4. **结构化**：阅读 `raw/clean.md` 或页面图，编写 `<case>/exam.yaml`（schema `exam2tex-ir/1`）：
   - `meta`：`year/term/course/exam_type` 用于拼标题（如 `2023`+`秋` → `2023-2024 学年…期末考试`）；`duration/total_score` 有值才显示在标题下；`notes/scope/status/source_file` 等元信息不渲染；
   - `sections[].items[]`：`question`（`score`、`blocks`）或 `context`（无编号共享材料，`title` 可省略）；所有小节合并为全卷连续编号；
   - blocks：`text / image / tikz / code / choices / subquestions / table / note / tex`（详见 `references/workflow.md`）；`solution` 块与节级 `solution` 用于整理答案（不写入试卷，渲染时经答案模板输出为独立文件 `answers.tex` / `answers.pdf`）；
   - 数学公式用 LaTeX；选项多时 `columns: 2` 或 `1`；段落内需要强制换行时用 `\\`（如把一串长数学式与后文分行，避免 overfull）；
   - 答案处理：原题附带答案时，将答案整理进题内 `solution` 块或节级 `solution`；原题不带答案时，先询问用户是否需要模型生成解答，用户同意后再写入 `solution`；解答需要图示（受力/电场图、剪枝树、几何图等）时，模型可在 `solution` 中直接写 `tikzpicture`（答案模板已加载 TikZ/xcolor，可按原图保留颜色标记）。
5. **插图处理**：示意图/坐标图/框图优先用 TikZ 重绘并按 `type: tikz`（`code` + 可选 `width`）写入 IR；照片/复杂位图保留裁剪图并记录来源；绘图时避免图形、线条与文字相互重合，空间不足时用箭头/引线标注（`positioning` 库已加载）；方法见 `references/figure-redraw.md`。
6. **渲染与编译**：`python -m exam2tex render <case>/exam.yaml --out <case>`（自动校验 IR、复制 `exam-paper.cls`、XeLaTeX ×2、输出 `exam.tex` / `exam.pdf` / `render.json` / `build.log`；若 `exam.yaml` 含答案，同时输出独立答案文件 `answers.tex` / `answers.pdf`，不写入试卷）。
7. **质检**：确认 0 错误、无缺字/overfull、页数合理；渲染 PDF 预览逐页目检（题号/选项/公式/图/跨页）。检查清单见 `references/format-playbook.md`。

## 模板与内容元素

- 文档类：`assets/exam-paper/exam-paper.cls`（`ctexart` 12pt + `fontset=fandol`，已加载 TikZ 库）。
- 题目：`\begin{examquestion}{分值}`（分值留空 `{}` 则只显示题号，题号自动连续、整题不跨页拆分）。
- 内容：`choices[列数]` + `\task`、`subquestions`、`\answerbox`、`\blank[宽度]`（`\blank[⑥]` 等标号会自动转为带标号横线）、`\answerspace{高度}`、`\examfigure[width]{path}{caption}`、`\code{}`、`examtable`、`examcode`、TikZ（图内可用颜色保留原图标记）。
- 卷名自动生成规则与 `\examsetup` 用法见 `references/exam-template.md`。

## 关键规则

- **不改 `.tex`**：`exam.yaml` 是唯一真源，修改后重跑 `render`。
- **字体与缺字**：使用 `fontset=fandol`（跨平台宋体）；带圈数字 ①–⑩ 已按 CJK 字符处理；若编译报缺字，检查数学/特殊符号。
- **TEMP/TMP**：编译器子进程统一使用输出位置内 `._textmp`（避免系统 TEMP 不可写导致 xdvipdfmx 崩溃）；Word COM 转换同样使用本地临时路径。
- **旧 `.doc` 受限环境**：若 Word COM 无法在子进程中运行，先在普通终端运行 `scripts/doc2docx.ps1` 生成 `<case>/raw/normalized/_normalized.docx`，再重跑 `extract`（自动复用）。
- **答案分离**：附带答案的题目将答案整理后经 `exam-answers.cls` 模板输出为独立文件 `answers.tex` / `answers.pdf`；不带答案的题目先询问用户是否由模型生成解答，用户同意后再生成并写入 `solution` 重新渲染；必要时模型可在答案中用 TikZ 绘图（参考 `references/exam-template.md` 与 `references/figure-redraw.md`）。
- **结果核对**：转换完成后，请提示用户自行核对题目、公式、符号与手写内容的转写结果。
- **批量**：先 `scan` 盘点，逐份抽取与结构化，`render` 后抽检 PDF。
