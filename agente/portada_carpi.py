"""Portadas de referencia con Carpi de la Colección Golf (`productos/<slug>/fotos/portada-carpi.jpg`).

Uso:
    python -m agente.portada_carpi            # todas las de la Colección Golf, en orden de estreno
    python -m agente.portada_carpi <slug>...  # solo esas (el tema se calcula igual con toda la cadena)

Cada producto sale un día (estreno_desde + orden_estreno - 1). El tema visual (plantilla de portada, fondo,
tipografía, paleta) lo elige `disenio.elegir_tema` encadenado con los posts agendados antes y con las portadas
de los días previos, así dos días seguidos nunca repiten plantilla ni paleta (AGENTE.md > Regla de oro, 6).
`info.yaml > portada_carpi`: {titulo, subtitulo, etiqueta, temporada?, carpi?}. `temporada: verano` usa la paleta
de verano aunque la fecha caiga en fiestas (Navidad y fin de año en Argentina son en pleno verano: los productos de
pileta, terraza y escritorio de verano van con sol, cielo y agua; los de Navidad y fin de año, con la de fiestas).
"""
import datetime as dt
import random
import sys

import yaml

from . import calendario, disenio, planificar
from .calendario import RAIZ

PRODUCTOS = RAIZ / "productos"


def coleccion():
    lista = []
    for info_yaml in PRODUCTOS.glob("*/info.yaml"):
        info = yaml.safe_load(info_yaml.read_text(encoding="utf-8"))
        if str(info.get("coleccion", "")).startswith("golf-con-permiso") and info.get("portada_carpi"):
            fecha = dt.date.fromisoformat(str(info["estreno_desde"])) + dt.timedelta(days=info["orden_estreno"] - 1)
            lista.append((fecha.isoformat(), info_yaml.parent.name, info))
    return sorted(lista)


def con_temporada(tema, fecha, nombre, anterior):
    """Cambia la paleta del tema a otra temporada (por nombre), sin repetir los colores del día anterior."""
    temp = next(t for t in disenio.CONFIG["temporadas"] if t["nombre"] == nombre)
    combos = disenio._combos(temp)
    rnd = random.Random(f"{fecha}{nombre}portada")
    previo = None
    if anterior:
        t_prev = next((t for t in disenio.CONFIG["temporadas"] if t["nombre"] == anterior.get("temporada")), None)
        c_prev = disenio._combos(t_prev)
        previo = c_prev[min(anterior.get("combo", 0), len(c_prev) - 1)]["nombre"]
    oscuros = [i for i, c in enumerate(combos) if not disenio._claro(c["fondo"]) and c["nombre"] != previo]
    claros = [i for i, c in enumerate(combos) if disenio._claro(c["fondo"])]
    tema = dict(tema, temporada=nombre, combo=rnd.choice(oscuros), claro=rnd.choice(claros) if claros else 0)
    tema["nombre"] = f"{tema['portada']}·{combos[tema['combo']]['nombre']}·{tema['fondo']}·{tema['titulo']}"
    return tema


def main():
    pedidos = set(sys.argv[1:])
    lista = coleccion()
    if not lista:
        sys.exit("No hay productos de la Colección Golf con `portada_carpi` en su info.yaml")
    items = calendario.cargar()
    apr = planificar.aprendido()
    pesos = (apr.get("pesos") or {}).get("post") or {}
    anteriores = planificar.temas_previos(items, lista[0][0])
    for fecha, slug, info in lista:
        pc = info["portada_carpi"]
        ab = planificar.prueba_del_dia(apr, fecha, "post")
        forzar = {planificar.DIM_TEMA[ab["dimension"]]: ab["valor"]} if ab and ab["dimension"] in planificar.DIM_TEMA \
            else None
        tema = disenio.elegir_tema(fecha, anteriores, pesos, forzar)
        if pc.get("temporada") and pc["temporada"] != tema.get("temporada"):
            tema = con_temporada(tema, fecha, pc["temporada"], anteriores[-1] if anteriores else None)
        disenio.aplicar(tema)
        anteriores.append(tema)
        if pedidos and slug not in pedidos:
            continue
        s = {"tipo": "portada", "foto": "uso-1.jpg", "titulo": pc["titulo"], "subtitulo": pc.get("subtitulo"),
             "etiqueta": pc.get("etiqueta"), "carpi": pc.get("carpi", "presenta")}
        destino = PRODUCTOS / slug / "fotos" / "portada-carpi.jpg"
        disenio.guardar(planificar.render_slide(s, slug), destino)
        print(f"{fecha} {slug}: {tema['nombre']} ({tema['temporada']}) -> {destino.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
