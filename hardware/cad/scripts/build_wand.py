"""Baguette magique C3 - modele 3D genere entierement par ce script.

Baguette de 250 mm en DEUX demi-coques (dessus / dessous, plan de joint Z = 0)
imprimees a plat, face de joint sur le plateau, sans support. Les demi-coques
sont CREUSES (paroi WALL), avec des cadres autour des composants pour les tenir :

  pommeau  USB-C du chargeur LX-LBC3 (dans l'axe, face arriere)
           batterie 18650 (cable PH2.0) dans la poignee
           ESP32-C3 SuperMini (antenne vers la pointe)
           LSM6DS3 dans le noeud
  pointe   LED 5 mm couverte d'une peau fine

Assemblage : pions-clips double face (pieces separees, imprimees couchees)
plantes dans des piliers creux ; mini-pions (echelle 0,72) le long du fut.

Axe X : pommeau (0) -> pointe (250). Unites : mm.
Lancer : python hardware/cad/scripts/build_wand.py              (accu 18650 a fils PH2.0)
         python hardware/cad/scripts/build_wand.py --amovible  (18650 nue, contacts a ressort)
Dependances : numpy, trimesh, manifold3d (+ OpenSCAD pour les rendus PNG)
"""

from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import trimesh
from manifold3d import CrossSection, Manifold, Mesh

HERE = Path(__file__).resolve().parent
CAD_DIR = HERE.parent
EXPORTS = CAD_DIR / "exports"
PREVIEW = EXPORTS / "preview"
VERSION = "v0.1"
# Variante d'accu : "ph2" (18650 a fils PH2.0 soudee au chargeur) ou "amovible" (18650 nue
# tenue entre deux contacts de pile a ressort, changee en rouvrant les coques).
ACCU = "amovible" if "--amovible" in sys.argv else "ph2"
NAME = "baguette-c3" + ("-amovible" if ACCU == "amovible" else "")

# ---------------------------------------------------------------- silhouette
WAND_LENGTH = 250.0
DX, N_THETA = 0.25, 360
SEED = 11
TIP_C = 246.9                  # centre du dome de la LED
X_END = 249.95                # derniere tranche du maillage (petit meplat Ø 1)
BASE_PROFILE = [               # (X, rayon) avant relief
    (0.0, 12.6), (0.6, 13.6), (1.2, 14.2), (3.2, 14.2), (3.8, 13.7), (4.4, 14.2),
    (6.4, 14.2), (7.3, 13.4), (8.4, 13.8), (50.0, 13.6), (88.0, 13.7),
    (100.0, 14.3), (116.0, 14.3), (128.0, 13.7), (140.0, 11.5), (152.0, 9.5),
    (162.0, 8.4), (190.0, 6.8), (222.0, 5.45), (236.0, 4.7), (242.0, 4.4),
    (250.0, 4.0),              # (fin factice : la pointe est remplacee par l'ogive)
]
OGIVE_X0, OGIVE_P = 242.0, 2.5  # ogive r = r0 * (1 - t^p)^(1/p) de OGIVE_X0 a 250
WRAP_X0, WRAP_X1 = 13.0, 90.0  # poignee enroulee
WRAP_PITCH, WRAP_STARTS = 34.0, 2
WRAP_GROOVE = (0.8, 0.55)      # profondeur, demi-largeur
WRAP_STEP = 0.5
KNOT_X = (90.0, 112.0, 152.0)  # debut, maximum, fin des racines
ROOTS = 7
MEDALLION = (113.0, np.pi / 2, 4.6)   # X, angle (dessus), rayon
BARK_X = (112.0, 128.0, 214.0, 228.0)
SMOOTH_X = 230.0               # au-dela : pointe lisse
FLOOR_SOFTNESS = 0.5
WALL_MIN = 1.2                 # paroi minimale autour des logements

# ---------------------------------------------------------------- composants
# Chargeur LX-LBC3 : 16,2 (X) x 12 (Y) x 4,4 (Z), USB-C qui depasse de 1,3 mm.
CHG_L, CHG_W, CHG_H = 16.2, 12.0, 4.4
CHG_USB_OUT = 1.3
# Prise USB-C montee A TRAVERS le PCB (photos du produit) : son centre est a mi-epaisseur du
# PCB, elle depasse d'environ 1,1 mm dessous. Les pastilles de sortie (+/-) sont SOUS la carte,
# B+/B- dessus a l'arriere : place pour les soudures dessous (CHG_UNDER).
CHG_PCB = 1.0
CHG_USB_Z = CHG_PCB / 2        # centre de la prise au-dessus du dessous du PCB (A VERIFIER)
CHG_UNDER = 2.0                # vide sous le PCB : bas de la prise, soudures des pastilles dessous
CHG_TOP = CHG_H - (USB_C_H := 3.26) / 2 + CHG_USB_Z   # haut de la bobine au-dessus du dessous du PCB
USB_C = (8.94, 3.26)           # gabarit de la prise femelle (largeur, hauteur)
USB_CLR = 0.2
CHG_X0 = CHG_USB_OUT           # bord avant du PCB : la prise affleure la face du pommeau
CHG_X1 = CHG_X0 + CHG_L

