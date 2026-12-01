import pygame, pigame
from pygame.locals import *
from pygame.math import Vector2
import os
import time
import RPi.GPIO as GPIO

# control_two_collide.py: two-level touch menu controlling the two_collide animation.
# Level 1: Start | Quit (+ coordinates).  Level 2: Back | Pause | Fast | Slow.
# Touch is rotated 180 deg from the display: screen = (320-x, 240-y)

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
TIMEOUT = 300
W, H = 320, 240
ANIM_H = 195                     # animation area above, button strip below
LOCKOUT = 0.3                    # s: ignore taps right after a menu change

os.putenv('SDL_MOUSEDRV', 'dummy')
os.putenv('SDL_MOUSEDEV', '/dev/null')
os.putenv('DISPLAY', '')

GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)   # bail-out button

pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()

font_big = pygame.font.Font(None, 40)
font_btn = pygame.font.Font(None, 30)
font_small = pygame.font.Font(None, 24)
image = pygame.image.load("magic_ball.png")


def make_button(label, font, x0, width):
    """Label centered in a hit box that spans the bottom strip."""
    hit = pygame.Rect(x0, ANIM_H, width, H - ANIM_H)
    surface = font.render(label, True, WHITE)
    return {"surface": surface,
            "rect": surface.get_rect(center=hit.center),
            "hit": hit}

L1 = {"start": make_button("Start", font_big, 0, 115),
      "quit":  make_button("Quit", font_big, 205, 115)}

L2 = {"back":  make_button("Back", font_btn, 0, 80),
      "pause": make_button("Pause", font_btn, 80, 80),
      "fast":  make_button("Fast", font_btn, 160, 80),
      "slow":  make_button("Slow", font_btn, 240, 80)}


class Ball:
    def __init__(self, diameter, pos, vel):
        self.image = pygame.transform.scale(image, (diameter, diameter))
        self.r = diameter / 2
        self.mass = self.r ** 2
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)

    def move(self, speed):
        self.pos += self.vel * speed
        if self.pos.x - self.r < 0 or self.pos.x + self.r > W:
            self.vel.x = -self.vel.x
            self.pos.x = max(self.r, min(W - self.r, self.pos.x))
        if self.pos.y - self.r < 0 or self.pos.y + self.r > ANIM_H:
            self.vel.y = -self.vel.y
            self.pos.y = max(self.r, min(ANIM_H - self.r, self.pos.y))

    def draw(self):
        lcd.blit(self.image, self.image.get_rect(center=self.pos))


def collide(a, b):
    delta = a.pos - b.pos
    dist = delta.length()
    if dist == 0 or dist > a.r + b.r:
        return
    n = delta / dist
    rel = (a.vel - b.vel).dot(n)
    total = a.mass + b.mass
    if rel < 0:
        a.vel -= (2 * b.mass / total) * rel * n
        b.vel += (2 * a.mass / total) * rel * n
    overlap = a.r + b.r - dist
    a.pos += n * overlap * (b.mass / total)
    b.pos -= n * overlap * (a.mass / total)


def new_balls():
    return (Ball(70, (60, 60), (1.0, 1.5)),
            Ball(30, (250, 150), (-3.0, -2.0)))


level = 1
balls = None
paused = False
speed = 1.0
message = ""
last_change = 0.0
start = time.time()
code_run = True

while code_run:
    pitft.update()
    for event in pygame.event.get():
        if event.type != MOUSEBUTTONUP:
            continue
        raw_x, raw_y = pygame.mouse.get_pos()
        x, y = W - raw_x, H - raw_y              # undo the flip
        print("Touch at %d, %d (level %d)" % (x, y, level))

        if time.time() - last_change < LOCKOUT:
            continue                             # ignore bounce after menu change

        if level == 1:
            if L1["quit"]["hit"].collidepoint(x, y):
                print("Quit hit")
                code_run = False
            elif L1["start"]["hit"].collidepoint(x, y):
                print("Start hit")
                balls = new_balls()
                paused, speed, message = False, 1.0, ""
                level, last_change = 2, time.time()
            else:
                message = "Touch at %d, %d" % (x, y)
        else:
            if L2["back"]["hit"].collidepoint(x, y):
                print("Back hit")
                balls = None
                level, last_change = 1, time.time()
            elif L2["pause"]["hit"].collidepoint(x, y):
                paused = not paused
                print("Paused" if paused else "Restarted")
            elif L2["fast"]["hit"].collidepoint(x, y):
                speed = min(speed * 1.5, 8.0)
                print("Faster: speed x%.2f" % speed)
            elif L2["slow"]["hit"].collidepoint(x, y):
                speed = max(speed / 1.5, 0.125)
                print("Slower: speed x%.2f" % speed)

    if not GPIO.input(17):
        print("button17, bailout")
        code_run = False
    if time.time() - start > TIMEOUT:
        print("timeout")
        code_run = False

    # Update animation
    if balls and not paused:
        balls[0].move(speed)
        balls[1].move(speed)
        collide(balls[0], balls[1])

    # Draw
    lcd.fill(BLACK)
    if balls:
        balls[0].draw()
        balls[1].draw()
    if level == 1:
        for b in L1.values():
            lcd.blit(b["surface"], b["rect"])
        if message:
            text = font_small.render(message, True, WHITE)
            lcd.blit(text, text.get_rect(center=(160, 220)))
    else:
        L2["pause"]["surface"] = font_btn.render(
            "Resume" if paused else "Pause", True, WHITE)
        L2["pause"]["rect"] = L2["pause"]["surface"].get_rect(
            center=L2["pause"]["hit"].center)
        for b in L2.values():
            lcd.blit(b["surface"], b["rect"])
    pygame.display.flip()

    clock.tick(30)

pygame.quit()
GPIO.cleanup()
del(pitft)