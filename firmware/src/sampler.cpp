#include "sampler.h"
#include <math.h>
#include "config.h"
#include "settings.h"

#define RING 512  // 5 s a 100 Hz

static ImuSample ring[RING];
static volatile uint32_t written = 0;  // nombre d'echantillons ecrits (tache d'acquisition)
static uint32_t processed = 0;         // nombre d'echantillons traites (boucle principale)
static volatile bool running = false;
static volatile bool readOk = false;
static TaskHandle_t task = nullptr;

enum State { IDLE, IN_GESTURE, TOO_LONG };
static State state = IDLE;
static uint32_t stillRun = 0;       // echantillons immobiles consecutifs (hors geste)
static float stillPitch = 0;        // inclinaison moyenne de la pause en cours
static uint32_t pauseLen = 0;       // derniere pause terminee : duree (echantillons)
static uint32_t pauseEnd = 0;       // ... et indice de fin
static float pausePitch = 0;
static uint32_t segStart = 0;
static uint32_t endStill = 0;       // immobilite en fin de geste
static bool segAimed = false;
static float segAimPitch = 0;
static float currentPitch = 0;
static uint32_t lastActivity = 0;

static void acquire(void*) {
  TickType_t last = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&last, pdMS_TO_TICKS(SAMPLE_MS));
    if (!running) continue;
    ImuSample s;
    if (imuRead(s)) {
      ring[written % RING] = s;
      written = written + 1;  // apres l'ecriture : la boucle ne lit que des echantillons complets
      readOk = true;
    } else {
      readOk = false;
    }
  }
}

void samplerStart() {
  lastActivity = millis();
  running = true;
  if (!task) xTaskCreate(acquire, "imu", 3072, nullptr, 5, &task);
}

void samplerStop() { running = false; }

bool samplerOk() { return readOk; }
bool samplerInGesture() { return state == IN_GESTURE; }
uint32_t samplerLastActivityMs() { return lastActivity; }
float samplerPitch() { return currentPitch; }

static float pitchOf(const ImuSample& s) {
  float along = WAND_AXIS_SIGN * s.a[WAND_AXIS];
  float o1 = s.a[(WAND_AXIS + 1) % 3], o2 = s.a[(WAND_AXIS + 2) % 3];
  return atan2f(along, sqrtf(o1 * o1 + o2 * o2)) * 57.29578f;
}

static uint32_t ms2n(uint32_t ms) { return (ms + SAMPLE_MS - 1) / SAMPLE_MS; }

static void finish(Gesture& g, uint32_t n) {
  uint32_t end = n - endStill + 1 + 2;  // garde 20 ms de la fin du mouvement
  uint32_t len = min<uint32_t>(end - segStart, GESTURE_CAPACITY);
  g.len = len;
  for (uint32_t i = 0; i < len; i++) g.samples[i] = ring[(segStart + i) % RING];
  g.aimed = segAimed;
  g.aimPitch = segAimPitch;
  g.endPitch = currentPitch;
  g.endMs = millis();
}

bool samplerPoll(Gesture& g) {
  uint32_t w = written;
  if (w - processed > RING - 64) {
    // boucle restee bloquee trop longtemps : on repart des donnees recentes
    processed = w - 16;
    state = IDLE;
    stillRun = 0;
  }
  const float stillDps = settings.stillDps;
  while (processed < w) {
    uint32_t n = processed++;
    const ImuSample& s = ring[n % RING];
    float gm = sqrtf(s.g[0] * s.g[0] + s.g[1] * s.g[1] + s.g[2] * s.g[2]);
    bool still = gm < stillDps;
    currentPitch = pitchOf(s);

    switch (state) {
      case IDLE:
        if (still) {
          stillPitch = stillRun == 0 ? currentPitch : 0.9f * stillPitch + 0.1f * currentPitch;
          stillRun++;
        } else if (stillRun > 0) {
          pauseLen = stillRun;
          pauseEnd = n;
          pausePitch = stillPitch;
          stillRun = 0;
        }
        if (gm > MOTION_START_DPS) {
          // la pause compte si elle finit juste avant le geste (montee de la rotation)
          segAimed = pauseLen >= ms2n(settings.aimMinMs) && n - pauseEnd <= ms2n(300);
          segAimPitch = pausePitch;
          pauseLen = 0;
          segStart = n - min<uint32_t>(n, ms2n(PREROLL_MS));
          endStill = 0;
          state = IN_GESTURE;
          lastActivity = millis();
        }
        break;

      case IN_GESTURE:
        endStill = still ? endStill + 1 : 0;
        if (n - segStart + 1 > ms2n(GESTURE_MAX_MS)) {
          state = TOO_LONG;  // pas un sort : on attend la prochaine immobilite
          break;
        }
        if (endStill >= ms2n(settings.endStillMs)) {
          state = IDLE;
          stillRun = endStill;  // la pause qui suit le geste peut viser le suivant
          stillPitch = currentPitch;
          uint32_t len = n - endStill + 3 - segStart;
          if (len >= ms2n(GESTURE_MIN_MS)) {
            finish(g, n);
            return true;
          }
        }
        break;

      case TOO_LONG:
        endStill = still ? endStill + 1 : 0;
        if (endStill >= ms2n(settings.endStillMs)) {
          state = IDLE;
          stillRun = endStill;
          stillPitch = currentPitch;
        }
        break;
    }
  }
  return false;
}
