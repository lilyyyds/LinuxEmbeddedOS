#!/bin/bash
# usage: ./capture.sh <prog> <outfile>   (prog must already be running in another terminal)
PROG=$1; OUT=$2
cd /home/pi/lab4_files/lab4_files_f26/c_tests

snap() {
  echo "== $1 =="
  ps -alef | grep -E "sort_v1|$PROG" | grep -v grep
  echo "-- chrt $PROG --";   chrt -p $(pgrep -x $PROG)
  if pgrep -x sort_v1 > /dev/null; then
    echo "-- chrt sort_v1 --"; chrt -p $(pgrep -x sort_v1 | head -1)
  fi
  echo
}

{ echo "# $PROG  $(date)"; uname -a; echo; snap "UNLOADED"; } > "$OUT"

for i in $(seq 1 20); do (while true; do ./sort_v1 > /dev/null; done) & done
sleep 5
snap "LOADED (20x sort_v1)" >> "$OUT"

echo "Load running - check/screenshot the scope, then press Enter to stop load."
read
kill $(jobs -p) 2>/dev/null; killall sort_v1 2>/dev/null
sleep 1; pgrep sort_v1 > /dev/null && echo "WARNING: sort_v1 still running" || echo "load stopped"
cat "$OUT"
