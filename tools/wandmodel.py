"""Outils partages : jeu de donnees, pretraitement, modele Keras et format /model.bin.

Le pretraitement (reechantillonnage lineaire + mise a l'echelle) est le meme que dans le
firmware (firmware/src/model.cpp, prepare()). Toute modification doit etre faite des deux cotes.

Format model.bin (petit-boutiste) :
    "WMDL"  u16 version=1  u16 n  <n octets d'en-tete JSON>
    u16 nombre de couches, puis pour chaque couche : u8 type, puis
      1 CONV1D    u16 k, u16 in, u16 out, u8 relu, f32 w[k][in][out], f32 b[out]   (padding same)
      2 MAXPOOL1D u16 pool                                                         (stride = pool)
      3 GAP       (moyenne sur le temps)
      4 DENSE     u16 in, u16 out, u8 relu, f32 w[in][out], f32 b[out]
      5 SOFTMAX
En-tete JSON : labels, length, channels (6), scale (6), trained, examples.
"""
from __future__ import annotations

import json
import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

CHANNELS = ["ax", "ay", "az", "gx", "gy", "gz"]
LENGTH = 64                                  # pas de temps vus par le modele
SCALE = [2.0, 2.0, 2.0, 500.0, 500.0, 500.0]  # g, g, g, dps, dps, dps
RATE = 100

CONV1D, MAXPOOL1D, GAP, DENSE, SOFTMAX = 1, 2, 3, 4, 5


# ---------------------------------------------------------------- jeu de donnees
@dataclass
class Sample:
    label: str
    data: np.ndarray          # (L, 6) en g et dps
    path: Path | None = None
    meta: dict = field(default_factory=dict)


def gesture_to_array(g: dict) -> np.ndarray:
    """Geste JSON publie par la baguette (mg et 0,1 dps) -> (L, 6) en g et dps."""
    a = np.asarray(g["samples"], dtype=np.float32)
    return np.concatenate([a[:, :3] / 1000.0, a[:, 3:] / 10.0], axis=1)


def load_dataset(root: Path) -> list[Sample]:
    """dataset/<libelle>/*.json (un geste par fichier, tel que publie par la baguette)."""
    out = []
    for f in sorted(Path(root).glob("*/*.json")):
        g = json.loads(f.read_text(encoding="utf-8"))
        x = gesture_to_array(g)
        if len(x) >= 2:
            out.append(Sample(f.parent.name, x, f, {k: v for k, v in g.items() if k != "samples"}))
    return out


def resample(x: np.ndarray, n: int = LENGTH) -> np.ndarray:
    """Meme formule que prepare() dans model.cpp : t_i = i (L-1) / (n-1), interpolation lineaire."""
    L = len(x)
    t = np.arange(n, dtype=np.float64) * (L - 1) / (n - 1) if n > 1 else np.zeros(1)
    i0 = np.minimum(np.floor(t).astype(int), L - 1)
    i1 = np.minimum(i0 + 1, L - 1)
    f = (t - i0)[:, None]
    return (x[i0] * (1 - f) + x[i1] * f).astype(np.float32)


def prepare(x: np.ndarray, n: int = LENGTH, scale=SCALE) -> np.ndarray:
    return resample(x, n) / np.asarray(scale, np.float32)


# ---------------------------------------------------------------- modele
def build_model(n_labels: int, length: int = LENGTH):
    import tensorflow as tf
    L = tf.keras.layers
    return tf.keras.Sequential([
        L.Input((length, 6)),
        L.Conv1D(16, 5, padding="same", activation="relu"),
        L.MaxPooling1D(2),
        L.Conv1D(32, 5, padding="same", activation="relu"),
        L.MaxPooling1D(2),
        L.Conv1D(32, 3, padding="same", activation="relu"),
        L.GlobalAveragePooling1D(),
        L.Dropout(0.3),
        L.Dense(32, activation="relu"),
        L.Dropout(0.3),
        L.Dense(n_labels, activation="softmax"),
    ])


def _act(layer) -> tuple[bool, bool]:
    """(relu, softmax) pour l'activation d'une couche Keras."""
    name = layer.activation.__name__ if hasattr(layer, "activation") else "linear"
    if name not in ("relu", "linear", "softmax"):
        raise ValueError(f"{layer.name} : activation {name} non geree")
    return name == "relu", name == "softmax"


