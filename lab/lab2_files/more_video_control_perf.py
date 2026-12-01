
import RPi.GPIO as GPIO
import time
import sys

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

# Performance test settings
RUN_TIME = 10.0
POLL_INTERVAL = None if sys.argv[1] == "none" else float(sys.argv[1])

# Set POLL_INTERVAL = None for the no-sleep test


def send(label, cmd):
    print(label)
    fifo.write(cmd + "\n")
    fifo.flush()


# Record the starting time
start_time = time.monotonic()

print("Polling performance test started.")
print("Polling interval:", POLL_INTERVAL)

try:
    # Run the polling loop for 10 seconds
    while time.monotonic() - start_time < RUN_TIME:

        # Sleep between polling operations
        if POLL_INTERVAL is not None:
            time.sleep(POLL_INTERVAL)

        # GPIO 17: Pause
        if not GPIO.input(17):
            send("PAUSE", "pause")
            time.sleep(0.3)

        # GPIO 22: Forward 10 seconds
        if not GPIO.input(22):
            send("FWD 10", "seek 10")
            time.sleep(0.3)

        # GPIO 23: Rewind 10 seconds
        if not GPIO.input(23):
            send("BWD 10", "seek -10")
            time.sleep(0.3)

        # GPIO 19: Forward 30 seconds
        if not GPIO.input(19):
            send("FWD 30", "seek 30")
            time.sleep(0.3)

        # GPIO 26: Rewind 30 seconds
        if not GPIO.input(26):
            send("BWD 30", "seek -30")
            time.sleep(0.3)

        # GPIO 27: Quit
        if not GPIO.input(27):
            send("QUIT", "quit")
            break

finally:
    # Clean up resources
    fifo.close()
    GPIO.cleanup()

print("Polling performance test finished.")
