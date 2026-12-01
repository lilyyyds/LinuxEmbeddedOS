"""GPIO edge-event callbacks (not a polling scan). Run via ./start_video_cb.sh."""
import threading
from button_config import PINS, QUIT_PIN, setup_gpio
from video_common import send_mplayer


def main():
    GPIO = setup_gpio()
    finished = threading.Event()

    def on_press(pin):
        label, command = PINS[pin]
        print(f"Callback GPIO{pin}: {label}", flush=True)
        send_mplayer(command)
        if pin == QUIT_PIN:
            finished.set()  # main thread handles shutdown/cleanup

    try:
        for pin in PINS:
            GPIO.add_event_detect(pin, GPIO.FALLING, callback=on_press, bouncetime=250)
        print("Callback controller ready", flush=True)
        finished.wait()
    except KeyboardInterrupt:
        send_mplayer("quit")
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()
