# Modèle 3D de la baguette C3 (v0.1)

Baguette de **250 mm** en **deux demi-coques** (dessus / dessous, joint dans le
plan horizontal). L'aspect reprend la baguette `baguette_magique` v0.14 :
poignée enroulée, nœud à racines avec médaillon, écorce qui s'estompe, pointe
lisse. Tout est généré par un seul script :

```bash
python hardware/cad/scripts/build_wand.py     # STL + rendus PNG (~10 s)
python hardware/cad/scripts/section.py        # coupes transversales
```

Dépendances : `numpy`, `trimesh`, `manifold3d`, `matplotlib`, ainsi qu'OpenSCAD
pour les rendus. À chaque lancement, le script vérifie que :

- la paroi extérieure creuse fait au moins 1,6 mm partout ;
- la paroi fait au moins 1,2 mm autour de chaque logement ;
- chaque pion a au moins 0,8 mm de matière tout autour ;
- aucun composant n'entre en collision avec les coques.

## Pièces à imprimer

Fichiers `exports/baguette-c3-*-v0.1.stl`, déjà orientés :

| Pièce | Fichier | Impression |
|---|---|---|
| Demi-coque dessus | `upper` | face de joint sur le plateau, sans support |
| Demi-coque dessous | `lower` | idem |
| Pions-clips : 10 normaux + 4 mini (2 de rechange de chaque) | `pins` | couchés (fibres dans l'axe = solides) |

Les coques font **250 × 34 mm**. Sur un plateau de 250 × 250, les placer **en
diagonale** (environ 350 mm de diagonale) pour garder de la marge pour la
jupe ou la bordure. Les deux coques tiennent côte à côte sur le plateau. Elles
sont **creuses** (paroi de 1,6 mm) : environ 2 × 28 cm³ de matière (contre 2 × 39 cm³
quand elles étaient pleines).

## Variante « accu amovible »

Même baguette, mais avec une **18650 nue** (sans fils), qu'on change en rouvrant les
coques. Elle est tenue entre deux **contacts de pile 18650 du commerce** : une plaque avec
ressort conique côté chargeur (−), une plaque à bossage côté ESP32 (+).

```bash
python hardware/cad/scripts/build_wand.py --amovible   # fichiers baguette-c3-amovible-*
python hardware/cad/scripts/section.py --amovible
```

Le reste ne change pas (chargeur, ESP32, IMU, LED, pions). Chaque plaque glisse dans une
**poche de sa cloison**, ouverte côté accu. Un trou en bas de chaque cloison laisse passer le
fil soudé sur la languette de la plaque :

- plaque − (ressort), X = 23,5 : fil court vers **B−** du chargeur ;
- plaque +, X = 96,3 : fil vers **B+** du chargeur par le canal latéral. Le pont diviseur
  de mesure de la batterie se branche sur ce fil.

Il y a **72 mm entre les deux plaques** : le ressort rattrape les accus de 65 mm (nus) à
70 mm (protégés). Trois anneaux centrent l'accu.

**À vérifier sur tes contacts avant d'imprimer** (`CLIP_PLATE`, `CLIP_BAY_L`,
`CLIP_SPRING`) :
- taille de la plaque, prévue 14 × 13 × 0,5 mm (poche 14,4 × 13,4 × 0,8) ;
- longueur du ressort : libre, il doit dépasser 7 mm pour un accu de 65 mm ; écrasé, il ne
  doit pas dépasser 2 mm pour un accu de 70 mm ;
- **bossage de la plaque +** d'au moins 0,5 mm. Un accu à bout plat bute sur la cloison, et
  c'est le bossage qui fait le contact. Sinon, réduire `CLIP_BAY_L` ou coller une rondelle.

Attention à la polarité en remettant l'accu : le **−** va côté pommeau, contre le ressort.

## Coques creuses

L'intérieur est vide de X = 1,6 (derrière la face du pommeau) jusqu'à la baie de la LED
(X = 233,4). La paroi suit la forme extérieure à 1,6 mm. Il reste seulement :

- un **bloc autour du chargeur** dans le pommeau ;
- **5 anneaux** autour de la 18650 (Ø 18,56), dont un à chaque bout comme butée ;
- un **cadre autour de l'ESP32 et de l'IMU** : murs aux extrémités, coins sur les côtés,
  **rebords sous les deux bouts** de la carte et **petites pattes au-dessus**. Les pattes
  et les rebords restent entre les deux rangées de pastilles, pour ne pas toucher les
  soudures. Côté antenne de l'ESP32, il n'y a **pas de patte au-dessus** (des composants
  sont sur ce bord) : la carte y repose sur le rebord du dessous. Côté USB, la prise
  est tenue dans son encoche. Au-dessus de chaque carte, les murs sont ouverts au centre pour le passage
  des fils ;
- des **piliers creux** pour les pions-clips (paroi de 1 mm autour de la chambre). Dans le
  fût, ils sont au centre : les fils passent de chaque côté.

