"""Clips de IA (image-to-video) a partir de la imagen en uso, con control cuadro por cuadro (desde 17/12/2026).

Regla del dueño: **el producto no puede deformarse ni cambiar de forma.** Por eso el punto de partida es siempre
la imagen en uso con la pieza 3D exacta (agente/en_uso.py) y cada clip pasa por `revisar`: se busca el producto
del primer cuadro en todos los demás; si en algún cuadro ya no se parece (se estiró, se derritió, cambió de
forma o desapareció), el clip se descarta y se regenera (hasta 2 intentos). Lo que pasa, va a reel con
`python -m agente.clip ... --clips`.

Proveedor: fal.ai (Kling 2.6 Pro image-to-video, ~USD 0,07 por segundo sin audio = ~USD 0,35 por clip de 5 s).
Necesita el secreto FAL_KEY en GitHub (Settings → Secrets → Actions). Sin FAL_KEY no se genera nada y el reel
sale igual, solo con las escenas propias (agente/clip.py). Si el dueño pasa Magnific a un plan pago, la rutina de
los miércoles puede generar el clip con el conector (video_generate) y dejarlo en
contenido/media/<fecha>/clips/; `revisar` se usa igual.

Uso:
    python -m agente.clip_ia generar <slug> --salida contenido/media/2026-12-17/clips/1.mp4 [--movimiento lento]
    python -m agente.clip_ia revisar <clip.mp4> <slug>      # solo el control (sirve para clips de cualquier origen)
    python -m agente.clip_ia revisar <reel.mp4> <slug> --desde 13.5 --hasta 15.8 --caja 113,568,928,1063
                                                            # un tramo de un reel montado (ej: reels de Carpi)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import requests
import yaml
from PIL import Image

from .calendario import RAIZ

MODELO = "fal-ai/kling-video/v2.6/pro/image-to-video"
COSTO_SEG = 0.07  # USD por segundo (fal, sin audio; revisar el precio en fal.ai si cambia)
UMBRAL = 0.80     # parecido mínimo del producto en cada cuadro (0..1): tono de gris y bordes, el peor de los dos

# Movimientos que mantienen el producto quieto: la cámara se mueve, el objeto no. Las manos que lo tocan son lo que
# más deforma; se usan solo si el control las deja pasar.
MOVIMIENTOS = {
    "lento": "Slow cinematic dolly-in toward the object, gentle parallax, soft natural light flicker.",
    "orbita": "Slow cinematic arc around the object from left to right, shallow depth of field.",
    "mano": "A hand enters the frame and gently picks up the object, then holds it towards the camera.",
}
REGLAS = ("The object is a rigid 3D-printed plastic part: it keeps exactly the same shape, size, colors, slots and "
          "proportions in every frame. It never bends, melts, morphs or changes. Photorealistic, no text, no logos.")
NEGATIVO = "deformation, morphing, melting, warping, extra parts, changing shape, text, watermark, logo, blurry"


def _cv2():
    try:
        import cv2
        return cv2
    except ImportError:
        sys.exit("Falta opencv: pip install opencv-python-headless")


def cuadros(video, cada=2):
    cv2 = _cv2()
    cap = cv2.VideoCapture(str(video))
    out, i = [], 0
    while True:
        ok, f = cap.read()
        if not ok:
            break
        if i % cada == 0:
            out.append(f)
        i += 1
    cap.release()
    return out


def caja_producto(slug, tam):
    """Caja del producto en la imagen en uso, llevada al tamaño `tam` del primer cuadro del clip."""
    from .clip import capas_en_uso
    _, uso, _, _, caja, _ = capas_en_uso(slug)
    # el clip sale de la imagen en uso recortada/escalada por el proveedor: se asume "cover" centrado
    W, H = uso.size
    w, h = tam
    e = max(w / W, h / H)
    dx, dy = (W * e - w) / 2, (H * e - h) / 2
    x0, y0, x1, y1 = caja
    return [round(x0 * e - dx), round(y0 * e - dy), round(x1 * e - dx), round(y1 * e - dy)]


def revisar(video, slug, hoja=None, umbral=UMBRAL, caja=None):
    """Control cuadro por cuadro. Devuelve (ok, puntajes). Con `hoja`, guarda una hoja de contacto para mirarla.
    `caja` (x0, y0, x1, y1 en el primer cuadro) sirve para tramos de un reel ya montado (ej: el producto en un reel
    de Carpi), donde el producto no está en la posición de la imagen en uso."""
    cv2 = _cv2()
    fs = cuadros(video)
    if len(fs) < 5:
        return False, []
    h, w = fs[0].shape[:2]
    x0, y0, x1, y1 = caja or caja_producto(slug, (w, h))
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    gris = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fs]
    # bordes suavizados: miden la forma (una pieza estirada o derretida cambia sus contornos aunque el color siga)
    bordes = [cv2.GaussianBlur(cv2.Canny(g, 60, 160), (0, 0), 2.5) for g in gris]
    puntajes = []
    for k in range(1, len(gris)):
        peor = 1.0
        for capa in (gris, bordes):
            plantilla, g, mejor = capa[0][y0:y1, x0:x1], capa[k], -1.0
            # el producto puede acercarse o alejarse con la cámara: se prueba en varias escalas, de a 2 % (con
            # productos grandes en cuadro, un 2-3 % de diferencia de escala ya baja mucho el parecido de los bordes)
            for e in np.arange(0.74, 1.52, 0.02):
                t = cv2.resize(plantilla, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
                if t.shape[0] >= g.shape[0] or t.shape[1] >= g.shape[1] or min(t.shape) < 12:
                    continue
                mejor = max(mejor, float(cv2.minMaxLoc(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED))[1]))
            peor = min(peor, mejor)
        puntajes.append(round(peor, 3))
    ok = min(puntajes) >= umbral
    if hoja:
        idx = np.linspace(0, len(fs) - 1, 8).astype(int)
        tiras = [Image.fromarray(cv2.cvtColor(fs[i], cv2.COLOR_BGR2RGB)).resize((240, round(240 * h / w))) for i in idx]
        lienzo = Image.new("RGB", (240 * len(tiras), tiras[0].height))
        for k, t in enumerate(tiras):
            lienzo.paste(t, (240 * k, 0))
        lienzo.save(hoja)
    return ok, puntajes


def _fal(metodo, url, **kw):
    clave = os.environ.get("FAL_KEY")
    if not clave:
        raise SystemExit("Sin FAL_KEY: no se generan clips de IA (el reel sale con las escenas propias).")
    r = requests.request(metodo, url, headers={"Authorization": f"Key {clave}"}, timeout=60, **kw)
    r.raise_for_status()
    return r.json()


def generar_uno(imagen_url, prompt, salida, segundos=5):
    """Un clip image-to-video en fal (cola asíncrona). Devuelve la ruta del mp4."""
    pedido = _fal("POST", f"https://queue.fal.run/{MODELO}", json={
        "prompt": prompt, "image_url": imagen_url, "duration": str(segundos), "negative_prompt": NEGATIVO,
        "generate_audio": False})
    estado_url, resp_url = pedido["status_url"], pedido["response_url"]
    for _ in range(120):  # hasta ~20 min
        time.sleep(10)
        if _fal("GET", estado_url).get("status") == "COMPLETED":
            break
    else:
        raise RuntimeError("fal: el clip no terminó a tiempo")
    video = _fal("GET", resp_url)["video"]["url"]
    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_bytes(requests.get(video, timeout=120).content)
    return salida


def generar(slug, salida, movimiento="lento", intentos=2, repo=None):
    """Genera, revisa y (si falla) regenera. Devuelve la ruta del clip aprobado o None. Anota el costo."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY")
    rama = os.environ.get("GITHUB_REF_NAME", "main")
    imagen_url = f"https://raw.githubusercontent.com/{repo}/{rama}/productos/{slug}/fotos/en-uso.jpg"
    info = yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8"))
    prompt = f"{MOVIMIENTOS.get(movimiento, movimiento)} The object is a {info['nombre']} ({info.get('descripcion', '')[:160]}). {REGLAS}"
    salida = Path(salida)
    gastado = 0.0
    for n in range(1, intentos + 1):
        tmp = salida.with_name(f"{salida.stem}-intento{n}.mp4")
        generar_uno(imagen_url, prompt, tmp)
        gastado += 5 * COSTO_SEG
        ok, p = revisar(tmp, slug, hoja=tmp.with_suffix(".jpg"))
        print(f"{slug} intento {n}: {'APROBADO' if ok else 'DESCARTADO'} (mínimo {min(p) if p else 0})")
        if ok:
            tmp.rename(salida)
            tmp.with_suffix(".jpg").rename(salida.with_suffix(".jpg"))
            break
        tmp.unlink()
    else:
        salida = None
    registro = RAIZ / "contenido" / "clips-ia.json"
    datos = json.loads(registro.read_text()) if registro.exists() else []
    datos.append({"fecha": time.strftime("%Y-%m-%d"), "producto": slug, "usd": round(gastado, 2),
                  "aprobado": bool(salida)})
    registro.write_text(json.dumps(datos, ensure_ascii=False, indent=1))
    return salida


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generar")
    g.add_argument("slug")
    g.add_argument("--salida", required=True)
    g.add_argument("--movimiento", default="lento", help="lento | orbita | mano | texto libre en inglés")
    r = sub.add_parser("revisar")
    r.add_argument("video")
    r.add_argument("slug")
    r.add_argument("--umbral", type=float, default=UMBRAL)
    r.add_argument("--caja", help="x0,y0,x1,y1 del producto en el primer cuadro (tramos de reels ya montados)")
    r.add_argument("--desde", type=float, help="revisar solo desde este segundo...")
    r.add_argument("--hasta", type=float, help="...hasta este (se corta el tramo con ffmpeg)")
    a = ap.parse_args()
    if a.cmd == "generar":
        print(generar(a.slug, a.salida, a.movimiento))
    else:
        video, hoja = Path(a.video), Path(a.video).with_suffix(".revision.jpg")
        if a.desde is not None:
            import subprocess
            import tempfile
            tramo = Path(tempfile.mkdtemp()) / "tramo.mp4"
            subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-ss", str(a.desde), "-to",
                            str(a.hasta), "-i", str(video), "-an", str(tramo)], check=True)
            hoja = video.with_name(f"{video.stem}.revision-{a.desde:g}s.jpg")
            video = tramo
        caja = [int(v) for v in a.caja.split(",")] if a.caja else None
        ok, p = revisar(video, a.slug, hoja=hoja, umbral=a.umbral, caja=caja)
        print(f"{'APROBADO' if ok else 'DESCARTADO'}: mínimo {min(p) if p else 0}, puntajes {p}")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
