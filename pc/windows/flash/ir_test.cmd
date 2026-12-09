@echo off
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -m pip install --quiet --disable-pip-version-check pyserial esptool >nul 2>&1
"%PY%" ir_test.py
pause
