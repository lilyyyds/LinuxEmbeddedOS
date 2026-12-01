import RPi.GPIO as GPIO
import time

GPIO.setmode(GPIO.BCM)

GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)

print("Watching for presses on button number 17")

while True:
    time.sleep(0.01)
    if ( not GPIO.input(17) ):
        print("Button 17 has been pressed")
        time.sleep(0.3)
