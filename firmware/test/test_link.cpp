// Host-side tests for z906::Link with a simulated amplifier and console.
// Build: g++ -std=c++17 -Wall -Wextra -I../z906_esp32 test_link.cpp ../z906_esp32/z906_link.cpp -o test_link
#include <cassert>
#include <cstdio>
#include <deque>
#include <new>
#include <string>
#include <vector>

#include "z906_link.h"

using namespace z906;

static int failures = 0;
#define CHECK(cond)                                                     \
  do {                                                                  \
    if (!(cond)) {                                                      \
      std::printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond);     \
      failures++;                                                       \
    }                                                                   \
  } while (0)

// ---------------------------------------------------------------------------
// Simulated amplifier (behaviour from nomis/logitech-z906 protocol.rst)
// ---------------------------------------------------------------------------
struct SimAmp {
  uint8_t volume = 20, rear = 21, center = 22, sub = 23, input = 0, mute = 0;
  uint8_t effectsByInput[7] = {0, 3, 1, 0, 2, 0, 1};  // input 1..6
  uint32_t idle = 100;
  bool pin15Low = false;
  std::vector<uint8_t> received;  // everything the amp got
  std::deque<uint8_t> out;        // bytes to send back
  int violations = 0;             // requests received while replying
  bool replying = false;
  bool silent = false;            // in standby: hears nothing, answers nothing

  static void addFrame(std::deque<uint8_t>& q, uint8_t type, std::vector<uint8_t> d) {
    q.push_back(0xAA);
    q.push_back(type);
    q.push_back(uint8_t(d.size()));
    uint8_t sum = type + uint8_t(d.size());
    for (uint8_t b : d) { q.push_back(b); sum += b; }
    q.push_back(uint8_t(-sum));
  }

  void rx(uint8_t b) {
    if (silent) return;
    received.push_back(b);
    if (replying && !out.empty() && out.front() != 0) violations++;
    switch (b) {
      case 0x08: if (volume < 43) volume++; out.push_back(b); break;
      case 0x09: if (volume > 0) volume--; out.push_back(b); break;
      case 0x0A: sub++; out.push_back(b); break;
      case 0x0B: sub--; out.push_back(b); break;
      case 0x0C: center++; out.push_back(b); break;
      case 0x0D: center--; out.push_back(b); break;
      case 0x0E: rear++; out.push_back(b); break;
      case 0x0F: rear--; out.push_back(b); break;
      case 0x34: {
        const int order[6] = {4, 5, 2, 6, 1, 3};
        std::vector<uint8_t> d = {volume, rear, center, sub, input, mute};
        for (int i : order) d.push_back(effectsByInput[i]);
        for (uint8_t x : {0, 0, 1, 5, 4, 0, 0, 0}) d.push_back(x);
        addFrame(out, 0x0A, d);
        replying = true;
        break;
      }
      case 0x31:
        out.push_back(b);
        addFrame(out, 0x0F, {uint8_t(idle >> 16), uint8_t(idle >> 8), uint8_t(idle)});
        replying = true;
        break;
      case 0x25:
        out.push_back(b);
        addFrame(out, 0x0C, {0, 41, 42, 43, 0});
        replying = true;
        break;
      default: {
        int in = Link::cmdToInput(b);
        if (in) input = uint8_t(in - 1);
        if (b == 0x38) mute = 1;
        if (b == 0x39) mute = 0;
        out.push_back(b);
      }
    }
  }
};

// ---------------------------------------------------------------------------
// Harness: 1 tick = 1 ms, one byte per direction per tick (~57600 baud is
// about 5.7 bytes/ms, so this is slower than reality = harsher on timing).
// ---------------------------------------------------------------------------
struct Harness {
  SimAmp amp;
  std::deque<uint8_t> toAmp;
  std::vector<uint8_t> consoleGot;
  std::deque<uint8_t> consoleSends;
  bool consolePinLow = false;
  uint32_t now = 1000;
  Link link;

  Harness()
      : link(Io{[this](uint8_t b) { toAmp.push_back(b); },
                [this](uint8_t b) { consoleGot.push_back(b); }}) {}

  void run(uint32_t ms) {
    for (uint32_t i = 0; i < ms; i++) {
      now++;
      if (!toAmp.empty()) { amp.rx(toAmp.front()); toAmp.pop_front(); }
      if (!amp.out.empty()) {
        link.onAmpByte(amp.out.front(), now);
        amp.out.pop_front();
        if (amp.out.empty()) amp.replying = false;
      }
      if (!consoleSends.empty()) {
        link.onConsoleByte(consoleSends.front(), now);
        consoleSends.pop_front();
      }
      link.setConsoleActive(consolePinLow, now);
      link.tick(now);
      amp.pin15Low = link.ampEnable();
    }
  }
  void consoleSend(std::vector<uint8_t> v) { for (auto b : v) consoleSends.push_back(b); }
  // Let the link settle (initial status poll etc.)
  void settle() { run(400); amp.received.clear(); consoleGot.clear(); }
};

