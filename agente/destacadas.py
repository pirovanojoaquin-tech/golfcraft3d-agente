"""Historias destacadas de Instagram por micronicho, ocasión y época (pedido del dueño, 17/12/2026).

La API de Instagram NO deja crear ni editar destacadas: el agente hace todo lo demás y le deja al dueño un paso
de 2 minutos desde el celular.

- Plan en `contenido/destacadas.json`: cada destacada con nombre corto, micronicho u ocasión, desde cuándo,
  su portada y qué historias van (ids del calendario).
- Cada lunes (negocio.py) elige **una destacada nueva** según la época y los productos, le hace la portada
  1080x1920 (colores de la marca y de la temporada, Montserrat, Carpi o un ícono simple en el círculo central,
  que es lo que muestra Instagram) en `contenido/media/destacadas/<clave>.jpg`, y reparte en las destacadas las
  historias publicadas en la semana.
- Manda por Telegram: "Destacada nueva: X → portada (link) + qué historias agregar" y qué historias sumar a las
  que ya existen.

Para que el planificador arme historias pensadas para una destacada, la entrada del calendario puede llevar
`destacada: <clave>` (si no, se reparte sola por producto, mascota y fecha).

Uso:
    python -m agente.destacadas semanal [--simular]
    python -m agente.destacadas portada <clave>      # solo rehace la portada
"""
import argparse
import json
import os
from datetime import date, datetime, timedelta

from PIL import Image, ImageDraw, ImageFont

from . import calendario, novedades, temporada
from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "destacadas.json"
MEDIA = RAIZ / "contenido" / "media" / "destacadas"
FUENTE = RAIZ / "assets" / "fonts" / "Montserrat.ttf"
REPO = os.environ.get("GITHUB_REPOSITORY", "pirovanojoaquin-tech/golfcraft3d-agente")
VERDE, CREMA, TINTA = "#016040", "#F4F1EA", "#14231C"

# clave -> datos. tipo: epoca (solo en su ventana de fechas), nicho (por producto) u ocasion (siempre).
# palabras: se buscan en el slug del producto de la historia. carpi: expresión de Carpi para la portada.
CATALOGO = {
    "navidad": {"nombre": "Navidad", "tipo": "epoca", "meses": [12, 1], "carpi": "contento", "icono": "★"},
    "regalos": {"nombre": "Regalos", "tipo": "ocasion", "palabras": ["trofeo", "secreto", "regalo", "nombre", "inicial",
                                                                      "exhibidor"], "carpi": "pulgar", "icono": "♥"},
    "putt": {"nombre": "Putt", "tipo": "nicho", "palabras": ["putt", "green", "hoyo", "arco", "riel", "conos"],
             "carpi": None, "icono": "⛳"},
    "carpi": {"nombre": "Carpi", "tipo": "ocasion", "carpi": "tranquilo", "icono": None},
    "envios": {"nombre": "Envíos", "tipo": "ocasion", "palabras": [], "carpi": "pulgar", "icono": "➜"},
    "por-mayor": {"nombre": "Por mayor", "tipo": "ocasion", "palabras": ["pack", "x4", "x5", "tees", "marcador"],
                  "carpi": None, "icono": None},
    "entrenamiento": {"nombre": "Entrená", "tipo": "nicho", "palabras": ["entrenador", "guia", "alineacion", "swing",
                                                                         "plano", "varilla", "launch"],
                      "carpi": None, "icono": "↗"},
    "personalizados": {"nombre": "Con tu nombre", "tipo": "nicho", "palabras": ["nombre", "inicial", "personaliz"],
                       "carpi": "contento", "icono": "Aa"},
    "bolsa": {"nombre": "Tu bolsa", "tipo": "nicho", "palabras": ["bolsa", "guante", "porta", "clip", "etiqueta",
                                                                  "arreglapiques"], "carpi": None, "icono": "◎"},
    "verano": {"nombre": "Verano", "tipo": "epoca", "meses": [1, 2], "carpi": "contento", "icono": "☀"},
    "reyes": {"nombre": "Reyes", "tipo": "epoca", "meses": [1], "carpi": "pulgar", "icono": "♛"},
    "dia-del-padre": {"nombre": "Día del Padre", "tipo": "epoca", "meses": [6], "carpi": "pulgar", "icono": "♥"},
    "torneos": {"nombre": "Torneos", "tipo": "epoca", "meses": [3, 4, 5, 9, 10, 11], "carpi": None, "icono": None},
}
ORDEN = ["navidad", "regalos", "putt", "carpi", "envios", "por-mayor", "entrenamiento", "personalizados", "bolsa",
         "reyes", "verano", "dia-del-padre", "torneos"]