def export(model, labels: list[str], path: Path, length: int = LENGTH, scale=SCALE,
           examples: dict | None = None) -> bytes:
    import tensorflow as tf
    K = tf.keras.layers
    body = b""
    n = 0
    for layer in model.layers:
        if isinstance(layer, (K.Dropout, K.InputLayer, K.Flatten)):
            continue
        if isinstance(layer, K.Conv1D):
            if layer.padding != "same" or layer.strides != (1,) or layer.dilation_rate != (1,):
                raise ValueError(f"{layer.name} : seulement padding same, stride 1")
            w, b = layer.get_weights()
            relu, soft = _act(layer)
            body += struct.pack("<BHHHB", CONV1D, w.shape[0], w.shape[1], w.shape[2], relu)
            body += w.astype("<f4").tobytes() + b.astype("<f4").tobytes()
            n += 1
        elif isinstance(layer, K.MaxPooling1D):
            if layer.pool_size != layer.strides or layer.padding != "valid":
                raise ValueError(f"{layer.name} : pool = stride, padding valid")
            body += struct.pack("<BH", MAXPOOL1D, layer.pool_size[0])
            n += 1
        elif isinstance(layer, K.GlobalAveragePooling1D):
            body += struct.pack("<B", GAP)
            n += 1
        elif isinstance(layer, K.Dense):
            w, b = layer.get_weights()
            relu, soft = _act(layer)
            body += struct.pack("<BHHB", DENSE, w.shape[0], w.shape[1], relu)
            body += w.astype("<f4").tobytes() + b.astype("<f4").tobytes()
            n += 1
            if soft:
                body += struct.pack("<B", SOFTMAX)
                n += 1
        else:
            raise ValueError(f"couche non geree par le firmware : {layer.__class__.__name__}")
    header = json.dumps({
        "labels": labels, "length": length, "channels": 6, "scale": list(map(float, scale)),
        "trained": time.strftime("%Y-%m-%d %H:%M"), "examples": examples or {},
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    data = b"WMDL" + struct.pack("<HH", 1, len(header)) + header + struct.pack("<H", n) + body
    Path(path).write_bytes(data)
    return data


# ---------------------------------------------------------------- moteur de reference
def load_bin(path: Path):
    d = Path(path).read_bytes()
    assert d[:4] == b"WMDL", "pas un model.bin"
    ver, hl = struct.unpack_from("<HH", d, 4)
    header = json.loads(d[8:8 + hl])
    off = 8 + hl
    (n,) = struct.unpack_from("<H", d, off)
    off += 2
    layers = []

    def floats(count):
        nonlocal off
        a = np.frombuffer(d, "<f4", count, off).copy()
        off += 4 * count
        return a

    for _ in range(n):
        t = d[off]
        off += 1
        if t == CONV1D:
            k, i, o, relu = struct.unpack_from("<HHHB", d, off)
            off += 7
            layers.append((t, floats(k * i * o).reshape(k, i, o), floats(o), relu))
        elif t == MAXPOOL1D:
            (p,) = struct.unpack_from("<H", d, off)
            off += 2
            layers.append((t, p))
        elif t == DENSE:
            i, o, relu = struct.unpack_from("<HHB", d, off)
            off += 5
            layers.append((t, floats(i * o).reshape(i, o), floats(o), relu))
        else:
            layers.append((t,))
    assert off == len(d), "octets en trop dans model.bin"
    return header, layers


def forward(layers, x: np.ndarray) -> np.ndarray:
    """Meme calcul que modelPredict() (firmware) ; x = (length, 6) deja pretraite."""
    h = x.astype(np.float32)
    for lay in layers:
        t = lay[0]
        if t == CONV1D:
            _, w, b, relu = lay
            k = w.shape[0]
            pad_l = (k - 1) // 2
            hp = np.pad(h, ((pad_l, k - 1 - pad_l), (0, 0)))
            out = np.stack([np.tensordot(hp[j:j + len(h)], w[j], axes=([1], [0])) for j in range(k)]).sum(0) + b
            h = np.maximum(out, 0) if relu else out
        elif t == MAXPOOL1D:
            p = lay[1]
            Lo = len(h) // p
            h = h[:Lo * p].reshape(Lo, p, -1).max(1)
        elif t == GAP:
            h = h.mean(0, keepdims=True)
        elif t == DENSE:
            _, w, b, relu = lay
            out = h.reshape(-1) @ w + b
            h = (np.maximum(out, 0) if relu else out)[None, :]
        elif t == SOFTMAX:
            e = np.exp(h - h.max())
            h = e / e.sum()
    return h.reshape(-1)
