"""Cambia el dibujo que trae grabado el clip (CC BY, partypancake8) por el logo de GolfCraft3D (pedido del dueño, 30/12/2026).
Tapa el grabado del autor y graba `assets/logo.svg` a la misma profundidad (0,5 mm), derecho para quien mira la gorra de
frente. El resto del clip no cambia. Uso: python3 disenos/clip-de-gorra-para-tee/grabar_logo.py <original.stl> <salida.stl>"""
import math
import re
import sys
from pathlib import Path

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

RAIZ = Path(__file__).resolve().parents[2]
CARA, FONDO, DIAMETRO, CENTRO, MINIMO = 5.6, 5.1, 12.8, (9.9, 7.5), 0.55   # mm; MINIMO: lo más chico que marca la boquilla de 0,4


def logo(diametro):
    svg = (RAIZ / "assets/logo.svg").read_text()
    escala = diametro / 544
    figura = None
    for d in re.findall(r'<path d="([^"]+)"', svg):
        for sub in re.findall(r"M[^M]+", d):
            puntos, ultimo = [], None
            for letra, nums in re.findall(r"([MLCZz])([^MLCZz]*)", sub):
                v = np.array([float(n) for n in re.findall(r"-?\d+\.?\d*", nums)]).reshape(-1, 2)
                if letra in "ML":
                    puntos += list(v)
                elif letra == "C":
                    for a, b, c in v.reshape(-1, 3, 2):
                        o = puntos[-1]
                        puntos += [(1 - t) ** 3 * o + 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3 * c
                                   for t in np.linspace(0, 1, 5)[1:]]
            p = Polygon(puntos).buffer(0)
            figura = p if figura is None else figura.symmetric_difference(p)   # par-impar: los huecos quedan huecos
    hoyuelos = []
    for cx, cy, rx, ry, a in re.findall(r'cx="([\d.]+)" cy="([\d.]+)" rx="([\d.]+)" ry="([\d.]+)" transform="rotate\((-?[\d.]+)', svg):
        rx, ry = (max(float(r), MINIMO / 2 / escala) for r in (rx, ry))
        hoyuelos.append(affinity.translate(affinity.rotate(affinity.scale(Point(0, 0).buffer(1, 24), rx, ry), float(a), origin=(0, 0)),
                                           float(cx), float(cy)))
    f = unary_union([figura, *hoyuelos])
    x0, y0, x1, y1 = f.bounds
    f = affinity.translate(f, -(x0 + x1) / 2, -(y0 + y1) / 2)
    return affinity.scale(f, escala, -escala, origin=(0, 0)).simplify(0.01)   # en SVG la Y va para abajo


def prisma(f, z0, z1):
    partes = [trimesh.creation.extrude_polygon(p, z1 - z0) for p in getattr(f, "geoms", [f]) if p.area > 0.01]
    m = trimesh.boolean.union(partes) if len(partes) > 1 else partes[0]
    m.apply_translation([0, 0, z0])
    return m


def main(origen, salida):
    clip = trimesh.load(origen)
    planta, t = clip.section([0, 0, 1], [0, 0, (CARA + FONDO) / 2]).to_2D()
    mayor = max(planta.polygons_full, key=lambda p: Polygon(p.exterior).area)
    hueco = unary_union([Polygon(i) for i in mayor.interiors]).buffer(0.05)
    hueco = affinity.translate(hueco, t[0][3], t[1][3])
    liso = trimesh.boolean.union([clip, prisma(hueco, FONDO - 0.2, CARA)])
    f = affinity.rotate(logo(DIAMETRO), -90, origin=(0, 0))   # arriba del logo = hacia la cabeza
    f = affinity.translate(f, *CENTRO)
    final = trimesh.boolean.difference([liso, prisma(f, FONDO, CARA + 1)])
    print("medidas", final.extents.round(2), "original", clip.extents.round(2), "cerrado", final.is_watertight,
          "piezas", len(final.split()), "volumen", round(final.volume), "de", round(clip.volume), "logo", [round(b, 2) for b in f.bounds])
    final.export(salida)


if __name__ == "__main__":
    main(*sys.argv[1:3])
