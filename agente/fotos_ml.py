"""Fotos para Mercado Libre: fondo blanco, 1200x1200, distintas a las de Instagram.

Uso:
    python -m agente.fotos_ml <carpeta de productos/> [--pack 3]

Usa los renders sin fondo de productos/<slug>/fotos/png/ (agente/renders.py) y deja en
productos/<slug>/fotos/ml/:
    1-portada.jpg     el producto (o las N unidades del pack) sin texto, como pide ML para la portada
    2-frente.jpg ...  vistas desde distintos ángulos
    6-medidas.jpg     vista de arriba y de frente con las medidas (no en productos de varias piezas)
    7-colores.jpg     el producto en 6 colores con sus nombres
    color-<c>.jpg     una por color, para las variantes de la publicación
"""
import argparse
import math
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter

from . import control_fotos
from .disenio import RAIZ, fuente, recortar

TAM = 1200
BLANCO = (255, 255, 255)
GRIS = (60, 66, 63)
VERDE = (1, 96, 64)
VISTAS = ["frente", "angulo", "arriba", "atras"]


def lienzo():
    return Image.new("RGBA", (TAM, TAM), BLANCO + (255,))


def nucleo(prod):
    """Caja del producto sin la sombra suave."""
    return prod.getchannel("A").point(lambda a: 255 if a > 150 else 0).getbbox() or (0, 0, *prod.size)


def pegar(im, png, caja):
    """Pega el producto encuadrado por su contorno dentro de caja=(x, y, w, h). Devuelve su caja final."""
    prod = recortar(png)
    nx0, ny0, nx1, ny1 = nucleo(prod)
    x, y, w, h = caja
    esc = min(w / (nx1 - nx0), h / (ny1 - ny0))
    prod = prod.resize((round(prod.width * esc), round(prod.height * esc)), Image.LANCZOS)
    px = round(x + (w - (nx1 - nx0) * esc) / 2 - nx0 * esc)
    py = round(y + (h - (ny1 - ny0) * esc) / 2 - ny0 * esc)
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    capa.paste(prod, (px, py))
    im.alpha_composite(capa)
    return (px + nx0 * esc, py + ny0 * esc, px + nx1 * esc, py + ny1 * esc)


def guardar(im, ruta):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(ruta, quality=92)
    return ruta


def portada(png, unidades=1):
    """Una unidad grande, o las N del pack acomodadas en grilla."""
    im = lienzo()
    if unidades == 1:
        pegar(im, png, (90, 90, TAM - 180, TAM - 180))
        return im
    nx0, ny0, nx1, ny1 = nucleo(recortar(png))
    w, h = nx1 - nx0, ny1 - ny0
    # la grilla que deja cada unidad más grande (productos largos van apilados)
    cols = max(range(1, unidades + 1),
               key=lambda c: min((TAM - 140) / c / w, (TAM - 140) / math.ceil(unidades / c) / h))
    filas = math.ceil(unidades / cols)
    margen, cw, ch = 70, (TAM - 140) / cols, (TAM - 140) / filas
    for n in range(unidades):
        f, c = divmod(n, cols)
        en_fila = min(cols, unidades - f * cols)
        x0 = margen + (cols - en_fila) * cw / 2  # centra la última fila si queda incompleta
        pegar(im, png, (round(x0 + c * cw + 12), round(margen + f * ch + 12), round(cw - 24), round(ch - 24)))
    return im


def flecha(d, a, b, texto, lado):
    """Cota con flechas de a a b y el texto al costado (lado: 'abajo' o 'derecha')."""
    d.line([a, b], fill=GRIS, width=4)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for p, s in ((a, 1), (b, -1)):
        for g in (0.45, -0.45):
            d.line([p, (p[0] + s * 22 * math.cos(ang + g), p[1] + s * 22 * math.sin(ang + g))], fill=GRIS, width=4)
    f = fuente(40, 800)
    medio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    if lado == "abajo":
        d.text((medio[0], medio[1] + 40), texto, font=f, fill=VERDE, anchor="mm")
    else:
        d.text((medio[0] + 24, medio[1]), texto, font=f, fill=VERDE, anchor="lm")


