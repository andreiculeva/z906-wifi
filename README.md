# Z906 Wi-Fi bridge

**📱 [Download the Android app (z906-remote.apk)](https://github.com/andreiculeva/z906-wifi/releases/download/latest/z906-remote.apk)** · always the newest build · **⚙️ [ESP32 firmware](firmware/bin)**

Wi-Fi control for the Logitech Z906 that keeps the original console. An ESP32 board sits between the console cable and the subwoofer, relays their conversation, and adds:

- power on/off, volume, mute, input, effect, and sub/center/rear levels over Wi-Fi
- an Android app with a setup wizard, a Quick Settings tile, and automatic reconnection
- a web page at `http://z906.local` and an HTTP API
- automatic switch-off after N minutes of silence for sessions started over Wi-Fi
- a mini PC script that switches the speakers on when audio starts playing

```
firmware/z906_esp32/   ESP32 firmware (Arduino sketch)
firmware/bin/         ready-to-flash binaries
firmware/test/        relay + Wi-Fi logic tests (simulated amp, console, radio, router)
android/              Android app (Android Studio project, no libraries)
pc/                   mini PC auto-on script + systemd unit
```

## Two ways to run it

- **Auto link mode (default from firmware 1.4.0):** the ESP32 uses **USB** while a controller (the mini PC running `pc/z906d.py`) is talking to it, with Wi-Fi switched off to save power, and switches **Wi-Fi** on by itself when nothing talks over USB for 15 s (cable unplugged, PC off, controller stopped), or 8 s after boot. When the controller comes back, Wi-Fi goes off again. No restarts: a restart would briefly cut the amp's power line. The Android app finds whichever one is answering (it scans ports 80, 8081 and 8080). Force a mode with the USB command `mode usb` (USB only) or `mode wifi` (Wi-Fi always on); `mode auto` goes back. Holding the button 5 s opens the Wi-Fi setup network for 10 min in any mode.
  If the ESP32 is powered from a separate 5 V supply **and** plugged into the PC by USB, use a USB cable with the red (+5 V) wire cut, so the two supplies don't feed each other.
- **Wi-Fi mode:** the ESP32 joins your Wi-Fi itself and serves everything on its own. No PC needed.

### USB mode setup

1. Flash firmware 1.5.0 or newer (see below) and plug the ESP32 into the mini PC. Keep it on USB permanently; the PC powers it.
2. On the mini PC: `pip install pyserial zeroconf`, then run `python3 pc/z906d.py --auto-on-input 3` (3 = Optical 1; leave the option out to disable auto-on). On first start it sets the ESP32 to auto link mode (firmware 1.4.0+; older firmware is switched to USB-only mode).
   - **Linux:** `pc/z906d.service` runs it at boot (instructions inside).
   - **Windows:** double-click `pc\windows\install.cmd` in a clone of this repository (or in the extracted installer zip). It installs Python if needed, flashes the ESP32, asks for the auto-on input, adds a firewall rule and starts the controller at every logon. Log: `C:\ProgramData\Z906\z906d.log`. To update an existing install, run `pc\windows\update.cmd` (keeps the port and auto-on settings). `/api/diag` shows the last log lines and the auto-on status.
3. In the app: **It's already on my Wi-Fi**. It finds the mini PC (or enter the mini PC's IP address).

To go back to Wi-Fi mode, hold the ESP32's button for 5 seconds.

Over USB the ESP32 accepts one command per line and answers each with one JSON line: `state`, `info`, `on`, `off`, `toggle`, `vol 20` / `vol +2`, `level sub 20` / `level rear -1`, `mute on`, `input 3`, `effect 3d|21|41|none`, `temp`, `autooff 30`, `name living-room`, `raw 08`, `mode usb|wifi`, `reboot` (115200 baud).

## Wiring

Detailed printable wiring sheets: [`docs/Z906_DE15_adapter_wiring.pdf`](docs/Z906_DE15_adapter_wiring.pdf) (console ↔ DE-15 breakouts ↔ ESP32) and [`docs/Z906_Bluetooth_power_switch_schematic.pdf`](docs/Z906_Bluetooth_power_switch_schematic.pdf) (Bluetooth receiver power switch).

You need one **male** DE-15 for the subwoofer and one **female** DE-15 for the console cable.

**1. Straight through, male ↔ female:** pins 1–11, plus the two connector shells (shield). Pin 14 is unused, so leave it unconnected. Pin 10 is unused on the amplifier side and may be left out; pin 7 isn't required but keeps the console's timing as stock.

**2. Through the ESP32:**

| Signal | DE-15 pin | ESP32 |
|---|---|---|
| Amp TX → ESP32 | **male** pin 12 | G33 |
| ESP32 → Amp RX | **male** pin 13 | G23 |
| ESP32 → amp "console present / power" | **male** pin 15 | G25 |
| Console TX → ESP32 | **female** pin 13 | G22 |
| ESP32 → Console RX | **female** pin 12 | G19 |
| Console "power on" → ESP32 | **female** pin 15 | G21 |
| Ground | pin 6 (either side) | GND |

