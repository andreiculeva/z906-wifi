// Logitech Z906 Wi-Fi bridge for an ESP32 board.
//
// The ESP32 sits between the original control console and the subwoofer:
//   * relays the console <-> amplifier serial link (console keeps working)
//   * controls DE-15 pin 15 so it can switch the speakers on/off by itself
//   * exposes an HTTP API (used by the Android app and the mini PC script)
//     and a small web page at http://z906.local/
//   * opens its own "Z906-Setup-XXXX" network whenever it has no working
//     Wi-Fi, so the app can (re)configure it
//
// Board: "ESP32 Dev Module", Arduino-ESP32 core 3.x, Flash Mode DIO, 80 MHz, Partition Scheme:
// "Minimal SPIFFS (1.9MB APP with OTA)". Updates over Wi-Fi need its two app slots.
// See README.md for wiring.

#include <Arduino.h>
#include <ArduinoOTA.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <Update.h>
#include <WebServer.h>
#include <WiFi.h>

#include <algorithm>
#include <vector>

#include "web_ui.h"
#include "wifi_policy.h"
#include "z906_link.h"

#define FW_VERSION "1.5.3"

// ---- Pins (ESP32) -------------------------------------------------------
// All six DE-15 signals use the ESP32's 2.54 mm header. The Grove port
// (G26, G32, 5V, GND) is left for the Bluetooth receiver power switch.
static const int PIN_AMP_RX = 33;     // <- amp DE-15 pin 12 (amp TX)
static const int PIN_AMP_TX = 23;     // -> amp DE-15 pin 13 (amp RX)
static const int PIN_CON_RX = 22;     // <- console DE-15 pin 13 (console TX)
static const int PIN_CON_TX = 19;     // -> console DE-15 pin 12 (console RX)
static const int PIN_CON_EN = 21;     // <- console DE-15 pin 15 (low = console on)
static const int PIN_AMP_EN = 25;     // -> amp DE-15 pin 15 (open drain, low = on)
static const int PIN_LED = 27;        // built-in SK6812 RGB LED
static const int PIN_BUTTON = 39;     // built-in button (active low)
static const int PIN_RELAY = 26;      // Grove yellow: relay module IN (jumper on H)
static const int PIN_IR = 12;         // built-in IR LED (strapping pin: only driven after boot)
// Z906 remote POWER button, NEC, sent MSB first (same value as IRremoteESP8266 sendNEC).
static const uint32_t IR_POWER_CODE = 0x400501FE;

static const uint32_t BAUD = 57600;
static const char* AP_PASSWORD = "z906setup";

// ---- Globals ---------------------------------------------------------------
static HardwareSerial& ampSerial = Serial1;
static HardwareSerial& conSerial = Serial2;

// The relay core asks for an IR press from its own task; the ~70 ms
// transmission runs in loop() so serial relaying is never held up.
static volatile bool irRequest = false;

static z906::Link bridge(z906::Io{
    [](uint8_t b) { ampSerial.write(b); },
    [](uint8_t b) { conSerial.write(b); },
    [] { irRequest = true; },
});
static SemaphoreHandle_t linkMutex;

struct LinkLock {
  LinkLock() { xSemaphoreTake(linkMutex, portMAX_DELAY); }
  ~LinkLock() { xSemaphoreGive(linkMutex); }
};

static Preferences prefs;
static WebServer server(80);
static DNSServer dns;

// Saved configuration.
static String cfgSsid, cfgPass, cfgName;
static uint32_t cfgAutoOff = 30;
// USB mode: Wi-Fi off, controlled over USB serial by the mini PC service (pc/z906d.py).
// Link mode (saved):
//   auto: USB while a controller (mini PC) is talking over USB, Wi-Fi otherwise.
//   usb:  USB only, Wi-Fi always off.   wifi: Wi-Fi always on.
enum LinkMode : uint8_t { MODE_AUTO = 0, MODE_USB = 1, MODE_WIFI = 2 };
static LinkMode cfgMode = MODE_AUTO;
static bool wifiOn = false;            // radio, web server and mDNS running
// Serial line errors (framing/parity/break) per port, and buffer overflows:
// noise on the wires to the amp or console shows up here.
static volatile uint32_t ampLineErrors = 0, conLineErrors = 0, serialOverflows = 0;
static bool wifiInitDone = false;
static uint32_t lastUsbCmdMs = 0;      // last command received over USB
static uint32_t usbCmdCount = 0;       // commands since the USB link (re)appeared
static uint32_t wifiForcedUntil = 0;   // keep Wi-Fi on (setup network) even with USB
static const uint32_t USB_BOOT_WAIT = 8000;   // after boot, wait this long for USB before Wi-Fi
static const uint32_t USB_TIMEOUT = 15000;    // controller polls every second
static const uint32_t USB_MIN_CMDS = 2;       // a real controller, not line noise
static bool usbLinkActive() {
  return usbCmdCount >= USB_MIN_CMDS && lastUsbCmdMs && millis() - lastUsbCmdMs < USB_TIMEOUT;
}
static void openSetupNetworkNow();
static const char* modeName(LinkMode m) {
  return m == MODE_USB ? "usb" : m == MODE_WIFI ? "wifi" : "auto";
}
static bool cfgIr = true;
static bool cfgStandbyLed = true;
// Bluetooth receiver relay: on while the speakers are on and this input is
// selected (1-6). 0 = never.
static uint8_t cfgRelayInput = 0;
static bool relayOn = false;  // dim green while everything is off (false: LED off)  // remote on/off via the console's IR receiver

