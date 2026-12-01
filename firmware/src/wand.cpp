#include "wand.h"
#include "config.h"
#include "led.h"
#include "model.h"
#include "net.h"
#include "notify.h"
#include "power.h"
#include "settings.h"
#include "web.h"

static WandMode mode = MODE_NORMAL;
static String learnLabel = "geste";
static String lastSpell;
static float lastConfidence = 0;
static uint32_t lastSpellMs = 0;

// Gestes enregistres en apprentissage (memoire tournante). Stockage compact : mg et 0,1 dps.
struct Recorded {
  uint32_t id = 0;
  String label;
  String prediction;
  float confidence = 0;
  bool aimed = false;
  float aimPitch = 0, endPitch = 0;
  uint16_t len = 0;
  int16_t data[GESTURE_CAPACITY][6];
};
static Recorded slots[LEARN_SLOTS];
static uint32_t nextId = 1;

WandMode wandMode() { return mode; }
String wandLearnLabel() { return learnLabel; }
uint32_t wandLastGestureId() { return nextId - 1; }

static String modeName(WandMode m) { return m == MODE_LEARNING ? "learning" : "normal"; }

static void broadcastMode() {
  JsonDocument d;
  d["event"] = "mode";
  d["mode"] = modeName(mode);
  d["label"] = learnLabel;
  String s;
  serializeJson(d, s);
  webBroadcast(s);
}

void wandSetMode(WandMode m, const char* source) {
  bool changed = m != mode;
  mode = m;
  ledSetLearning(m == MODE_LEARNING);
  if (changed) {
    Serial.printf("Mode %s (%s)\n", modeName(m).c_str(), source);
    notifyLearningState(m == MODE_LEARNING);
  }
  broadcastMode();
  notifyStatusChanged();
}

void wandSetLearnLabel(const String& label) {
  String l = label;
  l.trim();
  if (l.length()) learnLabel = l;
  broadcastMode();
  notifyStatusChanged();
}

static void pushEvent(const char* event, const Prediction& p, const Gesture& g) {
  JsonDocument d;
  d["event"] = event;
  d["label"] = p.label;
  d["confidence"] = p.confidence;
  d["aimed"] = g.aimed;
  d["pitch"] = g.aimPitch;
  d["ms"] = g.len * SAMPLE_MS;
  String s;
  serializeJson(d, s);
  webBroadcast(s);
}

static void record(const Gesture& g, const Prediction& p) {
  Recorded& r = slots[nextId % LEARN_SLOTS];
  r.id = nextId++;
  r.label = learnLabel;
  r.prediction = p.label;
  r.confidence = p.confidence;
  r.aimed = g.aimed;
  r.aimPitch = g.aimPitch;
  r.endPitch = g.endPitch;
  r.len = g.len;
  for (uint16_t i = 0; i < g.len; i++) {
    for (int c = 0; c < 3; c++) {
      r.data[i][c] = (int16_t)constrain(lroundf(g.samples[i].a[c] * 1000), -32768, 32767);
      r.data[i][3 + c] = (int16_t)constrain(lroundf(g.samples[i].g[c] * 10), -32768, 32767);
    }
  }
}

static void appendJson(const Recorded& r, String& s) {
  s.reserve(s.length() + 260 + r.len * 44);
  s += "{\"event\":\"gesture\",\"id\":";
  s += r.id;
  s += ",\"label\":\"";
  s += r.label;  // libelle saisi par l'utilisateur, sans guillemets (filtre dans web.cpp)
  s += "\",\"prediction\":\"";
  s += r.prediction;
  s += "\",\"confidence\":";
  s += String(r.confidence, 3);
  s += ",\"aimed\":";
  s += r.aimed ? "true" : "false";
  s += ",\"aimPitch\":";
  s += String(r.aimPitch, 1);
  s += ",\"endPitch\":";
  s += String(r.endPitch, 1);
  s += ",\"rate\":";
  s += SAMPLE_HZ;
  s += ",\"columns\":[\"ax\",\"ay\",\"az\",\"gx\",\"gy\",\"gz\"],\"units\":[\"mg\",\"mg\",\"mg\",\"0.1dps\",\"0.1dps\",\"0.1dps\"],\"samples\":[";
  char buf[64];
  for (uint16_t i = 0; i < r.len; i++) {
    snprintf(buf, sizeof(buf), "%s[%d,%d,%d,%d,%d,%d]", i ? "," : "", r.data[i][0], r.data[i][1],
             r.data[i][2], r.data[i][3], r.data[i][4], r.data[i][5]);
    s += buf;
  }
  s += "]}";
}

