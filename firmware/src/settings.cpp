#include "settings.h"
#include <Preferences.h>
#include "config.h"

Settings settings;
static Preferences prefs;

static const char* SECRET_MASK = "********";

void settingsLoad() {
  prefs.begin("wand", true);
  settings.ssid = prefs.getString("ssid", "");
  settings.pass = prefs.getString("pass", "");
  settings.name = prefs.getString("name", DEVICE_NAME);
  settings.adminPass = prefs.getString("admin", "");
  settings.webhookUrl = prefs.getString("hook", "");
  settings.sinricKey = prefs.getString("sKey", "");
  settings.sinricSecret = prefs.getString("sSecret", "");
  settings.sinricLearnId = prefs.getString("sLearn", "");
  settings.sinricMap = prefs.getString("sMap", "{}");
  settings.threshold = prefs.getFloat("thr", SPELL_THRESHOLD);
  settings.stillDps = prefs.getFloat("still", STILL_DPS);
  settings.endStillMs = prefs.getUShort("endStill", END_STILL_MS);
  settings.aimMinMs = prefs.getUShort("aimMin", AIM_MIN_MS);
  settings.sleepMin = prefs.getUShort("sleep", SLEEP_AFTER_MIN);
  settings.wakeMg = prefs.getUShort("wake", WAKE_THRESHOLD_MG);
  settings.ignoreUnaimed = prefs.getBool("noAim", IGNORE_UNAIMED);
  prefs.end();
}

void settingsSave() {
  prefs.begin("wand", false);
  prefs.putString("ssid", settings.ssid);
  prefs.putString("pass", settings.pass);
  prefs.putString("name", settings.name);
  prefs.putString("admin", settings.adminPass);
  prefs.putString("hook", settings.webhookUrl);
  prefs.putString("sKey", settings.sinricKey);
  prefs.putString("sSecret", settings.sinricSecret);
  prefs.putString("sLearn", settings.sinricLearnId);
  prefs.putString("sMap", settings.sinricMap);
  prefs.putFloat("thr", settings.threshold);
  prefs.putFloat("still", settings.stillDps);
  prefs.putUShort("endStill", settings.endStillMs);
  prefs.putUShort("aimMin", settings.aimMinMs);
  prefs.putUShort("sleep", settings.sleepMin);
  prefs.putUShort("wake", settings.wakeMg);
  prefs.putBool("noAim", settings.ignoreUnaimed);
  prefs.end();
}

static const char* mask(const String& s) { return s.length() ? SECRET_MASK : ""; }

void settingsToJson(JsonObject o) {
  o["ssid"] = settings.ssid;
  o["pass"] = mask(settings.pass);
  o["name"] = settings.name;
  o["adminPass"] = mask(settings.adminPass);
  o["webhookUrl"] = settings.webhookUrl;
  o["sinricKey"] = settings.sinricKey;
  o["sinricSecret"] = mask(settings.sinricSecret);
  o["sinricLearnId"] = settings.sinricLearnId;
  JsonDocument map;
  deserializeJson(map, settings.sinricMap);
  o["sinricMap"] = map.as<JsonObjectConst>();
  o["threshold"] = settings.threshold;
  o["stillDps"] = settings.stillDps;
  o["endStillMs"] = settings.endStillMs;
  o["aimMinMs"] = settings.aimMinMs;
  o["sleepMin"] = settings.sleepMin;
  o["wakeMg"] = settings.wakeMg;
  o["ignoreUnaimed"] = settings.ignoreUnaimed;
}

// Chaine : un secret masque renvoye tel quel par la page ne remplace pas la valeur
static void str(JsonObjectConst o, const char* key, String& dst, bool secret = false) {
  if (!o[key].is<const char*>()) return;
  String v = o[key].as<const char*>();
  if (secret && v == SECRET_MASK) return;
  v.trim();
  dst = v;
}

template <typename T>
static bool num(JsonObjectConst o, const char* key, T& dst, float lo, float hi, String& err) {
  if (o[key].isNull()) return true;
  float v = o[key].as<float>();
  if (!(v >= lo && v <= hi)) {
    err = String(key) + " hors limites (" + String(lo) + " a " + String(hi) + ")";
    return false;
  }
  dst = (T)v;
  return true;
}

bool settingsFromJson(JsonObjectConst o, String& err, bool& wifiChanged) {
  Settings next = settings;
  str(o, "ssid", next.ssid);
  str(o, "pass", next.pass, true);
  str(o, "name", next.name);
  str(o, "adminPass", next.adminPass, true);
  str(o, "webhookUrl", next.webhookUrl);
  str(o, "sinricKey", next.sinricKey);
  str(o, "sinricSecret", next.sinricSecret, true);
  str(o, "sinricLearnId", next.sinricLearnId);
  if (o["sinricMap"].is<JsonObjectConst>()) {
    next.sinricMap = "";
    serializeJson(o["sinricMap"], next.sinricMap);
  }
  if (!num(o, "threshold", next.threshold, 0.0f, 1.0f, err)) return false;
  if (!num(o, "stillDps", next.stillDps, 2.0f, 200.0f, err)) return false;
  if (!num(o, "endStillMs", next.endStillMs, 50, 2000, err)) return false;
  if (!num(o, "aimMinMs", next.aimMinMs, 0, 3000, err)) return false;
  if (!num(o, "sleepMin", next.sleepMin, 1, 240, err)) return false;
  if (!num(o, "wakeMg", next.wakeMg, 50, 1900, err)) return false;
  if (o["ignoreUnaimed"].is<bool>()) next.ignoreUnaimed = o["ignoreUnaimed"];
  if (next.name.isEmpty()) next.name = DEVICE_NAME;
  wifiChanged = next.ssid != settings.ssid || next.pass != settings.pass || next.name != settings.name;
  settings = next;
  settingsSave();
  return true;
}

String settingsSinricFor(const char* label) {
  JsonDocument map;
  if (deserializeJson(map, settings.sinricMap)) return "";
  return map[label] | "";
}