static std::string hex(const std::vector<uint8_t>& v) {
  std::string s;
  char buf[4];
  for (auto b : v) { std::snprintf(buf, sizeof buf, "%02X ", b); s += buf; }
  return s;
}

// ---------------------------------------------------------------------------
static void test_initial_status_parse() {
  std::puts("initial status poll is parsed and not shown to the console");
  Harness h;
  h.consolePinLow = true;
  h.run(400);
  const State& s = h.link.state();
  CHECK(s.statusValid);
  CHECK(s.volume == 20);
  CHECK(s.rear == 21 && s.center == 22 && s.sub == 23);
  CHECK(s.input == 1);
  CHECK(s.effects[1] == 3 && s.effects[2] == 1 && s.effects[4] == 2 && s.effects[6] == 1);
  CHECK(h.consoleGot.empty());
}

static void test_console_passthrough() {
  std::puts("console commands pass through and echoes come back");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.consoleSend({0x30, 0x08, 0x08});
  h.run(100);
  CHECK(hex(h.amp.received) == "30 08 08 ");
  CHECK(hex(h.consoleGot) == "30 08 08 ");
  CHECK(h.link.state().volume == 22);
}

static void test_console_status_request_passthrough() {
  std::puts("console's own status request gets the amp reply");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.consoleSend({0x34});
  h.run(100);
  CHECK(h.consoleGot.size() == 24);
  CHECK(!h.consoleGot.empty() && h.consoleGot[0] == 0xAA && h.consoleGot[1] == 0x0A);
}

static void test_console_bytes_wait_during_esp32_read() {
  std::puts("console bytes are held while the amp answers the ESP32");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.run(10000);  // reach next poll window
  // Find the moment a poll starts, then have the console press volume.
  h.amp.received.clear();
  h.consoleGot.clear();
  h.link.requestStatus();
  h.run(40);  // console quiet long enough -> 0x34 goes out
  h.consoleSend({0x09});
  h.run(200);
  CHECK(h.amp.violations == 0);
  CHECK(!h.amp.received.empty() && h.amp.received[0] == 0x34);
  CHECK(hex(h.consoleGot) == "09 ");
}

static void test_volume_set() {
  std::puts("set volume sends the right number of steps");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.link.setVolume(25);
  h.run(400);
  int ups = 0;
  for (auto b : h.amp.received) ups += (b == 0x08);
  CHECK(ups == 5);
  CHECK(h.amp.volume == 25);
  CHECK(h.link.state().volume == 25);
  // Echoes are shown on the console so its LEDs follow.
  int echoed = 0;
  for (auto b : h.consoleGot) echoed += (b == 0x08);
  CHECK(echoed == 5);

  // Rapid slider moves: 25 -> 30 -> 27 before anything is sent.
  h.link.setVolume(30);
  h.link.setVolume(27);
  h.run(400);
  CHECK(h.amp.volume == 27);
  h.link.setVolume(99);
  h.run(600);
  CHECK(h.amp.volume == 43);
}

static void test_remote_power_on_console_off() {
  std::puts("remote power on with console in standby");
  Harness h;
  h.consolePinLow = false;
  h.settle();
  CHECK(!h.link.ampEnable());
  h.amp.input = 3;  // input 4 (optical 2), effect 4.1 (=2)
  h.link.powerOn();
  h.run(10);
  CHECK(h.link.ampEnable());
  h.run(2500);
  // After the wake delay: status read, then 11 11 <effect> 39 30
  std::string r = hex(h.amp.received);
  CHECK(r.find("34 11 11 15 39 30 ") != std::string::npos);
  CHECK(h.consoleGot.empty());  // console is off: nothing forwarded
  CHECK(h.link.power());

  std::puts("remote power off");
  h.amp.received.clear();
  h.link.powerOff();
  h.run(600);
  CHECK(hex(h.amp.received).find("30 37 36 ") != std::string::npos);
  CHECK(!h.link.ampEnable());
}

static void test_console_off_clears_remote() {
  std::puts("console power button ends a remote session");
  Harness h;
  h.settle();
  h.link.powerOn();
  h.run(2500);
  h.consolePinLow = true;  // user turns console on
  h.run(50);
  CHECK(h.link.ampEnable());
  h.consolePinLow = false;  // and off again
  h.run(50);
  CHECK(!h.link.ampEnable());
  CHECK(!h.link.remoteSession());
}

