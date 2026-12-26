// kf4_all.js — run keyframes4.js for every lecture video (pool of N, single pass each).
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const SRC = process.env.REPLAY_DIR || './replays';
const OUT = (process.env.WORK_DIR || './work') + '/lectures';
const SCRIPT = path.join(__dirname, 'keyframes4.js');
const POOL = parseInt(process.env.POOL || '2', 10);
fs.mkdirSync(OUT, { recursive: true });

const jobs = [];
for (const f of fs.readdirSync(SRC).filter(x => x.endsWith('.mp4')).sort()) {
  const m = f.match(/(\d{4}-\d{2}-\d{2})/);
  if (!m) continue;
  const date = m[1];
  const outdir = path.join(OUT, date, 'frames');
  if (fs.existsSync(path.join(outdir, 'frames.json'))) continue;
  jobs.push({ date, video: path.join(SRC, f), outdir });
}
let idx = 0, active = 0;
function next() {
  while (active < POOL && idx < jobs.length) {
    const j = jobs[idx++]; active++;
    const t0 = Date.now();
    console.log(new Date().toTimeString().slice(0, 8), 'START', j.date, 'remaining_jobs=' + (jobs.length - idx + active));
    const p = spawn(process.execPath, [SCRIPT, j.video, j.outdir, '6.0', '75', '13'], { stdio: ['ignore', 'pipe', 'pipe'] });
    let out = '';
    p.stdout.on('data', d => out += d);
    p.stderr.on('data', d => out += d);
    p.on('close', code => {
      active--;
      console.log(new Date().toTimeString().slice(0, 8), (code === 0 ? 'OK ' : 'ERR ' + code + ' ') + j.date + ' ' + ((Date.now() - t0) / 1000).toFixed(0) + 's | ' + out.trim().split('\n').pop());
      next();
    });
  }
  if (active === 0 && idx >= jobs.length) console.log('KF2_ALL_DONE jobs=' + jobs.length);
}
if (jobs.length === 0) console.log('KF2_ALL_DONE jobs=0');
next();
