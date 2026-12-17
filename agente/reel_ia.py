"""Reel con IA (mascota Carpi u otro guion): clips de video IA y/o imágenes IA animadas, textos de marca,
cierre con el producto y música. Todo se monta con ffmpeg a partir de un guion YAML.

Uso:
    python -m agente.reel_ia assets/mascota/reels/2026-12-19-recogepelotas/guion.yaml
    python -m agente.reel_ia <guion.yaml> --cuadros      # además deja una hoja de contacto para revisar

Guion (rutas relativas a la raíz del repo):
    salida: contenido/media/2026-12-19/reel.mp4
    musica: wallpaper                     # pista de assets/musica (sin extensión)
    escenas:
      - video: assets/mascota/reels/.../clip-1.mp4   # clip de image-to-video (se recorta a 9:16)
        dur: 5
        texto: "¿Agacharte 50 veces por ronda?"
        sub: "Carpi ya no da más"         # opcional
      - imagen: assets/mascota/reels/.../k2.jpg       # imagen fija con zoom suave (zoom: in | out)
        dur: 4.5
        zoom: in
        texto: "..."
    cierre: {producto: recogepelotas-para-el-putter, png: blanco.png, titulo: "...", sub: "...", dur: 3.5}

Reels de Carpi con voz (decisión del dueño, 17/12/2026): historia corta y graciosa con remate, voz en off de
Carpi (ElevenLabs, siempre la misma voz: VOZ_CARPI) y subtítulos grandes de 1-2 palabras a la vez:
    ambiente: living-navidad            # del catálogo AMBIENTES (paleta, música, subtítulos, plano); ver `elegir`
    voz: assets/mascota/reels/.../voz.mp3
    subtitulos: assets/mascota/reels/.../palabras.json   # [{"text": "Tranqui", "start": 0.12, "end": 0.5}, ...]
    voz_desde: 0.4                      # segundo del reel en que arranca la voz
Con `ambiente`, la música, los colores de las cajas de texto, el estilo de los subtítulos y el fondo del cierre
salen del catálogo (el guion puede pisar `musica`). Con voz, la música baja sola mientras habla Carpi (ducking) y sube en el cierre.

Catálogo de ambientes:
    python -m agente.reel_ia ambiente --tema casa --fecha 2026-12-21   # elige uno (nunca el del reel anterior)
    python -m agente.reel_ia ambientes                                 # lista el catálogo

Video vertical 1080x1920, 25 cps, H.264 + AAC, con fundidos de 0,4 s entre escenas. Deja el crédito de la
música en <salida>.musica.txt (publicar.py lo suma al texto del reel), igual que agente/reel.py.
"""
import argparse
import json
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

from . import calendario
from . import disenio as D
from .calendario import RAIZ

FPS = 25
W, H = D.HISTORIA
FUNDIDO = 0.4

# Voz de Carpi en ElevenLabs (diseñada el 17/12/2026 con creative_design_voice; siempre la misma).
VOZ_CARPI = "wgqkFKmPorz8aFnU9jg9"
MODELO_VOZ = "eleven_v4"

