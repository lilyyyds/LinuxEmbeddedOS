import RPi.GPIO as GPIO
import threading
import time

# GPIO setup
GPIO.setmode(GPIO.BCM)

GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(22, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(23, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(27, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(19, GPIO.IN, pull_up_down=GPIO.PUD_UP)
GPIO.setup(26, GPIO.IN, pull_up_down=GPIO.PUD_UP)

# Use /dev/null instead of video_fifo
# No need to start MPlayer during performance testing
fifo = open("/dev/null", "w")
fifo_lock = threading.Lock()

# Performance test settings
RUN_TIME = 10.0

# Signals the main thread to exit early on quit
quit_event = threading.Event()


def send(label, cmd):
    print(label)
    with fifo_lock:
        fifo.write(cmd + "\n")
        fifo.flush()


# Callback routines (run in the GPIO library's background thread)
def pause_callback(channel):
    send("PAUSE", "pause")


def fwd10_callback(channel):
    send("FWD 10", "seek 10")


def bwd10_callback(channel):
    send("BWD 10", "seek -10")


def fwd30_callback(channel):
    send("FWD 30", "seek 30")


def bwd30_callback(channel):
    send("BWD 30", "seek -30")


def quit_callback(channel):
    send("QUIT", "quit")
    quit_event.set()


# Register interrupt callbacks
GPIO.add_event_detect(17, GPIO.FALLING, callback=pause_callback, bouncetime=300)
GPIO.add_event_detect(22, GPIO.FALLING, callback=fwd10_callback, bouncetime=300)
GPIO.add_event_detect(23, GPIO.FALLING, callback=bwd10_callback, bouncetime=300)
GPIO.add_event_detect(19, GPIO.FALLING, callback=fwd30_callback, bouncetime=300)
GPIO.add_event_detect(26, GPIO.FALLING, callback=bwd30_callback, bouncetime=300)
GPIO.add_event_detect(27, GPIO.FALLING, callback=quit_callback, bouncetime=300)

print("Callback performance test started.")
start_time = time.monotonic()

try:
    # Main thread sleeps here: no polling loop.
    # Returns on quit press OR after RUN_TIME seconds.
    quit_event.wait(timeout=RUN_TIME)

finally:
    GPIO.cleanup()
    fifo.close()

print("Callback performance test finished. elapsed = %.2f s"
      % (time.monotonic() - start_time))