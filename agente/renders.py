"""Imágenes "de catálogo" de un producto aprobado: renders sin fondo para las plantillas nuevas.

Uso (lo corre el workflow renders.yml en GitHub; necesita blender y prusa-slicer):
    python -m agente.renders <carpeta de productos/> [--muestras 48]

Genera en productos/<slug>/fotos/png/:
    <color>.png        el producto en 6 colores del stock, sin fondo (para la tabla de colores)
    hero.png           vista principal con una pelota de golf a escala, sin fondo
    detalle.png        vista de arriba, sin fondo
    ml-<vista>.png     vistas para Mercado Libre (frente, lateral, arriba, atras), color principal
y agrega `medidas_mm` (largo, ancho, alto) a productos/<slug>/info.yaml.
"""
import argparse
import re
import subprocess
from pathlib import Path

import yaml

from . import control_fotos
from .calendario import RAIZ
from .makerworld import modelo_de_pieza
from .preparar import CONFIG, DESCARGAS, a_stl, acentos_arg, descargar, formato_tiempo, laminar, link_descarga

# (elevación, giro) de las vistas extra para las fotos de Mercado Libre
VISTAS_ML = {"frente": (10, 0), "angulo": (45, -40), "arriba": (89, 0), "atras": (35, 215)}
ORDEN_COLORES = ["negro", "blanco", "rojo", "azul", "verde", "amarillo", "cian", "gris", "piel", "marroncito"]


def compilar(info):
    """Los STL de los diseños propios no van al repo: se compilan del .scad si faltan (24/12/2026)."""
    for p in info["piezas"]:
        ruta = RAIZ / p["ruta"] if p.get("ruta") else None
        if ruta and not ruta.exists():
            scad = ruta.with_suffix(".scad")
            if not scad.exists():
                raise SystemExit(f"Falta el modelo {p['ruta']}")
            subprocess.run(["openscad", "-q", "-o", str(ruta), str(scad)], check=True)


def stl_del_producto(info):
    # productos de varias piezas sueltas (Colección Golf, 18/12/2026): STL armado solo para las fotos
    if info.get("modelo_vista"):
        return RAIZ / info["modelo_vista"]
    pieza = info["piezas"][0]
    if pieza.get("ruta"):
        return RAIZ / pieza["ruta"]
    if pieza.get("telegram_file_id"):  # MakerWorld: el dueño mandó el archivo al bot
        return a_stl(modelo_de_pieza(info, pieza))
    destino = DESCARGAS / str(info["printables_id"]) / pieza["archivo"]
    if not destino.exists():
        descargar(link_descarga(info["printables_id"], pieza["printables_file_id"]), destino)
    return a_stl(destino)


def medidas(stl, extras=(), escala=1.0):
    """Medidas del producto armado: todas las piezas (las de color fijo están en su lugar) y la escala
    del modelo (algunos vienen en otra unidad, ver preparar.py --alto)."""
    mins, maxs = [], []
    for ruta in [stl, *extras]:
        r = subprocess.run(["prusa-slicer", "--info", str(ruta)], capture_output=True, text=True)
        mn = dict(re.findall(r"min_([xyz]) = (-?[\d.]+)", r.stdout))
        mx = dict(re.findall(r"max_([xyz]) = (-?[\d.]+)", r.stdout))
        if mn and mx:
            mins.append(mn)
            maxs.append(mx)
    if mins:
        m = {k: (max(float(x[k]) for x in maxs) - min(float(x[k]) for x in mins)) * escala for k in "xyz"}
    else:
        r = subprocess.run(["prusa-slicer", "--info", str(stl)], capture_output=True, text=True)
        m = {k: float(v) * escala for k, v in re.findall(r"size_([xyz]) = ([\d.]+)", r.stdout)}
    # alto = z, tal como se ve el producto en los renders (un trofeo parado mide de alto lo que mide)
    largo, ancho = sorted([m.get("x", 0), m.get("y", 0)], reverse=True)
    return {"largo": round(largo), "ancho": round(ancho), "alto": round(m.get("z", 0))}


GIRO_BASE = [0]  # `giro_estudio` en info.yaml (22/12/2026): el modelo viene de espaldas o con el texto al revés
ACENTOS = []  # piezas de color fijo (productos de varios colores, AMS): se cargan en main()


def render(stl, destino, color, angulo, giro, muestras, pelota=False, pelota_en=None):
    cmd = ["blender", "-b", "-P", str(RAIZ / "agente" / "render.py"), "--", str(stl), str(destino),
           "--color", CONFIG["colores"][color], "--angulo", str(angulo), "--giro", str(giro + GIRO_BASE[0]),
           "--tam", "1080", "--muestras", str(muestras), "--transparente", "--acentos", acentos_arg(ACENTOS)]
    if pelota:
        cmd.append("--pelota")
    if pelota_en:
        varias = pelota_en if isinstance(pelota_en[0], (list, tuple)) else [pelota_en]
        cmd.append("--pelota-en=" + ";".join(",".join(map(str, p)) for p in varias))
    destino.unlink(missing_ok=True)   # si falla, que se note: antes quedaba la imagen vieja como si fuera nueva
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not destino.exists():
        raise RuntimeError(f"Falló el render {destino.name}: {r.stdout[-500:]}")


