"""Recortes de Carpi (la mascota de GolfCraft3D) con fondo transparente, para las plantillas.

Uso:
    python -m agente.mascota    # assets/mascota/carpi-expresiones.jpg -> assets/mascota/recortes/carpi-<expresion>.png

La hoja de expresiones es una grilla de 3x2 sobre fondo crema liso: se quita el fondo inundando desde los
bordes de arriba y de los costados de cada celda (abajo el busto llega al borde a propósito: así Carpi
"se asoma" desde el borde de la placa). disenio.py usa los recortes si existen (config.yaml > marca > mascota).
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
HOJA = RAIZ / "assets" / "mascota" / "carpi-expresiones.jpg"
SALIDA = RAIZ / "assets" / "mascota" / "recortes"
EXPRESIONES = ["tranquilo", "contento", "preocupado", "sorprendido", "pulgar", "bostezo"]


def recortar(celda, tolerancia=9):
    """Máscara del personaje: lo que no es fondo conectado con el borde de arriba y la parte alta de los costados.

    La chomba es casi del color del fondo: las semillas van solo arriba y en la parte alta de los costados
    (cabeza y gorra contrastan) y con poca tolerancia, para no comerse la chomba.
    """
    w, h = celda.size
    marca = celda.copy()
    for x in range(0, w, 6):
        ImageDraw.floodfill(marca, (x, 1), (255, 0, 255), thresh=tolerancia)
    for y in range(0, int(h * 0.45), 6):
        ImageDraw.floodfill(marca, (1, y), (255, 0, 255), thresh=tolerancia)
        ImageDraw.floodfill(marca, (w - 2, y), (255, 0, 255), thresh=tolerancia)
    fondo = ImageChops.difference(marca, Image.new("RGB", (w, h), (255, 0, 255))).convert("L").point(
        lambda v: 255 if v > 0 else 0)
    # solo la figura principal (sin manchitas sueltas): la parte conectada con el centro del busto
    solo = fondo.copy()
    ImageDraw.floodfill(solo, (w // 2, int(h * 0.75)), 128)
    fondo = solo.point(lambda v: 255 if v == 128 else 0)
    alfa = fondo.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1.2))
    out = celda.convert("RGBA")
    out.putalpha(alfa)
    return out.crop(alfa.point(lambda a: 255 if a > 20 else 0).getbbox())


def fin_del_busto(celda, umbral=10):
    """Última fila con personaje: el busto termina en un corte recto; debajo queda fondo liso que hay que sacar
    (si no, el fondo se filtra por abajo hacia la chomba)."""
    fondo = celda.getpixel((3, 3))
    plano = Image.new("RGB", celda.size, fondo)
    dif = ImageChops.difference(celda, plano).convert("L").point(lambda v: 255 if v > umbral else 0)
    px, (w, h) = dif.load(), celda.size
    for y in range(h - 1, 0, -1):
        if sum(1 for x in range(0, w, 2) if px[x, y]) > w * 0.12:
            return y - 3
    return h


def main():
    hoja = Image.open(HOJA).convert("RGB")
    SALIDA.mkdir(parents=True, exist_ok=True)
    cw, ch = hoja.width // 3, hoja.height // 2
    for n, nombre in enumerate(EXPRESIONES):
        c, f = n % 3, n // 3
        celda = hoja.crop((c * cw, f * ch, (c + 1) * cw, (f + 1) * ch))
        celda = celda.crop((0, 0, cw, fin_del_busto(celda)))
        r = recortar(celda)
        r.save(SALIDA / f"carpi-{nombre}.png")
        print(nombre, r.size)


if __name__ == "__main__":
    main()
