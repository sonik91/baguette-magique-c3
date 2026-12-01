<img src="custom_components/baguette_c3/brand/icon@2x.png" alt="" width="110" align="right">

# Baguette magique C3

Baguette connectée en Wi-Fi : elle reconnaît des gestes (sorts) et les envoie à **Alexa /
Google Home** (via Sinric Pro) et à un **webhook** (Home Assistant, Node-RED…). Elle a un
**mode apprentissage** pour enregistrer de nouveaux gestes. Le modèle se met à jour **sans
câble** : on entraîne sur le PC et on l'envoie par Wi-Fi.

| Dossier | Contenu |
|---|---|
| [hardware/cad](hardware/cad/README.md) | modèle 3D (2 demi-coques creuses de 250 mm, pions-clips), version accu à fils ou accu amovible |
| [firmware](firmware) | firmware ESP32-C3 (PlatformIO) |
| [tools](tools) | collecte des gestes et entraînement TensorFlow |
| `dataset/` | gestes enregistrés, un dossier par libellé (créé par `collect.py`) |
| `models/` | modèles entraînés (`model.bin`) et dessins des sorts (`spells/*.svg`, `spells.json`) |
| [custom_components/baguette_c3](custom_components/baguette_c3) | intégration Home Assistant (HACS) |
| [ha](ha) | variante sans intégration : paquet YAML et cartes de tableau de bord |
| [docs](docs) | schéma de câblage |

## Matériel et câblage

ESP32-C3 SuperMini, GY-LSM6DS3, chargeur LX-LBC3 (USB-C, protection 2,9 V / 4,2 V,
boost 5 V), 18650 avec câble PH2.0, LED 5 mm.

![Schéma de câblage](docs/cablage.svg)

Le schéma est généré par `python hardware/wiring.py`. L'alimentation passe par le chargeur :
**18650 → LX-LBC3 → ESP32**.

| De | Vers | Remarque |
|---|---|---|
| 18650 (PH2.0) | LX-LBC3 **B+ / B−** | sur le dessus, côté opposé à l'USB-C |
| LX-LBC3 **OUT+ / OUT−** | ESP32 **5V** / **GND** | pastilles **sous** le chargeur ; 5 V boosté, par le canal latéral |
| GY-LSM6DS3 **3V3** / **GND** | ESP32 **3V3** / GND | le module est en 3,3 V (VIN inutilisé) |
| GY-LSM6DS3 **CS** | **3V3** | force le mode I²C |
| GY-LSM6DS3 **SDA** / **SCL** | GPIO **6** / GPIO **7** | |
| GY-LSM6DS3 **INT1** | GPIO **3** | réveil par mouvement (seules les GPIO 0 à 5 réveillent le C3) |
| LED 5 mm (+, patte longue) | GPIO **10** via R | (−) à GND ; R = 100 Ω (rouge / orange / jaune) ou 33 Ω (blanche / bleue / verte) |
| B+ | 100 kΩ → GPIO **1** → 100 kΩ → GND | mesure de la batterie, optionnelle |

Les autres broches du module (VIN, SAO, OCS, INT2, SCX, SDX) restent libres. Le firmware
essaie les deux adresses I²C (0x6A / 0x6B).

**À tester avant d'assembler : le boost reste-t-il allumé pendant la veille ?**

Pendant sa veille profonde, l'ESP32 ne consomme presque rien. Beaucoup de modules de ce type
coupent alors leur boost, et la fiche du LX-LBC3 ne dit pas ce qu'il fait. Si le boost se
coupe, l'ESP32 n'est plus alimenté et la baguette ne se réveillera plus. Pour le vérifier :

1. Câbler sur table : batterie, chargeur, ESP32 et IMU.
2. Envoyer la commande `s` sur le port série, ou `POST /api/sleep`.
3. Mesurer OUT+ au multimètre au bout d'une minute.
4. Résultat :
   - environ 5 V, ou au moins 3 V : c'est bon ;
   - 0 V : il faudra une autre solution (on en reparlera).

