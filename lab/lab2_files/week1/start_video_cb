#!/usr/bin/env bash
# Usage: ./start_video_cb.sh /absolute/path/to/video.mp4
set -euo pipefail
cd "$(dirname "$0")"
VIDEO="${1:?Usage: ./start_video_cb.sh /path/to/video.mp4}"
FIFO="${VIDEO_FIFO:-/tmp/ece5725_video_fifo}"
export VIDEO_FIFO="$FIFO"
[[ -p "$FIFO" ]] || { [[ ! -e "$FIFO" ]] || { echo "Not a FIFO: $FIFO" >&2; exit 1; }; mkfifo "$FIFO"; }
python3 more_video_control_cb.py &
CONTROLLER_PID=$!
cleanup() { kill "$CONTROLLER_PID" 2>/dev/null || true; wait "$CONTROLLER_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
# Insert YOUR confirmed Lab1 piTFT video-output flags if required.
mplayer -slave -quiet -input "file=$FIFO" "$VIDEO"
