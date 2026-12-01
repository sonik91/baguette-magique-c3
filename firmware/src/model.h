// Modele de reconnaissance charge depuis la flash (LittleFS, /model.bin) : on ajoute des
// gestes en envoyant un nouveau fichier, sans recompiler le firmware.
//
// Le modele est entraine avec TensorFlow (tools/train.py) puis exporte dans un format simple
// lu par ce petit moteur : Conv1D (padding same), MaxPool1D, GlobalAveragePooling1D, Dense,
// ReLU, Softmax. Format detaille dans tools/wandmodel.py.
#pragma once

#include <Arduino.h>
#include <ArduinoJson.h>
#include "sampler.h"

struct Prediction {
  int index = -1;
  String label;
  float confidence = 0;
  bool isSpell = false;  // libelle connu qui ne commence pas par '_'
};

bool modelLoad(const char* path);   // remplace le modele courant si le fichier est valide
bool modelLoaded();
bool modelPredict(const Gesture& g, Prediction& p);
void modelInfo(JsonObject o);       // libelles, taille, date d'entrainement
