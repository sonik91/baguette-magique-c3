"""Constantes de l'intégration Baguette magique C3."""

from homeassistant.const import Platform

DOMAIN = "baguette_c3"
MANUFACTURER = "Baguette magique C3"
MODEL = "ESP32-C3 + LSM6DS3"

CONF_WEBHOOK_ID = "webhook_id"

# Événement du bus lancé à chaque sort (déclencheurs d'appareil, automatisations)
EVENT_SPELL = f"{DOMAIN}_spell"

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.IMAGE,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.TEXT,
    Platform.UPDATE,
]

# Délai ajouté à la mise en veille annoncée avant de considérer la baguette endormie
SLEEP_GRACE_S = 90
DEFAULT_SLEEP_MIN = 15

# Mises à jour du firmware : releases GitHub (fichier firmware.bin joint à chaque release)
GITHUB_REPO = "sonik91/baguette-magique-c3"
FIRMWARE_ASSET = "firmware.bin"

DEFAULT_LEARN_LABEL = "geste"
