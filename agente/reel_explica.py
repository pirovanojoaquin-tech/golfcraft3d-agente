"""Reel que explica algo: Carpi presenta abajo y arriba una animación 3D ilustra cada frase (27/12/2026).

Formato del video que mandó el dueño: pantalla partida que va y viene, la pelota como hilo, subtítulos cortos con la palabra
clave en una cajita, efectos de sonido y un final que empalma con el principio. Sin créditos de video; lo único que cuesta es
la voz de Carpi (ElevenLabs), que se pone igual que en agente/reel_carpi.py. Usa los STL con permiso, que están solo en local.

    python -m agente.reel_explica contenido/reels-carpi/explica-marca.yaml --hoja DIR [--tiempos 1,2.5,9]
    python -m agente.reel_explica contenido/reels-carpi/explica-marca.yaml --salida X.mp4
    python -m agente.reel_explica contenido/reels-carpi/2027-01-07.yaml --agendar 2027-01-07 --video X.mp4

--agendar pone el video ya revisado en contenido/media/<fecha>/reel.mp4 y en el calendario, con el `caption` del guion.
"""
import argparse
import json
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
import yaml

from . import calendario, etiquetas
from .planificar import armar_caption
from .reel_carpi import DESPUES, MOTOR, RAIZ, _correr, _volumen_medio, leer_voz, palabras

PAGINA = "repo/herramientas/reel-explica/escena.html"
HZ = 48000


def armar(guion, nombre, base=None):
    carpeta = (base or RAIZ / "contenido" / "reels-carpi") / "voz" / nombre
    voces = [carpeta / f"{n}.mp3" for n in range(1, len(guion["escenas"]) + 1)]
    exactos = json.loads((carpeta / "palabras.json").read_text(encoding="utf-8")) if (carpeta / "palabras.json").exists() else {}
    for n, e in enumerate(guion["escenas"]):   # voz_de: 2027-01-13/2 = la misma frase, ya grabada para ese reel (no gasta créditos)
        if e.get("voz_de"):
            de, k = e["voz_de"].split("/")
            otra = RAIZ / "contenido" / "reels-carpi" / "voz" / de
            voces[n] = otra / f"{k}.mp3"
            exactos[str(n + 1)] = json.loads((otra / "palabras.json").read_text(encoding="utf-8")).get(k)
    mudas = {n for n, e in enumerate(guion["escenas"]) if not e.get("dice")}   # sin frase: dura lo que diga `dura`
    faltan = [v.name for n, v in enumerate(voces) if n not in mudas and not v.exists()]
    if faltan and len(faltan) < len(voces) - len(mudas):
        raise SystemExit(f"{nombre}: faltan voces: {', '.join(faltan)}")
    t, escenas, pals, pista, vol = 0.0, [], [], [], []
    for n, e in enumerate(guion["escenas"]):
        if n in mudas:
            escenas.append({**e, "a": round(t, 3), "b": round(t + e["dura"], 3)})
            t += e["dura"]
            continue
        claves = [bool(re.match(r"[¿¡]?\*", p)) for p in e["dice"].split()]
        x = e["dice"].replace("*", "")
        antes = e.get("espera", 0.12 if not n else 0.18)
        pregunta = carpeta / f"p{n + 1}.mp3"
        if not faltan and pregunta.exists():   # otra voz hace la pregunta de la burbuja: Carpi espera con la boca cerrada y después contesta
            corre, v = leer_voz(pregunta)
            pista.append({"mp3": str(pregunta), "desde": round(corre, 3), "dura": round(len(v) / 30, 3), "en": round(t + 0.15, 3)})
            antes = 0.15 + len(v) / 30 + e.get("aire_pregunta", 0.28)
        if faltan:
            v, d = None, len(x) / 15.5 + 0.22 * (len(re.findall(r"[.,?!:…]", x)) - 1)
        else:
            corre, v = leer_voz(voces[n])
            d = len(v) / 30
            vol.append((t + antes, v))
            pista.append({"mp3": str(voces[n]), "desde": round(corre, 3), "dura": round(d, 3), "en": round(t + antes, 3)})
        ps = palabras(x, n, t + antes, d, v)
        ts = exactos.get(str(n + 1)) if v is not None else None
        if ts and len(ts) == len(ps):  # los segundos en que de verdad arranca y termina cada palabra en el mp3
            for k, (p, (de, a)) in enumerate(zip(ps, ts)):
                p["t"] = round(t + antes + max(0, de - corre), 3)
                p["f"] = round(max(p["t"] + 0.12, t + antes + min(d, (a if k + 1 == len(ts) else min(a, ts[k + 1][0])) - corre)), 3)
        for p, c in zip(ps, claves):
            p["clave"] = c
        pals += ps
        fin = t + antes + d + (1.15 if n == len(guion["escenas"]) - 1 else e.get("aire", DESPUES))
        escenas.append({**{k: v for k, v in e.items() if k != "dice"}, "a": round(t, 3), "b": round(fin, 3)})
        t = fin
    r = {**{k: v for k, v in guion.items() if k not in ("musica", "escenas")}, "dura": round(t, 3), "escenas": escenas, "palabras": pals}
    if vol:
        todo = np.zeros(int(t * 30) + 2)
        for en, v in vol:
            i = round(en * 30)
            todo[i:i + len(v)] = v[:len(todo) - i]
        r["volumen"] = [round(float(x), 3) for x in np.convolve(todo, [0.25, 0.5, 0.25], "same")]
    return r, pista


