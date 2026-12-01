"""Enregistre sur le PC les gestes faits en mode apprentissage.

    python tools/collect.py --label lumos          # passe la baguette en apprentissage « lumos »
    python tools/collect.py --label _autre         # mouvements qui ne sont pas des sorts
    python tools/collect.py --import gestes.json   # fichier telecharge depuis la page de la baguette

Chaque geste est enregistre tel que publie par la baguette dans dataset/<libelle>/.
Ctrl+C remet la baguette en mode normal (sauf --keep-mode).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "dataset"


def save(g: dict, out: Path) -> Path:
    label = g.get("label") or "inconnu"
    d = out / label
    d.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    f = d / f"{label}-{stamp}-{g.get('id', 0)}.json"
    f.write_text(json.dumps(g, separators=(",", ":")), encoding="utf-8")
    return f


def summary(out: Path) -> str:
    counts = {d.name: len(list(d.glob("*.json"))) for d in sorted(out.glob("*")) if d.is_dir()}
    return ", ".join(f"{k} {v}" for k, v in counts.items()) or "vide"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--host", default="baguette.local")
    p.add_argument("--label", help="libelle des gestes a enregistrer (passe la baguette en apprentissage)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--password", help="mot de passe d'administration de la baguette")
    p.add_argument("--keep-mode", action="store_true", help="ne pas revenir au mode normal a la fin")
    p.add_argument("--import", dest="imp", type=Path, help="importer un fichier telecharge depuis la page")
    a = p.parse_args()

    if a.imp:
        gestures = json.loads(a.imp.read_text(encoding="utf-8"))
        for g in gestures:
            save(g, a.out)
        print(f"{len(gestures)} gestes importes. Jeu de donnees : {summary(a.out)}")
        return

    base = f"http://{a.host}"
    auth = ("admin", a.password) if a.password else None
    s = requests.Session()
    status = s.get(f"{base}/api/status", timeout=10).json()
    since = status.get("lastGestureId", 0)
    if a.label:
        r = s.post(f"{base}/api/mode", json={"mode": "learning", "label": a.label}, auth=auth, timeout=10)
        r.raise_for_status()
        status = r.json()
    print(f"Baguette {status['name']} ({status['ip']}), mode {status['mode']}, libelle « {status['learnLabel']} »")
    print("Pause, geste, immobilite... Ctrl+C pour arreter.")
    n = 0
    try:
        while True:
            try:
                r = s.get(f"{base}/api/gestures", params={"since": since}, timeout=10)
            except requests.RequestException as e:
                print(f"  (baguette injoignable : {e.__class__.__name__}, nouvel essai)")
                time.sleep(2)
                continue
            if r.status_code == 204:
                time.sleep(0.4)
                continue
            r.raise_for_status()
            g = r.json()
            since = g["id"]
            f = save(g, a.out)
            n += 1
            pred = g.get("prediction") or "-"
            mark = "" if not g.get("prediction") else ("  OK" if pred == g["label"] else "  <- modele se trompe")
            print(f"  #{g['id']:4d} {g['label']:<12} {len(g['samples']) * 10:5d} ms  "
                  f"modele : {pred} {g.get('confidence', 0) * 100:3.0f} %{mark}   -> {f.relative_to(a.out)}")
    except KeyboardInterrupt:
        pass
    finally:
        if a.label and not a.keep_mode:
            try:
                s.post(f"{base}/api/mode", json={"mode": "normal"}, auth=auth, timeout=5)
            except requests.RequestException:
                pass
    print(f"\n{n} gestes enregistres. Jeu de donnees : {summary(a.out)}")


if __name__ == "__main__":
    main()
