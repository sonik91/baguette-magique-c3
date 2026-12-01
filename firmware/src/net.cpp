#include "net.h"
#include <ArduinoOTA.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <WiFi.h>
#include "config.h"
#include "led.h"
#include "notify.h"
#include "settings.h"

// Memorise en RTC (survit a la veille profonde) : reconnexion sans balayage des canaux
RTC_DATA_ATTR static uint8_t savedBssid[6];
RTC_DATA_ATTR static int32_t savedChannel = 0;

static DNSServer dns;
static bool apOn = false;
static bool connected = false;
static bool servicesUp = false;
static uint32_t startMs = 0;

static String apName() {
  uint8_t mac[6];
  WiFi.macAddress(mac);
  char buf[24];
  snprintf(buf, sizeof(buf), "Baguette-%02X%02X", mac[4], mac[5]);
  return buf;
}

static void startAp() {
  if (apOn) return;
  WiFi.mode(settings.ssid.length() ? WIFI_AP_STA : WIFI_AP);
  WiFi.softAP(apName().c_str());
  dns.start(53, "*", WiFi.softAPIP());
  apOn = true;
  ledSetConfigMode(true);
  Serial.printf("Point d'acces de configuration : %s -> http://%s\n", apName().c_str(),
                WiFi.softAPIP().toString().c_str());
}

static void stopAp() {
  if (!apOn) return;
  dns.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_STA);
  apOn = false;
  ledSetConfigMode(false);
}

static void startServices() {
  if (servicesUp) return;
  servicesUp = true;
  MDNS.begin(settings.name.c_str());
  MDNS.addService("http", "tcp", 80);
  // Decouverte par Home Assistant (integration baguette_c3, zeroconf)
  MDNS.addService("baguette", "tcp", 80);
  MDNS.addServiceTxt("baguette", "tcp", "id", deviceId());
  MDNS.addServiceTxt("baguette", "tcp", "fw", FW_VERSION);
  MDNS.addServiceTxt("baguette", "tcp", "name", settings.name);
  ArduinoOTA.setHostname(settings.name.c_str());
  if (settings.adminPass.length()) ArduinoOTA.setPassword(settings.adminPass.c_str());
  ArduinoOTA.setMdnsEnabled(false);  // deja annonce ci-dessus
  ArduinoOTA.onStart([] { Serial.println(F("Mise a jour OTA...")); });
  ArduinoOTA.begin();
}

void netBegin() {
  startMs = millis();
  WiFi.persistent(false);
  WiFi.setHostname(settings.name.c_str());
  if (settings.ssid.isEmpty()) {
    startAp();
    return;
  }
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(true);  // economie d'energie (modem en veille entre les balises)
  if (savedChannel > 0) {
    WiFi.begin(settings.ssid.c_str(), settings.pass.c_str(), savedChannel, savedBssid);
  } else {
    WiFi.begin(settings.ssid.c_str(), settings.pass.c_str());
  }
}

void netLoop() {
  if (apOn) dns.processNextRequest();
  bool now = WiFi.status() == WL_CONNECTED;
  if (now && !connected) {
    connected = true;
    memcpy(savedBssid, WiFi.BSSID(), 6);
    savedChannel = WiFi.channel();
    Serial.printf("Wi-Fi connecte en %lu ms : %s\n", (unsigned long)(millis() - startMs),
                  WiFi.localIP().toString().c_str());
    ledPlay(LED_CONNECTED);
    stopAp();
    startServices();
    notifyBegin();
  } else if (!now && connected) {
    connected = false;
    Serial.println(F("Wi-Fi perdu"));
  }
  if (!connected && !apOn && millis() - startMs > WIFI_TIMEOUT_MS) {
    savedChannel = 0;  // le point d'acces a peut-etre change de canal
    WiFi.disconnect();
    WiFi.begin(settings.ssid.c_str(), settings.pass.c_str());
    startAp();  // on peut corriger le mot de passe depuis le telephone
  }
  if (servicesUp) ArduinoOTA.handle();
}

bool netConnected() { return connected; }
bool netConfigMode() { return apOn; }
String netIp() { return connected ? WiFi.localIP().toString() : apOn ? WiFi.softAPIP().toString() : ""; }
