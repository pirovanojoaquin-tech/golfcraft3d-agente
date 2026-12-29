"""Plantillas visuales de la marca (carrusel 1080x1350 e historias 1080x1920).

Desde el 17/12/2026 (pedido del dueño: "siempre lo mismo, muy feo") el diseño cambia todos los días:
- **Paleta de temporada** (`config.yaml > temporadas`): según la fecha del post (Navidad y fiestas: rojo, verde,
  dorado y nieve; verano, etc.). El logo y el nombre de la marca no cambian.
- **Tema del día** (`elegir_tema`): estilo de portada (foto a sangre, tarjeta flotante, collage, arco, polaroid,
  revista), fondo (degradé, liso, rayas, puntos, luces), tipografía del título, marco y cierre. Dos días seguidos
  nunca comparten portada, colores, fondo ni tipografía. `planificar.py` guarda el tema usado en el calendario.
- La portada del feed **siempre es una foto del producto en uso**: la placa de solo texto con tildes ya no existe
  (`slide_info` ahora es una lista de beneficios con el producto al lado y solo va en el medio del carrusel).

Sin `aplicar(tema)` se usa el tema de marca (verde/crema de siempre): así lo usan reel.py y fotos_ml.py.
"""
import datetime as dt
import math
import random
import re
from pathlib import Path

import yaml
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "assets"
CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))

POST = (1080, 1350)
HISTORIA = (1080, 1920)
MARCA = CONFIG["marca"]["nombre"]


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


VERDE = _hex(CONFIG["marca"]["color_principal"])   # color principal de la marca (en Impronta es azul)
CREMA = _hex(CONFIG["marca"]["color_claro"])
TEXTO = _hex(CONFIG["marca"]["color_texto"])
BLANCO = (255, 255, 255)
USUARIO = CONFIG["marca"]["usuario"]
CTA = CONFIG["marca"]["cta"]


# ---------- Tipografías ----------
# Montserrat (de siempre) + Playfair/DM Serif (serif elegante), Oswald (condensada), Archivo Black (impacto)
# y Pacifico (manuscrita, solo títulos cortos). Todas con licencia OFL (assets/fonts/LICENCIAS.md).

_FUENTES = {
    "sans": ("Montserrat.ttf", True),
    "serif": ("PlayfairDisplay.ttf", True),
    "serif2": ("DMSerifDisplay-Regular.ttf", False),
    "condensada": ("Oswald.ttf", True),
    "impacto": ("ArchivoBlack-Regular.ttf", False),
    "script": ("Pacifico-Regular.ttf", False),
}


def fuente(tamanio, peso=700, familia="sans"):
    archivo, variable = _FUENTES.get(familia, _FUENTES["sans"])
    ruta = ASSETS / "fonts" / archivo
    if not ruta.exists():
        ruta, variable = ASSETS / "fonts" / "Montserrat.ttf", True
    f = ImageFont.truetype(str(ruta), tamanio)
    if variable:
        try:
            ejes = f.get_variation_axes()
            peso = max(ejes[0]["minimum"], min(ejes[0]["maximum"], peso))
            f.set_variation_by_axes([peso])
        except (OSError, IndexError, KeyError):
            pass
    return f


def logo(ancho, blanco=False):
    im = Image.open(ASSETS / ("logo-blanco.png" if blanco else "logo.png")).convert("RGBA")
    return im.resize((ancho, round(im.height * ancho / im.width)), Image.LANCZOS)


def cargar_foto(ruta):
    return ImageOps.exif_transpose(Image.open(ruta)).convert("RGB")


# ---------- Mascota (Carpi en GolfCraft3D; Impronta no tiene) ----------

MASCOTA = CONFIG["marca"].get("mascota") or {}


def mascota(expresion="contento", alto=None):
    """Recorte de la mascota (RGBA) o None si la marca no tiene o faltan los archivos."""
    if not MASCOTA:
        return None
    ruta = RAIZ / MASCOTA["recortes"] / f"{MASCOTA['nombre'].lower()}-{expresion}.png"
    if not ruta.exists():
        return None
    im = Image.open(ruta).convert("RGBA")
    if alto:
        im = im.resize((round(im.width * alto / im.height), alto), Image.LANCZOS)
    return im


def _pegar_mascota(lienzo, expresion, alto, x, abajo, espejo=False):
    """Mascota apoyada en `abajo` (y del borde inferior), con el borde izquierdo en x."""
    m = mascota(expresion, alto)
    if m is None:
        return None
    if espejo:
        m = ImageOps.mirror(m)
    sombra = Image.new("RGBA", m.size, (0, 0, 0, 0))
    sombra.putalpha(m.getchannel("A").point(lambda a: 90 if a > 40 else 0))
    lienzo.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(14)), (round(x) + 10, abajo - m.height + 8))
    lienzo.alpha_composite(m, (round(x), abajo - m.height))
    return m


# Poses de cuerpo entero (desde 18/12/2026, pedido del dueño: "Carpi tiene que estar más presente hasta volverse la
# identidad"): assets/mascota/poses/carpi-<pose>.png, generadas con la hoja de diseño (versión sin logo) y con el logo
# real pegado con mascota_logo.py. Todas miran/gesticulan hacia la DERECHA; espejo=True para que apunten a la izquierda.
POSES = {"presenta": "assets/mascota/poses/carpi-presenta.png", "senala": "assets/mascota/poses/carpi-senala.png",
         "parado": "assets/mascota/web/carpi-cuerpo.png", "tres-cuartos": "assets/mascota/web/carpi-tres-cuartos.png"}


def carpi(pose="presenta", alto=600, espejo=False):
    """Carpi de cuerpo entero (RGBA) o, si `pose` es una expresión (contento, pulgar...), el busto de la hoja."""
    ruta = RAIZ / POSES[pose] if pose in POSES else None
    if ruta is None or not ruta.exists():
        im = mascota(pose if pose not in POSES else "contento", alto)
    else:
        im = Image.open(ruta).convert("RGBA")
        im = im.crop(im.getbbox())
        im = im.resize((round(im.width * alto / im.height), alto), Image.LANCZOS)
    if im is not None and espejo:
        im = ImageOps.mirror(im)
    return im


def pegar_carpi(lienzo, pose, alto, x, abajo, espejo=False, sombra=True):
    """Pega a Carpi con los pies (o el borde de abajo) en `abajo` y el borde izquierdo en x. Devuelve su caja."""
    m = carpi(pose, alto, espejo)
    if m is None:
        return None
    pos = (round(x), round(abajo - m.height))
    if sombra:
        s_ = Image.new("RGBA", m.size, (0, 0, 0, 0))
        s_.putalpha(m.getchannel("A").point(lambda a: 85 if a > 40 else 0))
        lienzo.alpha_composite(s_.filter(ImageFilter.GaussianBlur(16)), (pos[0] + 12, pos[1] + 10))
    lienzo.alpha_composite(m, pos)
    return (pos[0], pos[1], pos[0] + m.width, pos[1] + m.height)


def globo(lienzo, caja, texto, punta, tam=40, fondo_=(255, 255, 255), color=(30, 36, 34)):
    """Globo de diálogo blanco con el texto, y la colita hacia `punta` (x, y)."""
    d = ImageDraw.Draw(lienzo)
    x0, y0, x1, y1 = caja
    f = ajustar_fuente(d, texto, x1 - x0 - 70, y1 - y0 - 50, tam, minimo=26, peso=700, interlineado=1.2)
    alto = alto_texto(d, texto, f, x1 - x0 - 70, 1.2)
    y1 = y0 + alto + 56
    sombra_ = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra_).rounded_rectangle((x0 + 6, y0 + 10, x1 + 6, y1 + 10), radius=36, fill=(0, 0, 0, 70))
    lienzo.alpha_composite(sombra_.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(lienzo)
    d.rounded_rectangle((x0, y0, x1, y1), radius=36, fill=fondo_)
    bx = min(max(punta[0], x0 + 60), x1 - 60)
    by = y1 - 2 if punta[1] > y1 else y0 + 2
    d.polygon([(bx - 26, by), (bx + 26, by), punta], fill=fondo_)
    texto_bloque(d, (x0 + 35, y0 + 28), texto, f, color, x1 - x0 - 70, 1.2, centrado=True)
    return (x0, y0, x1, y1)


# ---------- Paletas de temporada y tema del día ----------

def _mmdd(fecha):
    return fecha.strftime("%m-%d")


def temporada(fecha=None):
    """Temporada de config.yaml que contiene la fecha (los rangos pueden cruzar el año: 12-01 a 01-06)."""
    fecha = fecha or dt.date.today()
    if isinstance(fecha, str):
        fecha = dt.date.fromisoformat(fecha)
    hoy = _mmdd(fecha)
    for t in CONFIG.get("temporadas", []):
        desde, hasta = t["desde"], t["hasta"]
        dentro = desde <= hoy <= hasta if desde <= hasta else (hoy >= desde or hoy <= hasta)
        if dentro:
            return t
    return None


def _combos(temp):
    """Combinaciones (fondo, texto, acento) de la temporada, más las de la marca."""
    marca = [{"nombre": "marca", "fondo": VERDE, "texto": BLANCO, "acento": CREMA},
             {"nombre": "marca-claro", "fondo": CREMA, "texto": VERDE, "acento": VERDE}]
    if not temp:
        return marca
    col = {k: _hex(v) for k, v in temp["colores"].items()}
    col.update({"marca": VERDE, "crema": CREMA, "blanco": BLANCO})
    return [{"nombre": "-".join(c), "fondo": col[c[0]], "texto": col[c[1]], "acento": col[c[2]]}
            for c in temp["combos"]]


def _claro(c):
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) > 150


