@echo off
rem Removes the Z906 controller (the ESP32 keeps its firmware).
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Stop-ScheduledTask -TaskName 'Z906 controller' -ErrorAction SilentlyContinue;" ^
  "Unregister-ScheduledTask -TaskName 'Z906 controller' -Confirm:$false -ErrorAction SilentlyContinue;" ^
  "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'z906d\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force };" ^
  "Get-NetFirewallRule -DisplayName 'Z906 controller' -ErrorAction SilentlyContinue | Remove-NetFirewallRule;" ^
  "Remove-Item -Recurse -Force (Join-Path $env:ProgramData 'Z906') -ErrorAction SilentlyContinue;" ^
  "Write-Host 'Z906 controller removed.'"
pause