# 18650 avec cable PH2.0. Logement ajuste apres essai d'impression (coque du dessous) :
# trop de jeu -> longueur 70 -> 69 mm (68 trop court a l'essai), circonference -2 mm (Ø 19,2 -> 18,56).
BATT_D, BATT_L = 18.3, 68.0       # maquette de controle (le logement fait BATT_L + 1)
BATT_BORE_R = 9.6 - 1.0 / np.pi   # circonference du logement : -2 mm
BATT_X0 = 27.6
BATT_X1 = BATT_X0 + BATT_L + 1.0
# Variante amovible : contacts de pile 18650 du commerce (plaque + ressort conique cote -,
# plaque a bossage cote +), glisses dans une poche de leur cloison. Cotes A VERIFIER.
CLIP_PLATE = (14.0, 13.0, 0.5)    # largeur (Y), hauteur (Z), epaisseur de la plaque
CLIP_BAY_L = 72.0                 # entre les faces des plaques : 18650 de 65 (nue) a 70 mm (protegee)
CLIP_SPRING = (5.5, 2.0)          # rayon de base du ressort, longueur une fois ecrase
CLIP_P1 = 23.5                    # milieu de la plaque cote chargeur (ressort, -)
CLIP_P2 = CLIP_P1 + CLIP_BAY_L + CLIP_PLATE[2] + 0.3  # milieu de la plaque cote ESP32 (+)
CLIP_CELL_L = 70.0                # accu le plus long pour le controle de collision
BAY_A_R = 7.6                  # baie connecteur PH2.0 + fils entre chargeur et batterie

# ESP32-C3 SuperMini : 22,52 x 18, PCB 1,0 + composants 3,2 (cote dessus). Logement allonge
# de 0,5 mm apres essai : la carte ne rentrait pas (ESP_L = longueur du logement utile).
ESP_L, ESP_W, ESP_PCB, ESP_COMP = 23.02, 18.0, 1.0, 3.2
ESP_USB_OUT = 1.5             # la prise USB-C depasse du PCB (mesure : 1,0 ne suffisait pas)
ESP_X0 = BATT_X1 + 7.1         # cloison 1 entre batterie et ESP32
ESP_X1 = ESP_X0 + ESP_L
ESP_Z0 = -2.3                  # dessous du PCB

# LSM6DS3 (GY-LSM6DS3) : 18,3 x 13, PCB 1,6 + composants 1,2.
IMU_L, IMU_W, IMU_PCB, IMU_COMP = 18.3, 13.0, 1.6, 1.2
IMU_X0 = ESP_X1 + 0.3 + 6.2    # cloison 2 entre ESP32 et IMU
IMU_X1 = IMU_X0 + IMU_L
IMU_Z0 = -1.2

# LED 5 mm : collerette Ø 5,8 x 1, hauteur 8,6 de la base au sommet du dome.
LED_D, LED_FL_D, LED_FL_T, LED_H = 5.0, 5.8, 1.0, 8.6
LED_CLR = 0.1
LED_TOP = TIP_C + LED_D / 2    # sommet du dome : la peau fait X_END - LED_TOP
LED_X0 = LED_TOP - LED_H       # base de la collerette
SOLDER_BAY = (233.4, (2.4, 1.6))   # debut X, demi-section (Y, Z) : pattes + fils
WIRE = 0.8                     # demi-cote du canal de fils dans le fut
POCKET_CLR = 0.2

# Canal lateral (cote +Y) le long de la batterie : 5 V / GND chargeur -> ESP32.
SIDE_CH = (9.0, 11.6, 1.2)     # Y min, Y max, demi-hauteur Z

# ---------------------------------------------------------------- pions-clips
PIN_R, HOLE_R, CHAMBER_R = 1.3, 1.42, 1.75
SHOULDER, HOLE_DEPTH = 3.6, 5.0
BARB_R, BARB_Z0, BARB_Z1, PIN_END = 1.62, 3.45, 3.8, 4.85
SLOT_W, SLOT_FROM = 0.8, 0.8
PIN_SMALL = 0.72               # mini-pions du fut : meme forme, echelle 0,72
PINS = [  # (X, Y, echelle)
    (9.0, 9.0, 1), (9.0, -9.0, 1),
    (BATT_X1 + 3.0, -8.0, 1),      # cote +Y : canal lateral, pas de place
    (ESP_X1 + 3.4, 7.5, 1), (ESP_X1 + 3.4, -7.5, 1),
    (IMU_X1 + 6.5, 3.6, 1), (IMU_X1 + 6.5, -3.6, 1),
    (180.0, 0.0, 1), (203.0, 0.0, PIN_SMALL), (224.0, 0.0, PIN_SMALL),
]

# ---------------------------------------------------------------- coque creuse
WALL = 1.6                     # paroi exterieure de la coque creuse
CAV_X0 = 1.6                   # la cavite commence derriere la face du pommeau
CAV_X1 = SOLDER_BAY[0]         # ... et s'arrete a la baie de la LED (pointe pleine)
BRIDGE_HALF = 3.5              # plafond : toit a 45 deg puis pont plat de 7 mm maxi
RIB = 1.6                      # epaisseur des cloisons, anneaux et cadres
PILLAR_WALL = 1.0              # matiere autour de la chambre des pions (pilier creux)


SEG = 96


# ---------------------------------------------------------------- utilitaires
def to_manifold(mesh: trimesh.Trimesh) -> Manifold:
    m = Manifold(Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                      tri_verts=np.asarray(mesh.faces, np.uint32)))
    if m.status().name != "NoError":
        raise RuntimeError(f"Manifold invalide : {m.status()}")
    return m


def to_trimesh(m: Manifold) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)


def box(x0, x1, y0, y1, z0, z1) -> Manifold:
    return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def x_cyl(x0, x1, r, seg=SEG) -> Manifold:
    return Manifold.cylinder(x1 - x0, r, r, seg).rotate([0, 90, 0]).translate([x0, 0, 0])


def x_revolve(profile, seg=SEG) -> Manifold:
    """profile : liste (x, r) ; solide de revolution autour de X."""
    pts = [(0.0, profile[0][0])] + [(r, x) for x, r in profile] + [(0.0, profile[-1][0])]
    return CrossSection([pts]).revolve(seg).rotate([0, 90, 0])


