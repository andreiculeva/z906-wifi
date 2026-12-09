"""Flash the Atom Lite over USB with the firmware next to this script.

Finds the Atom (FTDI USB serial), shows its current version, writes the app
at 0x10000 (saved settings are kept), then checks the new version.
Everything is also written to flash.log next to this script.
"""
import glob
import json
import os
import subprocess
import sys
import time

import serial
import serial.tools.list_ports

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = open(os.path.join(HERE, "flash.log"), "w", encoding="utf-8")


def say(msg=""):
    print(msg)
    LOG.write(msg + "\n")
    LOG.flush()


def find_port():
    for p in serial.tools.list_ports.comports():
        if p.vid == 0x0403:  # FTDI chip on the Atom Lite
            return p.device
    return None


def ask(port, cmd, wait=3.0):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, 115200, 0.2
    s.dtr = False  # opening the port must not reset the Atom
    s.rts = False
    s.open()
    try:
        s.reset_input_buffer()
        s.write(("\n" + cmd + "\n").encode())
        end, buf = time.time() + wait, b""
        while time.time() < end:
            buf += s.read(s.in_waiting or 1)
            for line in buf.split(b"\n"):
                line = line.strip().strip(b"\x00")
                if line.startswith(b"{"):
                    try:
                        return json.loads(line)
                    except ValueError:
                        pass
        return None
    finally:
        s.close()


def main():
    # Refuse to run twice at once: two copies fighting over COM3 make both fail.
    lock = os.path.join(HERE, "flash.lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except FileExistsError:
        if time.time() - os.path.getmtime(lock) < 300:
            say("Another flash is already running: close the other window and wait.")
            return 1
    try:
        return flash()
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def flash():
    bins = sorted(glob.glob(os.path.join(HERE, "z906_atom_v*_ota.bin")) or
                  glob.glob(os.path.join(HERE, "..", "..", "..", "firmware", "bin", "z906_atom_v*_ota.bin")))
    if not bins:
        say("No z906_atom_v*_ota.bin next to this script.")
        return 1
    fw = bins[-1]
    port = find_port()
    if not port:
        say("Atom not found: plug it in with a USB-C data cable and try again.")
        return 1
    info = ask(port, "info")
    say(f"Atom on {port}, firmware {info.get('version') if info else 'unknown'}")
    say(f"Flashing {os.path.basename(fw)} ...")
    for baud in ("115200", "115200"):
        r = subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32", "--port", port,
                            "--baud", baud, "write-flash", "0x10000", fw],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        say(r.stdout.strip())
        if r.returncode == 0:
            break
        say(f"Failed at {baud} baud, retrying slower...")
    else:
        say("FLASH FAILED")
        return 1
    time.sleep(4)  # boot
    info = ask(port, "info", 5)
    state = ask(port, "state", 3)
    say("")
    say(f"Now running: {info.get('version') if info else 'no answer'}"
        f" (mode {info.get('mode') if info else '?'})")
    if state:
        say(f"Amp answering: {state.get('amp')}, console on: {state.get('console')}, "
            f"IR power: {state.get('ir')}")
    say("DONE")
    return 0


if __name__ == "__main__":
    code = main()
    LOG.close()
    sys.exit(code)
