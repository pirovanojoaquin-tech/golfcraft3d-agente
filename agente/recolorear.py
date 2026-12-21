"""Recolorear el catálogo (21/12/2026, AGENTE.md > "Elegir los colores de cada producto").

Uso:
    python -m agente.recolorear contenido/colores-2026-12-21.yaml          # aplica y revisa
    python -m agente.recolorear contenido/colores-2026-12-21.yaml --revisar  # solo revisa (no escribe)

Por producto: `colores` (el primero es el principal), `colores_png` (mismo orden, solo los renders que existen y
después el resto), `combinaciones` AMS con nombre y `ficha > colores_motivo`. Después revisa que en el feed (lo
agendado desde hoy + la Colección Golf por `orden_estreno`) y en el catálogo de la web no haya dos productos seguidos
con el mismo color principal.
"""
import argparse
import datetime as dt
import json
import sys

import yaml

from .calendario import RAIZ

PRODUCTOS = RAIZ / "productos"


def cargar(slug):
    return yaml.safe_load((PRODUCTOS / slug / "info.yaml").read_text(encoding="utf-8"))


def _bloque(lineas, clave):
    """(inicio, fin) del bloque de nivel 0 `clave:` (fin exclusivo), o None."""
    ini = next((i for i, l in enumerate(lineas) if l.split("#")[0].rstrip() == f"{clave}:"), None)
    if ini is None:
        return None
    fin = ini + 1
    while fin < len(lineas) and (lineas[fin].startswith((" ", "-")) or not lineas[fin].strip()):
        fin += 1
    return ini, fin


def guardar(slug, info):
    """Cambia solo colores, colores_png, combinaciones y ficha > colores_motivo, sin tocar el resto del archivo
    (los info.yaml escritos a mano tienen comentarios que un volcado completo borraría)."""
    ruta = PRODUCTOS / slug / "info.yaml"
    lineas = ruta.read_text(encoding="utf-8").splitlines(keepends=True)
    for clave in ("colores", "colores_png"):
        nuevo = [f"{clave}:\n"] + [f"- {c}\n" for c in info[clave]]
        b = _bloque(lineas, clave)
        if b:
            lineas[b[0]:b[1]] = nuevo
        else:
            lineas += nuevo
    b = _bloque(lineas, "combinaciones")
    texto = yaml.safe_dump({"combinaciones": info["combinaciones"]}, allow_unicode=True, sort_keys=False, width=200)
    if b:
        lineas[b[0]:b[1]] = [texto]
    else:
        if lineas and not lineas[-1].endswith("\n"):
            lineas[-1] += "\n"
        lineas.append(texto)
    motivo = f"  colores_motivo: {json.dumps(info['ficha']['colores_motivo'], ensure_ascii=False)}\n"
    b = _bloque(lineas, "ficha")
    if not b:
        lineas.append("ficha:\n" + motivo)
    else:
        i = next((i for i in range(*b) if lineas[i].startswith("  colores_motivo:")), None)
        if i is None:
            lineas.insert(b[1], motivo)
        else:
            j = i + 1
            while j < b[1] and lineas[j].startswith("    "):
                j += 1
            lineas[i:j] = [motivo]
    texto = "".join(lineas)
    nuevo = yaml.safe_load(texto)
    for k in ("colores", "colores_png", "combinaciones"):
        assert nuevo[k] == info[k], (slug, k)
    assert nuevo["ficha"]["colores_motivo"] == info["ficha"]["colores_motivo"], slug
    viejo = cargar(slug)
    assert {k: v for k, v in nuevo.items() if k not in ("colores", "colores_png", "combinaciones", "ficha")} == \
        {k: v for k, v in viejo.items() if k not in ("colores", "colores_png", "combinaciones", "ficha")}, slug
    ruta.write_text(texto, encoding="utf-8")


def aplicar(slug, dec):
    info = cargar(slug)
    antes = (info.get("colores") or [None])[0]
    png = PRODUCTOS / slug / "fotos" / "png"
    colores = list(dec["colores"])
    if len(colores) != len(set(colores)):
        sys.exit(f"{slug}: colores repetidos {colores}")
    faltan = [c for c in colores if not (png / f"{c}.png").exists()]
    if faltan:
        sys.exit(f"{slug}: no hay render de {faltan} (renders.yml antes de ponerlo como color)")
    viejos = info.get("colores_png") or []
    info["colores"] = colores
    info["colores_png"] = colores + [c for c in viejos if c not in colores and (png / f"{c}.png").exists()]
    for comb in dec.get("combinaciones") or []:
        if len(set(comb["colores"].values())) > 4:
            sys.exit(f"{slug}: la combinación {comb['nombre']} tiene más de 4 colores (AMS)")
    info["combinaciones"] = dec["combinaciones"]
    info.setdefault("ficha", {})["colores_motivo"] = dec["motivo"]
    return info, antes


def principal(slug, cache={}):
    if slug not in cache:
        cache[slug] = (cargar(slug).get("colores") or [None])[0]
    return cache[slug]


