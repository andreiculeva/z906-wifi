"""Small helper for install.ps1: find the Atom's COM port, read its firmware version."""
import json
import sys
import time

import serial
import serial.tools.list_ports


def find_port():
    for p in serial.tools.list_ports.comports():
        if p.vid == 0x0403:  # FTDI chip on the Atom Lite
            return p.device
    return ""


def version(port):
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, 115200, 0.3
    s.dtr = False  # don't reset the Atom
    s.rts = False
    s.open()
    try:
        s.write(b"\ninfo\n")
        end = time.time() + 3
        buf = b""
        while time.time() < end:
            buf += s.read(256)
            for line in buf.split(b"\n"):
                line = line.strip().strip(b"\x00")
                if line.startswith(b"{"):
                    try:
                        return json.loads(line).get("version", "0")
                    except ValueError:
                        pass
        return "0"
    finally:
        s.close()


if __name__ == "__main__":
    if sys.argv[1] == "port":
        print(find_port())
    elif sys.argv[1] == "version":
        try:
            print(version(sys.argv[2]))
        except Exception:
            print("0")