PORTADAS = ["sangre", "tarjeta", "collage", "arco", "polaroid", "revista"]
FONDOS = ["radial", "liso", "rayas", "puntos", "luces"]
TITULOS = ["sans", "serif", "condensada", "impacto", "serif2"]
CIERRES = ["centro", "dividido", "cinta"]


def tema_marca():
    return {"nombre": "marca", "temporada": None, "portada": "sangre", "fondo": "radial", "titulo": "sans",
            "cierre": "centro", "combo": 0, "claro": 1}


def elegir_tema(fecha, anteriores=(), pesos=None, forzar=None):
    """Tema visual del día. `anteriores`: temas de los días previos (el último es el de ayer).

    Nunca repite con el día anterior la portada, la combinación de colores, el fondo, la tipografía ni el cierre,
    y evita las portadas de los últimos 4 días. Es determinístico por fecha (rehacer un plan da lo mismo).
    `pesos` (aprendizaje automático, `contenido/aprendizajes.json > pesos > post`): {dimension: {valor: peso}} con
    dimension = plantilla | fondo | titulo | colores; entre las opciones permitidas elige más seguido las que rinden
    mejor (nunca descarta ninguna). `forzar`: {portada|fondo|titulo: valor} de la prueba A/B del día; se respeta
    solo si no repite lo de ayer.
    """
    pesos = pesos or {}
    clave_peso = {"portada": "plantilla", "fondo": "fondo", "titulo": "titulo", "cierre": "cierre"}
    fecha = fecha if isinstance(fecha, dt.date) else dt.date.fromisoformat(str(fecha))
    temp = temporada(fecha)
    combos = _combos(temp)
    rnd = random.Random(fecha.isoformat() + MARCA)
    ayer = anteriores[-1] if anteriores else {}
    recientes = [a.get("portada") for a in anteriores[-4:]]

    def elegir(opciones, clave, evitar=()):
        if forzar and forzar.get(clave) in opciones and forzar[clave] != ayer.get(clave):
            return forzar[clave]
        libres = [o for o in opciones if o != ayer.get(clave) and o not in evitar] or \
                 [o for o in opciones if o != ayer.get(clave)] or list(opciones)
        p = pesos.get(clave_peso.get(clave, clave)) or {}
        if clave == "combo" and pesos.get("colores"):
            p = {i: pesos["colores"].get(combos[i]["nombre"], 1.0) for i in libres}
        if p:
            return rnd.choices(libres, weights=[float(p.get(o, 1.0)) for o in libres])[0]
        return rnd.choice(libres)

    oscuros = [i for i, c in enumerate(combos) if not _claro(c["fondo"])]
    claros = [i for i, c in enumerate(combos) if _claro(c["fondo"])]
    combo = elegir(oscuros or list(range(len(combos))), "combo")
    tema = {
        "nombre": "", "temporada": temp["nombre"] if temp else None,
        "portada": elegir(PORTADAS, "portada", recientes),
        "fondo": elegir(FONDOS, "fondo"),
        "titulo": elegir(TITULOS, "titulo"),
        "cierre": elegir(CIERRES, "cierre"),
        "combo": combo,
        "claro": elegir(claros, "claro") if claros else combo,
    }
    tema["nombre"] = f"{tema['portada']}·{combos[combo]['nombre']}·{tema['fondo']}·{tema['titulo']}"
    return tema


TEMA = tema_marca()
_TEMP = None
_COMBOS = _combos(None)


def aplicar(tema, fecha=None):
    """Activa un tema (lo usan todas las plantillas hasta el próximo `aplicar`)."""
    global TEMA, _TEMP, _COMBOS
    TEMA = dict(tema_marca(), **(tema or {}))
    _TEMP = temporada(fecha) if fecha else None
    if TEMA.get("temporada") and not _TEMP:
        _TEMP = next((t for t in CONFIG.get("temporadas", []) if t["nombre"] == TEMA["temporada"]), None)
    _COMBOS = _combos(_TEMP)
    TEMA["combo"] = min(TEMA["combo"], len(_COMBOS) - 1)
    TEMA["claro"] = min(TEMA["claro"], len(_COMBOS) - 1)


def combo(tono=None):
    """Colores para un tono: "verde"/"oscuro" = combinación principal del día, "crema"/"claro" = la clara."""
    return _COMBOS[TEMA["claro"] if tono in ("crema", "claro") else TEMA["combo"]]


def _suave(c, fondo, t=0.25):
    return tuple(round(c[i] + (fondo[i] - c[i]) * t) for i in range(3))


def fuente_titulo(tamanio, texto=""):
    fam = TEMA.get("titulo", "sans")
    if fam == "script" and len(limpiar(texto)) > 26:
        fam = "serif"
    peso = {"sans": 800, "serif": 800, "condensada": 700}.get(fam, 400)
    f = fuente(tamanio, peso, fam)
    return f


def _titulo_txt(texto):
    """Las tipografías condensada e impacto van en mayúsculas."""
    return limpiar(texto).upper() if TEMA.get("titulo") in ("condensada", "impacto") else texto


# ---------- Utilidades de texto ----------

def _borde_suave(foto, y, hacia):
    """True si cerca del borde la foto casi no cambia (fondo de estudio): se puede estirar sin que se note."""
    a = foto.crop((0, y, foto.width, y + 1)).resize((32, 1)).getdata()
    b = foto.crop((0, y + hacia * 8, foto.width, y + hacia * 8 + 1)).resize((32, 1)).getdata()
    return max(abs(p[i] - q[i]) for p, q in zip(a, b) for i in range(3)) < 14


def encajar(foto, tamanio):
    """Mete la foto entera en `tamanio` (si sobra, estira el fondo liso o rellena con la foto desenfocada)."""
    w, h = tamanio
    escala = min(w / foto.width, h / foto.height)
    chica = foto.resize((round(foto.width * escala), round(foto.height * escala)), Image.LANCZOS)
    x0, y0 = (w - chica.width) // 2, (h - chica.height) // 2
    alto_abajo = h - y0 - chica.height
    if chica.width == w and y0 > 0 and _borde_suave(chica, 0, 1) and _borde_suave(chica, chica.height - 1, -1):
        fondo_ = Image.new("RGB", tamanio)
        fondo_.paste(chica.crop((0, 0, w, 1)).resize((w, y0)), (0, 0))
        fondo_.paste(chica.crop((0, chica.height - 1, w, chica.height)).resize((w, alto_abajo)), (0, y0 + chica.height))
    else:
        fondo_ = ImageOps.fit(foto, tamanio, Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
        fondo_ = Image.blend(fondo_, Image.new("RGB", tamanio, (0, 0, 0)), 0.15)
    fondo_.paste(chica, (x0, y0))
    return fondo_


FOCO = {"valor": (0.5, 0.5)}   # dónde está el producto en la foto en uso (lo fija planificar.py)


def llenar(foto, tamanio, foco=None):
    """Recorta la foto para llenar `tamanio` (sin franjas), centrada en `foco` (por defecto, el producto)."""
    return ImageOps.fit(foto, tamanio, Image.LANCZOS, centering=foco or FOCO["valor"])


_EMOJIS = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")


def limpiar(texto):
    """Quita emojis: las tipografías no los tienen y saldrían como cuadraditos (en el caption sí van)."""
    return re.sub(r"[ \t]{2,}", " ", _EMOJIS.sub("", str(texto))).strip()


def _lineas(draw, texto, f, ancho_max):
    texto = limpiar(texto)
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split():
            prueba = f"{actual} {palabra}".strip()
            if draw.textlength(prueba, font=f) <= ancho_max:
                actual = prueba
            else:
                if actual:
                    lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def _alto_linea(f, interlineado):
    """Alto de línea: las tipografías con letras más altas que Montserrat (Playfair, Pacifico) piden más aire."""
    asc, desc = f.getmetrics()
    return round(f.size * interlineado * max(1.0, (asc + desc) / (1.22 * f.size)))


def texto_bloque(draw, xy, texto, f, color, ancho_max, interlineado=1.2, centrado=False, derecha=False):
    """Dibuja texto con salto de línea automático. Devuelve la y final."""
    x, y = xy
    alto = _alto_linea(f, interlineado)
    for linea in _lineas(draw, texto, f, ancho_max):
        ancho = draw.textlength(linea, font=f)
        dx = (ancho_max - ancho) / 2 if centrado else (ancho_max - ancho if derecha else 0)
        draw.text((x + dx, y), linea, font=f, fill=color)
        y += alto
    return y


def alto_texto(draw, texto, f, ancho_max, interlineado=1.2):
    return len(_lineas(draw, texto, f, ancho_max)) * _alto_linea(f, interlineado)


def ajustar_fuente(draw, texto, ancho_max, alto_max, inicial, minimo=40, peso=800, interlineado=1.15, familia="sans"):
    """Achica la fuente hasta que el texto entre en la caja."""
    tam = inicial
    while tam > minimo:
        f = fuente(tam, peso, familia)
        if len(_lineas(draw, texto, f, ancho_max)) * tam * interlineado <= alto_max:
            return f
        tam -= 4
    return fuente(minimo, peso, familia)


def ajustar_titulo(draw, texto, ancho_max, alto_max, inicial, minimo=44, interlineado=1.1):
    """Como ajustar_fuente, con la tipografía de títulos del tema del día."""
    tam = inicial
    while tam > minimo:
        f = fuente_titulo(tam, texto)
        # también de ancho: una palabra larga no se parte, así que tiene que entrar entera
        if (alto_texto(draw, texto, f, ancho_max, interlineado) <= alto_max
                and all(draw.textlength(p, font=f) <= ancho_max for p in limpiar(texto).split())):
            return f
        tam -= 4
    return fuente_titulo(minimo, texto)


def pastilla(draw, xy, texto, f, fondo_, color, pad=(28, 14), centro=False):
    x, y = xy
    texto = limpiar(texto)
    w = draw.textlength(texto, font=f) + pad[0] * 2
    h = f.size + pad[1] * 2
    if centro:
        x -= w / 2
    draw.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=fondo_)
    draw.text((x + pad[0], y + pad[1] - f.size * 0.08), texto, font=f, fill=color)
    return y + h


