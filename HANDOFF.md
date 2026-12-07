# Z906 Wi‑Fi control: handoff for the mini PC session

Read this first. It replaces the earlier conversation. The user (Andrei, Italy, Europe/Rome, Italian Windows UI) is continuing **on the mini PC**, which is the machine that runs 24/7. Your job there is to install and verify the controller on that machine yourself.

## Goal

The user wants to control a **Logitech Z906** (5.1) from an Android phone over Wi‑Fi, and keep the original console working. The final architecture is:

```
phone app / browser ──HTTP (LAN)──► mini PC: z906d.py (Python service, port 80)
                                        │ USB serial (FTDI, 115200, JSON lines)
                                        ▼
                                   M5Stack Atom Lite (firmware 1.3.0, "USB mode", Wi‑Fi off)
                                        │ 3.3 V UART 57600 8O1 ×2 + EN lines
                                        ▼
                         DE‑15 adapter: amp ◄──► Atom ◄──► original console
```

The Atom is only a USB↔UART bridge with relay logic. The mini PC is the controller, because the Atom's Wi‑Fi was too weak (it kept losing the network).

## Current state (2026‑12‑07, 20:06)

| Item | State |
|---|---|
| Repo | `github.com/andreiculeva/z906-wifi` (private), branch `main`. The Claude GitHub app has access. |
| Atom firmware | **1.3.0, already flashed, already in USB mode**, device id `461694`. No flashing needed (the installer only flashes when the version is older). |
| Android app | 1.2.1 (versionCode 5), CI release "latest" → `z906-remote.apk`. No API key anywhere. |
| Desktop PC (wrong machine) | The controller was installed there by mistake, then **fully uninstalled** (task, firewall rule, `C:\ProgramData\Z906` removed). Leftovers on the desktop: `Downloads\z906-minipc` and some pip packages. They're harmless. |
| Mini PC | **Nothing installed yet.** The user moves the Atom's USB cable here. |
| Open hardware question | On the desktop the service ran fine, but `/api/state` showed `"amp": false` even after `power on` (the EN line was driven and the amp didn't answer). With firmware 1.2.0 the LED had been solid green with everything working, so this is probably the DE‑15 wiring being unplugged or the Z906 rear switch being off. **Verify after install.** |

## What to do on the mini PC

1. **Check the machine.** Call `get_device_info` and confirm it's Windows and *not* the desktop called "desktop" (user `culev`). If it's Linux, use `pc/z906d.service` instead (see the README).
2. **Check the Atom is plugged in.** It's an FTDI device (VID 0403, PID 6001) and appears as a COM port. Its DE‑15 wiring must also be connected to the Z906.
3. **Get the files.** Either clone the repo (`gh repo clone andreiculeva/z906-wifi` in the cloud container), or use the installer zip from the old chat. Put them in a folder the user grants, e.g. `~/Downloads/z906-wifi`. `pc\windows\install.cmd` works directly from a repo clone: it finds `..\z906d.py` and `..\..\firmware\bin\z906_atom_v1.3.0_ota.bin`. Writing files: request folder access (`device_request_folder_access`), then `device_commit_files` from `/mnt/user-data/outputs/...`.
4. **Run the installer.** Double‑click `install.cmd` in File Explorer via computer use. File Explorer is granted at **click tier**, so double‑click works but typing doesn't.
   - **UAC prompt:** the user must click Yes. You can't, so tell them beforehand with SendUserMessage.
   - **Console window:** owned by `cmd.exe`, so request access to "Terminale" and "cmd.exe" (click tier) to *read* it. You can't type into it. The user must answer the prompt *"Input number (or just Enter for no auto-on)"* (1 = 5.1 3.5 mm, 2 = RCA, 3 = Optical 1, 4 = Optical 2, 5 = Coax, 6 = AUX). Ask the user which input the mini PC's audio goes to.
   - The installer does the following:
     - finds or installs Python and pip‑installs pyserial, zeroconf, esptool≥5, pycaw, comtypes;
     - copies the files to `C:\ProgramData\Z906`;
     - checks the Atom's version and flashes only if it's below 1.3.0;
     - uses port 80, or 8080 if 80 is busy;
     - adds a firewall rule;
     - creates the scheduled task **"Z906 controller"** (at logon of the current user, highest privileges, restarts every minute on failure, no time limit);
     - checks `http://localhost/api/info`.
   - The log is at `C:\ProgramData\Z906\z906d.log`.
5. **Verify** with the built‑in browser (`mcp__remote-devices__Claude_Browser__*`), which runs on that PC so `localhost` works:
   - `http://localhost/api/info` should show `"mode":"usb"`, `"version":"1.3.0"` and `"controller":"mini-pc"`, plus `ip`.
   - `POST /api/power?on=on`, wait ~6 s, then `GET /api/state` should show **`"amp": true`** and `"valid": true`.
   - If `amp` stays false, it's a hardware problem: check the DE‑15 plugs, the rear switch, and amp TX/RX not swapped. Ask what the Atom LED does (red blink = amp not answering). Power it back off afterwards if the user isn't there.
6. **24/7 caveat.** The task starts at **user logon**, because audio auto‑on via pycaw needs the user session. For a headless 24/7 box, tell the user to enable automatic Windows sign‑in (netplwiz / registry `AutoAdminLogon`), or change the task to "at startup" as SYSTEM and accept that auto‑on may not see audio. Ask which they prefer. Also suggest a **DHCP reservation** for the mini PC on the router (TIM router, LAN 192.168.1.x), because the phone remembers its IP.
7. **Phone.** In the app, tap *"It's already on my Wi‑Fi"* (it uses mDNS `_z906._tcp` plus a /24 subnet scan), or type the mini PC's IP. This works from the user's 5 GHz network, since only the Atom was limited to 2.4 GHz.
8. If anything changes in the repo, commit with the attribution lines the session reminder gives, and push.

## Tooling lessons (from the desktop session)

- `device_bash` is a **Linux VM**, not Windows. It can't see COM ports or run PowerShell on the host, so do Windows work through Explorer and computer use as above.
- Windows Explorer, Terminal, PowerShell and cmd are **click‑tier only**: no typing, no keys, no right‑click. Never try to work around this.
- `computer_open_application("File Explorer")` brings Explorer forward. Discord or another un‑granted app in front blocks clicks, so reopen Explorer first. The PC has 3 monitors (H27E6 primary, F24G3xTF, LF24T450F), so use `computer_switch_display` to find windows.
- Release the computer‑use lock at the end of a turn (`computer_release_lock`).
- In this cloud container, `pwsh` 7.4.6 is in `/home/claude/tools/pwsh` *(may not exist in a new session; install PowerShell from GitHub releases if needed)*. Use it to parse‑check `.ps1` files. Keep `.ps1` files ASCII‑only.

## Reference

**Atom pins (final):**
- amp RX G33, amp TX G23;
- console RX G22, console TX G19;
- console EN sense G21 (INPUT_PULLUP), amp EN drive G25 (open‑drain);
- Grove G26 / G32 reserved for Bluetooth‑receiver power switches (not implemented).

**DE‑15:**
- 12 = amp TX, 13 = amp RX;
- 15 = console present / power (low = on), 8 = amp presence;
- 11 = 3.3 V, 6 = GND; shells to GND;
- 7 recommended, 10 and 14 unused.

Wiring PDFs are in `docs/`.

**Z906 protocol** (from nomis/logitech-z906):
- 57600 8O1;
- single‑byte commands, echoed by the amp;
- `AA type len data cks` frames;
- status `34` → `AA 0A 14`;
- power on `11 11 <effect> 39 30`, power off `30 37 36`.

**Atom USB command set** (one JSON line reply each, 115200 baud):
`state | info | on | off | toggle | vol N|+N|-N | level sub|center|rear N|+N|-N | mute on|off | input 1-6 | effect 3d|21|41|none | temp | autooff MIN | name NAME | raw HEX | mode usb|wifi | reboot | setup`.
Open the port with DTR and RTS low, or it resets.

**Atom button:**
- short press = power toggle;
- hold 5 s in USB mode = back to Wi‑Fi mode;
- hold 15 s = factory reset.

**HTTP API** (z906d.py, same as the old firmware):
- `/`, `/api/info`, `/api/state`;
- `/api/power?on=on|off|toggle`;
- `/api/volume?value=|delta=`, `/api/level?ch=&value=|delta=`;
- `/api/mute?on=`, `/api/input?value=1-6`, `/api/effect?value=`;
- `/api/temp`, `/api/raw?hex=`, `/api/config`.

**z906d.py arguments:**
`--serial COMx`, `--http-port`, `--auto-on-input 0-6`, `--card`, `--threshold`, `--keep-wifi`, `--no-mdns`, `--log-file`, `-v`.

## Still open after the install

- Bluetooth receivers powered via MOSFETs on Grove G26/G32 and switched by the selected input. The schematic is done (`docs/Z906_Bluetooth_power_switch_schematic.pdf`), but there's no firmware or controller logic yet. Ask the user how many receivers they have and which Z906 inputs they're on. With the mini PC as controller, this could live in z906d.py by sending GPIO commands to the Atom, which would need a small firmware addition.
