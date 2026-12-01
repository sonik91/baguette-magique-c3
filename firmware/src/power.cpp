#include "power.h"
#include <WiFi.h>
#include <esp_sleep.h>
#include "config.h"
#include "imu.h"
#include "led.h"
#include "notify.h"
#include "sampler.h"
#include "settings.h"

static float lastVoltage = 0;
static uint32_t lastRead = 0;

void batteryBegin() {
  analogReadResolution(12);
  analogSetPinAttenuation(PIN_VBAT, ADC_11db);
}

float batteryVoltage() {
  if (lastRead && millis() - lastRead < 5000) return lastVoltage;
  uint32_t mv = 0;
  for (int i = 0; i < 8; i++) mv += analogReadMilliVolts(PIN_VBAT);
  float v = mv / 8.0f / 1000.0f * VBAT_DIVIDER * VBAT_CAL;
  lastVoltage = v < VBAT_PRESENT_V ? 0 : v;
  lastRead = millis();
  return lastVoltage;
}

bool batteryLow() {
  float v = batteryVoltage();
  return v > 0 && v < LOW_BATTERY_V;
}

bool powerWokeFromMotion() {
  return esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_GPIO;
}

bool powerOnUsb() { return (bool)Serial; }

void powerSleep() {
  Serial.println(F("Veille profonde"));
  Serial.flush();
  samplerStop();
  notifySleep();  // Home Assistant : baguette endormie
  delay(20);
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
  ledShutdown();
  imuPrepareWake(settings.wakeMg);
  esp_deep_sleep_enable_gpio_wakeup(1ULL << PIN_IMU_INT1, ESP_GPIO_WAKEUP_GPIO_HIGH);
  esp_deep_sleep_start();
  for (;;) {}
}
