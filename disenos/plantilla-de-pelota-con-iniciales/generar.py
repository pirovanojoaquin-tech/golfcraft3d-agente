"""Plantilla para marcar la pelota con tus iniciales y una línea (diseño propio, 2 colores).

Se imprime con la abertura hacia arriba, sin soportes, y se usa al revés, como un sombrero sobre la pelota.
Uso: python generar.py [INICIALES]"""
import sys
from pathlib import Path
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from solido import *

LETRAS = (sys.argv[1] if len(sys.argv) > 1 else "JM").upper()
ALTO_LETRA = 11.0 if len(LETRAS) < 3 else 8.4
FIBRON = 2.0                   # la punta de un fibrón fino pasa con esta medida en todos los trazos
R = 42.67 / 2 + 0.35           # pelota con juego
PISO = 1.4                     # espesor en el centro, donde trabaja la punta del fibrón
RE = 26.0
ALTO = PISO + R + 2.5
TRAZO, PUENTE = 2.8, 1.5       # ancho de la línea; puente que sostiene el hueco de A, B, D, O, P, Q y R

forma = Polygon()
x = 0.0
piezas = []
for c in LETRAS:
    g = texto(c, ALTO_LETRA - 0.6).buffer(0.3, join_style=2)
    if c in "ABDOPQR":
        g = g.difference(box(-PUENTE / 2, -50, PUENTE / 2, 50))
    piezas.append(affinity.translate(g, x - g.bounds[0], 0)); x += g.bounds[2] - g.bounds[0] + 1.8
forma = unary_union(piezas)
forma = affinity.translate(forma, -(forma.bounds[0] + forma.bounds[2]) / 2, 0)
medio = forma.bounds[2]
pasa = forma.buffer(-FIBRON / 2).buffer(FIBRON / 2)
print('letras: %.1f x %.1f mm; el fibrón llega al %.0f %%' % (2 * medio, ALTO_LETRA, 100 * pasa.area / forma.area))
forma = affinity.scale(forma, -1, 1, origin=(0, 0))         # se lee desde abajo: espejado
lineas = [caja(s * (medio + 2.6) if s > 0 else -40, -TRAZO / 2, -1, 40 if s > 0 else -(medio + 2.6), TRAZO / 2, PISO + R - 5) for s in (-1, 1)]
calado = [extruir(forma, 30, -1), extruir(forma.buffer(0.35, join_style=2), 1.6, -1), *lineas]

cuerpo = tornear([(0, 0), (RE - 2.2, 0), (RE, 2.2), (RE, ALTO - 1.2), (RE - 1.2, ALTO), (0, ALTO)], 180)
ang = np.linspace(-np.pi / 2, 0, 90)
bola = tornear([(0, PISO)] + [(R * np.cos(a), PISO + R + R * np.sin(a)) for a in ang[1:]] + [(R, ALTO - 1), (R + 1.4, ALTO + 0.4), (0, ALTO + 0.4)], 180)
agarre = [cilindro(2.0, 4, ALTO + 1, (RE + 1.05) * np.cos(np.radians(a)), (RE + 1.05) * np.sin(np.radians(a)), lados=24)
          for a in range(0, 360, 12) if min(a % 180, 180 - a % 180) > 14]
tapa = Point(0, 0).buffer(RE - 5, 64)
cuerpo = restar(cuerpo, bola, *agarre, *calado, extruir(tapa, 1.8, -1))
marca = affinity.translate(affinity.scale(texto('GOLFCRAFT3D', 2.6, ancho_max=26), -1, 1, origin=(0, 0)), 0, -13)
acento = restar(extruir(tapa, 0.8), *calado, extruir(marca, 3, -1))
guardar(cuerpo, AQUI / "cuerpo.stl"); guardar(acento, AQUI / "acento.stl")
# apoyada sobre la pelota, con las letras hacia arriba
v = lambda m: mover(girar(m, 180, (0, 1, 0)), 0, 0, PISO + R + 42.67 / 2)
guardar(v(cuerpo), AQUI / "vista-cuerpo.stl"); guardar(v(acento), AQUI / "vista-acento.stl")
muestra = trimesh.creation.icosphere(subdivisions=5, radius=42.67 / 2); guardar(mover(muestra, 0, 0, 42.67 / 2), AQUI / "pelota-muestra.stl")
