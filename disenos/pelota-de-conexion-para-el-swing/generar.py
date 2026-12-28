"""Pelota de conexión para el swing (diseño propio): va entre los antebrazos y ayuda a moverlos juntos.

Dos mitades que se imprimen con la cara plana en la cama, sin soportes, y se unen con una traba hexagonal y pegamento.
Los canales están inclinados como los antebrazos, que se acercan hacia las manos. La mitad derecha lleva la marca
y la izquierda puede llevar el nombre del cliente. Uso: python generar.py [paso_mm] [NOMBRE]"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from skimage import measure

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from solido import affinity, extruir, texto

R = 73.0                 # radio de la pelota
CINTURA = 92.0           # distancia entre los fondos de los dos canales
ANTEBRAZO = 48.0         # radio del canal
GRADOS = 11.0            # inclinación de cada canal (los antebrazos se cierran hacia las manos)
SUAVE = 9.0              # redondeo del borde de los canales
HOYUELO, HONDO, N = 7.0, 1.7, 215
TRABA, JUEGO, FONDO = 26.0, 0.2, 12.0   # hexágono entre caras, juego por lado, profundidad en cada mitad
CORDON = (57.0, 26.0, 3.2)              # y, z, radio del agujero del cordón
LETRA, ALTURA, LARGO = 7.0, 13.0, 66.0  # texto grabado al frente: alto, distancia a la unión y largo máximo


def smax(a, b, k):
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def mitad(paso):
    """Mitad derecha (x >= 0) como distancia con signo; la izquierda es su espejo."""
    x = np.arange(-1.63 * paso, R + 3 * paso, paso, dtype=np.float32)
    y = np.arange(-R - 2.71 * paso, R + 3 * paso, paso, dtype=np.float32)
    X, Y, Z = np.meshgrid(x, y, y, indexing="ij")
    rad = np.sqrt(X * X + Y * Y + Z * Z)
    f = rad - R
    # canal del antebrazo: cilindro con el eje inclinado en el plano de los brazos
    a = np.radians(GRADOS)
    d = (X - (CINTURA / 2 + ANTEBRAZO)) * np.cos(a) - Z * np.sin(a)
    canal = ANTEBRAZO - np.sqrt(d * d + Y * Y)
    # hoyuelos (espiral de Fibonacci), solo lejos del canal y de la unión
    i = np.arange(N) + 0.5
    zc = 1 - 2 * i / N
    t = np.pi * (1 + 5 ** 0.5) * i
    P = np.stack([zc, np.sqrt(1 - zc ** 2) * np.cos(t), np.sqrt(1 - zc ** 2) * np.sin(t)], 1)
    rh = (HOYUELO ** 2 + HONDO ** 2) / (2 * HONDO)
    for p in P:
        c = p * (R + rh - HONDO)
        q = p * R
        dq = (q[0] - (CINTURA / 2 + ANTEBRAZO)) * np.cos(a) - q[2] * np.sin(a)
        if ANTEBRAZO - np.hypot(dq, q[1]) > -HOYUELO - 7 or q[0] < HOYUELO + 2.5 \
                or (q[1] < 0 and q[0] < ALTURA + LETRA / 2 + HOYUELO + 1.5 and abs(q[2]) < LARGO / 2 + HOYUELO + 1):
            continue
        ix = [slice(max(0, int((q[k] - o) / paso) - int(10 / paso)), int((q[k] - o) / paso) + int(10 / paso) + 1)
              for k, o in enumerate((x[0], y[0], y[0]))]
        s = tuple(ix)
        f[s] = np.maximum(f[s], rh - np.sqrt((X[s] - c[0]) ** 2 + (Y[s] - c[1]) ** 2 + (Z[s] - c[2]) ** 2))
    f = smax(f, canal, SUAVE)
    # borde apenas redondeado en la unión y corte plano
    f = np.maximum(f, -(X - 0.0))
    f = np.maximum(f, (rad - (R - 1.2)) - X)
    v, c, _, _ = measure.marching_cubes(f, 0, spacing=(paso,) * 3)
    m = trimesh.Trimesh(v + [x[0], y[0], y[0]], c[:, ::-1])
    if m.volume < 0:
        m.invert()
    return m


def hexagono(entre_caras, alto):
    h = trimesh.creation.cylinder(radius=entre_caras / np.sqrt(3), height=alto, sections=6)
    return h


def grabar(m, t, espejo=False):
    """Graba el texto al frente (-y), a lo ancho de la pelota armada, siguiendo la curva. m en posición de impresión."""
    p = affinity.translate(texto(t, LETRA, ancho_max=LARGO), 0, ALTURA)
    if espejo:
        p = affinity.scale(p, -1, 1, origin=(0, 0))
    q = extruir(p, R + 5)
    q.apply_transform(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    q.invert() if q.volume < 0 else None
    nucleo = trimesh.creation.icosphere(subdivisions=6, radius=R - 0.8)
    q = trimesh.boolean.difference([q, nucleo], engine="manifold")
    return trimesh.boolean.difference([m, q], engine="manifold")


def cordon_de_muestra():
    """Cordón elástico (se compra): solo para las fotos. Pasa por el agujero y descansa en la mesa por detrás."""
    from scipy.interpolate import splev, splprep
    y, z, _ = CORDON
    medio = [(0, y, z), (20, y, z), (40, y, z), (58, y + 5, z - 8), (78, y + 24, -30), (90, y + 55, -64), (84, y + 90, 2.6 - R), (45, y + 118, 2.6 - R)]
    p = np.array(medio + [(0, y + 125, 2.6 - R)] + [(-a, b, c) for a, b, c in medio[:0:-1]] + [medio[0]], float)
    t, _ = splprep(p.T, s=0, per=True)
    q = np.array(splev(np.linspace(0, 1, 220), t)).T
    q[:, 2] = np.maximum(q[:, 2], 2.6 - R); q[-1] = q[0]
    from shapely.geometry import Point
    return trimesh.creation.sweep_polygon(Point(0, 0).buffer(2.5, 6), q)


def main():
    paso = float(sys.argv[1]) if len(sys.argv) > 1 else 0.9
    m = mitad(paso)
    # a la posición de impresión: la cara plana en z = 0
    giro = np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.0]])
    m.apply_transform(giro)
    m.merge_vertices()
    m = max(m.split(only_watertight=False), key=lambda q: len(q.faces))
    simple = m.simplify_quadric_decimation(face_count=min(36000, len(m.faces) - 1))
    m = simple if simple.is_volume else m
    hueco = hexagono(TRABA + 2 * JUEGO, 2 * FONDO)
    y, z, r = CORDON
    cordon = trimesh.creation.cylinder(radius=r, height=3 * R, sections=40)
    cordon.apply_translation([-z, y, 0])
    bisel = trimesh.creation.cone(radius=r + 1.6, height=r + 1.6, sections=40)
    bisel.apply_translation([-z, y, 0])
    der = trimesh.boolean.difference([m, hueco, cordon], engine="manifold")
    izq = der.copy()
    izq.apply_transform(np.diag([-1, 1, 1, 1.0]))
    izq.invert() if izq.volume < 0 else None
    # el espejo tiene que conservar la inclinación del canal: se refleja en el plano de unión
    traba = hexagono(TRABA, 2 * FONDO - 0.8)
    traba.apply_translation([0, 0, FONDO - 0.4])
    nombre = sys.argv[2].upper() if len(sys.argv) > 2 else ''
    der = grabar(der, 'GOLFCRAFT3D')
    izq = grabar(izq, nombre) if nombre else izq
    izq.export(AQUI / "mitad-izquierda.stl")
    der.export(AQUI / "mitad-derecha.stl")
    traba.export(AQUI / "traba.stl")
    # armada: eje de los brazos = x, manos hacia abajo
    vuelta = np.linalg.inv(giro)
    d = der.copy(); d.apply_transform(vuelta)
    i = izq.copy(); i.apply_transform(np.array([[0, 0, -1, 0], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.0]]))
    i.invert() if i.volume < 0 else None
    d.export(AQUI / "vista-derecha.stl"); i.export(AQUI / "vista-izquierda.stl")
    cordon_de_muestra().export(AQUI / "vista-cordon.stl")
    for n, q in (("der", der), ("izq", izq), ("traba", traba)):
        print(n, q.is_watertight, q.extents.round(1), round(q.volume / 1000), "cm3")


if __name__ == "__main__":
    main()
