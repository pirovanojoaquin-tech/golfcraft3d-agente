"""Junta las unidades de un pack en un solo STL para la foto `uso-pack` (29/12/2026). Solo para la foto: se imprime de a uno.

    python herramientas/packs/armar.py     # escribe descargas/packs/<slug>.stl (descargas/ no va al repo)
"""
from pathlib import Path

import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix as rot

RAIZ = Path(__file__).resolve().parents[2]
D = RAIZ / "descargas"
S = D / "packs"


def cargar(ruta, giro_x=0):
    m = trimesh.load(D / ruta, force="mesh")
    m.apply_transform(rot(np.radians(giro_x), [1, 0, 0]))
    b = m.bounds
    m.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    return m


def juntar(m, lugares):
    """lugares: [(x, y, giro en grados)]"""
    r = []
    for x, y, g in lugares:
        c = m.copy()
        c.apply_transform(rot(np.radians(g), [0, 0, 1]))
        c.apply_translation([x, y, 0])
        r.append(c)
    return r


def guardar(slug, partes):
    m = trimesh.util.concatenate(partes)
    m.export(S / f"{slug}.stl")
    print(slug, len(partes), "unidades,", np.round(m.extents, 1), "mm")


if __name__ == "__main__":
    S.mkdir(parents=True, exist_ok=True)
    guardar("marcador-de-bola", juntar(cargar("210934/BallMark.STL", -90), [
        (0, 0, 0), (25, 5, 38), (-24, 7, -25), (13, -21, 70), (-12, -20, 15)]))
    guardar("clip-de-gorra-para-tee", juntar(cargar("../disenos/clip-de-gorra-para-tee/modelo-privado/clip-logo.stl"), [
        (0, 0, 0), (37, 15, 28), (-36, 11, -24), (22, -31, -12), (-20, -33, 16)]))
    # arreglapiques: los marcadores van en otro archivo porque se ven de otro color, ya calzados en el mango
    cuerpo, marcador = trimesh.load(D / "497253/Divot_Tool_Mk2(3).stl", force="mesh").split(only_watertight=False)
    for m in (cuerpo, marcador):
        b = m.bounds
        m.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    marcador.apply_translation([0, -18.6, 4.0])
    lugares = [(0, 0, 0), (42, -4, -24), (-42, -4, 24)]
    guardar("arreglapiques-con-marcador", juntar(cuerpo, lugares))
    guardar("arreglapiques-con-marcador-marcadores", juntar(marcador, lugares))
    tees = cargar("187377/Pack_of_8_different_golf_tees_1.stl", 90)
    guardar("pack-de-8-tees-de-golf", juntar(tees, [(0, 40, 0), (4, -40, 0)]))
