"""按魔数（而非扩展名）识别文件真实格式，并探测 PDF/Word/图片结构。"""
from __future__ import annotations

import zipfile
from pathlib import Path

import pymupdf
from PIL import Image

try:
    Image.MAX_IMAGE_PIXELS = None
except Exception:
    pass

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".gif"}
KIND_ZH = {
    "pdf": "PDF",
    "docx": "Word (docx)",
    "doc": "Word (doc)",
    "image": "图片",
    "archive": "压缩包",
    "text": "文本",
    "other": "其他",
}


def raw_magic(path: str | Path) -> str:
    with open(path, "rb") as f:
        head = f.read(16)
    if head.startswith(b"%PDF"):
        return "pdf"
    if head.startswith(b"PK\x03\x04"):
        return "zip"
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "cfb"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"BM"):
        return "bmp"
    if head.startswith(b"GIF8"):
        return "gif"
    if head.startswith(b"II*\x00") or head.startswith(b"MM\x00*"):
        return "tiff"
    if head.startswith(b"RIFF") and b"WEBP" in head:
        return "webp"
    return "other"


def detect_kind(path: str | Path) -> str:
    """返回归一化类型：pdf/docx/doc/image/archive/text/other。"""
    p = Path(path)
    magic = raw_magic(p)
    ext = p.suffix.lower()
    if magic == "pdf":
        return "pdf"
    if magic == "zip":
        try:
            with zipfile.ZipFile(p) as z:
                names = set(z.namelist())
            if "word/document.xml" in names:
                return "docx"
            return "archive"
        except Exception:
            return "other"
    if magic == "cfb":
        # 旧版 .doc：CFB 容器
        return "doc"
    if magic in {"jpeg", "png", "bmp", "gif", "tiff", "webp"}:
        return "image"
    if ext in {".md", ".txt", ".csv", ".json"} or magic == "other" and p.stat().st_size < 5_000_000:
        try:
            raw = p.read_bytes()[:4096]
            if b"\x00" not in raw:
                return "text"
        except Exception:
            pass
    return "other"


def _probe_pdf(path: Path) -> dict:
    d = pymupdf.open(path)
    try:
        pages = d.page_count
        chars_per_page = []
        images = 0
        for i in range(pages):
            page = d[i]
            t = page.get_text("text")
            chars_per_page.append(len(t.strip()))
            images += len(page.get_images(full=True))
        total = sum(chars_per_page)
        with_text = sum(1 for c in chars_per_page if c >= 20)
        text_layer = total >= 40 and (with_text / max(pages, 1)) >= 0.3
        p0 = d[0].rect if pages else None
        return {
            "pages": pages,
            "text_chars": total,
            "pages_with_text": with_text,
            "text_layer": bool(text_layer),
            "embedded_images": images,
            "page_size_pt": [round(p0.width, 1), round(p0.height, 1)] if p0 else None,
        }
    finally:
        d.close()


def _probe_docx(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        try:
            xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
        except KeyError:
            xml = ""
        out["media_count"] = len([n for n in names if n.startswith("word/media/")])
        out["omml_count"] = xml.count("<m:oMath")
        out["table_count"] = xml.count("<w:tbl>")
        out["drawing_count"] = xml.count("<w:drawing")
        out["pict_count"] = xml.count("<w:pict")
        out["xml_chars"] = len(xml)
    return out


def _probe_image(path: Path) -> dict:
    with Image.open(path) as im:
        return {
            "format": im.format,
            "width": im.width,
            "height": im.height,
            "mode": im.mode,
            "exif_orientation": im.getexif().get(274),
        }


def probe(path: str | Path) -> dict:
    """探测单个文件；返回 {kind, ext, size, ...细节}。"""
    p = Path(path)
    kind = detect_kind(p)
    info: dict = {
        "kind": kind,
        "kind_zh": KIND_ZH.get(kind, kind),
        "ext": p.suffix.lower(),
        "size": p.stat().st_size,
        "magic": raw_magic(p),
    }
    # 扩展名与真实类型不符（常见于网盘转存后的改名 docx、.doc 实为文本等）
    ext = p.suffix.lower()
    renamed = False
    if kind == "docx" and ext not in {".docx", ".docm"}:
        renamed = True
    elif kind == "doc" and ext not in {".doc", ".dot"}:
        renamed = True
    elif kind == "pdf" and ext != ".pdf":
        renamed = True
    elif kind == "image" and ext not in IMAGE_EXTS:
        renamed = True
    elif kind in {"text", "other"} and ext in {".doc", ".docx", ".pdf", ".jpg", ".jpeg", ".png"}:
        renamed = True
    if renamed:
        info["renamed"] = True
    try:
        if kind == "pdf":
            info.update(_probe_pdf(p))
        elif kind == "docx":
            info.update(_probe_docx(p))
        elif kind == "image":
            info.update(_probe_image(p))
        elif kind == "archive":
            with zipfile.ZipFile(p) as z:
                info["entries"] = len(z.namelist())
        elif kind == "text":
            raw = p.read_bytes()
            for enc in ("utf-8-sig", "gb18030"):
                try:
                    txt = raw.decode(enc)
                    info["encoding"] = enc
                    info["chars"] = len(txt)
                    break
                except Exception:
                    continue
    except Exception as exc:  # 损坏文件不阻断盘点
        info["probe_error"] = f"{type(exc).__name__}: {exc}"
    return info