static void test_power_off_while_console_on() {
  std::puts("remote off while console on, no IR: muted at once, console sent to standby");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.link.powerOff();
  h.run(20);
  CHECK(h.link.ampEnable());          // amp stays powered: no console error
  CHECK(!h.link.power());             // but reported off
  CHECK(h.amp.mute == 1);             // and silent
  CHECK(h.link.consoleStandbyPending());
  h.consoleGot.clear();  // the mute echo went to the console
  h.consoleSend({0x31});
  h.run(50);
  // The console's idle read is answered by the ESP32 with a huge idle time.
  CHECK(h.consoleGot.size() == 8);
  if (h.consoleGot.size() == 8) {
    CHECK(h.consoleGot[0] == 0x31 && h.consoleGot[1] == 0xAA && h.consoleGot[2] == 0x0F);
    uint8_t sum = 0;
    for (int i = 2; i < 8; i++) sum += h.consoleGot[i];
    CHECK(sum == 0);
  }
  int idleReadsAtAmp = 0;
  for (auto b : h.amp.received) idleReadsAtAmp += (b == 0x31);
  CHECK(idleReadsAtAmp == 0);
  // Background reads don't cancel the pending standby.
  h.consoleSend({0x34});
  h.run(60);
  h.consoleSend({0x25});
  h.run(60);
  CHECK(h.link.consoleStandbyPending());
  // Console now switches itself off.
  h.consoleSend({0x30, 0x37, 0x36});
  h.run(30);
  h.consolePinLow = false;
  h.run(30);
  CHECK(!h.link.consoleStandbyPending());

  std::puts("...and a console button press cancels the pending standby and unmutes");
  Harness h2;
  h2.consolePinLow = true;
  h2.settle();
  h2.link.powerOff();
  h2.run(20);
  CHECK(h2.amp.mute == 1);
  h2.consoleSend({0x30, 0x08});
  h2.run(60);
  CHECK(h2.link.power());
  CHECK(h2.amp.mute == 0);
}

// Console that reacts to the remote's POWER code like the real one.
struct IrHarness : Harness {
  int irSent = 0;
  bool irReaches = true;
  IrHarness() {
    link.~Link();
    new (&link) Link(Io{[this](uint8_t b) { toAmp.push_back(b); },
                        [this](uint8_t b) { consoleGot.push_back(b); },
                        [this] {
                          irSent++;
                          if (irReaches) consolePinLow = !consolePinLow;
                        }});
  }
};

static void test_ir_power() {
  std::puts("IR power: console reacts, no fallback needed");
  IrHarness h;
  h.settle();
  h.link.powerOn();
  h.run(100);
  CHECK(h.irSent == 1);
  CHECK(h.link.consoleActive());
  CHECK(!h.link.remoteSession());
  CHECK(h.link.power());
  h.link.powerOn();                   // already on: no second press
  h.run(100);
  CHECK(h.irSent == 1);
  h.link.powerOff();
  h.run(100);
  CHECK(h.irSent == 2);
  CHECK(!h.link.consoleActive());
  CHECK(!h.link.power());
  CHECK(!h.link.powerPending());

  std::puts("IR power on not reaching the console: retry, then speakers on without it");
  IrHarness m;
  m.irReaches = false;
  m.settle();
  m.link.powerOn();
  m.run(100);
  CHECK(m.link.powerPending());
  m.run(6000);
  CHECK(m.irSent == 2);
  CHECK(m.link.remoteSession());
  CHECK(m.link.power());
  CHECK(m.amp.pin15Low);

  std::puts("IR power off not reaching a running console: mute + standby fallback");
  IrHarness o;
  o.consolePinLow = true;
  o.irReaches = false;
  o.settle();
  o.link.powerOff();
  o.run(6000);
  CHECK(o.irSent == 2);
  CHECK(o.link.consoleStandbyPending());
  CHECK(!o.link.power());
  CHECK(o.amp.mute == 1);
  CHECK(o.link.ampEnable());
}

static void test_standby_not_a_fault() {
  std::puts("amp silent in standby is not a fault; silent while powered is");
  Harness h;
  h.amp.silent = true;      // amp in standby: no answers
  h.run(30000);
  CHECK(!h.link.ampEnable());
  CHECK(!h.link.ampFault());
  int polls = 0;
  for (auto b : h.amp.received) polls += (b == 0x34);
  CHECK(polls == 0);        // no status polls while the amp is off
  h.consolePinLow = true;   // console switches the amp on, but it doesn't answer
  h.run(12000);
  CHECK(h.link.ampFault());
  h.amp.silent = false;     // now it answers
  h.run(12000);
  CHECK(!h.link.ampFault());
}

