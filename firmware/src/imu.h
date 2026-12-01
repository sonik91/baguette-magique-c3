// LSM6DS3 / LSM6DS3TR-C en I2C : lecture accelero + gyro, et reveil par mouvement.
#pragma once

#include <Arduino.h>

struct ImuSample {
  float a[3];  // g
  float g[3];  // degres / s
};

bool imuBegin();                       // configure 104 Hz, +-8 g, +-2000 dps
bool imuRead(ImuSample& s);
const char* imuModel();
// Veille : gyro coupe, accelero basse consommation, INT1 haut (verrouille) au-dela du seuil.
void imuPrepareWake(uint16_t thresholdMg);
