"""Reels de Carpi hablando hechos con Higgsfield (prueba de 3 días, 20-22/12/2026): del video crudo al reel final.

Higgsfield devuelve un video vertical con Carpi hablando (boca sincronizada con su voz). Este script lo convierte
en un reel de la marca con agente/reel_ia.py:
  - corta el video en los tramos de Carpi y mete en el medio las FOTOS REALES del producto (`producto_real` del
    guion), sin romper la sincronización: el video retoma en el segundo exacto en que iría;
  - subtítulos de 1-2 palabras con el texto EXACTO del guion, con los tiempos sacados de la voz (faster-whisper);
  - música del ambiente con ducking bajo la voz, cortes secos y el cierre con el render real del producto.

Uso:
    python -m agente.reel_higgsfield armar <n o slug> --video crudo.mp4 [--voz voz.mp3] [--fecha 2026-12-24]
                                                       [--agendar] [--salida otra/ruta.mp4]
    python -m agente.reel_higgsfield lista          # los reels de contenido/reels-higgsfield/guiones.yaml

Guiones: contenido/reels-higgsfield/guiones.yaml · Crudos y guion final: assets/mascota/reels/higgsfield/<slug>/
"""
import argparse
import difflib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import yaml

from . import calendario, credito
from .calendario import RAIZ

GUIONES = RAIZ / "contenido" / "reels-higgsfield" / "guiones.yaml"
CARPETA = RAIZ / "assets" / "mascota" / "reels" / "higgsfield"
CORTE = 0.04  # duración de la transición "corte" (agente/edicion.py): se descuenta para no perder la sincronía

# ambientes del guion -> catálogo de agente/reel_ia.py (paleta, música y subtítulos)
AMBIENTE = {
    "escritorio-tarde": "living", "patio-verano-navidad": "patio-navidad-verano", "living-alfombra-putt": "living",
    "pileta-verano": "verano-pileta", "oficina-mañana": "club-house", "ventana-plantas": "living",
    "entrada-casa": "living", "terraza-fin-de-año": "patio-navidad-verano", "mesa-de-juego": "club-house",
    "estudio-recuerdos": "club-house", "escritorio-casa": "living", "oficina-pausa": "club-house",
    "cancha-mañana": "green-atardecer", "green-mañana": "green-atardecer", "alfombra-living-noche": "living",
}


def cargar():
    return yaml.safe_load(GUIONES.read_text(encoding="utf-8"))


def buscar(clave):
    reels = cargar()["reels"]
    if str(clave).isdigit():
        return int(clave), reels[int(clave) - 1]
    for i, r in enumerate(reels, 1):
        if r["producto"] == clave:
            return i, r
    raise SystemExit(f"No hay guion para {clave}")


def duracion(f):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(f)], capture_output=True, text=True).stdout)


def texto_limpio(narracion):
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", narracion)).strip()


def _norm(p):
    p = unicodedata.normalize("NFD", p.lower())
    return re.sub(r"[^a-z0-9ñ]", "", "".join(c for c in p if unicodedata.category(c) != "Mn"))


def recortar_silencios(voz, maximo=0.6, ruido="-35dB"):
    """Acorta las pausas largas de la voz (>0,7 s) a `maximo` segundos: si no, Carpi queda moviendo la boca en
    silencio (lo notó el dueño en el reel del 24/12). Reescribe el mp3."""
    salida = subprocess.run(["ffmpeg", "-v", "info", "-i", str(voz), "-af", f"silencedetect=noise={ruido}:d=0.7",
                             "-f", "null", "-"], capture_output=True, text=True).stderr
    ini = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", salida)]
    fin = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", salida)]
    total = duracion(voz)
    cortes = [(a + maximo / 2, b - maximo / 2) for a, b in zip(ini, fin) if a > 0.05 and b < total - 0.05]
    if not cortes:
        return 0.0
    tramos, t = [], 0.0
    for a, b in cortes:
        tramos.append((t, a))
        t = b
    tramos.append((t, total))
    filtros = "".join(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS[a{i}];" for i, (a, b) in enumerate(tramos))
    filtros += "".join(f"[a{i}]" for i in range(len(tramos))) + f"concat=n={len(tramos)}:v=0:a=1"
    tmp = Path(voz).with_suffix(".tmp.mp3")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(voz), "-filter_complex", filtros, "-ar", "44100",
                    "-b:a", "160k", str(tmp)], check=True)
    tmp.replace(voz)
    return round(sum(b - a for a, b in cortes), 2)


