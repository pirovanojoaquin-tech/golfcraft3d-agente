"""Pelotas de putt con caras planas, juego de 3 niveles (diseño propio, 2 colores).

Una pelota cortada a los costados: si le pegás derecho rueda, si le pegás torcido se cae de costado. Se imprime apoyada en
una cara plana y rellena al 100 %, así las capas quedan en el sentido del rodado. Uso: python generar.py"""
import sys
from pathlib import Path
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from solido import *

R = 21.335                    # pelota reglamentaria: 42,67 mm
ANCHOS = (29, 24, 19)         # nivel 1 (fácil), 2 y 3 (difícil)
HONDO, BORDE = 1.0, 3.4       # tapa de color: profundidad y aro que queda alrededor


def pelota(w):
    zs = np.linspace(0, w, 61)
    r = np.sqrt(R * R - (zs - w / 2) ** 2)
    p = tornear([(0, 0), (r[0] - 0.6, 0), (r[1] - 0.05, zs[1])] + list(zip(r[2:-2], zs[2:-2])) + [(r[-2] - 0.05, zs[-2]), (r[-1] - 0.6, w), (0, w)], 240)
    return p, r[0]


cuerpos, tapas, vista_c, vista_t = [], [], [], []
for i, w in enumerate(ANCHOS):
    p, r = pelota(w)
    num = texto(str(i + 1), 15)
    disco = Point(0, 0).buffer(r - BORDE, 64).difference(num)
    tapa = extruir(disco, HONDO, w - HONDO)
    marca = affinity.scale(texto('GOLFCRAFT3D', 3.2, ancho_max=2 * r - 6), -1, 1, origin=(0, 0))      # atrás, contra la cama
    p = restar(p, extruir(disco, HONDO + 1, w - HONDO), extruir(marca, 1.5, -1))
    x = (i - 1) * 52
    cuerpos.append(mover(p, x)); tapas.append(mover(tapa, x))
    # parada como rueda, con la cara de color al frente (-y)
    for q, v in ((p, vista_c), (tapa, vista_t)):
        v.append(mover(girar(mover(q, 0, 0, -w / 2), 90, (1, 0, 0)), x, 0, R))
guardar(cuerpos, AQUI / "cuerpo.stl"); guardar(tapas, AQUI / "acento.stl")
guardar(vista_c, AQUI / "vista-cuerpo.stl"); guardar(vista_t, AQUI / "vista-acento.stl")
