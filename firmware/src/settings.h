// Reglages persistants (flash NVS), modifiables depuis la page web / l'API.
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>

struct Settings {
  String ssid, pass;          // Wi-Fi
  String name;                // nom mDNS (http://<name>.local)
  String adminPass;           // protege l'API de modification et l'OTA (vide = pas de protection)
  String webhookUrl;          // POST JSON a chaque sort (Home Assistant, Node-RED...)
  String sinricKey, sinricSecret;
  String sinricLearnId;       // interrupteur Sinric « mode apprentissage » (optionnel)
  String sinricMap;           // JSON {"libelle": "id capteur Sinric", ...}
  float threshold;
  float stillDps;
  uint16_t endStillMs, aimMinMs, sleepMin, wakeMg;
  bool ignoreUnaimed;
};

extern Settings settings;

void settingsLoad();
void settingsSave();
void settingsToJson(JsonObject o);  // secrets masques
// Met a jour depuis un objet JSON partiel ; renvoie faux (et err) si une valeur est invalide.
bool settingsFromJson(JsonObjectConst o, String& err, bool& wifiChanged);
// Identifiant Sinric du capteur associe a un libelle ("" si aucun)
String settingsSinricFor(const char* label);
