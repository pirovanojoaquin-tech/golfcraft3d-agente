"""Edición de los reels de golf: que cada video tenga su propio montaje (pedido del dueño, 17/12/2026).

Vale para los reels de Carpi (agente/reel_ia.py) y para los reels "en uso" (agente/clip.py). Según la
**atmósfera** del video (navideño, gracioso, épico, tranquilo, tutorial) se elige una combinación de:
- **transiciones** entre escenas: corte seco, fundido, flash, zoom, whip pan, deslizamiento, match (disolvencia);
- **movimiento de cámara** en las imágenes fijas: push-in, pull-out, paneo, ken burns, shake leve;
- **plantilla de textos**: caja, banda, borde (sin caja) o etiqueta; con su animación (fundido, sube, entra de costado);
- **ritmo** (rápido, medio, lento) y, en los reels en uso, el **orden** de las escenas del final;
- **música** de la atmósfera (ver MUSICA), nunca el mismo tema que el reel anterior.
La combinación usada se registra en el calendario (`edicion` y `musica` de la entrada del reel) y la siguiente
nunca repite la del reel anterior.

Audio (los dos tipos de reel): la música baja sola cuando habla Carpi (ducking con sidechaincompress, la música
~12-15 dB debajo de la voz), fade-in y fade-out en los bordes, efectos de sonido por debajo de la voz y al final
**loudnorm en 2 pasadas** a -14 LUFS integrado y -1 dB de pico verdadero (`normalizar_audio`).

Uso:
    python -m agente.edicion elegir --atmosfera navideno [--preferida jingle-bells-calm]
    python -m agente.edicion medir contenido/media/2026-12-21/reel.mp4     # LUFS y pico del archivo
"""
import argparse
import hashlib
import itertools
import json
import re
import subprocess

from . import calendario
from .calendario import RAIZ

MUSICA_DIR = RAIZ / "assets" / "musica"

# Pistas CC BY de Kevin MacLeod por atmósfera (créditos en assets/musica/creditos.yaml)
MUSICA = {
    "navideno": ["jingle-bells-calm", "deck-the-halls", "silent-night"],
    "gracioso": ["fluffing-a-duck", "monkeys-spinning-monkeys", "sneaky-snitch"],
    "epico": ["heroic-age", "five-armies"],
    "tranquilo": ["carefree", "wallpaper", "bossa-antigua", "lobby-time"],
    "tutorial": ["local-forecast", "life-of-riley", "hyperfun"],
}

# nombre -> (transición de ffmpeg xfade, duración en s)
TRANSICIONES = {
    "corte": ("fade", 0.04),
    "fundido": ("fade", 0.45),
    "flash": ("fadewhite", 0.3),
    "zoom": ("zoomin", 0.35),
    "whip": ("smoothleft", 0.22),
    "deslizar": ("slideup", 0.4),
    "match": ("dissolve", 0.5),
}
MOVIMIENTOS = ["push_in", "pull_out", "paneo", "ken_burns", "shake"]
TEXTOS = {  # plantilla -> animación de entrada
    "caja": "fundido", "banda": "entra", "borde": "sube", "etiqueta": "sube",
}

ATMOSFERAS = {
    "navideno": {"transiciones": ["flash", "fundido", "zoom", "deslizar"], "movimientos": ["ken_burns", "push_in", "paneo"],
                 "textos": ["caja", "etiqueta", "borde"], "ritmo": ["medio", "lento"]},
    "gracioso": {"transiciones": ["corte", "whip", "flash", "zoom"], "movimientos": ["shake", "push_in", "paneo"],
                 "textos": ["borde", "etiqueta", "banda"], "ritmo": ["rapido", "medio"]},
    "epico": {"transiciones": ["flash", "zoom", "corte"], "movimientos": ["push_in", "shake", "ken_burns"],
              "textos": ["banda", "borde"], "ritmo": ["rapido"]},
    "tranquilo": {"transiciones": ["fundido", "deslizar", "match"], "movimientos": ["ken_burns", "paneo", "pull_out"],
                  "textos": ["caja", "etiqueta"], "ritmo": ["lento", "medio"]},
    "tutorial": {"transiciones": ["deslizar", "corte", "fundido"], "movimientos": ["push_in", "paneo"],
                 "textos": ["banda", "caja"], "ritmo": ["medio"]},
}
RITMO = {"rapido": 0.88, "medio": 1.0, "lento": 1.12}  # escala de duración (reels sin voz) y de transiciones
ALIAS = {"navideño": "navideno", "navidad": "navideno", "humor": "gracioso", "torneo": "epico", "épico": "epico",
         "chill": "tranquilo", "relajado": "tranquilo", "entrenamiento": "tutorial"}


def normal(atmosfera):
    a = (atmosfera or "tranquilo").lower()
    a = ALIAS.get(a, a)
    return a if a in ATMOSFERAS else "tranquilo"


