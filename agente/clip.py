"""Reel "en uso" de un producto (desde 17/12/2026): el producto real en una escena creíble, con movimiento de
cámara, gancho de problema, textos de marca, CTA y música. 15-25 s, vertical 1080x1920.

Por qué así: el dueño quiere ver el producto **usándose**, no girando sobre fondo liso, y el producto nunca puede
deformarse. Acá el producto es la pieza 3D exacta (el render de la imagen en uso), separada de la foto: la cámara
se mueve con paralaje (el producto se acerca más rápido que el fondo, como un travelling real) pero su forma es
siempre la misma. Si hay clips de IA ya revisados (`agente/clip_ia.py`), se intercalan después de la escena en uso.

Uso (lo corre reel.yml cuando el reel del plan es `estilo: uso`, que es el estilo por defecto si el producto
tiene imagen en uso):
    python -m agente.clip <slug> --salida contenido/media/2026-12-17/reel.mp4 \
        --gancho "¿Te duele la espalda de levantar la bola?" \
        --beneficios "Va en la punta del grip|Apretás y la levantás|Diseño propio" [--clips c1.mp4,c2.mp4]

Escenas (sin clips de IA, ~19,5 s):
    0,0-3,2  gancho: la escena SIN el producto (el problema), texto grande
    3,2-9,0  en uso: el producto aparece en la escena y la cámara se acerca con paralaje
    [clips de IA, 5 s cada uno, si hay]
    9,0-14,0 detalle: el producto (render 3D girando si hay blender; si no, foto de catálogo) y 3 beneficios
    14,0-16,5 colores
    16,5-19,5 CTA con logo
Necesita: productos/<slug>/fotos/en-uso.jpg, la foto limpia fondos/<en_uso.foto.nombre>.jpg y fotos/png/.
"""
import argparse
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import disenio as D
from .calendario import RAIZ

FPS = 25
TAM = (1080, 1920)
FUNDIDO = 0.35  # segundos de fundido entre escenas


def suave(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def aparece(t, ini, rampa=0.45):
    return suave((t - ini) / rampa)


# ---------- capas de la escena en uso ----------

def capas_en_uso(slug):
    """Devuelve (foto en uso, foto limpia, máscara del producto, ancla) a la misma escala.

    La máscara sale de comparar la imagen en uso con la foto original sin el producto: es exactamente el
    render 3D (y su sombra) que pegó en_uso.py.
    """
    carpeta = RAIZ / "productos" / slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    receta = info.get("en_uso") or {}
    uso = D.cargar_foto(carpeta / "fotos" / "en-uso.jpg")
    limpia_ruta = RAIZ / "fondos" / f"{receta.get('foto', {}).get('nombre', '')}.jpg"
    if not receta or not limpia_ruta.exists():
        raise SystemExit(f"{slug}: falta la receta en_uso o su foto en fondos/ (hacé primero la imagen en uso)")
    limpia = D.cargar_foto(limpia_ruta)
    if receta.get("recorte"):
        limpia = limpia.crop(tuple(receta["recorte"]))
    if limpia.size != uso.size:
        limpia = limpia.resize(uso.size, Image.LANCZOS)
    # diferencia → máscara: se limpian puntitos sueltos (grano) y se suaviza el borde
    dif = ImageChops.difference(uso, limpia).convert("L")
    dif = dif.filter(ImageFilter.GaussianBlur(2)).point(lambda v: 255 if v > 14 else 0)
    dif = dif.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(9))
    caja = dif.getbbox()
    if not caja:
        raise SystemExit(f"{slug}: no se encontró el producto en la imagen en uso")
    mascara = dif.filter(ImageFilter.GaussianBlur(3))
    ancla = ((caja[0] + caja[2]) / 2, caja[3])  # apoyo del producto: abajo al centro
    return info, uso, limpia, mascara, caja, ancla


def ventana(tam_foto, centro, zoom, aspecto=TAM[0] / TAM[1]):
    """Caja 9:16 dentro de la foto, centrada (lo posible) en `centro`, achicada por `zoom`."""
    W, H = tam_foto
    h = min(H, W / aspecto) / zoom
    w = h * aspecto
    x = min(max(centro[0] - w / 2, 0), W - w)
    y = min(max(centro[1] - h / 2, 0), H - h)
    return (x, y, x + w, y + h)


