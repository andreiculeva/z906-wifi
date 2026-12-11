#include "z906_link.h"

namespace z906 {

namespace {
// Status frame effect order: inputs 4, 5, 2, 6, 1, 3 (from the amplifier).
const int kStatusEffectOrder[6] = {4, 5, 2, 6, 1, 3};
}  // namespace

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
uint8_t Link::inputToCmd(int input) {
  switch (input) {
    case 1: return CMD_INPUT_1;
    case 2: return CMD_INPUT_2;
    case 3: return CMD_INPUT_3;
    case 4: return CMD_INPUT_4;
    case 5: return CMD_INPUT_5;
    case 6: return CMD_INPUT_6;
  }
  return 0;
}

int Link::cmdToInput(uint8_t cmd) {
  switch (cmd) {
    case CMD_INPUT_1: return 1;
    case CMD_INPUT_2: return 2;
    case CMD_INPUT_3: return 3;
    case CMD_INPUT_4: return 4;
    case CMD_INPUT_5: return 5;
    case CMD_INPUT_6: return 6;
  }
  return 0;
}

uint8_t Link::effectToCmd(Effect e) {
  switch (e) {
    case EFFECT_3D: return CMD_EFFECT_3D;
    case EFFECT_21: return CMD_EFFECT_21;
    case EFFECT_41: return CMD_EFFECT_41;
    case EFFECT_NONE: return CMD_EFFECT_NONE;
  }
  return CMD_EFFECT_NONE;
}

uint8_t Link::readTypeFor(uint8_t cmd) {
  switch (cmd) {
    case CMD_READ_STATUS: return TYPE_STATUS;
    case CMD_READ_IDLE: return TYPE_IDLE;
    case CMD_READ_INPUT_LEVEL: return TYPE_INPUT_LEVEL;
    case CMD_READ_TEMP: return TYPE_TEMP;
  }
  return 0;
}

bool Link::frameComplete(const std::vector<uint8_t>& f) {
  if (f.empty()) return false;
  if (f[0] != FRAME_START) return true;  // single byte message
  if (f.size() < 3) return false;
  return f.size() >= static_cast<size_t>(f[2]) + 4;
}

bool Link::checksumOk(const std::vector<uint8_t>& f) {
  if (f.size() < 4 || f[0] != FRAME_START) return false;
  uint8_t sum = 0;
  for (size_t i = 1; i < f.size(); i++) sum += f[i];
  return sum == 0;
}

// ---------------------------------------------------------------------------
// Byte input
// ---------------------------------------------------------------------------
void Link::onAmpByte(uint8_t b, uint32_t now) {
  now_ = now;
  lastAmpRxMs_ = now;
  if (!ampP_.inFrame()) ampP_.startMs = now;
  ampP_.buf.push_back(b);
  if (frameComplete(ampP_.buf)) {
    std::vector<uint8_t> f;
    f.swap(ampP_.buf);
    handleAmpFrame(f, now);
  }
}

void Link::onConsoleByte(uint8_t b, uint32_t now) {
  now_ = now;
  lastConsoleRxMs_ = now;
  if (!conP_.inFrame()) conP_.startMs = now;
  conP_.buf.push_back(b);
  if (frameComplete(conP_.buf)) {
    std::vector<uint8_t> f;
    f.swap(conP_.buf);
    handleConsoleFrame(f, now);
  }
}

void Link::setConsoleActive(bool consolePinLow, uint32_t now) {
  now_ = now;
  if (consolePinLow == consoleActive_) return;
  consoleActive_ = consolePinLow;
  if (!consolePinLow) {
    // Console switched itself off: that is the user's "off", end everything.
    remoteHold_ = false;
    forceOff_ = false;
  }
  scheduleStatusRefresh();
}

bool Link::ampEnable() const {
  // The amp stays powered while the console is on, even with an off pending:
  // cutting pin 15 under a running console makes it show an error instead of
  // shutting down cleanly.
  return consoleActive_ || remoteHold_;
}

// ---------------------------------------------------------------------------
// Amp -> console
// ---------------------------------------------------------------------------
void Link::handleAmpFrame(const std::vector<uint8_t>& f, uint32_t now) {
  const bool multi = f[0] == FRAME_START;

  if (multi) {
    if (checksumOk(f)) parseFrame(f, now);
  } else {
    trackEcho(f[0]);
  }

  // Responses to the Atom's own read requests are swallowed: the console did
  // not ask for them and amp-format status would confuse it.
  if (atomRead_.active) {
    if (!multi && hasEcho(atomRead_.cmd) && !atomRead_.echoSeen && f[0] == atomRead_.cmd) {
      atomRead_.echoSeen = true;
      return;
    }
    if (multi && f.size() > 1 && f[1] == atomRead_.type) {
      atomRead_.active = false;
      st_.ampResponding = true;
      flushConsoleQueue();
      return;
    }
  }

  if (conRead_.active && multi && f.size() > 1 && f[1] == conRead_.type) {
    conRead_.active = false;
    st_.ampResponding = true;
  }

  forwardToConsole(f, now);
  if (!ampLocked()) flushConsoleQueue();
}

void Link::forwardToConsole(const std::vector<uint8_t>& f, uint32_t now) {
  if (!consoleListening(now)) return;
  for (uint8_t b : f) io_.writeConsole(b);
}

bool Link::consoleListening(uint32_t now) const {
  return consoleActive_ ||
         (lastConsoleRxMs_ != 0 && now - lastConsoleRxMs_ < CONSOLE_LISTEN_GRACE);
}

void Link::trackEcho(uint8_t b) {
  switch (b) {
    case CMD_VOL_UP: if (st_.volume < MAX_LEVEL) st_.volume++; break;
    case CMD_VOL_DOWN: if (st_.volume > 0) st_.volume--; break;
    case CMD_SUB_UP: if (st_.sub < MAX_LEVEL) st_.sub++; break;
    case CMD_SUB_DOWN: if (st_.sub > 0) st_.sub--; break;
    case CMD_CENTER_UP: if (st_.center < MAX_LEVEL) st_.center++; break;
    case CMD_CENTER_DOWN: if (st_.center > 0) st_.center--; break;
    case CMD_REAR_UP: if (st_.rear < MAX_LEVEL) st_.rear++; break;
    case CMD_REAR_DOWN: if (st_.rear > 0) st_.rear--; break;
    case CMD_EFFECT_3D: st_.effects[st_.input] = EFFECT_3D; break;
    case CMD_EFFECT_21: st_.effects[st_.input] = EFFECT_21; break;
    case CMD_EFFECT_41: st_.effects[st_.input] = EFFECT_41; break;
    case CMD_EFFECT_NONE: st_.effects[st_.input] = EFFECT_NONE; break;
    case CMD_MUTE_ON: case CMD_AMP_MUTED: st_.mute = true; break;
    case CMD_MUTE_OFF: case CMD_AMP_UNMUTED: st_.mute = false; break;
    default:
      if (int in = cmdToInput(b)) st_.input = static_cast<uint8_t>(in);
      else if (b >= 0x17 && b <= 0x1F) st_.decode = b;
      break;
  }
}

void Link::parseFrame(const std::vector<uint8_t>& f, uint32_t now) {
  const uint8_t type = f[1];
  const uint8_t len = f[2];
  const uint8_t* d = f.data() + 3;
  if (type == TYPE_STATUS && len >= 13) {
    st_.volume = d[0];
    st_.rear = d[1];
    st_.center = d[2];
    st_.sub = d[3];
    if (d[4] <= 5) st_.input = d[4] + 1;
    st_.mute = d[5] != 0;
    for (int i = 0; i < 6; i++) st_.effects[kStatusEffectOrder[i]] = d[6 + i] & 3;
    if (len >= 20) st_.autoStandby = d[19] == 0;
    st_.statusValid = true;
    st_.lastStatusMs = now;
  } else if (type == TYPE_IDLE && len >= 3) {
    st_.idleSeconds = (uint32_t(d[0]) << 16) | (uint32_t(d[1]) << 8) | d[2];
  } else if (type == TYPE_INPUT_LEVEL && len >= 3) {
    st_.inputLevel = (uint32_t(d[0]) << 16) | (uint32_t(d[1]) << 8) | d[2];
  } else if (type == TYPE_TEMP && len >= 4) {
    for (int i = 0; i < 3; i++) st_.temps[i] = d[1 + i];
  }
}

// ---------------------------------------------------------------------------
// Console -> amp
// ---------------------------------------------------------------------------
void Link::handleConsoleFrame(const std::vector<uint8_t>& f, uint32_t now) {
  (void)now;
  if (f[0] != FRAME_START) {
    const uint8_t b = f[0];

    if (forceOff_) {
      if (b == CMD_READ_IDLE) {
        // Tell the console it has been idle for weeks so it goes to standby
        // by itself (needs auto standby enabled on the console).
        replyFakeIdleToConsole();
        return;
      }
      // A real button press on the console means "I want it on". Background
      // traffic (reads, idle reset, the console's own off sequence) does not.
      if (!readTypeFor(b) && b != CMD_READ_STATUS && b != CMD_RESET_IDLE &&
          b != CMD_SAVE_OFF && b != CMD_UNKNOWN_37) {
        forceOff_ = false;
        push(Op::WRITE, CMD_MUTE_OFF);
      }
    }

    if (uint8_t t = readTypeFor(b)) {
      conRead_ = PendingRead{true, b, t, false, now};
    }
  }

  if (ampLocked() || !consoleQueue_.empty()) {
    consoleQueue_.push_back(f);
  } else {
    sendToAmp(f);
  }
}

void Link::replyFakeIdleToConsole() {
  const uint32_t s = FAKE_IDLE_SECONDS;
  std::vector<uint8_t> f = {CMD_READ_IDLE, FRAME_START, TYPE_IDLE, 3,
                            uint8_t(s >> 16), uint8_t(s >> 8), uint8_t(s), 0};
  uint8_t sum = 0;
  for (size_t i = 2; i < f.size() - 1; i++) sum += f[i];
  f.back() = uint8_t(-sum);
  for (uint8_t b : f) io_.writeConsole(b);
}

void Link::sendToAmp(const std::vector<uint8_t>& f) {
  for (uint8_t b : f) io_.writeAmp(b);
}

bool Link::ampLocked() const {
  // The amp must not receive anything while a multi-byte reply to the Atom is
  // pending or in progress (it would restart/corrupt the reply).
  return atomRead_.active;
}

void Link::flushConsoleQueue() {
  while (!consoleQueue_.empty() && !ampLocked()) {
    sendToAmp(consoleQueue_.front());
    consoleQueue_.pop_front();
  }
}

// ---------------------------------------------------------------------------
// Scheduler
// ---------------------------------------------------------------------------
bool Link::canInject(uint32_t now) const {
  if (atomRead_.active || conRead_.active) return false;
  if (ampP_.inFrame() || conP_.inFrame()) return false;
  if (!consoleQueue_.empty()) return false;
  if (lastConsoleRxMs_ != 0 && now - lastConsoleRxMs_ < CONSOLE_QUIET) return false;
  if (lastAmpRxMs_ != 0 && now - lastAmpRxMs_ < AMP_QUIET) return false;
  return static_cast<int32_t>(now - nextInjectMs_) >= 0;
}

void Link::tick(uint32_t now) {
  now_ = now;

  // IR power press: wait for the console to react (pin 15), retry, fall back.
  if (ir_ != IR_NONE) {
    const bool done = ir_ == IR_ON ? consoleActive_ : !consoleActive_;
    if (done) {
      ir_ = IR_NONE;
      irLastFailed_ = false;
    } else if (now - irSentMs_ > IR_WAIT) {
      if (irTries_ < (irLastFailed_ ? 1 : IR_TRIES)) {
        irTries_++;
        irSentMs_ = now;
        io_.irPower();
      } else {
        const IrState s = ir_;
        ir_ = IR_NONE;
        irLastFailed_ = true;
        if (s == IR_ON && !consoleActive_ && !remoteHold_) remotePowerOn();
        if (s == IR_OFF && consoleActive_) fallbackOff();
      }
    }
  }

  // Stuck partial frames.
  if (ampP_.inFrame() && now - ampP_.startMs > FRAME_TIMEOUT) {
    std::vector<uint8_t> f;
    f.swap(ampP_.buf);
    if (!atomRead_.active) forwardToConsole(f, now);
  }
  if (conP_.inFrame() && now - conP_.startMs > FRAME_TIMEOUT) {
    std::vector<uint8_t> f;
    f.swap(conP_.buf);
    if (ampLocked()) consoleQueue_.push_back(f); else sendToAmp(f);
  }

  // Read timeouts.
  if (atomRead_.active && now - atomRead_.sentMs > READ_TIMEOUT) {
    atomRead_.active = false;
    st_.ampResponding = false;
  }
  if (conRead_.active && now - conRead_.sentMs > READ_TIMEOUT) {
    conRead_.active = false;
  }
  if (!ampLocked()) flushConsoleQueue();

  // Run queued operations.
  // Steps after a read (CALL) depend on its reply, so wait for it to finish.
  while (!ops_.empty() && !atomRead_.active) {
    Op& op = ops_.front();
    if (op.kind == Op::DELAY) {
      if (!delayArmed_) {
        delayArmed_ = true;
        delayUntil_ = now + op.ms;
      }
      if (static_cast<int32_t>(now - delayUntil_) < 0) break;
      delayArmed_ = false;
      ops_.pop_front();
      continue;
    }
    if (op.kind == Op::CALL) {
      auto fn = op.fn;
      ops_.pop_front();
      if (fn) fn();
      continue;
    }
    if (!canInject(now)) break;
    const uint8_t b = op.b;
    const bool isRead = op.kind == Op::READ;
    ops_.pop_front();
    if (isRead) atomRead_ = PendingRead{true, b, readTypeFor(b), false, now};
    io_.writeAmp(b);
    nextInjectMs_ = now + INJECT_GAP;
    break;  // one byte per tick
  }
  if (ops_.empty()) {
    for (int& e : expected_) e = -1;
  }

  // Track amp power: in standby it doesn't answer, so don't poll it then.
  const bool en = ampEnable();
  if (en && !ampWasEnabled_) {
    ampOnSinceMs_ = now;
    lastPollMs_ = now - POLL_INTERVAL + 3000;  // first status ~3 s after power-on
  }
  ampWasEnabled_ = en;

  // Periodic status refresh (only while the amp is powered).
  if (ops_.empty() && (refreshPending_ || (en && now - lastPollMs_ >= POLL_INTERVAL))) {
    refreshPending_ = false;
    lastPollMs_ = now;
    push(Op::READ, CMD_READ_STATUS);
  }

  // Auto-off for sessions started remotely (the console handles its own).
  if (remoteHold_ && !consoleActive_ && autoOffMinutes_ > 0 && ops_.empty() &&
      now - lastIdleCheckMs_ >= IDLE_CHECK_INTERVAL) {
    lastIdleCheckMs_ = now;
    push(Op::READ, CMD_READ_IDLE);
    push(Op::CALL, 0, 0, [this] {
      if (remoteHold_ && !consoleActive_ && st_.ampResponding &&
          st_.idleSeconds >= autoOffMinutes_ * 60) {
        powerOff();
      }
    });
  }
}

void Link::push(Op::Kind k, uint8_t b, uint32_t ms, std::function<void()> fn) {
  Op op{k, b, ms, std::move(fn)};
  ops_.push_back(std::move(op));
}

void Link::pushFront(std::vector<Op> ops) {
  for (auto it = ops.rbegin(); it != ops.rend(); ++it) ops_.push_front(*it);
}

void Link::scheduleStatusRefresh() { refreshPending_ = true; }

Link::Op Link::writeOp(uint8_t b) {
  Op op{Op::WRITE, b, 0, nullptr};
  return op;
}

// ---------------------------------------------------------------------------
// Commands
// ---------------------------------------------------------------------------
void Link::powerOn() {
  if (ir_ == IR_OFF) ir_ = IR_NONE;  // changed our mind
  if (forceOff_) {                   // off was pending: just unmute
    forceOff_ = false;
    push(Op::WRITE, CMD_MUTE_OFF);
    return;
  }
  if (consoleActive_ || remoteHold_ || ir_ == IR_ON) return;  // on / on its way
  if (irAvailable()) {
    startIr(IR_ON);  // console powers up and switches the amp on itself
    return;
  }
  remotePowerOn();
}

// Speakers on without the console (console absent, or IR didn't reach it).
void Link::remotePowerOn() {
  remoteHold_ = true;
  lastIdleCheckMs_ = now_;
  // Give the amp time to notice pin 15 and power its outputs, then replay the
  // console's power-on sequence with the stored effect of the current input.
  push(Op::DELAY, 0, AMP_WAKE_DELAY);
  push(Op::READ, CMD_READ_STATUS);
  push(Op::CALL, 0, 0, [this] {
    const Effect e = static_cast<Effect>(st_.effects[st_.input] & 3);
    pushFront({
        writeOp(CMD_POWER_ON),
        writeOp(CMD_POWER_ON),
        writeOp(effectToCmd(e)),
        writeOp(CMD_MUTE_OFF),
        writeOp(CMD_RESET_IDLE),
    });
    scheduleStatusRefresh();
  });
}

void Link::startIr(IrState s) {
  ir_ = s;
  irTries_ = 1;
  irSentMs_ = now_;
  io_.irPower();
}

// Console on but IR didn't switch it off: silence the speakers now and let
// the console shut itself down at its next idle poll (every ~60 s, needs auto
// standby on). The amp stays powered so the console sees no error.
void Link::fallbackOff() {
  if (forceOff_) return;
  forceOff_ = true;
  push(Op::WRITE, CMD_MUTE_ON);
}

void Link::powerOff() {
  if (ir_ == IR_ON) ir_ = IR_NONE;  // changed our mind before the console reacted
  if (consoleActive_) {
    if (forceOff_ || ir_ == IR_OFF) return;
    if (irAvailable()) startIr(IR_OFF);  // console runs its own shutdown
    else fallbackOff();
    return;
  }
  if (!remoteHold_) return;
  push(Op::WRITE, CMD_RESET_IDLE);
  push(Op::WRITE, CMD_UNKNOWN_37);
  push(Op::WRITE, CMD_SAVE_OFF);
  push(Op::DELAY, 0, 300);
  push(Op::CALL, 0, 0, [this] {
    if (!consoleActive_) remoteHold_ = false;
    scheduleStatusRefresh();
  });
}

int& Link::expectedFor(char ch) {
  switch (ch) {
    case 's': return expected_[1];
    case 'c': return expected_[2];
    case 'r': return expected_[3];
  }
  return expected_[0];
}

uint8_t Link::levelOf(char ch) const {
  switch (ch) {
    case 's': return st_.sub;
    case 'c': return st_.center;
    case 'r': return st_.rear;
  }
  return st_.volume;
}

// Like the console: every user command starts with "reset idle", so the amp's
// idle timer (and the console's auto standby) doesn't count app-only use as idle.
void Link::userCommand() {
  if (power()) push(Op::WRITE, CMD_RESET_IDLE);
}

void Link::setLevel(char ch, int v) {
  uint8_t up, down;
  switch (ch) {
    case 's': up = CMD_SUB_UP; down = CMD_SUB_DOWN; break;
    case 'c': up = CMD_CENTER_UP; down = CMD_CENTER_DOWN; break;
    case 'r': up = CMD_REAR_UP; down = CMD_REAR_DOWN; break;
    default: up = CMD_VOL_UP; down = CMD_VOL_DOWN; ch = 'v'; break;
  }
  int& exp = expectedFor(ch);
  const int from = exp >= 0 ? exp : levelOf(ch);
  const int to = clampLevel(v);
  if (from != to) userCommand();
  for (int i = from; i < to; i++) push(Op::WRITE, up);
  for (int i = from; i > to; i--) push(Op::WRITE, down);
  exp = to;
  scheduleStatusRefresh();
}

void Link::stepLevel(char ch, int delta) {
  const int exp = expectedFor(ch == 's' || ch == 'c' || ch == 'r' ? ch : 'v');
  setLevel(ch, (exp >= 0 ? exp : levelOf(ch)) + delta);
}

void Link::setVolume(int v) { setLevel('v', v); }
void Link::stepVolume(int delta) { stepLevel('v', delta); }

void Link::setMute(bool on) {
  userCommand();
  push(Op::WRITE, on ? CMD_MUTE_ON : CMD_MUTE_OFF);
  scheduleStatusRefresh();
}

void Link::selectInput(int input) {
  const uint8_t cmd = inputToCmd(input);
  if (!cmd) return;
  userCommand();
  // Same shape as the console: mute, switch, apply the input's effect, unmute.
  push(Op::WRITE, CMD_MUTE_ON);
  push(Op::WRITE, cmd);
  push(Op::CALL, 0, 0, [this, input] {
    const Effect e = static_cast<Effect>(st_.effects[input] & 3);
    pushFront({writeOp(effectToCmd(e)), writeOp(CMD_MUTE_OFF)});
  });
  scheduleStatusRefresh();
}

void Link::selectEffect(Effect e) {
  userCommand();
  push(Op::WRITE, effectToCmd(e));
  scheduleStatusRefresh();
}

void Link::requestStatus() { push(Op::READ, CMD_READ_STATUS); }
void Link::requestTemperature() { push(Op::READ, CMD_READ_TEMP); }
void Link::requestInputLevel() { push(Op::READ, CMD_READ_INPUT_LEVEL); }

void Link::sendRaw(uint8_t b) {
  push(readTypeFor(b) ? Op::READ : Op::WRITE, b);
}

}  // namespace z906
