#!/usr/bin/env python3
"""Z906 controller service for the mini PC.

The ESP32 is connected to the mini PC by USB and runs in "USB mode" (Wi-Fi
off). It keeps doing the time-critical part (relaying the console <-> amplifier
serial link and driving pin 15), so the console keeps working even while this
service or the PC restarts. This service:

  * talks to the ESP32 over USB (and switches it to USB mode on first start),
  * serves the same HTTP API and web page the ESP32 used to serve, so the
    Android app works unchanged (point it at this PC),
  * announces itself on the network (mDNS, if the zeroconf package is
    installed; the app also finds it by scanning),
  * optionally switches the speakers on when this PC starts playing audio.

Install:  pip install pyserial zeroconf        (Windows audio: pip install pycaw comtypes)
Run:      python3 z906d.py                    (port 80 needs root/admin, or use --http-port 8080)
          python3 z906d.py --auto-on-input 3  (switch on + select Optical 1 when audio starts)
"""
import argparse
import glob
import json
import logging
import socket
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import serial
import serial.tools.list_ports

VERSION = "1.5.2"
log = logging.getLogger("z906d")

# Last log lines and auto-on status, served at /api/diag for remote troubleshooting.
import collections  # noqa: E402

LOG_TAIL = collections.deque(maxlen=200)
AUTO_ON = {"enabled": False, "status": "off", "peak": 0.0, "devices": [], "lastStart": None}


class _TailHandler(logging.Handler):
    def emit(self, record):
        LOG_TAIL.append(self.format(record))

INPUT_NAMES = {1: "5.1 3.5mm", 2: "RCA", 3: "Optical 1", 4: "Optical 2", 5: "Coax", 6: "AUX"}


# ---------------------------------------------------------------------------
# ESP32 over USB
# ---------------------------------------------------------------------------
def version_tuple(v):
    """'1.4.0' -> (1, 4, 0); anything unparsable -> (0,)."""
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


