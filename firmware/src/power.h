// Batterie (pont diviseur) et veille profonde avec reveil par l'IMU.
#pragma once

#include <Arduino.h>

void batteryBegin();
float batteryVoltage();      // 0 si pas de mesure
bool batteryLow();
bool powerWokeFromMotion();
bool powerOnUsb();           // moniteur serie USB ouvert : pas de veille (developpement)
[[noreturn]] void powerSleep();
