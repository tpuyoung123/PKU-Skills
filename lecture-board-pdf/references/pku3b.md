# pku3b.md — pku3b 的部署与使用（教学网回放下载工具）

> 上游：`https://github.com/sshwy/pku3b`（Rust CLI，北大教学网命令行工具：作业/公告/课表/成绩/回放等）。
> 本 skill 只依赖它的 `video` 子命令（列回放 / 下载回放），Stage 0 用；命令名 `video` 可简写 `v`，`download` 可简写 `down`。
> 需要带 `video` 子命令的较新版本（`pku3b --help` 中应有 `video`/`v`）；若版本过旧导致登录或子命令异常，升级到最新 release（或自编译含修复的源码）。

## 1. 安装 / 部署

三种方式任选；装完**必须重新打开终端**（否则 PATH 里找不到 `pku3b`）。

**A. cargo（Windows / Linux / macOS 通用，推荐有 Rust 工具链时）**
```bash
cargo install --locked pku3b
# 可选：启用 keyring 功能（敏感信息存系统钥匙串，默认明文写配置文件）
cargo install --locked pku3b --features keyring
```
- 一定要加 `--locked`：使用发布时锁定的依赖版本；不加可能拉到更新的依赖导致编译失败。
- 更新：重跑同一条命令。
- 需要特定修复/分支时从源码构建：`git clone https://github.com/sshwy/pku3b && cd pku3b && cargo build --release`，产物在 `target/release/pku3b`（Windows 为 `pku3b.exe`），复制到任意目录后用 `PKU3B=<path>` 指定即可，无需进 PATH。

**B. Windows（官方安装脚本）**
PowerShell 中先确认能访问 GitHub（输出 `200` 即通）：
```powershell
(Invoke-WebRequest -Uri "https://github.com/sshwy/pku3b" -Method Head).StatusCode
```
临时关闭「Windows 安全中心 > 病毒和威胁防护 > 实时保护」（否则下载的 .bat 会被拦），然后下载 `assets/windows_install.bat` 并以目标版本号为参数运行；脚本把 `pku3b.exe` 安装到用户目录并写入 PATH。装完重开终端、恢复实时保护。

**C. macOS / Linux**
```bash
brew install sshwy/tools/pku3b                              # macOS
# Linux：从 https://github.com/sshwy/pku3b/releases 下载对应二进制 → 放 PATH（或 cargo install）
```

**验证**：`pku3b --version`；`pku3b --help` 命令列表里应有 `video` / `v`（没有则版本不对或构建未启用该子命令）；`pku3b video --help`、`pku3b help v down` 查看子命令选项。

### FFmpeg（下载回放的硬依赖）
pku3b 拉 HLS 分片后调用 ffmpeg 合并转成 mp4，必须装**完整版 ffmpeg**并在 PATH（`ffmpeg -version` 可运行）：
- Windows：`winget install ffmpeg`；macOS：`brew install ffmpeg`；Linux：`apt install ffmpeg`（或发行版包管理器）。
- 精简版 ffmpeg（缺 mp4/mpegts/hls 等组件）会报 `execute ffmpeg: program not found` 或合并失败；新版 ffmpeg 已移除 `-vsync`，脚本统一用 `-fps_mode vfr|passthrough`。
- 装完同样重开终端。

## 2. 初始化 / 登录

首次使用前登录教学网（IAAA），只需执行一次：
```bash
pku3b init                 # 按提示输入教学网账号、密码
```
- **手机令牌（OTP）**：开启 OTP 的账号登录时会提示输入令牌码；也可在任意命令上加 `--otp-code 123456`。
- 登录状态保存在缓存目录（见 §3），有效期内不会重新登录；`pku3b init` 可重跑修改账号；更多配置看 `pku3b config -h`。
- **多份配置 / 临时账号**：`pku3b --config ./cfg.toml init`，之后同命令带 `--config ./cfg.toml`；或设环境变量 `PKU3B_CONFIG=./cfg.toml`（命令行 `--config` 优先于环境变量）。
- **敏感信息存储（可选）**：默认密码/TT 识图/Bark token 明文写在配置文件；二进制带 `keyring` feature 时可 `pku3b config secret-backend keyring` 迁到系统钥匙串，`plaintext` 恢复明文。

## 3. 缓存目录与磁盘

pku3b 把**登录状态、接口缓存、回放 HLS 临时分片**都放在缓存目录；默认位置由操作系统决定（可用 `pku3b cache show` 查看）。回放体积可达 GB 级，建议显式指向大容量磁盘：
```bash
pku3b --cache-dir <cache_dir> cache show        # 查看缓存占用
pku3b --cache-dir <cache_dir> video download <ID> -o . --cache-dir <cache_dir>
# 或环境变量（命令行 --cache-dir 优先于环境变量）
PKU3B_CACHE_DIR=<cache_dir> pku3b cache show
```
- `pku3b cache clean` 清空缓存；缓存目录缺失会自动重建，**纯缓存可整体删除**（下次自动重建），下载完即可清理。
- 下载时**同时把临时目录变量（`TMP`/`TEMP` 等）指向大容量磁盘**：pku3b/ffmpeg 临时文件可能落到系统临时目录，系统盘空间不足会导致下载或合并失败。
- 下载完成后 `$CACHE_DIR/video_download/<id>/`（约 2× mp4）不会自动清 → 每讲下完 `rm -rf`，全部完成后删整个 cache（`scripts/download_replays.sh` 已做）。

