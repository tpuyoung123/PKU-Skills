# 插图手动重绘方法（TikZ）

图片型（照片/扫描/截图）试卷中的插图可以用 TikZ 手工重绘为**矢量图**，直接嵌入统一格式 TeX 或统一试卷模板。版面与正文使用默认黑色；**图内颜色不必强制去色：原图中承载信息的彩色标记（如正/负电荷配色、重点标注、分区颜色）应原样保留**。以下方法适用于“先判断—再重绘—再核对—再入库”的完整流程。

## 1. 先判断：重绘还是保留裁剪图

| 插图类型 | 建议 | 说明 |
|---|---|---|
| 物理/几何示意图（弹簧、滑轮、受力、光路、坐标系、几何图形） | **TikZ 重绘** | 元素少、关系清晰，矢量输出最干净 |
| 电路图、框图、流程图、状态图 | **TikZ 重绘** | 节点 + 连线即可，缩放不糊 |
| 函数曲线、实验数据图 | 读点后用 TikZ/pgfplots 重绘 | 保留坐标轴范围、关键点与标注；数据点可见时直接读坐标 |
| 简单表格/树/图（少量节点） | TikZ 或 LaTeX 表格 | 节点多时用 `tikzpicture` 的 `node/edge` |
| 照片、热图、密集手绘图、复杂地图/藏宝图 | 默认保留裁剪图；必要时矢量描摹 | 细节过多时重绘成本高、易失真，应保留原图并在 `meta.notes` 注明 |

判断原则：**重绘的收益（清晰度、可缩放、可修改）是否大于失真风险**；原图的颜色语义应保留，是否保留原图颜色由原图决定。一张图重绘后必须在并排对比中通过核对清单（见第 5 节）。

## 2. 准备工作

1. 从源文件裁剪原图（`exam2tex extract --crop name:x0,y0,x1,y1`，必要时 `--mask` 去手写题号/杂迹），保存到 `raw/` 或 `assets/` 作为对照与溯源。
2. 逐项列出原图元素：坐标/画布范围、每根线的位置与线型、箭头方向、填充区域、文字/公式标签及其位置、比例关系。
3. 设定画布坐标系：以原图宽高比为准（如 `x` 方向 7.2 单位、`y` 方向 2.8 单位），用 `x=1cm,y=1cm`（默认）或 `scale` 统一缩放，避免横纵不等比。
4. 确定配色：正文/线条默认黑色；**原图中带颜色的标记按原色保留**（如绿色负电荷、红色正电荷、红色高亮圈注），可直接用 TikZ/xcolor 命名色或混色（`green!60!black`、`red!80!black`、`blue!70!black`、`orange` 等）；原本无彩色的原图则保持线稿/灰阶（`black!12`、`black!55`、剖面线）。照片灰底/阴影改为剖面线或省略；不要凭空添加与题意无关的装饰色。

## 3. TikZ 基本约定

- 文档类已加载：`tikz`、`decorations.pathmorphing`、`arrows.meta`（`exam-paper.cls` 已加载，无需重复）。
- 线宽层级：外轮廓 `1.0–1.2pt`，主结构 `0.8–1.0pt`，剖面线/辅助线 `0.4–0.5pt`，虚线 `dash pattern=on 3pt off 2pt`。
- 箭头：`-{Stealth[length=5pt,width=4pt]}`；方向必须与原图一致。
- 标签：文字用普通文本；公式/变量放进数学模式，如 `\node[font=\large] at (x,y) {$m$};`，与原卷字体一致。
- 弹簧：`decorations.pathmorphing` 的 `zigzag`（折线弹簧）或 `coil`（圆环弹簧）；用 `pre length`/`post length` 留直段，`segment length` 控周期，`amplitude` 控振幅。
- 剖面线：用 `\foreach` 画短斜线即可（无需 pattern 库）。
- 颜色：TikZ 已加载 xcolor，直接写 `fill=green`、`draw=red`、`fill=blue!20` 即可；颜色只用于图内有语义的元素，正文与标题仍用默认黑色。
- 禁止：照片阴影、模糊描摹；`resizebox` 必须等比（用 `width` 或 `scale`，不要单独改高宽）。