def z_cone(x, y, z0, z1, r0, r1, seg=40) -> Manifold:
    if z1 < z0:
        return z_cone(x, y, z1, z0, r1, r0, seg)
    return Manifold.cylinder(z1 - z0, r0, r1, seg).translate([x, y, z0])


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def wrap_angle(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


# ---------------------------------------------------------------- forme
def base_radius(xs):
    px, pr = zip(*BASE_PROFILE)
    raw = np.interp(xs, px, pr)

    def smooth(values, sigma):
        h = int(3 * sigma / DX)
        k = np.exp(-0.5 * (np.arange(-h, h + 1) * DX / sigma) ** 2)
        return np.convolve(np.pad(values, h, mode="edge"), k / k.sum(), mode="valid")

    out = np.where(xs < 9.0, smooth(raw, 0.3), smooth(raw, 4.0))
    # pointe : ogive continue (raccord en valeur a OGIVE_X0) qui couvre la LED
    r0 = float(np.interp(OGIVE_X0, xs, out))
    tip = xs >= OGIVE_X0
    t = np.clip((xs[tip] - OGIVE_X0) / (WAND_LENGTH - OGIVE_X0), 0, 1)
    out[tip] = r0 * (1 - t ** OGIVE_P) ** (1 / OGIVE_P)
    return out


def led_skin():
    """Peau minimale entre le logement de la LED (corps + dome) et l'ogive."""
    xs = np.linspace(LED_X0 + LED_FL_T, X_END, 2000)
    r = base_radius(xs)
    rb = LED_D / 2 + LED_CLR
    body = np.where(xs <= TIP_C, r - rb, np.inf)
    dome = np.hypot(xs - TIP_C, r) - rb
    dome = np.where(xs >= TIP_C, dome, np.inf)
    return float(min(body.min(), dome.min(), X_END - TIP_C - rb))


def floor_radius(x):
    """Rayon exterieur minimal impose par les logements (paroi WALL_MIN comprise)."""
    pin_need = {}
    for px, py, k in PINS:
        e = abs(py) + k * (CHAMBER_R + 0.8) + 0.2
        pin_need[px] = np.hypot(e, k * (HOLE_DEPTH + 0.6)) + 0.6
    pts = [(0.0, 6.0), (1.6, 6.0), (2.2, SIDE_CH[1] + WALL_MIN + 0.1),
           (ESP_X0 + 0.6, SIDE_CH[1] + WALL_MIN + 0.1),
           (ESP_X0 + 1.2, np.hypot(ESP_W / 2 + 0.25, ESP_Z0 + ESP_PCB + ESP_COMP + 1.2) + WALL_MIN + 0.3),
           (ESP_X1 + 0.3, 11.3)]
    pts += [(ESP_X1 + 0.5, pin_need[ESP_X1 + 3.4]), (IMU_X0 - 0.4, pin_need[ESP_X1 + 3.4]),
            (IMU_X0, np.hypot(IMU_W / 2 + 0.25, 2.8) + WALL_MIN + 0.2), (IMU_X1 + 0.5, 8.7),
            (IMU_X1 + 6.5 - 2.5, pin_need[IMU_X1 + 6.5]), (IMU_X1 + 6.5 + 2.5, pin_need[IMU_X1 + 6.5]),
            (IMU_X1 + 9.5, 2.5), (176.0, 2.5), (177.5, pin_need[180.0]), (182.5, pin_need[180.0]),
            (184.0, 2.5), (200.5, 2.5), (201.6, pin_need[203.0]), (204.4, pin_need[203.0]),
            (205.5, 2.5), (221.5, 2.5), (222.6, pin_need[224.0]), (225.4, pin_need[224.0]),
            (226.5, 2.5), (232.5, 2.5), (233.2, 4.2), (241.9, 4.15), (242.5, 0.0), (WAND_LENGTH, 0.0)]
    px, pr = zip(*pts)
    return np.interp(x, px, pr)


def surface_radius():
    rng = np.random.default_rng(SEED)
    xs = np.arange(0.0, X_END, DX)
    xs = np.append(xs, X_END)
    th = np.linspace(0, 2 * np.pi, N_THETA, endpoint=False)
    X, T = np.meshgrid(xs, th, indexing="ij")
    base1 = base_radius(xs)
    base = base1[:, None] * np.ones_like(T)
    rel = np.zeros_like(X)

    # Poignee : bandes enroulees (recouvrement) et rainures fines.
    wrap_env = smoothstep(WRAP_X0 - 1, WRAP_X0 + 2, X) * (1 - smoothstep(WRAP_X1 - 4, WRAP_X1 + 2, X))
    u = (WRAP_STARTS * ((X - WRAP_X0) / WRAP_PITCH - T / (2 * np.pi))) % 1.0
    d_groove = np.minimum(u, 1 - u) * WRAP_PITCH / WRAP_STARTS
    band = WRAP_STEP * (u - 0.5) + 0.25 * np.sin(np.pi * u)
    groove = (-WRAP_GROOVE[0] * np.exp(-(d_groove / WRAP_GROOVE[1]) ** 2)
              + 0.25 * np.exp(-((d_groove - 1.0) / 0.3) ** 2))
    rel += wrap_env * (band + groove)

    # Grain de bois fin (lignes longitudinales ondulantes).
    for _ in range(40):
        th0, amp = rng.uniform(0, 2 * np.pi), rng.uniform(0.03, 0.08)
        wob = 0.05 * np.sin(X / rng.uniform(15, 40) + rng.uniform(0, 6))
        rel += amp * np.exp(-(wrap_angle(T - th0 - wob) / 0.025) ** 2)

    # Noeud : racines torsadees autour de l'ESP32 et de l'IMU.
    k0, km, k1 = KNOT_X
    root_env = smoothstep(k0, km, X) * (1 - smoothstep(km + 8, k1, X))
    for i in range(ROOTS):
        th0 = 2 * np.pi * i / ROOTS + rng.uniform(-0.3, 0.3)
        amp, sig = rng.uniform(1.4, 2.4), rng.uniform(0.13, 0.22)
        tw = rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
        path = th0 + tw * (X - km) / 40 + 0.15 * np.sin(X / 7 + i)
        r_env = smoothstep(k0 + rng.uniform(0, 10), km, X) * (1 - smoothstep(km + rng.uniform(5, 22), k1, X))
        rel += 0.5 * amp * r_env * np.exp(-(wrap_angle(T - path - 0.08) / (sig * 0.45)) ** 2)
        rel += amp * root_env * np.exp(-(wrap_angle(T - path) / sig) ** 2)

    # Ecorce : nervures et fissures qui s'estompent avant la pointe.
    b0, b1, b2, b3 = BARK_X
    bark_env = smoothstep(b0, b1, X) * (1 - smoothstep(b2, b3, X)) * np.clip(base / 7.0, 0.5, 1.0)
    for i in range(54):
        th0 = rng.uniform(0, 2 * np.pi)
        crack = i % 3 == 0
        amp = -rng.uniform(0.35, 0.6) if crack else rng.uniform(0.35, 0.8)
        sig = rng.uniform(0.04, 0.07) if crack else rng.uniform(0.07, 0.15)
        x_a = rng.uniform(b0, b2 - 15)
        seg = smoothstep(x_a, x_a + 8, X) * (1 - smoothstep(x_a + rng.uniform(25, 70), x_a + 90, X))
        path = th0 + 0.25 * np.sin(X / rng.uniform(12, 30) + rng.uniform(0, 6))
        rel += amp * bark_env * seg * np.exp(-(wrap_angle(T - path) / sig) ** 2)

    # Medaillon a anneaux sur le dessus du noeud.
    mx, mth, mr = MEDALLION
    R_loc = np.interp(mx, xs, base1)
    d = np.hypot(X - mx, wrap_angle(T - mth) * R_loc)
    rel *= 1 - smoothstep(mr + 3.5, mr + 1.5, d)
    medal = (1.6 * smoothstep(mr + 0.6, mr - 0.6, d)
             - 0.4 * np.exp(-((d - 1.7) / 0.4) ** 2)
             - 0.4 * np.exp(-((d - 3.2) / 0.4) ** 2)
             + 0.5 * np.exp(-(d / 0.9) ** 2)
             + 1.0 * np.exp(-((d - mr - 1.0) / 0.7) ** 2))
    rel += medal * smoothstep(mr + 4, mr + 2.5, d)

    # Relief nul sur la face du pommeau, et la pointe.
    rel *= smoothstep(0.0, 1.0, X) * (1 - smoothstep(SMOOTH_X - 4, SMOOTH_X, X))
    R = base + rel

    # Plancher doux : paroi minimale garantie autour des logements.
    # plancher lisse : max glissant (+-3 mm) puis gaussienne (sigma 1 mm) -> reste >= besoin
    rf1 = floor_radius(xs)
    h = int(3.0 / DX)
    rf1 = np.array([rf1[max(0, i - h): i + h + 1].max() for i in range(len(rf1))])
    k = np.exp(-0.5 * (np.arange(-h, h + 1) * DX / 1.0) ** 2)
    rf1 = np.convolve(np.pad(rf1, h, mode="edge"), k / k.sum(), mode="valid")
    rf1 *= 1 - smoothstep(226.5, 236.0, xs)   # pointe : le profil de base suffit (controle ci-dessous)
    rf = rf1[:, None] * np.ones_like(T)
    R_soft = rf + FLOOR_SOFTNESS * np.logaddexp(0.0, (R - rf) / FLOOR_SOFTNESS)
    R = np.where(rf > 0, np.maximum(R, R_soft), R)
    return xs, th, R


def tube_mesh(xs, th, R):
    n = len(th)
    Y = R * np.cos(th)[None, :]
    Z = R * np.sin(th)[None, :]
    Xg = np.repeat(xs[:, None], n, axis=1)
    verts = np.stack([Xg, Y, Z], axis=-1).reshape(-1, 3)
    verts = np.vstack([verts, [[xs[0], 0, 0], [xs[-1], 0, 0]]])
    c0, c1 = len(verts) - 2, len(verts) - 1
    i = np.arange(len(xs) - 1)[:, None]
    j = np.arange(n)[None, :]
    a = i * n + j
    b = i * n + (j + 1) % n
    c = (i + 1) * n + j
    dd = (i + 1) * n + (j + 1) % n
    faces = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3),
                            np.stack([b, c, dd], -1).reshape(-1, 3)])
    jj = np.arange(n)
    last = (len(xs) - 1) * n
    cap0 = np.stack([np.full(n, c0), jj, (jj + 1) % n], -1)
    cap1 = np.stack([np.full(n, c1), last + (jj + 1) % n, last + jj], -1)
    mesh = trimesh.Trimesh(vertices=verts, faces=np.concatenate([faces, cap0, cap1]), process=False)
    if mesh.volume < 0:
        mesh.faces = mesh.faces[:, ::-1]
    return mesh


