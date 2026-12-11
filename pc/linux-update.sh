#!/bin/bash
# Updates the Z906 controller (z906d.py) and, if it's newer, the ESP32's
# firmware, on the Ubuntu mini PC.
#   In a clone of the repo:  bash ~/z906-wifi/pc/linux-update.sh
#     (pulls the latest version from GitHub first)
#   In a copied folder with z906d.py + z906_esp32_v*_ota.bin:  bash update.sh
set -u
cd "$(dirname "$0")"
if [ -d ../.git ] && [ "${1:-}" != "--pulled" ]; then
  echo "== Getting the latest version from GitHub"
  git -C .. pull --ff-only || echo "(git pull failed: using what is here)"
  exec bash "$0" --pulled  # run the freshly pulled version of this script
fi
if [ -d ../.git ]; then
  SRC=z906d.py
  FW=$(ls ../firmware/bin/z906_esp32_v*_ota.bin | sort -V | tail -1)
else
  SRC=z906d.py
  FW=$(ls z906_esp32_v*_ota.bin | sort -V | tail -1)
fi
FWVER=$(basename "$FW" | sed -E 's/z906_esp32_v([0-9.]+)_ota.bin/\1/')

U=$(systemctl list-unit-files --type=service | grep -io 'z906[^ ]*\.service' | head -1)
P=$(systemctl show -p ExecStart "$U" 2>/dev/null | grep -o '[^ ;=]*z906d\.py' | head -1)
echo "service:         ${U:-NOT FOUND}"
echo "controller file: ${P:-NOT FOUND}"
if [ -z "$U" ] || [ -z "$P" ]; then
  echo "Could not find the controller service: send this output to Claude."
  exit 1
fi
HTTP=$(systemctl show -p ExecStart "$U" | grep -o -- '--http-port[ =][0-9]*' | grep -o '[0-9]*$')
HTTP=${HTTP:-80}

ESPVER=$(curl -s -m 3 "localhost:$HTTP/api/info" | grep -o '"version": *"[^"]*"' | head -1 | grep -o '[0-9][0-9.]*')
echo "ESP32 firmware:   ${ESPVER:-unknown} (available: $FWVER)"
PORT=$(ls /dev/serial/by-id/*FTDI* /dev/serial/by-id/*0403* 2>/dev/null | head -1)
[ -z "$PORT" ] && PORT=$(ls /dev/ttyUSB* 2>/dev/null | head -1)
echo "ESP32 port:       ${PORT:-NOT FOUND}"

echo "== Stopping the controller"
sudo systemctl stop "$U"

echo "== Updating the controller"
sudo cp "$P" "$P.bak"
sudo cp "$SRC" "$P"

NEWEST=$(printf '%s\n%s\n' "${ESPVER:-0}" "$FWVER" | sort -V | tail -1)
if [ -n "$PORT" ] && [ "${ESPVER:-0}" = "$FWVER" ]; then
  echo "== ESP32 already has $FWVER: not flashing"
elif [ -n "$PORT" ] && [ "$NEWEST" != "$FWVER" ]; then
  echo "== ESP32 has newer firmware ($ESPVER) than $FWVER: not flashing"
elif [ -n "$PORT" ]; then
  echo "== Flashing $FW to the ESP32 (about 70 s)"
  # Official esptool in its own environment: Ubuntu's esptool package lacks
  # the stub flasher files and fails with "stub_flasher_32.json" not found.
  VENV="$HOME/.z906-esptool"
  if [ ! -x "$VENV/bin/esptool" ]; then
    echo "   (installing esptool, once)"
    python3 -m venv "$VENV" 2>/dev/null || { sudo apt-get install -y python3-venv >/dev/null && python3 -m venv --clear "$VENV"; }
    "$VENV/bin/pip" install --quiet esptool
  fi
  ET="$VENV/bin/esptool"
  ok=0
  for attempt in 1 2; do
    # Re-detect: after a replug or reset the ESP32 can come back as another ttyUSB.
    PORT=$(ls /dev/serial/by-id/*FTDI* /dev/serial/by-id/*0403* 2>/dev/null | head -1)
    [ -z "$PORT" ] && PORT=$(ls /dev/ttyUSB* 2>/dev/null | head -1)
    [ -z "$PORT" ] && { echo "ESP32 disappeared from USB"; break; }
    sudo chmod a+rw "$(readlink -f "$PORT")"
    if $ET --chip esp32 --port "$PORT" --baud 115200 write-flash 0x10000 "$FW"; then ok=1; break; fi
    echo "-- attempt $attempt failed; retrying in 5 s"
    sleep 5
  done
  if [ $ok = 1 ]; then
    echo "FLASH OK"
  else
    echo "FLASH FAILED (the controller still gets updated). Last USB messages:"
    sudo dmesg | grep -iE "usb|ftdi|ttyUSB" | tail -12
    echo "Unplug the ESP32's USB cable, wait 5 s, plug it back in and run this again."
    echo "If the ESP32 is also powered from a 5 V supply, disconnect that supply first."
  fi
else
  echo "ESP32 not found on USB: skipping the firmware."
fi

echo "== Starting the controller"
sudo systemctl start "$U"
sleep 10
systemctl --no-pager status "$U" | head -4
echo
curl -s "localhost:$HTTP/api/info"; echo
echo
echo "Controller address: http://$(hostname -I | awk '{print $1}'):$HTTP"