// Wi-Fi.
static z906::WifiPolicy wifiPolicy;
static String deviceId;   // last 6 hex digits of the MAC, e.g. "A1B2C3"
static String apSsid;     // "Z906-Setup-B2C3"
static bool apActive = false;
static String pendSsid, pendPass, pendName;
static volatile uint32_t gotIpCount = 0;
static volatile uint32_t disconnectCount = 0;
static volatile int lastDisconnectReason = 0;
static bool restartPending = false;
static uint32_t restartAt = 0;

// ---- Infrared (Z906 remote codes to the console's IR window) -------------------
// IR output on the RMT: hardware timing, so the relay task can't disturb it.
// 1 tick = 1 us; the RMT adds the 38 kHz carrier during "1" levels.
// Note: in Arduino-ESP32 3.x rmtSetCarrier's carrier_level=true means
// *active low* (it maps to polarity_active_low), so it must be false here.
static int irReady = -1;  // -1 not tried, 0 failed, 1 ok

static bool irInit() {
  if (irReady < 0) {
    irReady = rmtInit(PIN_IR, RMT_TX_MODE, RMT_MEM_NUM_BLOCKS_1, 1000000) &&
              rmtSetCarrier(PIN_IR, true, false, 38000, 0.5f);
  }
  return irReady == 1;
}

static void sendIrNec(uint32_t code) {
  if (!irInit()) return;
  rmt_data_t f[34];
  f[0] = {9000, 1, 4500, 0};  // leader
  for (int i = 0; i < 32; i++) {
    const bool one = (code >> (31 - i)) & 1;  // MSB first, like IRremoteESP8266 sendNEC
    f[1 + i] = {560, 1, uint16_t(one ? 1690 : 560), 0};
  }
  f[33] = {560, 1, 560, 0};  // stop bit
  rmtWrite(PIN_IR, f, RMT_SYMBOLS_OF(f), 200);
}

// For finding the LED with a phone camera: ~3 s of blinking that no IR
// receiver decodes as a command.
static void irBlink() {
  if (!irInit()) return;
  rmt_data_t f[60];
  for (auto& x : f) x = {25000, 1, 25000, 0};
  rmtWrite(PIN_IR, f, RMT_SYMBOLS_OF(f), 4000);
}

static volatile bool irBlinkRequest = false;

// ---- Bluetooth receiver relay (G26) --------------------------------------------
// Switches on 1 s after the chosen input is selected with the speakers on, and
// off 3 s after that stops being true: stepping through the inputs on the
// console doesn't make the relay click on and off.
static void relayTick() {
  static uint32_t since = 0;
  static bool lastWant = false;
  bool want = false;
  if (cfgRelayInput) {
    LinkLock lock;
    const z906::State& st = bridge.state();
    want = bridge.power() && st.statusValid && st.input == cfgRelayInput;
  }
  const uint32_t now = millis();
  if (want != lastWant) {
    lastWant = want;
    since = now;
  }
  if (want != relayOn && now - since >= (want ? 1000u : 3000u)) {
    relayOn = want;
    digitalWrite(PIN_RELAY, relayOn ? HIGH : LOW);
  }
  if (!cfgRelayInput && relayOn) {  // setting switched off: off at once
    relayOn = false;
    digitalWrite(PIN_RELAY, LOW);
  }
}

static void handleIr() {
  if (irBlinkRequest) {
    irBlinkRequest = false;
    irBlink();
  }
  if (!irRequest) return;
  irRequest = false;
  sendIrNec(IR_POWER_CODE);
}

// ---- Relay task --------------------------------------------------------------
static void setAmpEnable(bool on) {
  static int last = -1;
  if (last == int(on)) return;
  last = on;
  if (on) {
    digitalWrite(PIN_AMP_EN, LOW);
    pinMode(PIN_AMP_EN, OUTPUT);  // pull pin 15 low
  } else {
    pinMode(PIN_AMP_EN, INPUT);   // release: amp's pull-up takes it high
  }
}

static void relayTask(void*) {
  for (;;) {
    {
      LinkLock lock;
      const uint32_t now = millis();
      while (ampSerial.available()) bridge.onAmpByte(uint8_t(ampSerial.read()), now);
      while (conSerial.available()) bridge.onConsoleByte(uint8_t(conSerial.read()), now);
      bridge.setConsoleActive(digitalRead(PIN_CON_EN) == LOW, now);
      bridge.tick(now);
      setAmpEnable(bridge.ampEnable());
    }
    vTaskDelay(1);
  }
}

// ---- Config ----------------------------------------------------------------
static void loadConfig() {
  prefs.begin("z906", true);
  cfgSsid = prefs.getString("ssid", "");
  cfgPass = prefs.getString("pass", "");
  cfgName = prefs.getString("name", "z906");
  cfgAutoOff = prefs.getUInt("autooff", 30);
  // 1.3.x stored "usb" (true = USB only). From 1.4.0 the default is auto.
  cfgMode = static_cast<LinkMode>(prefs.getUChar("mode", MODE_AUTO));
  if (cfgMode > MODE_WIFI) cfgMode = MODE_AUTO;
  cfgIr = prefs.getBool("ir", true);
  cfgStandbyLed = prefs.getBool("sbled", true);
  cfgRelayInput = prefs.getUChar("relayin", 0);
  if (cfgRelayInput > 6) cfgRelayInput = 0;
  prefs.end();
}

static void saveConfig() {
  prefs.begin("z906", false);
  prefs.putString("ssid", cfgSsid);
  prefs.putString("pass", cfgPass);
  prefs.remove("token");  // API keys were removed in 1.2.0
  prefs.putString("name", cfgName);
  prefs.putUInt("autooff", cfgAutoOff);
  prefs.remove("usb");
  prefs.putUChar("mode", cfgMode);
  prefs.putBool("ir", cfgIr);
  prefs.putBool("sbled", cfgStandbyLed);
  prefs.putUChar("relayin", cfgRelayInput);
  prefs.end();
}

