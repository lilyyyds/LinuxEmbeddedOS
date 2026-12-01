import pygame, pigame
from pygame.locals import *
from pygame.math import Vector2
import os
import time
import RPi.GPIO as GPIO

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
TIMEOUT = 120
W, H = 320, 240
ANIM_H = 195

os.putenv('SDL_MOUSEDRV', 'dummy')
os.putenv('SDL_MOUSEDEV', '/dev/null')
os.putenv('DISPLAY', '')

GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)

pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((W, H))
clock = pygame.time.Clock()

font_big = pygame.font.Font(None, 40)
font_small = pygame.font.Font(None, 24)
image = pygame.image.load("magic_ball.png")

start_surface = font_big.render('Start', True, WHITE)
start_rect = start_surface.get_rect(center=(55, 220))
start_hit = pygame.Rect(0, ANIM_H, 115, H - ANIM_H)

quit_surface = font_big.render('Quit', True, WHITE)
quit_rect = quit_surface.get_rect(center=(265, 220))
quit_hit = pygame.Rect(205, ANIM_H, 115, H - ANIM_H)


class Ball:
    def __init__(self, diameter, pos, vel):
        self.image = pygame.transform.scale(image, (diameter, diameter))
        self.r = diameter / 2
        self.mass = self.r ** 2
        self.pos = Vector2(pos)
        self.vel = Vector2(vel)

    def move(self):
        self.pos += self.vel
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


balls = None
message = ""
start = time.time()
code_run = True

while code_run:
    pitft.update()
    for event in pygame.event.get():
        if event.type == MOUSEBUTTONUP:
            raw_x, raw_y = pygame.mouse.get_pos()
            x, y = W - raw_x, H - raw_y
            print("Touch at %d, %d" % (x, y))

            if quit_hit.collidepoint(x, y):
                print("Quit hit")
                code_run = False
            elif start_hit.collidepoint(x, y) and balls is None:
                print("Start hit")
                balls = new_balls()
                message = ""
            else:
                message = "Touch at %d, %d" % (x, y)

    if not GPIO.input(17):
        print("button17, bailout")
        code_run = False
    if time.time() - start > TIMEOUT:
        print("timeout")
        code_run = False

    if balls:
        balls[0].move()
        balls[1].move()
        collide(balls[0], balls[1])

    lcd.fill(BLACK)
    if balls:
        balls[0].draw()
        balls[1].draw()
    if message:
        text = font_small.render(message, True, WHITE)
        lcd.blit(text, text.get_rect(center=(160, 220)))
    if balls is None:
        lcd.blit(start_surface, start_rect)
    lcd.blit(quit_surface, quit_rect)
    pygame.display.flip()

    clock.tick(30)

pygame.quit()
GPIO.cleanup()
del(pitft)