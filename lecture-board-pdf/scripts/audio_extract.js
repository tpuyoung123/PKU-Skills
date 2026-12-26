// audio_extract.js — for each mp4 in record dir without a matching mp3, extract 16k mono mp3.
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const SRC = process.env.REPLAY_DIR || './replays';
const DST = (process.env.WORK_DIR || './work') + '/audio';
const FF = 'ffmpeg';
fs.mkdirSync(DST, { recursive: true });
const files = fs.readdirSync(SRC).filter(f => f.endsWith('.mp4')).sort();
for (const f of files) {
  const base = f.replace(/\.mp4$/, '');
  const out = path.join(DST, base + '.mp3');
  if (fs.existsSync(out)) { console.log('skip', base); continue; }
  // skip files still being written: check size stable for mp4? (just try; if invalid we retry next run)
  const r = spawnSync(FF, ['-hide_banner', '-loglevel', 'error', '-y', '-i', path.join(SRC, f), '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libmp3lame', '-b:a', '48k', out], { stdio: 'inherit' });
  if (r.status !== 0) { console.log('FAIL', base); try { fs.unlinkSync(out); } catch (e) {} }
  else console.log('ok', base, (fs.statSync(out).size / 1e6).toFixed(1) + 'MB');
}
console.log('AUDIO_EXTRACT_DONE');
