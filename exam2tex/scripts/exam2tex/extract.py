"""源文件归一化与机器初稿抽取：Word / PDF / 图片。"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pymupdf
from PIL import Image, ImageOps

from .probe import detect_kind, probe
from .utils import SCRIPTS_DIR, run, sha256_file, write_json

MONO_FONT_RE = re.compile(r"courier|consolas|mono|menlo|inconsolata|sourcecode|simsun_?mono", re.IGNORECASE)


# ---------------------------------------------------------------- Word
def doc_to_docx(src: str | Path, dst: str | Path) -> None:
    """旧版 .doc → .docx：调用 Word COM（Windows）。"""
    src_p = Path(src).resolve()
    dst_p = Path(dst).resolve()
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    script = SCRIPTS_DIR / "doc2docx.ps1"
    wtmp = dst_p.parent / "_wtemp"
    wtmp.mkdir(exist_ok=True)
    res = run([
        "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", str(script), "-Source", str(src_p), "-Dest", str(dst_p),
    ], timeout=90, env={"TEMP": str(wtmp), "TMP": str(wtmp)})
    shutil.rmtree(wtmp, ignore_errors=True)
    if res.returncode != 0 or not dst_p.exists():
        raise RuntimeError(f"Word COM 转换失败：{res.stdout[-400:]}")


def normalize_docx(src: str | Path, work_dir: Path) -> tuple[Path, str]:
    """把任意 Word 源文件（docx / 改名 docx / doc）归一为可被 pandoc 读取的 .docx。"""
    src_p = Path(src)
    kind = detect_kind(src_p)
    work_dir.mkdir(parents=True, exist_ok=True)
    if kind == "docx":
        if src_p.suffix.lower() == ".docx":
            return src_p, "docx（原样）"
        target = work_dir / "_normalized.docx"
        shutil.copyfile(src_p, target)
        return target, f"扩展名为 {src_p.suffix}，按魔数识别为 docx，已复制为 .docx"
    if kind == "doc":
        target = work_dir / "_normalized.docx"
        # 若外部已提前转换（例如受限环境下手动跑 scripts/doc2docx.ps1），直接复用
        if target.exists() and target.stat().st_size > 0 and target.stat().st_mtime >= src_p.stat().st_mtime:
            return target, "复用已转换的 _normalized.docx（旧版 .doc）"
        # 先复制为纯 ASCII 临时名：Word COM 对网盘导出的中文长路径/特殊符号路径易报“无法读取文件”
        tmp_src = work_dir / "source.doc"
        shutil.copyfile(src_p, tmp_src)
        doc_to_docx(tmp_src, target)
        return target, "旧版 .doc，经 Word COM 转为 .docx（先复制为临时路径）"
    raise ValueError(f"不是 Word 文档：{src_p}")


def _clean_spans(md: str) -> str:
    """去掉 pandoc 的 mark / underline / HTML 高亮标记，保留文字。"""
    prev = None
    text = md
    while prev != text:
        prev = text
        text = re.sub(r"\[([^\[\]]*)\]\{\.(?:mark|underline|smallcaps)\}", r"\1", text)
    text = re.sub(r"<u>(.*?)</u>", r"\1", text, flags=re.S)
    text = re.sub(r'<span class="mark">(.*?)</span>', r"\1", text, flags=re.S)
    text = re.sub(r"<img[^>]*src=\"([^\"]+)\"[^>]*/>",
                  lambda m: f"![]({Path(m.group(1)).as_posix()})", text)
    return text


def extract_docx(src: str | Path, out_dir: str | Path) -> dict:
    import pypandoc

    src_p = Path(src)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    media_dir = out / "media"
    if media_dir.exists():
        shutil.rmtree(media_dir)
    docx_path, norm_note = normalize_docx(src_p, out / "normalized")
    raw_md = out / "source.md"
    pypandoc.convert_file(
        str(docx_path),
        "markdown+tex_math_dollars-smart",
        format="docx",
        outputfile=str(raw_md),
        extra_args=["--wrap=none", f"--extract-media={media_dir}"],
    )
    raw = raw_md.read_text(encoding="utf-8")
    clean = _clean_spans(raw)
    (out / "clean.md").write_text(clean, encoding="utf-8")

    media_files = []
    if media_dir.exists():
        for p in sorted(media_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(out).as_posix()
                media_files.append({"path": rel, "size": p.stat().st_size})

        def _fix_img_link(m: re.Match) -> str:
            alt, target = m.group(1), m.group(2).strip()
            norm = target.replace("\\", "/")
            for mi in media_files:
                mp = mi["path"]
                if norm.endswith(mp) or norm.endswith("/" + Path(mp).name):
                    # 仅文件名匹配可能重名；优先用包含 media/ 的完整相对路径
                    return f"![{alt}]({mp})"
            return m.group(0)

        clean = re.sub(r"!\[([^\]]*)\]\(([^)\n]+)\)", _fix_img_link, clean)
        raw = re.sub(r"!\[([^\]]*)\]\(([^)\n]+)\)", _fix_img_link, raw)
        raw_md.write_text(raw, encoding="utf-8")
        (out / "clean.md").write_text(clean, encoding="utf-8")

    probe_info = probe(src_p)
    manifest = {
        "source": {
            "file": str(src_p),
            "name": src_p.name,
            "sha256": sha256_file(src_p),
            "size": src_p.stat().st_size,
            "probe": probe_info,
        },
        "extractor": "pandoc docx → markdown+tex_math_dollars（OMML→LaTeX）",
        "mode": "word",
        "normalization": norm_note,
        "outputs": {
            "source_md": "source.md",
            "clean_md": "clean.md",
            "media": [m["path"] for m in media_files],
        },
        "stats": {
            "md_chars": len(clean),
            "math_spans": clean.count("$") // 2,
            "images": len(media_files),
            "tables": len(re.findall(r"^\s*[-+]{3,}", clean, flags=re.M)),
            "omml": probe_info.get("omml_count"),
            "media_in_docx": probe_info.get("media_count"),
            "mark_spans_raw": raw.count(".mark") + raw.count("<u>"),
        },
    }
    write_json(out / "manifest.json", manifest)
    return manifest


# ---------------------------------------------------------------- PDF
def _page_lines(page) -> list[dict]:
    """按阅读顺序返回行：{text, x0, y0, mono_ratio}。"""
    d = page.get_text("dict")
    out = []
    for block in d.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(s.get("text", "") for s in spans)
            if not text.strip():
                continue
            total = sum(len(s.get("text", "")) for s in spans)
            mono = sum(len(s.get("text", "")) for s in spans
                       if MONO_FONT_RE.search(s.get("font", "")))
            out.append({
                "text": text.rstrip(),
                "x0": line["bbox"][0],
                "y0": line["bbox"][1],
                "mono_ratio": (mono / total) if total else 0.0,
            })
    out.sort(key=lambda l: (round(l["y0"], 1), l["x0"]))
    return out


def extract_pdf(src: str | Path, out_dir: str | Path, dpi: int = 200) -> dict:
    src_p = Path(src)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    probe_info = probe(src_p)
    doc = pymupdf.open(src_p)
    try:
        manifest = {
            "source": {
                "file": str(src_p),
                "name": src_p.name,
                "sha256": sha256_file(src_p),
                "size": src_p.stat().st_size,
                "probe": probe_info,
            },
        }
        if probe_info.get("text_layer"):
            md_lines: list[str] = []
            media_dir = out / "media"
            media_dir.mkdir(exist_ok=True)
            n_imgs = 0
            code_lines = 0
            for i in range(doc.page_count):
                page = doc[i]
                md_lines.append(f"<!-- page {i + 1} -->")
                lines = _page_lines(page)
                page_left = min((ln["x0"] for ln in lines), default=0.0)
                in_code = False
                for ln in lines:
                    stripped = ln["text"].strip()
                    indented = ln["x0"] - page_left > 8
                    code_like = (
                        stripped.endswith((";", "{", "}"))
                        or stripped.startswith(("#", "//", "/*", "*"))
                        or "printf(" in stripped
                    )
                    # 该 PDF 的 ASCII 全部使用 Courier 字体，故代码行还需缩进或句法特征
                    is_code = (
                        len(stripped) >= 3
                        and ln["mono_ratio"] >= 0.65
                        and (indented or code_like)
                    )
                    if is_code and not in_code:
                        md_lines.append("```")
                        in_code = True
                    elif not is_code and in_code:
                        md_lines.append("```")
                        in_code = False
                    if is_code:
                        code_lines += 1
                    md_lines.append(ln["text"])
                if in_code:
                    md_lines.append("```")
                md_lines.append("")
                # 保存嵌入图片
                for j, im in enumerate(page.get_images(full=True)):
                    xref = im[0]
                    try:
                        pix = doc.extract_image(xref)
                        ext = pix.get("ext", "png")
                        fn = media_dir / f"p{i + 1}_{j + 1}.{ext}"
                        fn.write_bytes(pix["image"])
                        n_imgs += 1
                    except Exception:
                        continue
            (out / "source.md").write_text("\n".join(md_lines), encoding="utf-8")
            (out / "clean.md").write_text("\n".join(md_lines), encoding="utf-8")
            manifest.update({
                "extractor": "PyMuPDF 文字层抽取（等宽字体识别为代码行，嵌入图另存）",
                "mode": "text_pdf",
                "outputs": {"source_md": "source.md", "media": f"media/（{n_imgs} 个）"},
                "stats": {
                    **probe_info,
                    "code_lines": code_lines,
                    "extracted_images": n_imgs,
                },
            })
        else:
            pages_dir = out / "pages"
            pages_dir.mkdir(exist_ok=True)
            rendered = []
            for i in range(doc.page_count):
                page = doc[i]
                pix = page.get_pixmap(dpi=dpi)
                fn = pages_dir / f"page-{i + 1:02d}.png"
                pix.save(fn)
                rendered.append(fn.relative_to(out).as_posix())
            manifest.update({
                "extractor": f"PyMuPDF 渲染 {dpi} dpi → PNG（扫描版，无文字层）",
                "mode": "scanned_pdf",
                "outputs": {"pages": rendered},
                "stats": probe_info,
                "next_step": "对 pages/*.png 做视觉转写（VLM/人工）或 OCR，再写入 exam.yaml 的 blocks",
            })
        write_json(out / "manifest.json", manifest)
        return manifest
    finally:
        doc.close()


# ---------------------------------------------------------------- 图片
def extract_image(src: str | Path, out_dir: str | Path, crops: list[str] | None = None,
                  asset_dir: str | Path | None = None, masks: list[str] | None = None) -> dict:
    src_p = Path(src)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    mask_map: dict[str, list[tuple[int, int, int, int]]] = {}
    for spec in masks or []:
        name, box_s = spec.split(":", 1)
        box = tuple(int(float(v)) for v in box_s.split(","))
        mask_map.setdefault(name, []).append(box)  # type: ignore[arg-type]
    with Image.open(src_p) as raw:
        exif_orientation = raw.getexif().get(274)
        im = ImageOps.exif_transpose(raw)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        page_path = out / "page.png"
        im.save(page_path, optimize=True)
        W, H = im.size
        crop_records = []
        if crops:
            adir = Path(asset_dir) if asset_dir else out / "assets"
            adir.mkdir(parents=True, exist_ok=True)
            for spec in crops:
                # 形如 "q2_pipe:100,500,950,980"
                name, box_s = spec.split(":", 1)
                x0, y0, x1, y1 = [int(float(v)) for v in box_s.split(",")]
                x0, y0 = max(0, x0), max(0, y0)
                x1, y1 = min(W, x1), min(H, y1)
                crop = im.crop((x0, y0, x1, y1)).copy()
                # 可选遮罩：用裁剪图四角中位色抹去手写题号/杂迹（原图坐标）
                for mx0, my0, mx1, my1 in mask_map.get(name, []):
                    rx0, ry0 = max(mx0, x0) - x0, max(my0, y0) - y0
                    rx1, ry1 = min(mx1, x1) - x0, min(my1, y1) - y0
                    if rx1 <= rx0 or ry1 <= ry0:
                        continue
                    cw, ch = crop.size
                    # 用遮罩四周邻域的像素中位色填充，避免留下色差方块
                    samples = []
                    stepx = max(1, (rx1 - rx0) // 8)
                    stepy = max(1, (ry1 - ry0) // 8)
                    for sx in range(max(rx0 - 10, 0), min(rx1 + 10, cw), stepx):
                        for sy in (ry0 - 8, ry1 + 8):
                            if 0 <= sy < ch:
                                samples.append(crop.getpixel((sx, sy)))
                    for sy in range(max(ry0 - 10, 0), min(ry1 + 10, ch), stepy):
                        for sx in (rx0 - 8, rx1 + 8):
                            if 0 <= sx < cw:
                                samples.append(crop.getpixel((sx, sy)))
                    if samples:
                        if isinstance(samples[0], tuple):
                            fill = tuple(sorted(p[i] for p in samples)[len(samples) // 2] for i in range(3))
                        else:
                            fill = sorted(samples)[len(samples) // 2]
                    else:
                        pts = [crop.getpixel((2, 2)), crop.getpixel((cw - 3, 2)),
                               crop.getpixel((2, ch - 3)), crop.getpixel((cw - 3, ch - 3))]
                        fill = tuple(sorted(p[i] for p in pts)[1] for i in range(3)) if isinstance(pts[0], tuple) else pts[0]
                    crop.paste(fill, (rx0, ry0, rx1, ry1))
                fn = adir / f"{name}.png"
                crop.save(fn, optimize=True)
                crop_records.append({
                    "name": name, "box": [x0, y0, x1, y1],
                    "size": [x1 - x0, y1 - y0],
                    "masks": mask_map.get(name, []),
                    "saved": str(fn),
                })
    probe_info = probe(src_p)
    manifest = {
        "source": {
            "file": str(src_p),
            "name": src_p.name,
            "sha256": sha256_file(src_p),
            "size": src_p.stat().st_size,
            "probe": probe_info,
        },
        "extractor": "Pillow EXIF 校正 → page.png" + ("；+ 区域裁剪" if crops else ""),
        "mode": "image",
        "outputs": {"page": "page.png", "size": [W, H], "exif_orientation": exif_orientation},
        "crops": crop_records,
        "stats": probe_info,
        "next_step": "手写/拍摄题：视觉转写（VLM/人工）；印刷体可先 OCR 再校对",
    }
    write_json(out / "manifest.json", manifest)
    return manifest


def extract_any(src: str | Path, out_dir: str | Path, dpi: int = 200,
                crops: list[str] | None = None, asset_dir: str | Path | None = None,
                masks: list[str] | None = None) -> dict:
    kind = detect_kind(src)
    if kind in {"docx", "doc"}:
        return extract_docx(src, out_dir)
    if kind == "pdf":
        return extract_pdf(src, out_dir, dpi=dpi)
    if kind == "image":
        return extract_image(src, out_dir, crops=crops, asset_dir=asset_dir, masks=masks)
    raise ValueError(f"暂不支持的类型 {kind}：{src}")