# ---------------------------------------------------------------- logements
def stadium_x(x0, x1, w, h) -> Manifold:
    """Trou oblong (largeur w en Y, hauteur h en Z) le long de X."""
    r = h / 2
    a = x_cyl(x0, x1, r, 48).translate([0, w / 2 - r, 0])
    b = x_cyl(x0, x1, r, 48).translate([0, -(w / 2 - r), 0])
    return (a + b).hull()


def usb_slot() -> Manifold:
    w, h = USB_C[0] + 2 * USB_CLR, USB_C[1] + 2 * USB_CLR
    slot = stadium_x(-1.0, CHG_X0 + 0.1, w, h)
    # chanfrein d'entree de 0,4 mm pour guider la fiche
    cham = (stadium_x(-1.0, -0.99, w + 0.8, h + 0.8) + stadium_x(0.39, 0.4, w, h)).hull()
    return slot + cham


def led_seat() -> Manifold:
    rb = LED_D / 2 + LED_CLR
    seat = x_cyl(LED_X0 + LED_FL_T, TIP_C, rb, 64) + Manifold.sphere(rb, 64).translate([TIP_C, 0, 0])
    seat += x_cyl(LED_X0 - 0.15, LED_X0 + LED_FL_T + 0.15, LED_FL_D / 2 + 0.15, 64)
    return seat


