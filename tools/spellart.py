"""Dessine chaque sort a partir des gestes enregistres : trajectoire de la pointe de la baguette,
vue de derriere l'utilisateur, avec un point de depart et une fleche d'arrivee.

    python tools/spellart.py              # models/spells/<sort>.svg + models/spells.json
    python tools/spellart.py --upload     # ... et envoie les dessins a la baguette

train.py le fait aussi a chaque entrainement. La baguette garde les dessins (/spells.json), les
affiche sur sa page et envoie le catalogue a Home Assistant (webhook, evenement "catalog").

Methode : le gyroscope est integre pour suivre la direction de la pointe (axe X de l'IMU) depuis
la pause de visee, puis la trajectoire est projetee autour de sa direction moyenne (projection
azimutale : pas de saut quand la pointe passe a la verticale). Le dessin d'un sort est la moyenne
des gestes les plus typiques (ceux proches du geste median).
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wandmodel as wm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TIP = np.array([1.0, 0.0, 0.0])   # axe de la baguette dans le repere de l'IMU (WAND_AXIS = 0, signe +)
POINTS = 48
COLOR = "#d98a3d"                  # lisible sur fond clair comme sombre


def _qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def _rot(q, v):
    return _qmul(_qmul(q, np.r_[0.0, v]), q * np.array([1, -1, -1, -1]))[1:]


def trajectory(x: np.ndarray, rate: float = 100.0) -> np.ndarray:
    """x : (L, 6) en g et dps -> (L, 2) en degres (droite, haut), depart en (0, 0)."""
    dt = 1.0 / rate
    up = x[: min(5, len(x)), :3].mean(0)
    up /= np.linalg.norm(up) + 1e-9
    fwd = TIP - TIP.dot(up) * up
    if np.linalg.norm(fwd) < 0.2:  # pointe verticale au depart
        ref = np.array([0.0, 0.0, 1.0])
        fwd = ref - ref.dot(up) * up
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    q = np.array([1.0, 0.0, 0.0, 0.0])
    v = []
    for row in x:
        w = np.radians(row[3:6])
        ang = np.linalg.norm(w) * dt
        if ang > 0:
            q = _qmul(q, np.r_[np.cos(ang / 2), np.sin(ang / 2) * w / np.linalg.norm(w)])
        t = _rot(q, TIP)
        v.append([t.dot(right), t.dot(fwd), t.dot(up)])
    v = np.array(v)
    c = v.mean(0)
    c /= np.linalg.norm(c)
    rx = np.cross(c, [0.0, 0.0, 1.0])
    if np.linalg.norm(rx) < 0.2:
        rx = np.array([1.0, 0.0, 0.0])
    rx /= np.linalg.norm(rx)
    uy = np.cross(rx, c)
    ang = np.arccos(np.clip(v @ c, -1, 1))
    px, py = v @ rx, v @ uy
    n = np.hypot(px, py) + 1e-9
    p = np.degrees(np.c_[ang * px / n, ang * py / n])
    return p - p[0]


def _by_length(p: np.ndarray, n: int = POINTS) -> np.ndarray:
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    if d[-1] < 1e-6:
        return np.repeat(p[:1], n, 0)
    s = np.linspace(0, d[-1], n)
    return np.c_[np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])]


def representative(samples: list[wm.Sample]) -> np.ndarray:
    """Trajectoire type d'un sort : moyenne des ~40 % de gestes les plus proches du geste median."""
    T = np.array([_by_length(trajectory(s.data, s.meta.get("rate", 100))) for s in samples])
    if len(T) == 1:
        return T[0]
    D = np.abs(T[:, None] - T[None]).mean(axis=(2, 3))
    med = D.sum(1).argmin()
    k = max(3, int(len(T) * 0.4))
    p = T[np.argsort(D[med])[:k]].mean(0)
    # lissage leger (les extremites restent en place)
    q = p.copy()
    q[1:-1] = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return q


def svg(p: np.ndarray, size: int = 120) -> str:
    """Trajectoire (degres) -> SVG carre, transparent."""
    m = 14
    lo, hi = p.min(0), p.max(0)
    span = max(float((hi - lo).max()), 40.0)  # un petit geste n'est pas grossi a l'extreme
    s = (size - 2 * m) / span
    c = (lo + hi) / 2
    xy = np.c_[size / 2 + (p[:, 0] - c[0]) * s, size / 2 - (p[:, 1] - c[1]) * s]
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    # fleche au bout, orientee selon les derniers points
    e = xy[-1]
    back = xy[max(0, len(xy) - 5)]
    u = e - back
    u = u / (np.linalg.norm(u) + 1e-9)
    nrm = np.array([-u[1], u[0]])
    a1, a2 = e - 11 * u + 6 * nrm, e - 11 * u - 6 * nrm
    tip = e + 2 * u
    st = xy[0]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">'
            f'<path d="{d}" fill="none" stroke="{COLOR}" stroke-opacity=".25" stroke-width="11" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{COLOR}" stroke-width="4.5" stroke-linecap="round" '
            f'stroke-linejoin="round"/>'
            f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {a1[0]:.1f},{a1[1]:.1f} {a2[0]:.1f},{a2[1]:.1f}" '
            f'fill="{COLOR}"/>'
            f'<circle cx="{st[0]:.1f}" cy="{st[1]:.1f}" r="6.5" fill="#3fa66b" stroke="#fff" stroke-width="2"/>'
            '</svg>')


def build(data: Path, out_dir: Path, labels: list[str] | None = None) -> dict[str, str]:
    """Dessine les sorts (libelles sans « _ ») -> {libelle: data URI}; ecrit les SVG et spells.json."""
    samples = wm.load_dataset(data)
    names = sorted({s.label for s in samples} if labels is None else labels)
    names = [l for l in names if not l.startswith("_")]
    svg_dir = out_dir / "spells"
    svg_dir.mkdir(parents=True, exist_ok=True)
    for old in svg_dir.glob("*.svg"):
        if old.stem not in names:
            old.unlink()
    out = {}
    for l in names:
        ss = [s for s in samples if s.label == l]
        if not ss:
            continue
        doc = svg(representative(ss))
        (svg_dir / f"{l}.svg").write_text(doc, encoding="utf-8")
        out[l] = "data:image/svg+xml;base64," + base64.b64encode(doc.encode()).decode()
    (out_dir / "spells.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    return out


def upload(spells: dict[str, str], host: str, password: str | None = None) -> None:
    import requests
    auth = ("admin", password) if password else None
    r = requests.post(f"http://{host}/api/spells", data=json.dumps(spells, separators=(",", ":")),
                      headers={"Content-Type": "application/json"}, auth=auth, timeout=30)
    if not r.ok:
        sys.exit(f"Envoi des dessins refuse ({r.status_code}) : {r.text}")
    print(f"Dessins envoyes a {host} : {', '.join(spells) or 'aucun'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "dataset")
    ap.add_argument("--out", type=Path, default=ROOT / "models")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--host", default="baguette.local")
    ap.add_argument("--password")
    a = ap.parse_args()
    spells = build(a.data, a.out)
    print(f"Dessins : {a.out / 'spells'} ({', '.join(spells) or 'aucun'})")
    if a.upload:
        upload(spells, a.host, a.password)


if __name__ == "__main__":
    main()
