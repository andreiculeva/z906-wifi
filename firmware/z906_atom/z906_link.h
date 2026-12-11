// Z906 link: sits between the original console and the amplifier, relays the
// serial traffic both ways, tracks the amplifier state and injects its own
// commands without corrupting the console's conversation.
//
// Plain C++ (no Arduino dependencies) so it can be unit-tested on a PC.
// Protocol reference: https://github.com/nomis/logitech-z906 (protocol.rst)
#pragma once

#include <cstdint>
#include <deque>
#include <functional>
#include <string>
#include <vector>

namespace z906 {

// ---- Protocol bytes -------------------------------------------------------
enum : uint8_t {
  CMD_INPUT_1 = 0x02,  // 3.5mm 5.1
  CMD_INPUT_3 = 0x03,  // optical 1
  CMD_INPUT_4 = 0x04,  // optical 2
  CMD_INPUT_2 = 0x05,  // RCA 2.0
  CMD_INPUT_5 = 0x06,  // coax
  CMD_INPUT_6 = 0x07,  // aux on console
  CMD_VOL_UP = 0x08,
  CMD_VOL_DOWN = 0x09,
  CMD_SUB_UP = 0x0A,
  CMD_SUB_DOWN = 0x0B,
  CMD_CENTER_UP = 0x0C,
  CMD_CENTER_DOWN = 0x0D,
  CMD_REAR_UP = 0x0E,
  CMD_REAR_DOWN = 0x0F,
  CMD_HEADPHONES_ON = 0x10,
  CMD_POWER_ON = 0x11,  // also "headphones disconnected"
  CMD_EFFECT_3D = 0x14,
  CMD_EFFECT_41 = 0x15,
  CMD_EFFECT_21 = 0x16,
  CMD_AMP_MUTED = 0x20,    // unsolicited from amp
  CMD_AMP_UNMUTED = 0x21,  // unsolicited from amp
  CMD_READ_TEMP = 0x25,
  CMD_READ_INPUT_LEVEL = 0x2F,
  CMD_RESET_IDLE = 0x30,
  CMD_READ_IDLE = 0x31,
  CMD_READ_STATUS = 0x34,
  CMD_EFFECT_NONE = 0x35,
  CMD_SAVE_OFF = 0x36,  // speakers off + save settings
  CMD_UNKNOWN_37 = 0x37,
  CMD_MUTE_ON = 0x38,
  CMD_MUTE_OFF = 0x39,
  CMD_EFFECT_HP = 0x3F,
  FRAME_START = 0xAA,
};

enum : uint8_t {
  TYPE_STATUS = 0x0A,
  TYPE_INPUT_LEVEL = 0x08,
  TYPE_TEMP = 0x0C,
  TYPE_IDLE = 0x0F,
};

enum Effect : uint8_t { EFFECT_3D = 0, EFFECT_21 = 1, EFFECT_41 = 2, EFFECT_NONE = 3 };

constexpr uint8_t MAX_LEVEL = 43;

// ---- Public state ---------------------------------------------------------
struct State {
  bool statusValid = false;   // at least one status frame parsed
  bool ampResponding = false; // last request to the amp got an answer
  uint8_t volume = 0;         // 0..43
  uint8_t rear = 0;
  uint8_t center = 0;
  uint8_t sub = 0;
  uint8_t input = 1;  // 1..6
  bool mute = false;
  uint8_t effects[7] = {0};  // index 1..6 -> Effect
  uint8_t decode = 0x1F;     // last decode state byte (0x17..0x1F)
  bool autoStandby = true;
  uint32_t idleSeconds = 0;
  int temps[3] = {-1, -1, -1};
  uint32_t inputLevel = 0;
  uint32_t lastStatusMs = 0;
};

struct Io {
  std::function<void(uint8_t)> writeAmp;
  std::function<void(uint8_t)> writeConsole;
  // Optional: send the Z906 remote's POWER code by infrared (a toggle). When
  // set, remote on/off with the console present goes through the console's
  // own power logic, so the console lights up / shuts down in sync.
  std::function<void()> irPower = nullptr;
};

class Link {
 public:
  explicit Link(Io io) : io_(std::move(io)) {}

  // Feed bytes and signals (call from the relay loop).
  void onAmpByte(uint8_t b, uint32_t now);
  void onConsoleByte(uint8_t b, uint32_t now);
  // consolePinLow: the console is pulling DE-15 pin 15 low (console is on).
  void setConsoleActive(bool consolePinLow, uint32_t now);
  void tick(uint32_t now);

  // Output: true = drive amplifier pin 15 low (speakers powered).
  bool ampEnable() const;

  // ---- Commands (safe to call any time; they are queued) ----
  void powerOn();
  void powerOff();
  void togglePower() { power() ? powerOff() : powerOn(); }
  void setVolume(int v);
  void stepVolume(int delta);
  void setLevel(char ch, int v);  // ch: 's'ub, 'c'enter, 'r'ear
  void stepLevel(char ch, int delta);
  void setMute(bool on);
  void selectInput(int input);  // 1..6
  void selectEffect(Effect e);
  void requestStatus();
  void requestTemperature();
  void requestInputLevel();
  void sendRaw(uint8_t b);

  // ---- Settings ----
  void setAutoOffMinutes(uint32_t m) { autoOffMinutes_ = m; }
  uint32_t autoOffMinutes() const { return autoOffMinutes_; }