def medidas(arriba, frente, m):
    """Vista de arriba (largo x ancho) y de frente (alto) con cotas. `ml_medidas` en info.yaml: las cotas tal como está
    parado el modelo en estas dos vistas (el marcador de bola está de canto: ancho 7, alto 18)."""
    im = lienzo()
    d = ImageDraw.Draw(im)
    d.text((TAM / 2, 70), "Medidas", font=fuente(56, 800), fill=VERDE, anchor="mm")
    x0, y0, x1, y1 = pegar(im, arriba, (140, 150, TAM - 420, 560))
    d = ImageDraw.Draw(im)
    horizontal, vertical = (m["largo"], m["ancho"]) if x1 - x0 >= y1 - y0 else (m["ancho"], m["largo"])
    flecha(d, (x0, y1 + 30), (x1, y1 + 30), f"{horizontal} mm", "abajo")
    flecha(d, (x1 + 30, y0), (x1 + 30, y1), f"{vertical} mm", "derecha")
    fx0, fy0, fx1, fy1 = pegar(im, frente, (140, 830, TAM - 420, 260))
    d = ImageDraw.Draw(im)
    flecha(d, (fx1 + 30, fy0), (fx1 + 30, fy1), f"{m['alto']} mm", "derecha")
    d.text((TAM / 2, TAM - 50), "Medidas aproximadas", font=fuente(30, 600), fill=GRIS, anchor="mm")
    return im


def colores(items):
    """items: [(png, nombre)] hasta 6, en grilla de 3x2."""
    im = lienzo()
    d = ImageDraw.Draw(im)
    d.text((TAM / 2, 80), "Colores disponibles", font=fuente(56, 800), fill=VERDE, anchor="mm")
    cw, ch = (TAM - 120) / 3, (TAM - 200) / 2
    for n, (png, nombre) in enumerate(items[:6]):
        f, c = divmod(n, 3)
        x, y = 60 + c * cw, 150 + f * ch
        pegar(im, png, (round(x + 20), round(y + 10), round(cw - 40), round(ch - 110)))
        ImageDraw.Draw(im).text((x + cw / 2, y + ch - 60), nombre.capitalize(), font=fuente(40, 700), fill=GRIS,
                                anchor="mm")
    return im


def _ocupado(im):
    """Mapa 0/1 de lo que no es fondo liso (producto, pelota, tees): contraste contra el entorno, sin la textura del pasto."""
    chica = im.convert("RGB").resize((240, 240), Image.LANCZOS)
    fina, gruesa = (np.asarray(chica.filter(ImageFilter.GaussianBlur(r)), dtype=float) for r in (2, 45))
    return (np.abs(fina - gruesa).max(axis=2) > 48).astype(float)


