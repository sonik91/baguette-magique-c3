#include "web.h"
#include <LittleFS.h>
#include <Update.h>
#include "led.h"
#include <WebServer.h>
#include <WebSocketsServer.h>
#include <WiFi.h>
#include "config.h"
#include "model.h"
#include "net.h"
#include "notify.h"
#include "power.h"
#include "settings.h"
#include "wand.h"
#include "web_page.h"

static WebServer server(80);
static WebSocketsServer ws(WS_PORT);
static bool uploading = false;
static bool uploadOk = false;
static String uploadError;
static File uploadFile;
static bool restartPending = false;
static uint32_t restartAt = 0;

bool webBusy() { return uploading || restartPending; }

void webBroadcast(const String& json) {
  String s = json;  // la bibliotheque demande une chaine modifiable
  ws.broadcastTXT(s);
}

static void sendJson(int code, JsonDocument& d) {
  String s;
  serializeJson(d, s);
  server.send(code, "application/json", s);
}

static void sendError(int code, const String& msg) {
  JsonDocument d;
  d["error"] = msg;
  sendJson(code, d);
}

// Modifications protegees par le mot de passe d'administration s'il est defini
static bool authorized() {
  if (settings.adminPass.isEmpty()) return true;
  if (server.authenticate("admin", settings.adminPass.c_str())) return true;
  server.requestAuthentication(BASIC_AUTH, "Baguette");
  return false;
}

static bool bodyJson(JsonDocument& d) {
  if (deserializeJson(d, server.arg("plain")) || !d.is<JsonObject>()) {
    sendError(400, "JSON attendu");
    return false;
  }
  return true;
}

// Libelle d'apprentissage : sert de nom de dossier, on garde lettres, chiffres, '_' et '-'
static String cleanLabel(String s) {
  s.trim();
  s.toLowerCase();
  String out;
  for (char c : s) {
    if (isalnum((unsigned char)c) || c == '_' || c == '-') out += c;
    else if (c == ' ') out += '_';
  }
  return out.substring(0, 32);
}

static void scheduleRestart() {
  restartPending = true;
  restartAt = millis() + 800;
}

// ---------------------------------------------------------------- routes
static void handleStatus() {
  JsonDocument d;
  wandStatus(d.to<JsonObject>());
  sendJson(200, d);
}

static void handleGetSettings() {
  JsonDocument d;
  settingsToJson(d.to<JsonObject>());
  sendJson(200, d);
}

static void handlePostSettings() {
  if (!authorized()) return;
  JsonDocument d;
  if (!bodyJson(d)) return;
  String err;
  bool wifiChanged = false;
  if (!settingsFromJson(d.as<JsonObjectConst>(), err, wifiChanged)) return sendError(400, err);
  JsonDocument r;
  r["ok"] = true;
  r["restart"] = true;  // integrations et reseau relus au redemarrage
  sendJson(200, r);
  scheduleRestart();
}

static void handleMode() {
  if (!authorized()) return;
  JsonDocument d;
  if (!bodyJson(d)) return;
  if (d["label"].is<const char*>()) {
    String l = cleanLabel(d["label"].as<const char*>());
    if (l.isEmpty()) return sendError(400, "libelle vide");
    wandSetLearnLabel(l);
  }
  if (d["mode"].is<const char*>()) {
    String m = d["mode"].as<const char*>();
    if (m == "learning") wandSetMode(MODE_LEARNING, "API");
    else if (m == "normal") wandSetMode(MODE_NORMAL, "API");
    else return sendError(400, "mode : normal ou learning");
  }
  handleStatus();
}

static void handleGestures() {
  uint32_t since = server.hasArg("since") ? server.arg("since").toInt() : 0;
  String s;
  if (!wandGestureJson(since, s)) {
    server.send(204);
    return;
  }
  server.send(200, "application/json", s);
}

static void handleTest() {
  if (!authorized()) return;
  JsonDocument d;
  deserializeJson(d, server.arg("plain"));
  String spell = d["spell"] | "test";
  wandTestSpell(spell);
  handleStatus();
}

static void handleLed() {
  if (!authorized()) return;
  ledPlay(LED_TEST);
  server.send(200, "application/json", "{\"ok\":true}");
}

// Dessins des sorts (calcules par tools/train.py) : {"lumos": "data:image/svg+xml;base64,..."}
static void handleSpellsGet() {
  File f = LittleFS.open(SPELLS_PATH, "r");
  if (!f) {
    server.send(200, "application/json", "{}");
    return;
  }
  server.streamFile(f, "application/json");
  f.close();
}

static void handleSpellsPost() {
  if (!authorized()) return;
  const String& body = server.arg("plain");
  if (body.length() > SPELLS_MAX_BYTES) return sendError(413, "trop gros");
  JsonDocument d;
  if (deserializeJson(d, body) || !d.is<JsonObject>()) return sendError(400, "JSON attendu");
  File f = LittleFS.open(SPELLS_PATH, "w");
  if (!f || f.print(body) != body.length()) {
    if (f) f.close();
    return sendError(500, "ecriture impossible");
  }
  f.close();
  notifyCatalogChanged();
  JsonDocument r;
  r["ok"] = true;
  r["spells"] = d.as<JsonObject>().size();
  sendJson(200, r);
  webBroadcast("{\"event\":\"spells\"}");
}

// Webhook programme par l'integration Home Assistant : sans redemarrage
static void handleWebhook() {
  if (!authorized()) return;
  JsonDocument d;
  if (!bodyJson(d)) return;
  String url = d["url"] | "";
  if (url.length() && !url.startsWith("http://") && !url.startsWith("https://"))
    return sendError(400, "URL http(s) attendue");
  settings.webhookUrl = url;
  settingsSave();
  notifyStatusChanged();
  notifyCatalogChanged();
  handleStatus();
}

