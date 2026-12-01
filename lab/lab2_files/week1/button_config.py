"""ECE5725 Lab2: all pin choices use BCM numbering (not physical pin numbers).

IMPORTANT: External GPIO26/GPIO16 are PROPOSALS, not verified wiring.
Have the TA check free pins and the circuit BEFORE powering up the Pi.
The two external switches use 10k pull-up to 3.3V, 1k series to GPIO,
and switch to GND (pressed -> LOW), per Lab2 pp.4-5.
"""
PINS = {
    17: ("Pause", "pause"),
    22: ("Forward 10s", "seek 10 0"),
    23: ("Back 10s", "seek -10 0"),
    27: ("Quit", "quit"),
    26: ("Forward 30s", "seek 30 0"),
    16: ("Back 30s", "seek -30 0"),
}
QUIT_PIN = 27

def setup_gpio():
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    for pin in PINS:
        GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    return GPIO