def _degradado(im, desde, color=(0, 0, 0), opacidad=220, hacia="abajo"):
    """Degradé de `color` desde la fila `desde` hasta el borde (abajo o arriba)."""
    w, h = im.size
    capa = Image.new("L", (1, h), 0)
    for y in range(h):
        if hacia == "abajo" and y >= desde:
            capa.putpixel((0, y), round(opacidad * ((y - desde) / (h - desde)) ** 0.8))
        elif hacia == "arriba" and y <= desde:
            capa.putpixel((0, y), round(opacidad * ((desde - y) / desde) ** 0.8))
    capa = capa.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), color), im.convert("RGB"), capa)


def _degradado_inferior(im, desde, opacidad=210):
    return _degradado(im, desde, (0, 0, 0), opacidad)


def _sombra(lienzo, caja, radio=40, desenfoque=30, opacidad=110, desplazamiento=(0, 18)):
    x0, y0, x1, y1 = caja
    capa = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle((x0 + desplazamiento[0], y0 + desplazamiento[1],
                                            x1 + desplazamiento[0], y1 + desplazamiento[1]),
                                           radius=radio, fill=(0, 0, 0, opacidad))
    lienzo.alpha_composite(capa.filter(ImageFilter.GaussianBlur(desenfoque)))


def _mascara_redondeada(tamanio, radio):
    m = Image.new("L", tamanio, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, tamanio[0] - 1, tamanio[1] - 1), radius=radio, fill=255)
    return m


def _mascara_arco(tamanio):
    w, h = tamanio
    m = Image.new("L", tamanio, 0)
    d = ImageDraw.Draw(m)
    d.ellipse((0, 0, w - 1, w - 1), fill=255)
    d.rectangle((0, w // 2, w - 1, h - 1), fill=255)
    return m


def _marca_chica(im, x, y, color, ancho_logo=70, derecha=False):
    """Logo + nombre de la marca (la identidad no cambia con el tema)."""
    l = logo(ancho_logo, blanco=_claro(color))  # texto claro => logo blanco
    d = ImageDraw.Draw(im)
    f = fuente(32, 800)
    ancho = l.width + 16 + d.textlength(MARCA, font=f)
    if derecha:
        x = x - ancho
    if _claro(color):  # sobre algo blanco (una pelota) el logo desaparecía (19/1): va con una placa oscura detrás
        zona = [round(v) for v in (x - 18, y - 12, x + ancho + 22, y + l.height + 12)]
        h = im.convert("L").crop(zona).histogram()
        if sum(h[190:]) > 0.12 * sum(h):
            placa = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(placa).rounded_rectangle(zona, (zona[3] - zona[1]) // 2, fill=(8, 40, 30, 200))
            im.paste(Image.alpha_composite(im.convert("RGBA"), placa).convert(im.mode))
    im.alpha_composite(l, (round(x), round(y))) if im.mode == "RGBA" else im.paste(l, (round(x), round(y)), l)
    d.text((x + l.width + 16, y + l.height / 2), MARCA, font=f, fill=color, anchor="lm")


# ---------- Fondos y adornos de temporada ----------

def _adornos(im, intensidad=1.0, zona=None):
    """Nieve (fiestas), destellos o sol, según la temporada. `zona`: caja donde dibujar (por defecto todo)."""
    tipo = TEMA.get("adorno") or (_TEMP or {}).get("adorno")   # el plan puede cambiarlo: `estilo: {adorno: sol}`
    if not tipo:
        return im
    w, h = im.size
    x0, y0, x1, y1 = zona or (0, 0, w, h)
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    rnd = random.Random(f"{w}{h}{TEMA.get('nombre')}")
    if tipo == "nieve":
        for _ in range(int(90 * intensidad)):
            x, y, r = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.choice([3, 4, 5, 6, 8, 10])
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(70, 170)))
        for _ in range(int(7 * intensidad)):
            _copo(d, rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.choice([18, 24, 30]), (255, 255, 255, 120))
        capa = capa.filter(ImageFilter.GaussianBlur(0.8))
    elif tipo == "sol":
        for _ in range(int(40 * intensidad)):
            x, y, r = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.choice([6, 10, 16, 26])
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 236, 170, rnd.randint(30, 80)))
        capa = capa.filter(ImageFilter.GaussianBlur(4))
    elif tipo == "hojas":
        for _ in range(int(30 * intensidad)):
            x, y, r = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.choice([8, 12, 18])
            d.ellipse((x - r, y - r * 0.5, x + r, y + r * 0.5), fill=(230, 150, 60, rnd.randint(40, 90)))
    out = im.convert("RGBA")
    out.alpha_composite(capa)
    return out


def _copo(d, x, y, r, color, ancho=3):
    for k in range(6):
        a = math.pi / 3 * k
        x1, y1 = x + r * math.cos(a), y + r * math.sin(a)
        d.line((x, y, x1, y1), fill=color, width=ancho)
        for t in (0.55,):
            bx, by = x + r * t * math.cos(a), y + r * t * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.pi / 4
                d.line((bx, by, bx + r * 0.3 * math.cos(b), by + r * 0.3 * math.sin(b)), fill=color, width=ancho)


