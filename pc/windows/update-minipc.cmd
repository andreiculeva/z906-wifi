@echo off
rem Updates the Ubuntu mini PC from GitHub over SSH: clones the repo the first
rem time, updates the controller service and flashes the Atom (USB) if the
rem repo has newer firmware. Usage: update-minipc.cmd [ssh-host]  (default: culev)
set "HOST=%~1"
if "%HOST%"=="" set "HOST=culev"
echo Connecting to %HOST% ... (it asks for the mini PC's password, for SSH and for sudo)
ssh -t %HOST% "if [ ! -d ~/z906-wifi/.git ]; then command -v gh >/dev/null || sudo apt-get install -y git gh; gh repo clone andreiculeva/z906-wifi ~/z906-wifi || exit 1; fi; bash ~/z906-wifi/pc/linux-update.sh"
echo.
pause