def cavities():
    """Tous les creux. Retourne (creux, creux 'coeur' pour le controle des parois)."""
    core = Manifold()
    # chargeur
    zb = -CHG_USB_Z
    core += box(CHG_X0 - POCKET_CLR, CHG_X1 + POCKET_CLR, -CHG_W / 2 - 0.25, CHG_W / 2 + 0.25,
                zb - CHG_UNDER, zb + CHG_TOP + 0.8)
    if ACCU == "amovible":
        pw, ph, pt = CLIP_PLATE
        h = (pt + 0.3) / 2
        core += x_cyl(CHG_X1, CLIP_P1 - h - RIB + 0.01, BAY_A_R)          # fils B+/B- du chargeur
        core += x_cyl(CLIP_P1 + h - 0.01, CLIP_P2 - h + 0.01, BATT_BORE_R, 128)
        for xp, back in ((CLIP_P1, -1), (CLIP_P2, 1)):
            # poche de la plaque, ouverte cote accu ; trou du fil soude a la languette (en bas)
            core += box(xp - h, xp + h, -pw / 2 - 0.2, pw / 2 + 0.2, -ph / 2 - 0.2, ph / 2 + 0.2)
            xb = xp + back * (h + RIB + 0.5)
            core += box(min(xp, xb), max(xp, xb), -2.5, 2.5, -ph / 2 - 0.2, -ph / 2 + 3.0)
    else:
        # baie connecteur, batterie
        core += x_cyl(CHG_X1, BATT_X0 + 0.2, BAY_A_R)
        core += x_cyl(BATT_X0, BATT_X1, BATT_BORE_R, 128)
    # canal lateral 5 V / GND
    y0, y1, hz = SIDE_CH
    core += box(CHG_X1 - 1.5, BATT_X0, 6.0, y1, -hz, hz)
    core += box(BATT_X0 - 0.5, ESP_X0 + 0.6, y0, y1, -hz, hz)
    # ESP32-C3 : PCB + composants + place pour les soudures et fils au-dessus
    core += box(ESP_X0 - POCKET_CLR, ESP_X1 + 0.3, -ESP_W / 2 - 0.25, ESP_W / 2 + 0.25,
                ESP_Z0 - 0.2, ESP_Z0 + ESP_PCB + ESP_COMP + 1.2)
    core += box(ESP_X0 - ESP_USB_OUT - 0.6, ESP_X0 + 0.1, -4.9, 4.9,
                ESP_Z0 + ESP_PCB - 0.5, ESP_Z0 + ESP_PCB + ESP_COMP + 0.3)
    # cloison 2 : passage central des fils ESP32 -> IMU / LED
    core += x_cyl(ESP_X1, IMU_X0 + 0.1, 2.6)
    # IMU
    core += box(IMU_X0 - POCKET_CLR, IMU_X1 + POCKET_CLR, -IMU_W / 2 - 0.25, IMU_W / 2 + 0.25,
                IMU_Z0 - 1.0, IMU_Z0 + IMU_PCB + IMU_COMP + 1.2)
    # baie de soudure des pattes de la LED
    sy, sz = SOLDER_BAY[1]
    core += box(SOLDER_BAY[0], LED_X0 + 0.1, -sy, sy, -sz, sz)
    thin = usb_slot() + led_seat()
    return core + thin, core


def cavity_radius(xs, R):
    """Rayon interieur par tranche : rayon exterieur mini (tour complet, +-2 mm en X) - WALL."""
    rmin = R.min(axis=1)
    h = int(2.0 / DX)
    rmin = np.array([rmin[max(0, i - h): i + h + 1].min() for i in range(len(rmin))])
    return rmin - WALL


def cavity_section(r_in, th):
    """Section de la cavite, en rayon polaire r(theta).

    Chaque demi-coque s'imprime face de joint sur le plateau : son plafond est en |Z| maxi.
    Cercle de rayon rc, puis toit a 45 deg au-dessus et au-dessous, coupe par un pont plat
    (demi-largeur b) a r_top. Le coin du pont reste a r_in du centre : paroi WALL partout.
    """
    r_in = np.maximum(r_in, 0.2)[:, None]
    b = np.minimum(BRIDGE_HALF, 0.6 * r_in)
    r_top = np.sqrt(r_in ** 2 - b ** 2)
    rc = (r_top + b) / np.sqrt(2)
    c, s_ = np.abs(np.cos(th))[None, :], np.abs(np.sin(th))[None, :]
    roof = np.minimum(rc * np.sqrt(2) / (c + s_), r_top / np.maximum(s_, 1e-6))
    return np.where(s_ >= c, np.maximum(rc, roof), rc) * np.ones_like(c)


def cavity(xs, th, R):
    sel = (xs >= CAV_X0) & (xs <= CAV_X1)
    xc = xs[sel]
    rc = cavity_section(cavity_radius(xs, R)[sel], th)
    return to_manifold(tube_mesh(xc, th, rc))


FULL_Z = (-30.0, 30.0)