def efecto(que):
    """Efectos hechos acá mismo (sin licencias de terceros)."""
    t = lambda d: np.arange(int(HZ * d)) / HZ
    rng = np.random.default_rng(3)
    if que == "viento":
        x = t(0.6)
        r = np.fft.rfft(rng.standard_normal(len(x)))
        f = np.fft.rfftfreq(len(x), 1 / HZ)
        capas = [np.fft.irfft(r * np.exp(-((np.log2(np.maximum(f, 1) / c)) ** 2) / 0.5), len(x)) for c in (350, 900, 2200)]
        k = x / x[-1]
        pesos = [(1 - k) ** 2, 2 * k * (1 - k) * 1.6, k ** 2]
        return sum(c / np.abs(c).max() * p for c, p in zip(capas, pesos)) * np.sin(np.pi * k) ** 1.4 * 0.5
    if que == "pop":
        x = t(0.14)
        return np.sin(2 * np.pi * (300 * x + 2600 * x ** 2)) * np.exp(-x * 34) * 0.55
    if que == "tic":
        x = t(0.05)
        return np.sin(2 * np.pi * 2100 * x) * np.exp(-x * 130) * 0.3
    if que in ("clic", "tecla"):
        x = t(0.06)
        return (rng.standard_normal(len(x)) * np.exp(-x * 420) * 0.35 + np.sin(2 * np.pi * (900 if que == "clic" else 620) * x) * np.exp(-x * 110) * 0.35)
    if que == "campana":
        x = t(1.1)
        return sum(a * np.sin(2 * np.pi * f * x) * np.exp(-x * d) for f, a, d in ((1046.5, .3, 4), (1568, .2, 5), (2093, .1, 7))) * np.minimum(1, x * 300)
    if que == "golpe":
        x = t(0.5)
        return np.sin(2 * np.pi * (52 * x + 9 * (1 - np.exp(-x * 22)))) * np.exp(-x * 8) * 0.8
    if que == "zumbido":      # motores de la impresora, cortito
        x = t(1.5)
        n = np.floor(x * 9)
        f = 190 + 60 * ((n * 7) % 5)
        return np.sin(2 * np.pi * np.cumsum(f) / HZ + 0.8 * np.sin(2 * np.pi * 90 * x)) * 0.10 * np.minimum(1, x * 12) * np.minimum(1, (1.5 - x) * 4)
    if que.startswith("marimba"):
        x = t(0.5)
        f = [523.25, 587.33, 659.25, 783.99, 1046.5][int(que[-1])]
        return (np.sin(2 * np.pi * f * x) + 0.35 * np.sin(2 * np.pi * f * 4 * x) * np.exp(-x * 30)) * np.exp(-x * 9) * 0.42
    raise ValueError(que)


