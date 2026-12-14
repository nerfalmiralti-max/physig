#include "../firmware/Lab01/controller.h"
#include <assert.h>
#include <stdio.h>

int main() {
  // Synthetic controller inputs only. These are not specifications for any real actuator.
  Release unverified({false, 1400, 1500, 1600});
  unverified.sample(false, 1);
  unverified.sample(false, 45);
  assert(!unverified.command("CAL", 90) && unverified.us == 0);
  assert(!(Profile{true, 0, 0, 0}.valid()));
  Release r({true, 1495, 1500, 1505});
  r.sample(true, 500);
  assert(!r.command("CAL", 520));
  r.sample(false, 530);
  r.sample(false, 570);
  assert(r.command("CAL", 600) && r.us == 1500);
  assert(!r.command("ARM", 601));
  assert(!r.command("SET_HOLD", 700));
  assert(r.command("SET_CLEAR", 1800));
  assert(r.command("SET_HOLD", 1801));
  assert(!r.command("RESET", 1802));
  assert(r.command("+", 1810));
  assert(!r.command("+", 2000));
  assert(r.command("SET_HOLD", 3010));
  assert(r.command("RESET", 3020));
  assert(!r.command("ARM", 3100));
  assert(r.command("ARM", 4300));
  r.sample(true, 4320);
  r.sample(false, 4335);
  assert(r.state == Release::ARMED);
  r.sample(true, 4336);
  r.sample(true, 4375);
  assert(r.state == Release::ARMED);
  r.sample(true, 4376);
  assert(r.state == Release::RELEASED && r.us == 1500);
  assert(!r.command("RESET", 5900));
  r.sample(false, 6000);
  r.sample(false, 6040);
  assert(!r.command("ARM", 6041));
  assert(r.command("RESET", 6100));
  assert(r.command("ARM", 7300));
  r.sample(true, 37300);
  r.sample(true, 37400);
  assert(r.state == Release::HOLDING);
  r.sample(false, 37500);
  r.sample(false, 37540);
  assert(r.command("ARM", UINT32_MAX-50));
  r.sample(true, UINT32_MAX-10);
  r.sample(true, 31);
  assert(r.state == Release::RELEASED);
  r.stop(true);
  assert(r.state == Release::FAULT && !r.us && !r.hold && !r.clear);
  assert(!r.command("CAL", 100));
  assert(r.command("STOP", 101) && r.state == Release::LOCKED);
  puts("PASS: unverified boot, bounds, settling, fresh edge, bounce, reset, timeout, wrap, fault");
}
