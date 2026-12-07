@echo off
rem Updates the installed Z906 controller to the z906d.py next to this file
rem (or in the folder above it), keeping its settings (port, auto-on input).
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
set "SRC=%~dp0z906d.py"
if not exist "%SRC%" set "SRC=%~dp0..\z906d.py"
if not exist "%SRC%" (
  echo z906d.py not found next to update.cmd
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$dest = Join-Path $env:ProgramData 'Z906';" ^
  "if (-not (Test-Path (Join-Path $dest 'z906d.py'))) { Write-Host 'The controller is not installed here: run install.cmd instead.'; exit 1 };" ^
  "$task = Get-ScheduledTask -TaskName 'Z906 controller';" ^
  "Stop-ScheduledTask -TaskName 'Z906 controller' -ErrorAction SilentlyContinue;" ^
  "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'z906d\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue };" ^
  "Start-Sleep -Seconds 1;" ^
  "Copy-Item -Force -Path $env:SRC -Destination $dest;" ^
  "Start-ScheduledTask -TaskName 'Z906 controller';" ^
  "$port = 80; if ($task.Actions[0].Arguments -match '--http-port (\d+)') { $port = [int]$Matches[1] };" ^
  "Write-Host ('Restarted. Checking http://localhost:' + $port + '/api/diag ...');" ^
  "Start-Sleep -Seconds 6;" ^
  "try { $d = Invoke-RestMethod -Uri ('http://localhost:' + $port + '/api/diag') -TimeoutSec 5; Write-Host ('Controller ' + $d.version + ' running. Auto-on: ' + $d.autoOn.status) -ForegroundColor Green } catch { Write-Host ('Not answering yet; see ' + (Join-Path $dest 'z906d.log')) -ForegroundColor Yellow }"
pause
