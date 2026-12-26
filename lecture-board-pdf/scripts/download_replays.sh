#!/bin/bash
# download_replays.sh — batch-download PKU teaching-net replays via pku3b (video subcommand).
# usage:
#   REPLAY_DIR="<replay_dir>" CACHE_DIR="<cache_dir_on_big_disk>" \
#   IDS="id1 id2 id3 ..." bash download_replays.sh
# env:
#   PKU3B      pku3b binary (default `pku3b` on PATH; needs the `video` subcommand build)
#   REPLAY_DIR output dir for mp4 (required)
#   CACHE_DIR  temp/cache dir for HLS segments (default <REPLAY_DIR>/../pku3b_tmp) — MUST be on a big disk,
#              pku3b writes GB-scale ts segments there; set TMP/TEMP to it too (otherwise it may fall back to the system temp)
#   IDS        space-separated 16-hex replay IDs (get via: $PKU3B video list --all-term)
# Notes:
#   - replay downloads go DIRECT (no proxy): do NOT set HTTP(S)_PROXY for this script
#   - pku3b keeps segments under $CACHE_DIR/video_download/<id>/ (~2x mp4 size) after finishing -> cleaned below
#   - pku3b auto-creates a missing cache dir
set -u
PKU3B=${PKU3B:-pku3b}
REPLAY_DIR=${REPLAY_DIR:?set REPLAY_DIR}
CACHE_DIR=${CACHE_DIR:-$REPLAY_DIR/../pku3b_tmp}
IDS=${IDS:?set IDS}
mkdir -p "$REPLAY_DIR" "$CACHE_DIR"
cd "$REPLAY_DIR" || exit 1
for id in $IDS; do
  echo "=== $id $(date +%H:%M:%S)"
  TMP="$CACHE_DIR" TEMP="$CACHE_DIR" "$PKU3B" video download "$id" -o . --cache-dir "$CACHE_DIR" 2>&1 | sed 's/\x1b\[[0-9;]*[A-Za-z]//g'
  # clean segments of the finished replay (keeps 2x disk space free)
  rm -rf "$CACHE_DIR/video_download/$id" 2>/dev/null
done
# ---- cleanup cache after all downloads ----
# $CACHE_DIR is a pure cache/temp dir (video_download/<id> ts segments ≈2x mp4, ua-*.json, with_cache-*);
# pku3b re-creates it automatically on the next run, so remove it entirely when done.
rm -rf "$CACHE_DIR" 2>/dev/null
echo "cache cleaned: $CACHE_DIR"
echo "ALL_DONE $(date +%H:%M:%S)"
