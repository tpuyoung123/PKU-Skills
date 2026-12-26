# 唯一模板：统一试卷模板（exam-paper.cls）

skill 的唯一版式（不存在其他模板或切换选项）：**统一模板试卷**（版面与文字沿用模板默认样式），只保留卷头（标题 + 有值时的考试时间/总分）与题目，无底纹框、无得分表、无个人信息栏、无密封线、无注意事项、无题型大标题、无答案。**插图/重绘图可按原图保留彩色标记**（版面文字本身不添加装饰色）。样式对齐"页眉右对齐小字 + 0.4pt 细线 / 居中加粗标题 / 居中时间总分 / 全卷连续编号 `1. 【x 分】` / 题号下一行起首行缩进 2em / 页脚居中纯数字页码"的参考卷风格。

## 文件

- `assets/exam-paper/exam-paper.cls`：试卷文档类（`ctexart` 12pt + `fontset=fandol`，已加载 TikZ 库）
- `assets/exam-paper/exam-answers.cls`：答案文档类（与试卷模板同版式：相同页面、字体、页眉细线、居中页码、居中标题；支持 `tikzpicture`/xcolor 彩色绘图）
- `assets/exam-paper/sample_exam.tex`：四题型样卷（单选 1–10、判断 11–20、填空 21–30、简答 31–34）
- `assets/exam-paper/fig_spring_tikz.tex`：TikZ 重绘插图嵌入示例

## 元信息与卷头

```latex
\documentclass{exam-paper}
\examsetup{
  academicyear = {2026-2027},
  course       = {机器学习},
  examtype     = {期末考试},
  duration     = {120 分钟},
  total        = {100 分},
  qgap         = {0.85em},   % 题间距，可省
  title        = {},          % 可选：覆盖自动标题（默认 学年+课程+考试类型）
}
\begin{document}
\makeexamtitle
```

- 标题默认拼为 `学年 学年课程考试类型`（如 “2026-2027 学年机器学习期末考试”），用于页眉右上角与卷头大标题；可用 `title` 覆盖。
- 副标题仅在有值时显示：`考试时间：…`、`总分：…`；两者都空则省略整行。
- 页脚居中显示 `\thepage`（纯数字）。
- 无其他任何页眉/卷头元素。

## 题目与宏

```latex
% 题目：参数为分值，连续编号，整体用 minipage 包裹避免跨页拆分
\begin{examquestion}{3}
  题干…… \answerbox
  \begin{choices}[4]   % 列数 4 / 2 / 1
    \task 选项 A
    \task 选项 B
    \task 选项 C
    \task 选项 D
  \end{choices}
\end{examquestion}

% 判断题
\begin{examquestion}{1}
  命题陈述。\answerbox
\end{examquestion}

% 填空题
\begin{examquestion}{2}
  某概念的定义是 \blank[4.2cm]。
\end{examquestion}

% 简答题：纯白留空（无边框、无提示字）
\begin{examquestion}{10}
  简述……。
  \answerspace{4.2cm}
\end{examquestion}
```

- `choices[列数]`：左缩进 2em 与题干对齐，`tasks` 自动 A/B/C/D；长选项改用 2 列或 1 列。
- `\answerbox`：句末作答括号 `（　　）`。
- `\blank[宽度]`：填空横线下划线，默认 2.4cm。通过 IR 渲染时，`\blank[⑥]` 等非尺寸标号会被自动转为带标号横线。
- `\answerspace{高度}`：纯白竖向留白（简答题用；数值按题目分值调整）。
- `\examfigure[比例]{图片路径}{说明}`：可选插图（无框，可保留原图颜色）；通过 IR 渲染时不显示 caption。
- `\code{...}`、`examcode`、`examtable`、`subquestions`、`examquestion{}`（空分值）等纯黑内容环境均已在类中定义。
- TikZ 插图：由于类已加载 `tikz` 与 `decorations.pathmorphing`、`arrows.meta`，可直接在 `examquestion` 内放 `\begin{tikzpicture}...\end{tikzpicture}`（或包 `center`）。

## 用 IR 生成统一模板试卷

`exam2tex render` 只有这一种输出（无任何样式切换选项），直接把 `exam.yaml` 渲染为上述统一模板试卷（版面文字默认黑色，插图可保留原图颜色）：

```bash
python -m exam2tex render <case>/exam.yaml --out <case>
```

- 模板自动取 `year/term/course/exam_type` 拼标题（如 `2023-2024 学年军事理论期末考试`），`duration/total_score` 有值时显示在标题下方，均为空时省略该行；
- 所有小节题目合并为全卷连续编号（`1. 2. 3. …`）；无分值的小题仅显示 `1.`；
- 不把 `solution` 写入试卷；若 IR 含答案（`solution` 块/节级 `solution`），另行渲染独立 `answers.tex` / `answers.pdf`；`meta.notes`、`scope/status/source_file`、大题标题/说明与图片 caption 不渲染；
- `context` 块只输出加粗标题（若有）与正文；`image` 只输出图；题目自动连续编号，整题不跨页拆分。

## 答案模板（exam-answers.cls）

- 文件：`assets/exam-paper/exam-answers.cls` + `assets/tex/answers.tex.j2`，由 `render` 自动生成 `answers.tex` 并编译 `answers.pdf`。
- 版式与试卷模板一致：同一页面几何、12pt 宋体（`fontset=fandol`）、页眉居右细线标题（“`<试卷标题> 参考答案`”）、居中加粗标题、页脚居中纯数字页码。
- 结构：`\examsetup{title=..., subtitle=...}` + `\makeanswertitle`；每条答案使用
  `\begin{answeritem}{第 1 题} … \end{answeritem}`（标签加粗，正文首行缩进 2em，长答案可跨页）。
- 内容支持与试卷模板一致：AMS 数学、`\code{}`、`subquestions`、`choices`、`examtable`、`examcode`、`\examfigure`，以及直接写 `\begin{tikzpicture}…\end{tikzpicture}`（已加载 `tikz`、`decorations.pathmorphing`、`arrows.meta`、`xcolor`）。
- 模型生成解答时，如受力/电场图、剪枝树、几何图等需要图示，可在 `solution` 文本中直接绘制 TikZ 图，并按原图保留彩色标记（参考 `figure-redraw.md`）。

## 编译

```bash
xelatex sample_exam.tex
xelatex sample_exam.tex   # 两遍，确保页码/引用稳定
```

距离与字号已按参考卷标定：A4、正文 12pt（小四）、左右 2cm、页眉 10.95pt、标题 17.28pt（`\Large`）、页脚 12pt。若需调整，只需改 `exam-paper.cls` 的 `geometry`、`\makeexamtitle` 间距与 `\exam@qgap`。
