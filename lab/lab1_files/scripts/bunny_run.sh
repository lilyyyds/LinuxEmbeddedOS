#!/bin/bash
#
#  script to run bunny on piTFT
#
sudo SDL_VIDEODRIVER=fbcon SDL_FBDEV=/dev/fb1 mplayer -vo fbdev2:/dev/fb1 -framedrop /home/pi/bigbuckbunny320p.mp4 
