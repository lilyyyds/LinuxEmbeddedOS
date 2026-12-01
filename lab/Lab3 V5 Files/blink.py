import RPi.GPIO as GPIO
import argparse
import threading
import queue
import time

LED_PIN = 4

parser = argparse.ArgumentParser()
parser.add_argument("frequency", nargs="?", type=int, default=1)
args = parser.parse_args()

if args.frequency <= 0:
    parser.error("Initial frequency must be greater than 0")

commands = queue.Queue()


def read_input():
    while True:
        try:
            text = input("Enter frequency in Hz (0 to quit): ")
        except EOFError:
            commands.put(0)
            return

        try:
            frequency = int(text)
        except ValueError:
            print("Please enter an integer.")
            continue

        if frequency < 0:
            print("Frequency must be greater than 0.")
            continue

        commands.put(frequency)

        if frequency == 0:
            return


GPIO.setmode(GPIO.BCM)

try:
    GPIO.setup(LED_PIN, GPIO.OUT, initial=GPIO.LOW)

    frequency = args.frequency
    print("Frequency:", frequency, "Hz")
    print("Duty cycle: 50%")

    threading.Thread(target=read_input, daemon=True).start()

    led_on = True
    GPIO.output(LED_PIN, GPIO.HIGH)
    next_change = time.monotonic() + 0.5 / frequency

    while True:

        wait_time = max(0, next_change - time.monotonic())

        try:
            new_frequency = commands.get(timeout=wait_time)

        except queue.Empty:
            led_on = not led_on
            GPIO.output(LED_PIN, led_on)
            next_change = time.monotonic() + 0.5 / frequency

        else:
            if new_frequency == 0:
                break

            frequency = new_frequency
            print("Frequency:", frequency, "Hz")

            led_on = True
            GPIO.output(LED_PIN, GPIO.HIGH)
            next_change = time.monotonic() + 0.5 / frequency

except KeyboardInterrupt:
    print("\nEnd")

finally:
    GPIO.cleanup()




# import RPi.GPIO as GPIO
# import time

# LED_PIN = 4 

# GPIO.setmode(GPIO.BCM)

# try:
#     GPIO.setup(LED_PIN, GPIO.OUT, initial=GPIO.LOW)

#     while True:
#         GPIO.output(LED_PIN, GPIO.HIGH)
#         time.sleep(0.5)

#         GPIO.output(LED_PIN, GPIO.LOW)
#         time.sleep(0.5)

# except KeyboardInterrupt:
#     print("\n end")

# finally:
#     GPIO.cleanup()
