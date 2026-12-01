"""Desktop first; use --touch on physical piTFT with pigame + pitft_touchscreen.

Lab2 pp.2 and 18-22 mix modern KMSDRM with old fbcon examples. Keep
SDL driver autodetection by default. Only use --legacy-fbcon if TA directs.
"""
import argparse
import os
import time


def add_options(parser=None, default_timeout=60):
    parser = parser or argparse.ArgumentParser()
    parser.add_argument("--touch", action="store_true", help="Use pigame touch bridge (piTFT)")
    parser.add_argument("--bail-pin", type=int, default=27, help="BCM pin for physical quit")
    parser.add_argument("--physical-bail", action="store_true",
                        help="Enable Pi GPIO bail-out without touchscreen driver (Week 1)")
    parser.add_argument("--timeout", type=float, default=default_timeout,
                        help="Seconds before automatic exit; 0 disables")
    parser.add_argument("--legacy-fbcon", action="store_true",
                        help="Only for old framebuffer configuration confirmed by TA")
    return parser


class App:
    def __init__(self, args):
        if args.legacy_fbcon:
            os.environ["SDL_VIDEODRIVER"] = "fbcon"
            os.environ["SDL_FBDEV"] = "/dev/fb1"  # check ls -l /dev/fb* first
            os.environ.pop("DISPLAY", None)
        import pygame
        self.pg = pygame
        pygame.init()
        self.screen = pygame.display.set_mode((320, 240))
        pygame.display.set_caption("ECE5725 Lab2")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 26)
        self.small_font = pygame.font.Font(None, 21)
        self.started = time.monotonic()
        self.timeout = args.timeout
        self.touch = None
        self.gpio = None
        self.bail_pin = args.bail_pin
        if args.touch:
            try:
                import pigame
            except ImportError as exc:
                raise RuntimeError("Copy pigame.py AND pitft_touchscreen.py next to the app") from exc
            self.touch = pigame.PiTft()
            pygame.mouse.set_visible(False)
        else:
            pygame.mouse.set_visible(True)
        if args.touch or args.physical_bail:
            try:
                import RPi.GPIO as GPIO
                GPIO.setmode(GPIO.BCM)
                GPIO.setup(self.bail_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
                self.gpio = GPIO
            except ImportError as exc:
                raise RuntimeError("GPIO bail-out needs an RPi with RPi.GPIO installed") from exc

    def is_finished(self):
        if self.timeout > 0 and time.monotonic() - self.started >= self.timeout:
            print("Safety timeout reached", flush=True)
            return True
        if self.gpio and self.gpio.input(self.bail_pin) == self.gpio.LOW:
            print(f"Physical bail-out GPIO{self.bail_pin}", flush=True)
            return True
        return False

    def events(self):
        if self.touch:
            self.touch.update()  # evdev touch -> pygame mouse events
        return self.pg.event.get()

    def click_pos(self, event):
        return getattr(event, "pos", self.pg.mouse.get_pos())

    def text(self, msg, center, color=(235, 240, 250), small=False):
        font = self.small_font if small else self.font
        surface = font.render(str(msg), True, color)
        self.screen.blit(surface, surface.get_rect(center=center))

    def button(self, msg, rect, color=(47, 72, 111)):
        self.pg.draw.rect(self.screen, color, rect, border_radius=5)
        self.text(msg, rect.center, small=True)

    def close(self):
        if self.touch is not None:
            # Lab2 p.17 requires deleting PiTft before program exits.
            del self.touch
            self.touch = None
        if self.gpio is not None:
            self.gpio.cleanup(self.bail_pin)
        self.pg.quit()