  // ---- Status ----
  const State& state() const { return st_; }
  bool power() const { return (consoleActive_ && !forceOff_) || remoteHold_; }
  // An IR power press is waiting for the console to react.
  bool powerPending() const { return ir_ != IR_NONE; }
  // The amp is powered and should be answering, but isn't. (In standby the amp
  // doesn't answer at all: that is normal, not a fault.)
  bool ampFault() const {
    return ampEnable() && now_ - ampOnSinceMs_ > AMP_ANSWER_GRACE && !st_.ampResponding;
  }
  void setIrEnabled(bool on) { irEnabled_ = on; }
  bool irEnabled() const { return irEnabled_; }
  bool consoleActive() const { return consoleActive_; }
  bool remoteSession() const { return remoteHold_; }
  bool busy() const { return !ops_.empty(); }
  bool consoleStandbyPending() const { return forceOff_; }

  static uint8_t inputToCmd(int input);
  static int cmdToInput(uint8_t cmd);  // 0 if not an input command
  static uint8_t effectToCmd(Effect e);

 private:
  struct Op {
    enum Kind { WRITE, READ, DELAY, CALL } kind;
    uint8_t b = 0;
    uint32_t ms = 0;
    std::function<void()> fn;
  };
  struct Parser {
    std::vector<uint8_t> buf;
    uint32_t startMs = 0;
    bool inFrame() const { return !buf.empty(); }
  };
  struct PendingRead {
    bool active = false;
    uint8_t cmd = 0;
    uint8_t type = 0;
    bool echoSeen = false;
    uint32_t sentMs = 0;
  };

  // Framing: returns true when buf holds a complete frame.
  static bool frameComplete(const std::vector<uint8_t>& f);
  static bool checksumOk(const std::vector<uint8_t>& f);
  static uint8_t readTypeFor(uint8_t cmd);
  static bool hasEcho(uint8_t cmd) { return cmd != CMD_READ_STATUS; }

  void handleAmpFrame(const std::vector<uint8_t>& f, uint32_t now);
  void handleConsoleFrame(const std::vector<uint8_t>& f, uint32_t now);
  void forwardToConsole(const std::vector<uint8_t>& f, uint32_t now);
  void sendToAmp(const std::vector<uint8_t>& f);
  void trackEcho(uint8_t b);
  void parseFrame(const std::vector<uint8_t>& f, uint32_t now);
  bool ampLocked() const;
  bool canInject(uint32_t now) const;
  bool consoleListening(uint32_t now) const;
  void flushConsoleQueue();
  void replyFakeIdleToConsole();

  void push(Op::Kind k, uint8_t b = 0, uint32_t ms = 0, std::function<void()> fn = nullptr);
  void pushFront(std::vector<Op> ops);
  static Op writeOp(uint8_t b);
  int clampLevel(int v) const { return v < 0 ? 0 : (v > MAX_LEVEL ? MAX_LEVEL : v); }
  int& expectedFor(char ch);
  uint8_t levelOf(char ch) const;
  void scheduleStatusRefresh();

  Io io_;
  State st_;
  Parser ampP_, conP_;
  PendingRead atomRead_, conRead_;
  std::deque<Op> ops_;
  std::deque<std::vector<uint8_t>> consoleQueue_;
  uint32_t delayUntil_ = 0;
  bool delayArmed_ = false;
  uint32_t nextInjectMs_ = 0;
  uint32_t lastAmpRxMs_ = 0;
  uint32_t lastConsoleRxMs_ = 0;
  uint32_t lastPollMs_ = 0;
  uint32_t lastIdleCheckMs_ = 0;
  uint32_t now_ = 0;
  bool refreshPending_ = true;  // read status right after boot

  bool consoleActive_ = false;
  bool remoteHold_ = false;  // Atom is holding the amp on (console off)
  bool forceOff_ = false;    // off requested while console is on, IR failed: amp muted
  enum IrState { IR_NONE, IR_ON, IR_OFF };
  IrState ir_ = IR_NONE;
  uint32_t irSentMs_ = 0;
  int irTries_ = 0;
  bool irLastFailed_ = false;
  bool irEnabled_ = true;
  bool ampWasEnabled_ = false;
  uint32_t ampOnSinceMs_ = 0;
  bool irAvailable() const { return irEnabled_ && io_.irPower != nullptr; }
  void startIr(IrState s);
  void remotePowerOn();
  void fallbackOff();
  void userCommand();
  uint32_t autoOffMinutes_ = 30;
  // Level each slider will reach once queued steps are sent (-1 = none queued).
  // Index: 0 volume, 1 sub, 2 center, 3 rear.
  int expected_[4] = {-1, -1, -1, -1};

 public:
  // Timing (ms). Public so tests can see them.
  static constexpr uint32_t READ_TIMEOUT = 250;
  static constexpr uint32_t FRAME_TIMEOUT = 60;
  static constexpr uint32_t CONSOLE_QUIET = 30;
  static constexpr uint32_t AMP_QUIET = 5;
  static constexpr uint32_t INJECT_GAP = 4;
  static constexpr uint32_t POLL_INTERVAL = 10000;
  static constexpr uint32_t AMP_ANSWER_GRACE = 8000;  // after power-on, before "no answer" is a fault
  static constexpr uint32_t IDLE_CHECK_INTERVAL = 60000;
  static constexpr uint32_t AMP_WAKE_DELAY = 1500;
  static constexpr uint32_t CONSOLE_LISTEN_GRACE = 3000;
  static constexpr uint32_t IR_WAIT = 2500;   // console reacts to IR within ~1 s
  static constexpr int IR_TRIES = 2;
  static constexpr uint32_t FAKE_IDLE_SECONDS = 0x200000;  // ~24 days
};

}  // namespace z906