def pista_efectos(lista, dura, salida):
    todo = np.zeros(int(HZ * (dura + 1.5)))
    for s in lista:
        x = efecto(s["que"]) * s["vol"]
        i = max(0, int(s["t"] * HZ))
        todo[i:i + len(x)] += x[:len(todo) - i]
    todo = np.tanh(todo[:int(HZ * dura)] * 0.8)
    with wave.open(str(salida), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(HZ)
        w.writeframes((todo * 32000).astype("<i2").tobytes())


def mezclar(mudo, pista, efectos, musica, dura, salida, musica_db):
    """Voz a -16 LUFS; música y efectos por debajo. La música no se funde al final: el reel se repite sin corte."""
    if not musica:      # Mercado Libre: nuestra música pide nombrar al autor y ahí no se puede; van solo nuestros efectos
        voz, junta = [], f"[1:a]volume={-11 if pista else -3}dB,aresample=48000"
        if pista:
            junta += "[e];" + "".join(f"[{n}:a]atrim=start={p['desde']}:duration={p['dura'] + 0.15},asetpts=PTS-STARTPTS,aresample=48000,"
                                      f"adelay={int(p['en'] * 1000)}:all=1[v{n}];" for n, p in enumerate(pista, 2))
            junta += ("".join(f"[v{n}]" for n in range(2, len(pista) + 2)) + f"amix=inputs={len(pista)}:normalize=0:duration=longest,"
                      "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[v];[v][e]amix=inputs=2:normalize=0:duration=longest")
            voz = [x for p in pista for x in ("-i", p["mp3"])]
        return _correr(["ffmpeg", "-v", "error", "-y", "-i", mudo, "-i", efectos, *voz, "-filter_complex",
                        f"{junta},alimiter=limit=0.85:level=disabled,apad,atrim=duration={dura}[a]", "-map", "0:v", "-map", "[a]",
                        "-t", dura, "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", salida])
    mp3 = RAIZ / "assets" / "musica" / f"{musica}.mp3"
    sube = musica_db - _volumen_medio(mp3, dura)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", mudo, "-stream_loop", "3", "-i", mp3, "-i", efectos]
    f = [f"[1:a]atrim=duration={dura},volume={sube:.1f}dB,afade=t=in:d=0.15,afade=t=out:st={dura - 0.25:.2f}:d=0.25[m]",
         f"[2:a]volume={-11 if pista else -8}dB,aresample=48000[e]"]
    for n, p in enumerate(pista, 3):
        cmd += ["-i", p["mp3"]]
        f.append(f"[{n}:a]atrim=start={p['desde']}:duration={p['dura'] + 0.15},asetpts=PTS-STARTPTS,"
                 f"aresample=48000,adelay={int(p['en'] * 1000)}:all=1[v{n}]")
    if pista:
        f.append("".join(f"[v{n}]" for n in range(3, len(pista) + 3)) +
                 f"amix=inputs={len(pista)}:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[v]")
    f.append(("[v]" if pista else "") + f"[m][e]amix=inputs={3 if pista else 2}:normalize=0:duration=longest,"
             f"alimiter=limit=0.85,apad,atrim=duration={dura}[a]")
    _correr(cmd + ["-filter_complex", ";".join(f), "-map", "0:v", "-map", "[a]", "-t", dura, "-c:v", "libx264", "-preset",
                   "fast", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a",
                   "160k", "-ar", "48000", "-movflags", "+faststart", salida])


def huecos(video):
    """Momentos en que algo desaparece de golpe y vuelve igual (cuadro mal dibujado). Devuelve [(segundo, cuadros)]."""
    import numpy as np
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=54:96", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(crudo, np.uint8).reshape(-1, 96, 54, 3).astype(float)[:, :58]
    salto = np.abs(np.diff(a, axis=0)).mean((1, 2, 3))
    res = []
    for n in range(1, 30):
        vuelve = np.abs(a[n + 1:] - a[:-n - 1]).mean((1, 2, 3))
        res += [(round((i + 1) / 30, 2), n) for i in range(len(vuelve)) if salto[i] > 6 and salto[i + n] > 6 and vuelve[i] < 0.6 * min(salto[i], salto[i + n])]
    return res


def agendar(guion, nombre, video, fecha, base):
    """Pone el video con voz en el calendario, a las 19:00 de esa fecha."""
    if not base.is_relative_to(RAIZ):
        raise SystemExit("Los guiones privados (Club) no van al calendario: los sube el dueño cuando haya fecha")
    pistas = _correr(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(video)])
    if not (base / "voz" / nombre / "1.mp3").exists() or "audio" not in (pistas.stdout if isinstance(pistas.stdout, str) else pistas.stdout.decode()):
        raise SystemExit(f"{nombre}: sin voz no se agenda")
    items, clave = calendario.cargar(), f"{fecha}-reel"
    ya = next((i for i in items if i["id"] == clave), None)
    if ya and (ya["estado"] != "pendiente" or ya.get("fuente") != "reel-explica"):
        raise SystemExit(f"{clave}: ya hay otro reel ese día")
    destino = RAIZ / "contenido" / "media" / fecha / "reel.mp4"
    destino.parent.mkdir(parents=True, exist_ok=True)
    # el original queda afuera: en el repo va uno 40 % más liviano que se ve igual (SSIM 0,99); Instagram lo recomprime de todos modos
    _correr(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
             "-c:a", "copy", "-movflags", "+faststart", str(destino)])
    e = {"id": clave, "fecha": fecha, "hora": "19:00", "tipo": "REEL", "producto": guion.get("producto"),
         "imagenes": [str(destino.relative_to(RAIZ))], "caption": armar_caption(guion["caption"]), "estado": "pendiente",
         "mascota": "carpi", "fuente": "reel-explica", "guion": nombre, "musica": guion["musica"], "voz": True}
    e["etiquetas"] = etiquetas.para_nueva(e, {"plantilla": "explica", "carpi": True, "voz": True})
    calendario.guardar([i for i in items if i["id"] != clave] + [e])
    print(f"{clave}: agendado")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("guion")
    ap.add_argument("--hoja", help="solo cuadros sueltos, en esta carpeta")
    ap.add_argument("--tiempos", help="con --hoja: segundos separados por coma")
    ap.add_argument("--salida")
    ap.add_argument("--agendar", metavar="AAAA-MM-DD", help="con --video: lo pone en el calendario ese día")
    ap.add_argument("--video")
    a = ap.parse_args()
    if not a.hoja and not a.salida and not (a.agendar and a.video):
        ap.error("falta --salida, --hoja, o --agendar con --video")
    guion, nombre = yaml.safe_load(Path(a.guion).read_text(encoding="utf-8")), Path(a.guion).stem
    base = Path(a.guion).resolve().parent
    if a.agendar:
        return agendar(guion, nombre, Path(a.video), a.agendar, base)
    r, pista = armar(guion, nombre, base)
    env = {**os.environ, "PAGINA": PAGINA}
    if not base.is_relative_to(RAIZ):      # guion privado (Club): sus escenas y pantallas se sirven desde su carpeta, sin copiarlas acá
        env["PRIVADO"] = str(base)
    with tempfile.TemporaryDirectory() as tmp:
        g = Path(tmp) / "guion.json"
        g.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        orden = lambda sal, *x: ["node", str(MOTOR / "render.cjs"), str(g), str(sal), *x]
        if a.hoja:
            Path(a.hoja).mkdir(parents=True, exist_ok=True)
            if a.tiempos:
                env.update(TIEMPOS=a.tiempos, CUADROS=str(len(a.tiempos.split(","))))
            p = subprocess.run(orden(Path(a.hoja) / nombre, "hoja"), env=env, capture_output=True, text=True)
            if p.returncode or p.stderr:
                raise SystemExit(p.stderr[-1500:])
            print(f"{nombre}: {r['dura']:.1f} s", [(e["a"], e["b"]) for e in r["escenas"]])
            return
        ps = [subprocess.Popen(orden(f"{tmp}/p", "video", str(k), "3"), env=env) for k in range(3)]
        if any(p.wait() for p in ps):
            raise SystemExit(f"{nombre}: falló el dibujo")
        (Path(tmp) / "l.txt").write_text("".join(f"file {tmp}/p-{k}.mp4\n" for k in range(3)))
        _correr(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/l.txt", "-c", "copy", f"{tmp}/mudo.mp4"])
        pista_efectos(json.loads(Path(f"{tmp}/p-sonidos.json").read_text()), r["dura"], f"{tmp}/efectos.wav")
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        # sin voz, la música puede ir más arriba; con voz, siempre baja (decisión del dueño)
        mezclar(f"{tmp}/mudo.mp4", pista, f"{tmp}/efectos.wav", guion["musica"], r["dura"], a.salida, -27 if pista else -22)
    print(f"{nombre}: {a.salida}, {r['dura']:.1f} s, {'con voz' if pista else 'SIN VOZ (borrador)'}")
    if h := huecos(a.salida):
        print(f"{nombre}: OJO, mirar estos momentos, algo desaparece y vuelve (segundo, cuadros): {h}")


if __name__ == "__main__":
    main()
