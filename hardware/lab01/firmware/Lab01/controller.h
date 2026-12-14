#pragma once
#include <stdint.h>
#include <string.h>

// Pulse widths are microseconds. Position names describe commands, never feedback.
struct Profile {
  bool confirmed;
  int low, neutral, high;
  bool valid() const {
    return confirmed && 500 <= low && low < neutral && neutral < high && high <= 2500;
  }
};

struct Release {
  enum State { LOCKED, CALIBRATING, HOLDING, ARMED, RELEASED, FAULT };
  Profile profile;
  State state = LOCKED;
  int us = 0, hold = 0, clear = 0;
  uint32_t changed = 0, moved = 0, armed = 0;
  bool raw = true, pressed = true;

  explicit Release(Profile p) : profile(p) {}

  const char *name() const {
    static const char *names[] = {"LOCKED", "CALIBRATING", "HOLDING", "ARMED", "RELEASED", "FAULT"};
    return names[state];
  }
  void stop(bool fault = false) {
    state = fault ? FAULT : LOCKED;
    us = hold = clear = 0;
  }
  void move(int width, uint32_t now) {
    us = width;
    moved = now;
  }
  bool settled(uint32_t now) const { return now - moved >= 1200; }

  bool command(const char *cmd, uint32_t now) {
    if (!strcmp(cmd, "STOP")) {
      stop();
      return true;
    }
    if (state == FAULT || !profile.valid() || raw || pressed || now - changed < 40) return false;
    if (state == LOCKED && !strcmp(cmd, "CAL")) {
      state = CALIBRATING;
      move(profile.neutral, now);
      return true;
    }
    if (state == CALIBRATING) {
      if ((!strcmp(cmd, "+") || !strcmp(cmd, "-")) && now - moved >= 100) {
        const int next = us + (cmd[0] == '+' ? 5 : -5);
        if (next < profile.low || next > profile.high) return false;
        move(next, now);
        return true;
      }
      if (!settled(now)) return false;
      if (!strcmp(cmd, "SET_HOLD")) { hold = us; return true; }
      if (!strcmp(cmd, "SET_CLEAR")) { clear = us; return true; }
    }
    if (!strcmp(cmd, "RESET") && settled(now) && hold && clear && hold != clear &&
        (state == CALIBRATING || state == RELEASED)) {
      state = HOLDING;
      move(hold, now);
      return true;
    }
    if (!strcmp(cmd, "ARM") && state == HOLDING && settled(now)) {
      state = ARMED;
      armed = now;
      return true;
    }
    return false;
  }

  void sample(bool down, uint32_t now) {
    if (state == ARMED && now - armed >= 30000) state = HOLDING;
    if (raw != down) {
      raw = down;
      changed = now;
    }
    if (pressed != raw && now - changed >= 40) {
      pressed = raw;
      if (state == ARMED && pressed) {
        state = RELEASED;
        move(clear, now);
      }
    }
  }
};