# ---------- Catálogo de ambientes ----------
# Carpi y su voz no cambian nunca; lo que cambia en cada reel es el ambiente: escenario (para el prompt de las
# imágenes), paleta, música, estilo de subtítulos y tipo de plano. `temporadas`: claves de agente/temporada.py
# (None = todo el año); `temas`: de qué historias va mejor. Nunca se repite el ambiente del reel anterior.
AMBIENTES = {
    "green-atardecer": {
        "nombre": "Green al atardecer", "temporadas": None,
        "temas": ["cancha", "problema_solucion", "putt", "lanzamiento"],
        "escenario": "a golf putting green at golden hour, long warm shadows, trees in soft focus",
        "plano": "low angle medium shot, warm cinematic light, shallow depth of field",
        "paleta": {"caja": (1, 96, 64), "texto": (255, 255, 255), "sub": (214, 236, 224), "cierre": (1, 96, 64)},
        "musica": "carefree", "subtitulos": {"color": (255, 255, 255), "borde": (1, 70, 46), "acento": (242, 194, 0)}},
    "laguna-hoyo-7": {
        "nombre": "La laguna del hoyo 7 (la casa de Carpi)", "temporadas": None,
        "temas": ["humor", "bola_al_agua", "cancha", "recordatorio"],
        "escenario": "the edge of a calm golf course pond with reeds and lily pads, morning mist, a fairway behind",
        "plano": "wide establishing shot that ends in a close-up, soft pastel morning light",
        "paleta": {"caja": (20, 84, 110), "texto": (255, 255, 255), "sub": (205, 232, 240), "cierre": (16, 70, 92)},
        "musica": "wallpaper", "subtitulos": {"color": (255, 255, 255), "borde": (16, 60, 80), "acento": (120, 220, 255)}},
    "driving-range": {
        "nombre": "Driving range (entrenamiento)", "temporadas": None,
        "temas": ["entrenamiento", "tip", "swing", "problema_solucion"],
        "escenario": "a driving range bay with artificial turf mat, a bucket of golf balls, target flags far away",
        "plano": "over-the-shoulder shot from behind, then a tight detail shot, crisp daylight",
        "paleta": {"caja": (30, 30, 30), "texto": (255, 255, 255), "sub": (220, 220, 220), "cierre": (24, 24, 24)},
        "musica": "sneaky-snitch", "subtitulos": {"color": (255, 214, 0), "borde": (20, 20, 20), "acento": (255, 255, 255)}},
    "club-house": {
        "nombre": "Club house (el hoyo 19)", "temporadas": None,
        "temas": ["social", "hoyo19", "humor", "regalo", "fecha"],
        "escenario": "a cozy golf club house lounge with wooden panels, leather armchairs, framed golf photos, a window to the course",
        "plano": "eye-level medium shot, warm tungsten light, cozy bokeh",
        "paleta": {"caja": (92, 52, 30), "texto": (255, 246, 230), "sub": (240, 220, 190), "cierre": (70, 40, 24)},
        "musica": "bossa-antigua", "subtitulos": {"color": (255, 246, 230), "borde": (60, 34, 20), "acento": (212, 160, 23)}},
    "living": {
        "nombre": "Living de casa (práctica en casa)", "temporadas": ["otonio", "invierno", "primavera", "padre"],
        "temas": ["casa", "entrenamiento", "orden", "putt", "problema_solucion"],
        "escenario": "a bright modern living room with a rug used as a putting surface, a sofa, plants and a mate on the table",
        "plano": "top-down then eye-level close-up, soft window daylight",
        "paleta": {"caja": (244, 241, 234), "texto": (1, 96, 64), "sub": (60, 60, 60), "cierre": (1, 96, 64)},
        "musica": "local-forecast", "subtitulos": {"color": (255, 255, 255), "borde": (1, 96, 64), "acento": (242, 194, 0)}},
    "verano-pileta": {
        "nombre": "Verano en la pileta", "temporadas": ["verano"],
        "temas": ["humor", "casa", "recordatorio", "fecha"],
        "escenario": "a sunny Argentine backyard with a swimming pool, a deck chair, a thermos and mate, golf clubs leaning on the fence",
        "plano": "bright wide shot, hard summer sun, saturated colors",
        "paleta": {"caja": (0, 140, 170), "texto": (255, 255, 255), "sub": (220, 245, 250), "cierre": (0, 120, 150)},
        "musica": "monkeys-spinning-monkeys", "subtitulos": {"color": (255, 255, 255), "borde": (0, 90, 120), "acento": (242, 194, 0)}},
    "green-niebla": {
        "nombre": "Green con niebla de invierno", "temporadas": ["otonio", "invierno"],
        "temas": ["cancha", "tip", "putt", "entrenamiento"],
        "escenario": "a misty golf green on a cold winter morning, frost on the grass, bare trees",
        "plano": "slow push-in medium shot, cool blue light with a warm rim light",
        "paleta": {"caja": (40, 60, 90), "texto": (255, 255, 255), "sub": (210, 220, 235), "cierre": (30, 46, 70)},
        "musica": "lobby-time", "subtitulos": {"color": (255, 255, 255), "borde": (30, 46, 70), "acento": (160, 200, 255)}},
    # --- Navidad (1/12 al 6/1): siempre uno de estos en temporada ---
    "living-navidad": {
        "nombre": "Living navideño (arbolito y regalos)", "temporadas": ["navidad"],
        "temas": ["casa", "regalo", "orden", "problema_solucion", "lanzamiento"],
        "escenario": "a cozy Argentine living room decorated for Christmas: a decorated Christmas tree with warm fairy lights, "
                     "wrapped presents with red and gold ribbons, a red and green garland on the wall, a mate on the coffee table",
        "plano": "eye-level medium shot, warm golden fairy-light glow, cozy bokeh",
        "paleta": {"caja": (176, 30, 36), "texto": (255, 255, 255), "sub": (255, 226, 200), "cierre": (150, 24, 30)},
        "musica": "jingle-bells-calm", "subtitulos": {"color": (255, 255, 255), "borde": (140, 20, 26), "acento": (232, 186, 40)}},
    "club-house-navidad": {
        "nombre": "Club house con guirnaldas (brindis de fin de año)", "temporadas": ["navidad"],
        "temas": ["social", "hoyo19", "regalo", "fecha", "humor"],
        "escenario": "a golf club house lounge decorated for Christmas: wooden panels, garlands with red bows, a lit tree in the corner, "
                     "a window to the green at dusk",
        "plano": "medium shot, warm tungsten light with gold bokeh",
        "paleta": {"caja": (1, 80, 52), "texto": (255, 255, 255), "sub": (240, 220, 160), "cierre": (1, 70, 46)},
        "musica": "deck-the-halls", "subtitulos": {"color": (255, 255, 255), "borde": (120, 18, 24), "acento": (232, 186, 40)}},
    "patio-navidad-verano": {
        "nombre": "Navidad de verano en el patio (calor, pileta y arbolito)", "temporadas": ["navidad"],
        "temas": ["humor", "casa", "cancha", "recordatorio", "fecha"],
        "escenario": "an Argentine backyard on a hot Christmas Eve night: string lights, a small decorated tree next to the pool, "
                     "a grill in the background, a red Santa hat on a chair",
        "plano": "wide shot that ends in a close-up, warm night light with colorful string-light bokeh",
        "paleta": {"caja": (20, 40, 80), "texto": (255, 255, 255), "sub": (255, 220, 160), "cierre": (150, 24, 30)},
        "musica": "fluffing-a-duck", "subtitulos": {"color": (255, 236, 160), "borde": (20, 30, 60), "acento": (255, 90, 90)}},
    "green-navidad": {
        "nombre": "Green con banderín navideño", "temporadas": ["navidad"],
        "temas": ["cancha", "putt", "problema_solucion", "lanzamiento"],
        "escenario": "a golf green on a sunny December afternoon (southern hemisphere summer), the flagstick with a red and white "
                     "Christmas ribbon, a small wrapped present next to the hole",
        "plano": "low angle close-up near the hole, warm sunlight",
        "paleta": {"caja": (1, 96, 64), "texto": (255, 255, 255), "sub": (255, 220, 220), "cierre": (176, 30, 36)},
        "musica": "silent-night", "subtitulos": {"color": (255, 255, 255), "borde": (176, 30, 36), "acento": (232, 186, 40)}},
}