**Points de vigilance**
- **Ne jamais brancher l'USB de l'ESP32 quand la batterie est reliée** : son 5 V rejoindrait
  la sortie du chargeur. Il faut flasher l'ESP32 seul, avant le câblage. Ensuite, toutes les
  mises à jour passent par le Wi-Fi.
- **Recharge** : les pastilles OUT sont en parallèle avec l'USB-C du chargeur. Pendant la
  charge, le 5 V de l'USB alimente donc directement l'ESP32.
- **Dessouder la LED rouge d'alimentation** de la SuperMini : elle consomme environ 1 mA en
  permanence, même en veille.
- **Consommation en veille** : environ 0,8 mA au repos pour le chargeur d'après sa fiche, plus
  les pertes du boost. Compter quelques mois d'autonomie sans utilisation, à mesurer.

## Fonctionnement

- **Réveil** : un mouvement franc (seuil réglable, 300 mg par défaut) réveille la baguette.
  Elle se reconnecte au Wi-Fi en moins d'une seconde grâce au canal mémorisé.
- **Un geste** = un mouvement entre deux immobilités. Une **pause de visée** d'au moins
  200 ms avant le geste donne l'inclinaison, envoyée avec le sort. Par défaut, un sort sans
  pause de visée est ignoré : c'est souvent le mouvement qui lève la baguette.
- **Sort reconnu** (confiance ≥ 70 %) : la LED s'illumine, puis le sort part vers le webhook
  et vers Sinric Pro.
- **Veille profonde** après 15 min sans geste : tout est coupé, sauf la détection de mouvement
  de l'IMU.
- **LED** :
  - montée douce : réveil ;
  - bref éclat : Wi-Fi connecté ;
  - lueur : geste en cours ;
  - éclat puis extinction lente : sort ;
  - deux scintillements faibles : geste non reconnu ou ignoré ;
  - respiration lente : mode apprentissage ;
  - double clignotement : geste enregistré ;
  - clignotement à 1 Hz : point d'accès de configuration ouvert ;
  - 3 clignotements : batterie faible.

## Premier démarrage

1. Flasher le firmware : `cd firmware && pio run -t upload`. Utiliser le câble USB de l'ESP32,
   avec le 5 V du chargeur débranché.
2. La baguette ouvre le réseau **Baguette-XXXX**. S'y connecter avec le téléphone : la page
   s'ouvre toute seule. Sinon, aller sur http://192.168.4.1.
3. Dans **Réglages**, saisir le Wi-Fi puis enregistrer. La baguette redémarre et devient
   joignable sur **http://baguette.local**.

Si le Wi-Fi est injoignable pendant 20 s, le réseau de configuration se rouvre en parallèle.

## Apprendre de nouveaux gestes

```bash
pip install -r tools/requirements.txt
python tools/collect.py --label lumos      # faire le geste 20 à 30 fois
python tools/collect.py --label _autre     # mouvements quelconques qui ne sont PAS des sorts
python tools/train.py --upload             # entraîne, évalue, envoie le modèle à la baguette
```

- Chaque geste arrive dans `dataset/<libellé>/`. En mode apprentissage, la baguette affiche
  aussi ce que le modèle actuel en pense : on voit tout de suite les confusions.
- `train.py` affiche la précision sur des gestes jamais vus et la matrice de confusion. Il
  vérifie aussi que le moteur de la baguette donne les mêmes résultats que TensorFlow.
- On peut aussi enregistrer depuis la page de la baguette (onglet *Apprentissage*, bouton
  *Télécharger*), puis importer le fichier : `python tools/collect.py --import gestes.json`.
- Pour ajouter un sort plus tard, il suffit d'enregistrer son libellé puis de relancer
  `train.py`. Les anciens gestes restent dans `dataset/`.
