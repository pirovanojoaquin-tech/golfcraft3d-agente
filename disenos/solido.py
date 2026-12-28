"""Ayudas para modelar diseños propios en Python (mucho más rápido que OpenSCAD con esferas y textos).

    from solido import *      # desde disenos/<carpeta>/generar.py, con sys.path a disenos/
Medidas en mm. `texto()` devuelve un polígono de shapely centrado; `extruir()` lo hace pieza."""
from pathlib import Path

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

FUENTES = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def texto(t, alto, fuente="ArchivoBlack-Regular.ttf", ancho_max=None, espacio=0.0):
    """Texto como polígono, centrado en el origen. `alto` = altura de una mayúscula."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    fp = FontProperties(fname=str(FUENTES / fuente))
    def forma(s, x=0):
        p = Polygon()
        for q in TextPath((x, 0), s, size=100, prop=fp).to_polygons():
            if len(q) > 3:
                p = p.symmetric_difference(Polygon(q).buffer(0))
        return p
    cap = forma("H").bounds[3]
    partes, x = [], 0.0
    for c in t:
        if c == " ":
            x += 34
            continue
        g = forma(c)
        partes.append(affinity.translate(g, x - g.bounds[0], 0))
        x += g.bounds[2] - g.bounds[0] + 7 + espacio
    p = unary_union(partes)
    k = alto / cap
    if ancho_max:
        k = min(k, ancho_max / (p.bounds[2] - p.bounds[0]))
    p = affinity.scale(p, k, k, origin=(0, 0))
    return affinity.translate(p, -(p.bounds[0] + p.bounds[2]) / 2, -cap * k / 2)


def extruir(p, alto, z=0.0):
    gs = [g for g in (p.geoms if hasattr(p, "geoms") else [p]) if g.area > 0.01]
    m = [trimesh.creation.extrude_polygon(g, alto) for g in gs]
    r = unir(*m) if len(m) > 1 else m[0]
    r.apply_translation([0, 0, z])
    return r


def tornear(perfil, lados=180):
    """Pieza de revolución: perfil [(radio, z), ...] cerrado contra el eje."""
    m = trimesh.creation.revolve(np.array(perfil, float), sections=lados)
    m.merge_vertices()
    if m.volume < 0:
        m.invert()
    return m


def cilindro(r, z0, z1, x=0, y=0, r2=None, lados=64):
    r2 = r if r2 is None else r2
    m = tornear([(0, z0), (r, z0), (r2, z1), (0, z1)], lados)
    m.apply_translation([x, y, 0])
    return m


def caja(x0, y0, z0, x1, y1, z1):
    m = trimesh.creation.box((x1 - x0, y1 - y0, z1 - z0))
    m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return m


def redondeado(x0, y0, x1, y1, r):
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, 24)


def losa(p, alto, bisel=0.8, z=0.0, abajo=0.0):
    """Extrusión con el borde de arriba (y el de abajo) biselado."""
    pisos = [(0, -abajo), (abajo, 0), (alto - bisel, 0), (alto, -bisel)] if abajo else [(0, 0), (alto - bisel, 0), (alto, -bisel)]
    n = 8
    capas = []
    for (za, da), (zb, db) in zip(pisos, pisos[1:]):
        if da == db:
            capas.append(extruir(p.buffer(da), zb - za + 1e-3, za))
        else:
            for i in range(n):
                t0, t1 = i / n, (i + 1) / n
                capas.append(extruir(p.buffer(da + (db - da) * (t0 + t1) / 2), (zb - za) / n + 1e-3, za + (zb - za) * t0))
    m = unir(*capas)
    m.apply_translation([0, 0, z])
    return m


def unir(*m):
    return trimesh.boolean.union(list(m), engine="manifold")


def restar(a, *b):
    return trimesh.boolean.difference([a, *b], engine="manifold")


def cortar(*m):
    return trimesh.boolean.intersection(list(m), engine="manifold")


def mover(m, x=0, y=0, z=0):
    m = m.copy()
    m.apply_translation([x, y, z])
    return m


def girar(m, grados, eje=(0, 0, 1), punto=(0, 0, 0)):
    m = m.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(grados), eje, punto))
    return m


def guardar(m, ruta, minimo=1e-3):
    if isinstance(m, (list, tuple)):
        m = trimesh.util.concatenate(m)
    m.export(ruta)
    r = trimesh.load(ruta)
    print(f"{Path(ruta).name}: {'cerrado' if r.is_watertight else 'ABIERTO'} {r.extents.round(1).tolist()} {r.volume / 1000:.1f} cm3")
    return m