static void factoryReset() {
  prefs.begin("z906", false);
  prefs.clear();
  prefs.end();
  restartPending = true;
  restartAt = millis() + 800;
}

// Host names must be lowercase letters, digits and dashes.
static String sanitizeName(String n) {
  n.toLowerCase();
  String out;
  for (char c : n) {
    if (isalnum(static_cast<unsigned char>(c))) out += c;
    else if ((c == '-' || c == ' ' || c == '_') && out.length() && !out.endsWith("-")) out += '-';
  }
  while (out.endsWith("-")) out.remove(out.length() - 1);
  if (out.length() > 24) out = out.substring(0, 24);
  return out.isEmpty() ? String("z906") : out;
}

// ---- JSON helpers ----------------------------------------------------------
static String jsonEscape(const String& s) {
  String o;
  o.reserve(s.length() + 4);
  for (char c : s) {
    switch (c) {
      case '"': o += "\\\""; break;
      case '\\': o += "\\\\"; break;
      case '\n': o += "\\n"; break;
      case '\r': o += "\\r"; break;
      case '\t': o += "\\t"; break;
      default:
        if (static_cast<unsigned char>(c) < 0x20) {
          char b[8];
          snprintf(b, sizeof b, "\\u%04x", c);
          o += b;
        } else {
          o += c;
        }
    }
  }
  return o;
}

static const char* decodeName(uint8_t d) {
  switch (d) {
    case 0x17: return "5.1";
    case 0x18: return "no signal";
    case 0x19: return "4.1";
    case 0x1A: return "3.1";
    case 0x1B: return "2.1";
    case 0x1C: return "2.0";
    case 0x1D: return "signal";
    case 0x1E: return "2.0 (5.1 levels)";
  }
  return "unknown";
}

static String stateJson() {
  z906::State s;
  bool power, console, remote, pending, busy, powerPending, ampFault;
  uint32_t autoOff;
  {
    LinkLock lock;
    s = bridge.state();
    power = bridge.power();
    console = bridge.consoleActive();
    remote = bridge.remoteSession();
    pending = bridge.consoleStandbyPending();
    busy = bridge.busy();
    powerPending = bridge.powerPending();
    ampFault = bridge.ampFault();
    autoOff = bridge.autoOffMinutes();
  }
  char buf[960];
  snprintf(buf, sizeof buf,
           "{\"power\":%s,\"console\":%s,\"remote\":%s,\"standbyPending\":%s,"
           "\"busy\":%s,\"powerPending\":%s,\"ampFault\":%s,\"ir\":%s,\"amp\":%s,\"valid\":%s,\"volume\":%u,\"sub\":%u,"
           "\"center\":%u,\"rear\":%u,\"input\":%u,\"mute\":%s,\"effect\":%u,"
           "\"effects\":[%u,%u,%u,%u,%u,%u],\"decode\":\"%s\",\"autoStandby\":%s,"
           "\"idle\":%lu,\"temps\":[%d,%d,%d],\"inputLevel\":%lu,\"autoOff\":%lu,\"standbyLed\":%s,\"relay\":%s,\"relayInput\":%u,"
           "\"rssi\":%d,\"uptime\":%lu,\"lineErrors\":[%lu,%lu,%lu],\"id\":\"%s\",\"name\":\"%s\",\"version\":\"" FW_VERSION "\"}",
           power ? "true" : "false", console ? "true" : "false",
           remote ? "true" : "false", pending ? "true" : "false",
           busy ? "true" : "false", powerPending ? "true" : "false", ampFault ? "true" : "false",
           cfgIr ? "true" : "false", s.ampResponding ? "true" : "false",
           s.statusValid ? "true" : "false", s.volume, s.sub, s.center, s.rear,
           s.input, s.mute ? "true" : "false", s.effects[s.input], s.effects[1],
           s.effects[2], s.effects[3], s.effects[4], s.effects[5], s.effects[6],
           decodeName(s.decode), s.autoStandby ? "true" : "false",
           (unsigned long)s.idleSeconds, s.temps[0], s.temps[1], s.temps[2],
           (unsigned long)s.inputLevel, (unsigned long)autoOff, cfgStandbyLed ? "true" : "false", relayOn ? "true" : "false", (unsigned)cfgRelayInput,
           WiFi.isConnected() ? WiFi.RSSI() : 0, (unsigned long)(millis() / 1000),
           (unsigned long)ampLineErrors, (unsigned long)conLineErrors, (unsigned long)serialOverflows,
           deviceId.c_str(), jsonEscape(cfgName).c_str());
  return String(buf);
}

static String infoJson() {
  String j = "{\"id\":\"" + deviceId + "\",\"mode\":\"" + modeName(cfgMode) +
             "\",\"link\":\"" + (usbLinkActive() ? "usb" : wifiOn ? "wifi" : "none") +
             "\",\"wifi\":" + (wifiOn ? "true" : "false") +
             ",\"name\":\"" + jsonEscape(cfgName) +
             "\",\"version\":\"" FW_VERSION "\",\"ssid\":\"" + jsonEscape(cfgSsid) +
             "\",\"connected\":" + (WiFi.isConnected() ? "true" : "false") +
             ",\"ip\":\"" + (WiFi.isConnected() ? WiFi.localIP().toString() : String("")) +
             "\",\"rssi\":" + String(WiFi.isConnected() ? WiFi.RSSI() : 0) +
             ",\"setupNetwork\":" + (apActive ? "true" : "false") +
             ",\"setupSsid\":\"" + apSsid + "\",\"mac\":\"" + WiFi.macAddress() + "\"}";
  return j;
}

