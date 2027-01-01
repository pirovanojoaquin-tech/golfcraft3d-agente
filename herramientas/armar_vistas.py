"""Arma los modelos "vista" de la Colección Golf (piezas en su lugar, para las fotos) desde los STL de la bóveda privada.

Los STL no van a este repo: quedan en disenos/<slug>/modelo-privado/ (ignorado por git). Solo movimientos rígidos en
milímetros: nunca se deforma ni se escala una pieza.

    python herramientas/armar_vistas.py [slug ...]
"""
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

RAIZ = Path(__file__).resolve().parent.parent
BOVEDA = RAIZ.parent / "golfcraft3d-cerebro" / "Modelos con permiso"


def stl(ruta):
    return trimesh.load(BOVEDA / ruta)


def mover(m, matriz=None, xyz=(0, 0, 0)):
    m = m.copy()
    t = np.eye(4)
    if matriz is not None:
        assert abs(np.linalg.det(matriz) - 1) < 1e-6, "giro que espeja la pieza"
        t[:3, :3] = matriz
    t[:3, 3] = xyz
    m.apply_transform(t)
    return m


def guardar(slug, nombre, *partes):
    destino = RAIZ / "disenos" / slug / "modelo-privado" / nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    m = trimesh.util.concatenate(partes)
    m.export(destino)
    print(f"{slug}/{nombre}: {' x '.join(f'{v:.1f}' for v in m.extents)} mm")


def rampa():
    # se imprime parada sobre su pared de atrás: se acuesta con el piso abajo y la entrada hacia adelante (-y)
    m = stl("03 - Rampa de putt con retorno.stl")
    guardar("rampa-de-putt-con-retorno", "vista.stl", mover(m, [[1, 0, 0], [0, 0, -1], [0, 1, 0]]))


def estuche():
    c = "04 - Estuche de cartas con cierre/"
    base, tapa, separador = stl(c + "01 - Base.stl"), stl(c + "02 - Tapa lisa.stl"), stl(c + "03 - Separador.stl")
    slug = "estuche-de-cartas-con-cierre"
    # cerrado: los ejes de las bisagras (z=36 en la base, z=13 en la tapa) coinciden -> la tapa apoya en la base
    cerrada = mover(tapa, [[1, 0, 0], [0, -1, 0], [0, 0, -1]], (0, 0, 49))
    # trabas: el eje va en las orejas de adelante de la tapa y cuelgan sobre la base
    trabas = [mover(stl(c + f), [[1, 0, 0], [0, 0, 1], [0, -1, 0]], (x, -44.6, 46.1 - 13.4))
              for f, x in (("04 - Cierre izquierdo.stl", -22.9), ("05 - Cierre derecho.stl", 22.9))]
    guardar(slug, "vista.stl", base, cerrada, *trabas)
    guardar(slug, "vista-abierta.stl", mover(base, xyz=(-61.6, -15.7, 0)),
            mover(separador, xyz=(-61.6, -15.7 - 1.0, 2)), mover(tapa, xyz=(61.6, 15.7, 0)))


def exhibidor():
    c = "09 - Exhibidor modular de pelotas/"
    piezas = ["01 - Estante inferior", "02 - Estante intermedio A", "03 - Estante intermedio B", "04 - Estante superior"]
    guardar("exhibidor-modular-de-pelotas", "vista.stl",
            *[mover(stl(f"{c}{p}.stl"), xyz=(0, 0, 53 * k)) for k, p in enumerate(piezas)])