### 3.1 避免图文重合与箭头标注

- **预留空隙**：节点/文字与线条、图形、其他文字之间至少留 `0.15–0.25cm` 空隙；标签不得压线、压点、压电荷或伸出画布被裁切。
- **先排关键点再放文字**：坐标轴/电荷/顶点定好后，用 `above`、`below`、`left`、`right` 或 `above left=2pt and 4pt of ...`（`positioning` 库已在模板中加载）安排标签；密集区域宁可缩小字号（`\small`/`\scriptsize`/`\tiny`）或分层错位。
- **空间不足时用箭头/引线标注**：不要把标签硬塞进图形内部；把文字放在空白处，用细箭头或引线指向对象：
  ```latex
  \node[above left] (lab) at (-1.35,0.28) {$x_0$};
  \draw[->, thin, black] (lab.south east) -- (X0);
  ```
- 多条标注箭头避免交叉；优先标注关键点/合力/电场方向，箭头方向与物理/几何含义一致，箭头尖端落在对象边缘而非压住文字。
- **整体排版后目检**：尝试高分辨率渲染，检查是否有文字与线条/节点/箭头重合、标签被裁切或孤立在错误位置；有问题先挪文字，再考虑用引线箭头。

## 4. 常用图型配方

### 4.1 物理装置图（示例：弹簧振子）

原图要素：L 形墙面/地面、水平弹簧（标注 `k`）、方块（标注 `m`）、向左速度箭头（标注 `x,v`）。重绘时将灰色 L 形底座改为粗墙线 + 地面线 + 斜线剖面：

```latex
\begin{tikzpicture}[>=Stealth, line cap=round, line join=round]
  % 墙面（竖线）与地面（横线）+ 剖面线
  \draw[line width=1.1pt] (0.15,0.35) -- (0.15,2.05);
  \draw[line width=1.1pt] (0.15,0.35) -- (7.25,0.35);
  \foreach \y in {0.6,0.9,...,2.0} {
    \draw[line width=0.45pt] (0.15,\y) -- (-0.06,\y-0.16);
  }
  \foreach \x in {0.45,0.8,...,7.1} {
    \draw[line width=0.45pt] (\x,0.35) -- (\x-0.16,0.14);
  }
  % 弹簧：两端各留 0.28cm 直段，段长 0.42cm，振幅 0.26cm
  \draw[line width=0.9pt, decorate,
    decoration={zigzag, pre length=0.28cm, post length=0.28cm,
                segment length=0.42cm, amplitude=0.26cm}]
    (0.15,0.95) -- (5.15,0.95);
  % 物块（白底黑框，遮盖弹簧末端）
  \draw[line width=1.0pt, fill=white] (5.15,0.42) rectangle (6.35,1.55);
  \node[font=\large] at (5.75,0.99) {$m$};
  % 标注与箭头
  \node[font=\large] at (3.05,1.72) {$k$};
  \draw[line width=0.9pt, -{Stealth[length=5pt,width=4pt]}]
    (6.55,2.55) -- (4.95,2.55);
  \node[font=\large] at (5.75,2.18) {$x,\,v$};
\end{tikzpicture}
```

要点：先定基线（地面 y=0.35）和弹簧轴（y=0.95），再放物块；物块坐标要与弹簧末端重合；标签放在空白区避免压线。

### 4.2 坐标系与函数曲线

```latex
\begin{tikzpicture}[>=Stealth, scale=1]
  \draw[->] (-0.2,0) -- (4.2,0) node[right] {$x$};
  \draw[->] (0,-0.2) -- (0,3.2) node[above] {$y$};
  \draw[thick, domain=0.2:3.8, samples=100]
    plot (\x, {0.25*\x*\x - 1.2*\x + 2.2});
  \draw[dashed] (2.4,0) -- (2.4,0.76) node[above] {$x_0$};
  \node at (3.3,2.6) {$y=f(x)$};
\end{tikzpicture}
```