// ---- HTTP helpers ------------------------------------------------------------
static bool viaSetupNetwork() {
  return apActive && server.client().localIP() == WiFi.softAPIP();
}


static void sendJson(const String& body, int code = 200) {
  server.sendHeader("Cache-Control", "no-store");
  server.send(code, "application/json", body);
}

static void sendState() { sendJson(stateJson()); }

static void badRequest(const char* msg) {
  sendJson(String("{\"error\":\"") + msg + "\"}", 400);
}

static bool argBool(const String& v) {
  return v == "1" || v == "on" || v == "true";
}

// ---- Speaker API ---------------------------------------------------------------
static void apiPower() {
  const String on = server.arg("on");
  {
    LinkLock lock;
    if (on == "toggle" || on.isEmpty()) bridge.togglePower();
    else if (argBool(on)) bridge.powerOn();
    else bridge.powerOff();
  }
  sendState();
}

static void apiLevel(char ch) {
  if (!server.hasArg("value") && !server.hasArg("delta")) return badRequest("value or delta required");
  {
    LinkLock lock;
    if (server.hasArg("value")) bridge.setLevel(ch, server.arg("value").toInt());
    else bridge.stepLevel(ch, server.arg("delta").toInt());
  }
  sendState();
}

static void applyHostname();

static void setupSpeakerApi() {
  server.on("/api/state", HTTP_GET, [] {
    sendState();
  });
  server.on("/api/power", apiPower);
  server.on("/api/volume", [] { apiLevel('v'); });
  server.on("/api/level", [] {
    const String ch = server.arg("ch");
    if (ch != "sub" && ch != "center" && ch != "rear") return badRequest("ch must be sub, center or rear");
    apiLevel(ch[0]);
  });
  server.on("/api/mute", [] {
    { LinkLock lock; bridge.setMute(argBool(server.arg("on"))); }
    sendState();
  });
  server.on("/api/input", [] {
    const int in = server.arg("value").toInt();
    if (in < 1 || in > 6) return badRequest("value must be 1..6");
    { LinkLock lock; bridge.selectInput(in); }
    sendState();
  });
  server.on("/api/effect", [] {
    const String v = server.arg("value");
    z906::Effect e;
    if (v == "3d") e = z906::EFFECT_3D;
    else if (v == "21") e = z906::EFFECT_21;
    else if (v == "41") e = z906::EFFECT_41;
    else if (v == "none") e = z906::EFFECT_NONE;
    else return badRequest("value must be 3d, 21, 41 or none");
    { LinkLock lock; bridge.selectEffect(e); }
    sendState();
  });
  server.on("/api/temp", [] {
    { LinkLock lock; bridge.requestTemperature(); bridge.requestInputLevel(); }
    sendState();
  });
  server.on("/api/raw", [] {
    const long b = strtol(server.arg("hex").c_str(), nullptr, 16);
    if (b < 0 || b > 0xFF) return badRequest("hex must be 00..FF");
    { LinkLock lock; bridge.sendRaw(uint8_t(b)); }
    sendState();
  });
  server.on("/api/config", [] {
    if (server.method() == HTTP_POST) {
      if (server.hasArg("relayInput")) {
        cfgRelayInput = constrain(server.arg("relayInput").toInt(), 0, 6);
        saveConfig();
      }
      if (server.hasArg("standbyLed")) {
        cfgStandbyLed = argBool(server.arg("standbyLed"));
        saveConfig();
      }
      if (server.hasArg("autoOff")) {
        cfgAutoOff = constrain(server.arg("autoOff").toInt(), 0, 1440);
        LinkLock lock;
        bridge.setAutoOffMinutes(cfgAutoOff);
      }
      if (server.hasArg("name") && server.arg("name").length() > 0) {
        const String n = sanitizeName(server.arg("name"));
        if (n != cfgName) {
          cfgName = n;
          applyHostname();
        }
      }
      saveConfig();
    }
    sendState();
  });
}

// ---- Wi-Fi API -------------------------------------------------------------------
static void apiScan() {
  int n = WiFi.scanComplete();
  if (server.arg("refresh") == "1" && n != WIFI_SCAN_RUNNING) {
    WiFi.scanDelete();
    n = WIFI_SCAN_FAILED;
  }
  if (n == WIFI_SCAN_RUNNING) return sendJson("{\"scanning\":true,\"networks\":[]}");
  if (n < 0) {
    WiFi.scanNetworks(true /*async*/, false /*hidden*/);
    return sendJson("{\"scanning\":true,\"networks\":[]}");
  }
  // Strongest entry per network name, strongest first.
  struct Net { String ssid; int rssi; bool secure; };
  std::vector<Net> nets;
  for (int i = 0; i < n; i++) {
    const String ssid = WiFi.SSID(i);
    if (ssid.isEmpty() || ssid == apSsid) continue;
    const int rssi = WiFi.RSSI(i);
    const bool secure = WiFi.encryptionType(i) != WIFI_AUTH_OPEN;
    auto it = std::find_if(nets.begin(), nets.end(), [&](const Net& x) { return x.ssid == ssid; });
    if (it == nets.end()) nets.push_back({ssid, rssi, secure});
    else if (rssi > it->rssi) it->rssi = rssi;
  }
  std::sort(nets.begin(), nets.end(), [](const Net& a, const Net& b) { return a.rssi > b.rssi; });
  String j = "{\"scanning\":false,\"networks\":[";
  for (size_t i = 0; i < nets.size() && i < 30; i++) {
    if (i) j += ',';
    j += "{\"ssid\":\"" + jsonEscape(nets[i].ssid) + "\",\"rssi\":" + String(nets[i].rssi) +
         ",\"secure\":" + (nets[i].secure ? "true" : "false") + "}";
  }
  j += "]}";
  sendJson(j);
}