bool wandGestureJson(uint32_t since, String& out) {
  const Recorded* best = nullptr;
  for (const Recorded& r : slots)
    if (r.id > since && (!best || r.id < best->id)) best = &r;
  if (!best) return false;
  appendJson(*best, out);
  return true;
}

static void cast(const String& label, float confidence, bool aimed, float pitch) {
  ledPlay(LED_CAST);
  lastSpell = label;
  lastConfidence = confidence;
  lastSpellMs = millis();
  notifySpell(label, confidence, aimed, pitch);
  Serial.printf("Sort : %s (%.0f %%)%s\n", label.c_str(), confidence * 100,
                aimed ? (String(", inclinaison ") + String(pitch, 0) + " deg").c_str() : ", sans visee");
}

void wandHandleGesture(const Gesture& g) {
  Prediction p;
  bool predicted = modelPredict(g, p);

  if (mode == MODE_LEARNING) {
    record(g, p);
    ledPlay(LED_RECORDED);
    String s;
    appendJson(slots[(nextId - 1) % LEARN_SLOTS], s);
    webBroadcast(s);
    Serial.printf("Geste #%lu enregistre (%s, %u ms) ; modele : %s %.0f %%\n", (unsigned long)(nextId - 1),
                  learnLabel.c_str(), g.len * SAMPLE_MS, predicted ? p.label.c_str() : "-", p.confidence * 100);
    return;
  }

  if (!predicted || !p.isSpell || p.confidence < settings.threshold) {
    ledPlay(LED_REJECT);
    pushEvent("unknown", p, g);
    Serial.printf("Geste non reconnu (%s %.0f %%)\n", predicted ? p.label.c_str() : "pas de modele", p.confidence * 100);
    return;
  }
  if (!g.aimed && settings.ignoreUnaimed) {
    // souvent le mouvement qui leve la baguette vers la cible
    ledPlay(LED_REJECT);
    pushEvent("ignored", p, g);
    Serial.printf("Sort %s ignore : pas de pause de visee\n", p.label.c_str());
    return;
  }
  pushEvent("spell", p, g);
  cast(p.label, p.confidence, g.aimed, g.aimPitch);
}

void wandTestSpell(const String& label) {
  cast(label, 1.0f, true, samplerPitch());
}

void wandStatus(JsonObject o) {
  o["id"] = deviceId();
  o["firmware"] = FW_VERSION;
  o["sleepMin"] = settings.sleepMin;
  o["name"] = settings.name;
  o["mode"] = modeName(mode);
  o["learnLabel"] = learnLabel;
  o["battery"] = batteryVoltage();
  o["pitch"] = samplerPitch();
  o["imuOk"] = samplerOk();
  o["uptime"] = millis() / 1000;
  o["sleepIn"] = (int32_t)(settings.sleepMin * 60 - (millis() - samplerLastActivityMs()) / 1000);
  o["ip"] = netIp();
  o["lastGestureId"] = wandLastGestureId();
  if (lastSpell.length()) {
    o["lastSpell"] = lastSpell;
    o["lastSpellAgo"] = (millis() - lastSpellMs) / 1000;
  }
  modelInfo(o["model"].to<JsonObject>());
  notifyStatus(o["integrations"].to<JsonObject>());
}
