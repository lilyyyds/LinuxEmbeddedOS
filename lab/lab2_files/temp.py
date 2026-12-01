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

while True:
    time.sleep(0.01)
    if ( not GPIO.input(17)):
        print("pause")
        fifo.write("pause\n")
        fifo.flush()
        time.sleep(0.3)
        
    if ( not GPIO.input(22)):
        print("FWD 10")
        fifo.write("seek 10\n")
        fifo.flush()
        time.sleep(0.3)
        
    if ( not GPIO.input(23)):
        print("BWD 10")
        fifo.write("seek -10\n")
        fifo.flush()
        time.sleep(0.3)

    if ( not GPIO.input(19)):
        print("FWD 30")
        fifo.write("seek 30\n")
        fifo.flush()
        time.sleep(0.3)
        
    if ( not GPIO.input(26)):
        print("BWD 30")
        fifo.write("seek -30\n")
        fifo.flush()
        time.sleep(0.3)


    if ( not GPIO.input(27)):
        print("QUIT")
        fifo.write("quit\n")
        fifo.flush()

        fifo.close()
       
        time.sleep(0.3)
        GPIO.cleanup()
        sys.exit()