def atmosfera_por_fecha(fecha=None):
    from . import temporada
    clave, _ = temporada.actual(fecha)
    return "navideno" if clave == "navidad" else "tranquilo"


def reels_previos(antes_de=None):
    """Entradas REEL del calendario anteriores a `antes_de` (id de un reel; si no está, todas), de la más vieja
    a la más nueva."""
    reels = sorted((i for i in calendario.cargar() if i.get("tipo") == "REEL"), key=lambda i: (i["fecha"], i["hora"]))
    propio = next((i for i in reels if i["id"] == antes_de), None)
    if propio:
        reels = [i for i in reels if (i["fecha"], i["hora"]) < (propio["fecha"], propio["hora"])]
    return [i for i in reels if i["id"] != antes_de]


def clave(e):
    return f"{e['transicion']}+{e['movimiento']}+{e['textos']}+{e['ritmo']}"


def aprendido(reel_id=None):
    """Pesos de los reels y rama de la prueba A/B (contenido/aprendizajes.json, AGENTE.md > Aprendizaje automático)."""
    try:
        from . import aprendizaje
        apr = aprendizaje.cargar()
    except Exception:
        return {}, None
    pesos = (apr.get("pesos") or {}).get("reel") or {}
    ab = None
    p = apr.get("prueba")
    item = next((i for i in calendario.cargar() if i["id"] == reel_id), None) if reel_id else None
    if p and p.get("formato") == "reel" and item and p["desde"] <= item["fecha"] <= p["hasta"]:
        en_prueba = sorted(i["id"] for i in calendario.cargar() if i.get("tipo") == "REEL"
                           and p["desde"] <= i["fecha"] <= p["hasta"])
        ab = aprendizaje.rama(item["fecha"], "reel", apr, indice=en_prueba.index(reel_id))
    return pesos, ab


def elegir(atmosfera=None, reel_id=None, preferida=None):
    """Combinación de edición + música para un reel, distinta de la del reel anterior.

    Aprendizaje automático: entre las combinaciones permitidas por la atmósfera, prefiere las transiciones,
    movimientos, textos y ritmos que mejor rindieron (pesos de contenido/aprendizajes.json) sin repetir nunca la
    combinación del reel anterior; si hay una prueba A/B de reels, fija la rama que le toca a este reel."""
    atm = normal(atmosfera)
    a = ATMOSFERAS[atm]
    previos = reels_previos(reel_id)
    ant = next((i for i in reversed(previos) if i.get("edicion")), None)
    ant_e = ant["edicion"] if ant else {}
    combos = [dict(atmosfera=atm, transicion=t, movimiento=m, textos=x, ritmo=r)
              for t, m, x, r in itertools.product(a["transiciones"], a["movimientos"], a["textos"], a["ritmo"])]
    pesos, ab = aprendido(reel_id)
    if ab and ab["dimension"] in ("transicion", "movimiento", "textos", "ritmo"):
        forzadas = [c for c in combos if c[ab["dimension"]] == ab["valor"]]
        if forzadas:
            combos = forzadas
        else:
            ab = None
    usadas = [clave(i["edicion"]) for i in previos if i.get("edicion")]
    semilla = reel_id or ""

    def bono(c):  # suma de log(peso) de lo aprendido (0 = sin datos)
        import math
        return sum(math.log(float((pesos.get(k) or {}).get(c[k], 1.0))) for k in ("transicion", "movimiento", "textos", "ritmo"))

    def puntaje(c):  # nunca la del anterior; menos coincidencias; lo que mejor rinde y lo menos usado; semilla
        iguales = sum(c[k] == ant_e.get(k) for k in ("transicion", "movimiento", "textos", "ritmo"))
        h = int(hashlib.md5((semilla + clave(c)).encode()).hexdigest(), 16) % 1000
        return (clave(c) == clave(ant_e) if ant_e else False, iguales,
                round(0.15 * usadas.count(clave(c)) - bono(c), 3), h)

    e = min(combos, key=puntaje)
    e["transiciones"] = _rotar(a["transiciones"], e["transicion"])
    e["movimientos"] = _rotar(a["movimientos"], e["movimiento"])
    e["musica"] = elegir_musica(atm, preferida, previos, pesos.get("musica"))
    if ab:
        e["prueba"] = f"{ab['id']}:{ab['rama']}"
    return e


def _rotar(lista, primero):
    i = lista.index(primero)
    return lista[i:] + lista[:i]


def elegir_musica(atmosfera, preferida=None, previos=None, pesos=None):
    previos = reels_previos() if previos is None else previos
    ultima = next((i.get("musica") for i in reversed(previos) if i.get("musica")), None)
    existe = lambda m: (MUSICA_DIR / f"{m}.mp3").exists()  # noqa: E731
    if preferida and preferida != ultima and existe(preferida):
        return preferida
    usos = [i.get("musica") for i in previos]
    pool = [m for m in MUSICA[normal(atmosfera)] if m != ultima and existe(m)] or \
        [m.stem for m in sorted(MUSICA_DIR.glob("*.mp3")) if m.stem != ultima]
    # aprendizaje: las pistas que rindieron claramente peor quedan afuera si hay otras
    pool = [m for m in pool if float((pesos or {}).get(m, 1.0)) >= 0.8] or pool
    # la menos usada últimamente
    return min(pool, key=lambda m: (max((k for k, u in enumerate(usos) if u == m), default=-1), pool.index(m)))


