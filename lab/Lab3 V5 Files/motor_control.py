import RPi.GPIO as GPIO
import time

AIN1 = 5
AIN2 = 6
PWMA = 4

FREQUENCY = 50
HALF_SPEED = 50    
FULL_SPEED = 100
STEP_TIME = 3

pwm = None


def stop_motor():

    pwm.ChangeDutyCycle(0)
    GPIO.output(AIN1, GPIO.LOW)
    GPIO.output(AIN2, GPIO.LOW)
    pwm.ChangeDutyCycle(100)


def run_motor(direction, duty):
    pwm.ChangeDutyCycle(0)

    if direction == "CW":
        GPIO.output(AIN1, GPIO.HIGH)
        GPIO.output(AIN2, GPIO.LOW)
    else:
        GPIO.output(AIN1, GPIO.LOW)
        GPIO.output(AIN2, GPIO.HIGH)

    pwm.ChangeDutyCycle(duty)


try:
    GPIO.setmode(GPIO.BCM)

    GPIO.setup(PWMA, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(AIN1, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(AIN2, GPIO.OUT, initial=GPIO.LOW)

    pwm = GPIO.PWM(PWMA, FREQUENCY)
    pwm.start(0)

    for direction in ["CW", "CCW"]:
        stop_motor()
        print(direction, "- stopped", flush=True)
        time.sleep(STEP_TIME)

        run_motor(direction, HALF_SPEED)
        print(direction, "- half speed:", HALF_SPEED, "%", flush=True)
        time.sleep(STEP_TIME)

        run_motor(direction, FULL_SPEED)
        print(direction, "- full speed:", FULL_SPEED, "%", flush=True)
        time.sleep(STEP_TIME)

    stop_motor()
    print("Finished - motor stopped", flush=True)

except KeyboardInterrupt:
    print("\nInterrupted")

finally:
    if pwm is not None:
        pwm.ChangeDutyCycle(0)
        pwm.stop()

    GPIO.cleanup()