static void apiProvision() {
  const String ssid = server.arg("ssid");
  const String pass = server.arg("pass");
  if (ssid.isEmpty() || ssid.length() > 32) return badRequest("ssid must be 1-32 characters");
  if (pass.length() > 0 && (pass.length() < 8 || pass.length() > 64))
    return badRequest("Wi-Fi passwords are 8-63 characters (or empty for an open network)");
  pendSsid = ssid;
  pendPass = pass;
  pendName = server.hasArg("name") ? sanitizeName(server.arg("name")) : "";
  wifiPolicy.startProvisioning(millis());
  sendJson("{\"ok\":true,\"id\":\"" + deviceId + "\"}");
}

static void apiProvisionStatus() {
  const char* st = "idle";
  switch (wifiPolicy.provState()) {
    case z906::WifiPolicy::Prov::CONNECTING: st = "connecting"; break;
    case z906::WifiPolicy::Prov::SUCCESS: st = "success"; break;
    case z906::WifiPolicy::Prov::FAILED: st = "failed"; break;
    default: break;
  }
  const bool ok = wifiPolicy.provState() == z906::WifiPolicy::Prov::SUCCESS;
  sendJson(String("{\"state\":\"") + st + "\",\"ssid\":\"" + jsonEscape(pendSsid) +
           "\",\"reason\":\"" + jsonEscape(wifiPolicy.provReason()) + "\",\"ip\":\"" +
           (ok && WiFi.isConnected() ? WiFi.localIP().toString() : String("")) +
           "\",\"id\":\"" + deviceId + "\",\"hostname\":\"" + cfgName + ".local\"}");
}

static void setupWifiApi() {
  server.on("/api/info", HTTP_GET, [] { sendJson(infoJson()); });
  server.on("/api/wifi/scan", HTTP_GET, apiScan);
  server.on("/api/provision", HTTP_POST, apiProvision);
  server.on("/api/provision/status", HTTP_GET, apiProvisionStatus);
  // Open the setup network for 10 minutes (keeps the current Wi-Fi).
  auto setupMode = [] {
    wifiPolicy.openSetupNetwork(millis());
    sendJson("{\"ok\":true,\"setupSsid\":\"" + apSsid + "\"}");
  };
  server.on("/api/wifi/setup", HTTP_POST, setupMode);
  server.on("/api/wifi/reset", HTTP_POST, setupMode);  // v1.0 name
  server.on("/api/factory-reset", HTTP_POST, [] {
    sendJson("{\"ok\":true}");
    factoryReset();
  });
}

// ---- Firmware update from the browser (http://<bridge>/update) ----------------------
static String updateError;

static void setupFirmwareUpdate() {
  server.on("/update", HTTP_GET, [] { server.send_P(200, "text/html", UPDATE_UI); });
  server.on(
      "/update", HTTP_POST,
      [] {
        const bool ok = !Update.hasError() && updateError.isEmpty();
        sendJson(ok ? String("{\"ok\":true}")
                    : "{\"ok\":false,\"error\":\"" + jsonEscape(updateError) + "\"}",
                 ok ? 200 : 500);
        if (ok) {
          restartPending = true;
          restartAt = millis() + 1000;
        }
      },
      [] {
        HTTPUpload& up = server.upload();
        if (up.status == UPLOAD_FILE_START) {
          updateError = "";
          Serial.printf("Firmware update: %s\n", up.filename.c_str());
          if (!Update.begin(UPDATE_SIZE_UNKNOWN, U_FLASH)) updateError = Update.errorString();
        } else if (up.status == UPLOAD_FILE_WRITE) {
          if (updateError.isEmpty() && Update.write(up.buf, up.currentSize) != up.currentSize)
            updateError = Update.errorString();
        } else if (up.status == UPLOAD_FILE_END) {
          if (updateError.isEmpty() && !Update.end(true)) updateError = Update.errorString();
        } else if (up.status == UPLOAD_FILE_ABORTED) {
          Update.abort();
          updateError = "upload aborted";
        }
      });
}

// ---- Pages -------------------------------------------------------------------------
static void setupPages() {
  server.on("/", HTTP_GET, [] {
    // On the setup network (and not yet configured) show the setup page.
    if (viaSetupNetwork() && !WiFi.isConnected()) server.send_P(200, "text/html", SETUP_UI);
    else server.send_P(200, "text/html", WEB_UI);
  });
  server.on("/control", HTTP_GET, [] { server.send_P(200, "text/html", WEB_UI); });
  server.on("/setup", HTTP_GET, [] { server.send_P(200, "text/html", SETUP_UI); });
  server.onNotFound([] {
    if (viaSetupNetwork() && !server.uri().startsWith("/api/")) {
      // Captive portal: any page on the setup network opens the setup page.
      server.sendHeader("Location", String("http://") + WiFi.softAPIP().toString() + "/setup");
      server.send(302);
      return;
    }
    sendJson("{\"error\":\"not found\"}", 404);
  });
}

// ---- Wi-Fi ---------------------------------------------------------------------------
static void onWifiEvent(arduino_event_id_t event, arduino_event_info_t info) {
  switch (event) {
    case ARDUINO_EVENT_WIFI_STA_GOT_IP:
      gotIpCount = gotIpCount + 1;
      break;
    case ARDUINO_EVENT_WIFI_STA_DISCONNECTED:
      lastDisconnectReason = info.wifi_sta_disconnected.reason;
      disconnectCount = disconnectCount + 1;
      break;
    default:
      break;
  }
}

