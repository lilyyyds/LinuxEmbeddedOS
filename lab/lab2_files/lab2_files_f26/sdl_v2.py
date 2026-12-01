import pygame,pigame
from pygame.locals import *
import os
from time import sleep
import RPi.GPIO as GPIO

# v12 version that replicates earlier sdl code (Spring 2025) and adds 17 bail out button
#  v13 chopped down v12 to try and isolate errors
#          YIKES!  if event.type is MOUSEBUTTONDOWN failed on Trixie
#                        changed 'is' to '==' and it works!

#Colours
WHITE = (255,255,255)
#os.putenv('SDL_VIDEODRV','fbcon')
#os.putenv('SDL_FBDEV', '/dev/fb1')
os.putenv('SDL_MOUSEDRV','dummy')   # These seem to 'stub out' the SDL mouse variables so, should be OK
os.putenv('SDL_MOUSEDEV','/dev/null')
os.putenv('DISPLAY', '')

GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.IN, pull_up_down=GPIO.PUD_UP)
    
pygame.init()
pitft = pigame.PiTft()
lcd = pygame.display.set_mode((320, 240))
lcd.fill((0,0,0))
pygame.display.update()
     
font_big = pygame.font.Font(None, 50)
      
touch_buttons = {'Shutdown':(80,60), 'Quit':(240,60), '17 off':(80,180), '4 off':(240,180)}
       
for k,v in touch_buttons.items():
    text_surface = font_big.render('%s'%k, True, WHITE)
    rect = text_surface.get_rect(center=v)
    lcd.blit(text_surface, rect)
                        
pygame.display.flip()

code_run=True

# code up to this point works for V12, v13 (images display on screen)

while code_run:
    pitft.update() #each time through loop, query the system for evdev to pygame events
    # Scan touchscreen events
    for event in pygame.event.get():
#        print("got an event")
#        print (event.type)
#        print ("code checkd for")
#        print (MOUSEBUTTONDOWN)
##        if(event.type is MOUSEBUTTONDOWN):
        if(event.type == MOUSEBUTTONDOWN):
            x,y = pygame.mouse.get_pos()
            print(x,y)
###        elif(event.type is MOUSEBUTTONUP):
        elif(event.type == MOUSEBUTTONUP):
            x,y = pygame.mouse.get_pos()
            print(x,y)
            #Find which quarter of the screen we’re in
            if y < 120:         # FLIPPED coordinates
                if x > 160:
                    print("17off")
                else:
                    print("4off")
            else:
                if x > 160:
                    print ("Exit Hit") 
#                    pygame.quit() ; import sys
#                    os.system("sudo poweroff") ; sys.exit(0)
                else:
                    pygame.quit()  # exit pygame
                    code_run = False
    sleep(0.1)

    if (not GPIO.input(17) ): # bail out
        print ("button17, bailout")
        code_run=False

del(pitft)  # delete the pitft object