def board_frame(x0, x1, hw, zb, ztop, comps, tab_free=None, open_y=3.0, ledge=2.0, ledge_y=None, tab=0.8):
    """Cadre d'une carte (poche x0..x1, demi-largeur hw, dessous zb, dessus PCB ztop).

    Retourne (ribs, post) :
      ribs : murs d'extremite et coins lateraux, ajoutes AVANT de creuser les logements.
             Au-dessus de ztop + 1,6, les murs sont ouverts au centre (|y| < open_y) :
             passage des fils par-dessus la carte ;
      post : rebords sous les extremites de la carte et pattes au-dessus (entre les rangees
             de pastilles, |y| < ledge_y), ajoutes APRES : ils pincent la carte.
    """
    z0, z1 = FULL_Z
    zw = ztop + 1.6
    ribs = Manifold()
    for xa, xb in ((x0 - RIB, x0), (x1, x1 + RIB)):
        wall = box(xa, xb, -hw - RIB, hw + RIB, z0, z1)
        wall -= box(xa - 1, xb + 1, -open_y, open_y, zw, z1 + 1)
        ribs += wall
    for xa, xb in ((x0 - RIB, x0 + 2.5), (x1 - 2.5, x1 + RIB)):
        for sgn in (1, -1):
            ribs += box(xa, xb, *sorted((sgn * hw, sgn * (hw + RIB))), z0, z1)
    ly = hw if ledge_y is None else ledge_y
    ledges = Manifold()
    for xa, xb in ((x0 - 0.3, x0 + ledge), (x1 - ledge, x1 + 0.3)):
        ledges += box(xa, xb, -ly, ly, z0, zb)
    tabs = Manifold()
    for xa, xb in ((x0 - 0.3, x0 + tab), (x1 - tab, x1 + 0.3)):
        tabs += box(xa, xb, -ly, ly, ztop + 0.15, zw)
    if tab_free is not None:
        tabs -= tab_free
    return ribs, (ledges - comps) + (tabs - comps)


def supports():
    """Matiere rajoutee dans la cavite : (ribs avant logements, post apres logements)."""
    z0, z1 = FULL_Z
    ribs = Manifold()
    # pommeau : bloc autour du chargeur (comme avant)
    ribs += box(0.0, CHG_X1 + RIB, -CHG_W / 2 - 0.25 - RIB, CHG_W / 2 + 0.25 + RIB, z0, z1)
    # batterie : anneaux (le logement Ø BATT_BORE_R est recreuse ensuite) + butees aux bouts
    if ACCU == "amovible":
        h = (CLIP_PLATE[2] + 0.3) / 2
        ribs += x_cyl(CLIP_P1 - h - RIB, CLIP_P1 + h, 30.0)       # cloisons des contacts
        ribs += x_cyl(CLIP_P2 - h, CLIP_P2 + h + RIB, 30.0)
        a, L = CLIP_P1 + h, CLIP_BAY_L
        for xa in (a + 0.25 * L - RIB / 2, a + 0.5 * L - RIB / 2, a + 0.75 * L - RIB / 2):
            ribs += x_cyl(xa, xa + RIB, 30.0)
    else:
        for xa in (BATT_X0 - RIB, BATT_X0 + 0.25 * BATT_L, BATT_X0 + 0.5 * BATT_L - RIB / 2,
                   BATT_X0 + 0.75 * BATT_L - RIB, BATT_X1):
            ribs += x_cyl(xa, xa + RIB, 30.0)
    # ESP32 : rangees de pastilles le long des grands cotes -> pattes et rebords au centre
    mk = mocks()
    grow = lambda m: m + m.translate([0, 0, 0.4]) + m.translate([0.4, 0, 0]) + m.translate([-0.4, 0, 0])
    hw = ESP_W / 2 + 0.25
    r, p = board_frame(ESP_X0 - POCKET_CLR, ESP_X1 + 0.3, hw, ESP_Z0 - 0.2, ESP_Z0 + ESP_PCB,
                       # pattes au-dessus : cote USB seulement sur les bords (la prise passe au centre) ;
                       # aucune cote antenne (composants sur ce bord, verifie a l'essai)
                       grow(mk["esp32"]),
                       tab_free=box(ESP_X0 - 3, ESP_X0 + 7, -5.3, 5.3, z0, z1)
                                + box(ESP_X1 - 3, ESP_X1 + 3, -hw - 1, hw + 1, z0, z1),
                       open_y=4.5, ledge_y=6.3)
    ribs += r
    post = p
    hw = IMU_W / 2 + 0.25
    r, p = board_frame(IMU_X0 - POCKET_CLR, IMU_X1 + POCKET_CLR, hw, IMU_Z0, IMU_Z0 + IMU_PCB,
                       grow(mk["imu"]), open_y=3.0, ledge=1.5, ledge_y=3.5, tab=1.0)
    ribs += r
    post += p
    # piliers creux des pions
    for px, py, k in PINS:
        ribs += Manifold.cylinder(z1 - z0, k * (CHAMBER_R + PILLAR_WALL) + 0.1, k * (CHAMBER_R + PILLAR_WALL) + 0.1,
                                  48).translate([px, py, z0])
    return ribs, post


def pin_hole(x, y, upper: bool, k=1.0) -> Manifold:
    s = 1 if upper else -1
    h = z_cone(0, 0, 0.0, s * 0.3, HOLE_R + 0.3, HOLE_R)
    h += z_cone(0, 0, -s * 0.01, s * SHOULDER, HOLE_R, HOLE_R)
    h += z_cone(0, 0, s * (SHOULDER - 0.01), s * HOLE_DEPTH, CHAMBER_R, CHAMBER_R)
    return h.scale([k, k, k]).translate([x, y, 0])


def pin_check(x, y, k=1.0) -> Manifold:
    """Volume qui doit rester dans la matiere : chambre + 0,8 mm (x echelle)."""
    m = k * 0.8
    return z_cone(x, y, -k * (HOLE_DEPTH + 0.6), k * (HOLE_DEPTH + 0.6), k * CHAMBER_R + m, k * CHAMBER_R + m)


def pin_solid() -> Manifold:
    """Pion-clip double face, axe Z, centre a l'origine (plan de joint), echelle 1."""
    def half(s):
        p = z_cone(0, 0, 0, s * BARB_Z0, PIN_R, PIN_R)
        p += z_cone(0, 0, s * (BARB_Z0 - 0.01), s * BARB_Z1, PIN_R, BARB_R)
        p += z_cone(0, 0, s * (BARB_Z1 - 0.01), s * PIN_END, BARB_R, 1.15)
        return p
    pin = half(1) + half(-1)
    pin -= box(-3, 3, -SLOT_W / 2, SLOT_W / 2, SLOT_FROM, 10)
    pin -= box(-3, 3, -SLOT_W / 2, SLOT_W / 2, -10, -SLOT_FROM)
    return pin