static void setAp(bool on) {
  if (on == apActive) return;
  apActive = on;
  if (on) {
    WiFi.mode(WIFI_AP_STA);
    WiFi.softAP(apSsid.c_str(), AP_PASSWORD);
    dns.start(53, "*", WiFi.softAPIP());
    Serial.printf("Setup network on: %s (password %s), http://%s/\n", apSsid.c_str(),
                  AP_PASSWORD, WiFi.softAPIP().toString().c_str());
  } else {
    dns.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_STA);
    Serial.println("Setup network off");
  }
}

static void wifiTick() {
  static uint32_t last = 0;
  const uint32_t now = millis();
  if (now - last < 100) return;
  last = now;

  z906::WifiPolicy::Inputs in;
  in.now = now;
  in.hasSavedNetwork = !cfgSsid.isEmpty();
  in.staConnected = WiFi.isConnected();
  in.gotIpCount = gotIpCount;
  in.apStations = apActive ? WiFi.softAPgetStationNum() : 0;
  in.lastDisconnectReason = lastDisconnectReason;
  in.disconnectCount = disconnectCount;

  const auto a = wifiPolicy.update(in);
  setAp(a.apOn);
  WiFi.setAutoReconnect(a.autoReconnect);
  if (a.connectPending) {
    Serial.printf("Trying network '%s'\n", pendSsid.c_str());
    WiFi.disconnect(false, false);
    WiFi.begin(pendSsid.c_str(), pendPass.c_str());
  } else if (a.connectSaved && !cfgSsid.isEmpty()) {
    WiFi.begin(cfgSsid.c_str(), cfgPass.c_str());
  }
  if (a.savePending) {
    Serial.printf("Joined '%s' as %s\n", pendSsid.c_str(), WiFi.localIP().toString().c_str());
    cfgSsid = pendSsid;
    cfgPass = pendPass;
    if (pendName.length() && pendName != cfgName) {
      cfgName = pendName;
      applyHostname();
    }
    saveConfig();
  }
}

static void applyHostname() {
  MDNS.end();
  if (MDNS.begin(cfgName.c_str())) {
    MDNS.setInstanceName(String("Z906 ") + deviceId);
    MDNS.addService("http", "tcp", 80);
    MDNS.addService("z906", "tcp", 80);
    MDNS.addServiceTxt("z906", "tcp", "id", deviceId);
    MDNS.addServiceTxt("z906", "tcp", "version", FW_VERSION);
    MDNS.enableArduino(3232, true);
  }
}

// ---- LED & button ----------------------------------------------------------
static void updateLed() {
  static uint32_t last = 0;
  const uint32_t now = millis();
  if (now - last < 100) return;
  last = now;
  const bool blink = (now / 500) % 2;
  bool power, fault;
  {
    LinkLock lock;
    power = bridge.power();
    fault = bridge.ampFault();
  }
  uint8_t r = 0, g = 0, b = 0;
  // Purple only while the setup network is the way in: once the home Wi-Fi
  // works again it closes by itself, so show the normal state meanwhile.
  if (apActive && !WiFi.isConnected()) { r = blink ? 20 : 0; b = blink ? 20 : 0; }  // purple blink: setup
  else if (fault) { r = blink ? 25 : 0; }                                           // red blink: amp should answer, doesn't
  else if (wifiOn && !usbLinkActive() && !WiFi.isConnected()) { r = 25; g = 8; }   // orange: no Wi-Fi
  else if (power) { g = 20; }                                                       // green: on
  else if (cfgStandbyLed) { g = 2; }                                                // faint green: standby, all fine
  rgbLedWrite(PIN_LED, r, g, b);
}

// Short press: power. Hold 5 s: open the setup network. Hold 15 s: factory reset.
static void handleButton() {
  static uint32_t pressedAt = 0;
  static bool wasDown = false;
  const bool down = digitalRead(PIN_BUTTON) == LOW;
  const uint32_t now = millis();
  if (down && !wasDown) pressedAt = now;
  const uint32_t held = now - pressedAt;
  if (down && held > 15000) {
    rgbLedWrite(PIN_LED, 30, 30, 30);
    factoryReset();
    while (digitalRead(PIN_BUTTON) == LOW) delay(10);
  }
  if (down && held > 5000) rgbLedWrite(PIN_LED, 20, 0, 20);  // feedback while holding
  if (!down && wasDown) {
    if (held > 30 && held < 1000) {
      LinkLock lock;
      bridge.togglePower();
    } else if (held >= 5000 && held <= 15000) {
      // Setup network for 10 min, even while USB is in use. USB-only mode
      // goes back to auto, so Wi-Fi is available again afterwards.
      if (cfgMode == MODE_USB) {
        cfgMode = MODE_AUTO;
        saveConfig();
      }
      openSetupNetworkNow();
    }
  }
  wasDown = down;
}

// ---- USB serial commands ------------------------------------------------------
// One command per line; every command gets exactly one JSON line back, so the
// controller on the mini PC can match replies to commands. Other output (boot
// messages) never starts with '{'.
//   state | info | on | off | toggle | vol N|+N|-N | level sub|center|rear N|+N|-N
//   mute on|off | input 1-6 | effect 3d|21|41|none | temp | autooff MIN
//   name NAME | raw HEX | mode usb|wifi | reboot | setup (Wi-Fi mode only)
static void replyError(const char* msg) {
  Serial.print("{\"error\":\"");
  Serial.print(msg);
  Serial.println("\"}");
}

static bool isStep(const String& v) { return v.startsWith("+") || v.startsWith("-"); }