def palabras(voz, narracion):
    """Tiempos de cada palabra (faster-whisper) con el texto EXACTO del guion (whisper se equivoca en "Caddie")."""
    import numpy as np
    from faster_whisper import WhisperModel
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(voz), "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True).stdout
    modelo = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = modelo.transcribe(np.frombuffer(raw, np.float32), language="es", word_timestamps=True)
    oidas = [w for s in segs for w in s.words]
    guion = texto_limpio(narracion).split()
    a, b = [_norm(w.word) for w in oidas], [_norm(w) for w in guion]
    tiempos = [None] * len(guion)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "delete" or j1 == j2:
            continue
        ini = oidas[i1].start if i1 < len(oidas) else (oidas[-1].end if oidas else 0)
        fin = oidas[i2 - 1].end if i2 > i1 else ini + 0.3 * (j2 - j1)
        if op == "equal" or (i2 - i1) == (j2 - j1):
            for k in range(j2 - j1):
                w = oidas[i1 + k]
                tiempos[j1 + k] = (w.start, w.end)
        else:  # reparte el tramo en proporción al largo de cada palabra del guion
            largos = [max(len(x), 1) for x in b[j1:j2]]
            t = ini
            for k, l in enumerate(largos):
                d = (fin - ini) * l / sum(largos)
                tiempos[j1 + k] = (t, t + d)
                t += d
    return [{"text": w, "start": round(t[0], 2), "end": round(t[1], 2), "type": "word"}
            for w, t in zip(guion, tiempos) if t]


def escenas(r, total):
    """Tramos de Carpi (video) y cortes con la foto real (imagen), en el tiempo real de la voz."""
    planos = r["planos"]
    previsto = sum(p["dur"] for p in planos)
    escala = total / previsto
    # agrupa planos seguidos de Carpi en un solo tramo de video
    bloques = []
    for p in planos:
        tipo = "imagen" if p["tipo"] == "producto_real" else "video"
        if bloques and bloques[-1]["tipo"] == tipo == "video":
            bloques[-1]["dur"] += p["dur"] * escala
        else:
            bloques.append({"tipo": tipo, "dur": p["dur"] * escala, "plano": p})
    out, t = [], 0.0
    for k, bl in enumerate(bloques):
        ultimo = k == len(bloques) - 1
        dur = round(bl["dur"] + (0.4 if ultimo else 0), 2)  # el último tramo cubre la cola de la voz
        if bl["tipo"] == "video":
            e = {"video": None, "desde": round(t, 2), "dur": dur}
        else:
            e = {"imagen": bl["plano"]["imagen"], "dur": dur, "mov": "push_in",
                 "texto": bl["plano"].get("texto")}
        if k == 0:
            e["texto"] = r.get("gancho")
        out.append({k2: v for k2, v in e.items() if v is not None or k2 == "video"})
        t += dur - CORTE
    return out


def es_propio(info):
    """Un modelo CC0 no obliga a nombrar al autor, pero tampoco es diseño nuestro: no se dice "propio"."""
    return info.get("origen") == "propio"


def cierre(slug):
    info = yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8"))
    pngs = RAIZ / "productos" / slug / "fotos" / "png"
    color = (info.get("colores") or ["blanco"])[0]
    png = f"{color}.png" if (pngs / f"{color}.png").exists() else "blanco.png"
    return info, {"producto": slug, "png": png, "titulo": info["nombre"],
                  "sub": credito.linea(info) or ("Diseño propio GolfCraft3D" if es_propio(info) else "Impreso por GolfCraft3D"),
                  "cta": "Link en la bio", "dur": 3.6}