def con_carpi(foto):
    """Foto en uso cuadrada con Carpi (cuerpo entero, logo real) abajo, señalando el producto. Va en el rincón y con el tamaño
    en que no tapa nada (26/12/2026: abajo a la derecha fijo pisaba tees y puntas)."""
    from .disenio import carpi
    lado = min(foto.size)
    im = foto.crop(((foto.width - lado) // 2, (foto.height - lado) // 2,
                    (foto.width + lado) // 2, (foto.height + lado) // 2)).resize((TAM, TAM), Image.LANCZOS).convert("RGBA")
    ocupado, opciones = _ocupado(im), []
    for alto in (0.46, 0.4, 0.34, 0.28):
        for derecha in (True, False):
            m = carpi("senala", round(TAM * alto), espejo=derecha)
            if m is None:
                return im.convert("RGB")
            x, y = (TAM - m.width + round(TAM * 0.03) if derecha else -round(TAM * 0.03)), TAM - m.height + round(TAM * 0.03)
            lienzo = Image.new("L", (TAM, TAM), 0)
            lienzo.paste(m.getchannel("A"), (x, y))
            tapa = np.asarray(lienzo.resize((240, 240), Image.LANCZOS).filter(ImageFilter.MaxFilter(9)), dtype=float) > 60
            opciones.append((float((ocupado * tapa).sum() / tapa.sum()), m, x, y))
    _, m, x, y = next((o for o in opciones if o[0] < 0.01), min(opciones, key=lambda o: o[0]))
    capa = Image.new("RGBA", (TAM, TAM), (0, 0, 0, 0))
    sombra = Image.new("RGBA", m.size, (0, 0, 0, 0))
    sombra.putalpha(m.getchannel("A").point(lambda a: 80 if a > 40 else 0))
    capa.paste(sombra, (x + 10, y + 8))
    im.alpha_composite(capa.filter(ImageFilter.GaussianBlur(14)))
    capa = Image.new("RGBA", (TAM, TAM), (0, 0, 0, 0))
    capa.paste(m, (x, y))
    im.alpha_composite(capa)
    return im.convert("RGB")


def generar(slug, pack=1, carpeta_salida="ml", color=None):
    """carpeta_salida: fotos/ml (aviso principal) o fotos/ml-x<N> (aviso del pack chico de entrada).
    color: el de un aviso ya publicado; la portada sale en ese color y no en el principal de hoy."""
    carpeta = RAIZ / "productos" / slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    png = carpeta / "fotos" / "png"
    salida = carpeta / "fotos" / carpeta_salida
    # los modelos con permiso se renderizan fuera de renders.yml: sin sello, pueden ser los deformados del 21/12/2026
    if str(info.get("coleccion") or "").startswith("golf-con-permiso") and control_fotos.carpeta_vieja(png):
        raise SystemExit(f"{slug}: los renders de catálogo son de antes del arreglo; rehacelos (agente.renders) antes de "
                         "armar las fotos de Mercado Libre")
    principal = color or (info.get("colores") or ["verde"])[0]
    if color and not (png / f"{color}.png").exists():
        raise SystemExit(f"{slug}: el aviso está publicado en {color} y no hay render de ese color: no se cambian las fotos")
    lista = info.get("colores_png") or [principal]
    # La portada tiene que decir sola qué es el producto: ML frenó el tee calado (27/12/2026) porque mostraba tres conos
    # sueltos. `ml_portada_pelota` = con la pelota puesta; `ml_portada: detalle` = otra vista de fotos/png (el contador, con
    # el número a la vista). Solo existen en un color: `ml_color` (el del aviso) o el principal de hoy.
    elegida = "ml-portada" if info.get("ml_portada_pelota") else info.get("ml_portada")
    if not elegida or not (png / f"{elegida}.png").exists() or principal != (info.get("ml_color") or (info.get("colores") or [principal])[0]):
        elegida = principal
    rutas = [guardar(portada(png / f"{elegida}.png", pack), salida / "1-portada.jpg")]
    en_uso = carpeta / "fotos" / f"en-uso-{principal}.jpg"   # en el color del aviso, si hay (27/12/2026)
    if not en_uso.exists():
        en_uso = carpeta / "fotos" / "en-uso.jpg"
    if en_uso.exists():
        # la foto en uso va segunda: ML pide la portada con fondo blanco
        im = Image.open(en_uso).convert("RGB")
        lado = min(im.size)
        im = im.crop(((im.width - lado) // 2, (im.height - lado) // 2, (im.width + lado) // 2, (im.height + lado) // 2))
        rutas.append(guardar(im.resize((TAM, TAM), Image.LANCZOS), salida / "1b-en-uso.jpg"))
        # 3ª foto (pedido del dueño, 18/12/2026): otra toma en uso con Carpi presentando el producto (la identidad de
        # la marca). Carpi va al costado y abajo, sin tapar el producto.
        otra = next((carpeta / "fotos" / n for n in ("uso-2.jpg", "uso-3.jpg") if (carpeta / "fotos" / n).exists()), en_uso)
        rutas.append(guardar(con_carpi(Image.open(otra).convert("RGB")), salida / "1c-en-uso-carpi.jpg"))
    for n, vista in enumerate(VISTAS, 2):
        rutas.append(guardar(portada(png / f"ml-{vista}.png"), salida / f"{n}-{vista}.jpg"))
    if info.get("medidas_mm") and len(info.get("piezas", [])) == 1 and not info.get("medidas_unidad"):
        rutas.append(guardar(medidas(png / "ml-arriba.png", png / "ml-frente.png",
                                     info.get("ml_medidas") or info["medidas_mm"]),
                             salida / "6-medidas.jpg"))
    rutas.append(guardar(colores([(png / f"{c}.png", c) for c in lista]), salida / "7-colores.jpg"))
    # `ml_sin_fotos: [1c, 4]`: vistas que en este producto no ayudan (de un solo color, muestran más unidades de las que van...)
    fuera = [str(x) for x in info.get("ml_sin_fotos") or []]
    for r in [r for r in rutas if Path(r).name.split("-")[0] in fuera]:
        Path(r).unlink()
        rutas.remove(r)
    variantes = {c: guardar(portada(png / f"{c}.png", pack), salida / f"color-{c}.jpg") for c in lista}
    return rutas, variantes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--pack", type=int, default=1)
    a = ap.parse_args()
    rutas, variantes = generar(a.slug, a.pack)
    print(f"{a.slug}: {len(rutas)} fotos + {len(variantes)} variantes de color")


if __name__ == "__main__":
    main()
