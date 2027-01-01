"""STL meshes, per part and assembled."""
from __future__ import annotations

import os
import struct

import numpy as np

from .assembly import Glider


# ---------------------------------------------------------------------- #
# STL
# ---------------------------------------------------------------------- #
def write_stl(path: str, points: np.ndarray, faces: np.ndarray, scale: float = 1000.0):
    """Binary STL. `faces` may be triangles or quads (quads are split). Units: mm."""
    pts = np.asarray(points, dtype=float) * scale
    faces = np.asarray(faces)
    if faces.shape[1] == 4:
        faces = np.vstack([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    tri = pts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nn = np.linalg.norm(n, axis=1)
    keep = nn > 1e-12
    tri, n = tri[keep], n[keep] / nn[keep, None]
    with open(path, "wb") as f:
        f.write(b"glider_designer STL (mm)".ljust(80, b" "))
        f.write(struct.pack("<I", len(tri)))
        for normal, t in zip(n, tri):
            f.write(struct.pack("<12fH", *normal, *t[0], *t[1], *t[2], 0))


def export_stls(gl: Glider, folder: str):
    ap = gl.airplane(tail_incidence_deg=gl.tail_incidence_deg)
    for w in ap.wings:
        p, f = w.mesh_body(method="tri")
        write_stl(os.path.join(folder, f"part_{w.name}.stl"), p, f)
    p, f = ap.fuselages[0].mesh_body(method="tri")
    write_stl(os.path.join(folder, "part_fuselage.stl"), p, f)
    p, f = ap.mesh_body(method="tri")
    write_stl(os.path.join(folder, "assembly.stl"), p, f)
