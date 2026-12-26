"""公共工具。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = PROJECT_ROOT / "assets" / "tex"
TEMPLATE_PATH = TEX_DIR / "template.tex.j2"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"


def sha256_file(path: str | Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
            if limit is not None and f.tell() > limit:
                break
    return h.hexdigest()


def human_size(n: int | float) -> str:
    for unit in ["B", "KB", "MB", "GB"]:
        if abs(n) < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024.0
    return f"{n:.1f} GB"


def run(cmd: list[str], cwd: str | Path | None = None, env: dict | None = None,
        timeout: int | None = None) -> subprocess.CompletedProcess:
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    return subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        env=full_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def write_json(path: str | Path, obj) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def read_json(path: str | Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


# ---------- 文件名元信息 ----------
_YEAR_RE = re.compile(r"(20\d{2})")
_YY_TERM_RE = re.compile(r"(?<!\d)(\d{2})\s*(春|秋|夏|冬)")
_YY_CTX_RE = re.compile(r"(?<!\d)(\d{2})\s*(?:年|春|秋|夏|冬|期中|期末|往年)")
_TERM_RE = re.compile(r"(春|秋|夏|冬)(?:季|学期)?")
_SEM_RE = re.compile(r"第\s*([一二])\s*学期")
_EXAMTYPE_PATTERNS = [
    ("期中", r"期中|midterm|mid[-_ ]?term"),
    ("期末", r"期末|final"),
    ("阶段测验", r"阶段测验|阶段测试|lab\s*测验|小测|quiz"),
    ("期中模拟", r"模拟"),
    ("月考", r"月考"),
]


def parse_name_meta(name: str) -> dict:
    """从文件名（或相对路径）中抽取年份/学期/考试类型/答案标记等线索。"""
    s = str(name).replace("\\", "/")
    stem = s if "/" in s else Path(s).stem
    info: dict = {}
    years = sorted(set(int(y) for y in _YEAR_RE.findall(stem)))
    if years:
        info["years"] = [str(y) for y in years]
    m = _YY_TERM_RE.search(stem)
    term = None
    if m:
        yy = int(m.group(1))
        info.setdefault("years", [str(2000 + yy)])
        term = m.group(2) + "季"
    else:
        m2 = _TERM_RE.search(stem)
        if m2:
            term = m2.group(1) + "季"
        else:
            m3 = _YY_CTX_RE.search(stem)
            if m3:
                yy = int(m3.group(1))
                if 10 <= yy <= 39:
                    info.setdefault("years", [str(2000 + yy)])
    if term is None:
        ms = _SEM_RE.search(stem)
        if ms:
            term = "秋季" if ms.group(1) == "一" else "春季"
    if term:
        info["term"] = term
    for label, pat in _EXAMTYPE_PATTERNS:
        if re.search(pat, stem, re.IGNORECASE):
            info["exam_type"] = label
            break
    tags = []
    if re.search(r"回忆|回忆版|开源", stem):
        tags.append("回忆版")
    if re.search(r"统考", stem):
        tags.append("统考")
    if re.search(r"模拟", stem):
        tags.append("模拟")
    if re.search(r"带答案|含答案|有答案|答案|解析|详解|勘误", stem):
        tags.append("含答案")
    if re.search(r"无答案|不含答案|不带答案", stem):
        tags.append("无答案")
    if re.search(r"不完整|不全", stem):
        tags.append("不完整")
    if re.search(r"勘误", stem):
        tags.append("勘误")
    if tags:
        info["tags"] = tags
    return info