def transicion(e, i):
    """xfade y duración de la transición i (rota por la lista de la atmósfera)."""
    nombre = e["transiciones"][i % len(e["transiciones"])] if e.get("transiciones") else e.get("transicion", "fundido")
    xf, d = TRANSICIONES[nombre]
    return nombre, xf, round(d * (1 if nombre == "corte" else RITMO[e.get("ritmo", "medio")]), 2)


def movimiento(e, i):
    lista = e.get("movimientos") or [e.get("movimiento", "push_in")]
    return lista[i % len(lista)]


def registrar(reel_id, e, ambiente=None, extra=None):
    """Anota en la entrada del calendario la edición y la música usadas (para no repetirlas en el próximo)."""
    items = calendario.cargar()
    for i in items:
        if i["id"] == reel_id:
            i["edicion"] = {k: e[k] for k in ("atmosfera", "transicion", "movimiento", "textos", "ritmo")}
            i["musica"] = e["musica"]
            if e.get("prueba"):  # rama de la prueba A/B (aprendizaje automático)
                i.setdefault("etiquetas", {})["prueba"] = e["prueba"]
            if ambiente:
                i["ambiente"] = ambiente
            i.update(extra or {})
            calendario.guardar(items)
            return True
    return False


# ---------- audio ----------

def filtro_ducking(musica, voz, salida, sfx=()):
    """Filtro de ffmpeg: música (y efectos) con ducking por la voz. `musica`/`voz` son etiquetas de entrada
    ya recortadas y con fades; deja `[salida]`. La música queda ~12-15 dB debajo de la voz mientras Carpi habla."""
    f = ""
    bus = musica
    if sfx:  # los efectos van en el bus de la música: también bajan cuando habla Carpi
        f += f"{musica}{''.join(sfx)}amix=inputs={1 + len(sfx)}:duration=first:normalize=0[bus];"
        bus = "[bus]"
    f += (f"{voz}asplit=2[vz][vc];"
          f"{bus}[vc]sidechaincompress=threshold=0.025:ratio=7:attack=15:release=450:knee=3[duck];"
          f"[duck][vz]amix=inputs=2:duration=first:normalize=0{salida}")
    return f


MUSICA_DB, VOZ_DB = -20.0, -16.5  # volumen medio al que se llevan la música y la voz antes de mezclar


def ganancia(archivo, objetivo):
    """dB a sumarle a `archivo` para que su volumen medio quede en `objetivo` (las pistas van de -16 a -35 dB).
    Con música a -20 y voz a -16,5, el ducking deja la música ~13-14 dB debajo de la voz (medido el 17/12/2026)."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(archivo), "-af", "volumedetect", "-f", "null",
                        "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    return round(objetivo - float(m.group(1)), 1) if m else 0.0


def medir(archivo):
    """LUFS integrado, pico verdadero y rango (primera pasada de loudnorm)."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(archivo), "-af",
                        "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        raise RuntimeError(f"loudnorm no midió {archivo}: {r.stderr[-400:]}")
    return json.loads(m.group(0))


def normalizar_audio(mp4):
    """Loudnorm en 2 pasadas a -14 LUFS / -1 dBTP sobre el audio del mp4 (el video se copia tal cual)."""
    m = medir(mp4)
    tmp = mp4.with_name(mp4.stem + ".norm.mp4")
    # objetivo de pico -1,5 en la pasada final: el AAC sube ~0,3-0,5 dB, así el archivo queda en -1 dBTP o menos
    filtro = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
              f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:"
              f"linear=true,alimiter=limit=0.76:level=false,aresample=44100")  # tope: los golpes cortos pasaban de -1 dBTP
    r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", str(mp4), "-c:v", "copy", "-af", filtro,
                        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(tmp)], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"loudnorm falló: {r.stderr[-400:]}")
    tmp.replace(mp4)
    f = medir(mp4)
    return {"lufs": float(f["input_i"]), "pico": float(f["input_tp"])}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("elegir")
    e.add_argument("--atmosfera")
    e.add_argument("--reel")
    e.add_argument("--preferida")
    m = sub.add_parser("medir")
    m.add_argument("archivo")
    a = ap.parse_args()
    if a.cmd == "elegir":
        print(json.dumps(elegir(a.atmosfera, a.reel, a.preferida), ensure_ascii=False, indent=2))
    else:
        r = medir(a.archivo)
        print(f"{float(r['input_i']):.1f} LUFS integrado · pico {float(r['input_tp']):.1f} dBTP · LRA {r['input_lra']}")


if __name__ == "__main__":
    main()
