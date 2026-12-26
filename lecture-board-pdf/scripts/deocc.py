#!/usr/bin/env python
# deocc.py — 板书图片去人物遮挡：按「内容时代窗口」抽帧 → 时域中值 → 生成干净整板 → 替换分块面板 p_*。
#
# 用法:
#   python deocc.py <date> [--apply] [--step 8] [--min-frames 8] [--max-win 1800]
#   例: python deocc.py <date> --apply
#
# 做法:
#   1) 读 OUT/板书/<date>/manifest.json (crop y0,h) 与 OUT/板书_精编/<date>/manifest.json (items: r_* -> src b_*, time)；
#      每张 r_* 的「内容时代窗口」= [t_i, 下一张 r_*/s_* 的时间)（上限 max-win 秒）。
#   2) 对整讲视频按 fps=1/step 采样一次（crop=1920:h:0:y0 黑板区），缓存在 WORK/occ_frames/<date>/。
#   3) 每个 r_*：取窗口内采样帧，算 160x40 灰度缩略图与目标(板书/<date>/<src>)的平均绝对差 d；
#      - 若 min_d > 10 → 跳过（目标帧在窗口内找不到可靠匹配）；
#      - 若 p90-p10 < 1.5 或 median(d) <= 6.0（窗口内内容漂移小）→ 使用整窗帧；
#      - 否则选 d <= min_d + max(2.0, 0.5*min_d) 的帧（内容与目标一致）；
#      - 选帧数 < min_frames(8) → 跳过；超过 120 帧等间隔采样到 ≤120 帧；最后逐像素取中值。
#   4) 输出 OUT/去遮挡/<date>/<label>_clean.jpg（1920×h 干净整板）+ report.json 统计。
#   5) --apply: 把 板书_分块/<date>/ 中 src_label==该 label 的 p_* 替换为从干净整板按同一几何切出的面板
#      （X1=590, X2=1320, relY=361-y0）；原图备份到 OUT/去遮挡/<date>/orig/<pfile>。
#
# 环境变量: OUT_DIR / WORK_DIR / REPLAY_DIR（默认相对目录 ./outputs、./work、./replays）
import os, sys, json, glob, subprocess, math, shutil
import numpy as np
import cv2

OUT = os.environ.get('OUT_DIR', './outputs')
WORK = os.environ.get('WORK_DIR', './work')
REC = os.environ.get('REPLAY_DIR', './replays')
X1, X2, YABS = 590, 1320, 361
POS = ['LU', 'CU', 'RU', 'LL', 'CL', 'RL']


def tsec(s):
    h, m, sec = [int(x) for x in s.split('-')]
    return h * 3600 + m * 60 + sec


def hms(t):
    t = int(t); return f"{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}"


def parse_time_str(s):
    # 'HH:MM:SS' 或 'HH-MM-SS'
    p = s.replace('-', ':').split(':')
    return int(p[0]) * 3600 + int(p[1]) * 60 + int(p[2])


def imread_u(p):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite_u(p, img, q=92):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    ok, buf = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    buf.tofile(p)


