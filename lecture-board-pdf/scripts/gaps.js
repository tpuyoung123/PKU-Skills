// gaps.js — list time gaps between kept refined snapshots (r_*.jpg) and suggest sample times.
// usage: node gaps.js <date> [stepSec=420]
// prints JSON: {date, dur, kept:[t...], gaps:[{from,to,min,samples:[t...]}]}
const fs = require('fs');
const path = require('path');
const ROOT = (process.env.OUT_DIR || './outputs') + '/板书_精编';
const LEC = (process.env.WORK_DIR || './work') + '/lectures';
const [date, stepArg] = process.argv.slice(2);
if (!date) { console.error('usage: node gaps.js <date> [stepSec=420]'); process.exit(1); }
const STEP = parseInt(stepArg || '420', 10);
const dir = path.join(ROOT, date);
const ts = fs.readdirSync(dir).filter(f => /^r_\d+.*\.jpg$/.test(f)).sort().map(f => {
  const m = f.match(/_(\d{2})-(\d{2})-(\d{2})\.jpg$/);
  const m2 = f.match(/r_\d+_(?:.*_)?(\d{2})-(\d{2})-(\d{2})\.jpg$/);
  const a = m || m2;
  return { f, t: (+a[1]) * 3600 + (+a[2]) * 60 + (+a[3]) };
});
let dur = 10800;
try { const j = JSON.parse(fs.readFileSync(path.join(LEC, date, 'transcript.json'), 'utf8')); if (j.duration) dur = Math.round(j.duration); } catch (e) { }
const pts = [0, ...ts.map(x => x.t), dur];
const gaps = [];
for (let i = 0; i < pts.length - 1; i++) {
  const a = pts[i], b = pts[i + 1], len = b - a;
  if (len < 120) continue;
  const n = Math.max(1, Math.round(len / STEP));
  const samples = [];
  for (let k = 0; k < n; k++) samples.push(Math.round(a + (k + 0.5) * len / n));
  gaps.push({ from: a, to: b, min: +(len / 60).toFixed(1), samples });
}
console.log(JSON.stringify({ date, dur, kept: ts, gaps }));
