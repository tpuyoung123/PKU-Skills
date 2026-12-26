#!/usr/bin/env python
# splice_transcript.py — 用重转（relisten）结果回填 transcript.json/.txt/.srt（可复用工具）
#
# 用法:
#   python splice_transcript.py <lectures_root> <windows.json> [--apply] [--tag splice]
#          [--raw-dir <dir>] [--tol 0.5] [--backup-root <dir>]
#
# windows.json 结构（list）:
# [
#   {"date": "YYYY-MM-DD", "label": "W1", "window": ["02:15:03", "02:16:58"],
#    "segments": [{"t0": 8103.2, "t1": 8106.0, "text": "..."}, ...]},
#   ...
# ]
#   - window: 需要替换的时间窗 [起, 止]（检查报告/人工复核给出的问题区间）
#   - segments: 该窗重转得到的绝对时间分段（秒；t0/t1 以整讲视频起点为 0）
#   - 同一 date 可有多个 window；不同 date 可混在同一 list
#
# 规则（踩坑后固化）:
#   1) 只删除「中点落在 window 内（±tol）」的原 segments —— 不要用 overlap 判断，
#      否则会把仅有零点几秒擦边的相邻段整段删掉，导致窗外内容丢失；
#   2) 新段取「中点落在 [R0-2, R1+2]」的重转段，并裁剪到 [R0,R1]（R0/R1 为被删首/末段的边界）；
#      丢弃裁剪后 <0.5s 或空文本的段；替换后按 t0 排序；
#   3) 重写 transcript.json / transcript.txt（[HH:MM:SS] text）/ transcript.srt（HH:MM:SS,mmm --> ...）；
#   4) 若给了 --raw-dir 且其中存在 <date>.transcript.{txt,srt}，同步覆盖（raw 是只含前 14 讲的旧副本时自动跳过不存在日期）；
#   5) 首次 --apply 时备份原 transcript.{json,txt,srt} 到 <lectures_root>/_before_<tag>/<date>/（已存在则不覆盖备份）；
#   6) 末尾打印逐窗 removed/inserted 数量与总段数变化；建议随后做校验（时间戳有序、txt 与 json 对齐、srt 条数=段数）。
#
# 依赖：仅 Python 标准库。中文路径正常。
import os, sys, json, re, shutil

def s2s(x):
    h, m, s = [int(v) for v in x.split(':')]
    return h * 3600 + m * 60 + s

def hms(x):
    x = max(0, int(x)); return f"{x//3600:02d}:{(x%3600)//60:02d}:{x%60:02d}"

def srt_t(x):
    ms = int(round(max(0.0, x) * 1000))
    h = ms // 3600000; ms %= 3600000; m = ms // 60000; ms %= 60000; s = ms // 1000; ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def main():
    if len(sys.argv) < 3:
        print(__doc__ or 'usage: splice_transcript.py <lectures_root> <windows.json> [--apply] [--tag splice] [--raw-dir DIR] [--tol 0.5] [--backup-root DIR]')
        sys.exit(1)
    lectures_root = sys.argv[1]; wpath = sys.argv[2]
    apply = False; tag = 'splice'; raw_dir = None; tol = 0.5; backup_root = None
    i = 3
    while i < len(sys.argv):
        a = sys.argv[i]
        if a == '--apply': apply = True; i += 1
        elif a == '--tag': tag = sys.argv[i + 1]; i += 2
        elif a == '--raw-dir': raw_dir = sys.argv[i + 1]; i += 2
        elif a == '--tol': tol = float(sys.argv[i + 1]); i += 2
        elif a == '--backup-root': backup_root = sys.argv[i + 1]; i += 2
        else: i += 1
    if backup_root is None:
        backup_root = os.path.join(lectures_root, f'_before_{tag}')
    wins = json.load(open(wpath, encoding='utf8'))
    by_date = {}
    for w in wins:
        by_date.setdefault(w['date'], []).append(w)
    for date in sorted(by_date):
        ws = sorted(by_date[date], key=lambda x: s2s(x['window'][0]))
        tj = os.path.join(lectures_root, date, 'transcript.json')
        tt = os.path.join(lectures_root, date, 'transcript.txt')
        ts = os.path.join(lectures_root, date, 'transcript.srt')
        if not os.path.exists(tj):
            print('ERROR missing transcript:', tj); sys.exit(2)
        j = json.load(open(tj, encoding='utf8'))
        orig = j['segments']
        segs = [dict(s) for s in orig]
        plan = []
        for w in ws:
            a = s2s(w['window'][0]); b = s2s(w['window'][1])
            rem_idx = [k for k, s in enumerate(segs) if a - tol <= (s['t0'] + s['t1']) / 2.0 <= b + tol]
            if not rem_idx:
                print(f'WARN {date} {w.get("label","")} [{w["window"][0]}–{w["window"][1]}]: no original segment midpoint inside window'); continue
            R0 = segs[rem_idx[0]]['t0']; R1 = segs[rem_idx[-1]]['t1']
            new = []
            for s in w.get('segments', []):
                m = (s['t0'] + s['t1']) / 2.0
                if R0 - 2.0 <= m <= R1 + 2.0:
                    t0 = max(s['t0'], R0); t1 = min(s['t1'], R1)
                    if (t1 - t0) >= 0.5 and str(s.get('text', '')).strip():
                        new.append({'t0': round(t0, 2), 't1': round(t1, 2), 'text': str(s['text']).strip()})
            if not new:
                print(f'WARN {date} {w.get("label","")}: no relisten segment in [{hms(R0)}–{hms(R1)}] -> skip'); continue
            plan.append((w, rem_idx[0], rem_idx[-1], R0, R1, new, len(rem_idx), len(new)))
            segs = segs[:rem_idx[0]] + new + segs[rem_idx[-1] + 1:]
        print(f'{date}: {[ (p[0].get("label",""), hms(p[3]), hms(p[4]), p[6], "->", p[7]) for p in plan ]}')
        print(f'  segments {len(orig)} -> {len(segs)}')
        if not apply:
            print('  (dry-run; add --apply to write)'); continue
        # backup once
        bdir = os.path.join(backup_root, date); os.makedirs(bdir, exist_ok=True)
        for f in (tj, tt, ts):
            if os.path.exists(f):
                b = os.path.join(bdir, os.path.basename(f))
                if not os.path.exists(b): shutil.copyfile(f, b)
        segs.sort(key=lambda s: s['t0'])
        j['segments'] = segs
        json.dump(j, open(tj, 'w', encoding='utf8'), ensure_ascii=False, indent=1)
        with open(tt, 'w', encoding='utf8') as f:
            for s in segs: f.write(f"[{hms(s['t0'])}] {s['text']}\n")
        with open(ts, 'w', encoding='utf8') as f:
            for n, s in enumerate(segs, 1): f.write(f"{n}\n{srt_t(s['t0'])} --> {srt_t(s['t1'])}\n{s['text']}\n\n")
        if raw_dir:
            for ext, src in (('txt', tt), ('srt', ts)):
                dst = os.path.join(raw_dir, f'{date}.transcript.{ext}')
                if os.path.exists(dst): shutil.copyfile(src, dst)
        print(f'  written {tj} (+txt/srt{" + raw" if raw_dir else ""}); backup: {bdir}')

if __name__ == '__main__':
    main()
