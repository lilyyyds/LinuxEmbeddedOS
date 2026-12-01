"""Read 4 built-in + 2 external buttons; Ctrl+C or GPIO27 exits."""
import time
from button_config import PINS, QUIT_PIN, setup_gpio


def main():
    GPIO = setup_gpio()
    last = {pin: GPIO.input(pin) for pin in PINS}
    print("6 buttons ready. Press GPIO27 to exit.", flush=True)
    try:
        while True:
            for pin, (label, _) in PINS.items():
                now = GPIO.input(pin)
                if last[pin] == GPIO.HIGH and now == GPIO.LOW:
                    print(f"Button GPIO{pin} has been pressed: {label}", flush=True)
                    if pin == QUIT_PIN:
                        return
                last[pin] = now
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()
