// Tests for z906::WifiPolicy (Wi-Fi decisions), simulating a radio + router.
#include <cstdio>
#include <set>
#include <string>

#include "wifi_policy.h"

using namespace z906;

static int failures = 0;
#define CHECK(cond)                                                 \
  do {                                                              \
    if (!(cond)) {                                                  \
      std::printf("  FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond); \
      failures++;                                                   \
    }                                                               \
  } while (0)

// Simulated radio: begin() on a reachable network connects after 3 s;
// wrong password fails with a reason every 2 s.
struct Sim {
  WifiPolicy p;
  WifiPolicy::Inputs in;
  WifiPolicy::Actions last;
  std::string saved, pending, current;  // network names; "" = none
  std::set<std::string> down;      // networks out of range / switched off
  std::set<std::string> wrongPw;   // networks we have the wrong password for
  uint32_t connectAt = 0, failAt = 0;
  std::string target;
  int savedRetries = 0;
  bool apEverOn = false;

  Sim() { in.now = 1000; }

  void begin(const std::string& net) {
    if (in.staConnected) {  // leaving the old network
      in.staConnected = false;
      in.disconnectCount++;
      in.lastDisconnectReason = 8;  // ASSOC_LEAVE
    }
    target = net;
    const bool reachable = !down.count(net);
    const bool pwOk = !wrongPw.count(net);
    connectAt = failAt = 0;
    if (reachable && pwOk) connectAt = in.now + 3000;
    else failAt = in.now + 2000;
  }

  void step(uint32_t ms = 100) {
    in.now += ms;
    in.hasSavedNetwork = !saved.empty();
    if (connectAt && in.now >= connectAt) {
      connectAt = 0;
      in.staConnected = true;
      in.gotIpCount++;
      current = target;
    }
    if (failAt && in.now >= failAt) {
      const bool reachable = !down.count(target);
      in.disconnectCount++;
      in.lastDisconnectReason = reachable ? WifiPolicy::R_4WAY_TIMEOUT : WifiPolicy::R_NO_AP_FOUND;
      failAt = in.now + 2000;  // driver keeps retrying
    }
    // Saved router dropping out while connected.
    if (in.staConnected && down.count(current)) {
      in.staConnected = false;
      in.disconnectCount++;
      in.lastDisconnectReason = 200;  // BEACON_TIMEOUT
    }
    last = p.update(in);
    if (last.apOn) apEverOn = true;
    if (last.connectPending) begin(pending);
    if (last.connectSaved) { savedRetries++; begin(saved); }
    if (last.savePending) saved = pending;
  }
  void run(uint32_t ms) { for (uint32_t t = 0; t < ms; t += 100) step(); }
};

static void fresh_device() {
  std::puts("fresh device opens the setup network at once");
  Sim s;
  s.step();
  CHECK(s.last.apOn);
}

static void normal_boot() {
  std::puts("normal boot joins the saved network, no setup network");
  Sim s;
  s.saved = "Home";
  s.run(10 * 60000);
  CHECK(s.in.staConnected);
  CHECK(!s.apEverOn);
}

static void power_cut_router_slow() {
  std::puts("power cut: router back after 3 min -> rejoined, setup network closes");
  Sim s;
  s.saved = "Home";
  s.down.insert("Home");
  s.run(119000);
  CHECK(!s.last.apOn);
  s.run(2000);
  CHECK(s.last.apOn);  // opened after 2 min offline
  const int retriesBefore = s.savedRetries;
  s.run(60000);
  CHECK(s.savedRetries > retriesBefore);  // still retrying
  s.down.clear();
  s.run(36000);
  CHECK(s.in.staConnected);  // rejoined within one retry interval
  s.run(30000);
  CHECK(!s.last.apOn);  // closed after a stable connection
}

static void router_dropout_while_running() {
  std::puts("router drops while running, back after 1 min -> no setup network");
  Sim s;
  s.saved = "Home";
  s.run(10000);
  CHECK(s.in.staConnected);
  s.down.insert("Home");
  s.run(60000);
  s.down.clear();
  s.run(130000);
  CHECK(s.in.staConnected);
  CHECK(!s.apEverOn);
}

static void new_router_provision() {
  std::puts("new router: setup network appears, app provisions, success");
  Sim s;
  s.saved = "OldHome";
  s.down.insert("OldHome");
  s.run(125000);
  CHECK(s.last.apOn);
  s.in.apStations = 1;  // phone joins setup
  const int r0 = s.savedRetries;
  s.run(100000);
  CHECK(s.savedRetries - r0 <= 1);  // slow retries while phone is connected
  s.pending = "NewHome";
  s.p.startProvisioning(s.in.now);
  CHECK(s.p.provState() == WifiPolicy::Prov::CONNECTING);
  s.run(5000);
  CHECK(s.p.provState() == WifiPolicy::Prov::SUCCESS);
  CHECK(s.saved == "NewHome");
  CHECK(s.last.apOn);  // kept for the app to read the result
  s.in.apStations = 0;
  s.run(WifiPolicy::AP_AFTER_SUCCESS + 1000);
  CHECK(!s.last.apOn);
  CHECK(s.in.staConnected && s.current == "NewHome");
}

static void provision_wrong_password() {
  std::puts("wrong password fails fast with a clear reason, old network kept");
  Sim s;
  s.saved = "Home";
  s.down.insert("Home");
  s.run(125000);
  s.in.apStations = 1;
  s.pending = "NewHome";
  s.wrongPw.insert("NewHome");
  s.p.startProvisioning(s.in.now);
  s.run(7000);
  CHECK(s.p.provState() == WifiPolicy::Prov::CONNECTING);
  s.run(3000);
  CHECK(s.p.provState() == WifiPolicy::Prov::FAILED);
  CHECK(std::string(s.p.provReason()).find("password") != std::string::npos);
  CHECK(s.saved == "Home");
  CHECK(s.last.apOn);
  std::puts("...then retry with the right password succeeds");
  s.wrongPw.clear();
  s.p.startProvisioning(s.in.now);
  s.run(5000);
  CHECK(s.p.provState() == WifiPolicy::Prov::SUCCESS);
  CHECK(s.saved == "NewHome");
}

static void provision_not_found() {
  std::puts("5 GHz / wrong name: times out with 'not found'");
  Sim s;
  s.step();
  s.in.apStations = 1;
  s.pending = "Home5G";
  s.down.insert("Home5G");
  s.p.startProvisioning(s.in.now);
  s.run(WifiPolicy::PROV_TIMEOUT + 500);
  CHECK(s.p.provState() == WifiPolicy::Prov::FAILED);
  CHECK(std::string(s.p.provReason()).find("2.4 GHz") != std::string::npos);
  CHECK(s.saved.empty());
  CHECK(s.last.apOn);
}

static void switch_network_from_home() {
  std::puts("change network while online: needs a fresh IP on the new network");
  Sim s;
  s.saved = "Home";
  s.run(10000);
  CHECK(s.in.staConnected);
  s.pending = "Home2";
  s.p.startProvisioning(s.in.now);
  s.step();
  CHECK(s.p.provState() == WifiPolicy::Prov::CONNECTING);  // old IP doesn't count
  s.run(4000);
  CHECK(s.p.provState() == WifiPolicy::Prov::SUCCESS);
  CHECK(s.current == "Home2");
}

static void forced_setup_mode() {
  std::puts("button/app setup mode opens the network for 10 min without forgetting Wi-Fi");
  Sim s;
  s.saved = "Home";
  s.run(10000);
  s.p.openSetupNetwork(s.in.now);
  s.step();
  CHECK(s.last.apOn);
  CHECK(s.in.staConnected);
  s.run(WifiPolicy::FORCED_AP_TIME + 1000);
  CHECK(!s.last.apOn);
  CHECK(s.saved == "Home");
}

int main() {
  fresh_device();
  normal_boot();
  power_cut_router_slow();
  router_dropout_while_running();
  new_router_provision();
  provision_wrong_password();
  provision_not_found();
  switch_network_from_home();
  forced_setup_mode();
  std::printf("\n%s (%d failures)\n", failures ? "FAILED" : "ALL PASSED", failures);
  return failures ? 1 : 0;
}
