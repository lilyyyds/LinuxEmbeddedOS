#!/usr/bin/env python3
"""Lab 3 Step 5: run_test.py -- automatic drive sequence; screen like rolling_control."""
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

tw.DUTY = 99                      # Step 5: full speed = 99%
TIMEOUT = 120                     # seconds, safety net
QUIT_PIN = tw.LEFT_STOP           # physical quit button (GPIO 22)

# Flip these if "forward" drives the robot backwards (check with wheels lifted).
L_FWD, R_FWD = 'CW', 'CCW'
REV = {'CW': 'CCW', 'CCW': 'CW'}
SEQUENCE = [  # (label, seconds, left, right)
    ('Forward',     2, L_FWD,      R_FWD),
    ('Stop',        1, 'STOP',     'STOP'),
    ('Backward',    2, REV[L_FWD], REV[R_FWD]),
    ('Stop',        1, 'STOP',     'STOP'),
    ('Pivot Left',  2, REV[L_FWD], R_FWD),
    ('Stop',        1, 'STOP',     'STOP'),
    ('Pivot Right', 2, L_FWD,      REV[R_FWD]),
    ('Stop',        1, 'STOP',     'STOP'),
]
NAMES = {'CW': 'Clkwise', 'CCW': 'Counter-Clk', 'STOP': 'Stop'}

# ---- state ----
t0 = time.time()
state = {'Left': 'STOP', 'Right': 'STOP'}
history = {s: deque([('STOP', 0)] * 3, maxlen=3) for s in state}
started = False
paused = False
step = 0
step_end = 0.0
remaining = 0.0

def command(side, direction):
    if state[side] == direction:
        return
    state[side] = direction
    tw.drive(side, direction)
    history[side].appendleft((direction, int(time.time() - t0)))

def run_step(now):
    global step_end
    _, secs, left, right = SEQUENCE[step]
    command('Left', left)
    command('Right', right)
    step_end = now + secs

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
START = pygame.Rect(160, 140, 150, 38)

def text(s, pos, f=font):
    screen.blit(f.render(s, True, (255, 255, 255)), pos)

def draw():
    screen.fill((0, 0, 0))
    for side, x in (('Left', 10), ('Right', 170)):
        text(f'{side}: {NAMES[state[side]]}', (x, 10))
        text(f'{side} History', (x, 45), small)
        for i, (d, t) in enumerate(history[side]):
            text(f'{NAMES[d]:<12}{t}', (x, 70 + i * 22), small)
    status = 'PAUSED' if paused else (SEQUENCE[step][0] if started else 'Press START')
    text(status, (10, 150), small)
    if not started:
        pygame.draw.rect(screen, (30, 90, 200), START)
        text('START', (START.x + 48, START.y + 11))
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
        now = time.time()
        if tw.GPIO.input(QUIT_PIN) == tw.GPIO.LOW:   # physical quit
            break
        pitft.update()
        for event in pygame.event.get():
            # One action per tap: ignore the paired press/release and finger bounce.
            if (event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
                    and now - last_tap > 0.3):
                last_tap = now
                x, y = event.pos
                tap = (319 - x, 239 - y)   # touch panel is rotated 180 deg vs display
                if QUIT.collidepoint(tap):
                    running = False
                elif PANIC.collidepoint(tap):
                    if not paused:
                        remaining = max(0.0, step_end - now)
                        for s in state:
                            command(s, 'STOP')
                        paused = True
                    else:
                        paused = False
                        if started:   # finish the interrupted step
                            _, _, left, right = SEQUENCE[step]
                            command('Left', left)
                            command('Right', right)
                            step_end = now + remaining
                elif START.collidepoint(tap) and not started and not paused:
                    started = True
                    step = 0
                    run_step(now)
        # Advance the sequence without blocking, so touch/quit stay responsive.
        if started and not paused and now >= step_end:
            step = (step + 1) % len(SEQUENCE)
            run_step(now)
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