def _fondo_base(tamanio, color, estilo):
    w, h = tamanio
    claro = tuple(min(255, round(c * 1.22 + 14)) for c in color)
    oscuro = tuple(round(c * 0.62) for c in color)
    if estilo in ("radial", "luces"):
        chico = Image.new("RGB", (w // 8, h // 8))
        cx, cy = chico.width / 2, chico.height * 0.42
        rmax = (chico.width ** 2 + chico.height ** 2) ** 0.5 / 1.6
        px = chico.load()
        for y in range(chico.height):
            for x in range(chico.width):
                t = min(1.0, ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / rmax)
                px[x, y] = tuple(round(claro[i] + (oscuro[i] - claro[i]) * t) for i in range(3))
        im = chico.resize(tamanio, Image.BICUBIC).convert("RGBA")
    else:
        im = Image.new("RGBA", tamanio, color + (255,))
    capa = Image.new("RGBA", tamanio, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    tinta = (255, 255, 255, 16) if not _claro(color) else (0, 0, 0, 12)
    if estilo == "rayas":
        for x in range(-h, w + h, 70):
            d.polygon([(x, 0), (x + 30, 0), (x + 30 + h, h), (x + h, h)], fill=tinta)
    elif estilo == "puntos":
        paso = 46
        for j, y in enumerate(range(-paso, h + paso, paso)):
            for x in range(-paso + (paso // 2 if j % 2 else 0), w + paso, paso):
                d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=tinta)
    elif estilo == "luces":
        rnd = random.Random(f"luces{w}{h}")
        acento = combo()["acento"]
        for _ in range(26):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(30, 110)
            d.ellipse((x - r, y - r, x + r, y + r), fill=acento + (rnd.randint(18, 45),))
        capa = capa.filter(ImageFilter.GaussianBlur(18))
    im.alpha_composite(capa)
    return im


def fondo(tamanio, tono="verde"):
    """Fondo del tema del día ("verde"/"oscuro" = color principal; "crema"/"claro" = el claro), con adornos."""
    c = combo(tono)
    im = _fondo_base(tamanio, c["fondo"], TEMA.get("fondo", "radial"))
    if not _claro(c["fondo"]):
        im = _adornos(im, 0.8)
    return im


# ---------- Producto sin fondo ----------

VERDE_CLARO = (12, 128, 82)
VERDE_OSCURO = (1, 52, 35)
CREMA_CLARO = (252, 249, 242)
CREMA_OSCURO = (232, 224, 208)
CLAROS = {"blanco", "amarillo", "cian", "piel", "gris", "crema", "dorado"}


def tono_para(color):
    """Fondo que contrasta con el color del producto: productos claros sobre el color del día, oscuros sobre el claro."""
    return "verde" if color in CLAROS else "crema"


def recortar(png):
    """Recorta el PNG transparente al contorno del producto (y su sombra)."""
    im = Image.open(png).convert("RGBA") if not isinstance(png, Image.Image) else png.copy()
    w, h = im.size
    borde = max(1, w // 12)
    mascara = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(mascara)
    for i in range(borde):
        d.rectangle((i, i, w - 1 - i, h - 1 - i), outline=round(255 * i / borde))
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mascara))
    caja = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    return im.crop(caja) if caja else im


def pegar(lienzo, png, caja, abajo=False):
    """Pega el producto escalado dentro de caja=(x, y, w, h), centrado (o apoyado abajo)."""
    prod = recortar(png)
    nucleo = prod.getchannel("A").point(lambda a: 255 if a > 150 else 0).getbbox() or (0, 0, *prod.size)
    nx, ny, nw, nh = nucleo[0], nucleo[1], nucleo[2] - nucleo[0], nucleo[3] - nucleo[1]
    x, y, w, h = caja
    esc = min(w / nw, h / nh)
    prod = prod.resize((max(1, round(prod.width * esc)), max(1, round(prod.height * esc))), Image.LANCZOS)
    px = x + (w - nw * esc) / 2 - nx * esc
    py = (y + h - nh * esc if abajo else y + (h - nh * esc) / 2) - ny * esc
    capa = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
    capa.paste(prod, (round(px), round(py)))
    lienzo.alpha_composite(capa)


def _colores_texto(tono):
    c = combo(tono)
    return c["texto"], _suave(c["texto"], c["fondo"], 0.22)


def sellos(d, y, textos, tono, ancho=1080):
    """Fila de sellos centrada (ej: IMPRESO EN 3D · 10 COLORES · A PEDIDO)."""
    f = fuente(28, 800)
    c = combo(tono)
    fondo_s, letra = c["acento"], c["fondo"]
    if abs(sum(fondo_s) - sum(letra)) < 150:
        fondo_s, letra = c["texto"], c["fondo"]
    anchos = [d.textlength(limpiar(t).upper(), font=f) + 52 for t in textos]
    x = (ancho - sum(anchos) - 16 * (len(textos) - 1)) / 2
    for t, a in zip(textos, anchos):
        pastilla(d, (x, y), t.upper(), f, fondo_s, letra, pad=(26, 14))
        x += a + 16


SELLOS = ["Impreso en 3D", "10 colores", "A pedido"]


def _etiqueta(d, xy, texto, tono="verde", centro=False, tam=30):
    c = combo(tono)
    fondo_e, letra = c["acento"], c["fondo"]
    if abs(sum(fondo_e) - sum(letra)) < 150:
        fondo_e, letra = c["texto"], c["fondo"]
    return pastilla(d, xy, limpiar(texto).upper(), fuente(tam, 800), fondo_e, letra, centro=centro)


# ---------- Portadas (siempre con la foto del producto en uso) ----------

def slide_portada(foto, titulo, subtitulo=None, etiqueta=None, extras=(), estilo=None, carpi_pose=None):
    """Portada del carrusel con el estilo del tema del día.

    foto: imagen en uso (PIL). extras: hasta 2 renders sin fondo (rutas PNG) o fotos para collage/tarjeta.
    carpi_pose: Carpi presentando el producto (presenta, senala...). Cada estilo le hace lugar sin tapar el producto
    ni el título (regla del dueño, 18/12/2026: Carpi en la portada de cada carrusel).
    """
    estilo = estilo or TEMA.get("portada", "sangre")
    fn = {"sangre": _portada_sangre, "tarjeta": _portada_tarjeta, "collage": _portada_collage,
          "arco": _portada_arco, "polaroid": _portada_polaroid, "revista": _portada_revista}[estilo]
    CARPI_PORTADA["pose"] = carpi_pose
    try:
        return fn(foto, titulo, subtitulo, etiqueta, list(extras)).convert("RGB")
    finally:
        CARPI_PORTADA["pose"] = None


CARPI_PORTADA = {"pose": None}


def _ancho_txt(normal, con_carpi):
    return con_carpi if CARPI_PORTADA["pose"] else normal


def _carpi_portada(im, alto, x, abajo, espejo):
    if CARPI_PORTADA["pose"]:
        pose = CARPI_PORTADA["pose"]
        return pegar_carpi(im, pose, alto, x if not espejo else x - carpi(pose, alto).width, abajo, espejo)
    return None


def _portada_sangre(foto, titulo, subtitulo, etiqueta, extras):
    """Foto a sangre con degradé del color del día. Si el producto está en la mitad de abajo de la foto,
    el texto va arriba (así nunca lo tapa)."""
    c = combo("verde")
    arriba = FOCO["valor"][1] > 0.55
    im = llenar(foto, POST).convert("RGBA")
    oscuro = tuple(round(v * 0.55) for v in c["fondo"])
    if arriba:
        im = _degradado(im, 620, oscuro, 235, "arriba").convert("RGBA")
    else:
        im = _degradado(im, 640, oscuro, 235).convert("RGBA")
        im = _degradado(im, 220, (0, 0, 0), 120, "arriba").convert("RGBA")
    if not arriba:
        _carpi_portada(im, 600, 1100, 1350 + 30, True)
    d = ImageDraw.Draw(im)
    f_sub = fuente(38, 500)
    titulo = _titulo_txt(titulo)
    W = _ancho_txt(960, 540)  # con Carpi: la mano llega a x≈610 y no puede tocar el título
    f_tit = ajustar_titulo(d, titulo, W, 330, 104)
    if arriba:
        _marca_chica(im, 60, 1350 - 110, BLANCO)
        if etiqueta:
            _etiqueta(d, (1020 - d.textlength(limpiar(etiqueta).upper(), font=fuente(30, 800)) - 56, 1350 - 100),
                      etiqueta)
        y = 70
    else:
        _marca_chica(im, 60, 52, BLANCO)
        if etiqueta:
            _etiqueta(d, (1020 - d.textlength(limpiar(etiqueta).upper(), font=fuente(30, 800)) - 56, 60), etiqueta)
        y_fin = 1350 - 80
        if subtitulo:
            y_fin -= alto_texto(d, subtitulo, f_sub, W, 1.25) + 14
        y = y_fin - alto_texto(d, titulo, f_tit, W, 1.08)
        d.rectangle((60, y - 34, 180, y - 26), fill=c["acento"])
    y = texto_bloque(d, (60, y), titulo, f_tit, BLANCO, W, 1.08)
    if subtitulo:
        y = texto_bloque(d, (60, y + 14), subtitulo, f_sub, (238, 238, 238), W, 1.25)
    if arriba:
        d.rectangle((60, y + 20, 180, y + 28), fill=c["acento"])
        # texto arriba: Carpi abajo a la derecha, sobre la foto
        _carpi_portada(im, 560, 1100, 1350 + 30, True)
    return im


def _portada_tarjeta(foto, titulo, subtitulo, etiqueta, extras):
    c = combo("verde")
    im = fondo(POST, "verde")
    d = ImageDraw.Draw(im)
    _marca_chica(im, 540 - 150, 50, c["texto"])
    caja = (70, 140, 1010, 900)
    _sombra(im, caja, 44)
    tarjeta = llenar(foto, (caja[2] - caja[0], caja[3] - caja[1]))
    im.paste(tarjeta, caja[:2], _mascara_redondeada(tarjeta.size, 44))
    if etiqueta:
        _etiqueta(d, (540 if not CARPI_PORTADA["pose"] else 360, caja[3] - 30), etiqueta, centro=True, tam=32)
    titulo = _titulo_txt(titulo)
    W, cen = (940, True) if not CARPI_PORTADA["pose"] else (540, False)  # con Carpi: la mano llega a x≈625
    f_tit = ajustar_titulo(d, titulo, W, 230, 92)
    y = texto_bloque(d, (70, 960), titulo, f_tit, c["texto"], W, 1.08, centrado=cen)
    if subtitulo:
        texto_bloque(d, (70, y + 10), subtitulo, fuente(36, 500), _suave(c["texto"], c["fondo"]), W, 1.25,
                     centrado=cen)
    _carpi_portada(im, 560, 1090, 1350 + 20, True)
    return im


def _portada_collage(foto, titulo, subtitulo, etiqueta, extras):
    c, cl = combo("verde"), combo("claro")
    im = Image.new("RGBA", POST, c["fondo"] + (255,))
    im = _adornos(im, 0.6)
    d = ImageDraw.Draw(im)
    gap = 14
    grande = (gap, gap, 690, 960)
    im.paste(llenar(foto, (grande[2] - grande[0], grande[3] - grande[1])), grande[:2],
             _mascara_redondeada((grande[2] - grande[0], grande[3] - grande[1]), 28))
    celdas = [(690 + gap, gap, 1080 - gap, 487 - gap // 2), (690 + gap, 487 + gap // 2, 1080 - gap, 960)]
    tonos = [cl["fondo"], c["acento"]]
    for n, caja in enumerate(celdas):
        tam = (caja[2] - caja[0], caja[3] - caja[1])
        celda = _fondo_base(tam, tonos[n], "radial")
        if n == 1 and CARPI_PORTADA["pose"]:
            m = carpi(CARPI_PORTADA["pose"], tam[1] + 60, espejo=True)
            celda.alpha_composite(m, ((tam[0] - m.width) // 2 + 30, tam[1] - m.height + 70))
        elif n < len(extras) and extras[n] and str(extras[n]).endswith(".jpg"):
            celda = llenar(cargar_foto(extras[n]), tam).convert("RGBA")
        elif n < len(extras) and extras[n]:
            pegar(celda, extras[n], (24, 24, tam[0] - 48, tam[1] - 48))
        else:
            celda = llenar(foto, tam).convert("RGBA")
        im.paste(celda.convert("RGB"), caja[:2], _mascara_redondeada(tam, 28))
    if etiqueta:
        _etiqueta(d, (40, 40), etiqueta)
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 960, 200, 88)
    y = texto_bloque(d, (60, 1000), titulo, f_tit, c["texto"], 960, 1.06)
    if subtitulo:
        texto_bloque(d, (60, y + 8), subtitulo, fuente(34, 500), _suave(c["texto"], c["fondo"]), 700, 1.25)
    _marca_chica(im, 1020, 1350 - 95, c["texto"], 56, derecha=True)
    return im


def _portada_arco(foto, titulo, subtitulo, etiqueta, extras):
    c = combo("verde")
    im = fondo(POST, "verde")
    d = ImageDraw.Draw(im)
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 960, 210, 86)
    y = texto_bloque(d, (60, 70), titulo, f_tit, c["texto"], 960, 1.06, centrado=True)
    if subtitulo:
        y = texto_bloque(d, (60, y + 6), subtitulo, fuente(34, 500), _suave(c["texto"], c["fondo"]), 960, 1.25,
                         centrado=True)
    top = max(y + 36, 300)
    ancho = 760
    alto = 1350 - 130 - top
    x0 = (1080 - ancho) // 2
    # el arco (semicírculo arriba) con un filete del color de acento
    borde = _mascara_arco((ancho + 24, alto + 24))
    im.paste(Image.new("RGB", borde.size, c["acento"]), (x0 - 12, top - 12), borde)
    im.paste(llenar(foto, (ancho, alto)), (x0, top), _mascara_arco((ancho, alto)))
    _carpi_portada(im, 540, -40, 1350 + 20, False)
    d = ImageDraw.Draw(im)
    if etiqueta:
        _etiqueta(d, (540 if not CARPI_PORTADA["pose"] else 700, top + alto - 40), etiqueta, centro=True, tam=32)
    _marca_chica(im, 540 - 150 if not CARPI_PORTADA["pose"] else 1020 - 300, 1350 - 95, c["texto"], 56)
    return im


def _portada_polaroid(foto, titulo, subtitulo, etiqueta, extras):
    c = combo("verde")
    im = fondo(POST, "verde")
    d = ImageDraw.Draw(im)
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 960, 220, 92)
    y = texto_bloque(d, (60, 60), titulo, f_tit, c["texto"], 960, 1.06, centrado=True)
    top = max(y + 30, 260)
    lado = min(760, 1350 - 260 - top)
    marco = Image.new("RGBA", (lado + 60, lado + 190), (252, 250, 245, 255))
    marco.paste(llenar(foto, (lado, lado)), (30, 30))
    dm = ImageDraw.Draw(marco)
    texto_pie = subtitulo or etiqueta or ""
    if texto_pie:
        f = fuente(46, 400, "script")
        if dm.textlength(limpiar(texto_pie), font=f) > lado:
            f = ajustar_fuente(dm, texto_pie, lado, 110, 42, 26, 600)
        texto_bloque(dm, (30, lado + 60), texto_pie, f, (60, 60, 60), lado, 1.15, centrado=True)
    angulo = -3.5 if hash(titulo) % 2 else 3.5
    rot = marco.rotate(angulo, resample=Image.BICUBIC, expand=True)
    sombra = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    sombra.putalpha(rot.getchannel("A").point(lambda a: 110 if a else 0))
    px = (1080 - rot.width) // 2
    im.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(22)), (px + 8, top + 22))
    im.alpha_composite(rot, (px, top))
    d = ImageDraw.Draw(im)
    if etiqueta and subtitulo:
        _etiqueta(d, (px + rot.width - 260, top - 10), etiqueta, tam=28)
    _marca_chica(im, 540 - 150 if not CARPI_PORTADA["pose"] else 60, 1350 - 80, c["texto"], 50)
    _carpi_portada(im, 500, 1110, 1350 + 20, True)
    return im


def _portada_revista(foto, titulo, subtitulo, etiqueta, extras):
    c = combo("verde")
    im = Image.new("RGBA", POST, c["fondo"] + (255,))
    alto_foto = 850
    im.paste(llenar(foto, (1080, alto_foto)), (0, 0))
    im = _adornos(im, 0.5, (0, alto_foto, 1080, 1350))
    d = ImageDraw.Draw(im)
    d.rectangle((0, alto_foto, 1080, alto_foto + 10), fill=c["acento"])
    _marca_chica(im, 60, 50, BLANCO)
    if etiqueta:
        _etiqueta(d, (60, alto_foto - 90), etiqueta)
    titulo = _titulo_txt(titulo)
    W = _ancho_txt(960, 560)  # con Carpi: la mano llega a x≈620
    f_tit = ajustar_titulo(d, titulo, W, 270, 110, minimo=50, interlineado=1.0)
    y = texto_bloque(d, (60, alto_foto + 46), titulo, f_tit, c["texto"], W, 1.0)
    if subtitulo:
        texto_bloque(d, (60, y + 30), subtitulo, fuente(34, 600), c["acento"] if not _claro(c["fondo"]) else
                     _suave(c["texto"], c["fondo"]), W, 1.25)
    _carpi_portada(im, 620, 1100, 1350 + 30, True)
    return im


def slide_foto(foto):
    """Foto suelta (en el medio del carrusel), con un marco fino del color del día."""
    c = combo("verde")
    im = Image.new("RGBA", POST, c["fondo"] + (255,))
    im.paste(llenar(foto, (1080 - 48, 1350 - 48)), (24, 24), _mascara_redondeada((1032, 1302), 30))
    return im.convert("RGB")


def slide_info(titulo, items, png=None):
    """Beneficios (en el medio del carrusel, nunca de portada): lista numerada y el producto al costado."""
    c = combo("claro")
    im = _fondo_base(POST, c["fondo"], TEMA.get("fondo", "radial"))
    d = ImageDraw.Draw(im)
    acento = combo("verde")["fondo"]
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 960, 250, 84)
    y = texto_bloque(d, (60, 90), titulo, f_tit, c["texto"], 960, 1.08)
    ancho_txt = 500 if png else 860
    f = fuente(48, 600)
    alto_items = sum(max(alto_texto(d, i, f, ancho_txt, 1.22), 84) + 50 for i in items[:4])
    y = max(y + 60, (1350 - alto_items) // 2 + 40)
    for n, item in enumerate(items[:4], 1):
        d.rounded_rectangle((60, y, 140, y + 80), radius=22, fill=acento)
        d.text((100, y + 40), str(n), font=fuente(44, 800), fill=combo("verde")["texto"], anchor="mm")
        y = max(texto_bloque(d, (170, y + 8), item, f, c["texto"], ancho_txt, 1.22), y + 84) + 44
    if png:
        pegar(im, png, (700, 380, 350, 780))
    _marca_chica(im, 60, 1350 - 100, c["texto"], 56)
    return im.convert("RGB")


def slide_cta(producto=None):
    """Cierre sin render (carruseles de varios productos)."""
    c = combo("verde")
    im = fondo(POST, "verde")
    d = ImageDraw.Draw(im)
    l = logo(300, blanco=not _claro(c["fondo"]))
    im.alpha_composite(l, ((1080 - l.width) // 2, 230))
    y = 230 + l.height + 90
    titulo = f"¿Querés {producto}?" if producto else "¿Lo querés?"
    y = texto_bloque(d, (70, y), titulo, ajustar_titulo(d, titulo, 940, 250, 84), c["texto"], 940, 1.1,
                     centrado=True) + 40
    y = _etiqueta(d, (540, y), CTA, centro=True, tam=46) + 60
    texto_bloque(d, (70, y), "Diseños únicos y personalizados\nImpreso en 3D", fuente(36, 500),
                 _suave(c["texto"], c["fondo"]), 940, 1.35, centrado=True)
    d.text((540, 1350 - 90), USUARIO, font=fuente(36, 700), fill=c["texto"], anchor="mm")
    return im.convert("RGB")


# ---------- Estilo catálogo (renders sin fondo) ----------

def slide_hero(png, titulo, subtitulo=None, etiqueta=None, tono="verde", sellos_txt=SELLOS):
    im = fondo(POST, tono)
    d = ImageDraw.Draw(im)
    c_tit, c_sub = _colores_texto(tono)
    _marca_chica(im, 60, 56, c_tit, 60)
    if etiqueta:
        f = fuente(30, 800)
        _etiqueta(d, (1020 - d.textlength(limpiar(etiqueta).upper(), font=f) - 56, 64), etiqueta, tono)
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 960, 230, 96)
    y = texto_bloque(d, (60, 180), titulo, f_tit, c_tit, 960, 1.05, centrado=True)
    if subtitulo:
        y = texto_bloque(d, (60, y + 16), subtitulo, fuente(38, 500), c_sub, 960, 1.25, centrado=True)
    pegar(im, png, (70, y + 30, 940, 1350 - 150 - (y + 30)))
    if sellos_txt:
        sellos(d, 1350 - 120, sellos_txt, tono)
    return im.convert("RGB")


def slide_colores(items, titulo="Elegí tu color"):
    """items: [(png, nombre_color), ...] hasta 6."""
    c = combo("claro")
    im = _fondo_base(POST, c["fondo"], TEMA.get("fondo", "radial"))
    d = ImageDraw.Draw(im)
    acento = combo("verde")["fondo"]
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 60), titulo, ajustar_titulo(d, titulo, 960, 110, 76), c["texto"], 960, 1.1, centrado=True)
    texto_bloque(d, (60, 170), "10 colores de PLA disponibles", fuente(34, 500), _suave(c["texto"], c["fondo"]), 960,
                 1.2, centrado=True)
    cols = 3
    cw, ch, gap, x0, y0 = 300, 440, 30, 60, 260
    for n, (png, nombre) in enumerate(items[:6]):
        cx, cy = x0 + (n % cols) * (cw + gap), y0 + (n // cols) * (ch + gap)
        tarjeta = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(tarjeta).rounded_rectangle((0, 0, cw, ch), radius=28, fill=(255, 255, 255, 235),
                                                  outline=acento + (255,) if n == 0 else None, width=5)
        im.alpha_composite(tarjeta, (cx, cy))
        pegar(im, png, (cx + 20, cy + 20, cw - 40, ch - 110))
        d.text((cx + cw / 2, cy + ch - 48), nombre.capitalize(), font=fuente(34, 700), fill=acento, anchor="mm")
    d.text((540, 1350 - 70), USUARIO, font=fuente(34, 700), fill=c["texto"], anchor="mm")
    return im.convert("RGB")


def slide_medidas(png, medidas, gramos, tono="crema", titulo="Medidas reales"):
    im = fondo(POST, tono)
    d = ImageDraw.Draw(im)
    c = combo(tono)
    c_tit, c_sub = _colores_texto(tono)
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 80), titulo, ajustar_titulo(d, titulo, 960, 110, 80), c_tit, 960, 1.1, centrado=True)
    pegar(im, png, (90, 220, 900, 760))
    datos = [("Largo", f"{medidas['largo']} mm"), ("Ancho", f"{medidas['ancho']} mm"),
             ("Alto", f"{medidas['alto']} mm"),
             ("Peso", f"{round(gramos)} g" if gramos >= 1 else f"{gramos:.1f} g".replace(".", ","))]
    cw, gap = 225, 20
    x = (1080 - (cw * 4 + gap * 3)) / 2
    caja_c = combo("verde")["fondo"] if _claro(c["fondo"]) else c["acento"]
    letra = combo("verde")["texto"] if _claro(c["fondo"]) else c["fondo"]
    for etiqueta, valor in datos:
        d.rounded_rectangle((x, 1030, x + cw, 1200), radius=24, fill=caja_c)
        d.text((x + cw / 2, 1080), etiqueta.upper(), font=fuente(26, 700), fill=letra, anchor="mm")
        d.text((x + cw / 2, 1140), valor, font=fuente(44, 800), fill=letra, anchor="mm")
        x += cw + gap
    d.text((540, 1350 - 70), "Medidas aproximadas · " + USUARIO, font=fuente(28, 600), fill=c_sub, anchor="mm")
    return im.convert("RGB")