def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"destacadas": [], "ultima_semana": None, "repartidas_hasta": None}


def guardar(est):
    ARCHIVO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def url(rel):
    return f"https://raw.githubusercontent.com/{REPO}/main/{rel}"


# ---------- portada ----------

def portada(clave):
    """Portada 1080x1920. Instagram muestra el círculo del centro: ahí va Carpi o el ícono y el nombre."""
    d = CATALOGO[clave]
    _, t = temporada.actual()
    acento = t["acento"] if d["tipo"] == "epoca" or clave == "regalos" else VERDE
    im = Image.new("RGB", (1080, 1920), CREMA)
    dib = ImageDraw.Draw(im)
    # anillo de color y círculo central (lo que se ve en el perfil)
    cx, cy, r = 540, 960, 440
    dib.ellipse((cx - r - 26, cy - r - 26, cx + r + 26, cy + r + 26), fill=acento)
    dib.ellipse((cx - r, cy - r, cx + r, cy + r), fill=VERDE if acento != VERDE else "#0c8052")
    expr = d.get("carpi")
    archivo = RAIZ / "assets" / "mascota" / "recortes" / f"carpi-{expr}.png" if expr else None
    if archivo and archivo.exists():
        carpi = Image.open(archivo).convert("RGBA")
        esc = 640 / max(carpi.size)
        carpi = carpi.resize((round(carpi.width * esc), round(carpi.height * esc)), Image.LANCZOS)
        mascara = Image.new("L", im.size, 0)
        ImageDraw.Draw(mascara).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
        capa.paste(carpi, (cx - carpi.width // 2, cy + r - carpi.height + 10), carpi)
        alfa = Image.composite(capa.getchannel("A"), Image.new("L", im.size, 0), mascara)
        capa.putalpha(alfa)
        im.paste(capa, (0, 0), capa)
        texto_y = cy - r + 105
    else:
        # sin Carpi: el logo de la marca en blanco (los íconos de texto no están en la tipografía)
        lb = RAIZ / "assets" / "logo-blanco.png"
        if lb.exists():
            lg = Image.open(lb).convert("RGBA")
            lg.thumbnail((420, 420), Image.LANCZOS)
            im.paste(lg, (cx - lg.width // 2, cy - 330), lg)
        texto_y = cy + 250
    fuente = ImageFont.truetype(str(FUENTE), 104 if len(d["nombre"]) <= 8 else 80)
    try:
        fuente.set_variation_by_axes([850])
    except Exception:
        pass
    caja = dib.textbbox((cx, texto_y), d["nombre"], font=fuente, anchor="mm")
    dib.rounded_rectangle((caja[0] - 34, caja[1] - 20, caja[2] + 34, caja[3] + 20), radius=40, fill=CREMA)
    dib.text((cx, texto_y), d["nombre"], font=fuente, fill=VERDE, anchor="mm")
    # marca abajo (fuera del círculo: la ve quien abre la destacada)
    logo = RAIZ / "assets" / "logo.png"
    if logo.exists():
        lg = Image.open(logo).convert("RGBA")
        lg.thumbnail((150, 150))
        im.paste(lg, (cx - lg.width // 2, 1600), lg)
    chica = ImageFont.truetype(str(FUENTE), 46)
    try:
        chica.set_variation_by_axes([700])
    except Exception:
        pass
    dib.text((cx, 1800), "GolfCraft3D", font=chica, fill=TINTA, anchor="mm")
    MEDIA.mkdir(parents=True, exist_ok=True)
    ruta = MEDIA / f"{clave}.jpg"
    im.save(ruta, "JPEG", quality=88)
    return ruta.relative_to(RAIZ).as_posix()


# ---------- elegir y repartir ----------

def elegir(est, hoy):
    hechas = {d["clave"] for d in est["destacadas"]}
    # primero la época que está viva; después los micronichos y ocasiones en orden
    for clave in ORDEN:
        d = CATALOGO[clave]
        if clave in hechas:
            continue
        if d["tipo"] == "epoca":
            if hoy.month in d["meses"]:
                return clave
            continue
    for clave in ORDEN:
        if clave not in hechas and CATALOGO[clave]["tipo"] != "epoca":
            return clave
    return None


def destino(item, claves):
    """A qué destacadas (de las que existen) va una historia publicada."""
    if item.get("destacada"):
        return [item["destacada"]] if item["destacada"] in claves else []
    salida = []
    slug = item.get("producto") or ""
    for clave in claves:
        d = CATALOGO.get(clave, {})
        if any(p in slug for p in d.get("palabras", [])):
            salida.append(clave)
    if item.get("mascota") == "carpi" and "carpi" in claves:
        salida.append("carpi")
    f = date.fromisoformat(item["fecha"])
    for clave in claves:
        d = CATALOGO.get(clave, {})
        if d.get("tipo") == "epoca" and f.month in d.get("meses", []) and clave not in salida and slug:
            salida.append(clave)
    return salida[:2]


def semanal(simular=False, hoy=None):
    hoy = hoy or datetime.now(novedades.ARG).date()
    est = cargar()
    lunes = (hoy - timedelta(days=hoy.weekday())).isoformat()
    if est.get("ultima_semana") == lunes and not simular:
        print("Las destacadas de esta semana ya están")
        return
    nueva = elegir(est, hoy)
    if nueva:
        d = CATALOGO[nueva]
        rel = portada(nueva) if not simular else f"contenido/media/destacadas/{nueva}.jpg"
        est["destacadas"].append({"clave": nueva, "nombre": d["nombre"], "tipo": d["tipo"], "desde": hoy.isoformat(),
                                  "portada": rel, "historias": [], "creada_por_el_duenio": False})
    claves = [x["clave"] for x in est["destacadas"]]
    desde = est.get("repartidas_hasta") or (hoy - timedelta(days=14)).isoformat()
    nuevas_por = {}
    for item in calendario.cargar():
        if item.get("tipo") != "STORY" or item.get("estado") != "publicado" or item["fecha"] <= desde:
            continue
        for clave in destino(item, claves):
            dest = next(x for x in est["destacadas"] if x["clave"] == clave)
            if item["id"] not in dest["historias"]:
                dest["historias"].append(item["id"])
                nuevas_por.setdefault(clave, []).append(item)
    est["repartidas_hasta"] = hoy.isoformat()
    est["ultima_semana"] = lunes

    lineas = ["📌 <b>Destacadas de Instagram (2 minutos desde el celular)</b>"]
    if nueva:
        dn = est["destacadas"][-1]
        lineas.append(f"\n<b>Destacada nueva: {dn['nombre']}</b> → <a href=\"{url(dn['portada'])}\">portada</a> "
                      "(guardala en el celu)")
        hist = nuevas_por.get(nueva, [])
        lineas.append("Creala desde tu perfil: «+» → Historia destacada → elegí "
                      + (", ".join(f"<a href=\"{url(i['imagenes'][0])}\">{i['fecha'][8:10]}/{i['fecha'][5:7]}</a>"
                                   for i in hist[:8] if i.get("imagenes")) if hist else "1 o 2 historias de la semana")
                      + " → Editar portada → la imagen que guardaste.")
    for clave, items in nuevas_por.items():
        if clave == nueva:
            continue
        nom = CATALOGO[clave]["nombre"]
        lineas.append(f"• Sumá a <b>{nom}</b>: " + ", ".join(
            f"<a href=\"{url(i['imagenes'][0])}\">historia del {i['fecha'][8:10]}/{i['fecha'][5:7]}</a>"
            for i in items[:6] if i.get("imagenes")))
    if len(lineas) == 1:
        print("Nada nuevo para las destacadas")
    texto = "\n".join(lineas)
    print(texto)
    if simular:
        return
    guardar(est)
    if len(lineas) > 1:
        novedades.anotar("instagram", (f"Destacada nueva: {CATALOGO[nueva]['nombre']} (te mandé la portada y los pasos)"
                                       if nueva else "Te mandé qué historias sumar a las destacadas"), ya_avisado=True)
        # el Telegram sale después del push (negocio.yml), así el link a la portada ya existe
        return {"texto": texto, "fotos": [url(est["destacadas"][-1]["portada"])] if nueva else []}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("semanal")
    s.add_argument("--simular", action="store_true")
    p = sub.add_parser("portada")
    p.add_argument("clave", choices=list(CATALOGO))
    a = ap.parse_args()
    if a.cmd == "semanal":
        semanal(a.simular)
    else:
        print(portada(a.clave))


if __name__ == "__main__":
    main()
