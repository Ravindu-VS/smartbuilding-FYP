
/*
  SMART BUILDING - ROOM 101
  Copy this file to secrets.h and replace all placeholders.
*/

#pragma once

// Two Wi-Fi networks: the board tries the first, and after 15 s without a connection the second, then again.
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#define WIFI_SSID_2 ""                      // optional second network
#define WIFI_PASSWORD_2 ""
// Broker = the Pi. An IP address, or the Pi's mDNS name ("<hostname>.local") when its address can change.
#define MQTT_BROKER_IP "192.168.1.100"
#define MQTT_BROKER_IP_2 ""                 // broker on the second network; empty = same as MQTT_BROKER_IP
#define MQTT_PORT 1883
// Pi container stack (infrastructure/pi): user "device", password = MQTT_DEVICE_PASSWORD from the Pi's .env.
// A broker without passwords (the old native set-up): leave both empty.
#define MQTT_USERNAME "device"
#define MQTT_PASSWORD "YOUR_MQTT_DEVICE_PASSWORD"
