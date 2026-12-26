// board_index.js — build per-lecture index.md for board snapshots, linking to lecture timeline rows.
const fs = require('fs');
const path = require('path');
const ROOT = process.env.OUT_DIR || './outputs';
const BOARD = path.join(ROOT, '板书');
const LEC = path.join(ROOT, 'lectures');

function parseTimeline(md) {
  const m = md.match(/##\s*时间线\s*\n([\s\S]*?)\n##\s/);
  if (!m) return [];
  const rows = [];
  for (const ln of m[1].split('\n')) {
    if (!/^\s*\|/.test(ln)) continue;
    const cells = ln.split('|').map(s => s.trim()).filter((s, i, a) => !(i === 0 || i === a.length - 1));
    if (cells.length < 3) continue;
    if (/^-+$/.test(cells[0].replace(/[:\s]/g, ''))) continue;
    if (/^时间$/.test(cells[0])) continue;
    const tm = cells[0].match(/(\d{1,2}):(\d{2})\s*[–\-—~～至]\s*(\d{1,2}):(\d{2})/);
    if (!tm) continue;
    const t0 = (+tm[1]) * 3600 + (+tm[2]) * 60 + (+tm[3]);
    const t1 = (+tm[1]) * 3600 + (+tm[2]) * 60 + (+tm[4]);
    rows.push({ t0, t1, content: cells[1].replace(/\*\*/g, ''), mod: (cells[2] || '').trim() });
  }
  rows.sort((a, b) => a.t0 - b.t0);
  return rows;
}
function clip(s, n) { s = s.replace(/\|/g, '/').replace(/\$/g, ''); return s.length > n ? s.slice(0, n) + '…' : s; }

const dates = fs.readdirSync(BOARD).filter(d => /^\d{4}-\d{2}-\d{2}$/.test(d)).sort();
const summary = [];
for (const d of dates) {
  const mf = path.join(BOARD, d, 'manifest.json');
  if (!fs.existsSync(mf)) continue;
  const m = JSON.parse(fs.readFileSync(mf, 'utf8'));
  const md = fs.readFileSync(path.join(LEC, d + '.md'), 'utf8');
  const rows = parseTimeline(md);
  const title = (md.match(/^#\s+(.+)$/m) || ['', d])[1].trim();
  let out = `# ${d} 板书截图（${m.kept} 张）\n\n`;
  out += `> 来源：原视频（文件名含 ${d}；按关键帧时间 \`-ss\` 取帧）；裁切黑板区域 \`crop=1920×${m.crop.h}:0:${m.crop.y0}\`。筛选：板书亮像素占比 ≥ 阈值、相邻保留间隔 ≥30s、与上一保留帧差异 ≥4.5（或差异 ≥12）。文件按时间排序命名 \`b_序号_时-分-秒.jpg\`。讲次笔记见 [../../lectures/${d}.md](../../lectures/${d}.md)。\n\n`;
  out += `**讲次**：${title}\n\n`;
  out += `| # | 时间 | 模块 | 对应内容（时间线） | 板书图片 |\n|---|---|---|---|---|\n`;
  m.images.forEach(k => {
    let r = null;
    for (const row of rows) { if (k.t >= row.t0 - 30 && k.t < row.t1) { r = row; break; } }
    if (!r) { for (const row of rows) { if (row.t0 <= k.t) r = row; } }
    if (!r && rows.length) r = rows[0];
    out += `| ${k.n} | ${k.time} | ${r ? r.mod : ''} | ${r ? clip(r.content, 46) : ''} | [${k.file}](${encodeURI(k.file)}) |\n`;
  });
  fs.writeFileSync(path.join(BOARD, d, 'index.md'), out);
  summary.push({ date: d, kept: m.kept, cands: m.candidates, crop: m.crop });
  console.log(d, 'kept', m.kept, 'rows', rows.length);
}
// overview
let ov = `# 板书截图集 · 总览\n\n`;
ov += `> 对象：${dates.length} 讲有黑板板书的讲次（实拍黑板、固定机位；投影/录屏/讲座讲次未做板书抽图，其关键帧在 \`$WORK_DIR/lectures/<date>/frames/\`）。\n>\n`;
ov += `> 方法：对每讲既有的去重关键帧（150–264 个时间点）用 \`ffmpeg -ss <t>\` 从 1080p 原视频取帧并裁切黑板区域（全宽 1920、纵向按每讲绿板检测范围）；再按「板书亮像素占比 ≥ 阈值」「与上一保留帧灰度差 ≥ 阈」「间隔 ≥ 30s（或变化极大）」二次筛选，得到按时间排序的板书快照。每张为 \`b_序号_时-分-秒.jpg\`（1920×~440）。\n\n`;
ov += `| 日期（讲次） | 保留张数 / 候选 | 裁切 (y0+高) | 目录 |\n|---|---|---|---|\n`;
let tot = 0;
for (const s of summary) { tot += s.kept; ov += `| ${s.date} | ${s.kept} / ${s.cands} | ${s.crop.y0}+${s.crop.h} | [${s.date}/](${s.date}/index.md) |\n`; }
ov += `| **合计** | **${tot}** | | |\n\n`;
ov += `使用：在各讲目录的 \`index.md\` 中按「时间 / 模块 / 时间线内容」查表，点文件名查看对应板书图片；时间与讲次笔记（\`../lectures/<date>.md\`）的时间线一致，可互相跳转。\n`;
fs.writeFileSync(path.join(BOARD, '总览.md'), ov);
console.log('total', tot);