def caption(r, info):
    autor = credito.linea(info)
    tags = "#golf #golfargentina #carpincho #golfcraft3d #impresion3d #regalosdegolf"
    firma = (autor + ". Impreso por GolfCraft3D" if autor
             else "Diseño exclusivo GolfCraft3D" if es_propio(info) else "Impreso por GolfCraft3D")
    return (f"{r['gancho']} 🏌️\n\n{texto_limpio(r['narracion'])}\n\n{info['nombre']} · "
            f"{firma}, en el color que quieras.\n{tags}")


def armar(clave, video, voz=None, fecha=None, agendar=False, salida=None):
    n, r = buscar(clave)
    slug = r["producto"]
    fecha = fecha or r.get("fecha_sugerida")
    carpeta = CARPETA / slug
    carpeta.mkdir(parents=True, exist_ok=True)
    crudo = carpeta / "carpi-habla.mp4"
    if Path(video).resolve() != crudo.resolve():
        shutil.copy(video, crudo)
    voz_final = carpeta / "voz.mp3"
    if voz:
        shutil.copy(voz, voz_final)
    else:  # la voz sale del propio video (Seedance la genera sincronizada con la boca)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", crudo, "-vn", "-ac", "1", "-ar", "44100", "-b:a", "160k",
                        voz_final], check=True)
    quitado = recortar_silencios(voz_final)
    if quitado:
        print(f"Silencios largos recortados: {quitado} s")
    total = min(duracion(voz_final), duracion(crudo))
    pal = palabras(voz_final, r["narracion"])
    (carpeta / "palabras.json").write_text(json.dumps(pal, ensure_ascii=False, indent=1), encoding="utf-8")
    esc = escenas(r, total)
    for e in esc:
        if "video" in e:
            e["video"] = str(crudo.relative_to(RAIZ))
    info, c = cierre(slug)
    reel_id = f"{fecha}-reel"
    g = {"id": reel_id, "salida": salida or f"contenido/media/{fecha}/reel.mp4",
         "ambiente": AMBIENTE.get(r.get("ambiente"), "living"),
         "voz": str(voz_final.relative_to(RAIZ)), "subtitulos": str((carpeta / "palabras.json").relative_to(RAIZ)),
         "voz_desde": 0, "edicion": {"transiciones": ["corte"]}, "escenas": esc, "cierre": c,
         "fuente": f"Higgsfield (prueba de 3 días), guion n.º {n} de contenido/reels-higgsfield/guiones.yaml"}
    ruta = carpeta / "guion.yaml"
    ruta.write_text(yaml.safe_dump(g, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if agendar:
        items = calendario.cargar()
        if not any(i["id"] == reel_id for i in items):
            items.append({"id": reel_id, "fecha": fecha, "hora": "19:00", "tipo": "REEL", "producto": slug,
                          "imagenes": [g["salida"]], "caption": caption(r, info), "estado": "pendiente",
                          "mascota": "carpi", "fuente": "higgsfield", "ambiente": g["ambiente"]})
            items.sort(key=lambda i: (i["fecha"], i.get("hora", "")))
            calendario.guardar(items)
    from . import reel_ia
    reel_ia.generar(ruta, cuadros=True)
    print(f"Listo: {g['salida']} ({total:.1f} s de voz) · guion {ruta.relative_to(RAIZ)}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("armar")
    a.add_argument("clave")
    a.add_argument("--video", required=True)
    a.add_argument("--voz")
    a.add_argument("--fecha")
    a.add_argument("--agendar", action="store_true")
    a.add_argument("--salida")
    sub.add_parser("lista")
    x = ap.parse_args()
    if x.cmd == "lista":
        for i, r in enumerate(cargar()["reels"], 1):
            print(i, r["producto"], r.get("fecha_sugerida", "(catálogo)"))
    else:
        armar(x.clave, x.video, x.voz, x.fecha, x.agendar, x.salida)


if __name__ == "__main__":
    main()
