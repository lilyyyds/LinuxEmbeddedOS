import RPi.GPIO as GPIO 

import time 

 

GPIO.setmode(GPIO.BCM) 

 

# Set up the four piTFT buttons 

GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP) 

GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP) 

GPIO.setup(23, GPIO.IN, pull_up_down=GPIO.PUD_UP) 

GPIO.setup(27, GPIO.IN, pull_up_down=GPIO.PUD_UP) 

 

# Open FIFO 

fifo = open("/home/pi/lab1_files/video_fifo", "w") 

 

while True: 

 

    time.sleep(0.2) 

 

    # GPIO 17: Pause / Resume 

    if not GPIO.input(17): 

        print("Button 17 pressed - Pause/Resume") 

        fifo.write("pause\n") 

        fifo.flush() 

 

    # GPIO 22: Fast forward 10 seconds 

    if not GPIO.input(22): 

        print("Button 22 pressed - Fast forward 10 seconds") 

        fifo.write("seek 10 0\n") 

        fifo.flush() 

 

    # GPIO 23: Rewind 10 seconds 

    if not GPIO.input(23): 

        print("Button 23 pressed - Rewind 10 seconds") 

        fifo.write("seek -10 0\n") 

        fifo.flush() 

 

    # GPIO 27: Quit mplayer 

    if not GPIO.input(27): 

        print("Button 27 pressed - Quit mplayer") 

        fifo.write("quit\n") 

        fifo.flush() 

        break 

 

fifo.close() 

GPIO.cleanup() 

 

 

 

 