static void handleSleep() {
  if (!authorized()) return;
  server.send(200, "application/json", "{\"ok\":true}");
  delay(100);
  powerSleep();
}

static void handleRestart() {
  if (!authorized()) return;
  server.send(200, "application/json", "{\"ok\":true}");
  scheduleRestart();
}

// Envoi du modele : ecrit dans un fichier temporaire, charge pour le verifier, puis remplace.
static void modelUpload() {
  HTTPUpload& up = server.upload();
  if (up.status == UPLOAD_FILE_START) {
    uploadOk = false;
    uploadError = "";
    if (!settings.adminPass.isEmpty() && !server.authenticate("admin", settings.adminPass.c_str())) {
      uploadError = "authentification";
      return;
    }
    uploading = true;
    uploadFile = LittleFS.open("/model.tmp", "w");
    if (!uploadFile) uploadError = "ecriture impossible";
  } else if (up.status == UPLOAD_FILE_WRITE) {
    if (uploadFile && uploadFile.write(up.buf, up.currentSize) != up.currentSize) uploadError = "flash pleine ?";
  } else if (up.status == UPLOAD_FILE_END) {
    if (uploadFile) uploadFile.close();
    uploading = false;
    if (uploadError.isEmpty()) {
      if (modelLoad("/model.tmp")) {
        LittleFS.remove(MODEL_PATH);
        LittleFS.rename("/model.tmp", MODEL_PATH);
        uploadOk = true;
      } else {
        uploadError = "modele invalide";
      }
    }
    LittleFS.remove("/model.tmp");
  } else if (up.status == UPLOAD_FILE_ABORTED) {
    if (uploadFile) uploadFile.close();
    LittleFS.remove("/model.tmp");
    uploading = false;
    uploadError = "envoi interrompu";
  }
}

static void modelUploadDone() {
  if (uploadError == "authentification") return (void)server.requestAuthentication(BASIC_AUTH, "Baguette");
  if (!uploadOk) return sendError(400, uploadError.length() ? uploadError : "aucun fichier");
  Serial.println(F("Nouveau modele charge"));
  handleStatus();
}

static void firmwareUpload() {
  HTTPUpload& up = server.upload();
  if (up.status == UPLOAD_FILE_START) {
    uploadOk = false;
    uploadError = "";
    if (!settings.adminPass.isEmpty() && !server.authenticate("admin", settings.adminPass.c_str())) {
      uploadError = "authentification";
      return;
    }
    uploading = true;
    Serial.println(F("Mise a jour du firmware..."));
    if (!Update.begin(UPDATE_SIZE_UNKNOWN)) uploadError = Update.errorString();
  } else if (up.status == UPLOAD_FILE_WRITE) {
    if (uploadError.isEmpty() && Update.write(up.buf, up.currentSize) != up.currentSize)
      uploadError = Update.errorString();
  } else if (up.status == UPLOAD_FILE_END) {
    uploading = false;
    if (uploadError.isEmpty()) {
      if (Update.end(true)) uploadOk = true;
      else uploadError = Update.errorString();
    }
  } else if (up.status == UPLOAD_FILE_ABORTED) {
    Update.abort();
    uploading = false;
    uploadError = "envoi interrompu";
  }
}

static void firmwareUploadDone() {
  if (uploadError == "authentification") return (void)server.requestAuthentication(BASIC_AUTH, "Baguette");
  if (!uploadOk) return sendError(400, uploadError.length() ? uploadError : "aucun fichier");
  server.send(200, "application/json", "{\"ok\":true,\"restart\":true}");
  scheduleRestart();
}

static void handleNotFound() {
  if (netConfigMode()) {
    // portail captif : toute adresse mene a la page de configuration
    server.sendHeader("Location", String("http://") + WiFi.softAPIP().toString() + "/", true);
    server.send(302, "text/plain", "");
    return;
  }
  sendError(404, "introuvable");
}

static void onWs(uint8_t num, WStype_t type, uint8_t*, size_t) {
  if (type != WStype_CONNECTED) return;
  JsonDocument d;
  d["event"] = "status";
  wandStatus(d["status"].to<JsonObject>());
  String s;
  serializeJson(d, s);
  ws.sendTXT(num, s);
}

void webBegin() {
  server.on("/", HTTP_GET, [] { server.send_P(200, "text/html; charset=utf-8", WEB_PAGE); });
  server.on("/api/status", HTTP_GET, handleStatus);
  server.on("/api/settings", HTTP_GET, handleGetSettings);
  server.on("/api/settings", HTTP_POST, handlePostSettings);
  server.on("/api/mode", HTTP_POST, handleMode);
  server.on("/api/gestures", HTTP_GET, handleGestures);
  server.on("/api/test", HTTP_POST, handleTest);
  server.on("/api/led", HTTP_POST, handleLed);
  server.on("/api/webhook", HTTP_POST, handleWebhook);
  server.on("/api/spells", HTTP_GET, handleSpellsGet);
  server.on("/api/spells", HTTP_POST, handleSpellsPost);
  server.on("/api/sleep", HTTP_POST, handleSleep);
  server.on("/api/restart", HTTP_POST, handleRestart);
  server.on("/api/model", HTTP_POST, modelUploadDone, modelUpload);
  server.on("/api/update", HTTP_POST, firmwareUploadDone, firmwareUpload);
  server.onNotFound(handleNotFound);
  server.begin();
  ws.begin();
  ws.onEvent(onWs);
}

void webLoop() {
  server.handleClient();
  ws.loop();
  if (restartPending && (int32_t)(millis() - restartAt) >= 0) ESP.restart();
}
