// Effets de la LED du bout (une seule LED, en PWM), sans bloquer la boucle.
#pragma once

#include <Arduino.h>

enum LedEffect {
  LED_OFF,
  LED_WAKE,        // reveil : montee douce puis extinction
  LED_CONNECTED,   // Wi-Fi connecte : bref eclat
  LED_CAST,        // sort reconnu : eclat puis lente extinction
  LED_REJECT,      // geste non reconnu / ignore : deux faibles scintillements
  LED_RECORDED,    // apprentissage : geste enregistre, double clignotement
  LED_LOW_BATTERY, // trois clignotements
  LED_TEST,        // test : 3 s pleine puissance puis 5 clignotements
};

void ledBegin();
void ledPlay(LedEffect e);
void ledPoll();              // a appeler souvent
bool ledBusy();
void ledSetLearning(bool on);   // respiration lente en fond tant que le mode apprentissage dure
void ledSetConfigMode(bool on); // clignotement 1 Hz : point d'acces de configuration ouvert
void ledSetCharging(bool on);   // lueur pendant un geste en cours
void ledShutdown();             // eteinte et maintenue pendant la veille profonde