**3. Power:** a 5 V USB-C phone charger into the ESP32. **Do not connect pin 11 to the ESP32.**

All six signals use the ESP32's 2.54 mm header (firmware 1.1.2 or newer; current release 1.2.0). The Grove port (G26, G32, 5V, GND) is reserved for the Bluetooth receiver power switch.

Notes:
- Pin 15 is the console's "I'm on, power the speakers" signal. The ESP32 reads it from the console and drives it to the amp, which is how it can switch the speakers on or off by itself. Don't tie it to GND: that keeps the amplifier powered all the time, so it heats up.
- Keep the ESP32 powered. While it's off, the console can't reach the amp. To go back to stock, plug the console straight into the subwoofer.
- Many VGA cables leave out pin 9. The console doesn't need it.

## 1. Flash the ESP32

**Easiest, in the browser:** open https://espressif.github.io/esptool-js/ in Chrome or Edge, connect the ESP32 by USB, click Connect, and flash `firmware/bin/z906_esp32_v1.5.3_full.bin` at address `0x0`.

**Or with Arduino IDE:** install the "esp32 by Espressif" boards (3.x), select the **ESP32 Dev Module** board with **Tools → Flash Mode → DIO**, **Flash Frequency → 80MHz** and **Partition Scheme → Minimal SPIFFS (1.9MB APP with OTA)**, open `firmware/z906_esp32/z906_esp32.ino`, and upload.

**Later updates over Wi-Fi (firmware 1.2.0 or newer):** open `http://<bridge-ip>/update` in any browser on your network and upload `firmware/bin/z906_esp32_vX.Y.Z_ota.bin`. The speakers keep working; the bridge restarts when done. Arduino IDE's network port also works (password `z906`).

Upgrading from 1.1.x: flash over USB once, since 1.2.0 changes the flash layout to make Wi-Fi updates possible. The `_full` image erases the saved Wi-Fi (set it up again in the app); flashing the four parts listed in `firmware/bin/README.md` at their addresses keeps it.

## 2. Install the app and set up

Build the app: open the `android` folder in Android Studio and press Run with your phone connected (Android 10 or newer). Alternatively, push this folder to a GitHub repository: the included workflow builds the APK, and you download it from the run's "Artifacts".

Then open the app and tap **Start**:

1. Power the ESP32. Its light blinks **purple**, meaning it's ready to set up.
2. The app asks Android to join the bridge's own network (**Z906-Setup-XXXX**). Tap **Connect** when Android asks.
3. Pick your home Wi-Fi from the list. The list comes from the bridge, so it only shows networks the bridge can actually use (2.4 GHz).
4. Enter the password. The bridge tries it and the app shows the result: if the password is wrong or the network can't be found, you get a clear message and can try again.
5. Your phone returns to your Wi-Fi, finds the bridge there, and you're done.

There's no password or API key: anything on your home network can control the speakers, like most smart speakers.

**No app?** Join the `Z906-Setup-XXXX` network from any phone or laptop (password `z906setup`). A setup page opens with the same network list.

## How Wi-Fi behaves

| Situation | What the bridge does |
|---|---|
| First start | Opens its setup network (light blinks purple) |
| Power cut, router slow to start | Keeps retrying your Wi-Fi. If it's still missing after 2 minutes, it also opens the setup network, but keeps retrying, and rejoins as soon as the router is back. |
| Wi-Fi drops for a while | Reconnects by itself. The speakers and console keep working throughout, since the relay doesn't depend on Wi-Fi. |
| New router or new Wi-Fi password | After 2 minutes without Wi-Fi the setup network opens: run the setup again in the app (Settings → Change Wi-Fi network, or Start on a fresh install). |
| Moving it to another network on purpose | App: Settings → **Change Wi-Fi network**. The bridge stays on the current network until the new one works; if the new one fails, it goes back to the old one. |
| IP address changes (router reboot, DHCP) | The app finds the bridge again automatically by its ID. |
| Phone reinstalled | App → "It's already on my Wi-Fi". It finds the bridge by itself. |
| Phone on the 5 GHz network, bridge on 2.4 GHz | Works, as long as both bands are the same home network (same 192.168.x.y range). Many routers don't pass the bridge's name announcement (mDNS) between bands, so the app also scans the network's addresses directly. |

**Button on the ESP32:** short press = speakers on/off · hold 5 s = open the setup network for 10 minutes, keeping the current Wi-Fi · hold 15 s = factory reset (forgets everything).

**Light:** blinking purple = setup network open · green = speakers on · dim blue = standby · orange = no Wi-Fi · blinking red = amplifier not answering.

## Control from outside your home

The app needs to reach the bridge. Install Tailscale on the phone and the mini PC, and make the mini PC a subnet router for your home network. The app then works with the bridge's normal IP address from anywhere.

## Mini PC: switch on when audio plays

