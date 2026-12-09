#!/bin/bash
# Updates the Z906 controller (z906d.py) and, if it's newer, the Atom's
# firmware, on the Ubuntu mini PC.
#   In a clone of the repo:  bash ~/z906-wifi/pc/linux-update.sh
#     (pulls the latest version from GitHub first)
#   In a copied folder with z906d.py + z906_atom_v*_ota.bin:  bash update.sh
set -u
cd "$(dirname "$0")"
if [ -d ../.git ]; then
  echo "== Getting the latest version from GitHub"
  git -C .. pull --ff-only || echo "(git pull failed: using what is here)"
  SRC=z906d.py
  FW=$(ls ../firmware/bin/z906_atom_v*_ota.bin | sort -V | tail -1)
else
  SRC=z906d.py
  FW=$(ls z906_atom_v*_ota.bin | sort -V | tail -1)
fi
FWVER=$(basename "$FW" | sed -E 's/z906_atom_v([0-9.]+)_ota.bin/\1/')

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

ATOMVER=$(curl -s -m 3 "localhost:$HTTP/api/info" | grep -o '"version": *"[^"]*"' | head -1 | grep -o '[0-9][0-9.]*')
echo "Atom firmware:   ${ATOMVER:-unknown} (available: $FWVER)"
PORT=$(ls /dev/serial/by-id/*FTDI* /dev/serial/by-id/*0403* 2>/dev/null | head -1)
[ -z "$PORT" ] && PORT=$(ls /dev/ttyUSB* 2>/dev/null | head -1)
echo "Atom port:       ${PORT:-NOT FOUND}"

echo "== Stopping the controller"
sudo systemctl stop "$U"

echo "== Updating the controller"
sudo cp "$P" "$P.bak"
sudo cp "$SRC" "$P"

NEWEST=$(printf '%s\n%s\n' "${ATOMVER:-0}" "$FWVER" | sort -V | tail -1)
if [ -n "$PORT" ] && [ "${ATOMVER:-0}" = "$FWVER" ]; then
  echo "== Atom already has $FWVER: not flashing"
elif [ -n "$PORT" ] && [ "$NEWEST" != "$FWVER" ]; then
  echo "== Atom has newer firmware ($ATOMVER) than $FWVER: not flashing"
elif [ -n "$PORT" ]; then
  echo "== Flashing $FW to the Atom (about 70 s)"
  if python3 -m esptool version >/dev/null 2>&1; then ET="python3 -m esptool"
  elif command -v esptool >/dev/null; then ET=esptool
  elif command -v esptool.py >/dev/null; then ET=esptool.py
  else
    sudo apt-get install -y esptool >/dev/null 2>&1 || python3 -m pip install --user --break-system-packages esptool
    if python3 -m esptool version >/dev/null 2>&1; then ET="python3 -m esptool"
    elif command -v esptool >/dev/null; then ET=esptool; else ET=esptool.py; fi
  fi
  sudo chmod a+rw "$PORT"
  $ET --chip esp32 --port "$PORT" --baud 115200 write_flash 0x10000 "$FW" \
    && echo "FLASH OK" || echo "FLASH FAILED (the controller still gets updated)"
else
  echo "Atom not found on USB: skipping the firmware."
fi

echo "== Starting the controller"
sudo systemctl start "$U"
sleep 10
systemctl --no-pager status "$U" | head -4
echo
curl -s "localhost:$HTTP/api/info"; echo
echo
echo "Controller address: http://$(hostname -I | awk '{print $1}'):$HTTP"
