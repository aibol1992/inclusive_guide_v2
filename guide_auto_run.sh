#!/bin/bash
export DISPLAY=:0
export XDG_RUNTIME_DIR=/run/user/1000
cd /home/pi/Desktop/inclusive_guide_v2
source myenv/bin/activate
xvfb-run -a python main.py
