#!/bin/bash
#
# jfs9: 9/10/2026: script to test output redirection and background processing
#

echo "Running: python t1.py > t1.out &"
python t1.py > t1.out &
