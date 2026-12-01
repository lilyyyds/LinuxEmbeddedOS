#!/usr/bin/env bash
# Usage: ./start_video.sh /absolute/path/to/video.mp4
set -euo pipefail
cd "$(dirname "$0")"
VIDEO="${1:?Usage: ./start_video.sh /path/to/video.mp4}"
FIFO="${VIDEO_FIFO:-/tmp/ece5725_video_fifo}"
export VIDEO_FIFO="$FIFO"
[[ -p "$FIFO" ]] || { [[ ! -e "$FIFO" ]] || { echo "Not a FIFO: $FIFO" >&2; exit 1; }; mkfifo "$FIFO"; }
python3 more_video_control.py &
CONTROLLER_PID=$!
cleanup() { kill "$CONTROLLER_PID" 2>/dev/null || true; wait "$CONTROLLER_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
# IMPORTANT: If your Lab1 MPlayer command needs extra -vo/-vf flags for piTFT,
# insert those VERIFIED flags here, between -quiet and -input.
mplayer -slave -quiet -input "file=$FIFO" "$VIDEO"