## 4. 回放命令（Stage 0 用到的全部）

```bash
pku3b v ls                       # 当前学期回放列表（课程/日期/16 位回放 ID）；别名 pku3b video list
pku3b v ls --all-term            # 所有学期（补录/跨学期讲次用）
pku3b v -f ls                    # 强制刷新（-f/--force 是 video 级选项，放在子命令前；列表缓存 1 小时）
pku3b v down <ID> -o <out_dir> --cache-dir <cache_dir> -j 4   # 下载并转 mp4 到 out_dir
pku3b help v down                # 查看 video download 的全部选项
```
- **回放 ID**：16 位十六进制字符串，从 `v ls` 列表里复制。
- `video download` 选项：`<ID>`（必填）；`--all-term`（按全学期查 ID）；`-o/--outdir`（输出目录，相对路径可用，默认当前目录）；`-j/--jobs`（分片下载并发，默认 4）；`--cache-dir`；`--config`。`video` 级选项 `-f/--force`（放子命令前，如 `pku3b v -f down <ID>`）、`--otp-code`、`--config`、`--cache-dir` 对子命令同样生效。
- 产物 mp4 命名含课程名与日期，**后续 Stage 1–10 按文件名里的 `YYYY-MM-DD` 识别讲次** → `REPLAY_DIR` 里保持原文件名（或至少保留日期）。
- **下载直连，不走代理**：运行前不要设 `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY`（有的话先 `unset`）。
- 批量下载（本 skill 脚本，逐讲清分片 + 结尾清 cache）：
```bash
REPLAY_DIR="<replay_dir>" CACHE_DIR="<big_disk_cache_dir>" IDS="<id1> <id2> ..." \
  bash scripts/download_replays.sh      # PKU3B 默认 pku3b；非 PATH 二进制时 PKU3B=<path>
```

### 其他常用子命令（本 skill 不依赖，按需）
`pku3b a ls [-a]` 作业列表 / `pku3b a down <ID>` 下附件 / `pku3b a sb <ID> <PATH>` 交作业；`pku3b announcement ls|show <ID>` 公告；`pku3b coursetable`（`ct`）课表；`pku3b grades`（`g`）成绩；`pku3b course-content`（`cc`）课程内容；`pku3b cache [show|clean]`。

## 5. 常见问题（FAQ）

- **`OAuth login error [E21]` / `Too many attempts`**：IAAA 短时间多次登录限频 → 等约半小时再试；不要频繁加 `-f`（登录态在缓存目录里复用）。
- **列表不是最新 / 刚补录的讲次没出现**：列表缓存 1 小时 → `pku3b v -f ls` 强制刷新（`-f` 放子命令前），或先查 `v ls --all-term`。
- **`TLS / certificate verify failed` / `HandshakeFailure` / `unexpected EOF during handshake`**：pku3b 用系统 TLS 与系统证书库，教学网只支持 TLS 1.2 → 更新系统 / Linux 先更新 `ca-certificates` 与 OpenSSL；关闭代理/抓包软件再试；**不要**关闭证书校验。
- **Windows 上刚装完提示找不到命令**：没重开终端；或安装目录没进 PATH（用 `PKU3B=<完整 exe 路径>` 绕过）。
- **下载报 `execute ffmpeg: program not found` / 合并失败**：PATH 里没有 ffmpeg 或装的是精简版 → 装完整版并重开终端。
- **下载/合并因磁盘空间不足失败**：`--cache-dir` 与 `TMP/TEMP` 都换到大容量磁盘，并清旧 cache。
- **调试日志**：`RUST_LOG=info pku3b ...`（PowerShell 先 `$env:RUST_LOG = 'info'`）；`debug`/`trace` 日志可能含 token/cookie，不要公开粘贴。

## 6. 使用注意

- 每讲下载完成后清 `$CACHE_DIR/video_download/<id>/` 残留，全部完成后清整个 cache；`--cache-dir` 与 `TMP/TEMP` 始终放在大容量磁盘。
- **视频源可能无音轨后半段**：若后续转写时长明显偏短，可用 `ffmpeg -ss T -t 20 -i <mp4> -vn -af volumedetect -f null -` 检查该时段音轨（mean_volume 极低/无语音即静音）——属于源视频问题，不是下载或转写错误。
- 补录讲次用同一流程补下：`v ls --all-term` 取 ID → 同一 `download_replays.sh` → 后续各 Stage 增量处理。
