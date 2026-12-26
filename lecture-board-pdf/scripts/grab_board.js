// grab_board.js — grab a blackboard-area frame from the lecture video at time t.
// usage: node grab_board.js <date> <time> <out.jpg>
//   <time> = "HH:MM:SS" or seconds (number)
// crop comes from 板书/<date>/manifest.json {crop:{y0,h}} (1920 x h at y0)
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const ROOT = process.env.OUT_DIR || './outputs';
const REC = process.env.REPLAY_DIR || './replays';
const [date, tArg, out] = process.argv.slice(2);
if (!date || tArg === undefined || !out) { console.error('usage: node grab_board.js <date> <HH:MM:SS|sec> <out.jpg>'); process.exit(1); }
let t;
if (/^\d+$/.test(tArg)) t = parseInt(tArg, 10);
else { const p = tArg.split(':').map(Number); t = p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p[0] * 60 + p[1]; }
const mf = JSON.parse(fs.readFileSync(path.join(ROOT, '板书', date, 'manifest.json'), 'utf8'));
const { y0, h } = mf.crop;
const vf = fs.readdirSync(REC).find(x => x.toLowerCase().endsWith('.mp4') && x.includes(date));
if (!vf) { console.error('No mp4 matching ' + date + ' in ' + REC); process.exit(1); }
const video = path.join(REC, vf);
const r = spawnSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-ss', String(t), '-i', video, '-frames:v', '1',
  '-vf', `crop=1920:${h}:0:${y0}`, '-q:v', '2', out], { stdio: 'inherit' });
if (r.status !== 0) { console.error('grab failed'); process.exit(1); }
console.log(JSON.stringify({ ok: true, date, t, out }));