数据图：把从原图读到的 `(x,y)` 写成 `coordinates {(0,1.1) (1,1.4) ...}` 后用 `plot[smooth]` 连接；标注轴名、单位与关键虚线。若图很复杂、数据点密集，改保留原图裁剪并注明数据来源。

### 4.3 框图 / 流程图 / 状态图

```latex
\begin{tikzpicture}[>=Stealth,
  box/.style={draw, line width=0.8pt, rounded corners=1pt, minimum width=2.3cm, minimum height=0.8cm}]
  \node[box] (in) at (0,0) {输入 $x$};
  \node[box] (f) at (3.2,0) {模型 $f_\theta$};
  \node[box] (out) at (6.4,0) {输出 $\hat y$};
  \draw[->] (in) -- (f);
  \draw[->] (f) -- (out);
\end{tikzpicture}
```

若使用 `right=of ...` 相对定位，需在导言区加 `\usetikzlibrary{positioning}`；绝对坐标写法无需额外库。

### 4.4 几何/光路/受力图

- 颜色标记示例（8.02X 点电荷题，原图负电荷绿色、正电荷红色）：
  `\fill[green!60!black] (A) circle (0.11);` 画负电荷，`\draw[fill=red!80!black, line width=0.8pt] (C) circle (0.11);` 画正电荷，其余边线/坐标轴/文字保持黑色。
- 角度：`\draw (A) -- ++(30:2);`；直角标记用小正方形 `\draw (P) ++(0,0.15) -- ++(0.15,0) -- ++(0,-0.15);`。
- 力箭头：从物体中心出发，长度按比例，标签放在箭头中段外侧。
- 电路：`circuitikz` 可选；若环境没有该库，用直线 + 简化的矩形/折线符号重绘即可。

### 4.5 树状图（博弈树 / 搜索树 / 决策树）

- 先按"叶子顺序"给所有叶节点分配 x 坐标（`x=0,1,2,...`），内部节点的 x 取子节点 x 的中点，y 按层递减（如 `y=-depth`）；这样树不会重叠且左右顺序与原图一致。
- 正交连线：`\draw[line width=0.35pt] (px,py-0.20) -- (px,py-0.48) -- (cx,py-0.48) -- (cx,cy+0.20);`（先竖、再横、再竖）；配合 `x=0.78cm,y=0.92cm` 等比例参数控制整体宽高。
- 节点文字用 `font=\tiny`（叶子多时），边标签（如 alpha-beta 剪枝位置 A–T）放在右分支横线右端上方：`\node[anchor=south east, inner sep=0.5pt, font=\tiny] at (x_right, y_parent-0.44) {D};`。
- 可用脚本从嵌套结构（每节点 `label/left/right/edge`）自动生成坐标与 TikZ 代码，再人工核对节点值、边标签与左右方向；重绘后放 `tikz` 块并设 `width: 0.98` 占满行宽。
- 例：2023 人工智能基础期中"对抗搜索"博弈树（41 节点、20 个边标签、21 个叶值）即按此法生成。

### 4.6 棋盘 / 格点图

- 用 `\foreach \r` / `\foreach \c` 遍历格子；奇偶着色用 `\pgfmathtruncatemacro{\s}{mod(\r+\c,2)}`。
- 原图为灰阶时可使用浅灰/深灰两档（如 `black!12` 与 `black!55`）；若原图有彩色标记则保留原色；棋子轮廓可用 DejaVu Sans 的国际象棋符号（TeX Live 自带 `DejaVuSans.ttf`）：`\node[text=white, font=\fontsize{30}{30}\selectfont] at (4.5,4.5) {\fontspec{DejaVu Sans}♞};`。
- 位置标记（如骑士 8 个落点）用 `\foreach \c/\r in {4/2,...} \fill[black] ... rectangle ...;` 画小方块；坐标以"第 c 列、第 r 行（自顶向下）"换算，注意 y 方向。

### 4.7 矩阵 / 公式截图

