// Acquisition IMU a 100 Hz dans une tache FreeRTOS (le Wi-Fi peut bloquer la boucle sans
// perdre d'echantillon) et decoupe des gestes : pause de visee -> mouvement -> immobilite.
#pragma once

#include "imu.h"

#define GESTURE_CAPACITY 320   // echantillons max d'un geste (3 s + pre-roll)

struct Gesture {
  uint16_t len = 0;
  ImuSample samples[GESTURE_CAPACITY];
  bool aimed = false;      // pause de visee avant le geste
  float aimPitch = 0;      // inclinaison pendant la pause (degres, + = pointe en haut)
  float endPitch = 0;      // inclinaison a la fin du geste
  uint32_t endMs = 0;
};

void samplerStart();
void samplerStop();
// Traite les nouveaux echantillons ; vrai quand un geste vient de se terminer (rempli dans g).
bool samplerPoll(Gesture& g);
bool samplerInGesture();          // mouvement en cours (pour l'effet lumineux)
uint32_t samplerLastActivityMs(); // dernier geste commence (veille)
float samplerPitch();             // inclinaison actuelle
bool samplerOk();
