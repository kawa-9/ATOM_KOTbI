@echo off
set /p target=Mac SSH address (user@hostname): 
ssh -o ExitOnForwardFailure=yes -N -L 127.0.0.1:8787:127.0.0.1:8787 "%target%"
pause
