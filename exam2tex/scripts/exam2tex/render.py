"""IR (exam.yaml) → 极简黑白试卷 tex（exam-paper.cls）→（可选）XeLaTeX 编译。"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import jinja2
import yaml

from .compile import compile_tex
from .utils import PROJECT_ROOT, TEMPLATE_PATH, TEX_DIR, write_json

EXAM_CLS = PROJECT_ROOT / "assets" / "exam-paper" / "exam-paper.cls"
EXAM_ANS_CLS = PROJECT_ROOT / "assets" / "exam-paper" / "exam-answers.cls"
SCHEMA = "exam2tex-ir/1"


def _flatten_blocks(blocks) -> list[dict]:
    out = []
    for b in blocks or []:
        if not isinstance(b, dict) or "type" not in b:
            raise ValueError(f"block 缺少 type：{b!r}")
        out.append(b)
        if b["type"] == "context":
            out.extend(_flatten_blocks(b.get("blocks", [])))
    return out


def validate_ir(ir: dict, base_dir: Path) -> dict:
    if ir.get("schema") != SCHEMA:
        raise ValueError(f"schema 应为 {SCHEMA}，实际为 {ir.get('schema')!r}")
    meta = ir.get("meta") or {}
    if not meta.get("course"):
        raise ValueError("meta.course 不能为空")
    sections = ir.get("sections") or []
    if not sections:
        raise ValueError("sections 不能为空")
    missing_assets = []
    n_q = 0
    n_blocks = 0
    for sec in sections:
        if not sec.get("title"):
            raise ValueError("section 缺少 title")
        for item in sec.get("items", []):
            if item.get("type") == "question":
                n_q += 1
            for b in _flatten_blocks(item.get("blocks", [])):
                n_blocks += 1
                if b["type"] == "image":
                    if not (base_dir / b["path"]).exists():
                        missing_assets.append(b["path"])
                if b["type"] == "code" and "content" not in b:
                    raise ValueError("code block 缺少 content")
                if b["type"] == "tikz" and "code" not in b:
                    raise ValueError("tikz block 缺少 code")
                if b["type"] in {"text", "tex", "table", "solution", "note"} and "tex" not in b:
                    raise ValueError(f"{b['type']} block 缺少 tex")
    if missing_assets:
        raise FileNotFoundError("缺少图片资源：" + "、".join(missing_assets))
    return {"questions": n_q, "blocks": n_blocks, "sections": len(sections)}


_DIM_RE = re.compile(r"^\s*[0-9.]+\s*(?:cm|mm|em|ex|pt|in|linewidth|\\linewidth)\s*$")


def _fix_blank_labels(tex: str) -> str:
    """将 \\blank[非尺寸]（如 \\blank[⑥]）转为带标号的填空线；\\blank[width] 保持原样。"""
    def repl(m):
        arg = m.group(1)
        if _DIM_RE.match(arg):
            return m.group(0)
        return r"\underline{\makebox[2.2em][c]{" + arg + "}}"
    return re.sub(r"\\blank\[([^\]]+)\]", repl, tex)


def _prepare_sections(sections):
    """渲染前处理：为 \\blank 标号做转换；solution 块不参与渲染。"""
    out = []
    for sec in sections:
        sec2 = dict(sec)
        items = []
        for item in sec.get("items", []):
            it = dict(item)
            if "blocks" in it:
                blocks = []
                for b in it["blocks"]:
                    b2 = dict(b)
                    t = b2.get("type")
                    if t == "solution":
                        continue
                    if t in {"text", "table", "tex", "note"} and "tex" in b2:
                        b2["tex"] = _fix_blank_labels(b2["tex"])
                    elif t in {"choices", "subquestions"} and "items" in b2:
                        b2["items"] = [
                            _fix_blank_labels(x) if isinstance(x, str) else x
                            for x in b2["items"]
                        ]
                    blocks.append(b2)
                it["blocks"] = blocks
            items.append(it)
        sec2["items"] = items
        out.append(sec2)
    return out


def _paper_title(meta: dict) -> str:
    """拼出卷名，如 2023-2024 学年军事理论期末考试。"""
    year = str(meta.get("year") or "").strip()
    term = str(meta.get("term") or "").strip()
    course = str(meta.get("course") or "").strip()
    et = str(meta.get("exam_type") or "").strip()
    if et in {"期中", "期末"}:
        et += "考试"
    ay = year
    m = re.fullmatch(r"(\d{4})", year)
    if m:
        y = int(m.group(1))
        if "秋" in term:
            ay = f"{y}-{y + 1}"
        elif "春" in term:
            ay = f"{y - 1}-{y}"
    ay = re.sub(r"-+", "-", ay)
    if ay and "学年" not in ay:
        ay = f"{ay} 学年"
    return f"{ay}{course}{et}"


def _collect_answers(sections) -> list[dict]:
    """收集 IR 中的答案：题内 solution 块与节级 solution；按全局题号整理。"""
    entries: list[dict] = []
    qnum = 0
    for sec in sections:
        first_q = qnum + 1
        sec_items = []
        for item in sec.get("items", []):
            if item.get("type") == "question":
                qnum += 1
                for b in item.get("blocks", []):
                    if isinstance(b, dict) and b.get("type") == "solution" and b.get("tex"):
                        sec_items.append({"label": f"第 {qnum} 题", "tex": str(b["tex"]).strip()})
        if sec.get("solution"):
            if qnum >= first_q:
                label = f"{sec.get('title', '')}（第 {first_q}–{qnum} 题）"
            else:
                label = str(sec.get("title", "参考答案"))
            entries.append({"label": label, "tex": str(sec["solution"]).strip()})
        entries.extend(sec_items)
    return entries


def render_ir(ir_path: str | Path, out_dir: str | Path, do_compile: bool = True,
              tex_name: str = "exam.tex") -> dict:
    ir_path = Path(ir_path).resolve()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with open(ir_path, encoding="utf-8") as f:
        ir = yaml.safe_load(f)
    if not isinstance(ir, dict):
        raise ValueError("IR 文件内容应为 YAML 映射")
    stats = validate_ir(ir, ir_path.parent)
    meta = ir.get("meta") or {}

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEX_DIR)),
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    tpl = env.get_template(TEMPLATE_PATH.name)
    tex = tpl.render(
        ir_name=ir_path.name,
        meta=meta,
        sections=_prepare_sections(ir.get("sections", [])),
        title=_paper_title(meta),
    )
    shutil.copyfile(EXAM_CLS, out / "exam-paper.cls")
    tex_path = out / tex_name
    tex_path.write_text(tex, encoding="utf-8")

    entries = _collect_answers(ir.get("sections", []))
    old_md = out / "answers.md"
    if old_md.exists():
        try:
            old_md.unlink()
        except Exception:
            pass
    answers_info = None
    if entries:
        paper_title = _paper_title(meta)
        ans_tpl = env.get_template("answers.tex.j2")
        ans_tex = ans_tpl.render(
            title=f"{paper_title} 参考答案",
            subtitle="",
            entries=entries,
        )
        (out / "answers.tex").write_text(ans_tex, encoding="utf-8")
        shutil.copyfile(EXAM_ANS_CLS, out / "exam-answers.cls")
        answers_info = {"tex": "answers.tex", "pdf": None}
        if do_compile:
            build_ans = compile_tex(out / "answers.tex")
            answers_info["build"] = build_ans
            if build_ans.get("ok"):
                answers_info["pdf"] = "answers.pdf"
                answers_info["pages"] = build_ans.get("pages")
    else:
        for name in ("answers.tex", "answers.pdf", "exam-answers.cls"):
            old = out / name
            if old.exists():
                try:
                    old.unlink()
                except Exception:
                    pass

    result = {
        "ir": str(ir_path),
        "out_dir": str(out),
        "tex": str(tex_path),
        "stats": stats,
        "compiled": False,
    }
    if answers_info:
        result["answers"] = answers_info
    if do_compile:
        build = compile_tex(tex_path)
        result["build"] = build
        result["compiled"] = bool(build.get("ok"))
    write_json(out / "render.json", result)
    return result
