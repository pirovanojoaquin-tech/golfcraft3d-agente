"""Etiquetas de cada pieza del calendario, para que el agente aprenda qué funciona (decisión del 17/12/2026,
"El agente aprende solo"; ver AGENTE.md > Aprendizaje automático).

Cada post, reel e historia se describe con las mismas dimensiones:
  formato, plantilla (portada del carrusel o edición del reel), colores, fondo, titulo (tipografía), atmosfera,
  gancho (tipo de primera línea del caption), hora y franja, dia (de la semana), carpi, voz, musica, producto,
  categoria (entrenamiento | accesorio | regalo | decoracion), temporada y prueba (rama de la prueba A/B semanal).

`planificar.py` guarda las etiquetas en la entrada del calendario (`etiquetas`) al crearla; para las entradas viejas
se deducen de lo que ya tiene el calendario (estilo, edicion, musica, mascota, voz, caption). Sin datos personales.

Uso:
    python -m agente.etiquetas 2026-12-18-post      # muestra las etiquetas de una entrada
"""
import argparse
import datetime as dt
import json
import re
from functools import lru_cache

import yaml

from . import calendario
from .calendario import RAIZ

PRODUCTOS = RAIZ / "productos"
CATEGORIAS = ("entrenamiento", "accesorio", "regalo", "decoracion")
# Respaldo si el info.yaml no trae `categoria` (se completó a mano el 18/12/2026; los nuevos la deducen por palabras).
PALABRAS_CATEGORIA = [
    ("decoracion", ("arbol", "exhibidor-de-pared", "soporte-de-pared", "adorno")),
    ("regalo", ("regalo", "trofeo", "con-tu-nombre", "con-tu-inicial", "navide", "papa-noel", "secreto", "mini-hoyo")),
    ("entrenamiento", ("putt", "entrenador", "plano-de-swing", "alineacion", "varilla", "guia-de-agarre", "arco",
                       "riel", "conos", "launch-monitor", "devolucion", "dispensador", "anillo")),
]
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
INVITACIONES = {"mirá", "pedí", "probá", "olvidate", "dejá", "elegí", "sumá", "conocé", "regalá", "llevá", "guardá",
                "basta", "chau", "tranqui", "ojo", "atención"}
CARPI_EN_TODO = "2026-12-18"  # desde ese día Carpi va en la portada de todos los carruseles y en las historias de producto


@lru_cache(maxsize=None)
def info(slug):
    if not slug:
        return {}
    ruta = PRODUCTOS / slug / "info.yaml"
    return (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}) if ruta.exists() else {}


def categoria(slug):
    if not slug:
        return "general"
    c = info(slug).get("categoria")
    if c in CATEGORIAS:
        return c
    for cat, palabras in PALABRAS_CATEGORIA:
        if any(p in slug for p in palabras):
            return cat
    return "accesorio"


def gancho(caption):
    """Tipo de gancho de la primera línea: pregunta, dato (con número), invitacion (imperativo) o situacion."""
    if not caption:
        return None
    linea = next((l.strip() for l in caption.strip().splitlines() if l.strip()), "")
    if "?" in linea or "¿" in linea:
        return "pregunta"
    if re.search(r"\d", linea):
        return "dato"
    primera = re.sub(r"[^\wáéíóúñ]", "", (linea.split() or [""])[0].lower())
    if primera in INVITACIONES or re.fullmatch(r"\w+[áé]", primera or "x"):
        return "invitacion"
    return "situacion"


def franja(hora):
    h = int(str(hora or "12:00")[:2])
    return "manana" if h < 12 else "mediodia" if h < 15 else "tarde" if h < 19 else "noche"


def temporada_de(fecha):
    from . import temporada
    try:
        return temporada.actual(dt.date.fromisoformat(fecha))[0]
    except Exception:
        return None


def deducir(i):
    """Etiquetas de una entrada del calendario (las guardadas pisan a las deducidas)."""
    tipo = i.get("tipo")
    formato = {"CAROUSEL": "post", "IMAGE": "post", "REEL": "reel", "STORY": "historia"}.get(tipo, (tipo or "").lower())
    est = i.get("estilo") or {}
    ed = i.get("edicion") or {}
    fecha = i.get("fecha", "")
    e = {
        "formato": formato,
        "producto": i.get("producto") or "general",
        "categoria": categoria(i.get("producto")),
        "hora": i.get("hora"),
        "franja": franja(i.get("hora")),
        "dia": DIAS[dt.date.fromisoformat(fecha).weekday()] if fecha else None,
        "temporada": temporada_de(fecha),
        "gancho": gancho(i.get("caption")) if formato != "historia" else None,
    }
    if formato == "post":
        e.update({"plantilla": est.get("portada"), "fondo": est.get("fondo"), "titulo": est.get("titulo"),
                  "colores": (est.get("nombre") or "··").split("·")[1] or None,
                  "carpi": fecha >= CARPI_EN_TODO or i.get("mascota") == "carpi"})
    elif formato == "reel":
        e.update({"plantilla": ("carpi-ia" if i.get("mascota") == "carpi" else "en-uso"),
                  "edicion": "+".join(str(ed.get(k)) for k in ("transicion", "movimiento", "textos", "ritmo")) if ed else None,
                  "transicion": ed.get("transicion"), "movimiento": ed.get("movimiento"), "textos": ed.get("textos"),
                  "ritmo": ed.get("ritmo"), "atmosfera": ed.get("atmosfera"), "musica": i.get("musica"),
                  "ambiente": i.get("ambiente"), "carpi": i.get("mascota") == "carpi", "voz": bool(i.get("voz"))})
    else:  # historia: las de producto llevan a Carpi desde el 18/12
        e.update({"plantilla": "producto" if i.get("producto") else "texto",
                  "carpi": i.get("mascota") == "carpi" or (bool(i.get("producto")) and fecha >= CARPI_EN_TODO)})
    if formato != "reel" and "atmosfera" not in e:
        e["atmosfera"] = "navideno" if e["temporada"] == "navidad" else "tranquilo"
    e.update({k: v for k, v in (i.get("etiquetas") or {}).items() if v is not None})
    return {k: v for k, v in e.items() if v is not None}


def para_nueva(entrada, extra=None):
    """Etiquetas que `planificar.py` guarda al crear una entrada (más lo que sabe el plan: gancho del reel, Carpi,
    prueba A/B)."""
    e = deducir(entrada)
    e.update({k: v for k, v in (extra or {}).items() if v is not None})
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    a = ap.parse_args()
    i = next((x for x in calendario.cargar() if x["id"] == a.id), None)
    print(json.dumps(deducir(i), ensure_ascii=False, indent=2) if i else f"No existe {a.id}")


if __name__ == "__main__":
    main()
