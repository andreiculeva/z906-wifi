#include "wifi_policy.h"

namespace z906 {

namespace {
bool elapsed(uint32_t now, uint32_t since, uint32_t ms) { return now - since >= ms; }
}  // namespace

const char* WifiPolicy::reasonText(int reason) {
  switch (reason) {
    case R_AUTH_EXPIRE:
    case R_4WAY_TIMEOUT:
    case R_HANDSHAKE_TIMEOUT:
    case R_AUTH_FAIL:
    case 14:  // MIC failure
      return "Wrong Wi-Fi password.";
    case R_NO_AP_FOUND:
      return "Network not found. The Z906 bridge only works with 2.4 GHz Wi-Fi; check the name and that the router is in range.";
    case 210:  // NO_AP_FOUND_W_COMPATIBLE_SECURITY
    case 211:  // NO_AP_FOUND_IN_AUTHMODE_THRESHOLD
      return "The network's security mode isn't supported. Use WPA2 or WPA2/WPA3 mixed mode.";
    case 212:  // NO_AP_FOUND_IN_RSSI_THRESHOLD
      return "The Wi-Fi signal is too weak where the Z906 is.";
    case R_ASSOC_FAIL:
      return "The router refused the connection (MAC filter or too many devices?).";
    case 0:
      return "Timed out while connecting.";
  }
  return "Could not connect to the network.";
}

bool WifiPolicy::isPasswordReason(int reason) {
  return reason == R_AUTH_EXPIRE || reason == R_4WAY_TIMEOUT ||
         reason == R_HANDSHAKE_TIMEOUT || reason == R_AUTH_FAIL || reason == 14;
}

void WifiPolicy::startProvisioning(uint32_t now) {
  provStartPending_ = true;
  prov_ = Prov::CONNECTING;
  provStart_ = now;
  provReason_.clear();
}

void WifiPolicy::openSetupNetwork(uint32_t now, uint32_t forMs) {
  forcedAp_ = true;
  forcedApUntil_ = now + forMs;
}

WifiPolicy::Actions WifiPolicy::update(const Inputs& in) {
  Actions a;
  const uint32_t now = in.now;

  if (!initialized_) {
    initialized_ = true;
    offlineSince_ = now;
    lastRetry_ = now;
    a.connectSaved = in.hasSavedNetwork;
  }

  // Track connection transitions.
  if (in.staConnected && !wasConnected_) connectedSince_ = now;
  if (!in.staConnected && wasConnected_) offlineSince_ = now;
  wasConnected_ = in.staConnected;

  // ---- Provisioning ----------------------------------------------------
  if (provStartPending_) {
    provStartPending_ = false;
    provStart_ = now;
    provGotIpBase_ = in.gotIpCount;
    provDiscBase_ = in.disconnectCount;
    a.connectPending = true;
    a.connectSaved = false;
  } else if (prov_ == Prov::CONNECTING) {
    const uint32_t t = now - provStart_;
    const bool newIp = in.gotIpCount > provGotIpBase_ && in.staConnected;
    const bool failedSinceStart = in.disconnectCount > provDiscBase_;
    const int reason = failedSinceStart ? in.lastDisconnectReason : 0;
    if (newIp) {
      prov_ = Prov::SUCCESS;
      provDone_ = now;
      a.savePending = true;
    } else if (t >= PROV_TIMEOUT ||
               (t >= PROV_FAST_FAIL && isPasswordReason(reason))) {
      prov_ = Prov::FAILED;
      provDone_ = now;
      provReason_ = reasonText(reason);
      a.connectSaved = in.hasSavedNetwork;  // back to the old network
      lastRetry_ = now;
    }
  }

  // ---- Setup network (AP) -----------------------------------------------
  const bool provActive =
      prov_ == Prov::CONNECTING ||
      ((prov_ == Prov::SUCCESS || prov_ == Prov::FAILED) &&
       !elapsed(now, provDone_, AP_AFTER_SUCCESS));
  if (forcedAp_ && static_cast<int32_t>(forcedApUntil_ - now) <= 0) forcedAp_ = false;
  const bool offlineLong = in.hasSavedNetwork && !in.staConnected &&
                           elapsed(now, offlineSince_, OFFLINE_AP_DELAY);

  bool want = !in.hasSavedNetwork || provActive || forcedAp_ || offlineLong;
  if (!want && apOn_) {
    // Only close the setup network once the home connection is stable and
    // nobody is using it (or has been for very long while we are online).
    const bool stable = in.staConnected && elapsed(now, connectedSince_, AP_CLOSE_DELAY);
    const bool clientHolding =
        in.apStations > 0 &&
        !(in.staConnected && elapsed(now, connectedSince_, AP_MAX_WITH_CLIENT));
    want = !stable || clientHolding;
  }
  apOn_ = want;
  a.apOn = want;
  a.autoReconnect = !want;

  // ---- Retry the saved network ---------------------------------------------
  if (prov_ != Prov::CONNECTING && in.hasSavedNetwork && !in.staConnected &&
      !a.connectSaved) {
    const uint32_t interval = in.apStations > 0 ? RETRY_INTERVAL_BUSY
                              : apOn_           ? RETRY_INTERVAL
                                                : 2 * RETRY_INTERVAL;
    if (elapsed(now, lastRetry_, interval)) {
      a.connectSaved = true;
      lastRetry_ = now;
    }
  }
  return a;
}

}  // namespace z906
