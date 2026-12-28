"""Carteles de torneo: Long Drive y Best Approach (diseño propio, 2 colores).

Cada cartel lleva una ficha A7 acostada (105 x 74 mm) donde los jugadores anotan su nombre, un porta lápiz y una estaca que
encastra desde abajo. Se imprime acostado, sin soportes. Uso: python generar.py ["NOMBRE DEL CLUB"]"""
import sys
from pathlib import Path
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from solido import *

CLUB = (sys.argv[1] if len(sys.argv) > 1 else "TU CLUB").upper()
ANCHO, PIE, CABEZA, ESP = 126.0, 25.0, 44.0, 2.6
FICHA = (105.8, 74.4)
ALTO = PIE + FICHA[1] + CABEZA
ESP_PIE = 9.0
ENC, PROF, JUEGO = (14.4, 5.2), 21.0, 0.2     # hueco de la estaca y juego por lado
X = ANCHO / 2


def riel(largo, y0, lado):
    """Guía de la ficha: pared con un labio inclinado que la sostiene. Se imprime sin soportes."""
    f = FICHA[0] / 2
    p = Polygon([(f, -0.1), (f + 3.4, -0.1), (f + 3.4, 2.8), (f + 2.8, 3.4), (f - 1.9, 3.4), (f - 1.9, 2.9), (f, 1.0)])
    m = trimesh.creation.extrude_polygon(p, largo)            # (x, alto, largo)
    m.apply_transform(np.array([[1, 0, 0, 0], [0, 0, -1, y0 + largo], [0, 1, 0, ESP], [0, 0, 0, 1.0]]))
    if lado < 0:
        m.apply_transform(np.diag([-1, 1, 1, 1.0]))
    if m.volume < 0:
        m.invert()
    return m


def dibujo(cual):
    if cual == "drive":                                         # la pelota que sale volando
        g = Point(0, 0).buffer(8.6, 48)
        for a, r in ((90, 4.3), (210, 4.3), (330, 4.3), (30, 4.6), (150, 4.6), (270, 4.6), (0, 0)):
            g = g.difference(Point(r * np.cos(np.radians(a)), r * np.sin(np.radians(a))).buffer(1.15, 16))
        for y, l in ((4.6, 7), (0, 10), (-4.6, 7)):
            g = g.union(box(-11.6 - l, y - 0.35, -11.6, y + 0.35).buffer(0.75, 8))
        return affinity.translate(affinity.rotate(g, 22, origin=(0, 0)), 5.5, 1.5)
    hoyo = affinity.scale(Point(0, 0).buffer(11, 64).difference(Point(0, 0).buffer(8.2, 64)), 1, 0.36, origin=(0, 0))
    asta = box(-0.75, 0, 0.75, 21).buffer(0.35)
    pano = Polygon([(0.5, 21), (13.5, 16.4), (0.5, 11.8)]).buffer(0.4)
    return affinity.translate(unary_union([hoyo, asta, pano]), 0, -9)


