// Baguette magique C3 - constantes materielles et valeurs par defaut.
// Les valeurs marquees [R] sont les defauts des reglages : elles se changent ensuite depuis
// la page de la baguette (http://baguette.local) et sont gardees en flash (settings.cpp).
#pragma once

#include <Arduino.h>

#define FW_VERSION "0.2.0"

// ---------------------------------------------------------------- broches (SuperMini)
// GPIO0 a GPIO5 seulement peuvent reveiller le C3 depuis la veille profonde ;
// GPIO2, 8 et 9 servent au demarrage : on les evite. Schema : docs/cablage.svg
// Alimentation : 18650 -> LX-LBC3 (B+/B-) -> sortie OUT+/OUT- (5 V) -> 5V/GND de la carte.
#define PIN_SDA       6
#define PIN_SCL       7
#define PIN_IMU_INT1  3    // INT1 du LSM6DS3 : reveil par mouvement
#define PIN_LED       10   // LED 5 mm du bout : 100 ohms (rouge/orange/jaune) ou 33 ohms (blanche/bleue)
#define PIN_VBAT      1    // pont diviseur 100k / 100k sur la batterie
#define VBAT_DIVIDER  2.0f // (R haut + R bas) / R bas
#define VBAT_CAL      1.00f
#define VBAT_PRESENT_V 2.5f  // en dessous : pas de pont diviseur, pas de mesure

// ---------------------------------------------------------------- IMU
#define SAMPLE_HZ     100
#define SAMPLE_MS     (1000 / SAMPLE_HZ)
// Axe de l'IMU le long de la baguette, vers la pointe (0 = X, 1 = Y, 2 = Z) et son signe.
// Dans le modele 3D, le PCB est a plat, son grand cote le long de la baguette.
#define WAND_AXIS      0
#define WAND_AXIS_SIGN 1

// ---------------------------------------------------------------- gestes
// Un geste = un mouvement entre deux immobilites. La meme decoupe sert en apprentissage
// et en reconnaissance : les donnees enregistrees ressemblent exactement a ce que voit le modele.
#define STILL_DPS        20.0f  // [R] rotation sous laquelle la baguette est immobile
#define MOTION_START_DPS 80.0f  // un geste commence au-dessus de cette rotation
#define PREROLL_MS       120    // debut du geste un peu avant le declenchement
#define END_STILL_MS     150    // [R] le geste finit apres cette duree d'immobilite
#define GESTURE_MIN_MS   250
#define GESTURE_MAX_MS   3000   // au-dela : pas un sort (on attend la prochaine immobilite)
#define AIM_MIN_MS       200    // [R] pause de visee minimale avant le geste
#define SPELL_THRESHOLD  0.70f  // [R] confiance minimale
#define IGNORE_UNAIMED   true   // [R] sort sans pause de visee : ignore (leve de la baguette)
#define OTHER_PREFIX     '_'    // libelles du modele commencant par '_' : pas des sorts

// ---------------------------------------------------------------- veille
#define SLEEP_AFTER_MIN  15     // [R] sans geste depuis 15 min -> veille profonde
#define WAKE_THRESHOLD_MG 300   // [R] seuil du mouvement de reveil
#define LOW_BATTERY_V    3.35f  // batterie faible : clignote et se rendort

// ---------------------------------------------------------------- reseau
#define DEVICE_NAME      "baguette"  // [R] nom mDNS : http://baguette.local
#define WIFI_TIMEOUT_MS  20000       // sans connexion : point d'acces de configuration en plus
#define WS_PORT          81
#define LEARN_SLOTS      8           // gestes gardes en memoire en mode apprentissage
#define CONTACT_HOLD_MS  1500        // Sinric : capteur ouvert pendant ce temps puis referme

// ---------------------------------------------------------------- modele
#define MODEL_PATH       "/model.bin"
#define SPELLS_PATH      "/spells.json"   // dessins des sorts {libelle: "data:image/svg+xml;base64,..."}
#define SPELLS_MAX_BYTES 65536
#define CATALOG_IDLE_MS  3000             // catalogue envoye a HA apres 3 s sans geste
