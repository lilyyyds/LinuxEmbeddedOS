"""Live camera preview on the piTFT (320x240).

    sudo python3 preview.py            # on the piTFT
    python3 preview.py --desktop       # in a window (HDMI/VNC desktop), for debugging

Quit: tap the screen, Ctrl-C, or --timeout seconds.
"""
import argparse
import os
import time

p = argparse.ArgumentParser()
p.add_argument("--desktop", action="store_true", help="show in a desktop window, not the piTFT")
p.add_argument("--timeout", type=float, default=60, help="seconds before auto-quit (0 = never)")
args = p.parse_args()

if not args.desktop:
    # Trixie / SDL2: piTFT is a DRM device (pitft28-capacitive:drm overlay), so use
    # kmsdrm. The old fbcon + /dev/fb1 setup no longer exists in SDL2.
    os.environ["SDL_VIDEODRIVER"] = "kmsdrm"
    # SDL picks the first DRM card with a connected display. If the preview lands on
    # HDMI instead of the piTFT, run with SDL_KMSDRM_DEVICE_INDEX=<n> (see `ls /dev/dri`).
    os.putenv("SDL_MOUSEDRV", "dummy")
    os.putenv("SDL_MOUSEDEV", "/dev/null")
    os.putenv("DISPLAY", "")

import pygame
from picamera2 import Picamera2

W, H = 320, 240

pygame.init()
pitft = None
if not args.desktop:
    try:
        import pigame  # copy pigame.py + pitft_touchscreen.py from Lab 2 into this folder
        pitft = pigame.PiTft()
    except ImportError:
        print("pigame not found: touch-to-quit disabled")
    pygame.mouse.set_visible(False)
screen = pygame.display.set_mode((W, H))
font = pygame.font.Font(None, 24)

cam = Picamera2()
# libcamera "BGR888" = R,G,B byte order in memory, which is what pygame wants
cfg = cam.create_preview_configuration(main={"size": (W, H), "format": "BGR888"})
cam.configure(cfg)
cam.start()

t_start = last = time.time()
fps = 0.0
running = True
try:
    while running:
        if pitft:
            pitft.update()
        for ev in pygame.event.get():
            if ev.type in (pygame.QUIT, pygame.MOUSEBUTTONUP):
                running = False
            elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_q, pygame.K_ESCAPE):
                running = False
        if args.timeout and time.time() - t_start > args.timeout:
            running = False

        frame = cam.capture_array("main")  # (240, 320, 3) uint8
        surf = pygame.image.frombuffer(frame.tobytes(), (W, H), "RGB")
        screen.blit(surf, (0, 0))

        now = time.time()
        fps = 0.9 * fps + 0.1 / max(now - last, 1e-6)
        last = now
        screen.blit(font.render(f"{fps:4.1f} fps", True, (255, 255, 0)), (4, 4))
        pygame.display.flip()
except KeyboardInterrupt:
    pass
finally:
    cam.stop()
    cam.close()
    if pitft:
        del pitft
    pygame.quit()