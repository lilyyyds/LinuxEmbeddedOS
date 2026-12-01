import pygame
import os
import time
import RPi.GPIO as GPIO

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
speed = [2, 2]

screen = pygame.display.set_mode(size)
ball = pygame.image.load(BALL_IMAGE)
ball = pygame.transform.scale(ball, (60, 60))
ballrect = ball.get_rect()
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

        # Move, then bounce off the walls
        ballrect = ballrect.move(speed)
        if ballrect.left < 0 or ballrect.right > width:
            speed[0] = -speed[0]
        if ballrect.top < 0 or ballrect.bottom > height:
            speed[1] = -speed[1]

        # Draw
        screen.fill(black)
        screen.blit(ball, ballrect)
        pygame.display.flip()
        clock.tick(60)
finally:
    pygame.quit()
    GPIO.cleanup()