def hoyo_flotante():
    c, slug = "02 - Hoyo flotante con bandera/", "hoyo-flotante-con-bandera-para-pileta"
    alto = 141.2                       # el flotador se imprime dado vuelta
    flotador = mover(stl(c + "01 - Cuerpo flotante.stl"), [[1, 0, 0], [0, -1, 0], [0, 0, -1]], (0, 0, alto))
    z_tapa = alto - 66                 # el borde de la tapa apoya arriba del flotador
    tapa = mover(stl(c + "04 - Tapa con anclaje.stl"), xyz=(0, 0, z_tapa))
    guardar(slug, "vista.stl", flotador, tapa)
    guardar(slug, "copa-vista.stl", mover(stl(c + "02 - Copa del hoyo.stl"), xyz=(0, 0, z_tapa + 22.2)))
    # mástil: impreso acostado en diagonal, con la rosca en (+x, -y); la ranura de la bandera mira a +z -> +x
    r = math.sqrt(0.5)
    mastil = stl(c + "03 - Mástil flexible.stl")
    base_m = np.array([[0, 0, 1], [r, r, 0], [-r, r, 0]])
    m = mover(mastil, base_m)
    eje = m.vertices[m.vertices[:, 2] < m.bounds[0][2] + 15]
    centro = (eje.min(axis=0) + eje.max(axis=0)) / 2
    z_mastil = z_tapa + 4
    guardar(slug, "mastil-vista.stl", mover(m, xyz=(-centro[0], -centro[1], z_mastil - m.bounds[0][2])))
    # bandera: el dobladillo entra en la ranura de arriba y queda vertical
    b = mover(stl(c + "05 - Bandera articulada.stl"), [[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    grueso = (b.bounds[0][1] + b.bounds[1][1]) / 2
    guardar(slug, "bandera-vista.stl", mover(b, xyz=(-b.bounds[0][0] - 4.8, -grueso,
                                                    z_mastil + m.extents[2] - 1 - b.bounds[1][2])))


def valija():
    """Medido el 1/1/2027 en los agujeros y los pernos. Los broches van ENTRE las dos trabas de cada lado: perno en la tapa y
    brazo en el cuerpo, a 18,2 mm. Esa medida dice cuánto sube la tapa. Antes la tapa se cruzaba con el cuerpo y los broches
    estaban 15 mm corridos hacia afuera."""
    slug = "valija-para-6-pelotas-de-golf"
    d = RAIZ / "disenos" / slug / "modelo-privado"
    cuerpo, tapa, broche = (trimesh.load(d / f) for f in ("cuerpo.stl", "tapa.stl", "broche-a.stl"))
    bisagra, perno = (-51.63, 35.05), (51.12, 45.05)          # ejes (y, z) con la valija cerrada

    def girar(m, grados, eje):        # gira alrededor de un eje paralelo a x
        return m.copy().apply_transform(trimesh.transformations.rotation_matrix(math.radians(grados), [1, 0, 0], [0, *eje]))
    cerrada = mover(tapa, [[-1, 0, 0], [0, 1, 0], [0, 0, -1]])             # se imprime dada vuelta
    c = (cerrada.bounds[0] + cerrada.bounds[1]) / 2
    cerrada = mover(cerrada, xyz=(-c[0], -c[1], 53.6 + 1.45 - cerrada.bounds[1][2]))
    parado = mover(broche, [[-1, 0, 0], [0, 0, -1], [0, -1, 0]])
    parado = mover(parado, xyz=-(parado.bounds[0] + parado.bounds[1]) / 2)
    broches = trimesh.util.concatenate([mover(parado, xyz=(x, perno[0], perno[1] - 13.5)) for x in (47.25, -47.25)])
    guardar(slug, "vista.stl", cuerpo, cerrada)
    guardar(slug, "tapa-cerrada.stl", cerrada)
    guardar(slug, "broches-vista.stl", broches)
    guardar(slug, "vista-abierta.stl", cuerpo, girar(cerrada, 105, bisagra))
    guardar(slug, "broches-abierta.stl", girar(girar(broches, 109, perno), 105, bisagra))


ARMADOS = {"valija-para-6-pelotas-de-golf": valija, "rampa-de-putt-con-retorno": rampa, "estuche-de-cartas-con-cierre": estuche,
           "exhibidor-modular-de-pelotas": exhibidor, "hoyo-flotante-con-bandera-para-pileta": hoyo_flotante}

if __name__ == "__main__":
    for s in sys.argv[1:] or ARMADOS:
        ARMADOS[s]()
