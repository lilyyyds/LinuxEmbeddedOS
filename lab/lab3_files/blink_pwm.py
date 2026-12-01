import RPi.GPIO as GPIO
import argparse

LED_PIN = 4

parser = argparse.ArgumentParser()
parser.add_argument("frequency", nargs="?", type=int, default=1)
args = parser.parse_args()

if args.frequency <= 0:
    parser.error("Initial frequency must be greater than 0")

GPIO.setmode(GPIO.BCM)
pwm = None

try:
    GPIO.setup(LED_PIN, GPIO.OUT, initial=GPIO.LOW)

    pwm = GPIO.PWM(LED_PIN, args.frequency)
    pwm.start(50)

    print("Frequency:", args.frequency, "Hz")
    print("Duty cycle: 50%")

    while True:
        text = input("Enter frequency in Hz (0 to quit): ")

        try:
            frequency = int(text)
        except ValueError:
            print("Please enter an integer.")
            continue

        if frequency == 0:
            break

        if frequency < 0:
            print("Frequency must be greater than 0.")
            continue

        pwm.ChangeFrequency(frequency)
        print("Frequency:", frequency, "Hz")

except (KeyboardInterrupt, EOFError):
    print("\nEnd")

finally:
    if pwm is not None:
        pwm.ChangeDutyCycle(0)
        pwm.stop()
        pwm= None

    GPIO.cleanup()
    
 