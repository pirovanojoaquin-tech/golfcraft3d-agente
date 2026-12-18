"""Imagen "en uso": el producto real montado sobre una foto de Unsplash, a partir de la receta de info.yaml.

Uso (lo corre el workflow en-uso.yml; necesita blender y prusa-slicer):
    python -m agente.en_uso <carpeta de productos/> [--color rojo] [--muestras 32]

Receta en productos/<slug>/info.yaml (la arma el agente una vez por producto, ver AGENTE.md):
    en_uso:
      foto: {id: gcZcCqpGEw0, nombre: gorra-beige}   # foto de Unsplash (fondos/<nombre>.jpg)
      escena: gorra                                  # escena de agente/escenas.py (apoyado: sobre mesa/green)
      params: {para_foto: true}                      # parámetros de la escena
      angulo: 40                                     # elevación de la cámara
      giro: -160                                     # giro de la cámara
      margen: 1.25
      punto: [2075, 1900]                            # dónde cae el apoyo del producto en la foto (px)
      escala: 1.1                                    # tamaño del render sobre la foto
      recorte: [300, 500, 2400, 3125]                # recorte final (idealmente 4:5)
Deja productos/<slug>/fotos/en-uso.jpg (y en-uso-<color>.jpg si se pide otro color).

TOMAS (desde 18/12/2026, pedido del dueño: "los productos tienen que verse en estado de uso, en todas las piezas"):
varias imágenes en uso por producto (uso, detalle en uso, contexto) para que el carrusel, las historias, ML y la
web no repitan fondo. Cada toma es una escena 3D COMPLETA de agente/escenas.py (pared, mesa, alfombra de putt,
árbol...) con el STL real del producto: la superficie lleva una foto real de fondos/ como textura a escala real, así
que la perspectiva, la escala, la luz y la sombra salen bien solas (nada de renders pegados encima de una foto).
    tomas:
      - {nombre: uso-1, escena: pared, params: {textura: fondos/madera-clara.jpg}, angulo: 12, giro: 40,
         margen: 1.3, color: negro}
      - {nombre: uso-2, escena: pared, params: {color_pared: "#1E4634", solo: 2}, angulo: 22, giro: 35, color: blanco}
      - {nombre: colores, escena: ..., colores: [negro, blanco, gris]}   # una imagen por color: colores-<color>.jpg
Las piezas `foto: true` del producto (pelotas, palos de muestra) no van: la escena trae sus propios objetos
(con `con_extras: true` en la toma, sí).
Cada toma deja productos/<slug>/fotos/<nombre>.jpg (1080x1350). La primera también queda como en-uso.jpg.
    python -m agente.en_uso <slug> --tomas [--solo uso-2] [--muestras 24] [--prueba /tmp/pruebas]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from PIL import Image

from . import montaje
from .calendario import RAIZ
from .preparar import CONFIG
from .preparar import acentos_arg
from .renders import stl_del_producto


def generar(slug, color=None, muestras=32):
    carpeta = RAIZ / "productos" / slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    receta = info.get("en_uso")
    if not receta:
        raise SystemExit(f"{slug} no tiene receta en_uso en info.yaml")
    foto = RAIZ / "fondos" / f"{receta['foto']['nombre']}.jpg"
    if not foto.exists():
        raise SystemExit(f"Falta {foto.relative_to(RAIZ)}: bajala antes con el workflow banco.yml (descargar)")
    color = color or receta.get("color") or (info.get("colores") or ["verde"])[0]  # receta: color que contrasta con la foto
    with tempfile.TemporaryDirectory() as tmp:
        render = Path(tmp) / "render.png"
        cmd = ["blender", "-b", "-P", str(RAIZ / "agente" / "render.py"), "--", str(stl_del_producto(info)), str(render),
               "--color", CONFIG["colores"][color], "--angulo", str(receta["angulo"]), "--giro", str(receta["giro"]),
               "--tam", "1000", "--muestras", str(muestras), "--escena", receta["escena"],
               "--escena-params", json.dumps(receta.get("params", {})), "--margen", str(receta.get("margen", 1.25)),
               "--sin-piso", "--transparente", "--luz-relativa",
               # piezas de color fijo (AMS): estrella dorada, hebilla, etc.
               "--acentos", acentos_arg([(RAIZ / p["ruta"], p["color"]) for p in info["piezas"][1:]
                                         if p.get("color") and p.get("ruta")])]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not render.exists():
            raise RuntimeError(f"Falló el render: {r.stdout[-800:]}")
        ancla = json.loads(Path(str(render) + ".json").read_text())["ancla"]
        capa = Image.open(render).convert("RGBA")
        # el piso invisible deja un velo parejo casi transparente (se ve como un rectángulo en la foto):
        # se descarta lo más tenue y queda solo el producto y su sombra de verdad
        umbral = receta.get("umbral_sombra", 0.12) * 255
        capa.putalpha(capa.getchannel("A").point(lambda v: 0 if v < umbral else round((v - umbral) * 255 / (255 - umbral))))
        im = montaje.montar(Image.open(foto), capa, ancla, receta["punto"], receta.get("escala", 1.0),
                            grano=receta.get("grano", 2), desenfoque=receta.get("desenfoque", 0.5))
    if receta.get("recorte"):
        im = im.crop(tuple(receta["recorte"]))
    nombre = "en-uso.jpg" if color in ((info.get("colores") or ["verde"])[0], receta.get("color")) else f"en-uso-{color}.jpg"
    destino = carpeta / "fotos" / nombre
    im.save(destino, quality=92)
    print(f"{slug}: {destino.relative_to(RAIZ)}")
    return destino


def render_toma(info, toma, color, destino, muestras=24, tam=(1080, 1350)):
    """Una toma = escena 3D completa (producto real + superficie con foto real + luces) renderizada con Blender."""
    cmd = ["blender", "-b", "-P", str(RAIZ / "agente" / "render.py"), "--", str(stl_del_producto(info)), str(destino),
           "--color", CONFIG["colores"][color], "--angulo", str(toma.get("angulo", 15)), "--giro",
           str(toma.get("giro", 30)), "--tam", str(tam[0]), "--alto", str(tam[1]), "--muestras", str(muestras),
           "--escena", toma["escena"], "--escena-params", json.dumps(toma.get("params", {})),
           "--margen", str(toma.get("margen", 1.25)),
           "--acentos", acentos_arg([(RAIZ / p["ruta"], p["color"]) for p in info["piezas"][1:]
                                     if p.get("color") and p.get("ruta") and (not p.get("foto") or toma.get("con_extras"))])]
    png = Path(str(destino) + ".png")
    cmd[cmd.index(str(destino))] = str(png)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not png.exists():
        raise RuntimeError(f"Falló el render de {destino.name}: {r.stdout[-1500:]}")
    im = Image.open(png).convert("RGB")
    png.unlink()
    Path(str(png) + ".json").unlink(missing_ok=True)
    if toma.get("recorte"):   # recorte relativo (0-1) y vuelta al tamaño del post: para encuadres más cerrados
        x0, y0, x1, y1 = toma["recorte"]
        im = im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))
        im = im.resize(tam, Image.LANCZOS)
    im.save(destino, quality=92)
    return destino


def generar_tomas(slug, muestras=24, solo=None, prueba=None):
    carpeta = RAIZ / "productos" / slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    ficha = info.get("ficha") or {}
    if not ficha:
        print(f"Aviso: {slug} no tiene `ficha` (AGENTE.md > Entender el producto). Las tomas salen de sus `escenas`.",
              file=sys.stderr)
    tomas = info.get("tomas") or sys.exit(
        f"{slug} no tiene `tomas` en info.yaml. Armalas con las escenas de la ficha:\n  - "
        + "\n  - ".join(ficha.get("escenas") or ["(sin ficha)"])
        + "\nY evitá:\n  - " + "\n  - ".join(ficha.get("errores_a_evitar") or ["-"]))
    if ficha.get("errores_a_evitar") and not prueba:
        print(f"{slug}: revisá que ninguna toma caiga en: " + "; ".join(ficha["errores_a_evitar"]))
    hechas = []
    for k, toma in enumerate(tomas):
        if solo and toma["nombre"] != solo:
            continue
        colores = toma.get("colores") or [toma.get("color") or (info.get("colores") or ["verde"])[0]]
        for color in colores:
            nombre = toma["nombre"] + (f"-{color}" if toma.get("colores") else "")
            destino = carpeta / "fotos" / f"{nombre}.jpg"
            tam = tuple(toma.get("tam", (1080, 1350)))
            if prueba:   # vista rápida (mitad de tamaño, pocas muestras) en otra carpeta, para ajustar la receta
                destino = Path(prueba) / f"{slug}-{nombre}.jpg"
                destino.parent.mkdir(parents=True, exist_ok=True)
                render_toma(info, toma, color, destino, 3, (tam[0] // 2, tam[1] // 2))
                print(destino)
                hechas.append(destino)
                continue
            render_toma(info, toma, color, destino, toma.get("muestras", muestras), tam)
            print(f"{slug}: {destino.relative_to(RAIZ)}")
            hechas.append(destino)
            if k == 0 and not toma.get("colores"):
                import shutil
                shutil.copy(destino, carpeta / "fotos" / "en-uso.jpg")
    return hechas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--color")
    ap.add_argument("--muestras", type=int, default=32)
    ap.add_argument("--tomas", action="store_true", help="renderiza las tomas en uso de info.yaml > tomas")
    ap.add_argument("--solo", help="con --tomas: solo la toma con ese nombre")
    ap.add_argument("--prueba", help="con --tomas: vista rápida en esta carpeta (no toca las fotos del producto)")
    a = ap.parse_args()
    if a.tomas:
        generar_tomas(a.slug, a.muestras, a.solo, a.prueba)
    else:
        generar(a.slug, a.color, a.muestras)


if __name__ == "__main__":
    main()
