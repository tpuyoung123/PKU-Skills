// board_extract.js — extract blackboard crop snapshots for blackboard lectures.
// usage: node board_extract.js <date> [<date> ...]   (or set DATES="YYYY-MM-DD ...")
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const WORKR = process.env.WORK_DIR || './work';
const LEC = WORKR + '/lectures';
const REC = process.env.REPLAY_DIR || './replays';
const OUT = (process.env.OUT_DIR || './outputs') + '/板书';
const TMP = WORKR + '/board_tmp';
const dates = process.argv.slice(2).length ? process.argv.slice(2) : (process.env.DATES ? process.env.DATES.split(/\s+/).filter(Boolean) : []);
if (!dates.length) { console.error('usage: node board_extract.js <date> [<date> ...]   (or DATES="YYYY-MM-DD ...")'); process.exit(1); }
function findVideo(recDir, date) {
  const f = fs.readdirSync(recDir).find(x => x.toLowerCase().endsWith('.mp4') && x.includes(date));
  if (!f) throw new Error('No mp4 matching ' + date + ' in ' + recDir);
  return path.join(recDir, f);
}

const DIFF_KEEP = parseFloat(process.env.DIFF_KEEP || '4.5');   // mean abs diff (0-255) on 64x16 gray crop
const GAP_KEEP = parseFloat(process.env.GAP_KEEP || '110');    // seconds
const MIN_CHALK = parseFloat(process.env.MIN_CHALK || '0.095'); // fraction of bright pixels
const MIN_GAP = parseFloat(process.env.MIN_GAP || '30');
const BIG_DIFF = parseFloat(process.env.BIG_DIFF || '12');

function sh(bin, args) {
  const r = spawnSync(bin, args, { maxBuffer: 1 << 28 });
  return r;
}
function hms(t) {
  t = Math.round(t);
  const h = String(Math.floor(t / 3600)).padStart(2, '0'), m = String(Math.floor((t % 3600) / 60)).padStart(2, '0'), s = String(t % 60).padStart(2, '0');
  return `${h}-${m}-${s}`;
}
// estimate vertical board extent (y0,y1 in 1080p px) from sample frames
function geometry(date) {
  const arr = JSON.parse(fs.readFileSync(path.join(LEC, date, 'frames', 'frames.json'), 'utf8'));
  const W = 320, H = 180;
  let minY = 1e9, maxY = -1;
  for (let k = 1; k <= 7; k++) {
    const pick = arr[Math.floor(k * (arr.length - 1) / 8)];
    const r = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', path.join(LEC, date, 'frames', pick.file), '-vf', 'scale=' + W + ':' + H, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']);
    const b = r.stdout; const rowf = new Float64Array(H);
    for (let y = 0; y < H; y++) {
      let c = 0;
      for (let x = 0; x < W; x++) { const i = (y * W + x) * 3; const R = b[i], G = b[i + 1], B = b[i + 2]; if (G > R + 8 && G >= B && G > 35 && G < 150 && R < 90) c++; }
      rowf[y] = c / W;
    }
    let y0 = -1, y1 = -1;
    for (let y = 0; y < H; y++) if (rowf[y] > 0.25) { if (y0 < 0) y0 = y; y1 = y; }
    if (y0 >= 0) { minY = Math.min(minY, y0 / H * 1080); maxY = Math.max(maxY, y1 / H * 1080); }
  }
  const y0 = Math.max(0, Math.round(minY - 16)), y1 = Math.min(1080, Math.round(maxY + 16));
  return { y0, h: y1 - y0 };
}

