# PKU-Skills

适合 PKU 学生的实用 Skill 合集。

## Skills

| Skill | 说明 | 路径 |
|---|---|---|
| `exam2tex` | 将各种格式（图片 / Word / PDF）的试卷转换为统一模板 LaTeX 并输出 PDF，可附独立答案文件 | [exam2tex](exam2tex/SKILL.md) |

## 使用方式

把下面这段提示词发给你的 AI agent，让它自动部署本仓库中的 skill：

> 请部署本仓库（https://github.com/tpuyoung123/PKU-Skills）中的 `exam2tex` skill：克隆仓库后，将 `exam2tex/` 目录安装到你的 skills 目录，安装 `exam2tex/scripts/requirements.txt` 中的 Python 依赖，确认 `xelatex`（TeX Live + ctex）可用，并验证能正常读取 `exam2tex/SKILL.md` 及其脚本后，告知我部署结果。
