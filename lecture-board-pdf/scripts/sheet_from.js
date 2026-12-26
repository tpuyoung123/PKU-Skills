// sheet_from.js — tile a list of images into a contact sheet (row-major).
// usage: node sheet_from.js <out.jpg> <cols> <rows> <tileW> <tileH> <img1> <img2> ...
// tiles are letterboxed into tileW x tileH on black; N <= cols*rows
const { spawnSync } = require('child_process');
const [out, colsArg, rowsArg, twArg, thArg, ...imgs] = process.argv.slice(2);
const cols = +colsArg, rows = +rowsArg, tw = +twArg, th = +thArg;
const n = Math.min(imgs.length, cols * rows);
if (!out || !n) { console.error('usage: node sheet_from.js <out> <cols> <rows> <tw> <th> <imgs...>'); process.exit(1); }
const args = ['-hide_banner', '-loglevel', 'error', '-y'];
for (let i = 0; i < n; i++) args.push('-i', imgs[i]);
let fc = '';
for (let i = 0; i < n; i++) fc += `[${i}:v]scale=${tw}:${th}:force_original_aspect_ratio=decrease,pad=${tw}:${th}:(ow-iw)/2:(oh-ih)/2:color=0x202020[s${i}];`;
const layout = [];
for (let i = 0; i < n; i++) layout.push(`${(i % cols) * tw}_${Math.floor(i / cols) * th}`);
if (n === 1) { args.push('-vf', `scale=${tw}:${th}:force_original_aspect_ratio=decrease,pad=${tw}:${th}:(ow-iw)/2:(oh-ih)/2:color=0x202020`, '-frames:v', '1', out); }
else { fc += Array.from({ length: n }, (_, i) => `[s${i}]`).join('') + `xstack=inputs=${n}:layout=${layout.join('|')}`; args.push('-filter_complex', fc, '-frames:v', '1', '-q:v', '3', out); }
const r = spawnSync('ffmpeg', args, { stdio: 'inherit' });
if (r.status !== 0) { console.error('sheet failed'); process.exit(1); }
console.log('sheet ok:', out, n + ' tiles');