- `train.py` **dessine aussi chaque sort** à partir des gestes : trajectoire de la pointe vue
  de derrière toi, point vert au départ, flèche à l'arrivée. Les dessins sont envoyés à la
  baguette avec le modèle. Elle les affiche sur sa page (onglet *État*) et les transmet à Home
  Assistant. Pour les redessiner seuls : `python tools/spellart.py --upload`.

Le mode apprentissage s'active de plusieurs façons :
- depuis la page ;
- avec `collect.py` ;
- par l'API (`POST /api/mode`), par exemple depuis Home Assistant ;
- par la voix, avec l'interrupteur Sinric « mode apprentissage » (« Alexa, allume le mode
  apprentissage »).

## Intégrations

### Home Assistant (intégration HACS)

Il faut **Home Assistant 2026.3 ou plus récent** pour voir l'icône de l'intégration (elle est fournie dans `brand/`, sans passer par le dépôt *brands*).

[![Ouvrir dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sonik91&repository=baguette-magique-c3&category=integration)

1. Dans HACS : **⋮ → Dépôts personnalisés**, ajouter `https://github.com/sonik91/baguette-magique-c3`
   (catégorie *Intégration*), installer **Baguette magique C3** puis redémarrer Home Assistant.
2. Secouer la baguette : Home Assistant la **découvre tout seul** (*Paramètres → Appareils et
   services → Découvert*). Valider : l'intégration **programme elle-même son webhook** dans la
   baguette, sans réglage à la main. Sans découverte : *Ajouter une intégration → Baguette
   magique C3*, adresse `baguette.local` ou l'IP, la baguette réveillée.

L'appareil « Baguette » regroupe :

| Entité | Rôle |
|---|---|
| **Dernier sort** (capteur) | nom du sort, avec son **dessin** comme image ; confiance, visée, heure |
| **Sort** (événement) | un événement par sort lancé, de type = nom du sort |
| **Sort lumos**, **Sort nox**… (images) | le dessin de chaque sort ; ajoutées et retirées avec le catalogue |
| **Batterie** (% et tension), **Réveillée**, **Dernier contact**, **Sorts du modèle** | état |
| **Mode apprentissage** (interrupteur) + **Geste à enregistrer** (texte) | apprentissage depuis HA |
| **Mettre en veille**, **Tester la LED** (boutons) | commandes |
| **Firmware** (mise à jour) | nouvelle version publiée sur GitHub, installée par Wi-Fi |

Dans l'éditeur d'automatisations, l'appareil propose les déclencheurs **« lumos lancé »**,
**« nox lancé »**… (un par sort) et **« Un sort lancé »**. L'événement du bus `baguette_c3_spell`
porte `spell`, `confidence`, `aimed`, `pitch`.

Les commandes (apprentissage, boutons, mise à jour) ne marchent que **baguette réveillée** : elle
n'écoute pas pendant sa veille. Le reste reste affiché pendant qu'elle dort.

### Webhook (Home Assistant sans intégration, Node-RED…)

Sans l'intégration, on peut recevoir les mêmes messages avec un webhook à soi (et le paquet
YAML de [ha/](ha)).
À chaque sort, la baguette envoie un `POST` JSON à l'URL configurée :

```json
{"event":"spell","device":"baguette","spell":"lumos","confidence":0.94,"aimed":true,"pitch":32.5,"battery":3.98}
```

Dans Home Assistant, créer une automatisation avec un déclencheur **Webhook** (identifiant
`baguette`). Mettre `http://homeassistant.local:8123/api/webhook/baguette` dans la baguette,
puis utiliser `trigger.json.spell` dans les conditions.

**Dessins des sorts dans Home Assistant** : copier [ha/baguette.yaml](ha/baguette.yaml) dans
`/config/packages/` (avec `packages: !include_dir_named packages` sous `homeassistant:`), puis
redémarrer. On obtient :
- `sensor.baguette_dernier_sort`, dont l'image est le dessin du sort ;
- `sensor.baguette_sorts`, la liste des sorts et de leurs dessins.

