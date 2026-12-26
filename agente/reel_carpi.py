"""Reel de producto con Carpi hablando y animado, sin gastar créditos de video (26/12/2026).

Es el mismo Carpi que se mueve en la app: se dibuja cuadro por cuadro (herramientas/reel-carpi) sobre las fotos del
producto en uso. Lo único que cuesta es la voz (ElevenLabs, siempre "Carpi - GolfCraft3D"); sin voz sale un borrador
con la boca, los subtítulos y la música.

    python -m agente.reel_carpi contenido/reels-carpi/2027-01-07.yaml --hoja DIR     10 cuadros para revisar
    python -m agente.reel_carpi contenido/reels-carpi/2027-01-07.yaml --salida X.mp4

Guion (yaml): producto, musica, cielo (tarde|noche|dia), lugar (foto de fondos/ para las tomas de Carpi) y escenas:
    - {carpi: true, dice: "..."}                                      Carpi de cerca
    - {foto: uso-1.jpg, de: [0.5, 0.5, 1.1], a: [0.6, 0.5, 1.3], dice: "..."}   foto en uso + Carpi al costado
    - {cierre: "Nombre corto", baja: "En tu color", png: rojo.png, dice: "Pedilo por mensaje."}
de/a = centro x, centro y y zoom con que arranca y termina la cámara.
Voz: un mp3 por escena, en orden, en contenido/reels-carpi/voz/<nombre del guion>/1.mp3, 2.mp3... Si están todas, los
tiempos, los subtítulos y la boca salen del audio.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from . import control_fotos

RAIZ = Path(__file__).resolve().parent.parent
MOTOR = RAIZ / "herramientas" / "reel-carpi"
HZ = 16000
ANTES, DESPUES = 0.25, 0.3     # aire antes y después de cada línea
MUSICA_DB = -27                # volumen medio de la música, siempre bajo la voz (decisión del dueño)


def _correr(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode or "PAG " in r.stderr:
        raise SystemExit(f"Falló {cmd[0]}: {r.stderr[-1200:]}")
    return r


def _peso(p):
    return len(re.sub(r"[^\wáéíóúñü]", "", p, flags=re.I)) + 2.2 + (2.4 if re.search(r"[.,?!:…]$", p) else 0)


def palabras(texto, n, inicio, dura, volumen=None):
    """Reparte la línea en palabras. Con audio, el reparto se hace solo sobre lo que suena: los silencios no cuentan."""
    ps = texto.split()
    pesos = np.array([_peso(p) for p in ps]) if volumen is None else \
        np.array([len(re.sub(r"\W", "", p)) + 1.0 for p in ps])
    cortes = np.concatenate([[0], np.cumsum(pesos)]) / pesos.sum()
    if volumen is None:
        t = inicio + cortes * dura
        fin = [t[i] + (t[i + 1] - t[i]) * (0.78 if re.search(r"[.,?!:…]$", p) else 0.97) for i, p in enumerate(ps)]
        return [{"p": p, "n": n, "t": round(float(t[i]), 3), "f": round(float(fin[i]), 3)} for i, p in enumerate(ps)]
    suena = np.flatnonzero(volumen > 0.08)
    marca = lambda x: suena[min(len(suena) - 1, int(x * len(suena)))] / 30
    return [{"p": p, "n": n, "t": round(inicio + marca(cortes[i]), 3),
             "f": round(max(inicio + marca(cortes[i + 1] - 1e-6), inicio + marca(cortes[i]) + 0.12), 3)}
            for i, p in enumerate(ps)]


def leer_voz(mp3):
    """Volumen por cuadro (30 por segundo, 0 a 1), ya sin el silencio de las puntas."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", str(HZ), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32)
    paso = HZ // 30
    v = np.array([np.sqrt(np.mean(x[i:i + paso] ** 2)) for i in range(0, len(x) - paso, paso)])
    v = np.clip(v / (np.percentile(v, 95) or 1), 0, 1)
    hay = np.flatnonzero(v > 0.08)
    a, b = hay[0], hay[-1] + 1
    return a / 30, v[a:b]


