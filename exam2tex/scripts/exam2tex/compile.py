"""XeLaTeX 编译与校验（跨平台，无本地路径依赖）。"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pymupdf


def find_xelatex() -> str:
    """按 环境变量 XELATEX → PATH 的顺序定位 xelatex。"""
    cand = os.environ.get("XELATEX", "").strip().strip('"')
    if cand:
        p = Path(cand)
        if p.is_file():
            return str(p)
        found = shutil.which(cand)
        if found:
            return found
    for name in ("xelatex", "xelatex.exe"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError(
        "未找到 xelatex。请安装 TeX Live（含 ctex），并确保 xelatex 在 PATH 中，"
        "或设置环境变量 XELATEX 指向 xelatex 可执行文件。"
    )


def _decode_log(raw: bytes) -> str:
    try:
        text = raw.decode("utf-8")
        if "\ufffd" not in text:
            return text
    except Exception:
        pass
    for enc in ("gb18030", "cp936", "latin-1"):
        try:
            return raw.decode(enc, errors="replace")
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace")


def compile_tex(tex_path: str | Path, passes: int = 2, timeout: int = 240) -> dict:
    tex_path = Path(tex_path).resolve()
    cwd = tex_path.parent
    exe = find_xelatex()
    env = os.environ.copy()
    env["PATH"] = str(Path(exe).parent) + os.pathsep + env.get("PATH", "")
    # 为子进程提供可写的独立 TEMP/TMP，避免受限环境中 xdvipdfmx 崩溃或字体缓存异常
    tmp_dir = cwd / "._textmp"
    tmp_dir.mkdir(exist_ok=True)
    env["TEMP"] = str(tmp_dir)
    env["TMP"] = str(tmp_dir)

    logs = []
    last_code = None
    for i in range(passes):
        pass_log = cwd / f"_pass{i + 1}.log"
        with open(pass_log, "wb") as fh:
            try:
                proc = subprocess.run(
                    [exe, "-interaction=nonstopmode", "-halt-on-error", tex_path.name],
                    cwd=str(cwd), env=env, stdout=fh, stderr=subprocess.STDOUT,
                    timeout=timeout,
                )
                last_code = proc.returncode
            except subprocess.TimeoutExpired:
                last_code = -1
                fh.write(b"\n! TIMEOUT\n")
        logs.append(_decode_log(pass_log.read_bytes()))
        try:
            pass_log.unlink()
        except Exception:
            pass
        if last_code != 0:
            break
    shutil.rmtree(tmp_dir, ignore_errors=True)
    console = "\n".join(logs)
    (cwd / "build.log").write_text(console, encoding="utf-8")

    err_lines = []
    for line in console.splitlines():
        if line.startswith("!") or "Error:" in line or "Emergency stop" in line:
            err_lines.append(line.strip())
    pdf_path = tex_path.with_suffix(".pdf")
    info = {
        "ok": bool(last_code == 0 and pdf_path.exists()),
        "returncode": last_code,
        "xelatex": exe,
        "pdf": str(pdf_path) if pdf_path.exists() else None,
        "errors": err_lines[:10],
    }
    if pdf_path.exists():
        try:
            d = pymupdf.open(pdf_path)
            info["pages"] = d.page_count
            d.close()
        except Exception as exc:
            info["pages_error"] = str(exc)
        for ext in (".aux", ".out", ".toc", ".log"):
            aux = tex_path.with_suffix(ext)
            if aux.exists():
                try:
                    aux.unlink()
                except Exception:
                    pass
    return info