def ambientes_usados():
    """Ambientes de los reels del calendario (los más nuevos al final)."""
    reels = sorted((i for i in calendario.cargar() if i.get("tipo") == "REEL" and i.get("ambiente")),
                   key=lambda i: (i["fecha"], i["hora"]))
    return [i["ambiente"] for i in reels]


def elegir(tema=None, fecha=None, anterior=None):
    """Ambiente para un reel: de la temporada de la fecha, que vaya con el tema, nunca el del reel anterior
    y, entre los que quedan, el que hace más tiempo que no se usa."""
    from . import temporada
    fecha = fecha or date.today()
    temp, _ = temporada.actual(fecha)
    usados = ambientes_usados()
    anterior = anterior or (usados[-1] if usados else None)
    propios = [k for k, a in AMBIENTES.items() if a["temporadas"] and temp in a["temporadas"]]
    generales = [k for k, a in AMBIENTES.items() if not a["temporadas"]]
    # en temporada con ambientes propios (Navidad), se usan esos; si no, los de la temporada + los de todo el año
    pool = propios if temp == "navidad" and propios else propios + generales
    pool = [k for k in pool if k != anterior] or [k for k in AMBIENTES if k != anterior]
    con_tema = [k for k in pool if tema and tema in AMBIENTES[k]["temas"]]
    pool = con_tema or pool
    ultimo_uso = {k: max((i for i, u in enumerate(usados) if u == k), default=-1) for k in pool}
    return min(pool, key=lambda k: (ultimo_uso[k], list(AMBIENTES).index(k)))


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falló: {r.stderr[-800:]}")


