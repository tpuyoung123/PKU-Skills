% exam-paper.cls — 极简试卷版式（版面/文字黑白；插图可保留原图颜色标记）
% 参考 2025 春高数 B 期末试卷：A4 / 宋体 / 仅保留卷头与题目（插图允许保留原图颜色）
% 编译：XeLaTeX
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{exam-paper}[2026/12/26 v2.0 Minimal black-and-white exam paper]

\DeclareOption*{\PassOptionsToClass{\CurrentOption}{ctexart}}
\ProcessOptions\relax
\LoadClass[12pt,a4paper,fontset=fandol]{ctexart}

% ---------- 页面与字体 ----------
\RequirePackage[a4paper,left=2cm,right=2cm,top=2.24cm,bottom=2.0cm,
  headheight=13pt,headsep=30pt,footskip=1.05cm]{geometry}
\RequirePackage{amsmath,amssymb,booktabs}
\RequirePackage{enumitem}
\RequirePackage{tasks}
\RequirePackage{changepage}
\RequirePackage{fancyhdr}
\RequirePackage{pgfkeys}
\RequirePackage{graphicx}
\RequirePackage{xcolor}
\RequirePackage{fancyvrb}
\RequirePackage{tikz}
\usetikzlibrary{decorations.pathmorphing,arrows.meta,positioning}

% 带圈数字/括号字母按 CJK 字符处理，避免缺字
\xeCJKDeclareCharClass{CJK}{"2460->"24FF, "2776->"2793, "3251->"325F}
\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}

% ---------- 元信息 ----------
\def\exam@empty{}
\pgfkeys{
  /exam/.cd,
  title/.store in=\exam@title,               title={},
  academicyear/.store in=\exam@academicyear, academicyear={},
  course/.store in=\exam@course,             course={},
  examtype/.store in=\exam@examtype,         examtype={期末考试},
  duration/.store in=\exam@duration,         duration={120 分钟},
  total/.store in=\exam@total,               total={100 分},
  qgap/.store in=\exam@qgap,                 qgap={0.85em},
}
\newcommand{\examsetup}[1]{\pgfkeys{/exam/.cd,#1}}
\examsetup{}
\newcommand{\exam@defaulttitle}{\exam@academicyear\ 学年\exam@course\exam@examtype}
\newcommand{\exam@displaytitle}{\ifx\exam@title\exam@empty\exam@defaulttitle\else\exam@title\fi}

% ---------- 页眉页脚（纯黑） ----------
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[R]{\small\exam@displaytitle}
\fancyfoot[C]{\normalsize\thepage}

% ---------- 卷头（仅标题与考试时间/总分） ----------
\newcommand{\makeexamtitle}{%
  \begin{center}
    {\Large\bfseries \exam@displaytitle\par}
    \ifx\exam@duration\exam@empty
      \ifx\exam@total\exam@empty\else
        \vspace{0.95em}{\normalsize\bfseries 总分：\exam@total\par}%
      \fi
    \else
      \vspace{0.95em}{\normalsize\bfseries 考试时间：\exam@duration%
        \ifx\exam@total\exam@empty\else\quad 总分：\exam@total\fi\par}%
    \fi
  \end{center}
  \vspace{-0.88em}%
}

% ---------- 题目环境 ----------
\newcounter{examq}
\newenvironment{examquestion}[1]{%
  \par\vspace{\exam@qgap}%
  \refstepcounter{examq}%
  \noindent\begin{minipage}{\linewidth}%
  % 带圈数字/括号字母按 CJK 字符处理，避免缺字
\xeCJKDeclareCharClass{CJK}{"2460->"24FF, "2776->"2793, "3251->"325F}
\setlength{\parindent}{2em}%
  \if\relax\detokenize{#1}\relax
    \noindent{\bfseries\theexamq.}\par
  \else
    \noindent{\bfseries\theexamq.\quad【#1 分】}\par
  \fi
}{%
  \end{minipage}\par
}

% 选择题选项（左缩进 2em，与题干首行缩进对齐）
\newenvironment{choices}[1][4]{%
  \par\vspace{0.15em}%
  \begin{adjustwidth}{2em}{0pt}%
  \begin{tasks}[label=\Alph*., label-width=1.5em, label-offset=0.25em,
      label-align=left, item-indent=1.8em, column-sep=1.2em, after-item-skip=0.1em](#1)%
}{%
  \end{tasks}%
  \end{adjustwidth}%
  \vspace{-0.15em}%
}

% 作答括号 / 填空横线 / 简答留白
\newcommand{\answerbox}{\nobreak\hspace{0.4em}（\hspace{2.2em}）}
\newcommand{\blank}[1][2.4cm]{\underline{\hspace{#1}}}
\newcommand{\answerspace}[1]{\par\vspace{#1}}

% 行内代码 / 小问 / 表格 / 代码块（用于试卷内容，无装饰元素）
\IfFontExistsTF{Consolas}{\setmonofont{Consolas}}{}
\newcommand{\code}[1]{{\ttfamily\small\detokenize{#1}}}
\newenvironment{subquestions}[1][(\arabic*)]{%
  \begin{enumerate}[label=#1, leftmargin=2.6em, labelsep=0.45em,
      itemsep=0.2em, topsep=0.25em, parsep=0pt]%
}{%
  \end{enumerate}%
}
\newenvironment{examtable}{%
  \par\vspace{0.15em}\begin{center}\small
}{%
  \end{center}\par
}
\DefineVerbatimEnvironment{examcode}{Verbatim}{%
  fontsize=\small, frame=lines, framerule=0.35pt, framesep=4pt,
  xleftmargin=0pt, formatcom=\xeCJKVerbAddon
}

% 图片题（可选，无图注框；图内可保留原图颜色）
\newcommand{\examfigure}[3][0.6]{%
  \par\vspace{0.2em}%
  \begin{center}
    \includegraphics[width=#1\linewidth]{#2}%
    \if\relax\detokenize{#3}\relax\else
      \par\vspace{2pt}{\small #3}%
    \fi
  \end{center}%
}

\endinput