class Esp32Link:
    """Line protocol to the ESP32: one command per line, one JSON line back."""

    FTDI_VID = 0x0403

    def __init__(self, port=None, baud=115200, keep_wifi=False):
        self.port_name = port
        self.baud = baud
        self.keep_wifi = keep_wifi
        self.ser = None
        self.lock = threading.Lock()  # one command at a time
        self.lines = []  # JSON lines received
        self.cond = threading.Condition()
        self.info = None
        self.state = None
        self.state_at = 0.0
        self.pending = {}  # field -> (value, expires): changes sent but not yet reported by the amp
        self.last_ok = 0.0
        self.stop = False

    # -- connection --------------------------------------------------------
    def find_port(self):
        if self.port_name:
            return self.port_name
        for p in serial.tools.list_ports.comports():
            if p.vid == self.FTDI_VID:
                return p.device
        return None

    def open(self):
        name = self.find_port()
        if not name:
            raise OSError("ESP32 not found (no FTDI USB serial port). Use --serial to name the port.")
        s = serial.Serial()
        s.port = name
        s.baudrate = self.baud
        s.timeout = 0.2
        # The ESP32's auto-reset circuit is driven by DTR/RTS: keep both released
        # so opening the port doesn't reboot it.
        s.dtr = False
        s.rts = False
        s.open()
        self.ser = s
        log.info("connected to ESP32 on %s", name)
        threading.Thread(target=self._reader, args=(s,), daemon=True).start()

    def close(self):
        s, self.ser = self.ser, None
        if s:
            try:
                s.close()
            except Exception:
                pass

    def _reader(self, s):
        buf = b""
        while not self.stop and self.ser is s:
            try:
                # Read what has arrived (at least 1 byte): read(256) would wait
                # for the 0.2 s timeout on every reply shorter than 256 bytes.
                chunk = s.read(s.in_waiting or 1)
            except Exception as e:
                log.warning("serial read failed: %s", e)
                self.close()
                return
            if not chunk:
                continue
            buf += chunk
            while b"\n" in buf:
                raw, buf = buf.split(b"\n", 1)
                line = raw.decode("utf-8", "replace").strip().strip("\x00")
                if line.startswith("{"):
                    with self.cond:
                        self.lines.append(line)
                        self.cond.notify_all()
                elif line:
                    log.info("esp32: %s", line)

    # -- commands ----------------------------------------------------------
    def command(self, cmd, timeout=2.0):
        """Send one command, return its JSON reply (dict). Raises on failure."""
        with self.lock:
            if self.ser is None:
                raise OSError("ESP32 not connected")
            with self.cond:
                self.lines.clear()
            self.ser.write((cmd + "\n").encode())
            self.ser.flush()
            deadline = time.time() + timeout
            with self.cond:
                while not self.lines:
                    left = deadline - time.time()
                    if left <= 0:
                        raise TimeoutError(f"no reply to '{cmd}'")
                    self.cond.wait(left)
                line = self.lines.pop(0)
        reply = json.loads(line)
        self.last_ok = time.time()
        if "power" in reply:
            self.state = reply
            self.state_at = time.time()
        elif "mode" in reply:
            self.info = reply
        return reply

    # -- supervision ---------------------------------------------------------
    def run(self, poll=1.0):
        """Keep the connection up and the cached state fresh."""
        while not self.stop:
            if self.ser is None:
                try:
                    self.open()
                    time.sleep(0.3)
                    info = self.command("info")
                    mode = info.get("mode")
                    if version_tuple(info.get("version")) >= (1, 4, 0):
                        # 1.4+: "auto" uses USB while we talk to it and falls back to
                        # Wi-Fi by itself if this PC goes away. Applied live, no restart.
                        want = "wifi" if self.keep_wifi else "auto"
                        if mode != want:
                            log.info("setting the ESP32's link mode to %s", want)
                            self.command(f"mode {want}")
                    elif mode != "usb" and not self.keep_wifi:
                        log.info("switching the ESP32 to USB mode (Wi-Fi off); it restarts once")
                        self.command("mode usb")
                        time.sleep(4)
                        self.command("info")
                    log.info("ESP32 %s firmware %s, mode %s", self.info.get("id"),
                             self.info.get("version"), self.info.get("mode"))
                except Exception as e:
                    log.warning("%s (retrying in 5 s)", e)
                    self.close()
                    time.sleep(5)
                    continue
            try:
                self.command("state")
            except Exception as e:
                log.warning("state poll failed: %s", e)
                if time.time() - self.last_ok > 10:
                    self.close()
            time.sleep(poll)

    def expect(self, **fields):
        """Remember values just sent, so replies show them before the amp confirms."""
        until = time.time() + 2.0
        for k, v in fields.items():
            self.pending[k] = (v, until)

    def overlay(self, st):
        st = dict(st)
        now = time.time()
        for k, (v, until) in list(self.pending.items()):
            if now > until or st.get(k) == v:
                self.pending.pop(k, None)
            else:
                st[k] = v
        return st

    def fresh_state(self, max_age=0.3):
        """State for HTTP clients: shared between clients polling at the same time."""
        if self.state is None or time.time() - self.state_at > max_age:
            self.command("state")
        return self.overlay(self.state)

    @property
    def online(self):
        return self.ser is not None and time.time() - self.last_ok < 5


# ---------------------------------------------------------------------------
# HTTP API (same paths and JSON as the ESP32's own Wi-Fi firmware)
# ---------------------------------------------------------------------------
def local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # no packet is sent
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