def capa_textos(texto, sub=None, paleta=None):
    """PNG transparente 1080x1920 con el texto de la escena arriba (fuera de la zona de botones de IG)."""
    pal = paleta or {"caja": D.VERDE, "texto": D.BLANCO, "sub": (214, 236, 224)}
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not texto:
        return im
    d = ImageDraw.Draw(im)
    f = D.ajustar_fuente(d, D.limpiar(texto), 900, 220, 76)
    alto = D.alto_texto(d, D.limpiar(texto), f, 900, 1.1)
    fs = D.fuente(46, 600)
    alto_sub = (D.alto_texto(d, D.limpiar(sub), fs, 900) + 24) if sub else 0
    y0 = 250
    caja = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(caja).rounded_rectangle((60, y0 - 36, W - 60, y0 + alto + alto_sub + 36), 40,
                                          fill=(*pal["caja"], 225))
    im.alpha_composite(caja)
    y = D.texto_bloque(d, (90, y0), texto, f, pal["texto"], 900, 1.1, centrado=True)
    if sub:
        D.texto_bloque(d, (90, y + 24), sub, fs, pal["sub"], 900, 1.2, centrado=True)
    return im


def lamina_cierre(c, paleta=None):
    """Cierre de marca: fondo del ambiente (verde por defecto), render del producto, título, lema y logo."""
    im = D._fondo_base((W, H), tuple(paleta["cierre"]), "radial") if paleta else D.fondo((W, H), "verde")
    d = ImageDraw.Draw(im)
    l = D.logo(110, blanco=True)
    im.alpha_composite(l, ((W - l.width) // 2, 230))
    png = Image.open(RAIZ / "productos" / c["producto"] / "fotos" / "png" / c.get("png", "hero.png")).convert("RGBA")
    D.pegar(im, png, (290, 430, 500, 600))
    y = D.texto_bloque(d, (90, 1160), c["titulo"], D.ajustar_fuente(d, c["titulo"], 900, 200, 80), D.BLANCO,
                       900, 1.08, centrado=True) + 36
    if c.get("sub"):
        y = D.texto_bloque(d, (90, y), c["sub"], D.fuente(44, 600), (214, 236, 224), 900, 1.25, centrado=True) + 40
    D.pastilla(d, (W // 2, y), c.get("cta", "Link en la bio"), D.fuente(44, 800), D.BLANCO,
               tuple(paleta["cierre"]) if paleta else D.VERDE,
               pad=(44, 22), centro=True)
    return im.convert("RGB")


def segmento(esc, tmp, i, paleta=None):
    """Un .mp4 1080x1920 sin audio por escena, con su texto encima."""
    dur = float(esc["dur"])
    n = round(dur * FPS)
    capa = tmp / f"txt{i}.png"
    capa_textos(esc.get("texto"), esc.get("sub"), paleta).save(capa)
    llenar = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    if "video" in esc:
        # desde/hasta: tramo del clip (para saltear cuadros deformados); velocidad < 1 = cámara lenta
        desde, vel = float(esc.get("desde", 0)), float(esc.get("velocidad", 1))
        hasta = f":end={esc['hasta']}" if esc.get("hasta") else ""
        entrada = ["-i", RAIZ / esc["video"]]
        lento = (f",minterpolate=fps={FPS}:mi_mode=mci" if vel < 1 else "")
        base = (f"[0:v]trim=start={desde}{hasta},setpts=(PTS-STARTPTS)/{vel},{llenar}{lento},fps={FPS},"
                f"tpad=stop_mode=clone:stop_duration={dur},trim=duration={dur},setpts=PTS-STARTPTS")
    else:
        src = esc.get("imagen") or esc["_lamina"]
        entrada = ["-loop", "1", "-i", src if Path(str(src)).is_absolute() else RAIZ / src]
        z = 0.10 if esc.get("zoom", "in") == "in" else -0.10
        z0 = 1.0 if z > 0 else 1.10
        # se agranda antes del zoompan para que el movimiento no tiemble
        base = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                f"zoompan=z='{z0}+{z}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},"
                f"setsar=1,trim=duration={dur}")
    salida = tmp / f"seg{i}.mp4"
    ffmpeg(*entrada, "-loop", "1", "-i", capa, "-filter_complex",
           f"{base}[b];[1:v]format=rgba,fade=t=in:st=0.2:d=0.4:alpha=1[t];[b][t]overlay=shortest=1,format=yuv420p",
           "-t", dur, "-r", FPS, "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-an", salida)
    return salida, dur


def grupos_subtitulos(palabras, max_palabras=2, max_letras=13):
    """Junta las palabras de la transcripción en trozos de 1-2 palabras (como los Shorts narrados)."""
    # fuera las etiquetas de actuación de la voz ([pause], [sighs], [chuckles softly]...)
    pal, dentro = [], False
    for p in palabras:
        t = p.get("text", "").strip()
        if t.startswith("["):
            dentro = True
        if not dentro and t and p.get("type", "word") == "word":
            pal.append(p)
        if t.endswith("]"):
            dentro = False
    grupos, i = [], 0
    while i < len(pal):
        g = [pal[i]]
        corta_frase = pal[i]["text"].rstrip()[-1:] in ".,;:?!…"
        if (not corta_frase and i + 1 < len(pal) and len(g) < max_palabras
                and len(pal[i]["text"]) + 1 + len(pal[i + 1]["text"]) <= max_letras):
            g.append(pal[i + 1])
        i += len(g)
        texto = " ".join(p["text"].strip() for p in g)
        grupos.append({"texto": texto, "desde": g[0]["start"], "hasta": g[-1]["end"]})
    # cada trozo queda en pantalla hasta que arranca el siguiente (sin parpadeos), máx. 0,6 s de más
    for a, b in zip(grupos, grupos[1:]):
        a["hasta"] = max(a["hasta"], min(b["desde"], a["hasta"] + 0.6))
    return grupos


def lamina_subtitulo(texto, estilo):
    """PNG 1080x1920 con 1-2 palabras gigantes y borde grueso, a la altura de los ojos (arriba de los botones de IG)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = D.limpiar(texto).upper().rstrip(".,;:…").replace("...", "").replace(",", "")
    tam = 150
    while True:  # que entre con el borde incluido (si no, "GOLFCRAFT3D" se corta)
        f = D.fuente(tam, 900)
        caja = d.textbbox((0, 0), t, font=f, stroke_width=12)
        if caja[2] - caja[0] <= 960 or tam <= 70:
            break
        tam -= 6
    x = (W - (caja[2] - caja[0])) // 2 - caja[0]
    y = 1230 - (caja[3] - caja[1]) // 2 - caja[1]
    # sombra suave para que se lea sobre cualquier fondo
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).text((x + 6, y + 10), t, font=f, fill=(0, 0, 0, 150), stroke_width=12,
                                stroke_fill=(0, 0, 0, 150))
    im.alpha_composite(sombra)
    color = tuple(estilo.get("acento" if texto.rstrip()[-1:] in "!?" else "color", (255, 255, 255)))
    d.text((x, y), t, font=f, fill=color, stroke_width=12, stroke_fill=tuple(estilo.get("borde", (0, 0, 0))))
    return im


def _subtitular(video, g, tmp, salida):
    """Pega los subtítulos 1-2 palabras sobre el video ya montado (y el audio tal cual)."""
    pal = json.loads((RAIZ / g["subtitulos"]).read_text(encoding="utf-8"))
    pal = pal.get("words", pal) if isinstance(pal, dict) else pal
    off = float(g.get("voz_desde", 0))
    estilo = (AMBIENTES.get(g.get("ambiente")) or {}).get("subtitulos", {"color": (255, 255, 255), "borde": (1, 70, 46)})
    grupos = grupos_subtitulos(pal)
    entradas, filtro, prev = ["-i", video], "", "[0:v]"
    for k, gr in enumerate(grupos):
        png = tmp / f"sub{k}.png"
        lamina_subtitulo(gr["texto"], estilo).save(png)
        entradas += ["-i", png]
        a, b = gr["desde"] + off, gr["hasta"] + off
        filtro += f"{prev}[{k + 1}:v]overlay=enable='between(t,{a:.2f},{b:.2f})'[s{k}];"
        prev = f"[s{k}]"
    ffmpeg(*entradas, "-filter_complex", filtro.rstrip(";"), "-map", prev, "-map", "0:a", "-c:v", "libx264",
           "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "copy",
           "-movflags", "+faststart", salida)
    return len(grupos)


def _rel(p):
    return p.relative_to(RAIZ) if p.is_relative_to(RAIZ) else p


def generar(ruta_guion, cuadros=False):
    ruta_guion = Path(ruta_guion).resolve()
    g = yaml.safe_load(ruta_guion.read_text(encoding="utf-8"))
    salida = RAIZ / g["salida"]  # si es absoluta, Path la respeta
    salida.parent.mkdir(parents=True, exist_ok=True)
    amb = AMBIENTES.get(g.get("ambiente")) if g.get("ambiente") else None
    if g.get("ambiente") and not amb:
        raise SystemExit(f"Ambiente desconocido: {g['ambiente']} (ver python -m agente.reel_ia ambientes)")
    paleta = amb["paleta"] if amb else None
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        escenas = list(g["escenas"])
        if g.get("cierre"):
            lamina = tmp / "cierre.jpg"
            lamina_cierre(g["cierre"], paleta).save(lamina, quality=95)
            escenas.append({"_lamina": lamina, "dur": g["cierre"].get("dur", 3.5), "zoom": "out"})
        segs = [segmento(e, tmp, i, paleta) for i, e in enumerate(escenas)]
        # unión con fundidos
        entradas, filtro, prev, acum = [], "", "[0:v]", segs[0][1]
        for i, (s, _) in enumerate(segs):
            entradas += ["-i", s]
        for i in range(1, len(segs)):
            off = acum - FUNDIDO
            filtro += f"{prev}[{i}:v]xfade=transition=fade:duration={FUNDIDO}:offset={off:.2f}[v{i}];"
            prev, acum = f"[v{i}]", off + segs[i][1]
        total = acum
        pista = RAIZ / "assets" / "musica" / f"{g.get('musica') or (amb or {}).get('musica', 'wallpaper')}.mp3"
        voz = g.get("voz")
        destino = tmp / "sin-subs.mp4" if g.get("subtitulos") else salida
        if voz:
            off = float(g.get("voz_desde", 0))
            largo_voz = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                              "csv=p=0", RAIZ / voz], capture_output=True, text=True).stdout)
            if off + largo_voz > total - 0.3:
                print(f"OJO: la voz termina en {off + largo_voz:.1f} s y el video dura {total:.1f} s: alargá escenas")
            ms = int(off * 1000)
            # ducking: la música baja sola mientras habla Carpi y vuelve a subir en las pausas y el cierre
            filtro += (f"[{len(segs)}:a]atrim=duration={total:.2f},volume=0.5,afade=t=in:d=0.5,"
                       f"afade=t=out:st={total - 1.2:.2f}:d=1.2[m];"
                       f"[{len(segs) + 1}:a]adelay={ms}|{ms},apad,atrim=duration={total:.2f},volume=1.35,"
                       f"asplit=2[v][vc];[m][vc]sidechaincompress=threshold=0.02:ratio=12:attack=30:release=600[md];"
                       f"[md][v]amix=inputs=2:duration=first:normalize=0[a]")
            extra = ["-i", RAIZ / voz]
        else:
            filtro += (f"[{len(segs)}:a]atrim=duration={total:.2f},afade=t=in:d=0.5,"
                       f"afade=t=out:st={total - 1.2:.2f}:d=1.2[a]")
            extra = []
        ffmpeg(*entradas, "-stream_loop", "-1", "-i", pista, *extra, "-filter_complex", filtro.rstrip(";"),
               "-map", prev, "-map", "[a]", "-t", f"{total:.2f}", "-r", FPS, "-c:v", "libx264", "-preset", "slow",
               "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", destino)
        if g.get("subtitulos"):
            n = _subtitular(destino, g, tmp, salida)
            print(f"subtítulos: {n} trozos de 1-2 palabras")
    c = yaml.safe_load((RAIZ / "assets" / "musica" / "creditos.yaml").read_text(encoding="utf-8"))[pista.stem]
    salida.with_suffix(".musica.txt").write_text(
        f"🎵 Música: «{c['titulo']}» de {c['autor']}, {c['licencia']}\n", encoding="utf-8")
    print(f"{_rel(salida)}: {total:.1f} s, {salida.stat().st_size // 1024} KB")
    if cuadros:
        hoja = ruta_guion.parent / "revision.jpg"
        ffmpeg("-i", salida, "-vf", f"fps=1/1,scale=270:-1,tile=6x{int(total) // 6 + 1}", "-frames:v", 1, hoja)
        print(f"hoja de contacto: {_rel(hoja)}")
    return salida


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] in ("ambiente", "ambientes"):
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--tema")
        ap.add_argument("--fecha", type=date.fromisoformat)
        ap.add_argument("--anterior")
        a = ap.parse_args()
        if a.cmd == "ambientes":
            for k, v in AMBIENTES.items():
                print(f"{k:22} {v['nombre']} · temporadas: {','.join(v['temporadas'] or ['todo el año'])} · "
                      f"temas: {','.join(v['temas'])} · música: {v['musica']}")
            print("usados (último al final):", ", ".join(ambientes_usados()) or "ninguno")
            return
        k = elegir(a.tema, a.fecha, a.anterior)
        v = AMBIENTES[k]
        print(k)
        print(f"  {v['nombre']} · música {v['musica']}")
        print(f"  escenario: {v['escenario']}")
        print(f"  plano: {v['plano']}")
        return
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("guion")
    ap.add_argument("--cuadros", action="store_true", help="deja revision.jpg (1 cuadro por segundo)")
    a = ap.parse_args()
    generar(a.guion, a.cuadros)


if __name__ == "__main__":
    main()