def armar(guion, nombre):
    """guion.json que lee la página: tomas con su principio y fin, palabras, y volumen de la voz si ya está."""
    slug, escenas = guion["producto"], guion["escenas"]
    fotos = f"productos/{slug}/fotos/"
    carpeta = RAIZ / "contenido" / "reels-carpi" / "voz" / nombre
    voces = [carpeta / f"{n}.mp3" for n in range(1, len(escenas) + 1)]
    faltan = [v.name for v in voces if not v.exists()]
    if faltan and len(faltan) < len(voces):
        raise SystemExit(f"{nombre}: faltan voces: {', '.join(faltan)}")
    con_voz, t, tomas, dice, pals, pista, vol = not faltan, 0.0, [], [], [], [], []
    for n, e in enumerate(escenas):
        x = e["dice"]
        cierre = "cierre" in e
        antes = (0.7 if cierre else ANTES) if n else 0.12
        if con_voz:
            corre, v = leer_voz(voces[n])
            d = len(v) / 30
            vol.append((t + antes, v))
            pista.append({"mp3": str(voces[n]), "desde": round(corre, 3), "dura": round(d, 3), "en": round(t + antes, 3)})
        else:
            v, d = None, len(x) / 15.5 + 0.22 * (len(re.findall(r"[.,?!:…]", x)) - 1)
        dice.append({"t": t + antes, "d": d, "x": x})
        pals += palabras(x, n, t + antes, d, v)
        fin = t + antes + d + (1.3 if cierre else DESPUES)
        toma = {"a": round(t, 3), "b": round(fin, 3), "cielo": e.get("cielo", guion.get("cielo", "tarde"))}
        if cierre:
            png = fotos + "png/" + e.get("png", "hero.png")
            toma.update(cielo="noche", sinSub=True, piezas=[
                {"que": "tit", "x": e["cierre"], "y": 190, "tam": e.get("tam", 104)},
                {"que": "producto", "src": "/g/producto.png", "recorta": png, "y": 380, "alto": 570},
                {"que": "pas", "x": e.get("baja", "Pedilo por mensaje"), "y": 1010, "en": 0.35, "late": True},
                {"que": "carpi", "pose": "frente", "x": 180, "y": 1960, "w": 720, "entra": True, "deY": 700, "en": 0.15}])
        elif "foto" in e:
            src = fotos + e["foto"]
            if motivo := control_fotos.problema(RAIZ / src):
                raise SystemExit(f"{slug}/{e['foto']} no se puede usar: {motivo}")
            toma.update(sub={"left": 560, "right": 50, "top": 1420}, piezas=[
                {"que": "foto", "src": src, "de": e.get("de", [0.5, 0.5, 1.02]), "a": e.get("a", [0.5, 0.5, 1.14])},
                {"que": "carpi", "pose": "frente", "x": -70, "y": 1990, "w": 660, "entra": not e.get("sigue"), "deY": 800}])
        else:
            piezas = [{"que": "carpi", "pose": "frente", "x": 60, "y": 1930, "w": 960, "acerca": 0.008}]
            lugar = e.get("lugar", guion.get("lugar"))
            if lugar:
                piezas.insert(0, {"que": "lugar", "src": lugar})
            toma.update(sub={"left": 60, "right": 60, "top": 560}, piezas=piezas)
        tomas.append(toma)
        t = fin
    r = {"dura": round(t, 3), "tomas": tomas, "dice": dice, "palabras": pals}
    if con_voz:
        todo = np.zeros(int(t * 30) + 2)
        for en, v in vol:
            i = round(en * 30)
            todo[i:i + len(v)] = v[:len(todo) - i]
        r["volumen"] = [round(float(x), 3) for x in np.convolve(todo, [0.25, 0.5, 0.25], "same")]
    return r, pista


