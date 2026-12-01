#include "imu.h"
#include <Wire.h>
#include "config.h"

// Registres communs au LSM6DS3 (WHO_AM_I 0x69) et au LSM6DS3TR-C (0x6A)
#define REG_WHO_AM_I   0x0F
#define REG_CTRL1_XL   0x10
#define REG_CTRL2_G    0x11
#define REG_CTRL3_C    0x12
#define REG_CTRL6_C    0x15
#define REG_WAKE_SRC   0x1B
#define REG_OUTX_L_G   0x22   // gx gy gz ax ay az, 12 octets consecutifs
#define REG_TAP_CFG    0x58
#define REG_WAKE_THS   0x5B
#define REG_WAKE_DUR   0x5C
#define REG_MD1_CFG    0x5E

static const float ACC_LSB = 0.000244f;  // g / LSB a +-8 g
static const float GYR_LSB = 0.070f;     // dps / LSB a +-2000 dps

static uint8_t addr = 0;
static uint8_t who = 0;

static bool writeReg(uint8_t reg, uint8_t v) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(v);
  return Wire.endTransmission() == 0;
}

static bool readRegs(uint8_t reg, uint8_t* buf, size_t n) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, (uint8_t)n) != n) return false;
  for (size_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

static uint8_t readReg(uint8_t reg) {
  uint8_t v = 0;
  readRegs(reg, &v, 1);
  return v;
}

const char* imuModel() {
  return who == 0x69 ? "LSM6DS3" : who == 0x6A ? "LSM6DS3TR-C" : "?";
}

bool imuBegin() {
  Wire.begin(PIN_SDA, PIN_SCL, 400000);
  for (uint8_t a : {0x6A, 0x6B}) {
    addr = a;
    who = readReg(REG_WHO_AM_I);
    if (who == 0x69 || who == 0x6A) break;
    who = 0;
  }
  if (!who) return false;
  writeReg(REG_CTRL3_C, 0x01);  // reinitialisation logicielle
  delay(20);
  readReg(REG_WAKE_SRC);        // efface un reveil verrouille
  writeReg(REG_MD1_CFG, 0x00);
  writeReg(REG_TAP_CFG, 0x00);
  bool ok = writeReg(REG_CTRL3_C, 0x44);  // BDU + auto-increment
  ok &= writeReg(REG_CTRL6_C, 0x00);      // haute performance
  ok &= writeReg(REG_CTRL1_XL, 0x4C);     // 104 Hz, +-8 g
  ok &= writeReg(REG_CTRL2_G, 0x4C);      // 104 Hz, +-2000 dps
  delay(30);
  return ok;
}

bool imuRead(ImuSample& s) {
  uint8_t b[12];
  if (!readRegs(REG_OUTX_L_G, b, 12)) return false;
  for (int i = 0; i < 3; i++) {
    s.g[i] = (int16_t)(b[2 * i] | (b[2 * i + 1] << 8)) * GYR_LSB;
    s.a[i] = (int16_t)(b[6 + 2 * i] | (b[6 + 2 * i + 1] << 8)) * ACC_LSB;
  }
  return true;
}

void imuPrepareWake(uint16_t thresholdMg) {
  writeReg(REG_CTRL2_G, 0x00);    // gyro coupe
  writeReg(REG_CTRL6_C, 0x10);    // accelero basse consommation
  writeReg(REG_CTRL1_XL, 0x20);   // 26 Hz, +-2 g
  // INTERRUPTS_ENABLE (TR-C) / horodatage (DS3) + filtre passe-haut + reveil verrouille
  writeReg(REG_TAP_CFG, 0x91);
  uint8_t ths = constrain((thresholdMg * 64 + 1000) / 2000, 1, 63);  // LSB = 2 g / 64
  writeReg(REG_WAKE_THS, ths);
  writeReg(REG_WAKE_DUR, 0x20);   // 1 echantillon au-dessus du seuil
  writeReg(REG_MD1_CFG, 0x20);    // reveil -> INT1
  delay(100);                     // le filtre se stabilise
  readReg(REG_WAKE_SRC);          // efface un eventuel reveil pendant la configuration
}
