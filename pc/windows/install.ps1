# Z906 controller installer for Windows (run through install.cmd, as administrator).
# Installs Python if needed, the Python packages, flashes the ESP32 to firmware
# 1.5.2 if it is older, and starts the controller now and at every logon.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dest = Join-Path $env:ProgramData 'Z906'
$taskName = 'Z906 controller'
$fwVersion = '1.5.2'
$fwFile = 'z906_esp32_v1.5.2_ota.bin'
# Works both from the release folder (files next to this script) and from a
# clone of the repository (pc\z906d.py, firmware\bin\...).
function Find-File($names) { foreach ($n in $names) { $p = Join-Path $here $n; if (Test-Path $p) { return (Resolve-Path $p).Path } }; throw "Missing file: $($names[0])" }

function Step($text) { Write-Host ''; Write-Host "== $text" -ForegroundColor Cyan }

function Find-Python {
    $cands = @()
    try {
        $p = & py -3 -c "import sys; print(sys.executable)" 2>$null
        if ($p) { $cands += $p.Trim() }
    } catch {}
    foreach ($c in (Get-Command python.exe -All -ErrorAction SilentlyContinue)) {
        if ($c.Source -notmatch 'WindowsApps') { $cands += $c.Source }  # skip the Store alias
    }
    $cands += Get-ChildItem -Path "$env:ProgramFiles\Python3*\python.exe", "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    foreach ($c in $cands) { if ($c -and (Test-Path $c)) { return $c } }
    return $null
}

