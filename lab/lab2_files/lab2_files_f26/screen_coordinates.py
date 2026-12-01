import pygame, pigame
from pygame.locals import *
import os
import time
import RPi.GPIO as GPIO

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
TIMEOUT = 120
LOGFILE = "taps.txt"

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
font_small = pygame.font.Font(None, 30)

quit_surface = font_big.render('Quit', True, WHITE)
quit_rect = quit_surface.get_rect(center=(160, 210))
hit_area = quit_rect.inflate(40, 20)


def draw(message):
    """Redraw the whole screen: coordinates message + quit button."""
    lcd.fill(BLACK)
    if message:
        text = font_small.render(message, True, WHITE)
        lcd.blit(text, text.get_rect(center=(160, 100)))
    lcd.blit(quit_surface, quit_rect)
    pygame.display.flip()


draw("")
log = open(LOGFILE, "w")
log.write("tap  raw_x raw_y  screen_x screen_y\n")

start = time.time()
taps = 0
code_run = True

while code_run:
    pitft.update()
    for event in pygame.event.get():
        if event.type == MOUSEBUTTONUP:
            raw_x, raw_y = pygame.mouse.get_pos()
            x, y = 320 - raw_x, 240 - raw_y
            taps += 1

            print("Touch at %d, %d   (raw %d, %d)" % (x, y, raw_x, raw_y))
            log.write("%3d  %5d %5d  %8d %8d\n" % (taps, raw_x, raw_y, x, y))
            log.flush()
            draw("Touch at %d, %d" % (x, y))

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

log.close()
pygame.quit()
GPIO.cleanup()
del(pitft)