def _volumen_medio(archivo, dura):
    r = _correr(["ffmpeg", "-stream_loop", "3", "-t", dura, "-i", archivo, "-af", "volumedetect", "-vn", "-f", "null", "-"])
    return float(re.search(r"mean_volume: (-?[\d.]+)", r.stderr).group(1))


def mezclar(mudo, pista, musica, dura, salida):
    """Música siempre baja; la voz nivelada a -16 LUFS por encima."""
    mp3 = RAIZ / "assets" / "musica" / f"{musica}.mp3"
    sube = MUSICA_DB - _volumen_medio(mp3, dura)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", mudo, "-stream_loop", "3", "-i", mp3]
    f = [f"[1:a]atrim=duration={dura},volume={sube:.1f}dB,afade=t=in:d=0.3,afade=t=out:st={dura - 1.2:.2f}:d=1.2[m]"]
    for n, p in enumerate(pista, 2):
        cmd += ["-i", p["mp3"]]
        f.append(f"[{n}:a]atrim=start={p['desde']}:duration={p['dura'] + 0.15},asetpts=PTS-STARTPTS,"
                 f"aresample=48000,adelay={int(p['en'] * 1000)}:all=1[v{n}]")
    if pista:
        entradas = "".join(f"[v{n}]" for n in range(2, len(pista) + 2))
        f.append(f"{entradas}amix=inputs={len(pista)}:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5:LRA=11,"
                 "aresample=48000[v]")
        f.append(f"[m][v]amix=inputs=2:normalize=0:duration=first[a]")
    else:
        f[0] = f[0][:-3] + "[a]"
    _correr(cmd + ["-filter_complex", ";".join(f), "-map", "0:v", "-map", "[a]", "-t", dura, "-c:v", "libx264", "-preset",
                   "fast", "-crf", "19", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
                   "128k", "-ar", "48000", "-movflags", "+faststart", salida])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("guion")
    ap.add_argument("--hoja", help="solo 10 cuadros, en esta carpeta")
    ap.add_argument("--salida")
    a = ap.parse_args()
    guion, nombre = yaml.safe_load(Path(a.guion).read_text(encoding="utf-8")), Path(a.guion).stem
    r, pista = armar(guion, nombre)
    with tempfile.TemporaryDirectory() as tmp:
        g = Path(tmp) / "guion.json"
        g.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        recorta = r["tomas"][-1]["piezas"][1]["recorta"]   # sin el aire transparente del render, para que se vea grande
        with Image.open(RAIZ / recorta) as im:
            im = im.convert("RGBA")
            im.putalpha(im.getchannel("A").point(lambda x: max(0, min(255, (x - 170) * 4))))   # fuera la sombra del render
            im.crop(im.getbbox()).save(Path(tmp) / "producto.png")
        if a.hoja:
            Path(a.hoja).mkdir(parents=True, exist_ok=True)
            _correr(["node", MOTOR / "render.cjs", g, Path(a.hoja) / nombre, "hoja"])
            print(f"{nombre}: {r['dura']:.1f} s, {'con voz' if pista else 'sin voz'}")
            return
        if not a.salida:
            ap.error("falta --salida o --hoja")
        ps = [subprocess.Popen(["node", str(MOTOR / "render.cjs"), str(g), f"{tmp}/p", "video", str(k), "3"]) for k in range(3)]
        if any(p.wait() for p in ps):
            raise SystemExit(f"{nombre}: falló el dibujo")
        (Path(tmp) / "l.txt").write_text("".join(f"file {tmp}/p-{k}.mp4\n" for k in range(3)))
        _correr(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/l.txt", "-c", "copy", f"{tmp}/mudo.mp4"])
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        mezclar(f"{tmp}/mudo.mp4", pista, guion["musica"], r["dura"], a.salida)
    print(f"{nombre}: {a.salida}, {r['dura']:.1f} s, {'con voz' if pista else 'SIN VOZ (borrador)'}")


if __name__ == "__main__":
    main()
