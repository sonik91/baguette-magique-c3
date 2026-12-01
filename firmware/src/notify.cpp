#include "notify.h"
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <SinricPro.h>
#include <SinricProContactsensor.h>
#include <SinricProSwitch.h>
#include <vector>
#include "config.h"
#include <LittleFS.h>
#include "power.h"
#include "sampler.h"
#include "settings.h"
#include "wand.h"

// ---------------------------------------------------------------- webhook
// Envoi dans une tache a part : la boucle (LED, WebSocket) ne s'arrete pas pendant la requete.
static QueueHandle_t hookQueue = nullptr;
static volatile int lastHookCode = 0;
static uint32_t hookCount = 0;

String deviceId() {
  static String id;
  if (id.isEmpty()) {
    uint8_t mac[6];
    WiFi.macAddress(mac);
    char buf[13];
    snprintf(buf, sizeof(buf), "%02x%02x%02x%02x%02x%02x", mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
    id = buf;
  }
  return id;
}

static int postHook(const String& body, uint16_t timeoutMs) {
  String url = settings.webhookUrl;
  if (url.isEmpty() || !WiFi.isConnected()) return 0;
  HTTPClient http;
  WiFiClientSecure secure;
  WiFiClient plain;
  bool ok;
  if (url.startsWith("https://")) {
    secure.setInsecure();  // reseau local / certificats auto-signes
    ok = http.begin(secure, url);
  } else {
    ok = http.begin(plain, url);
  }
  if (!ok) return -100;
  http.setConnectTimeout(timeoutMs);
  http.setTimeout(timeoutMs);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(body);
  http.end();
  return code;
}

static void hookWorker(void*) {
  for (;;) {
    String* body = nullptr;
    if (xQueueReceive(hookQueue, &body, portMAX_DELAY) != pdTRUE || !body) continue;
    if (settings.webhookUrl.length() && WiFi.isConnected()) {
      lastHookCode = postHook(*body, 4000);
      Serial.printf("Webhook : %d\n", lastHookCode);
    }
    delete body;
  }
}

static void queueHook(JsonDocument& d) {
  if (settings.webhookUrl.isEmpty() || !hookQueue) return;
  d["id"] = deviceId();
  d["device"] = settings.name;
  String* body = new String();
  serializeJson(d, *body);
  if (xQueueSend(hookQueue, &body, 0) != pdTRUE) delete body;
}

// Etat complet (batterie, mode, modele...) : au reveil et a chaque changement.
static bool statusPending = true;

static void statusLoop() {
  if (!statusPending || !hookQueue || settings.webhookUrl.isEmpty() || !WiFi.isConnected()) return;
  statusPending = false;
  JsonDocument d;
  d["event"] = "status";
  wandStatus(d["status"].to<JsonObject>());
  queueHook(d);
}

void notifyStatusChanged() { statusPending = true; }

void notifySleep() {
  if (settings.webhookUrl.isEmpty() || !WiFi.isConnected()) return;
  JsonDocument d;
  d["event"] = "sleep";
  d["id"] = deviceId();
  d["device"] = settings.name;
  d["battery"] = batteryVoltage();
  String body;
  serializeJson(d, body);
  postHook(body, 1500);
}

// Catalogue des sorts (dessins) : envoye une fois par reveil, quand la baguette ne fait rien,
// pour que Home Assistant ait toujours la liste a jour (ajouts comme suppressions).
static bool catalogPending = true;

static void catalogLoop() {
  if (!catalogPending || !hookQueue || settings.webhookUrl.isEmpty() || !WiFi.isConnected()) return;
  if (samplerInGesture() || millis() - samplerLastActivityMs() < CATALOG_IDLE_MS) return;
  if (statusPending || uxQueueMessagesWaiting(hookQueue)) return;  // etat et sorts d'abord
  catalogPending = false;
  String* body = new String();
  body->reserve(1024);
  *body = "{\"event\":\"catalog\",\"id\":\"";
  *body += deviceId();
  *body += "\",\"device\":\"";
  *body += settings.name;
  *body += "\",\"spells\":";
  File f = LittleFS.open(SPELLS_PATH, "r");
  if (f && f.size() > 1) {
    body->reserve(f.size() + 128);
    *body += f.readString();
  } else {
    *body += "{}";
  }
  if (f) f.close();
  *body += "}";
  unsigned len = body->length();  // la tache d'envoi libere body
  if (xQueueSend(hookQueue, &body, 0) != pdTRUE) {
    delete body;
    catalogPending = true;
  } else {
    Serial.printf("Catalogue des sorts envoye (%u octets)\n", len);
  }
}

void notifyCatalogChanged() { catalogPending = true; }

// ---------------------------------------------------------------- Sinric Pro
static bool sinricStarted = false;
struct Contact { String id; uint32_t closeAt; bool open; };
static std::vector<Contact> contacts;

static bool onLearnSwitch(const String&, bool& state) {
  wandSetMode(state ? MODE_LEARNING : MODE_NORMAL, "Sinric Pro");
  return true;
}

static void sinricBegin() {
  if (sinricStarted || settings.sinricKey.isEmpty() || settings.sinricSecret.isEmpty()) return;
  JsonDocument map;
  deserializeJson(map, settings.sinricMap);
  for (JsonPair kv : map.as<JsonObject>()) {
    String id = kv.value().as<const char*>();
    if (id.isEmpty()) continue;
    bool seen = false;
    for (auto& c : contacts) seen |= c.id == id;
    if (seen) continue;  // un meme capteur pour plusieurs sorts
    SinricProContactsensor& added = SinricPro[id];  // cree l'appareil
    (void)added;
    contacts.push_back({id, 0, false});
  }
  if (settings.sinricLearnId.length()) {
    SinricProSwitch& sw = SinricPro[settings.sinricLearnId];
    sw.onPowerState(onLearnSwitch);
  }
  SinricPro.onConnected([] {
    Serial.println(F("Sinric Pro connecte"));
    notifyLearningState(wandMode() == MODE_LEARNING);
  });
  SinricPro.restoreDeviceStates(false);
  SinricPro.begin(settings.sinricKey, settings.sinricSecret);
  sinricStarted = true;
}

// ---------------------------------------------------------------- API
void notifyBegin() {
  if (!hookQueue) {
    hookQueue = xQueueCreate(4, sizeof(String*));
    xTaskCreate(hookWorker, "hook", 6144, nullptr, 2, nullptr);
  }
  sinricBegin();
}

void notifyLoop() {
  statusLoop();
  catalogLoop();
  if (!sinricStarted) return;
  SinricPro.handle();
  uint32_t now = millis();
  for (auto& c : contacts) {
    if (c.open && (int32_t)(now - c.closeAt) >= 0) {
      SinricProContactsensor& cs = SinricPro[c.id];
      cs.sendContactEvent(true);  // referme : pret pour le prochain sort
      c.open = false;
    }
  }
}

void notifySpell(const String& label, float confidence, bool aimed, float pitch) {
  if (settings.webhookUrl.length() && hookQueue) {
    JsonDocument d;
    d["event"] = "spell";
    d["spell"] = label;
    d["confidence"] = round(confidence * 1000) / 1000.0;
    d["aimed"] = aimed;
    if (aimed) d["pitch"] = round(pitch * 10) / 10.0;
    d["battery"] = batteryVoltage();
    hookCount++;
    queueHook(d);
  }
  if (sinricStarted) {
    String id = settingsSinricFor(label.c_str());
    for (auto& c : contacts) {
      if (c.id != id) continue;
      SinricProContactsensor& cs = SinricPro[id];
      cs.sendContactEvent(false);  // ouvert : declenche la routine Alexa / Google Home
      c.open = true;
      c.closeAt = millis() + CONTACT_HOLD_MS;
    }
  }
}

void notifyLearningState(bool on) {
  if (!sinricStarted || settings.sinricLearnId.isEmpty() || !SinricPro.isConnected()) return;
  SinricProSwitch& sw = SinricPro[settings.sinricLearnId];
  sw.sendPowerStateEvent(on);
}

void notifyStatus(JsonObject o) {
  o["webhook"] = settings.webhookUrl.length() > 0;
  o["webhookLastCode"] = lastHookCode;
  o["webhookSent"] = hookCount;
  o["sinric"] = sinricStarted;
  o["sinricConnected"] = sinricStarted && SinricPro.isConnected();
  o["sinricSensors"] = contacts.size();
}
