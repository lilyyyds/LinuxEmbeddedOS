#
# jfs9, 9/12/2022  code to test bail out button AND global variable
#
import time
import RPi.GPIO as GPIO
import sys

GPIO.setmode(GPIO.BCM)   # Set for broadcom numbering not board numbers...
# setup piTFT buttons
#                        V need this so that button doesn't 'float'!
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)  # 17, 22, 3=23, 27 are piTFT buttons
GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(23, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(27, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(26, GPIO.IN, pull_up_down=GPIO.PUD_UP)  # external button

def gpio17_callback(channel):   #  callback for gpio17 
    print ("hit button 17")     #   set code_run with NO global
    code_run = False
    print ("In 17_CB, code_run = " + str(code_run))

def gpio27_callback(channel):   #  callback for gpio 27
    global code_run             # Set code_run with global
    print ("quit")   # quit 
    code_run = False  # set flag to end this python routine
    print ("In 27_CB code_run = " + str(code_run) )

def gpio22_callback(channel):   #  callback for gpio 22
    print ("hit button 22")     #   set var_a with NO global
    var_a = False
    print ("In 22_CB, var_a = " + str(var_a) )

def gpio23_callback(channel):   #  callback for gpio 23
    global var_a
    print ("hit button 23")     #   set var_a with  global
    if (var_a == True):
        var_a = False
    else:
        var_a=True
    print ("In 23_CB, var_a = " + str(var_a) )

GPIO.add_event_detect(17, GPIO.FALLING, callback=gpio17_callback, bouncetime=400)
GPIO.add_event_detect(27, GPIO.FALLING, callback=gpio27_callback, bouncetime=400)
GPIO.add_event_detect(22, GPIO.FALLING, callback=gpio22_callback, bouncetime=400)
GPIO.add_event_detect(23, GPIO.FALLING, callback=gpio23_callback, bouncetime=400)

var_a = True
code_run = True
while code_run:
    print ("In main loop, code_run = " + str(code_run) + " var_a = " + str(var_a) )
    time.sleep(1)  #  sleep
#
GPIO.cleanup()