- 卷积核、权重矩阵、MSE 公式等"公式型图片"不要用 TikZ 画图，直接转为 LaTeX 数学：`bmatrix/pmatrix` 矩阵、`aligned` 多行、`cases` 分段函数；与原图逐元素核对（正负号、下标、行列数）。
- 例如：3×3 卷积核 `\begin{bmatrix}-1&-1&-1\\2&2&2\\-1&-1&-1\end{bmatrix}`；权重 `W_1,b_1,W_2,b_2` 用 `aligned` 并排；公式旁的中文说明用 `\text{}` 或普通段落。

## 5. 嵌入方式

### 5.1 在 exam2tex 的 IR 中（推荐）

在 `exam.yaml` 的题目 blocks 里使用 `tikz` 块（`width` 为占行宽比例，可省略）：

```yaml
- type: tikz
  width: 0.42
  code: |-
    \begin{tikzpicture}[>=Stealth, line cap=round, line join=round]
      ...
    \end{tikzpicture}
```

渲染时自动包一层 `center`，并在给定 `width` 时等比缩放到 `width\linewidth`；使用 `exam-paper.cls` 已加载的 TikZ 库。也可以使用 `type: tex` 直接写 `\begin{center}...\end{center}`。

### 5.2 在统一试卷模板中

`exam-paper.cls` 已加载 TikZ 库，直接把 `\begin{tikzpicture}...\end{tikzpicture}` 放在 `examquestion` 环境内（通常再包 `\begin{center}...\end{center}`）。可参考 `assets/exam-paper/fig_spring_tikz.tex`。

### 5.3 答案中的插图

答案通过 `exam-answers.cls` 渲染为独立的 `answers.tex` / `answers.pdf`，该模板同样加载了 TikZ 与 xcolor。模型生成解答时，若图示有助说明（如受力/电场方向、alpha-beta 剪枝树、几何辅助线），可直接在 `solution` 文本中写 `\begin{tikzpicture}...\end{tikzpicture}`；颜色按原图或语义保留（如绿色负电荷、红色正电荷、红色合力箭头、蓝色电场箭头），无需强制转为单色。

## 6. 验证与迭代（必做）

1. **编译**：`xelatex` 两遍，确认无报错、无 overfull 出界。
2. **并排对比**：把原图裁剪图与重绘图放进同一页（`minipage` 左右并排）导出 PDF，逐项对照。
3. **核对清单**：
   - 元素是否齐全（每根关键线、块、箭头、标注）；
   - 文字/公式是否与原文一致（下标、正负号、单位）；
   - 箭头方向、受力方向、坐标正方向是否与原图一致；
   - 比例与相对位置是否合理（长宽比、间距、弹簧圈数）；
   - 底色/阴影是否清理；原图有语义的彩色标记是否按原色保留（原图无颜色则保持线稿/灰阶）；灰度打印时是否仍可辨（必要时辅以形状/线型）；
   - 标签是否清晰、不压线/不压点、不与箭头或其他文字重合、未被画布裁切；密集处是否用箭头/引线标注；字号与原卷协调；
   - 放入试卷后是否跨页/超宽。
4. **记录溯源**：在 `meta.notes` 写明「第 N 题插图由 TikZ 重绘（原裁剪图见 `assets/...`）」；原始裁剪图保留在 `raw/` 或 `assets/` 以便复核。
5. **迭代**：优先修正方向/标签/比例错误，再做 1–2 轮细节微调；不要追求像素级一致而引入模糊描摹。

## 7. 常见错误

- 只改了图而忘记删除旧的 `image` block，导致新旧两张图同时出现。
- 弹簧 `segment length` 太小导致圈数远多于原图；先算周期数：`(总长 - pre - post) / segment length`。
- 箭头方向画反（物理/数学符号含义直接相关）。
- 用 `\resizebox` 时非等比缩放，圆和方块被拉扁。
- 标签用普通文本而非数学模式，`x, v` 变成斜体不一致或缺少间距。
- 文字与线条/标记/其他文字重合、被画布裁切；空间不足时未用箭头/引线把标签引到空白处。
- 版面文字/标题加入装饰性彩色；或原图有语义的彩色标记被误删、改成无法区分的灰度。
