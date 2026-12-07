// Wi-Fi decisions for the bridge, kept free of Arduino code so they can be
// unit-tested. The firmware feeds in what the radio reports and applies the
// returned Actions.
//
// Behaviour:
//  * No saved network            -> setup network on.
//  * Saved network unreachable   -> keep retrying; after OFFLINE_AP_DELAY also
//                                   open the setup network (router replaced,
//                                   password changed...). Retrying continues,
//                                   so a router that comes back later is
//                                   rejoined and the setup network closes.
//  * Phone connected to setup    -> retries slow down so the radio stays on
//                                   the setup channel and the phone isn't
//                                   kicked off.
//  * Provisioning                -> try the new network while the setup
//                                   network stays up; report success/failure
//                                   with a reason; on failure go back to the
//                                   previously saved network.
#pragma once

#include <cstdint>
#include <string>

namespace z906 {

class WifiPolicy {
 public:
  enum class Prov { IDLE, CONNECTING, SUCCESS, FAILED };

  struct Inputs {
    uint32_t now = 0;
    bool hasSavedNetwork = false;
    bool staConnected = false;   // has an IP on the home network
    uint32_t gotIpCount = 0;     // increments on every "got IP" event
    int apStations = 0;          // phones connected to the setup network
    int lastDisconnectReason = 0;
    uint32_t disconnectCount = 0;  // increments on every STA disconnect event
  };

  struct Actions {
    bool apOn = false;            // setup network should be up
    bool autoReconnect = true;    // let the driver reconnect by itself
    bool connectSaved = false;    // call begin() with the saved network now
    bool connectPending = false;  // call begin() with the network being provisioned
    bool savePending = false;     // provisioning worked: store the new network
  };

  // Called by the firmware.
  Actions update(const Inputs& in);
  void startProvisioning(uint32_t now);
  void openSetupNetwork(uint32_t now, uint32_t forMs = FORCED_AP_TIME);

  Prov provState() const { return prov_; }
  const char* provReason() const { return provReason_.c_str(); }
  bool apOn() const { return apOn_; }

  // Reason codes from esp_wifi_types.h (wifi_err_reason_t).
  static constexpr int R_AUTH_EXPIRE = 2;
  static constexpr int R_4WAY_TIMEOUT = 15;
  static constexpr int R_HANDSHAKE_TIMEOUT = 204;
  static constexpr int R_AUTH_FAIL = 202;
  static constexpr int R_NO_AP_FOUND = 201;
  static constexpr int R_ASSOC_FAIL = 203;
  static const char* reasonText(int reason);
  static bool isPasswordReason(int reason);

  static constexpr uint32_t OFFLINE_AP_DELAY = 120000;     // 2 min offline -> setup network
  static constexpr uint32_t RETRY_INTERVAL = 30000;        // retry saved network
  static constexpr uint32_t RETRY_INTERVAL_BUSY = 180000;  // ...while a phone is on the setup network
  static constexpr uint32_t AP_CLOSE_DELAY = 30000;        // stable connection before closing setup
  static constexpr uint32_t AP_AFTER_SUCCESS = 90000;      // let the app read the result
  static constexpr uint32_t AP_MAX_WITH_CLIENT = 600000;   // close even with a client after 10 min online
  static constexpr uint32_t PROV_TIMEOUT = 25000;
  static constexpr uint32_t PROV_FAST_FAIL = 8000;         // password errors fail early
  static constexpr uint32_t FORCED_AP_TIME = 600000;       // button / app "setup mode"

 private:
  bool initialized_ = false;
  bool apOn_ = false;
  bool wasConnected_ = false;
  uint32_t offlineSince_ = 0;
  uint32_t connectedSince_ = 0;
  uint32_t lastRetry_ = 0;
  uint32_t forcedApUntil_ = 0;
  bool forcedAp_ = false;

  Prov prov_ = Prov::IDLE;
  bool provStartPending_ = false;
  uint32_t provStart_ = 0;
  uint32_t provDone_ = 0;
  uint32_t provGotIpBase_ = 0;
  uint32_t provDiscBase_ = 0;
  std::string provReason_;
};

}  // namespace z906
