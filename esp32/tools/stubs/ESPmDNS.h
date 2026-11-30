#pragma once
// Host-side stub of arduino-esp32's ESPmDNS (core 2.x and 3.x share these calls).
#include "WiFi.h"
class MDNSResponder {
 public:
  bool begin(const char*) { return true; }
  IPAddress queryHost(const char*, uint32_t = 2000) { return IPAddress(); }
};
extern MDNSResponder MDNS;