# ---------------------------------------------------------------- maquettes
def mocks():
    zb = -CHG_USB_Z
    chg = box(CHG_X0, CHG_X1, -CHG_W / 2, CHG_W / 2, zb, zb + CHG_PCB)
    chg += box(CHG_X0 + 8, CHG_X1 - 3, -3, 3, zb + CHG_PCB, zb + CHG_TOP)   # bobine 2R2
    chg += stadium_x(0.0, CHG_X0 + 7.3, USB_C[0], USB_C[1])
    if ACCU == "amovible":
        pw, ph, pt = CLIP_PLATE
        # plaques poussees au fond de leur poche ; l'accu bute sur la cloison cote + :
        # le bossage de la plaque + (environ 1 mm) depasse de 0,3 mm et fait le contact
        h = (pt + 0.3) / 2
        f2 = CLIP_P2 - h
        batt = x_cyl(f2 - CLIP_CELL_L, f2, BATT_D / 2, 128)
        batt += box(CLIP_P1 - h, CLIP_P1 - h + pt, -pw / 2, pw / 2, -ph / 2, ph / 2)
        batt += box(CLIP_P2 + h - pt, CLIP_P2 + h, -pw / 2, pw / 2, -ph / 2, ph / 2)
        f1 = CLIP_P1 - h + pt
        r0, ls = CLIP_SPRING
        batt += Manifold.cylinder(ls, r0, 2.0, 32).rotate([0, 90, 0]).translate([f1, 0, 0])
    else:
        batt = x_cyl(BATT_X0 + 0.5, BATT_X0 + 0.5 + BATT_L, BATT_D / 2, 128)
    esp = box(ESP_X0, ESP_X1, -ESP_W / 2, ESP_W / 2, ESP_Z0, ESP_Z0 + ESP_PCB)
    esp += box(ESP_X0 - ESP_USB_OUT, ESP_X0 + 6.5, -4.47, 4.47, ESP_Z0 + ESP_PCB, ESP_Z0 + ESP_PCB + 3.2)
    esp += box(ESP_X0 + 8, ESP_X0 + 15, -3.5, 3.5, ESP_Z0 + ESP_PCB, ESP_Z0 + ESP_PCB + 0.9)
    esp += box(ESP_X1 - 4, ESP_X1 - 1, -6, 2, ESP_Z0 + ESP_PCB, ESP_Z0 + ESP_PCB + 1.0)   # antenne
    imu = box(IMU_X0, IMU_X1, -IMU_W / 2, IMU_W / 2, IMU_Z0, IMU_Z0 + IMU_PCB)
    imu += box(IMU_X0 + 7, IMU_X0 + 10, -1.5, 1.5, IMU_Z0 + IMU_PCB, IMU_Z0 + IMU_PCB + 0.9)
    led = x_cyl(LED_X0, LED_X0 + LED_FL_T, LED_FL_D / 2, 64)
    led += x_cyl(LED_X0 + LED_FL_T - 0.01, TIP_C, LED_D / 2, 64)
    led += Manifold.sphere(LED_D / 2, 64).translate([TIP_C, 0, 0])
    led += box(SOLDER_BAY[0] + 1, LED_X0 + 0.01, -1.27 - 0.25, -1.27 + 0.25, -0.25, 0.25)
    led += box(SOLDER_BAY[0] + 1, LED_X0 + 0.01, 1.27 - 0.25, 1.27 + 0.25, -0.25, 0.25)
    return {"charger": chg, "battery": batt, "esp32": esp, "imu": imu, "led": led}


# ---------------------------------------------------------------- rendus
SCAD_VIEW = """// Apercu {ver} (pieces generees par scripts/build_wand.py)
// view = "assembled", "exploded" ou "open" (demi-coque du dessus retiree)
view = "assembled";
gap = view == "exploded" ? 28 : 0;
module p(name) import(str("exports/preview/{name}-", name, "-{ver}.stl"), convexity = 10);
wood = [0.55, 0.36, 0.20];
if (view != "open") color(wood) translate([0, 0, gap]) p("upper");
color(wood * 1.12) translate([0, 0, -gap]) p("lower");
color([0.95, 0.95, 0.95]) p("pins");
color([0.10, 0.10, 0.10]) p("charger");
color([0.15, 0.25, 0.75]) p("battery");
color([0.05, 0.45, 0.35]) p("esp32");
color([0.45, 0.10, 0.55]) p("imu");
color([1.0, 0.95, 0.6]) p("led");
"""


def render_pngs():
    exe = shutil.which("openscad") or r"C:\Program Files\OpenSCAD\openscad.com"
    if not Path(exe).exists() and not shutil.which("openscad"):
        print("OpenSCAD introuvable : pas de rendus PNG")
        return
    scad = CAD_DIR / f"{NAME}-{VERSION}-view.scad"
    shots = {  # nom : (vue, camera oeil x,y,z,centre x,y,z, taille)
        "assembled": ("assembled", "125,-330,170,125,0,0", "1800,800"),
        "open": ("open", "125,-60,330,125,0,0", "1800,700"),
        "exploded": ("exploded", "125,-360,240,135,0,0", "1800,1000"),
        "pommel": ("assembled", "-45,-40,30,0,0,0", "1200,1000"),
        "open-handle": ("open", "10,-70,120,70,0,0", "1600,1000"),
        "open-tip": ("open", "205,-25,45,225,0,0", "1600,900"),
        "tip": ("assembled", "195,-45,30,228,0,0", "1600,900"),
    }
    for name, (view, cam, size) in shots.items():
        out = EXPORTS / f"{NAME}-{name}-{VERSION}.png"
        args = [exe, "-o", str(out), f"--imgsize={size}", "--colorscheme=Tomorrow",
                "-D", f'view="{view}"', "--projection=p", f"--camera={cam}"]
        args.append(str(scad))
        r = subprocess.run(args, cwd=CAD_DIR, capture_output=True, text=True)
        print(f"PNG {out.name} : {'ok' if r.returncode == 0 else r.stderr[-300:]}")