def thumb(img):
    g = cv2.cvtColor(cv2.resize(img, (160, 40), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    return g.astype(np.float32)


def sample_frames(date, video, y0, h, step):
    """whole-lecture sampling at fps=1/step -> WORK/occ_frames/<date>/f_%05d.jpg ; frame k ~ time k*step"""
    fdir = os.path.join(WORK, 'occ_frames', date)
    if os.path.isdir(fdir) and len(glob.glob(os.path.join(fdir, 'f_*.jpg'))) > 10:
        return fdir
    os.makedirs(fdir, exist_ok=True)
    cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', video,
           '-vf', f'fps=1/{step},crop=1920:{h}:0:{y0}', '-q:v', '2',
           os.path.join(fdir, 'f_%05d.jpg')]
    print('sampling:', ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    return fdir


def main():
    args = sys.argv[1:]
    if not args:
        print('usage: python deocc.py <date> [--apply] [--step 8] [--min-frames 8] [--max-win 1800]')
        sys.exit(1)
    date = args[0]
    apply_repl = False; step = 8; min_frames = 8; max_win = 1800
    i = 1
    while i < len(args):
        a = args[i]
        if a == '--apply': apply_repl = True; i += 1
        elif a == '--step': step = int(args[i + 1]); i += 2
        elif a == '--min-frames': min_frames = int(args[i + 1]); i += 2
        elif a == '--max-win': max_win = int(args[i + 1]); i += 2
        else: i += 1

    out_date = os.path.join(OUT, '去遮挡', date)
    os.makedirs(out_date, exist_ok=True)

    bm = json.load(open(os.path.join(OUT, '板书', date, 'manifest.json'), encoding='utf8'))
    y0, h = bm['crop']['y0'], bm['crop']['h']
    relY = YABS - y0
    cols = [(0, X1), (X1, X2), (X2, 1920)]
    rows = [(0, relY), (relY, h)]

    rm = json.load(open(os.path.join(OUT, '板书_精编', date, 'manifest.json'), encoding='utf8'))
    items = rm['items'] if isinstance(rm, dict) else rm
    # boundaries: r_* times + s_* times (from filenames)
    times = set()
    for it in items:
        times.add(parse_time_str(it['time']))
    for f in glob.glob(os.path.join(OUT, '板书_精编', date, 's_*.jpg')):
        try: times.add(parse_time_str(os.path.basename(f).rsplit('_', 1)[1][:-4]))
        except Exception: pass
    times = sorted(times)

    vids = glob.glob(os.path.join(REC, f'*{date}*.mp4'))
    if not vids:
        print('ERROR no mp4 matching', date, 'in', REC); sys.exit(2)
    video = vids[0]
    fdir = sample_frames(date, video, y0, h, step)
    files = sorted(glob.glob(os.path.join(fdir, 'f_*.jpg')))
    print(f'{date}: sampled frames={len(files)} (step={step}s), y0={y0} h={h} relY={relY}', flush=True)

    # panels manifest for --apply
    pm_path = os.path.join(OUT, '板书_分块', date, 'manifest.json')
    pm = json.load(open(pm_path, encoding='utf8')) if os.path.exists(pm_path) else []

    report = {'date': date, 'crop': {'y0': y0, 'h': h}, 'step': step, 'items': []}
    for it in items:
        fname = it['file']          # e.g. r_001_01-32-05.jpg
        label = '_'.join(fname.split('_')[:2])  # r_001
        t0 = parse_time_str(it['time'])
        nxt = [t for t in times if t > t0]
        t1 = min(nxt[0], t0 + max_win) if nxt else t0 + max_win
        rec = {'label': label, 'file': fname, 'time': hms(t0), 'src': it.get('src', ''),
               'window': [hms(t0), hms(t1)]}
        src_path = os.path.join(OUT, '板书', date, it.get('src', ''))
        if not os.path.exists(src_path):
            rec['status'] = 'skip(no src)'; report['items'].append(rec); print(label, rec['status']); continue
        tgt = imread_u(src_path)
        tg = thumb(tgt)
        # frames in window
        idx = [k for k in range(len(files)) if t0 <= k * step < t1]
        rec['n_window'] = len(idx)
        diffs = []
        for k in idx:
            im = cv2.imread(files[k])
            diffs.append(float(np.mean(np.abs(thumb(im) - tg))))
        if not diffs:
            rec['status'] = 'skip(no frames)'; report['items'].append(rec); print(label, rec['status']); continue
        diffs = np.array(diffs)
        min_d = float(diffs.min())
        # 选「内容与目标一致」的帧：近似单峰(全窗恒定)全取；否则 thr = min_d + max(2.0, 0.5*min_d)；
        # 若 min_d 太大（无可靠匹配，如目标帧被严重遮挡/状态太短）则跳过。
        mn = float(diffs.min())
        if mn > 10:
            rec['status'] = f'skip(min_d {mn:.1f} too high)'; report['items'].append(rec)
            print(label, rec['status']); continue
        if (np.percentile(diffs, 90) - np.percentile(diffs, 10)) < 1.5 or float(np.median(diffs)) <= 6.0:
            # 全窗内容漂移小：用整窗帧（教师位置更多样，去遮挡更彻底）
            jsel = np.arange(len(diffs)); thr = float(diffs.max())
        else:
            thr = mn + max(2.0, 0.5 * mn)
            jsel = np.where(diffs <= thr)[0]
        sel = [idx[j] for j in jsel]
        rec.update({'min_d': round(min_d, 2), 'thr': round(thr, 2), 'n_sel': len(sel)})
        if len(sel) < min_frames:
            rec['status'] = f'skip(few frames {len(sel)}<{min_frames})'; report['items'].append(rec); print(label, rec['status']); continue
        # cap to 120 evenly
        if len(sel) > 120:
            stride = math.ceil(len(sel) / 120)
            sel = sel[::stride][:120]
        stack = np.stack([cv2.imread(files[k]) for k in sel])
        med = np.median(stack, axis=0).astype(np.uint8)
        # ghost metric: temporal std on subsample
        sub = stack[::max(1, len(stack) // 60)].astype(np.float32).mean(axis=3)
        std = sub.std(axis=0)
        ghost_frac = float((std > 25).mean())
        rec.update({'n_used': len(sel), 'ghost_frac': round(ghost_frac, 4),
                    'sel_time': [hms(sel[0] * step), hms(sel[-1] * step)]})
        imwrite_u(os.path.join(out_date, f'{label}_clean.jpg'), med)
        # replace panels with src_label == label
        replaced = []
        if apply_repl:
            for p in pm:
                if p.get('src_label') == label and p.get('pos') in POS:
                    pi = POS.index(p['pos']); r_, c_ = pi // 3, pi % 3
                    xa, xb = cols[c_]; ya, yb = rows[r_]
                    ww = max(16, ((xb - xa) // 2) * 2); hh = max(16, ((yb - ya) // 2) * 2)  # 与 panel_split 一致：偶数取整
                    crop = med[ya:ya + hh, xa:xa + ww]
                    pf = os.path.join(OUT, '板书_分块', date, p['file'])
                    if not os.path.exists(pf):
                        continue
                    orig = imread_u(pf)
                    if orig is None or orig.shape[:2] != crop.shape[:2]:
                        rec.setdefault('warn', []).append(f'dim mismatch {p["file"]}: {None if orig is None else orig.shape[:2]} vs {crop.shape[:2]}')
                        continue
                    bak = os.path.join(out_date, 'orig', p['file'])
                    if not os.path.exists(bak):
                        os.makedirs(os.path.dirname(bak), exist_ok=True)
                        shutil.copyfile(pf, bak)
                    imwrite_u(pf, crop)
                    replaced.append(p['file'])
        rec['replaced'] = replaced
        rec['status'] = 'ok' if not apply_repl else ('replaced ' + str(len(replaced)) + ' p')
        report['items'].append(rec)
        print(label, rec['status'], 'min_d=%.2f thr=%.2f sel=%d ghost=%.4f win=%s..%s sel=%s..%s' % (
            min_d, thr, rec.get('n_used', 0), ghost_frac, rec['window'][0], rec['window'][1],
            rec.get('sel_time', ['', ''])[0], rec.get('sel_time', ['', ''])[1]), flush=True)

    json.dump(report, open(os.path.join(out_date, 'report.json'), 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print('report saved', os.path.join(out_date, 'report.json'))


if __name__ == '__main__':
    main()
