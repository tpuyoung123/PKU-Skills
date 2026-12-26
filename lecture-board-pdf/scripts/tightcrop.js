// tightcrop.js — crop a board snapshot tightly around chalk-writing content.
// usage: node tightcrop.js <src.jpg> <dst.jpg> [marginPx=28] [minWfrac=0.30]
// Steps: downscale to 480w -> chalk-like mask (bright & low-saturation);
// grid cells (12x6 px) with ink frac in [0.004,0.62] -> flag matrix;
// drop cells on line-like rows/cols (occupancy >= 0.45 = panel dividers / frames) and border rows/cols;
// bbox of remaining cells -> expand by margin (native 1920-space) -> ffmpeg crop from full-res src.
// prints JSON: {ok, src, dst, box:[x,y,w,h], inkBefore, inkAfter, gain, cells}
const { spawnSync } = require('child_process');
const fs = require('fs');
const [src, dst, mArg, minWArg] = process.argv.slice(2);
if (!src || !dst) { console.error('usage: node tightcrop.js <src> <dst> [margin=28] [minWfrac=0.30]'); process.exit(1); }
const MARGIN = parseInt(mArg || '28', 10);
const MINW = parseFloat(minWArg || '0.30');

function sh(bin, args) { return spawnSync(bin, args, { maxBuffer: 1 << 28 }); }

const pr = sh('ffmpeg', ['-hide_banner', '-i', src]);
const dm = pr.stderr.toString().match(/Video:.*?(\d{2,5})x(\d{2,5})/);
const NW = dm ? +dm[1] : 1920, NH = dm ? +dm[2] : 440;

const W = 480;
const raw = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-i', src, '-vf', 'scale=' + W + ':-2', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']).stdout;
const H = Math.round(raw.length / 3 / W);
if (!H) { console.error(JSON.stringify({ ok: false, err: 'decode failed' })); process.exit(1); }
const ink = new Uint8Array(W * H);
let inkN = 0;
for (let i = 0, k = 0; i < W * H; i++, k += 3) {
  const R = raw[k], G = raw[k + 1], B = raw[k + 2];
  const gray = 0.299 * R + 0.587 * G + 0.114 * B;
  const mx = Math.max(R, G, B), mn = Math.min(R, G, B);
  if (gray > 112 && (mx - mn) < 46) { ink[i] = 1; inkN++; }
}
const inkFrac = (x0, y0, x1, y1) => { let c = 0; for (let y = Math.max(0, y0); y < Math.min(H, y1); y++) for (let x = Math.max(0, x0); x < Math.min(W, x1); x++) c += ink[y * W + x]; return c / Math.max(1, (x1 - x0) * (y1 - y0)); };
const inkBefore = inkN / (W * H);

const CW = 12, CH = 6;
const NC = Math.floor(W / CW), NR = Math.floor(H / CH);
const flag = Array.from({ length: NR }, () => new Uint8Array(NC));
for (let cy = 0; cy < NR; cy++) for (let cx = 0; cx < NC; cx++) {
  const f = inkFrac(cx * CW, cy * CH, cx * CW + CW, cy * CH + CH);
  if (f >= 0.004 && f <= 0.62) flag[cy][cx] = 1;
}
const rowOcc = new Float64Array(NR), colOcc = new Float64Array(NC);
for (let cy = 0; cy < NR; cy++) for (let cx = 0; cx < NC; cx++) if (flag[cy][cx]) { rowOcc[cy]++; colOcc[cx]++; }
const ROW_LINE = 0.65, COL_LINE = 0.65;
let minx = NC, miny = NR, maxx = -1, maxy = -1, cells = 0;
for (let cy = 1; cy < NR - 1; cy++) for (let cx = 1; cx < NC - 1; cx++) {
  if (!flag[cy][cx]) continue;
  if (rowOcc[cy] / NC >= ROW_LINE || colOcc[cx] / NR >= COL_LINE) continue;
  cells++;
  if (cx < minx) minx = cx; if (cx > maxx) maxx = cx;
  if (cy < miny) miny = cy; if (cy > maxy) maxy = cy;
}
if (cells === 0) { console.log(JSON.stringify({ ok: false, src: src.split(/[\\/]/).pop(), err: 'no content cells', inkBefore: +inkBefore.toFixed(4) })); process.exit(0); }
const sx = NW / W, sy = NH / H;
let x0 = Math.round(minx * CW * sx) - MARGIN, x1 = Math.round((maxx + 1) * CW * sx) + MARGIN;
let y0 = Math.round(miny * CH * sy) - MARGIN, y1 = Math.round((maxy + 1) * CH * sy) + MARGIN;
x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(NW, x1); y1 = Math.min(NH, y1);
const minW = Math.round(NW * MINW);
if (x1 - x0 < minW) { const c = Math.round((x0 + x1) / 2); x0 = Math.max(0, c - Math.floor(minW / 2)); x1 = Math.min(NW, x0 + minW); x0 = Math.max(0, x1 - minW); }
let w = x1 - x0, h = y1 - y0;
w = Math.max(16, Math.floor(w / 2) * 2); h = Math.max(16, Math.floor(h / 2) * 2);
x0 = Math.min(x0, NW - w); y0 = Math.min(y0, NH - h);
const r = sh('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-vf', `crop=${w}:${h}:${x0}:${y0}`, '-q:v', '2', dst]);
if (r.status !== 0) { console.error(JSON.stringify({ ok: false, err: 'crop failed' })); process.exit(1); }
const inkAfter = inkFrac(Math.round(x0 / sx), Math.round(y0 / sy), Math.round((x0 + w) / sx), Math.round((y0 + h) / sy));
console.log(JSON.stringify({ ok: true, src: src.split(/[\\/]/).pop(), dst: dst.split(/[\\/]/).pop(), box: [x0, y0, w, h], inkBefore: +inkBefore.toFixed(4), inkAfter: +inkAfter.toFixed(4), gain: +(inkAfter / Math.max(inkBefore, 1e-6)).toFixed(2), cells }));
