"""Control de calidad de las fotos en uso (22/12/2026, pedido del dueño: que no salgan más fotos deformadas ni quemadas).

Tres barreras:
1. render.py corta el render si el producto perdió las aristas (caras planas "infladas") y mide la luz antes de sacar
   la foto (fotómetro).
2. en_uso.py pasa cada foto por `revisar` antes de guardarla: si está quemada, no reemplaza a la anterior. Si pasa, la
   sella en fotos/control.json.
3. Nada sin sello llega al público: la web no muestra la foto (tienda.py) y las publicaciones no la usan (planificar.py).

Uso:
    python -m agente.control_fotos [slug ...]         lista las fotos que no pasan (termina con error si hay alguna)
    python -m agente.control_fotos --comparar <slug> <foto de referencia> <salida.jpg>
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageOps

RAIZ = Path(__file__).resolve().parent.parent
MOTOR = 2               # subilo cuando un arreglo de render.py/escenas.py obligue a rehacer las fotos viejas
MAX_QUEMADO = 4.0       # % de la foto en blanco puro, sin detalle
MAX_SATURADO = 30.0     # % de la foto con algún canal al tope (colores lavados)
PREFIJOS = ("uso-", "colores-", "en-uso")


def medir(ruta):
    """(% blanco puro, % con algún canal al tope) de la foto."""
    im = Image.open(ruta).convert("RGB")
    im.thumbnail((400, 400))
    px = list(im.getdata())
    return (100 * sum(min(p) >= 250 for p in px) / len(px), 100 * sum(max(p) >= 254 for p in px) / len(px))


def revisar(ruta):
    """Motivo por el que la foto no sirve, o None."""
    quemado, saturado = medir(ruta)
    if quemado > MAX_QUEMADO:
        return f"{quemado:.0f} % de la foto está quemado (blanco sin detalle; máximo {MAX_QUEMADO:.0f} %)"
    if saturado > MAX_SATURADO:
        return f"{saturado:.0f} % de la foto tiene la luz al tope (máximo {MAX_SATURADO:.0f} %)"
    return None


def _huella(ruta):
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()[:16]


def _leer(carpeta):
    f = Path(carpeta) / "control.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def sellar(ruta):
    ruta = Path(ruta)
    datos = _leer(ruta.parent)
    datos[ruta.name] = {"motor": MOTOR, "huella": _huella(ruta)}
    (ruta.parent / "control.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def problema(ruta):
    """Motivo por el que una foto en uso no puede salir al público, o None. Solo mira las fotos renderizadas."""
    ruta = Path(ruta)
    if not ruta.name.startswith(PREFIJOS):
        return None
    info = ruta.parent.parent / "info.yaml"
    if not info.exists():
        return None
    if not (yaml.safe_load(info.read_text(encoding="utf-8")) or {}).get("tomas"):
        # producto pegado sobre una foto de stock: sale cortado, minúsculo o fuera de escala (22/12/2026)
        return "es un montaje viejo sobre foto: agregale `tomas` a info.yaml y rehacela con en_uso --tomas"
    sello = _leer(ruta.parent).get(ruta.name)
    if not sello:
        return "no pasó por el control (sin sello): rehacela con en_uso --tomas"
    if sello["motor"] < MOTOR:
        return "la hizo una versión vieja del render: rehacela con en_uso --tomas"
    if sello["huella"] != _huella(ruta):
        return "cambió después del control: rehacela con en_uso --tomas"
    return None


def sellar_carpeta(carpeta):
    """Sello de los renders de catálogo (fotos/png) y del giro: con qué motor se hicieron."""
    (Path(carpeta) / "motor.json").write_text(json.dumps({"motor": MOTOR}) + "\n", encoding="utf-8")


def carpeta_vieja(carpeta):
    """True si los renders de esa carpeta son de antes del arreglo del 22/12/2026 (salían "derretidos")."""
    f = Path(carpeta) / "motor.json"
    return not f.exists() or json.loads(f.read_text(encoding="utf-8")).get("motor", 0) < MOTOR


def falta_aprobar(info):
    """Modelos armados a mano a partir de archivos de terceros: alguien tiene que comparar las fotos con la foto real
    del producto (piezas en su lugar, medidas, colores) y anotar `fotos_aprobadas: 'AAAA-MM-DD'` en info.yaml."""
    return info.get("coleccion") == "golf-con-permiso-40" and not info.get("fotos_aprobadas")


def piezas_sin_mostrar(info):
    """Piezas que se venden y no aparecen en las fotos (25/12/2026: el soporte de celular salió sin sus dos patas).
    Se resuelve con `modelo_vista` (el producto armado), con `color` en cada pieza ya ubicada, o anotando por qué no se
    ven en `piezas_no_visibles`."""
    if info.get("modelo_vista") or info.get("piezas_no_visibles"):
        return []
    return [p.get("archivo") for p in (info.get("piezas") or [])[1:] if not p.get("color") and not p.get("foto")]


def comparar(slug, referencia, salida):
    """Hoja con la foto real del producto a la izquierda y las tomas al lado, para revisar forma y medidas."""
    fotos = [Path(referencia), *sorted((RAIZ / "productos" / slug / "fotos").glob("uso-*.jpg"))]
    hoja = Image.new("RGB", (610 * len(fotos), 760), "white")
    for k, f in enumerate(fotos):
        im = ImageOps.contain(Image.open(f).convert("RGB"), (600, 750))
        hoja.paste(im, (610 * k, 0))
    hoja.save(salida, quality=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--comparar", nargs=3, metavar=("SLUG", "REFERENCIA", "SALIDA"))
    a = ap.parse_args()
    if a.comparar:
        return comparar(*a.comparar)
    slugs = a.slugs or sorted(p.parent.name for p in (RAIZ / "productos").glob("*/info.yaml"))
    malas = 0
    for slug in slugs:
        for f in sorted((RAIZ / "productos" / slug / "fotos").glob("*.jpg")):
            if motivo := problema(f):
                malas += 1
                print(f"{slug}/{f.name}: {motivo}")
    print(f"{malas} fotos no pasan el control")
    sys.exit(1 if malas else 0)


if __name__ == "__main__":
    main()