for (const date of dates) {
  const t0 = Date.now();
  const arr = JSON.parse(fs.readFileSync(path.join(LEC, date, 'frames', 'frames.json'), 'utf8'));
  const video = findVideo(REC, date);
  const g = geometry(date);
  const crop = `crop=1920:${g.h}:0:${g.y0}`;
  const tmpDir = path.join(TMP, date); fs.rmSync(tmpDir, { recursive: true, force: true }); fs.mkdirSync(tmpDir, { recursive: true });
  const cdir = path.join(OUT, date); fs.mkdirSync(cdir, { recursive: true });
  // clean old output images
  for (const f of fs.readdirSync(cdir)) if (/^b_\d+.*\.jpg$/.test(f)) fs.unlinkSync(path.join(cdir, f));

  const cands = [];
  for (let i = 0; i < arr.length; i++) {
    const t = arr[i].t;
    const out = path.join(tmpDir, `c_${String(i).padStart(4, '0')}.jpg`);
    const r = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(t), '-i', video, '-frames:v', '1', '-vf', crop, '-q:v', '2', out]);
    if (r.status !== 0) { console.error('fail extract', date, i, t); continue; }
    // analyze: downscaled rgb -> chalk frac + 64x16 gray thumb
    const an = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', out, '-vf', 'scale=480:-2', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']);
    const aw = 480, ah = Math.round(an.stdout.length / 3 / aw);
    if (ah < 10) { console.error('unexpected raw size', date, i, an.stdout.length); continue; }
    const b = an.stdout; let bright = 0;
    for (let k = 0; k < aw * ah * 3; k += 3) {
      const R = b[k], G = b[k + 1], B = b[k + 2];
      const gray = 0.299 * R + 0.587 * G + 0.114 * B;
      if (gray > 125 && Math.abs(R - G) < 40 && Math.abs(G - B) < 40) bright++;
    }
    const chalk = bright / (aw * ah);
    // thumb 64x16 gray via ffmpeg scale
    const th = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', out, '-vf', 'scale=64:16,format=gray', '-f', 'rawvideo', '-']);
    cands.push({ i, t, file: out, chalk, thumb: Buffer.from(th.stdout) });
  }
  // selection
  const kept = []; let lastThumb = null, lastT = -1e9;
  for (const c of cands) {
    let sc = 0, d = 1e9;
    if (lastThumb) { for (let k = 0; k < 64 * 16; k++) sc += Math.abs(c.thumb[k] - lastThumb[k]); d = sc / (64 * 16); }
    const enough = c.chalk >= MIN_CHALK;
    const changed = !lastThumb || d >= DIFF_KEEP || (c.t - lastT) >= GAP_KEEP;
    if (enough && changed && ((c.t - lastT) >= MIN_GAP || d >= BIG_DIFF)) {
      kept.push({ ...c, diff: lastThumb ? +d.toFixed(2) : 0 });
      lastThumb = c.thumb; lastT = c.t;
    }
  }
  // save kept crops with time names + manifest
  const manifest = [];
  kept.forEach((k, n) => {
    const name = `b_${String(n + 1).padStart(3, '0')}_${hms(k.t)}.jpg`;
    fs.copyFileSync(k.file, path.join(cdir, name));
    manifest.push({ n: n + 1, file: name, t: +k.t.toFixed(1), time: hms(k.t).replace(/-/g, ':'), chalk: +k.chalk.toFixed(4), diff: k.diff });
  });
  fs.writeFileSync(path.join(cdir, 'manifest.json'), JSON.stringify({ date, crop: { y0: g.y0, h: g.h }, candidates: cands.length, kept: manifest.length, images: manifest }, null, 1));
  const chs = cands.map(c => c.chalk).sort((a, b) => a - b);
  console.log(date, `cropY=${g.y0}+${g.h}`, `cands=${cands.length} kept=${manifest.length}`, `chalk[p10,p50,p90]=${chs[Math.floor(chs.length * .1)].toFixed(3)},${chs[Math.floor(chs.length * .5)].toFixed(3)},${chs[Math.floor(chs.length * .9)].toFixed(3)}`, `took=${((Date.now() - t0) / 1000).toFixed(0)}s`);
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
console.log('BOARD_EXTRACT_DONE');
