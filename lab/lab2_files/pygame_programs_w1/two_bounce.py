import pygame
import os
import time
import RPi.GPIO as GPIO

# Uncomment to force display on the piTFT
# os.putenv('SDL_VIDEODRIVER', 'fbcon')
# os.putenv('SDL_FBDEV', '/dev/fb1')

BAIL_PIN = 27
TIMEOUT = 30
BALL_IMAGE = "magic_ball.png"

GPIO.setmode(GPIO.BCM)
GPIO.setup(BAIL_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

pygame.init()

size = width, height = 320, 240
black = 0, 0, 0

screen = pygame.display.set_mode(size)
image = pygame.image.load(BALL_IMAGE)

# Ball 1: big and slow. Ball 2: small and fast.
ball1 = pygame.transform.scale(image, (80, 80))
ball2 = pygame.transform.scale(image, (30, 30))
rect1 = ball1.get_rect(topleft=(20, 20))
rect2 = ball2.get_rect(topleft=(200, 150))
speed1 = [1, 2]
speed2 = [4, 3]

clock = pygame.time.Clock()


def move(rect, speed):
    """Move a ball and bounce it off the screen edges."""
    rect = rect.move(speed)
    if rect.left < 0 or rect.right > width:
        speed[0] = -speed[0]
    if rect.top < 0 or rect.bottom > height:
        speed[1] = -speed[1]
    return rect


start = time.time()
running = True

try:
    while running:
        if not GPIO.input(BAIL_PIN) or time.time() - start > TIMEOUT:
            running = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # Balls are 'transparent' to each other: no collision check
        rect1 = move(rect1, speed1)
        rect2 = move(rect2, speed2)

        screen.fill(black)
        screen.blit(ball1, rect1)
        screen.blit(ball2, rect2)
        pygame.display.flip()
        clock.tick(60)
finally:
    pygame.quit()
    GPIO.cleanup()