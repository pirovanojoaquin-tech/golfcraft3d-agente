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
      - {nombre: combo, escena: ..., combos: [{nombre: Rojo y negro, cuerpo: rojo, parte: negro}]}   # combo-1.jpg...
Las piezas `foto: true` del producto (pelotas, palos de muestra) no van: la escena trae sus propios objetos
(con `con_extras: true` en la toma, sí).
Cada toma deja productos/<slug>/fotos/<nombre>.jpg (1080x1350). La primera también queda como en-uso.jpg.
    python -m agente.en_uso <slug> --tomas [--solo uso-2] [--muestras 24] [--prueba /tmp/pruebas]
CONTROL DE CHOQUES (desde 18/12/2026): ninguna toma sale con la utilería (palos, pelotas, tees, putter) metida en el
producto. escenas.revisar_choques (Blender) controla la utilería de la escena y choques_extras (trimesh) las piezas
`foto: true`; lo que se puede se corre y se avisa, lo que no se descarta. Revisión rápida sin renderizar:
    python -m agente.en_uso <slug> --tomas --revisar
"""
import argparse
import copy
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml
from PIL import Image

from . import assets3d, control_fotos, montaje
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


class TomaDescartada(RuntimeError):
    """La utilería de la escena (palos, pelotas, tees, putter) atraviesa el producto y no se pudo corregir."""


TOLERANCIA_EXTRAS_MM = 0.6
_CORREGIDAS = Path(tempfile.mkdtemp(prefix="extras-"))


def _hundimiento(cuerpo, pts):
    import trimesh
    lo, hi = cuerpo.bounds
    pts = pts[((pts >= lo - 1) & (pts <= hi + 1)).all(axis=1)]
    return float(trimesh.proximity.signed_distance(cuerpo, pts).max()) if len(pts) else -1.0


def choques_extras(info, corregir=True):
    """Control de choques de las piezas `foto: true` del producto (pelotas, palos de muestra) que entran a la escena
    unidas al STL (`con_extras`) y a las fotos de estudio. Con trimesh: puntos sobre la superficie de cada pieza
    extra y distancia con signo al producto (positiva = adentro). Si una se mete más que la tolerancia, se busca el
    desplazamiento mínimo (hacia arriba o alejándola del centro del producto, hasta 10 mm) que la deja apoyada sin
    atravesarlo y se guarda un STL corregido. Devuelve (info con las rutas corregidas, avisos, sin_arreglo)."""
    import copy

    import numpy as np
    import trimesh
    producto = [RAIZ / p["ruta"] for p in info["piezas"] if p.get("ruta") and not p.get("foto")]
    if not producto or not any(p.get("foto") and p.get("ruta") for p in info["piezas"]):
        return info, [], []
    cuerpo = trimesh.util.concatenate([trimesh.load(str(r), force="mesh") for r in producto])
    nuevo, avisos, malos = copy.deepcopy(info), [], []
    for pieza in nuevo["piezas"]:
        if not (pieza.get("foto") and pieza.get("ruta")):
            continue
        extra = trimesh.load(str(RAIZ / pieza["ruta"]), force="mesh")
        pts = trimesh.sample.sample_surface_even(extra, 5000)[0]
        h = _hundimiento(cuerpo, pts)
        if h <= TOLERANCIA_EXTRAS_MM:
            continue
        nombre = Path(pieza["ruta"]).name
        if not corregir:
            malos.append((nombre, round(h, 1)))
            continue
        lejos = extra.centroid - cuerpo.centroid
        lejos = lejos / (np.linalg.norm(lejos) or 1)
        mejor = None
        for d in (np.array([0.0, 0.0, 1.0]), lejos):
            for paso in np.arange(0.25, 10.01, 0.25):
                if mejor is not None and paso >= mejor[0]:
                    break
                if _hundimiento(cuerpo, pts + d * paso) <= TOLERANCIA_EXTRAS_MM:
                    mejor = (paso, d)
                    break
        if mejor is None:
            malos.append((nombre, round(h, 1)))
            continue
        paso, d = mejor
        extra.apply_translation(d * paso)
        ruta = _CORREGIDAS / f"{Path(pieza['ruta']).stem}-corregida.stl"
        extra.export(str(ruta))
        pieza["ruta"] = str(ruta)
        avisos.append(f"{nombre} se metía {h:.1f} mm en el producto: corrida {paso:.2f} mm "
                      f"({'hacia arriba' if d[2] == 1 and not d[:2].any() else 'hacia afuera'})")
    return nuevo, avisos, malos


def render_toma(info, toma, color, destino, muestras=24, tam=(1080, 1350), solo_revisar=False):
    """Una toma = escena 3D completa (producto real + superficie con foto real + luces) renderizada con Blender.
    Antes de renderizar, escenas.revisar_choques controla que la utilería no se meta en el producto: si se metía y
    se pudo correr, avisa ("CHOQUE corregido"); si no, la toma se descarta (TomaDescartada)."""
    modelo = RAIZ / toma["modelo"] if toma.get("modelo") else stl_del_producto(info)   # toma con otro armado (ej: abierto)
    cmd = ["blender", "-b", "-P", str(RAIZ / "agente" / "render.py"), "--", str(modelo), str(destino),
           "--color", CONFIG["colores"][color], "--angulo", str(toma.get("angulo", 15)), "--giro",
           str(toma.get("giro", 30)), "--tam", str(tam[0]), "--alto", str(tam[1]), "--muestras", str(muestras),
           "--escena", toma["escena"], "--escena-params", json.dumps(toma.get("params", {})),
           "--margen", str(toma.get("margen", 1.25)),
           "--acentos", acentos_arg([(RAIZ / a["ruta"], a["color"]) for a in toma["acentos"]] if toma.get("acentos") else
                                    [(RAIZ / p["ruta"], p["color"]) for p in info["piezas"][1:]
                                     if p.get("color") and p.get("ruta") and (not p.get("foto") or toma.get("con_extras"))])]
    # toma["acentos"] (22/12/2026): piezas de color fijo propias de esa toma (ej: con la tapa abierta, los broches
    # giran con ella y van en otra malla), [{ruta, color}]
    if toma.get("fondo"):   # escenas sin escenario propio (ej: gorra): color del estudio; el crema por defecto se quema
        cmd += ["--fondo", toma["fondo"]]
    if toma["escena"] == "real" or toma.get("params", {}).get("hdri"):
        assets3d.preparar(toma.get("params", {}))
    Path(destino).parent.mkdir(parents=True, exist_ok=True)   # producto nuevo: todavía no tiene carpeta fotos/
    png = Path(str(destino) + ".png")
    cmd[cmd.index(str(destino))] = str(png)
    if solo_revisar:
        cmd.append("--solo-revisar")
    r = subprocess.run(cmd, capture_output=True, text=True)
    for linea in r.stdout.splitlines():
        if linea.startswith(("CHOQUE", "AVISO")) or (solo_revisar and linea.startswith("REVISADOS")):
            print(f"  {destino.name}: {linea}", file=sys.stderr)
    if "CHOQUE:" in r.stdout:
        raise TomaDescartada(next(l for l in r.stdout.splitlines() if l.startswith("CHOQUE:")))
    if "DEFORMADO:" in r.stdout:
        raise TomaDescartada(next(l for l in r.stdout.splitlines() if l.startswith("DEFORMADO:")))
    if solo_revisar:
        if "REVISION OK" not in r.stdout:
            raise RuntimeError(f"Falló la revisión de {destino.name}: {r.stdout[-1500:]}")
        return destino
    if not png.exists():
        raise RuntimeError(f"Falló el render de {destino.name}: {r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    im = Image.open(png).convert("RGB")
    png.unlink()
    Path(str(png) + ".json").unlink(missing_ok=True)
    if toma.get("recorte"):   # recorte relativo (0-1) y vuelta al tamaño del post: para encuadres más cerrados
        x0, y0, x1, y1 = toma["recorte"]
        im = im.crop((round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height)))
        im = im.resize(tam, Image.LANCZOS)
    nueva = destino.with_name(destino.stem + ".nueva.jpg")
    im.save(nueva, quality=92)
    if motivo := control_fotos.revisar(nueva):   # una foto mala nunca reemplaza a la anterior
        nueva.replace(Path(tempfile.gettempdir()) / f"descartada-{info.get('nombre', '')[:20]}-{destino.name}")
        raise TomaDescartada(motivo)
    nueva.replace(destino)
    return destino


def _exigir_blender():
    """Las fotos finales salen con Blender 4.2 (el del workflow tomas.yml): uno más viejo las deja lavadas y con grano,
    distintas a las demás del producto (26/12/2026)."""
    r = subprocess.run(["blender", "--version"], capture_output=True, text=True).stdout
    v = re.search(r"Blender (\d+)\.(\d+)", r)
    if not v or (int(v[1]), int(v[2])) < (4, 2):
        sys.exit(f"Hace falta Blender 4.2 o más nuevo para las fotos finales (hay {v[0] if v else 'ninguno'}). Poné el "
                 "oficial 4.2.3 primero en el PATH y BLENDER_OIDN=1, o usá el workflow tomas.yml. Para probar: --prueba DIR")


def generar_tomas(slug, muestras=24, solo=None, prueba=None, revisar=False):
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
    if not prueba and not revisar:
        _exigir_blender()
    if ficha.get("errores_a_evitar") and not prueba:
        print(f"{slug}: revisá que ninguna toma caiga en: " + "; ".join(ficha["errores_a_evitar"]))
    hechas = []
    info_extras = None
    for k, toma in enumerate(tomas):
        if solo and toma["nombre"] != solo:
            continue
        if toma.get("modelo") and not (RAIZ / toma["modelo"]).exists():   # ej: herramientas/packs/armar.py, que arma en descargas/
            print(f"AVISO {slug} {toma['nombre']}: salteada, falta {toma['modelo']}", file=sys.stderr)
            continue
        info_toma = info
        if toma.get("con_extras"):   # piezas `foto: true` unidas al producto: control de choques con trimesh
            if info_extras is None:
                info_extras = choques_extras(info)
                for aviso in info_extras[1]:
                    print(f"CHOQUE corregido {slug}: {aviso}", file=sys.stderr)
            info_toma, _, malos = info_extras
            if malos:
                txt = ", ".join(f"{n} se mete {h} mm" for n, h in malos)
                print(f"{slug} {toma['nombre']}: DESCARTAR — piezas extra atraviesan el producto ({txt})"
                      if revisar else f"AVISO {slug} {toma['nombre']}: toma descartada, piezas extra atraviesan el "
                      f"producto ({txt}). Corregí el .scad de las piezas `foto: true`.", file=sys.stdout if revisar
                      else sys.stderr)
                continue
        if toma.get("combos"):   # "Armalo a tu gusto": una imagen por combinación (combo-1.jpg, combo-2.jpg...)
            hechas += _combos(slug, carpeta, info_toma, toma, muestras, prueba, revisar)
            continue
        colores = toma.get("colores") or [toma.get("color") or (info.get("colores") or ["verde"])[0]]
        for color in colores:
            nombre = toma["nombre"] + (f"-{color}" if toma.get("colores") else "")
            destino = carpeta / "fotos" / f"{nombre}.jpg"
            tam = tuple(toma.get("tam", (1080, 1350)))
            if revisar:   # solo el control de choques (arma cada escena sin renderizar)
                try:
                    render_toma(info_toma, toma, color, Path(tempfile.gettempdir()) / f"{slug}-{nombre}.jpg",
                                solo_revisar=True)
                    print(f"{slug} {nombre}: sin choques")
                except TomaDescartada as e:
                    print(f"{slug} {nombre}: DESCARTAR — {e}")
                continue
            try:
                hechas += _una_toma(slug, carpeta, info_toma, toma, k, color, nombre, destino, tam, muestras, prueba)
            except TomaDescartada as e:
                # no se publica una toma con la utilería atravesando el producto: queda la foto anterior (si había)
                print(f"AVISO {slug} {nombre}: toma descartada ({e}). Corregí la receta.", file=sys.stderr)
    return hechas


def _combos(slug, carpeta, info, toma, muestras, prueba, revisar):
    """Cada combo: {nombre, cuerpo: color, parte: color}, o `partes: {archivo: color}` si cambian varias piezas. `parte` pinta las piezas que tienen `color:` propio, las
    mismas que la web deja elegir (tienda.partes_color): nunca un relieve de la misma pieza."""
    hechas = []
    for n, c in enumerate(toma["combos"], 1):
        otra = copy.deepcopy(info)
        for pieza in otra["piezas"][1:]:
            if c.get("partes"):
                pieza["color"] = c["partes"].get(pieza["archivo"], pieza.get("color"))
            elif pieza.get("color") and not pieza.get("foto") and pieza.get("gramos") != 0:   # 0 g: se compra o es papel
                pieza["color"] = c["parte"]
        de_toma = dict(toma, acentos=[dict(x, color=c["parte"]) for x in toma["acentos"]]) if toma.get("acentos") else toma
        nombre, tam = f"{toma['nombre']}-{n}", tuple(toma.get("tam", (1080, 1350)))
        destino = carpeta / "fotos" / f"{nombre}.jpg"
        try:
            if revisar:
                render_toma(otra, de_toma, c["cuerpo"], Path(tempfile.gettempdir()) / f"{slug}-{nombre}.jpg",
                            solo_revisar=True)
                print(f"{slug} {nombre}: sin choques")
            else:
                hechas += _una_toma(slug, carpeta, otra, de_toma, 1, c["cuerpo"], nombre, destino, tam, muestras, prueba)
        except TomaDescartada as e:
            print(f"AVISO {slug} {nombre}: toma descartada ({e}). Corregí la receta.", file=sys.stderr)
    return hechas


def _una_toma(slug, carpeta, info, toma, k, color, nombre, destino, tam, muestras, prueba):
    if prueba:   # vista rápida (mitad de tamaño, pocas muestras) en otra carpeta, para ajustar la receta
        destino = Path(prueba) / f"{slug}-{nombre}.jpg"
        destino.parent.mkdir(parents=True, exist_ok=True)
        render_toma(info, toma, color, destino, 3, (tam[0] // 2, tam[1] // 2))
        print(destino)
        return [destino]
    render_toma(info, toma, color, destino, toma.get("muestras", muestras), tam)
    control_fotos.sellar(destino)
    print(f"{slug}: {destino.relative_to(RAIZ)}")
    if k == 0 and not toma.get("colores"):
        import shutil
        shutil.copy(destino, carpeta / "fotos" / "en-uso.jpg")
        control_fotos.sellar(carpeta / "fotos" / "en-uso.jpg")
    return [destino]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--color")
    ap.add_argument("--muestras", type=int, default=32)
    ap.add_argument("--tomas", action="store_true", help="renderiza las tomas en uso de info.yaml > tomas")
    ap.add_argument("--solo", help="con --tomas: solo la toma con ese nombre")
    ap.add_argument("--prueba", help="con --tomas: vista rápida en esta carpeta (no toca las fotos del producto)")
    ap.add_argument("--revisar", action="store_true",
                    help="con --tomas: solo controla que la utilería no atraviese el producto (sin renderizar)")
    a = ap.parse_args()
    if a.tomas:
        generar_tomas(a.slug, a.muestras, a.solo, a.prueba, a.revisar)
    else:
        generar(a.slug, a.color, a.muestras)


if __name__ == "__main__":
    main()
