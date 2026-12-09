#!/bin/bash
# Updates the Z906 controller (z906d.py) and flashes the Atom with the
# firmware in this folder, on the Ubuntu mini PC. Run: bash update.sh
set -u
cd "$(dirname "$0")"
FW=$(ls z906_atom_v*_ota.bin | tail -1)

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

PORT=$(ls /dev/serial/by-id/*FTDI* /dev/serial/by-id/*0403* 2>/dev/null | head -1)
[ -z "$PORT" ] && PORT=$(ls /dev/ttyUSB* 2>/dev/null | head -1)
echo "Atom port:       ${PORT:-NOT FOUND}"

echo "== Stopping the controller"
sudo systemctl stop "$U"

echo "== Updating the controller"
sudo cp "$P" "$P.bak"
sudo cp z906d.py "$P"

if [ -n "$PORT" ]; then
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
