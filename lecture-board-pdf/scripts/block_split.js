// block_split.js — split refined whole-board images into blocks according to the actual
// blackboard block count/layout seen in the lecture replay (no fixed grid).
// usage: node block_split.js <date> [layout.json]
//   layout default: $OUT_DIR/板书_精编/<date>/blocks.json ; if absent -> whole image as single block B1.
//   layout JSON:
//     {"blocks":[{"id":"B1","box":[x,y,w,h]}, ...]}   normalized fractions (0..1) of each image
//     or {"cols":C,"rows":R}                          equal grid (only if the actual board is a C x R grid)
// output: $OUT_DIR/板书_分块/<date>/<label>__<block>_<time>.jpg + manifest.json
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const ROOT = process.env.OUT_DIR || './outputs';

const date = process.argv[2];
if (!date) { console.error('usage: node block_split.js <date> [layout.json]'); process.exit(1); }

function timeKey(f) {
  const m = (path.basename(f).match(/(\d{2})-(\d{2})-(\d{2})/) || []);
  return m.length >= 4 ? (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]) : 0;
}

function loadBlocks(srcDir, layoutPath) {
  const lp = layoutPath || path.join(srcDir, 'blocks.json');
  if (!fs.existsSync(lp)) return [{ id: 'B1', box: [0, 0, 1, 1] }];
  const L = JSON.parse(fs.readFileSync(lp, 'utf8'));
  let blocks = [];
  if (Array.isArray(L.blocks) && L.blocks.length) {
    blocks = L.blocks.map((b, i) => ({ id: String(b.id || ('B' + (i + 1))), box: b.box }));
  } else if (L.cols && L.rows) {
    for (let r = 0; r < L.rows; r++) for (let c = 0; c < L.cols; c++) {
      blocks.push({ id: `B${r * L.cols + c + 1}`, box: [c / L.cols, r / L.rows, 1 / L.cols, 1 / L.rows] });
    }
  }
  if (!blocks.length) blocks = [{ id: 'B1', box: [0, 0, 1, 1] }];
  for (const b of blocks) {
    if (!Array.isArray(b.box) || b.box.length !== 4) throw new Error('bad block box: ' + JSON.stringify(b));
    b.box = b.box.map(Number);
    if (b.box.some(v => !isFinite(v))) throw new Error('bad block box: ' + JSON.stringify(b));
  }
  return blocks;
}

const srcDir = path.join(ROOT, '板书_精编', date);
const outDir = path.join(ROOT, '板书_分块', date);
if (!fs.existsSync(srcDir)) { console.error('missing refined dir:', srcDir); process.exit(1); }

const meta = {};
const names = new Set();
const mf = path.join(srcDir, 'manifest.json');
if (fs.existsSync(mf)) {
  const m = JSON.parse(fs.readFileSync(mf, 'utf8'));
  const arr = Array.isArray(m) ? m : (m.items || []);
  for (const it of arr) if (it && it.file) { names.add(it.file); meta[it.file] = it; }
}
for (const f of fs.readdirSync(srcDir)) if (/^[rs]_\d+.*\.jpg$/.test(f)) names.add(f);
const files = [...names].filter(f => fs.existsSync(path.join(srcDir, f)))
  .sort((a, b) => timeKey(a) - timeKey(b) || a.localeCompare(b, 'en', { numeric: true }));
if (!files.length) { console.error('no refined images in', srcDir); process.exit(1); }

const blocks = loadBlocks(srcDir, process.argv[3]);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });
const items = [];
let written = 0;
for (const f of files) {
  const label = path.basename(f).replace(/\.jpg$/, '').split('_').slice(0, 2).join('_');
  const tm = (f.match(/_(\d{2}-\d{2}-\d{2})\.jpg$/) || [])[1] || (meta[f] && meta[f].time ? String(meta[f].time).replace(/:/g, '-') : '');
  for (const b of blocks) {
    let [x, y, w, h] = b.box;
    x = Math.max(0, Math.min(1, x)); y = Math.max(0, Math.min(1, y));
    w = Math.max(0, Math.min(1 - x, w)); h = Math.max(0, Math.min(1 - y, h));
    if (w <= 0 || h <= 0) { console.error('skip empty block', label, b.id); continue; }
    // even floor dims/offsets to avoid odd-size crop issues with 4:2:0
    const vf = `crop=floor(iw*${w}/2)*2:floor(ih*${h}/2)*2:floor(iw*${x}/2)*2:floor(ih*${y}/2)*2`;
    const outFile = `${label}__${b.id}${tm ? '_' + tm : ''}.jpg`;
    const dst = path.join(outDir, outFile);
    const r = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', path.join(srcDir, f), '-vf', vf, '-q:v', '2', dst], { stdio: 'inherit' });
    if (r.status !== 0) { console.error('crop failed', f, b.id); continue; }
    items.push({ file: outFile, label, block: b.id, time: tm, src: (meta[f] && meta[f].src) || '', box: [x, y, w, h] });
    written++;
  }
}
fs.writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify({ date, blocks, items }, null, 1));
console.log(date, 'actual blocks:', blocks.length, '(' + blocks.map(b => b.id).join(',') + ')', 'images:', files.length, '->', written);
