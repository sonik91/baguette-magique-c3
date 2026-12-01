#include "led.h"
#include <driver/gpio.h>
#include "config.h"

struct Key { uint16_t ms; float level; };

// Chaque effet : points (temps, niveau 0..1) relies lineairement
static const Key K_WAKE[] = {{0, 0}, {250, 0.5f}, {600, 0}};
static const Key K_CONNECTED[] = {{0, 0}, {40, 0.6f}, {160, 0}};
static const Key K_CAST[] = {{0, 1}, {120, 1}, {900, 0}};
static const Key K_REJECT[] = {{0, 0.15f}, {60, 0}, {140, 0.15f}, {200, 0}};
static const Key K_RECORDED[] = {{0, 0.8f}, {80, 0.8f}, {81, 0}, {180, 0}, {181, 0.8f}, {260, 0.8f}, {261, 0}};
static const Key K_LOW[] = {{0, 0.5f}, {70, 0.5f}, {71, 0}, {200, 0}, {201, 0.5f}, {270, 0.5f},
                            {271, 0}, {400, 0}, {401, 0.5f}, {470, 0.5f}, {471, 0}};

static const Key K_TEST[] = {{0, 1}, {3000, 1}, {3001, 0}, {3400, 0}, {3401, 1}, {3700, 1}, {3701, 0},
                             {4000, 0}, {4001, 1}, {4300, 1}, {4301, 0}, {4600, 0}, {4601, 1}, {4900, 1},
                             {4901, 0}, {5200, 0}, {5201, 1}, {5500, 1}, {5501, 0}, {5800, 0}, {5801, 1},
                             {6100, 1}, {6101, 0}};

static const Key* keys = nullptr;
static size_t nKeys = 0;
static uint32_t start = 0;
static bool learning = false, configMode = false, charging = false;
static int lastDuty = -1;

#define N(a) (sizeof(a) / sizeof(a[0]))

void ledBegin() {
  gpio_hold_dis((gpio_num_t)PIN_LED);
  ledcAttach(PIN_LED, 5000, 10);
  ledcWrite(PIN_LED, 0);
}

void ledPlay(LedEffect e) {
  switch (e) {
    case LED_WAKE: keys = K_WAKE; nKeys = N(K_WAKE); break;
    case LED_CONNECTED: keys = K_CONNECTED; nKeys = N(K_CONNECTED); break;
    case LED_CAST: keys = K_CAST; nKeys = N(K_CAST); break;
    case LED_REJECT: keys = K_REJECT; nKeys = N(K_REJECT); break;
    case LED_RECORDED: keys = K_RECORDED; nKeys = N(K_RECORDED); break;
    case LED_LOW_BATTERY: keys = K_LOW; nKeys = N(K_LOW); break;
    case LED_TEST: keys = K_TEST; nKeys = N(K_TEST); break;
    default: keys = nullptr; nKeys = 0; break;
  }
  start = millis();
  ledPoll();
}

bool ledBusy() { return keys != nullptr; }
void ledSetLearning(bool on) { learning = on; }
void ledSetConfigMode(bool on) { configMode = on; }
void ledSetCharging(bool on) { charging = on; }

static float background(uint32_t now) {
  if (configMode) return (now / 500) % 2 ? 0.3f : 0;
  if (charging) return 0.12f;
  if (learning) return 0.04f + 0.08f * (0.5f + 0.5f * sinf(now * 0.0021f));  // ~3 s
  return 0;
}

void ledPoll() {
  uint32_t now = millis();
  float level = background(now);
  if (keys) {
    uint32_t t = now - start;
    if (t >= keys[nKeys - 1].ms) {
      keys = nullptr;
    } else {
      for (size_t i = 1; i < nKeys; i++) {
        if (t <= keys[i].ms) {
          const Key& a = keys[i - 1];
          const Key& b = keys[i];
          float f = b.ms > a.ms ? (float)(t - a.ms) / (b.ms - a.ms) : 1;
          level = max(level, a.level + (b.level - a.level) * f);
          break;
        }
      }
    }
  }
  int duty = (int)(level * level * 1023 + 0.5f);  // correction gamma ~2
  if (duty != lastDuty) {
    ledcWrite(PIN_LED, duty);
    lastDuty = duty;
  }
}

void ledShutdown() {
  ledcDetach(PIN_LED);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  gpio_hold_en((gpio_num_t)PIN_LED);
  gpio_deep_sleep_hold_en();
}
