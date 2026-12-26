% exam-answers.cls — 参考答案模板（与 exam-paper.cls 同一版式体系）
% 版面/文字与试卷模板保持一致（页眉细线、居中标题、居中页码）；支持 TikZ 绘图与彩色标记。
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{exam-answers}[2026/12/26 v1.0 Answer key class matching exam-paper]

\DeclareOption*{\PassOptionsToClass{\CurrentOption}{ctexart}}
\ProcessOptions\relax
\LoadClass[12pt,a4paper,fontset=fandol]{ctexart}

% ---------- 页面与字体（与 exam-paper.cls 一致） ----------
\RequirePackage[a4paper,left=2cm,right=2cm,top=2.24cm,bottom=2.0cm,
  headheight=13pt,headsep=30pt,footskip=1.05cm]{geometry}
\RequirePackage{amsmath,amssymb,booktabs}
\RequirePackage{enumitem}
\RequirePackage{tasks}
\RequirePackage{graphicx}
\RequirePackage{xcolor}
\RequirePackage{fancyvrb}
\RequirePackage{fancyhdr}
\RequirePackage{pgfkeys}
\RequirePackage{tikz}
\usetikzlibrary{decorations.pathmorphing,arrows.meta,positioning}

\xeCJKDeclareCharClass{CJK}{"2460->"24FF, "2776->"2793, "3251->"325F}
\IfFontExistsTF{Consolas}{\setmonofont{Consolas}}{}
\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}

% ---------- 元信息 ----------
\def\exam@empty{}
\pgfkeys{
  /exam/.cd,
  title/.store in=\exam@title,       title={},
  subtitle/.store in=\exam@subtitle, subtitle={},
}
\newcommand{\examsetup}[1]{\pgfkeys{/exam/.cd,#1}}
\examsetup{}

% ---------- 页眉页脚（与试卷模板一致） ----------
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[R]{\small\exam@title}
\fancyfoot[C]{\normalsize\thepage}

% ---------- 标题 ----------
\newcommand{\makeanswertitle}{%
  \begin{center}
    {\Large\bfseries \exam@title\par}
    \ifx\exam@subtitle\exam@empty\else
      \vspace{0.55em}{\normalsize\bfseries \exam@subtitle\par}%
    \fi
  \end{center}
  \vspace{-0.55em}%
}

% ---------- 答案条目 ----------
\newenvironment{answeritem}[1]{%
  \par\vspace{0.8em}%
  \noindent{\bfseries #1}\par
  \begingroup\setlength{\parindent}{2em}%
}{%
  \par\endgroup
}

% ---------- 内容辅助（与试卷模板一致） ----------
\newcommand{\code}[1]{{\ttfamily\small\detokenize{#1}}}
\newcommand{\blank}[1][2.4cm]{\underline{\hspace{#1}}}
\newcommand{\answerspace}[1]{\par\vspace{#1}}
\newenvironment{subquestions}[1][(\arabic*)]{%
  \begin{enumerate}[label=#1, leftmargin=2.6em, labelsep=0.45em,
      itemsep=0.2em, topsep=0.25em, parsep=0pt]%
}{\end{enumerate}}
\newenvironment{choices}[1][4]{%
  \par\vspace{0.15em}%
  \begin{tasks}[label=\Alph*., label-width=1.5em, label-offset=0.25em,
      label-align=left, item-indent=1.8em, column-sep=1.2em, after-item-skip=0.1em](#1)%
}{\end{tasks}}
\newenvironment{examtable}{%
  \par\vspace{0.15em}\begin{center}\small
}{\end{center}\par}
\DefineVerbatimEnvironment{examcode}{Verbatim}{%
  fontsize=\small, frame=lines, framerule=0.35pt, framesep=4pt,
  xleftmargin=0pt, formatcom=\xeCJKVerbAddon
}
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
