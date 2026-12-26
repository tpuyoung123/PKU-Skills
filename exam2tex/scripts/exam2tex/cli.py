"""exam2tex 命令行入口。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compile import compile_tex
from .extract import extract_any
from .probe import KIND_ZH, probe
from .render import render_ir
from .scan import inventory
from .utils import eprint, human_size


def _fix_stdout():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def cmd_scan(args):
    containers = []
    for item in args.container or []:
        if "=" in item:
            path, label = item.split("=", 1)
        else:
            path, label = item, Path(item).name
        containers.append((path, label))
    courses = []
    for item in args.course or []:
        if "=" in item:
            path, label = item.split("=", 1)
        else:
            path, label = item, Path(item).name
        courses.append((path, label))
    units_extra = []
    for item in args.unit or []:
        parts = item.split("|")
        if len(parts) == 3:
            units_extra.append((parts[1].strip(), parts[2].strip(), parts[0].strip()))
        elif len(parts) == 2:
            units_extra.append((parts[1].strip(), "自定义", parts[0].strip()))
        else:
            raise SystemExit(f"--unit 需要 路径|课程名|来源群 格式：{item}")
    inv = inventory(containers, courses, args.out, units_extra=units_extra)
    print(f"盘点完成：{inv['units']} 个课程单元，{len(inv['records'])} 个文件")
    print(f"  -> {Path(args.out) / 'inventory.md'}")
    print(f"  -> {Path(args.out) / 'inventory.json'}")
    for s in inv["summaries"]:
        print(f"  [{s['group']}] {s['course']}: {s['total_files']} 文件 / 考查候选 {s['exam_files']}"
              f"（PDF 文本 {s['pdf_text']}、扫描 {s['pdf_scanned']}；docx {s['docx']}、doc {s['doc']}；图片 {s['image']}）")


def cmd_probe(args):
    out = []
    for f in args.files:
        info = probe(f)
        info["file"] = str(f)
        out.append(info)
        print(f"== {f}")
        print(f"   真实类型: {info['kind_zh']}（扩展名 {info['ext']}，魔数 {info['magic']}） 大小 {human_size(info['size'])}"
              + ("  [扩展名伪装]" if info.get("renamed") else ""))
        for k in ("pages", "text_chars", "pages_with_text", "text_layer", "embedded_images",
                  "media_count", "omml_count", "table_count", "width", "height", "format", "entries", "chars"):
            if k in info:
                print(f"   {k}: {info[k]}")
        if info.get("probe_error"):
            print(f"   [probe_error] {info['probe_error']}")
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_extract(args):
    crops = args.crop or []
    manifest = extract_any(args.file, args.out, dpi=args.dpi, crops=crops,
                           asset_dir=args.asset_dir, masks=args.mask)
    print(f"抽取完成：{args.file}")
    print(f"  模式: {manifest.get('mode')}")
    print(f"  方法: {manifest.get('extractor')}")
    stats = manifest.get("stats") or {}
    for k in ("pages", "text_chars", "text_layer", "md_chars", "math_spans", "images",
              "tables", "code_lines", "extracted_images", "omml", "media_in_docx",
              "mark_spans_raw"):
        if k in stats:
            print(f"  {k}: {stats[k]}")
    if manifest.get("crops"):
        print(f"  裁剪: " + "、".join(f"{c['name']}({c['size'][0]}×{c['size'][1]})" for c in manifest["crops"]))
    if manifest.get("next_step"):
        print(f"  下一步: {manifest['next_step']}")
    print(f"  -> {Path(args.out) / 'manifest.json'}")


def cmd_render(args):
    res = render_ir(args.ir, args.out, do_compile=not args.no_compile, tex_name=args.tex_name)
    print(f"渲染完成：{res['tex']}")
    print(f"  题数 {res['stats']['questions']}，区块 {res['stats']['blocks']}，小节 {res['stats']['sections']}")
    if "build" in res:
        b = res["build"]
        if b.get("ok"):
            print(f"  编译成功：{b.get('pdf')}（{b.get('pages')} 页）")
        else:
            print("  编译失败：")
            for e in b.get("errors", []):
                print("   ", e)
            sys.exit(2)
    ans = res.get("answers")
    if ans:
        if ans.get("pdf"):
            print(f"  参考答案：answers.tex / answers.pdf（{ans.get('pages')} 页）")
        else:
            print("  参考答案：answers.tex（未编译）")


def cmd_compile(args):
    b = compile_tex(args.tex)
    print(json.dumps(b, ensure_ascii=False, indent=2))
    if not b.get("ok"):
        sys.exit(2)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="exam2tex", description="往年题 → 统一格式 LaTeX 流水线")
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("scan", help="盘点课程文件夹中的往年题")
    ps.add_argument("--container", action="append", help="一级子目录为课程名的容器目录，可写成 路径=标签")
    ps.add_argument("--course", action="append", help="单个课程目录，可写成 路径=来源群")
    ps.add_argument("--unit", action="append", help="显式课程单元：路径|课程名|来源群")
    ps.add_argument("--out", required=True, help="输出目录（inventory.md / inventory.json）")
    ps.set_defaults(func=cmd_scan)

    pp = sub.add_parser("probe", help="探测文件真实格式与结构")
    pp.add_argument("files", nargs="+")
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(func=cmd_probe)

    pe = sub.add_parser("extract", help="源文件归一化并生成机器初稿")
    pe.add_argument("file")
    pe.add_argument("--out", required=True)
    pe.add_argument("--dpi", type=int, default=200, help="PDF 渲染 dpi（默认 200）")
    pe.add_argument("--crop", action="append", help="图片裁剪 name:x0,y0,x1,y1（可多次，原图坐标）")
    pe.add_argument("--mask", action="append", help="裁剪图内抹除区域 name:x0,y0,x1,y1（原图坐标，可多次）")
    pe.add_argument("--asset-dir", help="裁剪图片保存目录（默认 <out>/assets）")
    pe.set_defaults(func=cmd_extract)

    pr = sub.add_parser("render", help="IR YAML → 统一格式 tex 并编译")
    pr.add_argument("ir")
    pr.add_argument("--out", required=True)
    pr.add_argument("--no-compile", action="store_true")
    pr.add_argument("--tex-name", default="exam.tex")
    pr.set_defaults(func=cmd_render)

    pc = sub.add_parser("compile", help="编译单个 tex")
    pc.add_argument("tex")
    pc.set_defaults(func=cmd_compile)
    return p


def main(argv=None):
    _fix_stdout()
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
