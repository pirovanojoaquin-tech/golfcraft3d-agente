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

Video vertical 1080x1920, 25 cps, H.264 + AAC, con fundidos de 0,4 s entre escenas. Deja el crédito de la
música en <salida>.musica.txt (publicar.py lo suma al texto del reel), igual que agente/reel.py.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

from . import disenio as D
from .calendario import RAIZ

FPS = 25
W, H = D.HISTORIA
FUNDIDO = 0.4


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", *map(str, args)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falló: {r.stderr[-800:]}")


def capa_textos(texto, sub=None):
    """PNG transparente 1080x1920 con el texto de la escena arriba (fuera de la zona de botones de IG)."""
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
                                          fill=(*D.VERDE, 225))
    im.alpha_composite(caja)
    y = D.texto_bloque(d, (90, y0), texto, f, D.BLANCO, 900, 1.1, centrado=True)
    if sub:
        D.texto_bloque(d, (90, y + 24), sub, fs, (214, 236, 224), 900, 1.2, centrado=True)
    return im


def lamina_cierre(c):
    """Cierre de marca: fondo verde, render del producto, título, lema y logo."""
    im = D.fondo((W, H), "verde")
    d = ImageDraw.Draw(im)
    l = D.logo(110, blanco=True)
    im.alpha_composite(l, ((W - l.width) // 2, 230))
    png = Image.open(RAIZ / "productos" / c["producto"] / "fotos" / "png" / c.get("png", "hero.png")).convert("RGBA")
    D.pegar(im, png, (290, 430, 500, 600))
    y = D.texto_bloque(d, (90, 1160), c["titulo"], D.ajustar_fuente(d, c["titulo"], 900, 200, 80), D.BLANCO,
                       900, 1.08, centrado=True) + 36
    if c.get("sub"):
        y = D.texto_bloque(d, (90, y), c["sub"], D.fuente(44, 600), (214, 236, 224), 900, 1.25, centrado=True) + 40
    D.pastilla(d, (W // 2, y), c.get("cta", "Link en la bio"), D.fuente(44, 800), D.BLANCO, D.VERDE,
               pad=(44, 22), centro=True)
    return im.convert("RGB")


def segmento(esc, tmp, i):
    """Un .mp4 1080x1920 sin audio por escena, con su texto encima."""
    dur = float(esc["dur"])
    n = round(dur * FPS)
    capa = tmp / f"txt{i}.png"
    capa_textos(esc.get("texto"), esc.get("sub")).save(capa)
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


def _rel(p):
    return p.relative_to(RAIZ) if p.is_relative_to(RAIZ) else p


def generar(ruta_guion, cuadros=False):
    ruta_guion = Path(ruta_guion).resolve()
    g = yaml.safe_load(ruta_guion.read_text(encoding="utf-8"))
    salida = RAIZ / g["salida"]  # si es absoluta, Path la respeta
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        escenas = list(g["escenas"])
        if g.get("cierre"):
            lamina = tmp / "cierre.jpg"
            lamina_cierre(g["cierre"]).save(lamina, quality=95)
            escenas.append({"_lamina": lamina, "dur": g["cierre"].get("dur", 3.5), "zoom": "out"})
        segs = [segmento(e, tmp, i) for i, e in enumerate(escenas)]
        # unión con fundidos
        entradas, filtro, prev, acum = [], "", "[0:v]", segs[0][1]
        for i, (s, _) in enumerate(segs):
            entradas += ["-i", s]
        for i in range(1, len(segs)):
            off = acum - FUNDIDO
            filtro += f"{prev}[{i}:v]xfade=transition=fade:duration={FUNDIDO}:offset={off:.2f}[v{i}];"
            prev, acum = f"[v{i}]", off + segs[i][1]
        total = acum
        pista = RAIZ / "assets" / "musica" / f"{g.get('musica', 'wallpaper')}.mp3"
        filtro += (f"[{len(segs)}:a]atrim=duration={total:.2f},afade=t=in:d=0.5,"
                   f"afade=t=out:st={total - 1.2:.2f}:d=1.2[a]")
        ffmpeg(*entradas, "-stream_loop", "-1", "-i", pista, "-filter_complex", filtro.rstrip(";"),
               "-map", prev, "-map", "[a]", "-t", f"{total:.2f}", "-r", FPS, "-c:v", "libx264", "-preset", "slow",
               "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "128k",
               "-movflags", "+faststart", salida)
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
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("guion")
    ap.add_argument("--cuadros", action="store_true", help="deja revision.jpg (1 cuadro por segundo)")
    a = ap.parse_args()
    generar(a.guion, a.cuadros)


if __name__ == "__main__":
    main()
