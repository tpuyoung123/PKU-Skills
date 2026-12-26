# deocclusion.md — 板书图片去人物遮挡（时域中值）与核验

> Stage 9（可选，位于「物理黑板分块」之后、「纯图片 PDF」之前）。脚本：`scripts/deocc.py`。

## 1. 用法

```bash
PY="<python with numpy+opencv (cv2)>"     # 中文路径用 np.fromfile+cv2.imdecode / imencode().tofile()
OUT_DIR=... WORK_DIR=... REPLAY_DIR=... \
  "$PY" scripts/deocc.py <date> [--apply] [--step 8] [--min-frames 8] [--max-win 1800]
```
- 输入：`OUT_DIR/板书/<date>/manifest.json`（crop `{y0,h}`）、`OUT_DIR/板书_精编/<date>/manifest.json`（`r_*` → `src b_*`、`time`；窗口右端还读 `s_*.jpg` 文件名中的时间）、`OUT_DIR/板书_分块/<date>/manifest.json`（`file/pos/src_label`）、`REPLAY_DIR` 中该讲 mp4。
- 输出：`OUT_DIR/去遮挡/<date>/<label>_clean.jpg`（1920×h 干净整板）、`report.json`（`min_d, thr, n_sel, n_used, ghost_frac, sel_time, replaced`）、`orig/<pfile>`（首次替换前备份）。
- 缓存：`WORK_DIR/occ_frames/<date>/f_*.jpg`（全讲 fps=1/step 裁黑板区）——跑完可删。

## 2. 算法（脚本内已实现）

1. **内容时代窗口**：对每个 `r_*`（`t_i`），窗口 `[t_i, 下一张 r_*/s_* 时间)`，上限 `--max-win`（默认 1800 s）。
2. **抽帧**：`ffmpeg -vf fps=1/step,crop=1920:h:0:y0 -q:v 2` → `f_%05d.jpg`（帧 k ≈ k·step 秒）。默认 `step=8`。
3. **内容一致帧筛选**：目标图 = 该 `r_*` 的 `src` 快照 `板书/<date>/<b_*.jpg>`；每帧与目标算 160×40 灰度缩略图的平均绝对差 `d`：
   - `min_d > 10` → 跳过（窗口内没有可靠匹配，如严重遮挡/换板/状态太短）；
   - 若 `p90(d) − p10(d) < 1.5` 或 `median(d) ≤ 6.0` → 内容漂移小，使用**整窗帧**（教师走动范围更全 → 去遮挡更彻底）；
   - 否则选 `d ≤ min_d + max(2.0, 0.5·min_d)` 的帧；
   - 选帧数 `< --min-frames`（默认 8）→ 跳过；>120 帧等间隔抽到 ≤120 帧。
4. **时域中值**：对选中帧逐像素取中值（教师/板书笔影的瞬态被中值滤掉）→ 写 `<label>_clean.jpg`。另算 `ghost_frac`（时间标准差 >25 的像素比例，仅供人工预警，**不参与决策**；高 ghost 不一定坏，低 ghost 也可能内容换板/被擦）。
5. **切面板替换**（`--apply`）：对 `板书_分块/<date>/manifest.json` 中 `src_label == label` 的 p_*：
   - 几何与 `panel_split.js` 完全一致：列 `x=[0, X1=590, X2=1320, 1920]`；`relY = YABS(361) − y0`；行 `y=[0, relY, h]`；`pos ∈ LU/CU/RU/LL/CL/RL`（row-major）。
   - **尺寸必须偶数向下取整**：`ww = max(16, ((xb−xa)//2)*2)`、`hh = max(16, ((yb−ya)//2)*2)`（与 panel_split 的取整方式必须一致，否则 1 px 差异会对不上）。
   - 尺寸不匹配则 warn 跳过；首次替换前把原 p_* 复制到 `orig/`；用 `cv2.imencode(...).tofile()` 写中文路径。

## 3. 核验 SOP（必做；改 p_* 后宁严勿松）

对每个被替换的 p_*：对比 `orig/<pfile>` 与原 `板书_分块/<date>/<pfile>`（或 `<label>_clean.jpg` 辅助）：

1. **遮挡是否去除**：原图有人物/残影 → 新图应无人物（脸/手/衣服/影子）；原图本无人物时新图不应更差。
2. **内容是否与「同一时刻」一致（最关键）**：不能缺字/缺行/缺公式/缺圈注/缺小图；不能多出后一时刻内容（ghosting）；不能模糊/重影/错位；宽高与 orig 相同。
3. **与 index 描述一致**：对照 `板书_分块/<date>/index.md` 该 p 的内容说明。
4. 判定：
   - `✔ 通过`：无人物残留 + 内容与原图一致（或原图无人物但等价）；
   - `△ 通过但有小瑕疵`：可用但注明（轻微位移、极淡残笔等，写明具体现象）；
   - `✘ 不合格 → 回滚`：任何缺字/多字/ghosting/错位/仍见人物/明显糊 → `cp orig/<pfile> 板书_分块/<date>/<pfile>`（可 `cmp` 校验与原备份二进一致），并写明原因。
5. **量化辅助**（不是替代目视）：对齐后残差（允许整板 1 px 偏移；滑动/推拉板的整板小幅下移属另一问题，内容一致且位移很小时可 △）；新增/缺失笔画簇（原/新笔画集合外距离 >4 px 的像素）；尺寸一致；`report.json` 的 `ghost_frac` 排序优先看高 ghost 的 label。
6. 写 `去遮挡/<date>/check.md`（通过/回滚分布、逐 p 表、备注）；全局写 `去遮挡/总览.md`（方法、统计、回滚原因归类）。

## 4. 经验与教训

- **窗口内容必须一致**：长窗口常把后一状态混进来；换板（推拉板）或窗口内擦改/改写会让中值取到后一状态或缺行。`ghost_frac` 高/低都不可单独作依据，必须逐张目视 + index 对照。
- **宁严勿松**：有疑点就回滚（回滚无损，orig 在）；原图无遮挡时替换没有收益，新图的任何小瑕疵（糊/位移/污渍）都可回滚。
- 每个保留图也要检查「与原始 source 同一时刻」；尤其是内容被擦后又重写的板面（后写内容混入即回滚）。
- 替换后**重跑 `build_img_pdf.js`**（及可选带图注版）并校验页数/图片数/`pdftotext`=0；更新 `总览.md`、`板书_分块/总览.md` 的“去遮挡”小节与统计。
- 核对备份：被回滚的 p_* 与 `orig/` `cmp` 一致；保留新图的 p_* 与 orig 不同；所有 `orig` 保留便于追溯。