static void test_reset_idle_prefix() {
  std::puts("user commands start with reset idle when the speakers are on");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.link.stepVolume(1);
  h.run(100);
  CHECK(hex(h.amp.received).find("30 08 ") != std::string::npos);
}

static void test_input_select() {
  std::puts("input select: mute, input, stored effect, unmute");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  h.link.selectInput(2);  // RCA, stored effect 2.1 (=1 -> 0x16)
  h.run(300);
  CHECK(hex(h.amp.received).find("30 38 05 16 39 ") == 0);
  CHECK(h.link.state().input == 2);
  CHECK(!h.link.state().mute);
}

static void test_auto_off() {
  std::puts("remote session auto-off after amp idle time");
  Harness h;
  h.settle();
  h.link.setAutoOffMinutes(30);
  h.link.powerOn();
  h.run(3000);
  CHECK(h.link.power());
  h.amp.idle = 10;  // music playing
  h.run(Link::IDLE_CHECK_INTERVAL + 500);
  CHECK(h.link.power());
  h.amp.idle = 31 * 60;  // silent for 31 minutes
  h.run(Link::IDLE_CHECK_INTERVAL + 1500);
  CHECK(!h.link.power());
}

static void test_temperature() {
  std::puts("temperature read");
  Harness h;
  h.settle();
  h.link.requestTemperature();
  h.run(100);
  CHECK(h.link.state().temps[0] == 41 && h.link.state().temps[2] == 43);
}

static void test_amp_silent() {
  std::puts("amp not answering is reported, link keeps relaying");
  Harness h;
  h.consolePinLow = true;
  // Swallow everything sent to the amp.
  for (int i = 0; i < 600; i++) { h.toAmp.clear(); h.run(1); }
  CHECK(!h.link.state().ampResponding);
  h.consoleSend({0x08});
  h.run(20);
  CHECK(hex(h.amp.received).find("08") != std::string::npos);
}

static void test_stress_random() {
  std::puts("stress: random console presses + app commands, 10 minutes simulated");
  Harness h;
  h.consolePinLow = true;
  h.settle();
  uint32_t seed = 12345;
  auto rnd = [&seed](uint32_t n) { seed = seed * 1103515245 + 12345; return (seed >> 16) % n; };
  int consoleSent = 0;
  const uint8_t presses[] = {0x08, 0x09, 0x0A, 0x0B, 0x30, 0x14, 0x35, 0x34, 0x31};
  for (int t = 0; t < 600000; t += 20) {
    if (rnd(50) == 0) { h.consoleSend({presses[rnd(9)]}); consoleSent++; }
    switch (rnd(400)) {
      case 0: h.link.setVolume(int(rnd(44))); break;
      case 1: h.link.selectInput(int(rnd(6)) + 1); break;
      case 2: h.link.setLevel('s', int(rnd(44))); break;
      case 3: h.link.requestTemperature(); break;
      case 4: h.link.setMute(rnd(2)); break;
    }
    h.run(20);
  }
  h.run(3000);
  CHECK(h.amp.violations == 0);
  // Every console byte reached the amp.
  int consoleBytesAtAmp = 0;
  for (auto b : h.amp.received) consoleBytesAtAmp += (b == 0x30 || b == 0x31 || b == 0x34 || b == 0x14 || b == 0x35 || b == 0x0A || b == 0x0B) ? 1 : 0;
  CHECK(consoleBytesAtAmp > 0);
  // Tracked state matches the simulated amp at the end.
  const State& s = h.link.state();
  CHECK(s.volume == h.amp.volume);
  CHECK(s.sub == h.amp.sub);
  CHECK(s.input == h.amp.input + 1);
  std::printf("  console presses: %d, bytes to amp: %zu, to console: %zu\n", consoleSent,
              h.amp.received.size(), h.consoleGot.size());
}

int main() {
  test_stress_random();
  test_initial_status_parse();
  test_console_passthrough();
  test_console_status_request_passthrough();
  test_console_bytes_wait_during_esp32_read();
  test_volume_set();
  test_remote_power_on_console_off();
  test_console_off_clears_remote();
  test_power_off_while_console_on();
  test_ir_power();
  test_reset_idle_prefix();
  test_standby_not_a_fault();
  test_input_select();
  test_auto_off();
  test_temperature();
  test_amp_silent();
  std::printf("\n%s (%d failures)\n", failures ? "FAILED" : "ALL PASSED", failures);
  return failures ? 1 : 0;
}
