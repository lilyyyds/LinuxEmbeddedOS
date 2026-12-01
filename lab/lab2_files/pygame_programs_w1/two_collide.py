import pygame
import os
import time
import RPi.GPIO as GPIO
from pygame.math import Vector2

# Uncomment to force display on the piTFT
# os.putenv('SDL_VIDEODRIVER', 'fbcon')
# os.putenv('SDL_FBDEV', '/dev/fb1')

BAIL_PIN = 27          # piTFT button: ends the program
TIMEOUT = 30           # seconds
BALL_IMAGE = "magic_ball.png"

GPIO.setmode(GPIO.BCM)
GPIO.setup(BAIL_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

pygame.init()

size = width, height = 320, 240
black = 0, 0, 0

screen = pygame.display.set_mode(size)
image = pygame.image.load(BALL_IMAGE)


class Ball:
    def __init__(self, diameter, pos, vel):
        self.image = pygame.transform.scale(image, (diameter, diameter))
        self.r = diameter / 2
        self.mass = self.r ** 2              # mass proportional to area
        self.pos = Vector2(pos)              # center, float precision
        self.vel = Vector2(vel)

    def move(self):
        self.pos += self.vel
        # Bounce off walls; clamp so the ball never sticks in a wall
        if self.pos.x - self.r < 0 or self.pos.x + self.r > width:
            self.vel.x = -self.vel.x
            self.pos.x = max(self.r, min(width - self.r, self.pos.x))
        if self.pos.y - self.r < 0 or self.pos.y + self.r > height:
            self.vel.y = -self.vel.y
            self.pos.y = max(self.r, min(height - self.r, self.pos.y))

    def draw(self, surface):
        surface.blit(self.image, self.image.get_rect(center=self.pos))


def collide(a, b):
    """Elastic collision between two circular balls."""
    delta = a.pos - b.pos
    dist = delta.length()
    if dist == 0 or dist > a.r + b.r:
        return                               # not touching

    n = delta / dist                         # unit normal, b -> a
    rel = (a.vel - b.vel).dot(n)             # closing speed along normal

    if rel < 0:                              # only if moving toward each other
        total = a.mass + b.mass
        a.vel -= (2 * b.mass / total) * rel * n
        b.vel += (2 * a.mass / total) * rel * n

    # Push apart so they don't stay overlapped and re-collide
    overlap = a.r + b.r - dist
    a.pos += n * overlap * (b.mass / total)
    b.pos -= n * overlap * (a.mass / total)


# Ball 1: big and slow. Ball 2: small and fast.
ball1 = Ball(80, (60, 60), (1.0, 1.5))
ball2 = Ball(30, (250, 180), (-3.5, -2.5))

clock = pygame.time.Clock()
start = time.time()
running = True

try:
    while running:
        # Exit: bail-out button, timeout, or window close
        if not GPIO.input(BAIL_PIN) or time.time() - start > TIMEOUT:
            running = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        ball1.move()
        ball2.move()
        collide(ball1, ball2)

        screen.fill(black)
        ball1.draw(screen)
        ball2.draw(screen)
        pygame.display.flip()
        clock.tick(60)
finally:
    pygame.quit()
    GPIO.cleanup()