function Run($exe, [string[]]$argList, $what) {
    & $exe @argList
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

try {
    # ---------------------------------------------------------------- Python
    Step 'Python'
    $py = Find-Python
    if (-not $py) {
        Write-Host 'Python not found: installing Python 3.12 with winget...'
        winget install -e --id Python.Python.3.12 --scope machine --silent --accept-package-agreements --accept-source-agreements
        $py = Find-Python
    }
    if (-not $py) { throw 'Python could not be installed automatically. Install Python 3 from python.org, then run this again.' }
    $pyw = Join-Path (Split-Path $py) 'pythonw.exe'
    Write-Host "Using $py"

    Step 'Python packages (pyserial, zeroconf, esptool, pycaw)'
    Run $py @('-m', 'pip', 'install', '--upgrade', '--quiet', '--disable-pip-version-check', 'pyserial', 'zeroconf', 'esptool>=5', 'pycaw', 'comtypes') 'pip install'

    # ---------------------------------------------------------------- stop an older copy (frees the COM port)
    Step 'Stopping any running copy'
    if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    }
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" |
        Where-Object { $_.CommandLine -match 'z906d\.py' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1

    # ---------------------------------------------------------------- files
    Step "Copying files to $dest"
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    Copy-Item -Force -Path (Find-File @('z906d.py', '..\z906d.py')), (Find-File @('helper.py')) -Destination $dest
    Copy-Item -Force -Path (Find-File @("firmware\$fwFile", "..\..\firmware\bin\$fwFile")) -Destination $dest

    # ---------------------------------------------------------------- ESP32 firmware
    Step 'ESP32'
    $port = (& $py (Join-Path $dest 'helper.py') port | Out-String).Trim()
    if (-not $port) {
        Write-Warning 'The ESP32 was not found on USB. Plug it in (data cable) and run this installer again to update its firmware.'
    } else {
        $ver = (& $py (Join-Path $dest 'helper.py') version $port | Out-String).Trim()
        if (-not $ver) { $ver = '0' }
        Write-Host "ESP32 on $port, firmware $ver"
        $needFlash = $true
        try { $needFlash = ([version]$ver) -lt ([version]$fwVersion) } catch { $needFlash = $true }
        if ($needFlash) {
            Write-Host "Flashing firmware $fwVersion (about 1.5 minutes; the speakers may go quiet for a moment)..."
            Run $py @('-m', 'esptool', '--chip', 'esp32', '--port', $port, '--baud', '115200', 'write-flash', '0x10000', (Join-Path $dest $fwFile)) 'Flashing'
            Start-Sleep -Seconds 5
            $ver = (& $py (Join-Path $dest 'helper.py') version $port | Out-String).Trim()
            Write-Host "ESP32 now reports firmware $ver"
        } else {
            Write-Host 'Firmware is up to date.'
        }
    }

    # ---------------------------------------------------------------- settings
    Step 'Settings'
    Write-Host 'Switch the speakers on automatically when this PC plays audio?'
    Write-Host '  Enter the Z906 input this PC is connected to:'
    Write-Host '  1 = 5.1 3.5mm, 2 = RCA, 3 = Optical 1, 4 = Optical 2, 5 = Coax, 6 = AUX'
    $inp = Read-Host '  Input number (or just Enter for no auto-on)'
    # Keep the port of an earlier install; otherwise the first free one (80 is what the app expects).
    $candidates = @(80, 8080, 8081, 8082, 8090)
    $prevTask = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($prevTask -and $prevTask.Actions[0].Arguments -match '--http-port (\d+)') { $candidates = @([int]$Matches[1]) + $candidates }
    $httpPort = $null
    foreach ($c in $candidates) {
        if (-not (Get-NetTCPConnection -LocalPort $c -State Listen -ErrorAction SilentlyContinue)) { $httpPort = $c; break }
    }
    if (-not $httpPort) { throw 'Ports 80, 8080, 8081, 8082 and 8090 are all in use.' }
    if ($httpPort -ne 80) { Write-Warning "Port 80 is used by another program on this PC: using port $httpPort (enter <ip>:$httpPort in the app)." }
    $log = Join-Path $dest 'z906d.log'
    $taskArgs = "`"$(Join-Path $dest 'z906d.py')`" --http-port $httpPort --log-file `"$log`""
    if ($inp -match '^[1-6]$') { $taskArgs += " --auto-on-input $inp" }

    # ---------------------------------------------------------------- firewall
    Step 'Firewall (lets the phone reach this PC)'
    Get-NetFirewallRule -DisplayName $taskName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName $taskName -Direction Inbound -Action Allow -Program $pyw -Profile Any | Out-Null
    Write-Host 'Allowed incoming connections for the controller.'

    # ---------------------------------------------------------------- start with Windows
    Step 'Start at every logon'
    $user = "$env:USERDOMAIN\$env:USERNAME"
    $action = New-ScheduledTaskAction -Execute $pyw -Argument $taskArgs -WorkingDirectory $dest
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $taskName
    Write-Host "Scheduled task '$taskName' created for $user and started."

    # ---------------------------------------------------------------- check
    Step 'Checking'
    $info = $null
    for ($i = 0; $i -lt 15 -and -not $info; $i++) {
        Start-Sleep -Seconds 2
        try { $info = Invoke-RestMethod -Uri "http://localhost:$httpPort/api/info" -TimeoutSec 3 } catch {}
    }
    if ($info -and $info.connected) {
        $addr = if ($httpPort -eq 80) { $info.ip } else { "$($info.ip):$httpPort" }
        Write-Host ''
        Write-Host 'All set!' -ForegroundColor Green
        Write-Host "  ESP32 $($info.id), firmware $($info.version), mode $($info.mode)"
        Write-Host "  Control page: http://$addr/"
        Write-Host "  In the Android app: 'It's already on my Wi-Fi', or enter $addr"
    } elseif ($info) {
        Write-Warning 'The controller is running but cannot talk to the ESP32 yet. Is it plugged in by USB? Log:'
        if (Test-Path $log) { Get-Content $log -Tail 15 }
    } else {
        Write-Warning 'The controller did not answer. Log:'
        if (Test-Path $log) { Get-Content $log -Tail 20 }
    }
} catch {
    Write-Host ''
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
