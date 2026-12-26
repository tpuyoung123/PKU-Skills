// build_img_pdf.js — images-only blackboard PDF, A4 LANDSCAPE, 2 images per page (stacked, scaled to fit).
// No text/cover/TOC/header/footer. Ordered by lecture (date asc) then time asc.
// Per lecture, reads block images from $OUT_DIR/板书_分块/<date>/ if present, otherwise refined images from $OUT_DIR/板书_精编/<date>/.
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');
const ROOT = process.env.OUT_DIR || './outputs';
const REF = path.join(ROOT, '板书_精编');
const BLK = path.join(ROOT, '板书_分块');
const OUT = process.argv[2] || path.join(ROOT, process.env.PDF_NAME || '板书.pdf');
const HTML = path.join(__dirname, 'imgbook.html');

function jsize(f) {
  const b = fs.readFileSync(f); let i = 2;
  while (i < b.length) {
    if (b[i] !== 0xFF) { i++; continue; }
    const m = b[i + 1];
    if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) return [(b[i + 7] << 8) | b[i + 8], (b[i + 5] << 8) | b[i + 6]];
    const len = (b[i + 2] << 8) | b[i + 3]; i += 2 + len;
  }
  return null;
}
function timeKey(f) {
  const m = (path.basename(f).match(/(\d{2})-(\d{2})-(\d{2})/) || []);
  return m.length >= 4 ? (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]) : 0;
}
const items = [];
const dates = new Set();
for (const base of [REF, BLK]) {
  if (!fs.existsSync(base)) continue;
  for (const d of fs.readdirSync(base)) if (/^\d{4}-\d{2}-\d{2}$/.test(d) && fs.statSync(path.join(base, d)).isDirectory()) dates.add(d);
}
function refinedFiles(dir) {
  const names = new Set();
  const mf = path.join(dir, 'manifest.json');
  if (fs.existsSync(mf)) {
    const m = JSON.parse(fs.readFileSync(mf, 'utf8'));
    const arr = Array.isArray(m) ? m : (m.items || []);
    for (const it of arr) if (it && it.file) names.add(it.file);
  }
  for (const f of fs.readdirSync(dir)) if (/^[rs]_\d+.*\.jpg$/.test(f)) names.add(f);
  return [...names].filter(f => fs.existsSync(path.join(dir, f))).sort((a, b) => timeKey(a) - timeKey(b) || a.localeCompare(b, 'en', { numeric: true }));
}
for (const d of [...dates].sort()) {
  const refDir = path.join(REF, d), blkDir = path.join(BLK, d);
  let dir = refDir, files = [];
  if (fs.existsSync(blkDir)) { files = refinedFiles(blkDir); if (files.length) dir = blkDir; }
  if (!files.length) files = refinedFiles(refDir);
  for (const f of files) {
    const p = path.join(dir, f);
    const wh = jsize(p);
    if (!wh) { console.error('skip (cannot read size)', p); continue; }
    items.push({ p, w: wh[0], h: wh[1] });
  }
}
console.log('images:', items.length);

const PW = 297, PH = 210, M = 5, GAP = 2.5;
const CW = PW - 2 * M, CH = PH - 2 * M;   // content area: 287 x 200 mm
const url = p => 'file:///' + encodeURI(p.replace(/\\/g, '/'));
const pages = [];
for (let i = 0; i < items.length; i += 2) {
  const grp = items.slice(i, i + 2);
  const hs = grp.map(it => CW * it.h / it.w);   // heights at full content width
  let scale = 1;
  const need = hs.reduce((a, b) => a + b, 0) + GAP * (grp.length - 1);
  if (need > CH) scale = (CH - GAP * (grp.length - 1)) / hs.reduce((a, b) => a + b, 0);
  pages.push(grp.map((it, k) => ({ src: url(it.p), wmm: (CW * scale).toFixed(2) })));
}
console.log('pages:', pages.length, 'scale<1 pages:', pages.filter(g => parseFloat(g[0].wmm) < CW - 0.01).length);

let html = `<!doctype html><html><head><meta charset="utf-8"><style>
@page { size: ${PW}mm ${PH}mm; margin: 0; }
html,body{margin:0;padding:0;}
.pg{width:${PW}mm;height:${PH}mm;box-sizing:border-box;padding:${M}mm;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:${GAP}mm;break-after:page;page-break-after:always;overflow:hidden;}
.pg:last-child{break-after:auto;page-break-after:auto;}
.pg img{display:block;height:auto;}
</style></head><body>
`;
for (const g of pages) {
  html += `<div class="pg">` + g.map(x => `<img style="width:${x.wmm}mm" src="${x.src}">`).join('') + `</div>\n`;
}
html += `</body></html>`;
fs.writeFileSync(HTML, html, 'utf8');

function findOnPath(names) {
  const exts = process.platform === 'win32'
    ? (process.env.PATHEXT || '.EXE;.CMD;.BAT').split(';').filter(Boolean)
    : [''];
  const dirs = (process.env.PATH || '').split(path.delimiter).filter(Boolean);
  for (const d of dirs) for (const n of names) for (const e of exts) {
    const p = path.join(d, n + e);
    try { if (fs.statSync(p).isFile()) return p; } catch (err) {}
  }
  return null;
}

(async () => {
  const browserNames = process.platform === 'win32'
    ? ['chrome', 'chromium', 'msedge']
    : ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome', 'microsoft-edge'];
  const executablePath = process.env.CHROME_PATH || findOnPath(browserNames);
  if (!executablePath) throw new Error('Chrome/Chromium not found: set CHROME_PATH or add it to PATH');
  const browser = await puppeteer.launch({
    executablePath,
    headless: 'new',
    args: ['--allow-file-access-from-files', '--no-sandbox', '--disable-gpu']
  });
  const page = await browser.newPage();
  page.setDefaultTimeout(300000);
  await page.goto(url(HTML), { waitUntil: 'networkidle0', timeout: 300000 });
  await page.evaluate(async () => { if (document.fonts) await document.fonts.ready; });
  await new Promise(r => setTimeout(r, 300));
  await page.pdf({ path: OUT, format: 'A4', landscape: true, printBackground: true, displayHeaderFooter: false, margin: { top: '0mm', bottom: '0mm', left: '0mm', right: '0mm' }, preferCSSPageSize: true });
  await browser.close();
  console.log('saved', OUT);
})();
