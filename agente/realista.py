"""Pasa las `tomas` viejas (escenas mesa y alfombra, con pisos de foto plana) a la escena "real" (pedido del dueño,
22/12/2026: fotos realistas en todo el catálogo). Conserva ángulo, color, pose y utilería ya aprobados.

Uso: python -m agente.realista <slug>... [--ambientes living,biblioteca,loft,nordico]

Reescribe solo el bloque `tomas:` de info.yaml. Después hay que renderizar con `python -m agente.en_uso <slug> --tomas`
(primero con --prueba) y mirar cada foto. Los ambientes rotan según el producto para que el catálogo no salga igual."""
import argparse
import copy
import math
import re
import zlib
from pathlib import Path

import yaml

from . import ambientes

RAIZ = Path(__file__).resolve().parent.parent
ROTACION = ["living", "nordico", "biblioteca", "club", "loft", "cafe", "cocina"]
NAVIDAD = ["navidad", "navidad2"]
COPIAR = ("levantar_mm", "rotar_producto", "pieza_producto", "giro_producto", "encuadre_mm", "encuadrar", "rama", "agujero")


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def _props(p):
    return [q for q in p.get("props") or [] if q["tipo"] != "planta"]   # la planta vieja parece plástico


def mesa(p, ambiente):
    n = copy.deepcopy(ambientes.MESAS[ambiente])
    if p.get("fondo_mm", 900) < 300:   # colgado en la pared: la pared queda donde estaba
        n["muro"] = {"y": p["fondo_mm"], "color": p.get("pared", "#EFE6D8")}
    n["props"] = _props(p)
    return n


def alfombra(p, info, ambiente):
    aire = not p.get("piso") and (p.get("horizonte") or "green" in p.get("textura", "") or "hoyo" in p.get("textura", ""))
    if aire:
        n = copy.deepcopy(ambientes.CANCHAS[ambiente if ambiente in ambientes.CANCHAS else "green"])
        n["pasto"] = [copy.deepcopy(ambientes.GREEN)]
    else:
        n = copy.deepcopy(ambientes.PISOS[ambiente])
        ancho = p.get("ancho_alfombra_mm", 600)
        ancho = 1000 if ancho > 1500 else max(500, round(ancho / 250) * 250)
        n["pasto"] = [dict(copy.deepcopy(ambientes.ALFOMBRA), tam=[2500, ancho])]
    n["props"] = _props(p)
    if p.get("pelotas_sueltas", ((-260, -160),)):
        n["pelotas"] = [list(q) for q in p.get("pelotas_sueltas", ((-260, -160),))]
    if (putter := p.get("putter", True)):
        largo = (info.get("medidas_mm") or {}).get("largo", 100)
        tx, ty = putter if isinstance(putter, (list, tuple)) else (-largo / 2 + 22, -95)
        n["props"].append({"tipo": "putter", "talon": [tx, ty, 0], "direccion": [1, 0.15]})
    return n


def lejos(toma, params):
    """Pasto largo de atrás (sigue hasta el horizonte), del lado opuesto a la cámara."""
    a = math.radians(toma.get("giro", 30))
    dx, dy = -math.sin(a), math.cos(a)   # hacia donde mira la cámara (giro 0 = mira hacia +y)
    cerca = [round(dx * 1200), round(dy * 1200)]
    params["pasto"][0]["centro"] = cerca
    params["hdri_giro"] = round((params["hdri_giro"] + toma.get("giro", 30)) % 360)
    d = 4500 / max(abs(dx), abs(dy))   # pegado al pasto corto, sin encimarse
    c = copy.deepcopy(ambientes.LEJOS)
    c["centro"] = [round(cerca[0] + dx * d), round(cerca[1] + dy * d)]
    return c


def margen_tira(toma, info):
    """Margen mínimo para que una foto apaisada (tira de colores) no corte el producto arriba ni abajo."""
    ancho, alto = toma.get("tam", (1080, 1350))
    m = info.get("medidas_mm") or {}
    caja = (toma["params"].get("encuadre_mm") or [0, 0, 0, m.get("largo", 100), m.get("ancho", 100), m.get("alto", 50)])[3:]
    a = math.radians(toma.get("angulo", 15))
    g = math.radians(toma.get("giro", 30))
    fondo = abs(caja[0] * math.sin(g)) + abs(caja[1] * math.cos(g))
    proyectado = caja[2] * math.cos(a) + fondo * math.sin(a)
    diagonal = math.sqrt(sum(v * v for v in caja))
    return round((1.3 if toma["params"].get("encuadre_mm") else 1.5) * proyectado / (diagonal * alto / ancho), 2)


def convertir(info, slug, elegidos=None):
    base = zlib.crc32(slug.encode())
    fiestas = any(q["tipo"] in ("regalo", "esfera", "rama", "vela") for t in info["tomas"]
                  for q in (t.get("params") or {}).get("props") or []) or "navi" in slug or "noel" in slug
    nuevas = []
    for k, t in enumerate(info["tomas"]):
        t = copy.deepcopy(t)
        p = t.get("params") or {}
        if t["escena"] == "mesa":
            lista = elegidos or (NAVIDAD if fiestas else ROTACION)
            amb = lista[(base + k) % len(lista)] if not elegidos else lista[k % len(lista)]
            n = mesa(p, amb)
        elif t["escena"] == "alfombra":
            aire = not p.get("piso") and (p.get("horizonte") or "green" in p.get("textura", "") or "hoyo" in p.get("textura", ""))
            lista = list(ambientes.CANCHAS if aire else ambientes.PISOS)
            amb = lista[(base + k) % len(lista)]
            n = alfombra(p, info, amb)
            if aire:
                n["pasto"].append(lejos(t, n))
        else:
            nuevas.append(t)
            continue
        n["fstop"] = max(5, p.get("fstop", 4))
        for c in COPIAR:
            if p.get(c) not in (None, [], 0):
                n[c] = p[c]
        if n["exposicion"] != -0.45 and (t.get("color") == "blanco" or "blanco" in (t.get("colores") or [])):
            n["exposicion"] = round(n["exposicion"] - 0.15, 2)
        t["escena"], t["params"] = "real", n
        if t.get("tam") and t["tam"][0] > 1.5 * t["tam"][1]:
            t["margen"] = max(t.get("margen", 1.25), margen_tira(t, info))
        nuevas.append(t)
    return nuevas


def reescribir(ruta, tomas):
    t = ruta.read_text(encoding="utf-8")
    ini = re.search(r"^tomas:", t, re.M).start()
    m = re.search(r"\n(?=[^\s#-])", t[ini:])
    fin = t[ini + m.start() + 1:] if m else ""
    nuevo = t[:ini] + yaml.dump({"tomas": tomas}, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=118) + fin
    antes, desp = yaml.safe_load(t), yaml.safe_load(nuevo)
    assert {k: v for k, v in antes.items() if k != "tomas"} == {k: v for k, v in desp.items() if k != "tomas"}
    ruta.write_text(nuevo, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--ambientes", help="para las tomas de mesa, en orden: living,biblioteca,loft...")
    a = ap.parse_args()
    for slug in a.slugs:
        ruta = RAIZ / "productos" / slug / "info.yaml"
        info = yaml.safe_load(ruta.read_text(encoding="utf-8"))
        reescribir(ruta, convertir(info, slug, a.ambientes and a.ambientes.split(",")))
        print(slug, "listo")


if __name__ == "__main__":
    main()
