import RPi.GPIO as GPIO
import time

# Left motor: channel A
AIN1 = 5
AIN2 = 6
PWMA = 4

# Right motor: channel B
BIN1 = 20
BIN2 = 21
PWMB = 16

# Six physical buttons
LEFT_CW = 17
LEFT_STOP = 22
LEFT_CCW = 27

RIGHT_CW = 23
RIGHT_STOP = 19
RIGHT_CCW = 26

FREQUENCY = 50
DUTY = 100
DEBOUNCE_TIME = 0.05

BUTTONS = [LEFT_CW, LEFT_STOP, LEFT_CCW, RIGHT_CW, RIGHT_STOP, RIGHT_CCW]
# name: (IN1, IN2, PWM pin, CW button, STOP button, CCW button)
WHEELS = {
    "Left": (AIN1, AIN2, PWMA, LEFT_CW, LEFT_STOP, LEFT_CCW),
    "Right": (BIN1, BIN2, PWMB, RIGHT_CW, RIGHT_STOP, RIGHT_CCW),
}

pwm = {}
raw_state = {}
stable_state = {}
changed_at = {}


def set_motor(pwm, in1, in2, direction):
    # Disable drive before changing direction
    pwm.ChangeDutyCycle(0)

    if direction == "STOP":
        # TB6612FNG Stop: IN1=LOW, IN2=LOW, PWM=HIGH
        GPIO.output(in1, GPIO.LOW)
        GPIO.output(in2, GPIO.LOW)
        pwm.ChangeDutyCycle(100)

    else:
        # Brief braking interval before applying direction
        time.sleep(0.02)

        if direction == "CW":
            GPIO.output(in1, GPIO.HIGH)
            GPIO.output(in2, GPIO.LOW)
        elif direction == "CCW":
            GPIO.output(in1, GPIO.LOW)
            GPIO.output(in2, GPIO.HIGH)

        pwm.ChangeDutyCycle(DUTY)


def drive(name, direction):
    """Drive wheel 'Left' or 'Right' CW / CCW / STOP."""
    in1, in2 = WHEELS[name][:2]
    set_motor(pwm[name], in1, in2, direction)


def setup():
    GPIO.setmode(GPIO.BCM)

    for pin in [PWMA, PWMB, AIN1, AIN2, BIN1, BIN2]:
        GPIO.setup(pin, GPIO.OUT, initial=GPIO.LOW)

    for pin in BUTTONS:
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    for name, (_, _, pwm_pin, _, _, _) in WHEELS.items():
        pwm[name] = GPIO.PWM(pwm_pin, FREQUENCY)
        pwm[name].start(0)
        drive(name, "STOP")

    # Button debounce
    now = time.monotonic()
    for pin in BUTTONS:
        raw_state[pin] = stable_state[pin] = GPIO.input(pin)
        changed_at[pin] = now


def poll_buttons():
    """Debounce buttons; return list of (wheel name, direction) commands."""
    now = time.monotonic()
    pressed = []

    for pin in BUTTONS:
        value = GPIO.input(pin)

        if value != raw_state[pin]:
            raw_state[pin] = value
            changed_at[pin] = now

        if value != stable_state[pin] and now - changed_at[pin] >= DEBOUNCE_TIME:
            stable_state[pin] = value
            if value == GPIO.LOW:
                pressed.append(pin)

    commands = []
    for name, (_, _, _, cw, stop, ccw) in WHEELS.items():
        direction = None

        # Stop has priority, including while held down
        if stable_state[stop] == GPIO.LOW:
            if any(pin in pressed for pin in [cw, stop, ccw]):
                direction = "STOP"

        # Conflicting direction buttons also stop the wheel
        elif stable_state[cw] == GPIO.LOW and stable_state[ccw] == GPIO.LOW:
            if cw in pressed or ccw in pressed:
                direction = "STOP"

        elif cw in pressed:
            direction = "CW"

        elif ccw in pressed:
            direction = "CCW"

        if direction is not None:
            commands.append((name, direction))

    return commands


def cleanup(release_gpio=True):
    # Disable both motors before releasing resources
    for p in pwm.values():
        p.ChangeDutyCycle(0)
    for p in pwm.values():
        p.stop()
    pwm.clear()
    if release_gpio:
        GPIO.cleanup()


if __name__ == "__main__":
    try:
        setup()
        print("Both motors stopped.")
        print("Left:  GPIO 17=CW, 22=STOP, 27=CCW")
        print("Right: GPIO 23=CW, 19=STOP, 26=CCW")
        print("Press Ctrl+C to quit.")

        while True:
            for name, direction in poll_buttons():
                drive(name, direction)
                print(name, "-", direction, flush=True)
            time.sleep(0.005)

    except KeyboardInterrupt:
        print("\nEnd")

    finally:
        cleanup()