def feed(hoy):
    """Orden del feed desde hoy: carruseles y reels agendados + la Colección Golf por orden de estreno."""
    cal = json.loads((RAIZ / "contenido" / "calendario.json").read_text(encoding="utf-8"))
    pasados = [e for e in cal if e.get("producto") and e["tipo"] != "STORY" and e["fecha"] < hoy]
    seq = [(e["fecha"], e.get("hora", ""), e["producto"]) for e in cal
           if e.get("producto") and e["tipo"] != "STORY" and e["fecha"] >= hoy]
    seq.sort()
    ultimo = max(pasados, key=lambda e: (e["fecha"], e.get("hora", ""))) if pasados else None
    agendados = {p for _, _, p in seq}
    col = []
    for info_yaml in PRODUCTOS.glob("*/info.yaml"):
        info = yaml.safe_load(info_yaml.read_text(encoding="utf-8"))
        if info.get("coleccion") == "golf-con-permiso" and info_yaml.parent.name not in agendados:
            col.append((info.get("orden_estreno") or 99, info_yaml.parent.name))
    inicio = dt.date.fromisoformat(max([s[0] for s in seq] + ["2026-12-23"]))
    for k, (_, slug) in enumerate(sorted(col), 1):
        seq.append(((inicio + dt.timedelta(days=k)).isoformat(), "12:30", slug))
    return ([(ultimo["fecha"], ultimo.get("hora", ""), ultimo["producto"])] if ultimo else []) + seq


def revisar(hoy):
    errores = []
    print("Feed (desde el último publicado):")
    seq = feed(hoy)
    for k, (f, h, s) in enumerate(seq):
        rep = k and principal(seq[k - 1][2]) == principal(s) and seq[k - 1][2] != s
        print(f"  {f} {h:5} {s:45} {principal(s)}{'  <-- REPITE' if rep else ''}")
        if rep:
            errores.append(f"feed {f}: {seq[k - 1][2]} y {s} son {principal(s)}")
    from . import tienda
    from .tienda import productos, sin_seguidos
    import tempfile
    tienda.webp = lambda *a, **k: None  # solo importa el orden: no hace falta convertir las fotos
    with tempfile.TemporaryDirectory() as tmp:
        for previa in (False, True):
            lista = sin_seguidos(productos(__import__("pathlib").Path(tmp), previa))
            cols = [p["colores"][0]["nombre"] if p["colores"] else None for p in lista]
            print(f"Web ({'previa' if previa else 'publicada'}, {len(lista)}): " + " ".join(c or "-" for c in cols))
            for k in range(1, len(cols)):
                if cols[k] and cols[k] == cols[k - 1]:
                    errores.append(f"web{' previa' if previa else ''}: {lista[k - 1]['slug']} y {lista[k]['slug']}")
    return errores


PARAMS_FONDO = ("textura", "pared", "luces", "piso", "luz")


def tomas(plan):
    """Cambia color y fondo de las tomas (`{slug: {toma: {color|colores, textura, pared, luces, piso}}}`). Reescribe
    solo el bloque `tomas:` del info.yaml."""
    for slug, cambios in plan.items():
        info = cargar(slug)
        por_nombre = {t["nombre"]: t for t in info.get("tomas") or []}
        for nombre, c in cambios.items():
            t = por_nombre.get(nombre) or sys.exit(f"{slug}: no hay toma {nombre}")
            for k in ("color", "colores"):
                if k in c:
                    t[k] = c[k]
            for k in PARAMS_FONDO:
                if k in c:
                    t.setdefault("params", {})[k] = c[k]
        ruta = PRODUCTOS / slug / "info.yaml"
        lineas = ruta.read_text(encoding="utf-8").splitlines(keepends=True)
        b = _bloque(lineas, "tomas")
        lineas[b[0]:b[1]] = [yaml.safe_dump({"tomas": info["tomas"]}, allow_unicode=True, sort_keys=False,
                                            default_flow_style=None, width=120)]
        texto = "".join(lineas)
        assert yaml.safe_load(texto)["tomas"] == info["tomas"], slug
        ruta.write_text(texto, encoding="utf-8")
        print(f"{slug}: " + ", ".join(f"{t['nombre']}={t.get('color') or '/'.join(t.get('colores', []))}"
                                      for t in info["tomas"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decisiones")
    ap.add_argument("--revisar", action="store_true")
    ap.add_argument("--tomas", action="store_true", help="el archivo es un plan de tomas (color y fondo)")
    ap.add_argument("--hoy", default=dt.date.today().isoformat())
    a = ap.parse_args()
    decisiones = yaml.safe_load(open(a.decisiones, encoding="utf-8"))
    if a.tomas:
        return tomas(decisiones)
    if not a.revisar:
        cambiaron = []
        for slug, dec in decisiones.items():
            info, antes = aplicar(slug, dec)
            guardar(slug, info)
            if antes != info["colores"][0]:
                cambiaron.append(slug)
                print(f"{slug}: {antes} -> {info['colores'][0]}")
        print("CAMBIÓ EL PRINCIPAL:", ",".join(cambiaron))
    errores = revisar(a.hoy)
    for e in errores:
        print("REPITE:", e)
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