```bash
python3 pc/z906_autoon.py --host 192.168.1.90 --input 3      # bridge's IP; 3 = Optical 1
```

- **Linux:** needs nothing extra. Use `--card N` (from `aplay -l`) to watch only the output that feeds the Z906. `pc/z906-autoon.service` runs it at login (edit the address and input in it first).
- **Windows:** `pip install pycaw comtypes` first.

The script switches the speakers on when playback **starts**. The bridge switches them off after the auto-off time (default 30 min of silence, set in the app).

## How power behaves

| You do | What happens |
|---|---|
| Console power button / IR remote | Works exactly as before |
| Wi-Fi **on** while the console is in standby | Speakers switch on and the ESP32 acts as the console. The console's LEDs stay dark: Logitech's console can only be woken by its own button or remote. |
| Wi-Fi **off** after a Wi-Fi "on" | Speakers save their settings and switch off |
| Wi-Fi **off** while the console is on | Speakers cut immediately. The console goes to standby by itself within about 60 s. This uses the console's auto-standby, which is on by default; if you turned it off, the console stays lit until you press its button. |
| Console button pressed while the above is pending | Cancels the off, and the speakers come back |
| Console switched off | Ends any Wi-Fi session too |

## HTTP API

Every speaker call returns the full state as JSON. No authentication.

| Call | Notes |
|---|---|
| `GET /api/state` | |
| `/api/power?on=1` / `0` / `toggle` | |
| `/api/volume?value=20` or `?delta=-1` | 0–43 |
| `/api/level?ch=sub\|center\|rear&value=20` | 0–43 |
| `/api/mute?on=1` | |
| `/api/input?value=3` | 1 = 5.1 3.5 mm, 2 = RCA, 3 = Optical 1, 4 = Optical 2, 5 = Coax, 6 = AUX |
| `/api/effect?value=3d\|21\|41\|none` | |
| `/api/temp` | asks for amp temperatures and input level (shown on the next poll) |
| `POST /api/config` `autoOff=30&name=…` | autoOff 0 = never |
| `GET /api/info` | ID, name, firmware, Wi-Fi, IP |
| `GET /api/wifi/scan[?refresh=1]` | networks the bridge sees; `scanning:true` means ask again in a second |
| `POST /api/provision` `ssid=…&pass=…` | try a new network |
| `GET /api/provision/status` | `connecting` / `success` (+ `ip`) / `failed` (+ `reason`) |
| `POST /api/wifi/setup` | open the setup network for 10 min |
| `POST /api/factory-reset` | |
| `GET/POST /update` | firmware update page / upload |

The full USB command set is listed under USB mode above.

## Status and credits

Tested without hardware: the relay against a simulated amplifier and console (13 tests, including a 10-minute randomized stress run), and the Wi-Fi logic against a simulated radio and router (9 scenarios: power cut, router replaced, wrong password, 5 GHz-only network, changing networks…). It has **not been tested on real Z906 hardware yet**, so try it on the bench first. Use `GET /api/state` (`"amp": true`) to confirm the ESP32 is talking to the subwoofer.

Protocol and pinout come from Simon Arlott's [logitech-z906](https://github.com/nomis/logitech-z906) documentation. Thanks also to [zarpli/Logitech-Z906](https://github.com/zarpli/Logitech-Z906) and [Jupsi/logi_z906_wifi](https://github.com/Jupsi/logi_z906_wifi).

### Updating the Ubuntu mini PC from Windows

`pc/windows/update-minipc.cmd` (double-click and enter the SSH host, or pass it as argument or in `Z906_SSH_HOST`) connects to the mini PC over SSH, clones the repository there the first time, pulls the latest version, updates the controller service and flashes the ESP32 over USB when the repository has newer firmware (`pc/linux-update.sh`). It asks for the mini PC's password for SSH and for `sudo`.

### ESP32 LED (firmware 1.4.2)

| LED | Meaning |
|---|---|
| faint steady green | everything off (standby), all fine. Turn it off under **Settings → ESP32 light** on the web page or in the app |
| green | speakers on |
| orange | Wi-Fi lost (only while Wi-Fi is in use) |
| purple blink | no home Wi-Fi: setup network open (it keeps retrying and closes it once reconnected) |
| red blink | the amp is powered but doesn't answer (wiring, or the amp is unplugged) |

The ESP32 no longer polls the amp while it's in standby: in standby the amp doesn't answer, which older firmware showed as a red blink.

### Bluetooth receiver relay (firmware 1.5.0)

A relay module on the ESP32's **G26** (Grove, yellow wire; jumper on H) switches the Bluetooth receiver's 5 V. In the control page (ESP32 or mini PC) or the app's Settings, choose the input the receiver is connected to: the relay switches on 1 s after the speakers are on with that input selected, and off 3 s after that stops (so stepping through the inputs doesn't make it click). "Off (never)" disables it. USB command: `relay N` (0–6). Wiring: `docs/Z906_Bluetooth_relay_wiring.pdf`.
