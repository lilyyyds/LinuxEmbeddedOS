"""Polling version. Run via ./start_video.sh video.mp4.

This is a fresh standalone implementation, not a patch of your Lab1 source.
"""
import os
import time
from button_config import PINS, QUIT_PIN, setup_gpio
from video_common import send_mplayer

POLL_INTERVAL = float(os.environ.get("POLL_INTERVAL", "0.05"))


def main():
    GPIO = setup_gpio()
    previous = {pin: GPIO.input(pin) for pin in PINS}
    print("Polling controller ready", flush=True)
    try:
        while True:
            for pin, (label, command) in PINS.items():
                current = GPIO.input(pin)
                if previous[pin] == GPIO.HIGH and current == GPIO.LOW:
                    print(f"GPIO{pin}: {label}", flush=True)
                    send_mplayer(command)
                    if pin == QUIT_PIN:
                        return
                previous[pin] = current
            if POLL_INTERVAL > 0:
                time.sleep(POLL_INTERVAL)
    except KeyboardInterrupt:
        send_mplayer("quit")
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()