def cartel(cual, l1, l2):
    forma = redondeado(-X, 0, X, ALTO, 9)
    placa = losa(forma, ESP, 0.6)
    pie = cortar(losa(redondeado(-X, 0, X, PIE - 1.5, 3), ESP_PIE, 1.0), extruir(forma, 20))
    rieles = [riel(FICHA[1] - 3, PIE - 1.5, s) for s in (-1, 1)]
    # porta lápiz: dos aros abiertos sobre la cabeza, a la derecha
    base = unir(placa, pie, *rieles)
    hueco = caja(-ENC[0] / 2, -1, 1.8, ENC[0] / 2, PROF, 1.8 + ENC[1])
    boca = trimesh.creation.extrude_polygon(Polygon([(-ENC[0] / 2 - 1, -0.1), (ENC[0] / 2 + 1, -0.1), (ENC[0] / 2, 1.4), (-ENC[0] / 2, 1.4)]), ENC[1])
    lapiz = cilindro(4.1, -1, 30, X - 9.5, PIE - 1.5 - 9)      # agujero para el lápiz con hilo
    cuerpo = restar(base, hueco, mover(boca, 0, 0, 1.8), lapiz, cilindro(4.1, ESP_PIE - 0.8, ESP_PIE + 0.1, X - 9.5, PIE - 10.5, r2=5),
                    extruir(affinity.translate(affinity.scale(texto('GOLFCRAFT3D', 8, ancho_max=80), -1, 1, origin=(0, 0)), 0, ALTO - 30), 1.4, -1))
    t = unary_union([affinity.translate(texto(l1, 11.5, ancho_max=72), 17.5, ALTO - 14.5),
                     affinity.translate(texto(l2, 11.5, ancho_max=72), 17.5, ALTO - 31)])
    ic = affinity.translate(affinity.scale(dibujo(cual), 1.12, 1.12, origin=(0, 0)), -X + 24, ALTO - 23)
    marco = redondeado(-X + 2.6, PIE + FICHA[1] + 2.4, X - 2.6, ALTO - 2.6, 6.6)
    marco = marco.difference(marco.buffer(-1.1))
    club = affinity.translate(texto(CLUB, 7.6, ancho_max=88), 0, (PIE - 1.5) / 2)
    acento = [extruir(unary_union([t, ic, marco]), 0.8, ESP), extruir(club, 0.8, ESP_PIE)]
    return cuerpo, trimesh.util.concatenate(acento)


def estaca(largo=225):
    a, g = ENC[0] - 2 * JUEGO, ENC[1] - 2 * JUEGO
    hombro = largo - PROF + 0.6
    p = unary_union([box(-a / 2, hombro - 1, a / 2, largo).buffer(-0.8).buffer(0.8, 8),
                     Polygon([(-1.2, 0), (1.2, 0), (a / 2 + 2, 52), (a / 2 + 2, hombro), (-a / 2 - 2, hombro), (-a / 2 - 2, 52)])])
    for y in range(66, int(hombro) - 26, 27):
        p = p.difference(box(-0.1, y, 0.1, y + 13).buffer(3.6, 12))
    return losa(p, g, 0.6)


def main():
    ld = cartel("drive", "LONG", "DRIVE"); ba = cartel("approach", "BEST", "APPROACH")
    dx = ANCHO + 10
    e = estaca()
    acostada = girar(e, 90)
    c = [mover(ld[0], -dx / 2), mover(ba[0], dx / 2), mover(acostada, 112.5, -16), mover(acostada, 112.5, -40)]
    guardar(c, AQUI / "cuerpo.stl"); guardar([mover(ld[1], -dx / 2), mover(ba[1], dx / 2)], AQUI / "acento.stl")
    for n, q in (("cartel-long-drive", ld), ("cartel-best-approach", ba)):
        guardar(q[0], AQUI / f"{n}.stl"); guardar(q[1], AQUI / f"{n}-letras.stl")
    guardar(e, AQUI / "estaca.stl")
    # armados y parados, clavados 6 cm
    est = mover(e, 0, -(225 - PROF + 0.6) + 0.0, 1.8 + JUEGO)
    par = lambda m: mover(girar(m, 90, (1, 0, 0)), 0, 0, 225 - PROF - 60)
    pap = extruir(box(-52.5, PIE - 1.2, 52.5, PIE + 72.8), 0.25, ESP + 0.05)
    choque = cortar(est, ld[0]); print("choque estaca-cartel mm3", round(choque.volume, 2) if len(choque.faces) else 0)
    choque = cortar(pap, ld[0]); print("choque ficha-cartel mm3", round(choque.volume, 2) if len(choque.faces) else 0)
    guardar([mover(par(q), s * 82) for s, d in ((-1, ld), (1, ba)) for q in (d[0], est)], AQUI / "vista-cuerpo.stl")
    guardar([mover(par(d[1]), s * 82) for s, d in ((-1, ld), (1, ba))], AQUI / "vista-acento.stl")
    guardar([mover(par(pap), s * 82) for s in (-1, 1)], AQUI / "vista-ficha.stl")


if __name__ == "__main__":
    main()
