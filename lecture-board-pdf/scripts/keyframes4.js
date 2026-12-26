// keyframes4.js — single-pass keyframe-only extraction (I-frames only, -skip_frame nokey).
// One ffmpeg process: [0:v] split -> [a] 32x18 gray thumbs (rawvideo to stdout) + showinfo pts on stderr
//                                 -> [b] 1280px jpgs c_%04d.jpg to outdir.
// After close: select kept keyframes (diff vs last kept >= THR, or MAXGAP elapsed), rename kept -> k_%04d.jpg,
// delete others, write frames.json.
// usage: node keyframes4.js <video> <outdir> [thr=6.0] [maxgap=75] [mindt=12]
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const [video, outdir, thrArg, gapArg, minDtArg] = process.argv.slice(2);
const THR = parseFloat(thrArg || '6.0');
const MAXGAP = parseFloat(gapArg || '75');
const MINDT = parseFloat(minDtArg || '13');
const BIG = THR * 2;
const W = 32, H = 18, N = W * H;
if (!video || !outdir) { console.error('usage: node keyframes4.js <video> <outdir> [thr] [maxgap] [mindt]'); process.exit(1); }
fs.mkdirSync(outdir, { recursive: true });
for (const f of fs.readdirSync(outdir)) if (/^[ck]_\d+\.jpg$/.test(f)) fs.unlinkSync(path.join(outdir, f));

const FF = process.env.FFMPEG_BIN || 'ffmpeg';
const t0 = Date.now();
const fc = `[0:v]split=2[a][b];[a]scale=${W}:${H},format=gray,showinfo[g];[b]scale=1280:-2[j]`;
const r = spawn(FF, ['-hide_banner', '-loglevel', 'info', '-skip_frame', 'nokey', '-i', video,
  '-filter_complex', fc,
  '-map', '[g]', '-an', '-fps_mode', 'passthrough', '-f', 'rawvideo', 'pipe:1',
  '-map', '[j]', '-fps_mode', 'passthrough', '-q:v', '3', '-start_number', '0', path.join(outdir, 'c_%04d.jpg')],
  { stdio: ['ignore', 'pipe', 'pipe'] });

let buf = Buffer.alloc(0);
const times = [];
const thumbs = [];
let errBuf = '';
r.stderr.on('data', d => {
  errBuf += d.toString();
  const lines = errBuf.split('\n');
  errBuf = lines.pop();
  for (const ln of lines) {
    const m = ln.match(/pts_time:([0-9.]+)/);
    if (m) times.push(parseFloat(m[1]));
  }
});
r.stdout.on('data', chunk => {
  buf = Buffer.concat([buf, chunk]);
  while (buf.length >= N) {
    thumbs.push(Buffer.from(buf.subarray(0, N)));
    buf = buf.subarray(N);
  }
});
r.on('close', code => {
  if (code !== 0) { console.error('ffmpeg failed', code); process.exit(1); }
  const cand = thumbs.length;
  if (times.length < cand) console.error('warn: times', times.length, '< cand', cand);
  const tOf = i => (times[i] !== undefined ? times[i] : (i * 0.1));
  const kept = [];
  let lastT = -1e9, last = null;
  for (let i = 0; i < cand; i++) {
    const f = thumbs[i]; const t = tOf(i);
    let sc = 0, keep = false;
    if (!last) keep = true;
    else {
      for (let j = 0; j < N; j++) sc += Math.abs(f[j] - last[j]);
      sc /= N;
      if (sc >= THR || t - lastT >= MAXGAP) {
        if (t - lastT >= MINDT || sc >= BIG) keep = true;
      }
    }
    if (keep) { last = f; lastT = t; kept.push({ idx: i, t: +t.toFixed(2), diff: +sc.toFixed(2) }); }
  }
  const total = fs.readdirSync(outdir).filter(f => /^c_\d+\.jpg$/.test(f)).length;
  if (total !== cand) console.error('warn: jpgs', total, '!= keyframes', cand);
  const keepSet = new Set(kept.map(k => k.idx));
  let n = 0;
  for (let i = 0; i < total; i++) {
    const src = path.join(outdir, 'c_' + String(i).padStart(4, '0') + '.jpg');
    if (!fs.existsSync(src)) continue;
    if (keepSet.has(i)) { n++; fs.renameSync(src, path.join(outdir, 'k_' + String(n).padStart(4, '0') + '.jpg')); }
    else fs.unlinkSync(src);
  }
  kept.forEach((k, i) => { k.file = 'k_' + String(i + 1).padStart(4, '0') + '.jpg'; });
  fs.writeFileSync(path.join(outdir, 'frames.json'), JSON.stringify(kept, null, 1));
  console.log(`keyframes=${cand} kept=${kept.length} last_t=${kept.length ? kept[kept.length - 1].t : '-'} elapsed=${((Date.now() - t0) / 1000).toFixed(0)}s`);
  if (!kept.length) process.exit(1);
});
