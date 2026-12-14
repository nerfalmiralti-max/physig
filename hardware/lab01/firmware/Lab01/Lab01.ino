#include <Arduino.h>
#include "controller.h"

// Conditional reference only. Verify actual board, supply, signal and servo pulse range first.
// Replace zeros with the measured safe low, neutral and high limits, in microseconds.
constexpr Profile profile{false, 0, 0, 0};
constexpr uint8_t pwmPin = 18, buttonPin = 27;
constexpr uint32_t hz = 50, bits = 14;
Release rig(profile);
bool connected = false;
int lastUs = 0;
char line[20];
size_t used = 0;
bool invalidLine = false;

void report() {
  Serial.printf("%lu ms %s command=%d hold=%d clear=%d us button=%d\n",
                (unsigned long)millis(), rig.name(), rig.us, rig.hold, rig.clear, rig.pressed);
}

void disableOutput() {
  if (connected) {
    ledcWrite(pwmPin, 0);
    ledcDetach(pwmPin);
  }
  connected = false;
  lastUs = 0;
  pinMode(pwmPin, OUTPUT);
  digitalWrite(pwmPin, LOW);
}

void updateOutput() {
  if (lastUs == rig.us) return;
  if (!rig.us) { disableOutput(); return; }
  if (!connected) connected = ledcAttach(pwmPin, hz, bits);
  const uint32_t duty = (uint32_t(rig.us) * (1UL << bits) + 10000) / 20000;
  if (!connected || !ledcWrite(pwmPin, duty)) {
    disableOutput();
    rig.stop(true);
    Serial.println("PWM fault. Isolate power, unload and inspect.");
  } else {
    lastUs = rig.us;
  }
}

void setup() {
  Serial.begin(115200);
  if (profile.valid()) {
    disableOutput();
    pinMode(buttonPin, INPUT_PULLUP);
  } else {
    Serial.println("Profile unverified. No pin assignments activated.");
  }
  report();
}

void loop() {
  const auto previous = rig.state;
  const bool down = profile.valid() && digitalRead(buttonPin) == LOW;
  rig.sample(down, millis());
  if (previous != rig.state) { updateOutput(); report(); }
  if (Serial.available() <= 0) return;
  const int c = Serial.read();
  if (c == '\n' || c == '\r') {
    line[used] = 0;
    if (used || invalidLine) {
      if (invalidLine || (strcmp(line, "STATUS") && !rig.command(line, millis())))
        Serial.println("Rejected");
      updateOutput();
      report();
    }
    used = 0;
    invalidLine = false;
  } else if (used < sizeof(line) - 1 && c >= 32 && c <= 126) {
    line[used++] = char(c);
  } else {
    invalidLine = true;
  }
}