Plafond imprimable sans support : chaque demi-coque s'imprime face de joint sur le
plateau. La cavité a donc un toit à 45° vers l'extérieur, terminé par un pont plat de
7 mm au plus.

## Implantation (X depuis le pommeau)

| X (mm) | Élément |
|---|---|
| 0 | face du pommeau : **USB-C du LX-LBC3 dans l'axe**, avec un chanfrein d'entrée |
| 1,3 → 17,5 | chargeur LX-LBC3 (16,2 × 12 × 4,4), PCB à plat |
| 17,7 → 27,6 | baie pour le connecteur PH2.0 et les fils batterie |
| 27,6 → 96,6 | 18650 (logement Ø 18,56 × 69, ajusté après essai d'impression) |
| le long de la batterie | canal latéral (côté +Y, 2,6 × 2,4) : fils 5 V / GND chargeur → ESP32 |
| 96,6 → 103,7 | cloison 1 + pion |
| 103,7 → 126,7 | ESP32-C3 SuperMini (logement allongé côté pommeau pour la prise USB-C qui dépasse), USB-C côté pommeau, **antenne vers la pointe** (loin de la batterie) |
| 126,7 → 133,2 | cloison 2 (passage central Ø 5,2) + 2 pions |
| 133,2 → 151,5 | LSM6DS3, PCB à plat, centré dans l'axe |
| 151,5 → 233 | fût creux : les fils de la LED passent librement, de chaque côté des piliers à X = 180, 203 et 224 |
| 233,4 → 240,8 | baie de soudure des pattes de la LED |
| 240,8 → 249,4 | LED 5 mm, collerette prise entre les coques ; bout en ogive avec une **peau de 0,45 mm** devant le dôme, environ 1,7 mm sur les côtés |

Diamètre : 27-28 mm sur la poignée (imposé par la 18650), jusqu'à 34 mm sur
les racines du nœud, 13 mm à X = 200, 7 mm à la pointe.

## Assemblage

1. Câbler et poser les composants dans la coque du dessous. L'ESP32 et l'IMU
   reposent sur les rebords de leur cadre. La coque du dessus les pince avec ses
   pattes, et la batterie est tenue par ses anneaux.
2. Enfoncer les **pions-clips** dans la coque du dessous, puis refermer la
   coque du dessus jusqu'au clic. Chaque pion a deux ergots fendus qui
   s'accrochent dans une chambre en contre-dépouille de chaque trou. Le dos des
   ergots est à 45° : on peut **rouvrir** en tirant fort sur les deux moitiés.
   - Pions normaux (Ø 2,6) à X = 9 (×2), 99,6, 130,1 (×2), 158 (×2) et 180.
   - **Mini-pions** (même forme à l'échelle 0,72, Ø 1,9) à X = 203 et 224, dans
     la partie fine du fût.
   - Si la pointe baille encore un peu, ajouter une goutte de colle au niveau
     de la LED.

Les pions sont des pièces séparées. Des clips moulés sur une moitié
obligeraient à imprimer cette moitié avec des supports sur toute sa face
visible.

## À mesurer avant d'imprimer

- **Chargeur** : d'après les photos du produit, la prise USB-C traverse la
  carte, avec son centre à mi-épaisseur du PCB (`CHG_USB_Z` = 0,5 mm). Le
  logement laisse 2 mm de vide sous la carte pour le bas de la prise. Les
  impressions faites **avant cette correction** (logement prévu pour une prise
  posée sur la carte, à 2,8 mm) ne laissent pas tomber la prise dans l'axe de
  l'ouverture. À vérifier au pied à coulisse.
- **18650** : Ø et longueur réels avec la gaine et le départ du câble
  (logement Ø 18,56 × 69 après essai ; `BATT_BORE_R`, `BATT_L` + 1).
- **ESP32-C3** : épaisseur PCB + composants (`ESP_PCB`, `ESP_COMP`).
- **LED** : hauteur de la base de la collerette au sommet du dôme (`LED_H`,
  8,6 mm). Si elle est plus longue, le dôme touchera la peau.
- Imprimer d'abord un **test** de la face du pommeau et de la pointe (par
  exemple en coupant les STL dans le trancheur).

## Notes pour l'électronique

- Câblage complet : [docs/cablage.svg](../../docs/cablage.svg). L'alimentation va
  18650 → B+/B− du chargeur (dessus) → OUT+/OUT− (dessous) → 5V/GND de l'ESP32.
  Les fils de sortie partent sous le chargeur : c'est la place prévue sous la carte
  (`CHG_UNDER`). Ils longent ensuite la batterie par le canal latéral, une encoche
  dans chaque anneau.
- Ne jamais brancher l'USB de l'ESP32 quand la batterie est reliée : flasher
  l'ESP32 avant le câblage, ensuite tout par Wi-Fi.
- L'IMU est éloignée de la main (X ≈ 143) : il faudra entraîner les gestes
  avec cette position.