class Api(BaseHTTPRequestHandler):
    esp32: Esp32Link = None
    server_version = "z906d/" + VERSION

    def log_message(self, fmt, *args):
        log.debug("http: " + fmt, *args)

    # -- plumbing ----------------------------------------------------------
    def _params(self):
        u = urllib.parse.urlparse(self.path)
        params = dict(urllib.parse.parse_qsl(u.query))
        if self.command == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                body = self.rfile.read(n).decode("utf-8", "replace")
                params.update(dict(urllib.parse.parse_qsl(body)))
        return u.path, params

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (
            body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _cmd(self, cmd, **expect):
        try:
            r = self.esp32.command(cmd)
        except Exception as e:
            return self._send(503, {"error": f"bridge not connected: {e}"})
        if "error" in r:
            return self._send(400, r)
        if "power" in r:
            if expect:
                self.esp32.expect(**expect)
            r = self.esp32.overlay(r)
        return self._send(200, r)

    def _level(self, field, p):
        """Absolute or relative level change; the reply already shows the new value."""
        cur = self.esp32.overlay(self.esp32.state or {}).get(field, 0)
        if "value" in p:
            target = int(p["value"])
        elif "delta" in p:
            target = cur + int(p["delta"])
        else:
            return None
        target = max(0, min(43, target))
        cmd = f"vol {target}" if field == "volume" else f"level {field} {target}"
        return self._cmd(cmd, **{field: target})

    def do_GET(self):
        self._route()

    def do_POST(self):
        self._route()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST")
        self.end_headers()

    # -- routes ------------------------------------------------------------
    def _route(self):
        path, p = self._params()
        a = self.esp32
        if path in ("/", "/control"):
            return self._send(200, WEB_UI, "text/html; charset=utf-8")
        if path == "/api/info":
            info = dict(a.info or {})
            info.update({
                "id": info.get("id", ""),
                "name": info.get("name", "z906"),
                "version": info.get("version", "?"),
                "controller": "mini-pc", "controllerVersion": VERSION,
                "connected": a.online, "ip": local_ip(), "ssid": "", "rssi": 0,
                "setupNetwork": False, "setupSsid": info.get("setupSsid", ""),
            })
            return self._send(200, info)
        if path == "/api/state":
            try:
                return self._send(200, a.fresh_state())
            except Exception as e:
                return self._send(503, {"error": f"bridge not connected: {e}"})
        if path == "/api/diag":
            return self._send(200, {"version": VERSION, "autoOn": AUTO_ON, "log": list(LOG_TAIL)})
        if path == "/api/power":
            on = p.get("on", "toggle")
            if on in ("", "toggle"):
                return self._cmd("toggle")
            want = on in ("1", "on", "true")
            return self._cmd("on" if want else "off", power=want)
        if path == "/api/volume":
            return self._level("volume", p) or self._send(400, {"error": "value or delta required"})
        if path == "/api/level":
            ch = p.get("ch")
            if ch not in ("sub", "center", "rear"):
                return self._send(400, {"error": "ch must be sub, center or rear"})
            return self._level(ch, p) or self._send(400, {"error": "value or delta required"})
        if path == "/api/mute":
            on = p.get("on") in ("1", "on", "true")
            return self._cmd("mute " + ("on" if on else "off"), mute=on)
        if path == "/api/input":
            v = p.get("value", "")
            return self._cmd(f"input {v}", **({"input": int(v)} if v.isdigit() else {}))
        if path == "/api/effect":
            return self._cmd(f"effect {p.get('value', '')}")
        if path == "/api/ir":
            # Diagnostics, also from a phone browser: /api/ir?do=blink (camera test),
            # do=test (one POWER press), do=on / do=off (use IR for remote power).
            act = p.get("do", "")
            if act not in ("blink", "test", "on", "off"):
                return self._send(400, {"error": "do=blink|test|on|off"})
            try:
                r = self.esp32.command(f"ir {act}", timeout=8)
            except Exception as e:
                return self._send(503, {"error": f"bridge not connected: {e}"})
            return self._send(200, r)
        if path == "/api/temp":
            return self._cmd("temp")
        if path == "/api/raw":
            return self._cmd(f"raw {p.get('hex', '')}")
        if path == "/api/config":
            try:
                if "autoOff" in p:
                    a.command(f"autooff {int(p['autoOff'])}")
                if p.get("name"):
                    a.command(f"name {p['name']}")
                if "relayInput" in p:
                    a.command(f"relay {int(p['relayInput'])}")
                if "standbyLed" in p:
                    on = p["standbyLed"] in ("1", "on", "true")
                    a.command("led " + ("on" if on else "off"))
            except Exception as e:
                return self._send(503, {"error": f"bridge not connected: {e}"})
            return self._cmd("state")
        if path.startswith("/api/wifi") or path.startswith("/api/provision") or path == "/update":
            return self._send(404, {"error": "not available: the bridge is in USB mode, controlled by this PC"})
        return self._send(404, {"error": "not found"})


# ---------------------------------------------------------------------------
# mDNS announcement (optional)
# ---------------------------------------------------------------------------
def announce(esp32, http_port):
    try:
        from zeroconf import ServiceInfo, Zeroconf
    except ImportError:
        log.info("zeroconf not installed: no mDNS announcement (the app still finds this PC by scanning)")
        return None
    for _ in range(30):  # wait for the ESP32's id
        if esp32.info:
            break
        time.sleep(1)
    dev_id = (esp32.info or {}).get("id", "000000")
    ip = local_ip()
    zc = Zeroconf()
    props = {"id": dev_id, "version": VERSION}
    for stype in ("_z906._tcp.local.", "_http._tcp.local."):
        zc.register_service(ServiceInfo(
            stype, f"Z906 {dev_id}.{stype}", addresses=[socket.inet_aton(ip)], port=http_port,
            properties=props, server=f"z906-{dev_id.lower()}.local."))
    log.info("announced as 'Z906 %s' on %s:%d", dev_id, ip, http_port)
    return zc


# ---------------------------------------------------------------------------
# Switch on when this PC plays audio (optional)
# ---------------------------------------------------------------------------
def linux_playing(card=None):
    pattern = f"/proc/asound/card{card if card is not None else '*'}/pcm*p/sub*/status"
    for path in glob.glob(pattern):
        try:
            with open(path) as f:
                if "RUNNING" in f.read():
                    return True
        except OSError:
            pass
    return False


class WindowsAudio:
    """Peak level of every active playback device (not only the default one).

    The device list is rebuilt every 30 s and after any error, so a device that
    is switched, unplugged or comes back from sleep is picked up again."""

    def __init__(self, threshold):
        self.threshold = threshold
        self.meters = []
        self.built = 0.0
        from comtypes import CoInitializeEx
        try:
            CoInitializeEx(0)  # COINIT_MULTITHREADED, needed in a worker thread
        except OSError:
            pass  # already initialised in this thread

    def _build(self):
        from ctypes import POINTER, cast

        import comtypes
        from comtypes import CLSCTX_ALL
        from pycaw.constants import CLSID_MMDeviceEnumerator
        from pycaw.pycaw import IAudioMeterInformation, IMMDeviceEnumerator

        enum = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator,
                                         comtypes.CLSCTX_INPROC_SERVER)
        coll = enum.EnumAudioEndpoints(0, 1)  # eRender, DEVICE_STATE_ACTIVE
        meters, names = [], []
        for i in range(coll.GetCount()):
            dev = coll.Item(i)
            if dev is None:
                continue
            try:
                m = cast(dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None),
                         POINTER(IAudioMeterInformation))
                meters.append(m)
                names.append(dev.GetId())
            except Exception as e:  # a device that can't be metered
                log.debug("audio device skipped: %s", e)
        self.meters = meters
        self.built = time.time()
        AUTO_ON["devices"] = names
        log.info("auto-on: watching %d playback device(s)", len(meters))

    def __call__(self):
        if not self.meters or time.time() - self.built > 30:
            self._build()
        try:
            peak = max((m.GetPeakValue() for m in self.meters), default=0.0)
        except Exception:
            self.meters = []
            raise
        AUTO_ON["peak"] = round(peak, 4)
        return peak > self.threshold


