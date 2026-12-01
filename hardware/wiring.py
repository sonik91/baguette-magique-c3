"""Genere docs/cablage.svg (schema de cablage).   python hardware/wiring.py

Alimentation : 18650 -> LX-LBC3 (B+/B-) -> sortie OUT+/OUT- du LX-LBC3 (5 V) -> 5V/GND de l'ESP32.
"""
from pathlib import Path

W, H = 1240, 900
out = []


def a(s):
    out.append(s)


def rect(x, y, w, h, fill, stroke="#333", rx=10, sw=2):
    a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def text(x, y, s, size=14, anchor="start", weight="normal", fill="#222"):
    a(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}">{s}</text>')


def wire(pts, color, w=3.5):
    d = " ".join(f"{'M' if i == 0 else 'L'}{x},{y}" for i, (x, y) in enumerate(pts))
    a(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')


def dot(x, y, color="#222", r=5):
    a(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')


def pad(x, y):
    a(f'<circle cx="{x}" cy="{y}" r="6" fill="#d4a017" stroke="#7a5c00" stroke-width="1.5"/>')


def ground(x, y):
    """Masse : etiquette GND sous (x, y). Toutes les etiquettes GND sont le meme fil."""
    wire([(x, y), (x, y + 18)], BLK, 3)
    w = 52
    a(f'<rect x="{x - w / 2}" y="{y + 18}" width="{w}" height="22" rx="11" fill="#222" stroke="#222" stroke-width="2"/>')
    text(x, y + 34, "GND", 12, "middle", "bold", "#fff")


def flag(x, y, name, color, side="L"):
    """Etiquette de liaison : meme nom = meme fil."""
    w = 12 + 8 * len(name)
    x0 = x - w if side == "L" else x
    a(f'<rect x="{x0}" y="{y - 11}" width="{w}" height="22" rx="11" fill="#fff" stroke="{color}" stroke-width="2.5"/>')
    text(x0 + w / 2, y + 5, name, 12, "middle", "bold", color)


def resistor(x, y, label, vertical=True):
    if vertical:
        rect(x - 9, y - 22, 18, 44, "#f3e3c3", "#555", 3, 1.5)
        text(x + 16, y + 5, label, 13)
    else:
        rect(x - 22, y - 9, 44, 18, "#f3e3c3", "#555", 3, 1.5)
        if label:
            text(x, y - 15, label, 13, "middle")


RED, BLK, ORA, BLU, GRN, PUR, YEL, GRY, PNK = (
    "#d32f2f", "#222", "#ef8c00", "#1e63c4", "#2e9d48", "#8e3bb5", "#c9a400", "#888", "#e8556d")
P = {}

a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif">')
a(f'<rect width="{W}" height="{H}" fill="#fbfaf7"/>')
text(30, 40, "Baguette C3 — câblage", 24, weight="bold")
text(30, 64, "18650 → LX-LBC3 → ESP32-C3 SuperMini · GY-LSM6DS3 · LED 5 mm", 14, fill="#555")

# ---------------- batterie (au-dessus du chargeur : fils sans croisement)
bx, by = 40, 92
rect(bx, by, 250, 62, "#3f7f3f", "#234", 12)
rect(bx + 250, by + 20, 10, 22, "#9a9a9a", "#555", 2)
text(bx + 125, by + 28, "18650  3,7 V", 17, "middle", "bold", "#fff")
text(bx + 125, by + 49, "câble PH2.0 (rouge +, noir −)", 12, "middle", fill="#e7f3e7")

# ---------------- chargeur : B+/B- dessus (arriere), OUT+/OUT- dessous
cx, cy, cw, ch = 40, 210, 230, 150
rect(cx, cy, cw, ch, "#2b2b2b", "#111")
text(cx + 115, cy + 52, "LX-LBC3", 18, "middle", "bold", "#fff")
text(cx + 115, cy + 72, "charge + protection + boost 5 V", 12, "middle", fill="#ccc")
rect(cx - 18, cy + 92, 34, 40, "#bbb", "#666", 4)
text(cx + 24, cy + 117, "USB-C (recharge)", 12, fill="#fff")
BP, BM = (150, cy), (230, cy)
OP, OM = (cx + cw, cy + 95), (cx + cw, cy + 130)
for p_ in (BP, BM, OP, OM):
    pad(*p_)
text(BP[0], cy + 24, "B+", 14, "middle", fill="#fff")
text(BM[0], cy + 24, "B−", 14, "middle", fill="#fff")
text(OP[0] - 12, OP[1] + 5, "OUT+", 13, "end", fill="#fff")
text(OM[0] - 12, OM[1] + 5, "OUT−", 13, "end", fill="#fff")
text(BM[0] + 16, cy - 8, "dessus", 11, fill="#777")
text(OP[0] + 10, OP[1] - 14, "dessous", 11, fill="#777")
wire([(BP[0], by + 62), BP], RED)
wire([(BM[0], by + 62), BM], BLK)
text(cx, cy + ch + 22, "Les pastilles OUT sont en parallèle avec l'USB-C :", 12, fill="#555")
text(cx, cy + ch + 38, "en charge, l'USB alimente directement l'ESP32.", 12, fill="#555")

# ---------------- ESP32-C3 SuperMini (brochage : USB en haut)
ex, ey, ew, eh = 560, 130, 210, 390
rect(ex, ey, ew, eh, "#1f3f8f", "#0d2050")
rect(ex + ew / 2 - 22, ey - 16, 44, 26, "#bbb", "#666", 4)
text(ex + ew / 2, ey + 40, "ESP32-C3", 18, "middle", "bold", "#fff")
text(ex + ew / 2, ey + 60, "SuperMini", 14, "middle", fill="#cfd8f5")
left = ["5V", "GND", "3V3", "GPIO4", "GPIO3", "GPIO2", "GPIO1", "GPIO0"]
right = ["GPIO5", "GPIO6", "GPIO7", "GPIO8", "GPIO9", "GPIO10", "GPIO20", "GPIO21"]
for i, (l, r) in enumerate(zip(left, right)):
    y = ey + 100 + i * 38
    pad(ex, y); pad(ex + ew, y)
    text(ex + 14, y + 5, l, 14, fill="#fff")
    text(ex + ew - 14, y + 5, r, 14, "end", fill="#fff")
    P[l], P[r] = (ex, y), (ex + ew, y)
text(ex + ew / 2, ey + eh + 24, "LED rouge d'alimentation de la carte :", 12, "middle", fill="#b3261e")
text(ex + ew / 2, ey + eh + 40, "à dessouder (~1 mA en permanence)", 12, "middle", fill="#b3261e")

# alimentation : OUT+ -> 5V, OUT- -> GND
wire([OP, (420, OP[1]), (420, P["5V"][1]), P["5V"]], RED)
wire([OM, (400, OM[1]), (400, P["GND"][1]), P["GND"]], BLK)
dot(470, P["GND"][1], BLK)
ground(470, P["GND"][1])
text(430, P["5V"][1] - 10, "5 V", 12, fill=RED)
flag(P["3V3"][0] - 26, P["3V3"][1], "3V3", ORA)
wire([(P["3V3"][0] - 26, P["3V3"][1]), P["3V3"]], ORA)
flag(P["GPIO3"][0] - 26, P["GPIO3"][1], "INT1", PUR)
wire([(P["GPIO3"][0] - 26, P["GPIO3"][1]), P["GPIO3"]], PUR)

# pont diviseur sur la batterie (B+) -> GPIO1
dvx = 150
wire([(BP[0], 182), (12, 182), (12, 410), (dvx, 410)], RED)
dot(BP[0], 182, RED)
resistor(dvx, 432, "100 kΩ")
wire([(dvx, 454), (dvx, P["GPIO1"][1]), P["GPIO1"]], GRY)
dot(dvx, P["GPIO1"][1], GRY)
resistor(dvx, P["GPIO1"][1] + 44, "100 kΩ")
ground(dvx, P["GPIO1"][1] + 66)
text(190, 600, "Pont diviseur (optionnel) :", 12, fill="#555")
text(190, 616, "mesure de la batterie, GPIO1 = Vbat / 2", 12, fill="#555")

# ---------------- GY-LSM6DS3 (brochage releve sur la photo du module)
ix, iy, iw, ih = 920, 110, 200, 330
rect(ix, iy, iw, ih, "#6a2c8a", "#3a1050")
text(ix + iw / 2, iy + 32, "GY-LSM6DS3", 17, "middle", "bold", "#fff")
for i, n in enumerate(["VIN", "3V3", "GND", "SCL", "SDA", "CS", "SAO"]):
    y = iy + 70 + i * 36
    pad(ix, y); text(ix + 14, y + 5, n, 14, fill="#fff"); P["I" + n] = (ix, y)
for i, n in enumerate(["OCS", "INT2", "INT1", "SCX", "SDX"]):
    y = iy + 88 + i * 36
    pad(ix + iw, y); text(ix + iw - 14, y + 5, n, 14, "end", fill="#fff"); P["I" + n] = (ix + iw, y)

flag(P["I3V3"][0] - 30, P["I3V3"][1], "3V3", ORA)
wire([(P["I3V3"][0] - 30, P["I3V3"][1]), P["I3V3"]], ORA)
wire([P["IGND"], (P["IGND"][0] - 30, P["IGND"][1])], BLK)
a(f'<rect x="{P["IGND"][0] - 82}" y="{P["IGND"][1] - 11}" width="52" height="22" rx="11" fill="#222"/>')
text(P["IGND"][0] - 56, P["IGND"][1] + 5, "GND", 12, "middle", "bold", "#fff")
flag(P["ICS"][0] - 30, P["ICS"][1], "3V3", ORA)
wire([(P["ICS"][0] - 30, P["ICS"][1]), P["ICS"]], ORA)
text(ix + 48, P["ICS"][1] + 5, "(mode I²C)", 12, fill="#ffd27a")
flag(P["IINT1"][0] + 30, P["IINT1"][1], "INT1", PUR, "R")
wire([P["IINT1"], (P["IINT1"][0] + 30, P["IINT1"][1])], PUR)
text(ix + iw / 2, iy + ih + 22, "VIN, SAO, OCS, INT2, SCX, SDX : libres", 12, "middle", fill="#777")
wire([P["GPIO6"], (812, P["GPIO6"][1]), (812, P["ISDA"][1]), P["ISDA"]], BLU)
wire([P["GPIO7"], (835, P["GPIO7"][1]), (835, P["ISCL"][1]), P["ISCL"]], GRN)
text(780, P["GPIO6"][1] - 8, "SDA", 12, fill=BLU)
text(780, P["GPIO7"][1] + 18, "SCL", 12, fill=GRN)

# ---------------- LED
lx, ly = 1010, 580
wire([P["GPIO10"], (880, P["GPIO10"][1]), (880, ly), (lx - 60, ly)], YEL)
resistor(lx - 38, ly, "", vertical=False)
text(lx - 38, ly + 30, "R (note)", 12, "middle")
wire([(lx - 16, ly), (lx, ly)], YEL)
a(f'<polygon points="{lx},{ly - 16} {lx},{ly + 16} {lx + 26},{ly}" fill="#ffe680" stroke="#7a6000" stroke-width="2"/>')
a(f'<line x1="{lx + 27}" y1="{ly - 16}" x2="{lx + 27}" y2="{ly + 16}" stroke="#7a6000" stroke-width="3"/>')
text(lx + 13, ly - 26, "LED 5 mm", 13, "middle", "bold")
text(lx + 2, ly + 48, "+ = patte longue", 11, "middle", fill="#555")
wire([(lx + 28, ly), (1090, ly)], BLK)
ground(1090, ly)

text(30, 682, "Liaisons par étiquette : deux étiquettes de même nom (3V3, INT1, GND) sont reliées par un fil.", 12, fill="#555")
text(30, 700, "GND = UNE seule masse commune : broche GND de l'ESP32, elle-même reliée à OUT− du chargeur. "
     "Capteur, LED et pont diviseur s'y raccordent, pas directement sur l'accu (B−).", 12, "start", "bold", "#222")

# ---------------- notes
ny = 730
notes = [
    ("Alimentation", "18650 → B+/B− du LX-LBC3 → sortie OUT+/OUT− (5 V, pastilles sous la carte) → 5V/GND de l'ESP32."),
    ("À tester", "avant d'assembler : ESP32 en veille (commande « s »), mesurer OUT+ après 1 min. Si le boost s'est coupé"),
    ("", "(≈ 0 V), l'ESP32 n'est plus alimenté et la baguette ne se réveillera pas."),
    ("Résistance LED", "rouge / orange / jaune : 100 Ω (~13 mA) — blanche / bleue / verte : 33 Ω (~5 à 10 mA, 3,3 V est juste)."),
    ("USB de l'ESP32", "ne pas le brancher en même temps que la batterie : son 5 V rejoindrait la sortie du chargeur."),
    ("", "Flasher l'ESP32 seul avant le câblage, puis mises à jour par Wi-Fi."),
]
for i, (k, v) in enumerate(notes):
    if k:
        text(30, ny + i * 26, f"{k} :", 13, weight="bold")
    text(160, ny + i * 26, v, 13)
a("</svg>")
dst = Path(__file__).resolve().parent.parent / "docs" / "cablage.svg"
dst.parent.mkdir(exist_ok=True)
dst.write_text("\n".join(out), encoding="utf-8")
print(dst)
