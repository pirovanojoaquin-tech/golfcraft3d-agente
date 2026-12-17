"""Vista previa de la grilla del perfil de Instagram: los últimos posts publicados más los nuevos del plan,
en 3 columnas (el más nuevo arriba a la izquierda, como en el perfil). Sirve para ver de un vistazo si la
semana se ve variada o "de plantilla" antes de cerrarla (rutina de los miércoles).

Uso:
    python -m agente.grilla 2026-12-23            # hasta esa fecha: pendientes del plan + 9 publicados antes
    python -m agente.grilla 2026-12-23 --publicados 12 --salida /tmp/grilla.jpg
Deja contenido/grilla/<fecha>.jpg (por defecto).
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

from . import calendario, disenio

ANCHO_CELDA = 360
ALTO_CELDA = 450      # Instagram muestra los posts 4:5 en la grilla


def entradas(hasta, publicados=9):
    items = [i for i in calendario.cargar() if i["tipo"] in ("CAROUSEL", "IMAGE") and i["fecha"] <= hasta]
    items.sort(key=lambda i: (i["fecha"], i["hora"]), reverse=True)
    nuevos = [i for i in items if i["estado"] != "publicado"]
    viejos = [i for i in items if i["estado"] == "publicado"][:publicados]
    return nuevos + viejos


def armar(hasta, publicados=9, salida=None):
    lista = entradas(hasta, publicados)
    filas = (len(lista) + 2) // 3
    sep = 6
    im = Image.new("RGB", (3 * ANCHO_CELDA + 2 * sep, filas * (ALTO_CELDA + sep)), "white")
    d = ImageDraw.Draw(im)
    f = disenio.fuente(20, 700)
    for n, item in enumerate(lista):
        x, y = (n % 3) * (ANCHO_CELDA + sep), (n // 3) * (ALTO_CELDA + sep)
        ruta = calendario.RAIZ / item["imagenes"][0]
        if ruta.exists():
            foto = disenio.llenar(disenio.cargar_foto(ruta), (ANCHO_CELDA, ALTO_CELDA), (0.5, 0.5))
            im.paste(foto, (x, y))
        etiqueta = f"{item['fecha'][5:]} {'NUEVO' if item['estado'] != 'publicado' else ''}".strip()
        d.rounded_rectangle((x + 8, y + 8, x + 16 + d.textlength(etiqueta, font=f), y + 38), radius=8,
                            fill=(255, 255, 255) if item["estado"] == "publicado" else (230, 30, 60))
        d.text((x + 12, y + 11), etiqueta, font=f, fill=(20, 20, 20) if item["estado"] == "publicado" else (255, 255, 255))
    salida = Path(salida or calendario.RAIZ / "contenido" / "grilla" / f"{hasta}.jpg")
    salida.parent.mkdir(parents=True, exist_ok=True)
    im.save(salida, quality=85)
    return salida, len(lista)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fecha", help="AAAA-MM-DD: último día a mostrar")
    ap.add_argument("--publicados", type=int, default=9)
    ap.add_argument("--salida")
    a = ap.parse_args()
    ruta, n = armar(a.fecha, a.publicados, a.salida)
    print(f"{ruta} ({n} posts)")


if __name__ == "__main__":
    main()
