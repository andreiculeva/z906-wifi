@echo off
rem Updates the Ubuntu mini PC from GitHub over SSH: clones the repo the first
rem time, updates the controller service and flashes the ESP32 (USB) if the
rem repo has newer firmware. Usage: update-minipc.cmd [ssh-host]  (or set Z906_SSH_HOST)
set "HOST=%~1"
if "%HOST%"=="" set "HOST=%Z906_SSH_HOST%"
if "%HOST%"=="" set /p "HOST=SSH host of the mini PC (e.g. user@192.168.1.59): "
echo Connecting to %HOST% ... (it asks for the mini PC's password, for SSH and for sudo)
ssh -t %HOST% "if [ ! -d ~/z906-wifi/.git ]; then command -v git >/dev/null || sudo apt-get install -y git; git clone https://github.com/andreiculeva/z906-wifi ~/z906-wifi || exit 1; fi; bash ~/z906-wifi/pc/linux-update.sh"
echo.
pause
