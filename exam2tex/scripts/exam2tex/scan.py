"""盘点课程文件夹中的往年题：文件级魔数探测 + 文件名线索 + 课程级统计。"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from pathlib import Path

from .probe import KIND_ZH, probe
from .utils import parse_name_meta, write_json

EXAM_RE = re.compile(
    r"往年|真题|期末|期中|考题|试题|考试|回忆|统考|模拟|阶段测验|小测|开源|quiz|(?<![a-z])(?:exam|final|midterm)(?![a-z])",
    re.IGNORECASE,
)
NOTE_RE = re.compile(
    r"笔记|复习|提纲|总结|重点|串讲|知识点|课件|讲义|思考题|作业|速成|框架|资料|参考"
)
ANSWER_RE = re.compile(r"带答案|含答案|有答案|答案|解析|详解|勘误")
NOANSWER_RE = re.compile(r"无答案|不含答案|不带答案")


def _classify(relpath: str) -> tuple[str, bool]:
    name = Path(relpath).name
    has_exam = bool(EXAM_RE.search(relpath))
    is_note = bool(NOTE_RE.search(name))
    if has_exam:
        role = "exam"
    elif is_note:
        role = "note"
    else:
        role = "other"
    return role, is_note


def _summarize_course(course: str, group: str, records: list[dict]) -> dict:
    kinds = Counter(r["kind"] for r in records)
    exams = [r for r in records if r["role"] == "exam"]
    exam_kinds = Counter(r["kind"] for r in exams)
    pdfs = [r for r in records if r["kind"] == "pdf"]
    text_pdfs = [r for r in pdfs if r.get("probe", {}).get("text_layer")]
    scan_pdfs = [r for r in pdfs if not r.get("probe", {}).get("text_layer")]
    renamed = [r for r in records if r.get("probe", {}).get("renamed")]
    old_docs = [r for r in records if r["kind"] == "doc"]
    years = set()
    for r in records:
        if r["role"] == "exam":
            for y in r.get("name_meta", {}).get("years", []):
                years.add(y)
    has_ans = [r for r in exams if ANSWER_RE.search(r["name"]) and not NOANSWER_RE.search(r["name"])]
    no_ans = [r for r in exams if NOANSWER_RE.search(r["name"])]
    archives = [r for r in records if r["kind"] == "archive"]
    return {
        "course": course,
        "group": group,
        "total_files": len(records),
        "kinds": dict(kinds),
        "exam_files": len(exams),
        "exam_kinds": dict(exam_kinds),
        "note_or_other": len(records) - len(exams),
        "pdf_total": len(pdfs),
        "pdf_text": len(text_pdfs),
        "pdf_scanned": len(scan_pdfs),
        "docx": kinds.get("docx", 0),
        "doc": kinds.get("doc", 0),
        "image": kinds.get("image", 0),
        "renamed_count": len(renamed),
        "renamed_files": [
            {"name": r["name"], "real_kind": r["kind"], "ext": r["ext"]}
            for r in renamed[:20]
        ],
        "old_doc_count": len(old_docs),
        "old_doc_files": [r["name"] for r in old_docs[:10]],
        "scanned_pdf_count": len(scan_pdfs),
        "scanned_pdf_files": [r["name"] for r in scan_pdfs[:10]],
        "archive_count": len(archives),
        "archives": [r["name"] for r in archives[:10]],
        "answer_files": len(has_ans),
        "no_answer_files": len(no_ans),
        "years": sorted(years),
    }


def inventory(
    containers: list[tuple[str, str]] | None,
    courses: list[tuple[str, str]] | None,
    out_dir: str | Path,
    exclude_dirs: set[str] | None = None,
    max_files_per_course: int = 4000,
    units_extra: list[tuple[str, str, str]] | None = None,
) -> dict:
    """盘点入口。

    containers: [(root_dir, group_label)]，root_dir 的每个一级子目录视作一门课程。
    courses:    [(course_dir, group_label)]，目录本身视作一门课程。
    units_extra: [(course_name, group_label, dir)]，显式指定课程单元。
    """
    exclude_dirs = exclude_dirs or {".git", "__pycache__", ".venv", "node_modules"}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    units: list[tuple[str, str, Path]] = []
    for root, group in containers or []:
        rp = Path(root)
        if not rp.is_dir():
            continue
        for child in sorted(rp.iterdir()):
            if child.is_dir() and child.name not in exclude_dirs and not child.name.startswith("."):
                units.append((child.name, group, child))
    for cdir, group in courses or []:
        cp = Path(cdir)
        if cp.is_dir():
            units.append((cp.name, group, cp))
    for name, group, d in units_extra or []:
        dp = Path(d)
        if dp.is_dir():
            units.append((name, group, dp))

    all_records: list[dict] = []
    summaries: list[dict] = []
    for course, group, cdir in units:
        records: list[dict] = []
        files = []
        for p in sorted(cdir.rglob("*")):
            if not p.is_file():
                continue
            if any(part in exclude_dirs for part in p.parts):
                continue
            files.append(p)
            if len(files) > max_files_per_course:
                break
        for p in files:
            try:
                rel = p.relative_to(cdir).as_posix()
            except Exception:
                rel = p.name
            role, is_note = _classify(f"{course}/{rel}")
            info = probe(p)
            rec = {
                "group": group,
                "course": course,
                "relpath": rel,
                "name": p.name,
                "abs_path": str(p),
                "kind": info["kind"],
                "ext": info["ext"],
                "size": info["size"],
                "role": role,
                "is_note": is_note,
                "name_meta": parse_name_meta(rel),
                "probe": {k: v for k, v in info.items() if k not in {"kind", "ext", "size"}},
            }
            records.append(rec)
            all_records.append(rec)
        summaries.append(_summarize_course(course, group, records))

    inv = {
        "units": len(units),
        "records": all_records,
        "summaries": summaries,
    }
    write_json(out_dir / "inventory.json", inv)
    md = render_inventory_md(summaries, all_records)
    (out_dir / "inventory.md").write_text(md, encoding="utf-8")
    return inv


def _fmt_kinds(kinds: dict) -> str:
    order = ["pdf", "docx", "doc", "image", "text", "archive", "other"]
    parts = []
    for k in order:
        if kinds.get(k):
            parts.append(f"{KIND_ZH.get(k, k)}×{kinds[k]}")
    return "、".join(parts) or "—"


def render_inventory_md(summaries: list[dict], records: list[dict]) -> str:
    lines: list[str] = []
    lines.append("# 课程往年题盘点\n")
    lines.append(f"- 课程单元：{len(summaries)} 个；文件总计：{len(records)} 个")
    lines.append("- 识别方式：按魔数（文件头）判定真实格式；扩展名与真实格式不符者单独标出。\n")

    lines.append("## 课程总览\n")
    lines.append(
        "| 来源群 | 课程 | 文件数 | 考查候选 | 文件构成（全部） | 考查候选构成 | PDF 文本/扫描 | docx / doc | 图片 | 含答案 / 无答案 | 年份线索 |"
    )
    lines.append("|---|---|---:|---:|---|---|---|---:|---:|---|---|")
    for s in summaries:
        years = ", ".join(s["years"]) if s["years"] else "—"
        ans = f"{s['answer_files']} / {s['no_answer_files']}"
        lines.append(
            f"| {s['group']} | {s['course']} | {s['total_files']} | {s['exam_files']} | "
            f"{_fmt_kinds(s['kinds'])} | {_fmt_kinds(s['exam_kinds'])} | "
            f"{s['pdf_text']} / {s['pdf_scanned']} | {s['docx']} / {s['doc']} | "
            f"{s['image']} | {ans} | {years} |"
        )

    lines.append("\n## 各课程特征与异常\n")
    for s in summaries:
        lines.append(f"### {s['course']}（{s['group']}）\n")
        traits = []
        if s["exam_files"]:
            traits.append(f"考查相关文件 {s['exam_files']} 个，构成为 {_fmt_kinds(s['exam_kinds'])}")
        if s["pdf_scanned"]:
            traits.append(f"扫描版/无文字层 PDF {s['pdf_scanned']} 个（需渲染后转写）")
        if s["pdf_text"]:
            traits.append(f"带文字层 PDF {s['pdf_text']} 个（可直接抽取文本）")
        if s["doc"]:
            traits.append(f"旧版 .doc {s['doc']} 个（需 Word 转换）")
        if s["image"]:
            traits.append(f"图片 {s['image']} 个（拍照/扫描，需视觉转写或 OCR）")
        if s["renamed_files"]:
            more = f" 等共 {s['renamed_count']} 个" if s["renamed_count"] > len(s["renamed_files"]) else ""
            traits.append(f"扩展名伪装文件 {s['renamed_count']} 个：" + "、".join(
                f"{r['name']}（实为 {KIND_ZH.get(r['real_kind'], r['real_kind'])}）" for r in s["renamed_files"]
            ) + more)
        if s["archives"]:
            more = f" 等共 {s['archive_count']} 个" if s["archive_count"] > len(s["archives"]) else ""
            traits.append("压缩包：" + "、".join(s["archives"]) + more)
        if s["answer_files"] or s["no_answer_files"]:
            traits.append(f"文件名标注含答案 {s['answer_files']} 个、无答案 {s['no_answer_files']} 个")
        if s["years"]:
            traits.append("年份线索：" + "、".join(s["years"]))
        for t in traits:
            lines.append(f"- {t}")
        exams = [r for r in records if r["course"] == s["course"] and r["group"] == s["group"] and r["role"] == "exam"]
        if exams:
            lines.append("- 考查候选示例：")
            for r in exams[:8]:
                lines.append(f"  - `{r['relpath']}`（{KIND_ZH.get(r['kind'], r['kind'])}）")
            if len(exams) > 8:
                lines.append(f"  - … 其余 {len(exams) - 8} 个见 inventory.json")
        lines.append("")
    return "\n".join(lines)