static void handleUsbCommand(String line) {
  line.trim();
  if (line.isEmpty()) return;
  // A controller is talking to us over USB.
  const uint32_t now = millis();
  if (!lastUsbCmdMs || now - lastUsbCmdMs >= USB_TIMEOUT) usbCmdCount = 0;
  lastUsbCmdMs = now ? now : 1;
  if (usbCmdCount < 1000000) usbCmdCount++;
  const int sp = line.indexOf(' ');
  String cmd = sp < 0 ? line : line.substring(0, sp);
  String arg = sp < 0 ? "" : line.substring(sp + 1);
  cmd.toLowerCase();
  arg.trim();
  const String argLower = [&] { String a = arg; a.toLowerCase(); return a; }();

  if (cmd == "info") { Serial.println(infoJson()); return; }
  if (cmd == "reboot") {
    Serial.println("{\"ok\":true}");
    restartPending = true;
    restartAt = millis() + 300;
    return;
  }
  if (cmd == "mode") {
    // Applied live by modeTick(), no restart: a restart would briefly cut the amp.
    if (argLower == "auto") cfgMode = MODE_AUTO;
    else if (argLower == "usb") cfgMode = MODE_USB;
    else if (argLower == "wifi") cfgMode = MODE_WIFI;
    else return replyError("mode must be auto, usb or wifi");
    saveConfig();
    Serial.println(infoJson());
    return;
  }
  if (cmd == "name") {
    if (arg.isEmpty()) return replyError("name required");
    cfgName = sanitizeName(arg);
    saveConfig();
    if (wifiOn) applyHostname();
    Serial.println(infoJson());
    return;
  }
  if (cmd == "ir") {
    // ir on|off: use IR for remote power (saved). ir test: one POWER press, nothing else.
    if (argLower == "test" || argLower == "blink") {
      // Runs in loop(), so send right here and report the result.
      if (argLower == "test") sendIrNec(IR_POWER_CODE); else irBlink();
      Serial.printf("{\"ok\":%s,\"ir\":\"%s\"}\n", irReady == 1 ? "true" : "false",
                    irReady == 1 ? (argLower == "test" ? "power code sent" : "blinked") : "IR init failed");
      return;
    }
    if (argLower != "on" && argLower != "off") return replyError("ir on|off|test|blink");
    cfgIr = argLower == "on";
    saveConfig();
    {
      LinkLock lock;
      bridge.setIrEnabled(cfgIr);
    }
    Serial.println(stateJson());
    return;
  }
  if (cmd == "relay") {
    // relay N: switch the Bluetooth receiver relay with input N (1-6), 0 = never (saved).
    const int n = arg.toInt();
    if (arg.isEmpty() || n < 0 || n > 6) return replyError("relay 0-6 (0 = off)");
    cfgRelayInput = n;
    saveConfig();
    Serial.println(stateJson());
    return;
  }
  if (cmd == "led") {
    // led on|off: faint green while everything is off, or LED off in standby (saved).
    if (argLower != "on" && argLower != "off") return replyError("led on|off");
    cfgStandbyLed = argLower == "on";
    saveConfig();
    Serial.println(stateJson());
    return;
  }
  if (cmd == "setup") {
    if (cfgMode == MODE_USB) return replyError("setup network is not available in usb mode");
    openSetupNetworkNow();
    Serial.println(infoJson());
    return;
  }
  {
    LinkLock lock;
    if (cmd == "state") {
    } else if (cmd == "on") {
      bridge.powerOn();
    } else if (cmd == "off") {
      bridge.powerOff();
    } else if (cmd == "toggle") {
      bridge.togglePower();
    } else if (cmd == "vol") {
      if (arg.isEmpty()) return replyError("vol needs a value");
      isStep(arg) ? bridge.stepVolume(arg.toInt()) : bridge.setVolume(arg.toInt());
    } else if (cmd == "level") {
      const int sp2 = argLower.indexOf(' ');
      const String ch = sp2 < 0 ? argLower : argLower.substring(0, sp2);
      const String v = sp2 < 0 ? "" : argLower.substring(sp2 + 1);
      if ((ch != "sub" && ch != "center" && ch != "rear") || v.isEmpty())
        return replyError("level sub|center|rear VALUE");
      isStep(v) ? bridge.stepLevel(ch[0], v.toInt()) : bridge.setLevel(ch[0], v.toInt());
    } else if (cmd == "mute") {
      bridge.setMute(argBool(argLower));
    } else if (cmd == "input") {
      const int in = arg.toInt();
      if (in < 1 || in > 6) return replyError("input must be 1..6");
      bridge.selectInput(in);
    } else if (cmd == "effect") {
      if (argLower == "3d") bridge.selectEffect(z906::EFFECT_3D);
      else if (argLower == "21") bridge.selectEffect(z906::EFFECT_21);
      else if (argLower == "41") bridge.selectEffect(z906::EFFECT_41);
      else if (argLower == "none") bridge.selectEffect(z906::EFFECT_NONE);
      else return replyError("effect must be 3d, 21, 41 or none");
    } else if (cmd == "temp") {
      bridge.requestTemperature();
      bridge.requestInputLevel();
    } else if (cmd == "autooff") {
      cfgAutoOff = constrain(arg.toInt(), 0, 1440);
      bridge.setAutoOffMinutes(cfgAutoOff);
    } else if (cmd == "raw") {
      const long b = strtol(arg.c_str(), nullptr, 16);
      if (arg.isEmpty() || b < 0 || b > 0xFF) return replyError("raw needs a hex byte");
      bridge.sendRaw(uint8_t(b));
    } else {
      return replyError("unknown command");
    }
  }
  if (cmd == "autooff") saveConfig();
  Serial.println(stateJson());
}