Les cartes « Dernier sort » et « Galerie » sont dans [ha/cartes.yaml](ha/cartes.yaml). La
baguette envoie son catalogue au même webhook à chaque réveil, dès qu'elle est inactive (3 s
sans geste), et après chaque entraînement :

```json
{"event":"catalog","device":"baguette","spells":{"lumos":"data:image/svg+xml;base64,..."}}
```

Un sort ajouté apparaît dans Home Assistant, un sort supprimé du jeu de données disparaît.
Dans les automatisations, filtrer avec `trigger.json.event == 'spell'`.

Pour passer la baguette en apprentissage depuis Home Assistant, utiliser un `rest_command` :
`POST http://baguette.local/api/mode` avec `{"mode":"learning","label":"lumos"}`.

### Alexa / Google Home (Sinric Pro)
1. Créer un compte sur sinric.pro et relier la skill Alexa ou l'action Google Home.
2. Créer un appareil **Contact Sensor** par sort à déclencher. Optionnellement, créer un
   **Switch** « mode apprentissage ».
3. Dans la page de la baguette, saisir l'App Key et l'App Secret, l'ID de l'interrupteur, puis
   l'ID du capteur en face de chaque sort.
4. Dans Alexa ou Google Home, créer une routine : « quand *Lumos* s'ouvre → allumer le salon ».

À chaque sort, le capteur s'ouvre puis se referme 1,5 s plus tard. L'offre gratuite de Sinric
Pro est limitée en nombre d'appareils (vérifier les conditions actuelles).

## API de la baguette

| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/api/status` | état (batterie, mode, modèle, intégrations) |
| GET / POST | `/api/settings` | réglages (JSON partiel accepté, redémarre) |
| POST | `/api/mode` | `{"mode":"learning"\|"normal","label":"lumos"}` |
| GET | `/api/gestures?since=ID` | plus ancien geste enregistré après ID (204 si aucun) |
| POST | `/api/webhook` | `{"url": "..."}` : webhook, sans redémarrage (utilisé par l'intégration) |
| POST | `/api/model` | envoi d'un `model.bin` (formulaire, champ `file`) |
| GET / POST | `/api/spells` | dessins des sorts `{nom: data URI SVG}` (envoyés par `train.py`) |
| POST | `/api/led` | test de la LED (3 s allumée puis 5 clignotements) |
| POST | `/api/update` | mise à jour du firmware (formulaire, champ `file`) |
| POST | `/api/test` | `{"spell":"lumos"}` : sort factice pour tester les intégrations |
| POST | `/api/sleep`, `/api/restart` | veille, redémarrage |

Le WebSocket `ws://baguette.local:81` diffuse les événements en direct : `spell`, `unknown`,
`ignored`, `gesture` (apprentissage) et `mode`.

Si un mot de passe d'administration est défini, les `POST` demandent l'utilisateur `admin` en
authentification basique. Sans mot de passe, la baguette suppose un réseau local de confiance.

## Mise à jour sans câble

- **Modèle** : `train.py --upload`, ou l'onglet *Mise à jour* de la page.
- **Firmware** :
  - `pio run -t upload -e ota` (baguette réveillée) ;
  - ou bien envoyer `firmware/.pio/build/usb/firmware.bin` depuis la page.

## Publier une version

1. Mettre le même numéro dans `FW_VERSION` (`firmware/src/config.h`) et `version`
   (`custom_components/baguette_c3/manifest.json`).
2. `git tag v0.3.0 && git push --tags` : GitHub compile le firmware et publie la release avec
   `firmware.bin`. HACS propose la nouvelle intégration, et l'entité **Firmware** de Home
   Assistant propose d'installer le firmware par Wi-Fi.

Tests de l'intégration : `pip install -r requirements_test.txt` puis `pytest` (Python 3.13).

## Licence

MIT.
