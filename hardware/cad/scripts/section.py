"""Coupes transversales de l'assemblage (apercu PNG).

Usage : python section.py [X1 X2 ...]"""
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
import numpy as np
import trimesh
from manifold3d import Manifold, Mesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_wand import NAME, PREVIEW, VERSION, EXPORTS  # noqa: E402

PARTS = {"upper": "#7a3e16", "lower": "#a65d24", "pins": "#dddddd",
         "charger": "#222222", "battery": "#2440c0", "esp32": "#0a8a6a", "imu": "#7a1a8c", "led": "#e8d96a"}


def load(k):
    m = trimesh.load_mesh(PREVIEW / f"{NAME}-{k}-{VERSION}.stl", process=True)
    return Manifold(Mesh(vert_properties=np.asarray(m.vertices, np.float32),
                         tri_verts=np.asarray(m.faces, np.uint32))).rotate([0, -90, 0])


meshes = {k: load(k) for k in PARTS}
xs = [float(a) for a in sys.argv[1:] if not a.startswith("--")] or [0.5, 9.0, 22.0, 60.0, 101.6, 116.0, 131.1, 143.0, 159.0, 180.0, 203.0, 224.0, 237.0, 244.0]
cols = 5
rows = -(-len(xs) // cols)
fig, axes = plt.subplots(rows, cols, figsize=(3.4 * cols, 3.6 * rows), squeeze=False)
for ax, x in zip(axes.flat, xs):
    for k, c in PARTS.items():
        polys = [np.asarray(q) for q in meshes[k].slice(x).to_polygons()]
        if not polys:
            continue
        verts, codes = [], []
        for q in polys:
            pts = np.column_stack([q[:, 1], -q[:, 0]])
            verts += list(pts) + [pts[0]]
            codes += [MPath.MOVETO] + [MPath.LINETO] * (len(pts) - 1) + [MPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MPath(np.array(verts), codes), facecolor=c, lw=0))
    lim = 18 if x < 150 else 10 if x < 200 else 6
    ax.set_title(f"X = {x:g} mm")
    ax.set_aspect("equal"); ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.grid(alpha=0.2)
for ax in list(axes.flat)[len(xs):]:
    ax.axis("off")
fig.tight_layout()
out = EXPORTS / f"{NAME}-cross-sections-{VERSION}.png"
fig.savefig(out, dpi=100)
print(out)