static void handleUsbSerial() {
  static String line;
  while (Serial.available()) {
    const char c = char(Serial.read());
    if (c == '\n' || c == '\r') { handleUsbCommand(line); line = ""; }
    else if (line.length() < 128) line += c;
  }
}

// ---- Link mode: Wi-Fi on/off at runtime --------------------------------------
static void startWifi() {
  if (wifiOn) return;
  if (!wifiInitDone) {
    WiFi.persistent(false);
    WiFi.onEvent(onWifiEvent);
    setupPages();
    setupSpeakerApi();
    setupWifiApi();
    setupFirmwareUpdate();
    ArduinoOTA.setPassword("z906");
    ArduinoOTA.setMdnsEnabled(false);  // mDNS is managed in applyHostname()
    wifiInitDone = true;
  }
  wifiPolicy = z906::WifiPolicy();  // fresh state machine
  apActive = false;
  WiFi.setHostname(cfgName.c_str());
  WiFi.mode(WIFI_STA);
  // No modem sleep: with it the radio only wakes at the router's beacon
  // interval, which adds up to ~1 s to every request from the app.
  WiFi.setSleep(false);
  server.begin();
  ArduinoOTA.setHostname(cfgName.c_str());
  ArduinoOTA.begin();
  applyHostname();
  wifiOn = true;
  Serial.println("Wi-Fi on");
}

static void stopWifi() {
  if (!wifiOn) return;
  wifiOn = false;
  if (apActive) {
    dns.stop();
    apActive = false;
  }
  server.stop();
  ArduinoOTA.end();
  MDNS.end();
  WiFi.disconnect(true, false);
  WiFi.mode(WIFI_OFF);
  Serial.println("Wi-Fi off (controller on USB)");
}

static void openSetupNetworkNow() {
  wifiForcedUntil = millis() + z906::WifiPolicy::FORCED_AP_TIME;
  startWifi();
  wifiPolicy.openSetupNetwork(millis());
}

static void modeTick() {
  const uint32_t now = millis();
  const bool forced = wifiForcedUntil && static_cast<int32_t>(wifiForcedUntil - now) > 0;
  if (!forced) wifiForcedUntil = 0;
  bool want;
  switch (cfgMode) {
    case MODE_USB:  want = false; break;
    case MODE_WIFI: want = true; break;
    default:
      // Auto: Wi-Fi off while a controller talks over USB; on otherwise, once
      // a controller has had a few seconds to show up after boot.
      want = !usbLinkActive() && now > USB_BOOT_WAIT;
      break;
  }
  if (forced) want = true;
  if (want) startWifi(); else stopWifi();
}

// ---- Setup / loop ----------------------------------------------------------
void setup() {
  Serial.begin(115200);
  pinMode(PIN_AMP_EN, INPUT);          // released until the link decides
  digitalWrite(PIN_RELAY, LOW);        // relay (BT receiver) off until decided
  pinMode(PIN_RELAY, OUTPUT);
  pinMode(PIN_CON_EN, INPUT_PULLUP);
  pinMode(PIN_BUTTON, INPUT);
  rgbLedWrite(PIN_LED, 0, 0, 10);

  ampSerial.setRxBufferSize(1024);
  conSerial.setRxBufferSize(1024);
  ampSerial.begin(BAUD, SERIAL_8O1, PIN_AMP_RX, PIN_AMP_TX);
  conSerial.begin(BAUD, SERIAL_8O1, PIN_CON_RX, PIN_CON_TX);
  ampSerial.onReceiveError([](hardwareSerial_error_t e) {
    if (e == UART_FIFO_OVF_ERROR || e == UART_BUFFER_FULL_ERROR) serialOverflows++;
    else if (e != UART_NO_ERROR) ampLineErrors++;
  });
  conSerial.onReceiveError([](hardwareSerial_error_t e) {
    if (e == UART_FIFO_OVF_ERROR || e == UART_BUFFER_FULL_ERROR) serialOverflows++;
    else if (e != UART_NO_ERROR) conLineErrors++;
  });

  loadConfig();
  bridge.setAutoOffMinutes(cfgAutoOff);
  bridge.setIrEnabled(cfgIr);

  // The relay runs on its own high-priority task, so it keeps working no
  // matter what Wi-Fi or the web server are doing.
  linkMutex = xSemaphoreCreateMutex();
  xTaskCreatePinnedToCore(relayTask, "z906relay", 6144, nullptr, 5, nullptr, 1);

  // Identity from the MAC address.
  // Factory MAC from eFuse: valid before the Wi-Fi driver has started.
  const uint64_t efuse = ESP.getEfuseMac();
  uint8_t mac[6];
  for (int i = 0; i < 6; i++) mac[i] = uint8_t(efuse >> (8 * i));
  char id[8];
  snprintf(id, sizeof id, "%02X%02X%02X", mac[3], mac[4], mac[5]);
  deviceId = id;
  apSsid = "Z906-Setup-" + deviceId.substring(2);

  // Radio starts off: modeTick() turns Wi-Fi on unless a controller shows up on
  // USB within a few seconds (auto mode), or right away in Wi-Fi mode.
  WiFi.mode(WIFI_OFF);
  Serial.printf("Z906 bridge %s, id %s, link mode %s, saved network '%s'\n", FW_VERSION,
                deviceId.c_str(), modeName(cfgMode), cfgSsid.c_str());
}

void loop() {
  modeTick();
  if (wifiOn) {
    wifiTick();
    if (apActive) dns.processNextRequest();
    ArduinoOTA.handle();
    server.handleClient();
  }
  handleIr();
  relayTick();
  handleButton();
  handleUsbSerial();
  updateLed();
  if (restartPending && static_cast<int32_t>(millis() - restartAt) >= 0) ESP.restart();
  delay(2);
}