def slide_pasos(titulo, pasos, png, tono="verde"):
    im = fondo(POST, tono)
    d = ImageDraw.Draw(im)
    c = combo(tono)
    c_tit, c_sub = _colores_texto(tono)
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 80), titulo, ajustar_titulo(d, titulo, 960, 200, 80), c_tit, 960, 1.1)
    y = 300
    for n, paso in enumerate(pasos[:3], 1):
        d.ellipse((60, y, 140, y + 80), fill=c["acento"])
        d.text((100, y + 40), str(n), font=fuente(48, 800), fill=c["fondo"], anchor="mm")
        y = max(texto_bloque(d, (170, y + 10), paso, fuente(42, 600), c_tit, 850, 1.25), y + 90) + 40
    pegar(im, png, (300, y, 740, 1350 - 80 - y), abajo=True)
    return im.convert("RGB")


def slide_cta_producto(png, producto=None, en_ml=False, foto=None, estilo=None):
    """Cierre del carrusel. en_ml: el producto ya se vende en Mercado Libre (link en la bio)."""
    estilo = estilo or TEMA.get("cierre", "centro")
    c = combo("verde")
    titulo = f"¿Querés {producto}?" if producto else "¿Lo querés?"
    if en_ml:
        boton, abajo = "Comprá en Mercado Libre", "Link en la bio · Personalizados por DM"
    else:
        boton, abajo = CTA, "Diseños únicos y personalizados · Impreso en 3D"

    def _boton(d, y):
        if en_ml:
            return pastilla(d, (540, y), boton, fuente(44, 800), (255, 230, 0), (45, 50, 119), pad=(44, 22),
                            centro=True)
        return _etiqueta(d, (540, y), boton, centro=True, tam=46)

    if estilo == "dividido" and foto is not None:
        im = Image.new("RGBA", POST, c["fondo"] + (255,))
        im.paste(llenar(foto, (1080, 700)), (0, 0))
        im = _adornos(im, 0.6, (0, 700, 1080, 1350))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 700, 1080, 708), fill=c["acento"])
        pegar_carpi(im, "presenta", 620, -50, 1350 + 30)
        d = ImageDraw.Draw(im)
        y = texto_bloque(d, (400, 770), titulo, ajustar_titulo(d, titulo, 640, 220, 76), c["texto"], 640, 1.08,
                         centrado=True) + 36
        y = (pastilla(d, (720, y), boton, fuente(36, 800), (255, 230, 0), (45, 50, 119), pad=(30, 18), centro=True)
             if en_ml else _etiqueta(d, (720, y), boton, centro=True, tam=38)) + 40
        texto_bloque(d, (400, y), abajo, fuente(28, 500), _suave(c["texto"], c["fondo"]), 640, 1.3, centrado=True)
        _marca_chica(im, 1020 - 260, 1350 - 90, c["texto"], 50)
        return im.convert("RGB")
    if estilo == "cinta":
        cl = combo("claro")
        im = _fondo_base(POST, cl["fondo"], TEMA.get("fondo", "radial"))
        d = ImageDraw.Draw(im)
        if foto is not None:
            caja = (90, 70, 990, 720)
            _sombra(im, caja, 34)
            tam = (caja[2] - caja[0], caja[3] - caja[1])
            im.paste(llenar(foto, tam), caja[:2], _mascara_redondeada(tam, 34))
        else:
            pegar(im, png, (140, 90, 800, 600))
        cinta = Image.new("RGBA", (1500, 330), c["fondo"] + (255,))
        cinta = _adornos(cinta, 0.4)
        dc = ImageDraw.Draw(cinta)
        f = ajustar_titulo(dc, titulo, 1000, 200, 80)
        texto_bloque(dc, (250, 165 - alto_texto(dc, titulo, f, 1000, 1.05) / 2), titulo, f, c["texto"], 1000, 1.05,
                     centrado=True)
        rot = cinta.rotate(-4, resample=Image.BICUBIC, expand=True)
        im.alpha_composite(rot, ((1080 - rot.width) // 2, 700))
        pegar_carpi(im, "senala", 470, 1080 - carpi("senala", 470).width + 40, 1350 + 30, espejo=True)
        d = ImageDraw.Draw(im)
        y = 1110
        y = pastilla(d, (420, y), boton, fuente(40, 800), (255, 230, 0), (45, 50, 119), pad=(36, 20), centro=True) \
            if en_ml else _etiqueta(d, (420, y), boton, centro=True, tam=40)
        texto_bloque(d, (60, y + 30), abajo, fuente(28, 500), _suave(cl["texto"], cl["fondo"]), 720, 1.3, centrado=True)
        return im.convert("RGB")
    im = fondo(POST, "verde")
    d = ImageDraw.Draw(im)
    if mascota("contento") is not None:
        # Carpi presenta el producto (en uso) desde abajo a la izquierda; el texto va a la derecha
        if foto is not None:
            caja = (110, 60, 970, 600)
            _sombra(im, caja, 34)
            tam = (caja[2] - caja[0], caja[3] - caja[1])
            im.paste(llenar(foto, tam), caja[:2], _mascara_redondeada(tam, 34))
            pegar_carpi(im, "presenta", 760, -60, 1350 + 40)
        else:
            pegar(im, png, (140, 70, 800, 520))
            _pegar_mascota(im, "contento", 540, -10, 1350)
        d = ImageDraw.Draw(im)
        y = texto_bloque(d, (470, 650), titulo, ajustar_titulo(d, titulo, 560, 260, 74), c["texto"], 560, 1.1,
                         centrado=True) + 36
        x_boton = 750
        y = (pastilla(d, (x_boton, y), boton, fuente(36, 800), (255, 230, 0), (45, 50, 119), pad=(34, 20), centro=True)
             if en_ml else _etiqueta(d, (x_boton, y), boton, centro=True, tam=38)) + 40
        y = texto_bloque(d, (470, y), abajo, fuente(28, 500), _suave(c["texto"], c["fondo"]), 560, 1.3, centrado=True)
        lema = MASCOTA.get("lema")
        if lema:
            texto_bloque(d, (470, max(y + 30, 1150)), f"\"{lema}\" — {MASCOTA['nombre']}", fuente(34, 400, "serif"),
                         c["acento"], 560, 1.25, centrado=True)
        return im.convert("RGB")
    pegar(im, png, (140, 110, 800, 560))
    y = texto_bloque(d, (70, 720), titulo, ajustar_titulo(d, titulo, 940, 220, 84), c["texto"], 940, 1.1,
                     centrado=True) + 40
    y = _boton(d, y) + 50
    texto_bloque(d, (70, y), abajo, fuente(32, 500), _suave(c["texto"], c["fondo"]), 940, 1.3, centrado=True)
    l = logo(70, blanco=not _claro(c["fondo"]))
    im.alpha_composite(l, ((1080 - l.width) // 2, 1350 - 120))
    return im.convert("RGB")


# ---------- Slides "en uso" (desde 18/12/2026, pedido del dueño) ----------
# Regla: el producto se muestra SIEMPRE en uso (fotos de agente/en_uso.py > tomas), nunca el render solo sobre un
# fondo liso; y Carpi aparece en la portada y en al menos un slide más de cada carrusel.

def slide_uso(foto, titulo=None, texto=None, etiqueta=None, carpi_dice=None, expresion="pulgar", pose=None, carpi_alto=560,
              marca=True):
    """Foto en uso a sangre con un título corto abajo. `carpi_dice`: Carpi (busto con `expresion`) abajo a la
    izquierda con un globo de diálogo. `pose`: Carpi de cuerpo entero abajo a la derecha, señalando la foto
    (`carpi_alto`: achicarlo cuando taparía el producto). `marca`: False saca el logo de arriba si pisa el producto."""
    c = combo("verde")
    im = llenar(foto, POST).convert("RGBA")
    oscuro = tuple(round(v * 0.5) for v in c["fondo"])
    if carpi_dice:
        im = _degradado(im, 1050, oscuro, 200).convert("RGBA")
        im = _degradado(im, 480 if titulo else 180, oscuro, 215 if titulo else 90, "arriba").convert("RGBA")
    else:
        im = _degradado(im, 900 if (titulo or texto) else 1100, oscuro, 230).convert("RGBA")
        im = _degradado(im, 180, (0, 0, 0), 90, "arriba").convert("RGBA")
    if marca:
        _marca_chica(im, 60, 50, BLANCO)
    d = ImageDraw.Draw(im)
    if etiqueta:
        _etiqueta(d, (1020 - d.textlength(limpiar(etiqueta).upper(), font=fuente(30, 800)) - 56, 58), etiqueta)
    x_txt, W = 60, 960
    if carpi_dice:
        caja = pegar_carpi(im, expresion, 400, -20, 1350 + 10)
        if caja:
            globo(im, (300, 960, 1020, 1120), carpi_dice, (caja[2] - 70, caja[1] + 120), 40)
        x_txt, W = 380, 640
        y_fin = 940
    elif pose:
        caja = pegar_carpi(im, pose, carpi_alto, 1080 - carpi(pose, carpi_alto).width + 30, 1350 + 30, espejo=True)
        W = 620
        y_fin = 1350 - 70
    else:
        y_fin = 1350 - 70
    d = ImageDraw.Draw(im)
    if titulo:
        titulo = _titulo_txt(titulo)
        f_tit = ajustar_titulo(d, titulo, W, 220, 84)
        f_txt = fuente(36, 500)
        alto = alto_texto(d, titulo, f_tit, W, 1.06) + (alto_texto(d, texto, f_txt, W, 1.25) + 14 if texto else 0)
        y = y_fin - alto
        if carpi_dice:   # con globo abajo, el título va arriba
            x_txt, W, y = 60, 960, 130
        y = texto_bloque(d, (x_txt, y), titulo, f_tit, BLANCO, W, 1.06)
        if texto:
            texto_bloque(d, (x_txt, y + 14), texto, f_txt, (236, 236, 236), W, 1.25)
    return im.convert("RGB")


def slide_pasos_foto(titulo, pasos, foto, carpi_dice=None):
    """Cómo se usa, con la foto en uso arriba y los pasos abajo (nada de render sobre fondo liso)."""
    c = combo("claro")
    im = _fondo_base(POST, c["fondo"], TEMA.get("fondo", "radial"))
    alto_foto = 700
    im.paste(llenar(foto, (1080, alto_foto)), (0, 0))
    im = _degradado(im, 260, (0, 0, 0), 150, "arriba").convert("RGBA")
    d = ImageDraw.Draw(im)
    acento = combo("verde")["fondo"]
    d.rectangle((0, alto_foto, 1080, alto_foto + 10), fill=combo("verde")["acento"])
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 56), titulo, ajustar_titulo(d, titulo, 960, 150, 84), BLANCO, 960, 1.05)
    y = alto_foto + 50
    W = 860 if not carpi_dice else 640
    f = ajustar_fuente(d, max(pasos, key=len), W, 120, 42, minimo=30, peso=600)
    for n, paso in enumerate(pasos[:3], 1):
        d.ellipse((60, y, 140, y + 80), fill=acento)
        d.text((100, y + 40), str(n), font=fuente(46, 800), fill=combo("verde")["texto"], anchor="mm")
        y = max(texto_bloque(d, (170, y + 14), paso, f, c["texto"], W, 1.2), y + 84) + 34
    if carpi_dice:
        caja = pegar_carpi(im, "pulgar", 330, 1080 - 300, 1350 + 10)
        if caja:
            globo(im, (640, alto_foto - 230, 1040, alto_foto - 60), carpi_dice, (caja[0] + 140, caja[1] + 10), 34)
    return im.convert("RGB")


def slide_colores_fotos(items, titulo="Elegí tu color", subtitulo="10 colores de PLA disponibles", foco=(0.5, 0.5),
                         apaisado=False, izquierda=False, grilla=False, otro="¿Otro color? Pedilo"):
    """Tabla de colores con el producto EN USO en cada color. items: [(foto PIL, nombre), ...] (hasta 6).
    `apaisado`: filas a lo ancho aunque la foto sea alta (producto ancho en una foto vertical).
    `izquierda`: con apaisado, el nombre va arriba a la izquierda en vez de a la derecha.
    `grilla`: 3 fotos casi cuadradas y Carpi en el cuarto lugar (producto que en columnas o filas sale cortado)."""
    c = combo("claro")
    im = _fondo_base(POST, c["fondo"], TEMA.get("fondo", "radial"))
    d = ImageDraw.Draw(im)
    acento = combo("verde")["fondo"]
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 60), titulo, ajustar_titulo(d, titulo, 960, 110, 76), c["texto"], 960, 1.1, centrado=True)
    texto_bloque(d, (60, 170), subtitulo, fuente(34, 500), _suave(c["texto"], c["fondo"]), 960, 1.2, centrado=True)
    n_ = min(len(items), 6)
    # hasta 3 colores: una fila apaisada por color (los productos largos entran enteros); más: grilla
    vertical = not apaisado and items and items[0][0].height > items[0][0].width   # producto alto (ej: colgado): columnas
    cols = (3 if vertical else 1) if n_ <= 3 else (2 if n_ == 4 else 3)
    grilla = grilla and n_ == 3
    cols = 2 if grilla else cols
    filas = (n_ + cols - 1) // cols
    gap = 24
    cw = (960 - gap * (cols - 1)) // cols
    ch = (1350 - 250 - 120 - gap * (filas - 1)) // filas
    for n, (foto, nombre) in enumerate(items[:6]):
        cx, cy = 60 + (n % cols) * (cw + gap), 250 + (n // cols) * (ch + gap)
        _sombra(im, (cx, cy, cx + cw, cy + ch), 26, 18, 70, (0, 10))
        tarjeta = llenar(foto, (cw, ch), foco)
        im.paste(tarjeta, (cx, cy), _mascara_redondeada((cw, ch), 26))
        d = ImageDraw.Draw(im)
        medio = d.textlength(nombre.capitalize(), font=fuente(32, 800)) / 2 + 28
        donde = (cx + cw / 2, cy + ch - 84)
        if cols == 1:   # a lo ancho: abajo a la izquierda; en `apaisado`, arriba a la derecha, lejos del producto
            arriba = cx + 24 + medio if izquierda else cx + cw - 24 - medio
            donde = (arriba, cy + 24) if apaisado else (cx + 40 + medio, cy + ch - 84)
        if grilla:
            donde = (cx + 20 + medio, cy + ch - 72)
        pastilla(d, donde, nombre.capitalize(), fuente(32, 800), acento,
                 combo("verde")["texto"], pad=(26, 12), centro=True)
    if grilla:
        cx, cy = 60 + cw + gap, 250 + ch + gap
        celda = Image.new("RGBA", (cw, ch), acento + (255,))
        pegar_carpi(celda, "presenta", 400, cw - carpi("presenta", 400).width + 40, ch + 20, espejo=True)
        texto_bloque(ImageDraw.Draw(celda), (34, 34), otro, fuente(40, 800), combo("verde")["texto"],
                     cw - 68, 1.1)
        im.paste(celda, (cx, cy), _mascara_redondeada((cw, ch), 26))
        d = ImageDraw.Draw(im)
    d.text((540, 1350 - 70), USUARIO, font=fuente(34, 700), fill=c["texto"], anchor="mm")
    return im.convert("RGB")


# ---------- Historias (1080x1920) ----------
# Zonas seguras: Instagram tapa ~250px arriba y ~300px abajo.

def historia_foto(foto, titulo, subtitulo=None, etiqueta=None, carpi_pose="senala", carpi_dice=None,
                  carpi_alto=520, carpi_lado="derecha", degradado=700, marca=True):
    """Historia con el producto en uso y Carpi señalándolo (o diciendo algo, con `carpi_dice`).
    `carpi_alto` y `carpi_lado`: para achicarlo o pasarlo a la izquierda cuando taparía el producto.
    `degradado`: desde qué altura se funde la foto con el color (bajarlo si el producto llega abajo).
    `marca`: False saca el logo de arriba cuando pisa el producto (el usuario ya figura en el botón)."""
    c = combo("verde")
    im = Image.new("RGBA", HISTORIA, c["fondo"] + (255,))
    im.paste(llenar(foto, (1080, 1250)), (0, 0))
    im = _degradado(im, degradado, c["fondo"], 255).convert("RGBA")
    im = _adornos(im, 0.5, (0, 1150, 1080, 1920))
    if carpi_dice:
        caja = pegar_carpi(im, "pulgar", 380, 1080 - 360, 1255)
        if caja:
            globo(im, (330, 320, 1010, 470), carpi_dice, (caja[0] + 160, caja[1] + 20), 40)
    elif carpi_pose:
        izq = carpi_lado == "izquierda"
        x = -40 if izq else 1080 - carpi(carpi_pose, carpi_alto).width + 40
        pegar_carpi(im, carpi_pose, carpi_alto, x, 1240, espejo=not izq)
    d = ImageDraw.Draw(im)
    if marca:
        _marca_chica(im, 70, 260, BLANCO, 80)
    if etiqueta:
        _etiqueta(d, (540, 1180), etiqueta, centro=True)
    titulo = _titulo_txt(titulo)
    y = texto_bloque(d, (80, 1270), titulo, ajustar_titulo(d, titulo, 920, 180, 84), c["texto"], 920, 1.06,
                     centrado=True)
    if subtitulo:
        y = texto_bloque(d, (80, y + 8), subtitulo, fuente(36, 500), _suave(c["texto"], c["fondo"]), 920, 1.25,
                         centrado=True)
    _etiqueta(d, (540, min(y + 30, 1920 - 300 - 80)), f"{CTA} → {USUARIO}", centro=True, tam=32)
    return im.convert("RGB")


def historia_combos(items, titulo="¿Cuál te gusta más?", subtitulo="Respondé con la letra", foco=(0.5, 0.5),
                    izquierda=False):
    """Votación: hasta 3 combinaciones de color, cada una con su letra. La API de Instagram no deja poner la encuesta,
    así que se vota respondiendo la historia. Todo entra entre las zonas que tapa Instagram."""
    c = combo("verde")
    im = _adornos(_fondo_base(HISTORIA, c["fondo"], "radial").convert("RGBA"), 0.5, (0, 0, 1080, 1920))
    d = ImageDraw.Draw(im)
    titulo = _titulo_txt(titulo)
    texto_bloque(d, (60, 260), titulo, ajustar_titulo(d, titulo, 960, 110, 84), c["texto"], 960, 1.1, centrado=True)
    y0, sol = 390, (244, 196, 0)
    grilla = len(items) >= 3 and items[0][0].height > items[0][0].width   # foto vertical: entra entera, con Carpi en el 4.º lugar
    cw, ch = (468, 570) if grilla else (960, 370)
    for n, (foto, nombre) in enumerate(items[:3]):
        x, y = (60 + (n % 2) * (cw + 24), y0 + (n // 2) * (ch + 24)) if grilla else (60, y0 + n * (ch + 24))
        im.paste(llenar(foto, (cw, ch), foco), (x, y), _mascara_redondeada((cw, ch), 30))
        d = ImageDraw.Draw(im)
        d.ellipse((x + 24, y + 24, x + 128, y + 128), fill=sol)
        d.text((x + 76, y + 76), "ABC"[n], font=fuente(60, 800), fill=c["fondo"], anchor="mm")
        medio = d.textlength(nombre, font=fuente(34, 800)) / 2   # abajo, o al lado de la letra si abajo tapa el producto
        al_lado = izquierda and not grilla
        pastilla(d, (x + 170 + medio, y + 44) if al_lado else (x + 50 + medio, y + ch - 80), nombre, fuente(34, 800),
                 c["fondo"], c["texto"], pad=(26, 12), centro=True)
    if grilla:
        pegar_carpi(im, "presenta", 540, 1080 - carpi("presenta", 540).width + 10, y0 + 2 * ch + 24, espejo=True)
        d = ImageDraw.Draw(im)
    texto_bloque(d, (60, 1575), subtitulo, fuente(46, 700), sol, 960, 1.2, centrado=True)
    return im.convert("RGB")


def historia_texto(titulo, texto, etiqueta=None, expresion=None):
    c = combo("verde")
    im = fondo(HISTORIA, "verde")
    d = ImageDraw.Draw(im)
    expresion = expresion or ("contento", "tranquilo", "pulgar", "sorprendido")[len(limpiar(titulo)) % 4]
    if mascota(expresion) is not None:
        return _historia_texto_mascota(im, d, c, titulo, texto, etiqueta, expresion)
    l = logo(200, blanco=not _claro(c["fondo"]))
    f_eti = fuente(36, 700)
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 920, 420, 110)
    f_txt = ajustar_fuente(d, texto, 920, 520, 58, minimo=36, peso=500, interlineado=1.3)
    alto = (l.height + 70 + (f_eti.size + 28 + 60 if etiqueta else 0)
            + alto_texto(d, titulo, f_tit, 920, 1.1) + 60 + alto_texto(d, texto, f_txt, 920, 1.3))
    y = max(260, 260 + (1300 - alto) // 2)
    im.alpha_composite(l, ((1080 - l.width) // 2, y))
    y += l.height + 70
    if etiqueta:
        y = _etiqueta(d, (540, y), etiqueta, centro=True, tam=36) + 60
    y = texto_bloque(d, (80, y), titulo, f_tit, c["texto"], 920, 1.1, centrado=True) + 60
    texto_bloque(d, (80, y), texto, f_txt, _suave(c["texto"], c["fondo"], 0.15), 920, 1.3, centrado=True)
    d.text((540, 1920 - 330), f"{CTA} · {USUARIO}", font=fuente(34, 700), fill=c["texto"], anchor="mm")
    return im.convert("RGB")


def _historia_texto_mascota(im, d, c, titulo, texto, etiqueta, expresion):
    """Historia de texto con la mascota abajo, como si dijera el texto (globo de diálogo)."""
    _marca_chica(im, 540 - 150, 250, c["texto"], 64)
    y = 360
    if etiqueta:
        y = _etiqueta(d, (540, y), etiqueta, centro=True, tam=34) + 40
    titulo = _titulo_txt(titulo)
    f_tit = ajustar_titulo(d, titulo, 920, 300, 100)
    y = texto_bloque(d, (80, y), titulo, f_tit, c["texto"], 920, 1.08, centrado=True) + 40
    # globo blanco con el texto
    f_txt = ajustar_fuente(d, texto, 800, 360, 50, minimo=34, peso=600, interlineado=1.28)
    alto = alto_texto(d, texto, f_txt, 800, 1.28)
    globo = (90, y, 990, y + alto + 90)
    d.rounded_rectangle(globo, radius=48, fill=(255, 255, 255))
    d.polygon([(330, globo[3] - 2), (390, globo[3] - 2), (300, globo[3] + 60)], fill=(255, 255, 255))
    texto_bloque(d, (140, y + 45), texto, f_txt, (30, 36, 34), 800, 1.28, centrado=True)
    _pegar_mascota(im, expresion, max(380, min(520, 1620 - globo[3] - 40)), 40, 1625)
    d = ImageDraw.Draw(im)
    d.text((830, 1540), f"{CTA}", font=fuente(34, 800), fill=c["texto"], anchor="mm")
    d.text((830, 1588), USUARIO, font=fuente(30, 600), fill=_suave(c["texto"], c["fondo"]), anchor="mm")
    return im.convert("RGB")


def historia_hero(png, titulo, subtitulo=None, etiqueta=None, tono="verde"):
    im = fondo(HISTORIA, tono)
    d = ImageDraw.Draw(im)
    c_tit, c_sub = _colores_texto(tono)
    _marca_chica(im, 70, 260, c_tit, 80)
    if etiqueta:
        f = fuente(30, 800)
        _etiqueta(d, (1010 - d.textlength(limpiar(etiqueta).upper(), font=f) - 56, 272), etiqueta, tono)
    pegar(im, png, (60, 400, 960, 860))
    titulo = _titulo_txt(titulo)
    y = texto_bloque(d, (70, 1300), titulo, ajustar_titulo(d, titulo, 940, 170, 80), c_tit, 940, 1.08, centrado=True)
    if subtitulo:
        y = texto_bloque(d, (70, y + 8), subtitulo, fuente(38, 500), c_sub, 940, 1.25, centrado=True)
    _etiqueta(d, (540, min(y + 34, 1920 - 300 - 84)), f"{CTA} → {USUARIO}", tono, centro=True, tam=34)
    return im.convert("RGB")


def guardar(im, ruta):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(ruta, "JPEG", quality=92, optimize=True, progressive=False)
    return ruta
