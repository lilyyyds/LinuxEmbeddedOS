import pygame, pigame
from pygame.locals import *
import os
import time
import RPi.GPIO as GPIO

# quit_button.py: single 'Quit' button on the lower edge of the piTFT.
# Touch coordinates on this piTFT are rotated 180 deg from the display,
# so every tap is converted: x, y = 320 - x, 240 - y

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
TIMEOUT = 30

os.putenv('SDL_MOUSEDRV', 'dummy')
os.putenv('SDL_MOUSEDEV', '/dev/null')
os.putenv('DISPLAY', '')

GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)

pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((320, 240))
pygame.mouse.set_visible(False)

font_big = pygame.font.Font(None, 50)
quit_surface = font_big.render('Quit', True, WHITE)
quit_rect = quit_surface.get_rect(center=(160, 210))
hit_area = quit_rect.inflate(40, 20) 

lcd.fill(BLACK)
lcd.blit(quit_surface, quit_rect)
pygame.display.flip()

start = time.time()
code_run = True

while code_run:
    pitft.update()
    for event in pygame.event.get():
        if event.type == MOUSEBUTTONUP:
            x, y = pygame.mouse.get_pos()
            x, y = 320 - x, 240 - y
            print(x, y)
            if hit_area.collidepoint(x, y):
                print("Quit hit")
                code_run = False

    if not GPIO.input(17):
        print("button17, bailout")
        code_run = False

    if time.time() - start > TIMEOUT:
        print("timeout")
        code_run = False

    time.sleep(0.1)

pygame.quit()
GPIO.cleanup()
del(pitft)