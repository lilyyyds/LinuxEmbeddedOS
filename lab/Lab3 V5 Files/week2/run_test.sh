#!/bin/bash
# UPDATED 2026-11-22: relative to this script, works with 'Lab3 V5 Files'.
set -eu
sleep 10
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
exec /usr/bin/python3 -u ./run_test.py >> ./boot.log 2>&1
