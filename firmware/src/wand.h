// Logique de la baguette : mode normal (reconnaissance -> envoi du sort) et mode
// apprentissage (chaque geste est enregistre et publie pour constituer le jeu de donnees).
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include "sampler.h"

enum WandMode { MODE_NORMAL, MODE_LEARNING };

void wandSetMode(WandMode m, const char* source);
WandMode wandMode();
void wandSetLearnLabel(const String& label);
String wandLearnLabel();
void wandHandleGesture(const Gesture& g);
void wandTestSpell(const String& label);   // envoie un sort factice (essai des integrations)
void wandStatus(JsonObject o);
// Gestes enregistres en apprentissage : le plus ancien d'identifiant > since ; faux si aucun
bool wandGestureJson(uint32_t since, String& out);
uint32_t wandLastGestureId();
