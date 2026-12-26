// panel_split.js — split refined board snapshots (r_* & s_*) into 6 physical board panels (3 cols x 2 rows).
// source for r_*: original board snapshot 板书/<date>/<src b_*.jpg> (uniform geometry 1920 x h)
// source for s_*: the s_*.jpg itself (mostly same geometry; 1880x410 shifted; 960x422 = subset → skipped)
// grid (in 1920-wide original coords): X1=590, X2=1320; Ycut = 361 - y0(date)
// output: $WORK_DIR/panelwork/<date>/<label>__<pos>.jpg  +  manifest.json
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const ROOT = process.env.OUT_DIR || './outputs';
const WORK = (process.env.WORK_DIR || './work') + '/panelwork';
const X1 = +(process.env.X1 || 590), X2 = +(process.env.X2 || 1320), YABS = +(process.env.YABS || 361);
const POS = ['LU', 'CU', 'RU', 'LL', 'CL', 'RL'];

function sh(bin, args) { const r = spawnSync(bin, args, { stdio: 'inherit' }); return r.status; }
function crop(src, dst, x, y, w, h) {
  h = Math.floor(h / 2) * 2; w = Math.floor(w / 2) * 2; x = Math.round(x); y = Math.round(y);
  return sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-vf', `crop=${w}:${h}:${x}:${y}`, '-q:v', '2', dst]);
}

const date = process.argv[2];
if (!date) { console.error('usage: node panel_split.js <date>'); process.exit(1); }
const bm = JSON.parse(fs.readFileSync(path.join(ROOT, '板书', date, 'manifest.json'), 'utf8'));
const y0 = bm.crop.y0, h = bm.crop.h;
const relY = Math.round(YABS - y0);
const rm = JSON.parse(fs.readFileSync(path.join(ROOT, '板书_精编', date, 'manifest.json'), 'utf8'));
const outDir = path.join(WORK, date);
fs.rmSync(outDir, { recursive: true, force: true }); fs.mkdirSync(outDir, { recursive: true });
const manifest = [];

const cols = [[0, X1], [X1, X2], [X2, 1920]];
const rows = [[0, relY], [relY, h]];

for (const it of rm.items) {
  const label = it.file.replace(/\.jpg$/, '').split('_').slice(0, 2).join('_'); // e.g. r_001
  const time = (it.file.match(/_(\d{2}-\d{2}-\d{2})\.jpg/) || [])[1] || '';
  const src = path.join(ROOT, '板书', date, it.src);
  if (!fs.existsSync(src)) { console.error('missing src', src); continue; }
  for (let r = 0; r < 2; r++) for (let c = 0; c < 3; c++) {
    const pos = POS[r * 3 + c];
    const f = path.join(outDir, `${label}__${pos}.jpg`);
    const st = crop(src, f, cols[c][0], rows[r][0], cols[c][1] - cols[c][0], rows[r][1] - rows[r][0]);
    if (st === 0) manifest.push({ label, kind: 'r', time, src: it.src, pos, file: `${label}__${pos}.jpg` });
  }
}
// s_* files (from 精编 dir)
const sdir = path.join(ROOT, '板书_精编', date);
for (const f of fs.readdirSync(sdir).filter(x => /^s_\d+.*\.jpg$/.test(x)).sort()) {
  const src = path.join(sdir, f);
  const label = f.replace(/\.jpg$/, '').split('_').slice(0, 2).join('_'); // s_001
  const time = (f.match(/_(\d{2}-\d{2}-\d{2})\.jpg/) || [])[1] || '';
  // probe dims
  const pr = spawnSync('ffmpeg', ['-hide_banner', '-i', src]); const m = pr.stderr.toString().match(/Video:.*?(\d{2,5})x(\d{2,5})/);
  const W = m ? +m[1] : 1920, H = m ? +m[2] : h;
  if (W < 1200) { manifest.push({ label, kind: 's', time, src: f, pos: 'SKIP', file: f, note: `width ${W} < 1200: partial/subset, skipped` }); continue; }
  const dx = W === 1920 ? 0 : Math.round((W - 1920) / 2); // negative if narrower (approx center loss)
  const dy = H === h ? 0 : Math.round((H - h) / 2);
  const ccols = [[0 - dx, X1], [X1, X2], [X2, 1920 - dx]].map(([a, b]) => [Math.max(0, a), Math.min(W, b)]);
  const rrel = relY - dy;
  const rrows = [[0, rrel], [rrel, H]];
  for (let r = 0; r < 2; r++) for (let c = 0; c < 3; c++) {
    const pos = POS[r * 3 + c];
    const x0 = ccols[c][0], x1 = ccols[c][1], yy0 = rrows[r][0], yy1 = rrows[r][1];
    if (x1 - x0 < 20 || yy1 - yy0 < 20) continue;
    const out = path.join(outDir, `${label}__${pos}.jpg`);
    const st = crop(src, out, x0, yy0, x1 - x0, yy1 - yy0);
    if (st === 0) manifest.push({ label, kind: 's', time, src: f, pos, file: `${label}__${pos}.jpg`, note: W !== 1920 || H !== h ? `geom ${W}x${H} adj dx=${dx} dy=${dy}` : '' });
  }
}
fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify({ date, y0, h, relY, X1, X2, items: manifest }, null, 1));
console.log(date, 'panels:', manifest.filter(x => x.pos !== 'SKIP').length, 'skips:', manifest.filter(x => x.pos === 'SKIP').length, 'relY=' + relY);
