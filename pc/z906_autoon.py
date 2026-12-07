#!/usr/bin/env python3
"""Turn the Z906 on when the mini PC starts playing audio.

It watches the PC's sound output; when playback starts it asks the Atom bridge
to switch the speakers on (and optionally select an input). Switching off is
done by the bridge itself after N minutes of silence (auto-off setting in the
app), so this script only needs to switch on.

Linux: no extra packages (reads /proc/asound).
Windows: pip install pycaw comtypes

Examples:
  python3 z906_autoon.py --host z906.local --input 3
  python3 z906_autoon.py --host 192.168.1.50 --key mysecret --card 1
"""
import argparse
import glob
import json
import sys
import time
import urllib.parse
import urllib.request

INPUT_NAMES = {1: "5.1 3.5mm", 2: "RCA", 3: "Optical 1", 4: "Optical 2", 5: "Coax", 6: "AUX"}


# ---------------------------------------------------------------- detection
def linux_playing(card=None):
    """True if any ALSA playback stream is running (works with PulseAudio and PipeWire)."""
    pattern = f"/proc/asound/card{card if card is not None else '*'}/pcm*p/sub*/status"
    for path in glob.glob(pattern):
        try:
            with open(path) as f:
                if "RUNNING" in f.read():
                    return True
        except OSError:
            pass
    return False


def make_windows_detector(threshold):
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL, CoInitialize
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation

    CoInitialize()
    speakers = AudioUtilities.GetSpeakers()
    raw = getattr(speakers, "_dev", speakers)  # newer pycaw wraps the device
    meter = cast(raw.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None),
                 POINTER(IAudioMeterInformation))
    return lambda: meter.GetPeakValue() > threshold


# ---------------------------------------------------------------- bridge API
class Bridge:
    def __init__(self, host, key):
        self.base = host if host.startswith("http") else f"http://{host}"
        self.key = key

    def call(self, path, **params):
        url = self.base.rstrip("/") + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url)
        if self.key:
            req.add_header("X-Api-Key", self.key)
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="z906.local", help="bridge address (default z906.local)")
    ap.add_argument("--key", default="", help="API key, if you set one")
    ap.add_argument("--input", type=int, choices=range(1, 7), help="input to select when switching on "
                    "(1=5.1 3.5mm, 2=RCA, 3=Optical 1, 4=Optical 2, 5=Coax, 6=AUX)")
    ap.add_argument("--card", type=int, help="Linux: only watch this ALSA card number (see aplay -l)")
    ap.add_argument("--threshold", type=float, default=0.001, help="Windows: peak level counted as sound")
    ap.add_argument("--interval", type=float, default=1.0, help="seconds between checks")
    args = ap.parse_args()

    if sys.platform.startswith("win"):
        playing = make_windows_detector(args.threshold)
    else:
        playing = lambda: linux_playing(args.card)  # noqa: E731

    bridge = Bridge(args.host, args.key)
    log(f"watching audio output, bridge at {bridge.base}")
    was_playing = False

    while True:
        try:
            now_playing = playing()
        except Exception as e:  # audio device changed etc.
            log(f"audio check failed: {e}")
            now_playing = False
            if sys.platform.startswith("win"):
                try:
                    playing = make_windows_detector(args.threshold)
                except Exception:
                    pass

        # Only react when playback *starts*: if you switch the speakers off
        # from the app while music plays, this won't switch them back on.
        if now_playing and not was_playing:
            try:
                st = bridge.call("/api/state")
                if not st.get("power"):
                    log("playback started -> switching Z906 on")
                    bridge.call("/api/power", on=1)
                    if args.input:
                        time.sleep(3)  # power-on sequence takes ~2 s
                        bridge.call("/api/input", value=args.input)
                        log(f"selected input {INPUT_NAMES[args.input]}")
                elif args.input and st.get("input") != args.input:
                    bridge.call("/api/input", value=args.input)
                    log(f"switched to input {INPUT_NAMES[args.input]}")
            except Exception as e:
                log(f"bridge not reachable: {e}")
                now_playing = False  # try again on the next check

        was_playing = now_playing
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
