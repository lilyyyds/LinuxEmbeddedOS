import RPi.GPIO as GPIO
import time
import sys

GPIO.setmode(GPIO.BCM)

GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(23, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(27, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(19, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(26, GPIO.IN, pull_up_down=GPIO.PUD_UP)

fifo = open("/home/pi/lab2_files/video_fifo", "w")

def send(label, cmd):
    print(label)
    fifo.write(cmd + "\n")
    fifo.flush()

def GPIO17_callback(channel):
    send("pause", "pause")

def GPIO22_callback(channel):
    send("FWD 10", "seek 10")

def GPIO23_callback(channel):
    send("BWD 10", "seek -10")

def GPIO19_callback(channel):
    send("FWD 30", "seek 30")

def GPIO26_callback(channel):
    send("BWD 30", "seek -30")

GPIO.add_event_detect(17, GPIO.FALLING, callback=GPIO17_callback, bouncetime=300)
GPIO.add_event_detect(22, GPIO.FALLING, callback=GPIO22_callback, bouncetime=300)
GPIO.add_event_detect(23, GPIO.FALLING, callback=GPIO23_callback, bouncetime=300)
GPIO.add_event_detect(19, GPIO.FALLING, callback=GPIO19_callback, bouncetime=300)
GPIO.add_event_detect(26, GPIO.FALLING, callback=GPIO26_callback, bouncetime=300)

GPIO.wait_for_edge(27, GPIO.FALLING)
send("QUIT", "quit")
fifo.close()
GPIO.cleanup()
sys.exit()