def camara(im, caja):
    return im.resize(TAM, Image.BICUBIC, box=caja)


def oscurecer(im, cuanto):
    return Image.blend(im, Image.new(im.mode, im.size, (0, 0, 0) if im.mode == "RGB" else (0, 0, 0, 255)), cuanto)


def degradado(alto_desde, opacidad, arriba=False):
    capa = Image.new("L", (1, TAM[1]), 0)
    for y in range(TAM[1]):
        t = (alto_desde - y) / alto_desde if arriba else (y - alto_desde) / (TAM[1] - alto_desde)
        capa.putpixel((0, y), round(opacidad * max(0.0, min(1.0, t))))
    return capa.resize(TAM)


def texto_capa(dibujar):
    capa = Image.new("RGBA", TAM, (0, 0, 0, 0))
    dibujar(ImageDraw.Draw(capa), capa)
    return capa


def con_opacidad(capa, op):
    if op >= 0.999:
        return capa
    c = capa.copy()
    c.putalpha(c.getchannel("A").point(lambda v: round(v * op)))
    return c


def sombra_texto(capa, radio=10, fuerza=170):
    """Sombra difusa detrás del texto blanco para que se lea sobre cualquier foto."""
    a = capa.getchannel("A").filter(ImageFilter.GaussianBlur(radio)).point(lambda v: min(255, v * fuerza // 100))
    s = Image.new("RGBA", TAM, (0, 0, 0, 0))
    s.putalpha(a)
    s.alpha_composite(capa)
    return s


# ---------- reel ----------

def frames_giro(info, color, cuadros=100):
    """Render 3D del producto girando (si hay blender). Devuelve lista de PNG o None."""
    from .reel import renderizar_cuadros
    if not shutil.which("blender") and not info.get("giro_dir"):
        return None
    carpeta = Path(tempfile.mkdtemp())
    try:
        renderizar_cuadros(info, color, 22, cuadros, carpeta)
    except Exception as e:  # sin render 3D se usa la foto de catálogo
        print(f"aviso: sin giro 3D ({e})")
        return None
    return [D.recortar(Image.open(f).convert("RGBA")) for f in sorted(carpeta.glob("f_*.png"))]


def generar(slug, salida, gancho, beneficios, clips=(), color=None, etiqueta=None, cta=None, usar_giro=True,
            reel_id=None, atmosfera=None):
    from . import edicion
    # edición del video (agente/edicion.py): transiciones, cámara, plantilla de textos, ritmo, orden y música
    # elegidos por la atmósfera, sin repetir la combinación ni el tema del reel anterior
    ed = edicion.elegir(atmosfera or edicion.atmosfera_por_fecha(), reel_id)
    ritmo = edicion.RITMO[ed["ritmo"]]
    mov = ed["movimiento"]
    print(f"edición: {edicion.clave(ed)} · música {ed['musica']}")
    info, uso, limpia, mascara, caja, ancla = capas_en_uso(slug)
    carpeta = RAIZ / "productos" / slug
    color = color or (info.get("en_uso") or {}).get("color") or (info.get("colores") or ["negro"])[0]
    marca = D.VERDE
    # la foto se trabaja a una escala en la que la ventana 9:16 con zoom 1 mide ~1,25x la salida
    esc = min(1.0, TAM[1] * 1.25 / uso.height)
    if esc < 1:
        nuevo = (round(uso.width * esc), round(uso.height * esc))
        uso, limpia, mascara = uso.resize(nuevo, Image.LANCZOS), limpia.resize(nuevo, Image.LANCZOS), \
            mascara.resize(nuevo, Image.LANCZOS)
        caja = tuple(v * esc for v in caja)
        ancla = (ancla[0] * esc, ancla[1] * esc)
    prod = uso.convert("RGBA")
    prod.putalpha(mascara)
    centro = ((caja[0] + caja[2]) / 2, (caja[1] + caja[3]) / 2)
    limpia_rgba = limpia.convert("RGBA")

    # fondos fijos para las escenas de detalle y CTA: la escena en uso desenfocada y oscura
    base = camara(uso, ventana(uso.size, centro, 1.0))
    fondo_suave = oscurecer(base.filter(ImageFilter.GaussianBlur(28)), 0.45).convert("RGBA")
    tinte = Image.new("RGBA", TAM, (*marca, 255))
    fondo_detalle = Image.blend(fondo_suave, tinte, 0.35)

    # --- textos (se dibujan una vez)
    d0 = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    f_g = D.ajustar_fuente(d0, gancho, 920, 420, 112, minimo=64, peso=800)
    plantilla = ed["textos"]
    y_g = {"banda": 720, "borde": 430, "caja": 560}.get(plantilla, 520)
    alto_g = D.alto_texto(d0, gancho, f_g, 920, 1.1)

    def dib_gancho(d, c):
        if plantilla == "banda":
            d.rectangle((0, y_g - 50, TAM[0], y_g + alto_g + 50), fill=(*marca, 225))
        elif plantilla == "caja":
            d.rounded_rectangle((50, y_g - 44, TAM[0] - 50, y_g + alto_g + 44), 44, fill=(0, 0, 0, 120))
        if plantilla == "borde":
            for k, lin in enumerate(D._lineas(d, D.limpiar(gancho), f_g, 920)):
                a = d.textlength(lin, font=f_g)
                d.text(((TAM[0] - a) / 2, y_g + k * D._alto_linea(f_g, 1.1)), lin, font=f_g, fill=D.BLANCO,
                       stroke_width=10, stroke_fill=marca)
        else:
            D.texto_bloque(d, (80, y_g), gancho, f_g, D.BLANCO, 920, 1.1, centrado=True)
    c_gancho = sombra_texto(texto_capa(dib_gancho))
    c_tag_gancho = texto_capa(lambda d, _: D.pastilla(d, (540, y_g - 120), etiqueta or "¿Te pasa?", D.fuente(40, 800),
                                                      (255, 255, 255), marca, centro=True))
    nombre = info["nombre"]
    f_n = D.ajustar_fuente(d0, nombre, 920, 220, 92, minimo=56, peso=800)
    alto_n = D.alto_texto(d0, nombre, f_n, 920, 1.1)
    y_n = 1640 - alto_n
    c_nombre = sombra_texto(texto_capa(lambda d, _: D.texto_bloque(d, (80, y_n), nombre, f_n, D.BLANCO, 920, 1.1,
                                                                  centrado=True)))
    c_tag_uso = texto_capa(lambda d, _: D.pastilla(d, (540, y_n - 110), "La solución", D.fuente(40, 800), marca,
                                                   D.BLANCO, centro=True))
    c_logo_chico = texto_capa(lambda d, c: c.alpha_composite(D.logo(170, blanco=True), (455, 90)))
    f_b = D.fuente(50, 700)
    c_ben = [texto_capa(lambda d, _, b=b, i=i: D.pastilla(d, (540, 1380 + i * 125), b, f_b,
                                                          D.BLANCO, marca, pad=(40, 22), centro=True))
             for i, b in enumerate(beneficios[:3])]
    c_titulo_det = sombra_texto(texto_capa(lambda d, _: D.texto_bloque(
        d, (80, 250), nombre, D.ajustar_fuente(d0, nombre, 920, 200, 80, minimo=52), D.BLANCO, 920, 1.1, centrado=True)))
    cta = cta or [D.CTA, D.USUARIO]
    from .preparar import CONFIG
    if (CONFIG.get("mercadolibre") or {}).get("auto_publicar"):
        cta = cta + ["También en Mercado Libre"]

    def dib_cta(d, c):
        c.alpha_composite(D.logo(420, blanco=True), (330, 520))
        y = 1080
        y = D.texto_bloque(d, (80, y), cta[0], D.ajustar_fuente(d, cta[0], 920, 200, 96, minimo=60), D.BLANCO, 920,
                           1.1, centrado=True)
        for linea in cta[1:]:
            y = D.pastilla(d, (540, y + 40), linea, D.fuente(48, 700), D.BLANCO, marca, pad=(40, 20), centro=True)
    c_cta = sombra_texto(texto_capa(dib_cta))

    # --- colores
    pngs = []
    for c in (info.get("colores_png") or info.get("colores") or [])[:6]:
        p = carpeta / "fotos" / "png" / f"{c}.png"
        if p.exists():
            pngs.append(D.recortar(Image.open(p).convert("RGBA")))
    hero_p = carpeta / "fotos" / "png" / f"{color}.png"
    hero = D.recortar(Image.open(hero_p if hero_p.exists() else carpeta / "fotos" / "png" / "hero.png").convert("RGBA"))
    giro = frames_giro(info, color) if usar_giro else None
    c_titulo_col = sombra_texto(texto_capa(lambda d, _: D.texto_bloque(d, (80, 240), "Elegí tu color",
                                                                      D.fuente(96, 800), D.BLANCO, 920, centrado=True)))

    def pegar_centrado(lienzo, png, cx, cy, ancho_max, alto_max, op=1.0):
        e = min(ancho_max / png.width, alto_max / png.height)
        p = png.resize((max(1, round(png.width * e)), max(1, round(png.height * e))), Image.LANCZOS)
        lienzo.alpha_composite(con_opacidad(p, op), (round(cx - p.width / 2), round(cy - p.height / 2)))

    # ---------- escenas: funciones t (segundos desde el inicio de la escena) -> imagen RGBA ----------
    def esc_gancho(t, dur):
        z = 1.22 - 0.14 * suave(t / dur)
        im = camara(limpia_rgba, ventana(limpia.size, ancla, z))
        im = oscurecer(im, 0.38)
        im.alpha_composite(con_opacidad(c_tag_gancho, aparece(t, 0.15)), (0, round(30 * (1 - aparece(t, 0.15)))))
        op = aparece(t, 0.35)
        dx, dy = {"banda": (round(-260 * (1 - op)), 0), "caja": (0, 0)}.get(plantilla, (0, round(40 * (1 - op))))
        im.alpha_composite(con_opacidad(c_gancho, op), (dx, dy))
        return im

    def esc_uso(t, dur):
        k = suave(t / dur)
        if mov == "pull_out":         # la cámara se aleja (el producto se aleja más lento que el fondo)
            zb, zp = 1.18 - 0.10 * k, 1.24 - 0.16 * k
        else:
            zb = 1.08 + 0.10 * k      # fondo
            zp = 1.08 + 0.16 * k      # producto: se acerca más rápido → paralaje
        cx = ancla[0]
        if mov == "paneo":
            cx += (k - 0.5) * 0.10 * limpia.size[0]
        elif mov == "ken_burns":
            cx += (k - 0.5) * 0.05 * limpia.size[0]
        vb = ventana(limpia.size, (cx, ancla[1] - (0.03 * limpia.size[1] * k if mov == "ken_burns" else 0)), zb)
        im = camara(limpia_rgba, vb)
        # la capa del producto se escala alrededor de su apoyo (el punto de contacto queda pegado al piso)
        ax, ay = (ancla[0] - vb[0]) / (vb[2] - vb[0]) * TAM[0], (ancla[1] - vb[1]) / (vb[3] - vb[1]) * TAM[1]
        f = zp / zb
        ancho_v = (vb[2] - vb[0]) / f
        alto_v = (vb[3] - vb[1]) / f
        vp = (ancla[0] - (ax / TAM[0]) * ancho_v, ancla[1] - (ay / TAM[1]) * alto_v)
        capa = prod.resize(TAM, Image.BICUBIC, box=(vp[0], vp[1], vp[0] + ancho_v, vp[1] + alto_v))
        op = aparece(t, 0.0, 0.6)  # el producto "aparece" en la escena
        im.alpha_composite(con_opacidad(capa, op))
        im = Image.composite(Image.new("RGBA", TAM, (0, 0, 0, 255)), im, degradado(1150, 170))
        im.alpha_composite(con_opacidad(c_logo_chico, aparece(t, 0.6)))
        o2 = aparece(t, 0.9)
        im.alpha_composite(con_opacidad(c_tag_uso, o2), (0, round(30 * (1 - o2))))
        o3 = aparece(t, 1.2)
        im.alpha_composite(con_opacidad(c_nombre, o3), (0, round(40 * (1 - o3))))
        if mov == "shake":  # cámara en mano: temblor leve (el producto se mueve con la foto, no se deforma)
            dx, dy = round(7 * math.sin(t * 11.0) + 3 * math.sin(t * 4.1)), round(6 * math.cos(t * 9.3))
            im = im.resize((TAM[0] + 24, TAM[1] + 42), Image.BICUBIC).crop(
                (12 + dx, 21 + dy, 12 + dx + TAM[0], 21 + dy + TAM[1]))
        return im

    def esc_detalle(t, dur):
        im = fondo_detalle.copy()
        if giro:
            png = giro[min(len(giro) - 1, int(t / dur * len(giro)))]
        else:
            png = hero
        flota = math.sin(t * 2.2) * 14
        e = 0.92 + 0.08 * suave(t / dur)
        pegar_centrado(im, png, 540, 830 + flota, 860 * e, 820 * e, aparece(t, 0.0, 0.5))
        im.alpha_composite(con_opacidad(c_titulo_det, aparece(t, 0.2)))
        for i, c in enumerate(c_ben):
            o = aparece(t, 0.6 + i * 1.1)
            im.alpha_composite(con_opacidad(c, o), (round(60 * (1 - o)), 0))
        return im

    def esc_colores(t, dur):
        im = fondo_detalle.copy()
        im.alpha_composite(con_opacidad(c_titulo_col, aparece(t, 0.0)))
        n = len(pngs)
        cols = 3 if n > 4 else 2
        filas = math.ceil(n / cols) or 1
        for i, p in enumerate(pngs):
            fx, fy = i % cols, i // cols
            cx = 540 + (fx - (cols - 1) / 2) * (980 / cols)
            cy = 960 + (fy - (filas - 1) / 2) * 470
            o = aparece(t, 0.15 + i * 0.18, 0.35)
            pegar_centrado(im, p, cx, cy + 40 * (1 - o), 980 / cols - 50, 420, o)
        return im

    def esc_cta(t, dur):
        im = fondo_suave.copy()
        o = aparece(t, 0.0)
        im.alpha_composite(con_opacidad(c_cta, o), (0, round(40 * (1 - o))))
        return im

    parte_a = [(esc_gancho, 3.2 * ritmo), (esc_uso, 5.8 * ritmo)]
    colores = [(esc_colores, 2.5 * ritmo)] if len(pngs) > 1 else []
    # orden del final: en los videos rápidos (gracioso, épico) primero los colores y después el detalle
    if ed["ritmo"] == "rapido":
        parte_b = colores + [(esc_detalle, 5.0 * ritmo)] + [(esc_cta, 3.0)]
    else:
        parte_b = [(esc_detalle, 5.0 * ritmo)] + colores + [(esc_cta, 3.0)]

    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        segmentos = [render_parte(parte_a, tmp / "a", ed, 0)]
        for i, c in enumerate(clips):
            segmentos.append(normalizar_clip(c, tmp / f"ia{i}.mp4"))
        segmentos.append(render_parte(parte_b, tmp / "b", ed, len(parte_a)))
        pista = edicion.MUSICA_DIR / f"{ed['musica']}.mp3"
        unir(segmentos, salida, tmp, pista)
    niveles = edicion.normalizar_audio(salida)
    escribir_credito(salida, pista)
    if reel_id:
        edicion.registrar(reel_id, ed)
    print(f"{slug}: {salida} ({duracion(salida):.1f} s, {salida.stat().st_size // 1024} KB, "
          f"{niveles['lufs']:.1f} LUFS, pico {niveles['pico']:.1f} dBTP)")
    return salida


def transicion_pil(prev, im, nombre, x):
    """Mezcla de la escena anterior (`prev`) con la nueva (`im`) en la transición `nombre`, x de 0 a 1."""
    if nombre == "corte":
        return im
    if nombre == "flash":  # a blanco y de blanco a la escena nueva
        blanco = Image.new(im.mode, im.size, (255, 255, 255, 255) if im.mode == "RGBA" else (255, 255, 255))
        return Image.blend(prev, blanco, x * 2) if x < 0.5 else Image.blend(blanco, im, (x - 0.5) * 2)
    if nombre == "zoom":  # la anterior se agranda mientras se funde
        e = 1 + 0.18 * x
        w, h = round(TAM[0] * e), round(TAM[1] * e)
        z = prev.resize((w, h), Image.BICUBIC).crop(((w - TAM[0]) // 2, (h - TAM[1]) // 2,
                                                     (w - TAM[0]) // 2 + TAM[0], (h - TAM[1]) // 2 + TAM[1]))
        return Image.blend(z, im, x)
    if nombre in ("whip", "deslizar"):  # whip: barrido lateral con desenfoque; deslizar: la nueva sube
        lienzo = prev.copy()
        if nombre == "whip":
            dx = round(TAM[0] * x)
            borr = lambda a: a.resize((TAM[0] // 12, TAM[1]), Image.BILINEAR).resize(TAM, Image.BILINEAR)  # noqa: E731
            lienzo.paste(borr(prev), (-dx, 0))
            lienzo.paste(borr(im) if x < 0.8 else im, (TAM[0] - dx, 0))
        else:
            lienzo.paste(im, (0, round(TAM[1] * (1 - x))))
        return lienzo
    return Image.blend(prev, im, x)  # fundido y match


def render_parte(escenas, carpeta, ed=None, n0=0):
    """Escenas encadenadas con las transiciones de la edición → mp4 sin audio."""
    from . import edicion
    carpeta.mkdir()
    total = sum(d for _, d in escenas)
    n = round(total * FPS)
    for i in range(n):
        t = i / FPS
        acum = 0
        for k, (f, dur) in enumerate(escenas):
            if t < acum + dur or k == len(escenas) - 1:
                im = f(t - acum, dur)
                # transición con la escena anterior al principio de esta
                nombre, _, dt = edicion.transicion(ed, n0 + k - 1) if ed else ("fundido", "fade", FUNDIDO)
                if k > 0 and t - acum < dt and nombre != "corte":
                    fa, da = escenas[k - 1]
                    prev = fa(da + (t - acum), da)
                    x = (t - acum) / dt
                    im = transicion_pil(prev, im, nombre, suave(x) if nombre not in ("whip",) else x)
                break
            acum += dur
        im.convert("RGB").save(carpeta / f"{i:04d}.jpg", quality=92)
    salida = carpeta.with_suffix(".mp4")
    ffmpeg(["-framerate", str(FPS), "-i", str(carpeta / "%04d.jpg"), "-c:v", "libx264", "-preset", "medium",
            "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), str(salida)])
    return salida


def normalizar_clip(clip, destino, max_seg=5.0):
    """Clip de IA → 1080x1920, 25 fps, sin audio, máx. 5 s."""
    ffmpeg(["-i", str(clip), "-t", str(max_seg), "-an", "-vf",
            f"scale={TAM[0]}:{TAM[1]}:force_original_aspect_ratio=increase,crop={TAM[0]}:{TAM[1]},fps={FPS}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", str(destino)])
    return destino


def unir(segmentos, salida, tmp, pista=None):
    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{s}'\n" for s in segmentos))
    video = tmp / "video.mp4"
    ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(video)])
    dur = duracion(video)
    # la música (elegida por la atmósfera) se repite si hace falta, con fade-in y fade-out; después loudnorm
    audio = ["-stream_loop", "-1", "-i", str(pista)] if pista else \
        ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    ffmpeg(["-i", str(video), *audio, "-map", "0:v", "-map", "1:a", "-t", f"{dur:.2f}",
            "-af", f"afade=t=in:d=0.4,afade=t=out:st={max(0, dur - 1.8):.2f}:d=1.8",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(salida)])


def escribir_credito(salida, pista=None):
    nota = salida.with_suffix(".musica.txt")
    if pista:
        c = yaml.safe_load((RAIZ / "assets" / "musica" / "creditos.yaml").read_text(encoding="utf-8"))[pista.stem]
        nota.write_text(f"🎵 Música: «{c['titulo']}» de {c['autor']}, {c['licencia']}\n", encoding="utf-8")


def ffmpeg(args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falló: {r.stderr[-800:]}")


def duracion(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--gancho", required=True)
    ap.add_argument("--beneficios", required=True, help="hasta 3, separados por |")
    ap.add_argument("--clips", default="", help="clips de IA ya revisados, separados por coma")
    ap.add_argument("--color")
    ap.add_argument("--etiqueta", help="pastilla arriba del gancho (por defecto: ¿Te pasa?)")
    ap.add_argument("--sin-giro", action="store_true", help="no renderizar el giro 3D (usa la foto de catálogo)")
    ap.add_argument("--reel", help="id del reel en el calendario (registra edición y música)")
    ap.add_argument("--atmosfera", help="navideno | gracioso | epico | tranquilo | tutorial")
    a = ap.parse_args()
    generar(a.slug, a.salida, a.gancho, [b.strip() for b in a.beneficios.split("|")],
            [c for c in a.clips.split(",") if c], a.color, a.etiqueta, usar_giro=not a.sin_giro,
            reel_id=a.reel, atmosfera=a.atmosfera)


if __name__ == "__main__":
    main()
