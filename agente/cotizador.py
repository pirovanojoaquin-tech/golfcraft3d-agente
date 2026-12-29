"""Datos del cotizador de la página "Respuestas para clientes" (privada del dueño, 23/12/2026).

    python -m agente.cotizador <pagina.html> [web.html]

Toma los precios de la web publicada (los mismos que ve el cliente, con promociones) y las horas de impresión
de info.yaml, y reemplaza la línea `const P=` de la página. Correrlo cuando cambien precios o entren productos;
después se vuelve a publicar la página. No lleva datos de clientes.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .calendario import RAIZ

WEB = "https://golfcraft3d.github.io/"


def horas(texto):
    h = re.search(r"(\d+)\s*h", str(texto or ""))
    m = re.search(r"(\d+)\s*min", str(texto or ""))
    return round((int(h[1]) if h else 0) + (int(m[1]) / 60 if m else 0), 2)


def variable(html, nombre):
    return json.JSONDecoder().raw_decode(html, html.index(f"const {nombre} = ") + len(f"const {nombre} = "))[0]


def datos(html):
    extra = variable(html, "EXTRA")
    filas = []
    for p in variable(html, "PRODUCTOS"):
        info = yaml.safe_load((RAIZ / "productos" / p["slug"] / "info.yaml").read_text(encoding="utf-8"))
        promo = p.get("promo") or {}
        pack = info.get("pack_en_la_web") or {}   # al cliente se le dice el pack; en la planilla se anotan las unidades sueltas
        n = pack.get("unidades") or 1
        fila = [p["nombre"] if pack else info["nombre"], p["precio_web"], round(horas(info.get("tiempo")) * n, 2),
                promo.get("descuento") or 0, promo.get("hasta") or "", p.get("ml") or ""]
        # el nombre va igual que en la hoja Productos de la planilla: con eso calcula las horas
        if pack or p.get("packs"):
            fila += [[info["nombre"], n], p.get("packs")]   # `packs`: precio propio por cantidad (llavero de Carpi)
        filas.append(fila)
    return {"min": extra["precio_minimo"], "mayor": sorted([int(k), v] for k, v in extra["mayorista"].items()),
            "p": sorted(filas, key=lambda f: f[0].lower())}


if __name__ == "__main__":
    pagina = Path(sys.argv[1])
    if len(sys.argv) > 2:
        web = Path(sys.argv[2]).read_text(encoding="utf-8")
    else:
        web = urllib.request.urlopen(WEB, timeout=30).read().decode()
    d = datos(web)
    linea = "const P=" + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
    html, n = re.subn(r"^const P=.*;$", lambda _: linea, pagina.read_text(encoding="utf-8"), flags=re.M)
    if n != 1:
        raise SystemExit("La página no tiene la línea «const P=».")
    hoy = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y")
    html = re.sub(r'(<span id="f">)[^<]*', rf"\g<1>{hoy}", html)
    pagina.write_text(html, encoding="utf-8")
    print(f"{len(d['p'])} productos, promos: {sum(1 for f in d['p'] if f[3])}")
