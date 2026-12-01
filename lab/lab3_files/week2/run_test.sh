#!/bin/bash
sleep 10
cd /home/pi/lab3_files/week2
/usr/bin/python3 /home/pi/lab3_files/week2/run_test.py >> /home/pi/lab3_files/week2/boot.log 2>&1
