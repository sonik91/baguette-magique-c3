"""Entraine le modele de reconnaissance sur dataset/ et l'exporte pour la baguette.

    python tools/train.py                         # entraine, evalue, ecrit models/model.bin
    python tools/train.py --upload                # ... puis l'envoie a la baguette (Wi-Fi)
    python tools/train.py --upload --host 192.168.1.42 --password secret

Les libelles qui commencent par « _ » (ex. _autre) sont des mouvements a rejeter : il en faut
pour que la baguette ne prenne pas n'importe quel geste pour un sort.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wandmodel as wm  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- augmentation
def rotation(max_deg: float, rng) -> np.ndarray:
    """Petite rotation aleatoire : montage de l'IMU, prise en main differente."""
    ax = rng.normal(size=3)
    ax /= np.linalg.norm(ax)
    a = np.radians(rng.uniform(-max_deg, max_deg))
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def augment(x: np.ndarray, rng) -> np.ndarray:
    L = len(x)
    # coupe de quelques echantillons au debut et a la fin (decoupe un peu differente)
    c0, c1 = rng.integers(0, max(1, L // 12), 2)
    x = x[c0:L - c1] if L - c0 - c1 >= 8 else x
    # vitesse du geste
    x = wm.resample(x, max(8, int(len(x) * rng.uniform(0.8, 1.25))))
    R = rotation(12, rng)
    x = np.concatenate([x[:, :3] @ R.T, x[:, 3:] @ R.T], axis=1)
    x = x * rng.uniform(0.9, 1.1)
    x[:, :3] += rng.normal(0, 0.02, (len(x), 3))
    x[:, 3:] += rng.normal(0, 3.0, (len(x), 3))
    return x.astype(np.float32)


def make_xy(samples, labels, rng=None, copies=0):
    X, y = [], []
    for s in samples:
        X.append(wm.prepare(s.data))
        y.append(labels.index(s.label))
        for _ in range(copies):
            X.append(wm.prepare(augment(s.data, rng)))
            y.append(labels.index(s.label))
    return np.stack(X), np.asarray(y)


def split(samples, val_frac, rng):
    by = {}
    for s in samples:
        by.setdefault(s.label, []).append(s)
    train, val = [], []
    for lab, items in by.items():
        idx = rng.permutation(len(items))
        nv = int(round(len(items) * val_frac)) if len(items) >= 5 else 0
        val += [items[i] for i in idx[:nv]]
        train += [items[i] for i in idx[nv:]]
    return train, val


def confusion(y, p, labels):
    n = len(labels)
    m = np.zeros((n, n), int)
    for a, b in zip(y, p):
        m[a, b] += 1
    w = max(8, max(len(l) for l in labels) + 1)
    print("\nMatrice de confusion (lignes : vrai, colonnes : predit)")
    print(" " * w + "".join(f"{l[:7]:>8}" for l in labels))
    for i, l in enumerate(labels):
        print(f"{l:<{w}}" + "".join(f"{v:8d}" for v in m[i]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "dataset")
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "model.bin")
    ap.add_argument("--epochs", type=int, default=200)
    ap.add_argument("--copies", type=int, default=15, help="exemples augmentes par geste enregistre")
    ap.add_argument("--val", type=float, default=0.2, help="part gardee pour l'evaluation")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--host", default="baguette.local")
    ap.add_argument("--password")
    a = ap.parse_args()

    import tensorflow as tf
    tf.keras.utils.set_random_seed(a.seed)
    rng = np.random.default_rng(a.seed)

    samples = wm.load_dataset(a.data)
    counts = Counter(s.label for s in samples)
    labels = sorted(counts)
    if len(labels) < 2:
        sys.exit(f"Il faut au moins 2 libelles dans {a.data} (trouve : {dict(counts)})")
    print("Jeu de donnees : " + ", ".join(f"{l} {counts[l]}" for l in labels))
    if not any(l.startswith("_") for l in labels):
        print("Attention : aucun libelle « _autre » : tout geste ressemblera a un sort.")
    for l in labels:
        if counts[l] < 10:
            print(f"Attention : seulement {counts[l]} exemples de « {l} » (viser 20 ou plus).")

    train, val = split(samples, a.val, rng)
    Xt, yt = make_xy(train, labels, rng, a.copies)
    weights = {i: len(yt) / (len(labels) * max(1, np.sum(yt == i))) for i in range(len(labels))}
    model = wm.build_model(len(labels))
    model.compile(optimizer=tf.keras.optimizers.Adam(2e-3), loss="sparse_categorical_crossentropy",
                  metrics=["accuracy"])
    cbs = [tf.keras.callbacks.ReduceLROnPlateau("loss", factor=0.5, patience=10, verbose=0),
           tf.keras.callbacks.EarlyStopping("loss", patience=25, restore_best_weights=True)]
    model.fit(Xt, yt, epochs=a.epochs, batch_size=32, class_weight=weights, verbose=2 if a.epochs < 20 else 0,
              callbacks=cbs, shuffle=True)
    acc_t = model.evaluate(*make_xy(train, labels), verbose=0)[1]
    print(f"\nPrecision sur l'entrainement : {acc_t * 100:.1f} %")
    if val:
        Xv, yv = make_xy(val, labels)
        pv = model.predict(Xv, verbose=0).argmax(1)
        print(f"Precision sur l'evaluation ({len(val)} gestes jamais vus) : {np.mean(pv == yv) * 100:.1f} %")
        confusion(yv, pv, labels)
        bad = [(s, labels[p]) for s, p, y in zip(val, pv, yv) if p != y]
        for s, p in bad[:10]:
            print(f"  erreur : {s.path.relative_to(a.data)} -> {p}")

    a.out.parent.mkdir(parents=True, exist_ok=True)
    wm.export(model, labels, a.out, examples=dict(counts))
    # verification : le moteur de reference (identique au firmware) donne les memes sorties
    _, layers = wm.load_bin(a.out)
    Xc, _ = make_xy(samples[:50], labels)
    ref = model.predict(Xc, verbose=0)
    mine = np.stack([wm.forward(layers, x) for x in Xc])
    err = float(np.abs(ref - mine).max())
    print(f"\nModele ecrit : {a.out} ({a.out.stat().st_size / 1024:.1f} ko, "
          f"{model.count_params()} parametres) ; ecart moteur baguette / TensorFlow : {err:.2e}")
    if err > 1e-4:
        sys.exit("Ecart trop grand : export incorrect")

    import spellart
    spells = spellart.build(a.data, a.out.parent, labels)
    print(f"Dessins des sorts : {a.out.parent / 'spells'} ({', '.join(spells)})")

    if a.upload:
        import requests
        auth = ("admin", a.password) if a.password else None
        with open(a.out, "rb") as f:
            r = requests.post(f"http://{a.host}/api/model", files={"file": ("model.bin", f)}, auth=auth, timeout=30)
        if r.ok:
            print(f"Envoye a {a.host} : {r.json()['model']['labels']}")
        else:
            sys.exit(f"Envoi refuse ({r.status_code}) : {r.text}")
        spellart.upload(spells, a.host, a.password)


if __name__ == "__main__":
    main()