def rotados(rutas, grados):
    """Copias giradas (x, y, z en grados) de las piezas, juntas: conservan el lugar de una respecto de la otra."""
    import math
    import tempfile
    import trimesh
    from trimesh.transformations import euler_matrix
    dir_ = Path(tempfile.mkdtemp())
    salen = []
    for k, ruta in enumerate(rutas):
        m = trimesh.load(str(ruta), force="mesh")
        m.apply_transform(euler_matrix(*(math.radians(g) for g in grados)))
        salen.append(dir_ / f"{k}.stl")
        m.export(salen[-1])
    return salen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--muestras", type=int, default=48)
    ap.add_argument("--solo-ml", action="store_true", help="solo las vistas de Mercado Libre que falten")
    a = ap.parse_args()
    carpeta = RAIZ / "productos" / a.slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    if a.solo_ml and info.get("medidas_mm") and all((carpeta / "fotos" / "png" / f"ml-{v}.png").exists() for v in VISTAS_ML):
        print("Las vistas de Mercado Libre ya están")   # no hace falta el modelo (los privados no están en GitHub)
        return
    faltan = control_fotos.piezas_sin_mostrar(info)
    if faltan:
        raise SystemExit(f"{a.slug}: las fotos saldrían sin estas piezas: {', '.join(faltan)}. Armá el producto en "
                         "`modelo_vista` o ubicá cada pieza con su `color` (o anotá el motivo en `piezas_no_visibles`)")
    compilar(info)
    stl = stl_del_producto(info)
    ACENTOS[:] = [(RAIZ / p["ruta"], p["color"]) for p in info["piezas"][1:] if p.get("color") and p.get("ruta")]
    GIRO_BASE[0] = info.get("giro_estudio") or 0
    salida = carpeta / "fotos" / "png"
    salida.mkdir(parents=True, exist_ok=True)

    principal = (info.get("colores") or ["verde"])[0]
    # `ml_color` (27/12/2026): el aviso publicado declara otro color que el principal de hoy; las vistas de ML van en ese
    de_ml = info.get("ml_color") or principal
    stl_ml, acentos = stl, list(ACENTOS)
    if info.get("ml_rotar"):   # producto de pared: en el modelo está acostado y en el aviso tiene que verse parado
        stl_ml, *resto = rotados([stl, *(r for r, _ in ACENTOS)], info["ml_rotar"])
        ACENTOS[:] = [(r, c) for r, (_, c) in zip(resto, acentos)]
    for vista, (ang, giro) in VISTAS_ML.items():
        # el render completo rehace también estas vistas: si cambió el modelo o el color, las viejas quedan mal
        if not a.solo_ml or not (salida / f"ml-{vista}.png").exists():
            # `giro_frente` (26/12/2026): el modelo está de canto; gira solo estas dos vistas, sin cambiar la luz del resto
            extra = (info.get("giro_frente") or 0) if vista in ("frente", "arriba") else 0
            render(stl_ml, salida / f"ml-{vista}.png", de_ml, ang, giro + extra, a.muestras)
    if info.get("ml_portada_pelota"):
        ang, giro = info.get("ml_portada_vista") or (18, 35)
        render(stl_ml, salida / "ml-portada.png", de_ml, ang, giro, a.muestras, pelota_en=info["ml_portada_pelota"])
    ACENTOS[:] = acentos
    if a.solo_ml and info.get("medidas_mm"):
        return
    colores = list(dict.fromkeys((info.get("colores") or []) + ORDEN_COLORES))[:6]
    if info.get("colores_cerrados"):   # letras o dibujos de color fijo: solo los colores donde se leen
        colores = list(info["colores"])
    render(stl, salida / "hero.png", principal, 26, 35, a.muestras, pelota=True)
    render(stl, salida / "detalle.png", principal, 70, 15, a.muestras)
    for c in colores:
        render(stl, salida / f"{c}.png", c, 30, 35, a.muestras)
    control_fotos.sellar_carpeta(salida)

    if info.get("origen") == "makerworld" and not info.get("gramos_verificados"):
        # los gramos de la propuesta salieron del perfil de MakerWorld: se recalculan con nuestro perfil
        # (el precio aprobado no se toca; Mercado Libre usa estos gramos para el costo)
        gramos = minutos = 0
        for pieza in info["piezas"]:
            modelo = modelo_de_pieza(info, pieza)
            g, m = laminar(a_stl(modelo))  # los .3mf de Bambu no los abre PrusaSlicer
            pieza["gramos"] = round(g, 1)
            gramos, minutos = gramos + g, minutos + m
        info.update(gramos=round(gramos, 1), tiempo=formato_tiempo(minutos), gramos_verificados=True)
    nuevas = medidas(stl, [ruta for ruta, _ in ACENTOS], info.get("escala") or 1.0)
    if not all(nuevas.values()):
        raise SystemExit(f"Medidas en cero para {a.slug}: no se pudo leer {stl}")
    info["medidas_mm"] = nuevas
    info["colores_png"] = colores
    (carpeta / "info.yaml").write_text(yaml.safe_dump(info, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(f"{a.slug}: {len(colores) + 2 + len(VISTAS_ML)} renders, medidas {info['medidas_mm']}")


if __name__ == "__main__":
    main()
