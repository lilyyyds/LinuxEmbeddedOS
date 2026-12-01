#!/usr/bin/env python3
"""Lab 3 Step 3: rolling_control.py -- piTFT screen only; motors/buttons from two_wheel.py."""
import os
import sys
import time
from collections import deque

os.environ.pop('DISPLAY', None)   # don't send the window to MobaXterm
# two_wheel.py lives one folder up (~/lab3_files)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame
import pigame                     # from Lab 2
import two_wheel as tw

TIMEOUT = 60
NAMES = {'CW': 'Clkwise', 'CCW': 'Counter-Clk', 'STOP': 'Stop'}

# ---- state ----
t0 = time.time()
state = {'Left': 'STOP', 'Right': 'STOP'}
history = {s: deque([('STOP', 0)] * 3, maxlen=3) for s in state}
paused = False
saved = dict(state)

def command(side, direction):
    if paused or state[side] == direction:
        return
    state[side] = direction
    tw.drive(side, direction)
    history[side].appendleft((direction, int(time.time() - t0)))

# ---- display ----
tw.setup()
pitft = pigame.PiTft()
pygame.init()
pygame.mouse.set_visible(False)
screen = pygame.display.set_mode((320, 240))
font = pygame.font.Font(None, 22)
small = pygame.font.Font(None, 20)
PANIC = pygame.Rect(10, 185, 140, 45)
QUIT = pygame.Rect(200, 185, 110, 45)

def text(s, pos, f=font):
    screen.blit(f.render(s, True, (255, 255, 255)), pos)

def draw():
    screen.fill((0, 0, 0))
    for side, x in (('Left', 10), ('Right', 170)):
        text(f'{side}: {NAMES[state[side]]}', (x, 10))
        text(f'{side} History', (x, 45), small)
        for i, (d, t) in enumerate(history[side]):
            text(f'{NAMES[d]:<12}{t}', (x, 70 + i * 22), small)
    pygame.draw.rect(screen, (0, 160, 0) if paused else (200, 0, 0), PANIC)
    text('RESUME' if paused else 'STOP', (PANIC.x + 35, PANIC.y + 14))
    pygame.draw.rect(screen, (90, 90, 90), QUIT)
    text('QUIT', (QUIT.x + 32, QUIT.y + 14))
    pygame.display.update()

# ---- main loop ----
last_tap = 0
running = True
try:
    while running and time.time() - t0 < TIMEOUT:
        pitft.update()
        for event in pygame.event.get():
            # One action per tap: ignore the paired press/release and finger bounce.
            if (event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
                    and time.time() - last_tap > 0.3):
                last_tap = time.time()
                x, y = event.pos
                tap = (319 - x, 239 - y)   # touch panel is rotated 180 deg vs display
                if QUIT.collidepoint(tap):
                    running = False
                elif PANIC.collidepoint(tap):
                    if not paused:
                        saved = dict(state)
                        for s in state:
                            tw.drive(s, 'STOP')
                        paused = True
                    else:
                        paused = False
                        for s in state:
                            tw.drive(s, saved[s])
        for side, direction in tw.poll_buttons():
            command(side, direction)
        draw()
        time.sleep(0.02)
finally:
    tw.cleanup(release_gpio=False)   # stop motors while GPIO is still open
    del pitft                        # pigame releases its own pins/PWM
    pygame.quit()
    try:
        tw.GPIO.cleanup()            # close GPIO last
    except Exception:
        pass