# ---------------------------------------------------------------- main
def main():
    EXPORTS.mkdir(exist_ok=True)
    PREVIEW.mkdir(exist_ok=True)
    xs, th, R = surface_radius()
    outer = to_manifold(tube_mesh(xs, th, R))
    hole, core = cavities()
    cav = cavity(xs, th, R)
    ribs, post = supports()
    hollow = cav - ribs
    solid = (outer - hollow - hole) + (post ^ cav)

    up_box = box(-5, WAND_LENGTH + 5, -40, 40, 0, 40)
    lo_box = box(-5, WAND_LENGTH + 5, -40, 40, -40, 0)
    # on enleve les miettes (< 1 mm3) laissees par la decoupe des rebords autour des composants :
    # des coques de quelques centiemes de mm que le trancheur voit comme des faces inversees
    crumbs = lambda m: Manifold.compose([c for c in m.decompose() if c.volume() > 1.0])
    up = crumbs(solid ^ up_box)
    lo = crumbs(solid ^ lo_box)
    for x, y, k in PINS:
        up -= pin_hole(x, y, True, k)
        lo -= pin_hole(x, y, False, k)
    pin = pin_solid()
    pins = Manifold()
    for x, y, k in PINS:
        pins += pin.scale([k, k, k]).translate([x, y, 0])
    mk = mocks()

    # ---- controles
    shrunk = to_manifold(tube_mesh(xs, th, np.maximum(R - WALL_MIN, 0.3)))
    print(f"{NAME} {VERSION} : longueur {WAND_LENGTH} mm")
    print(f"  chargeur X {CHG_X0:.1f}->{CHG_X1:.1f} ; batterie X {BATT_X0:.1f}->{BATT_X1:.1f} ; "
          + (f"[contacts X {CLIP_P1:.1f} / {CLIP_P2:.1f}, {CLIP_BAY_L:g} mm entre plaques] ; "
             if ACCU == "amovible" else "") +
          f"ESP32 X {ESP_X0:.1f}->{ESP_X1:.1f} ; IMU X {IMU_X0:.1f}->{IMU_X1:.1f} ; "
          f"LED X {LED_X0:.1f}->{LED_TOP:.1f} (peau mini {led_skin():.2f} mm)")
    print(f"  logements hors paroi mini {WALL_MIN} mm : {(core - shrunk).volume():.3f} mm3 (doit etre 0)")
    shrunk_w = to_manifold(tube_mesh(xs, th, np.maximum(R - WALL + 0.02, 0.3)))
    print(f"  cavite hors paroi {WALL} mm : {(cav - shrunk_w).volume():.3f} mm3 (doit etre 0)")
    for x, y, k in PINS:
        c = pin_check(x, y, k)
        print(f"  pion{'' if k == 1 else ' mini'} X={x:6.1f} Y={y:+5.1f} : hors matiere {(c - outer).volume() + (c ^ hollow).volume():6.3f} mm3, "
              f"contre logements {(c ^ core).volume():6.3f} mm3")
    shell = up + lo
    for name, m in mk.items():
        print(f"  collision {name:8s}/coques : {(shell ^ m).volume():.3f} mm3")
    print(f"  collision coque dessus/dessous : {(up ^ lo).volume():.3f} mm3")
    print(f"  pions/coques (serrage des ergots) : {(pins ^ shell).volume():.3f} mm3")
    for x in (0.5, 9, 22, 60, 101, 115, 130, 142, 158, 180, 200, 217, 237, 244, 248):
        i = int(np.searchsorted(xs, x))
        print(f"  X={x:6.1f}  Ø moy {2 * R[i].mean():5.1f}  Ø min {2 * R[i].min():5.1f}  Ø max {2 * R[i].max():5.1f}")

    # ---- exports a imprimer (face de joint sur le plateau)
    # pions couches (fibres dans l'axe), meplat de 0,2 mm (x echelle) pour tenir au plateau
    plate = Manifold()
    n_big = sum(1 for p in PINS if p[2] == 1) + 2
    n_small = sum(1 for p in PINS if p[2] != 1) + 2
    for i in range(n_big + n_small):
        k = 1.0 if i < n_big else PIN_SMALL
        cut = 1.1 * k
        pp = pin.scale([k, k, k]).rotate([0, 90, 0]) ^ box(-10, 10, -10, 10, -cut, 10)
        plate += pp.translate([0, i * 5.0, cut])
    parts = {
        "upper": up,
        "lower": lo.rotate([180, 0, 0]),
        "pins": plate,
    }
    for name, part in parts.items():
        tm = to_trimesh(part)
        tm.apply_translation([0, 0, -tm.bounds[0][2]])
        tm.export(EXPORTS / f"{NAME}-{name}-{VERSION}.stl")
        print(f"  {name}: {len(tm.faces)} faces, etanche={tm.is_watertight}, dims {np.round(tm.extents, 1)}, "
              f"volume {tm.volume / 1000:.1f} cm3")

    # ---- apercus (assemblage en place)
    for name, part in {"upper": up, "lower": lo, "pins": pins, **mk}.items():
        to_trimesh(part).export(PREVIEW / f"{NAME}-{name}-{VERSION}.stl")
    (CAD_DIR / f"{NAME}-{VERSION}-view.scad").write_text(
        SCAD_VIEW.replace("{ver}", VERSION).replace("{name}", NAME), encoding="utf-8")
    render_pngs()


if __name__ == "__main__":
    main()
