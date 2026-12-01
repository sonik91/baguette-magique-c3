// Envoi des sorts : webhook HTTP (Home Assistant, Node-RED...) et Sinric Pro (Alexa, Google Home).
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>

void notifyBegin();             // apres la connexion Wi-Fi
void notifyLoop();
void notifySpell(const String& label, float confidence, bool aimed, float pitch);
void notifyLearningState(bool on);  // synchronise l'interrupteur Sinric
void notifyStatus(JsonObject o);
void notifyCatalogChanged();       // dessins modifies : renvoyer le catalogue au webhook
void notifyStatusChanged();        // mode, libelle, webhook... : renvoyer l'etat au webhook
void notifySleep();                // juste avant la veille : evenement "sleep" (synchrone, court)
String deviceId();                 // identifiant unique (adresse MAC, 12 chiffres hexa)
