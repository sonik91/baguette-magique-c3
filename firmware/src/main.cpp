// Baguette magique C3 - ESP32-C3 SuperMini + LSM6DS3 + LX-LBC3 + 18650
//
// Reveil par mouvement -> Wi-Fi -> gestes decoupes entre deux immobilites -> modele
// (fichier /model.bin) -> sort envoye au webhook et a Sinric Pro (Alexa, Google Home).
// Mode apprentissage : chaque geste est enregistre et publie (page web, tools/collect.py)
// pour enrichir le jeu de donnees et entrainer un nouveau modele (tools/train.py).
// Veille profonde apres 15 min sans geste.
//
// Commandes serie (115200) :
//   i  etat        l  apprentissage on/off      n  libelle d'apprentissage suivant (saisi)
//   s  veille      w  oublier le Wi-Fi           r  redemarrer
//   t  sort de test

#include <Arduino.h>
#include <LittleFS.h>
#include "config.h"
#include "imu.h"
#include "led.h"
#include "model.h"
#include "net.h"
#include "notify.h"
#include "power.h"
#include "sampler.h"
#include "settings.h"
#include "wand.h"
#include "web.h"

static Gesture gesture;  // gros tampon : en statique, pas sur la pile
static bool sleepBlockedReported = false;
static uint32_t lastBatteryCheck = 0;

[[noreturn]] static void fatal(const char* msg) {
  Serial.println(msg);
  for (int i = 0; i < 20; i++) {
    ledPlay(LED_REJECT);
    uint32_t t = millis();
    while (millis() - t < 500) ledPoll();
  }
  powerSleep();
}

static void lowBatterySleep() {
  Serial.printf("Batterie faible (%.2f V) : veille\n", batteryVoltage());
  ledPlay(LED_LOW_BATTERY);
  while (ledBusy()) ledPoll();
  powerSleep();
}

static void printStatus() {
  JsonDocument d;
  wandStatus(d.to<JsonObject>());
  serializeJsonPretty(d, Serial);
  Serial.println();
}

static void handleSerial() {
  if (!Serial.available()) return;
  char c = Serial.read();
  switch (c) {
    case 'i': printStatus(); break;
    case 'l': wandSetMode(wandMode() == MODE_LEARNING ? MODE_NORMAL : MODE_LEARNING, "serie"); break;
    case 'n': {
      Serial.println(F("Libelle ?"));
      String l = Serial.readStringUntil('\n');
      wandSetLearnLabel(l);
      Serial.printf("Libelle : %s\n", wandLearnLabel().c_str());
      break;
    }
    case 's': powerSleep();
    case 'w':
      settings.ssid = "";
      settings.pass = "";
      settingsSave();
      ESP.restart();
    case 'r': ESP.restart();
    case 't': wandTestSpell("test"); break;
  }
}

void setup() {
  bool woke = powerWokeFromMotion();
  Serial.begin(115200);
  ledBegin();
  ledPlay(LED_WAKE);
  batteryBegin();
  settingsLoad();
  if (batteryLow()) lowBatterySleep();

  if (!imuBegin()) fatal("Erreur : LSM6DS3 introuvable (cablage SDA/SCL ?)");
  samplerStart();

  if (!LittleFS.begin(true)) Serial.println(F("LittleFS indisponible"));
  bool model = modelLoad(MODEL_PATH);

  netBegin();
  webBegin();
  Serial.printf("\nBaguette %s - %s, %s, IMU %s, modele %s\n", FW_VERSION, settings.name.c_str(),
                woke ? "reveil par mouvement" : "demarrage", imuModel(), model ? "charge" : "absent");
}

void loop() {
  handleSerial();
  netLoop();
  webLoop();
  notifyLoop();

  if (samplerPoll(gesture)) wandHandleGesture(gesture);
  ledSetCharging(samplerInGesture());
  ledPoll();

  if (millis() - lastBatteryCheck > 30000) {
    lastBatteryCheck = millis();
    if (batteryLow()) lowBatterySleep();
  }

  // Veille apres sleepMin sans geste ; pas pendant un envoi, ni avec le moniteur serie ouvert
  bool idle = millis() - samplerLastActivityMs() > (uint32_t)settings.sleepMin * 60000UL;
  if (idle && !webBusy() && !ledBusy()) {
    if (!powerOnUsb()) powerSleep();
    if (!sleepBlockedReported) {
      Serial.println(F("Veille bloquee : moniteur serie USB ouvert. Tape 's' pour tester la veille."));
      sleepBlockedReported = true;
    }
  } else if (!idle) {
    sleepBlockedReported = false;
  }
  delay(2);
}