def auto_on(esp32, input_no, card, threshold):
    AUTO_ON.update(enabled=True, status="starting", input=input_no)
    playing = None
    log.info("auto-on: watching audio output%s", f", input {INPUT_NAMES[input_no]}" if input_no else "")
    was = False
    errors = 0
    while True:
        try:
            if playing is None:
                playing = WindowsAudio(threshold) if sys.platform.startswith("win") else (lambda: linux_playing(card))
            now = playing()
            AUTO_ON["status"] = "playing" if now else "silent"
            errors = 0
        except Exception as e:
            errors += 1
            AUTO_ON["status"] = f"error: {e}"
            if errors in (1, 10) or errors % 300 == 0:  # don't flood the log
                log.warning("auto-on: audio check failed: %s", e)
            now = False
        # Only when playback starts: switching off from the app while music
        # plays won't be undone.
        if now and not was:
            try:
                st = esp32.command("state")
                AUTO_ON["lastStart"] = time.strftime("%Y-%m-%d %H:%M:%S")
                if not st.get("power"):
                    log.info("auto-on: playback started -> switching on")
                    esp32.command("on")
                    time.sleep(3)  # power-on sequence takes ~2 s
                if input_no and esp32.command("state").get("input") != input_no:
                    log.info("auto-on: selecting input %s", INPUT_NAMES[input_no])
                    esp32.command(f"input {input_no}")
            except Exception as e:
                log.warning("auto-on failed: %s", e)
                now = False  # try again next second
        was = now
        time.sleep(1)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial", help="serial port of the ESP32 (default: auto-detect, e.g. /dev/ttyUSB0 or COM5)")
    ap.add_argument("--http-port", type=int, default=80, help="HTTP port (default 80, which the app expects)")
    ap.add_argument("--auto-on-input", type=int, choices=range(0, 7), default=None,
                    help="switch on when this PC plays audio; also select this input (0 = don't change input)")
    ap.add_argument("--card", type=int, help="Linux: only watch this ALSA card (see aplay -l)")
    ap.add_argument("--threshold", type=float, default=0.001, help="Windows: peak level counted as sound")
    ap.add_argument("--keep-wifi", action="store_true", help="keep the ESP32's Wi-Fi on while it is connected here")
    ap.add_argument("--no-mdns", action="store_true", help="don't announce on the network")
    ap.add_argument("--log-file", help="write the log to this file (rotated at 1 MB) instead of the console")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    handlers = None
    if args.log_file:
        from logging.handlers import RotatingFileHandler
        handlers = [RotatingFileHandler(args.log_file, maxBytes=1_000_000, backupCount=2, encoding="utf-8")]
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    tail = _TailHandler()
    tail.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    logging.getLogger().addHandler(tail)

    esp32 = Esp32Link(args.serial, keep_wifi=args.keep_wifi)
    threading.Thread(target=esp32.run, daemon=True).start()

    Api.esp32 = esp32
    try:
        httpd = ThreadingHTTPServer(("0.0.0.0", args.http_port), Api)
    except PermissionError:
        sys.exit(f"Can't use port {args.http_port}: run as administrator/root, or use --http-port 8080 "
                 f"(then enter <ip>:8080 in the app).")
    log.info("z906d %s: http://%s:%d/", VERSION, local_ip(), args.http_port)

    if not args.no_mdns:
        threading.Thread(target=announce, args=(esp32, args.http_port), daemon=True).start()
    if args.auto_on_input is not None:
        threading.Thread(target=auto_on, args=(esp32, args.auto_on_input or None, args.card, args.threshold),
                         daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        esp32.stop = True


# Web page: same as the ESP32's built-in control page (firmware/z906_esp32/web_ui.h).
WEB_UI = r"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Z906</title>
<style>
:root{--bg:#111418;--card:#1b2027;--fg:#e8eaed;--mut:#8a939e;--acc:#4fc3f7;--on:#43a047}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:460px;margin:auto;padding:16px}
.card{background:var(--card);border-radius:14px;padding:14px;margin-bottom:12px}
h1{font-size:20px;margin:4px 0 12px}.mut{color:var(--mut);font-size:13px}
button{background:#2a313a;color:var(--fg);border:0;border-radius:10px;padding:10px 12px;font-size:15px}
button.sel{background:var(--acc);color:#000}
#pwr{width:100%;padding:16px;font-size:18px}#pwr.on{background:var(--on)}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.g4{grid-template-columns:repeat(4,1fr)}
.row{display:flex;align-items:center;gap:10px}.row input{flex:1}
input[type=range]{accent-color:var(--acc)}
label{display:block;margin:8px 0 2px}
.sw{display:flex;align-items:center;gap:10px;margin:10px 0}.sw input{width:20px;height:20px;accent-color:var(--acc)}
select{width:100%;padding:10px;margin-top:8px;border-radius:10px;background:#2a313a;color:var(--fg);border:0;font-size:15px}
</style></head><body><main>
<h1>Logitech Z906</h1>
<div class="card"><button id="pwr">Power</button><div class="mut" id="info" style="margin-top:8px">connecting…</div></div>
<div class="card"><label>Volume <b id="vv"></b></label>
<div class="row"><button data-d="-1">−</button><input id="vol" type="range" min="0" max="43"><button data-d="1">+</button><button id="mute">Mute</button></div></div>
<div class="card"><label>Input</label><div class="grid" id="inputs"></div></div>
<div class="card"><label>Effect</label><div class="grid g4" id="effects"></div></div>
<div class="card"><label>Subwoofer <b id="sv"></b></label><input id="sub" type="range" min="0" max="43" style="width:100%">
<label>Center <b id="cv"></b></label><input id="center" type="range" min="0" max="43" style="width:100%">
<label>Rear <b id="rv"></b></label><input id="rear" type="range" min="0" max="43" style="width:100%"></div>
<div class="card"><label>Settings</label><label class="sw"><input type="checkbox" id="sled"> ESP32 light on while in standby</label><label>Auto-off after silence</label><select id="aoff"></select><div class="mut">Only for speakers switched on remotely (Wi-Fi, app, PC).</div></div>
<div class="card"><label>Bluetooth receiver <b id="rs"></b></label><div class="mut">The relay (ESP32 G26) switches the receiver on while the speakers are on and this input is selected.</div><select id="relay"></select></div>
</main><script>
const IN=["5.1 3.5mm","RCA","Optical 1","Optical 2","Coax","AUX"],FX=[["3d","3D"],["21","2.1"],["41","4.1"],["none","Off"]];
let st=null,drag=0;
const $=id=>document.getElementById(id);
async function api(p){try{st=await (await fetch(p)).json();render()}catch(e){$("info").textContent="bridge not reachable"}}
IN.forEach((n,i)=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>api("/api/input?value="+(i+1));$("inputs").append(b)});
FX.forEach(([v,n],i)=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>api("/api/effect?value="+v);$("effects").append(b)});
["Off (never)"].concat(IN.map((n,i)=>"Input "+(i+1)+": "+n)).forEach((n,i)=>{const o=document.createElement("option");o.value=i;o.textContent=n;$("relay").append(o)});
$("relay").onchange=async e=>{try{st=await (await fetch("/api/config?relayInput="+e.target.value,{method:"POST"})).json();render()}catch(x){}};
async function cfg(q){try{st=await (await fetch("/api/config?"+q,{method:"POST"})).json();render()}catch(x){}}
[[0,"Never"],[10,"10 min"],[20,"20 min"],[30,"30 min"],[60,"1 hour"],[120,"2 hours"],[240,"4 hours"]].forEach(([v,n])=>{const o=document.createElement("option");o.value=v;o.textContent=n;$("aoff").append(o)});
$("sled").onchange=e=>cfg("standbyLed="+(e.target.checked?1:0));
$("aoff").onchange=e=>cfg("autoOff="+e.target.value);
$("pwr").onclick=()=>api("/api/power?on=toggle");
$("mute").onclick=()=>api("/api/mute?on="+(st&&st.mute?0:1));
document.querySelectorAll("[data-d]").forEach(b=>b.onclick=()=>api("/api/volume?delta="+b.dataset.d));
function slider(id,url){const e=$(id);e.oninput=()=>{drag=Date.now()};e.onchange=()=>{drag=0;api(url+e.value)}}
slider("vol","/api/volume?value=");slider("sub","/api/level?ch=sub&value=");
slider("center","/api/level?ch=center&value=");slider("rear","/api/level?ch=rear&value=");
function render(){if(!st)return;
 $("pwr").textContent=st.power?"On — tap to switch off":"Off — tap to switch on";$("pwr").className=st.power?"on":"";
 $("info").textContent=(st.amp?"amp ok":"amp not responding")+" · console "+(st.console?"on":"standby")+" · signal: "+st.decode+(st.standbyPending?" · console going to standby":"");
 if(!drag||Date.now()-drag>3000){$("vol").value=st.volume;$("sub").value=st.sub;$("center").value=st.center;$("rear").value=st.rear}
 $("vv").textContent=st.volume;$("sv").textContent=st.sub;$("cv").textContent=st.center;$("rv").textContent=st.rear;
 $("mute").className=st.mute?"sel":"";
 [...$("inputs").children].forEach((b,i)=>b.className=st.input==i+1?"sel":"");
 [...$("effects").children].forEach((b,i)=>b.className=st.effect==i?"sel":"");
 $("sled").checked=st.standbyLed!==false;
 if(document.activeElement!==$("aoff")){const a=$("aoff");if(![...a.options].some(o=>o.value==st.autoOff)){const o=document.createElement("option");o.value=st.autoOff;o.textContent=st.autoOff+" min";a.append(o)}a.value=st.autoOff}
 if(document.activeElement!==$("relay"))$("relay").value=st.relayInput||0;
 $("rs").textContent=st.relayInput?(st.relay?"· on":"· off"):""}
setInterval(()=>api("/api/state"),1500);api("/api/state");
</script></body></html>"""

if __name__ == "__main__":
    main()
