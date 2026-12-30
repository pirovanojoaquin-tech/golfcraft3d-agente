"""Contesta los mensajes de Instagram cuando el dueño no está (pedido del 29/12/2026). Encendido en config.yaml > respuesta_dm.

- Solo le contesta a quien escribió primero, dentro de las 24 horas que da Instagram. Nunca inicia una charla.
- Espera `espera_min` minutos por si contesta el dueño; de noche contesta enseguida. Si el dueño ya está hablando con esa
  persona, no se mete: a lo sumo avisa que el mensaje llegó.
- Contesta lo que se sabe seguro (precio, catálogo, colores, envío, pago, demora, retiro). El precio sale de precios.json, el
  mismo de la web. Reclamos, pedidos hechos, pagos, descuentos, mayoristas y lo que no entiende: avisa que sigue una persona.
- Nunca pasa el alias, ni promete fechas, ni inventa el costo del envío. Siempre dice que es automático.
- No usa ninguna IA: son respuestas fijas, así nadie lo puede engañar con un mensaje raro y no cuesta nada.

El repo es público: en contenido/ausencia.json van solo códigos (hash) y fechas. Usuarios y textos, solo al Telegram del dueño.

    python -m agente.ausencia responder [--simular] [--subir]
    python -m agente.ausencia probar [--subir]     # aunque esté apagado: contesta SOLO a mensajes con la palabra de prueba
    python -m agente.ausencia ver "cuánto sale el jugador de golf"   # qué contestaría (no se conecta a Instagram)
"""
import argparse
import html
import json
import math
import os
import re
import subprocess
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import requests
import yaml

from . import telegram
from .calendario import RAIZ
from .instagram import ErrorInstagram, Instagram
from .mensajes import codigo, conversaciones, es_automatico, fecha

ESTADO = RAIZ / "contenido" / "ausencia.json"
WEB = "https://golfcraft3d.github.io"
ARG = timezone(timedelta(hours=-3))
VENTANA = timedelta(hours=23, minutes=30)   # Instagram da 24 horas desde el mensaje de la persona
CHARLA = timedelta(hours=48)                # si el dueño escribió hace menos, la charla es suya
TOPE_DIA = 4                                # respuestas automáticas por persona cada 24 horas
TOPE = 15                                   # por corrida
FIRMA = "Soy Carpi, el asistente automático de GolfCraft3D 🤖"   # por esta frase se reconoce lo que mandó el agente

VACIAS = set("""a al algo algun alguna aca ahi ante asi aun buen buena buenas bueno buenos con cual cuales cuando cuanto cuantos cuanta
cuesta cuestan costo como consulta consultar consulto chicos de del desde dia dias donde el ella ellos en era es esa ese eso esta este esto
estos estan favor fue gente ha hace hacen hay hola la las le les lo los mas me mi mis muy necesito no nos noche noches o os para pero pasas
pasame podes podrias por porfa porque precio precios quiero queria quisiera que quien saber se ser si sale salen sin sobre son su sus tal
tambien tarde tardes te tenes tenias tienen tiene tengo todo todos tu tus un una uno unos unas valor vale valen ver vos y ya yo info
informacion interesa interesado interesada gustaria comprar golf producto productos venden vender hacer envio envios enviar mandan color colores""".split())
AMABLES = set("""gracias muchas mil ok oka okey okay dale genial buenisimo buenisima barbaro perfecto joya listo lindo linda lindos lindas
hermoso hermosa hermosos hermosas espectacular increible crack cracks felicitaciones felicidades excelente excelentes jaja jajaja jajajaja feliz
navidad anio ano nuevo fiestas igualmente abrazo saludos bien copado copada tremendo tremenda bello bella wow uau amo encanta encantan encanto
quedo quedaron trabajo trabajos""".split())

SENSIBLE = re.compile(r"\b(rot[oa]s?|rompi\w*|fallad[oa]s?|falla|defect\w*|reclam\w*|devol\w*|devuelv\w*|estafa\w*|denunci\w*|reembols\w*|"
                      r"arrepent\w*|seguimiento|tracking|comprobante|transferi|transferido|pague|pagado|abone|mi (pedido|compra|paquete)|"
                      r"compre|no me lleg\w*|no lleg\w*|todavia no|factura|mayorista\w*|por mayor|revend\w*|descuento\w*|rebaja|canje\w*|"
                      r"colabor\w*|sponsor\w*|influencer|logo|logos|personaliz\w*|a medida|empresa|presupuesto|urgente|cancel\w*|mentira|"
                      r"enojad\w*|mal estado|equivocad\w*|falt[ao]n?)\b")
PRECIO = re.compile(r"\b(precio|precios|cuanto|cuanta|sale|salen|cuesta|cuestan|vale|valen|valor|costo)\b|\$")
TEMAS = (
    ("envio", re.compile(r"\b(envio|envios|envian|enviar|mandan|mandas|llega|llegan|correo|interior|provincia|domicilio|codigo postal)\b")),
    ("retiro", re.compile(r"\b(retir\w*|local|showroom|direccion|donde estan|de donde son|ubicad\w*|pasar a buscar|paso a buscar)\b")),
    ("pago", re.compile(r"\b(pago|pagar|pagos|paga|pagan|tarjeta|cuotas|transferencia|efectivo|mercado ?pago|alias|cbu)\b")),
    ("demora", re.compile(r"\b(demora\w*|tarda\w*|cuando (llega|estaria|lo tengo)|plazo|cuantos dias|stock|disponib\w*)\b")),
    ("colores", re.compile(r"\b(color|colores)\b")),
    ("catalogo", re.compile(r"\b(catalogo|que (tienen|venden|hacen|productos)|pagina|web|link|lista de precios|info|informacion)\b")),
)
TEXTOS = {
    "envio": "📦 Enviamos por correo y el costo depende de tu código postal. Dejámelo por acá y una persona te pasa el valor exacto antes de que pagues.",
    "retiro": "📍 No tenemos local ni retiro en persona: todos los pedidos salen por correo.",
    "pago": "💳 Por acá se paga por transferencia a Mercado Pago; los datos te los pasa una persona cuando confirmes el pedido. "
            "Si preferís tarjeta, buena parte de los productos también está en Mercado Libre.",
    "demora": "⏱️ Lo hacemos a pedido: normalmente tarda de 1 a 5 días hábiles, más lo que demore el correo.",
    "colores": "🎨 En la página de cada producto podés ver los colores que hay y cómo queda en cada uno.",
    "catalogo": f"⛳ Acá está todo el catálogo, con fotos, colores y precios: {WEB}",
    "cual": f"¿Me decís qué producto te gustó? Si querés mirar, acá están todos con su precio: {WEB}",
    "sigue": "Tu mensaje ya nos llegó. Lo sigue una persona del equipo, que te contesta por acá apenas lo vea.",
}


def ahora():
    return datetime.now(timezone.utc)


def ajustes():
    return yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8")).get("respuesta_dm") or {}


def simple(t):
    t = unicodedata.normalize("NFKD", t or "")
    return re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).strip()


def raiz(p):
    """Singular aproximado: "marcadores" y "marcador" cuentan igual."""
    return p[:-2] if len(p) > 5 and p.endswith("es") and p[-3] in "rlndj" else p[:-1] if len(p) > 3 and p.endswith("s") else p


def palabras(t):
    return [raiz(p) for p in re.findall(r"[a-z]+", simple(t)) if len(p) > 2 and p not in VACIAS]


def catalogo(conf, precios=None):
    """{slug: (nombre, precio, palabras)} de lo que hoy muestra la web, con su precio. Sin la web, no se dice ningún precio."""
    if precios is None:
        r = requests.get(f"{WEB}/precios.json", timeout=30)
        r.raise_for_status()
        precios = r.json()["precios"]
    out = {}
    for slug, p in precios.items():
        f = RAIZ / "productos" / slug / "info.yaml"
        if f.exists():
            nombre = p.get("nombre") or yaml.safe_load(f.read_text(encoding="utf-8"))["nombre"]   # los packs de la web dicen cuántos vienen
            otros = " ".join((conf.get("otros_nombres") or {}).get(slug, []))
            out[slug] = (nombre, int(p["precio"]), set(palabras(nombre)), set(palabras(otros)))
    return out


def buscar(texto, cat):
    """Productos que nombra el mensaje, del más probable al menos. Uno solo si se distingue bien del resto."""
    pide = set(palabras(texto))
    n = len(cat)
    veces = {p: sum(p in v[2] | v[3] for v in cat.values()) for p in pide}
    puntos = {s: sum(math.log(1 + n / veces[p]) for p in pide & (v[2] | v[3])) for s, v in cat.items()}
    orden = sorted((s for s in puntos if puntos[s] > 0), key=lambda s: (-puntos[s], len(cat[s][2]), s))
    if not orden:
        return []
    mejor = puntos[orden[0]]
    return [s for s in orden if puntos[s] >= mejor * 0.85]


def pesos(n):
    return "$" + f"{n:,}".replace(",", ".")


def respuesta(textos, cat):
    """(temas, texto) para los mensajes sin contestar de una persona. ([], None) = no hace falta contestar."""
    t = simple(" . ".join(textos))
    sueltas = [p for p in re.findall(r"[a-z]+", t) if len(p) > 1]
    if t and all(p in AMABLES or p in VACIAS for p in sueltas) and not PRECIO.search(t) and not any(r.search(t) for _, r in TEMAS):
        if re.search(r"\d", t):   # un número suelto suele ser el código postal: el costo lo pasa el dueño
            return armar(["sigue"], [TEXTOS["sigue"]])
        if not sueltas or any(p in AMABLES for p in sueltas):
            return [], None   # un gracias, un "qué lindo" o emojis: lo contesta el dueño cuando pueda
        return armar(["catalogo"], [TEXTOS["catalogo"], "¿Buscás algo para practicar, para la bolsa o para regalar?"])   # solo "hola"
    if not t or SENSIBLE.search(t):
        return armar(["sigue"], [TEXTOS["sigue"]])
    temas = [k for k, r in TEMAS if r.search(t)]
    partes = []
    hallados = buscar(t, cat)
    # "cuánto sale el envío" pregunta por el envío, no por un producto
    pide_precio = bool(PRECIO.search(t)) and not (("envio" in temas or "demora" in temas) and not hallados)
    if hallados and (pide_precio or not temas or temas == ["colores"]):
        if len(hallados) == 1:
            nombre, precio = cat[hallados[0]][:2]
            partes.append(f"{nombre}: {pesos(precio)}, más el envío.\nFotos y colores: {WEB}/p/{hallados[0]}/")
            temas = [k for k in temas if k not in ("colores", "catalogo")]
        else:
            lista = "\n".join(f"• {cat[s][0]}: {pesos(cat[s][1])}\n{WEB}/p/{s}/" for s in hallados[:3])
            mas = f"\nHay más en el catálogo: {WEB}" if len(hallados) > 3 else ""
            partes.append(f"¿Es alguno de estos? El envío va aparte.\n{lista}{mas}")
            temas = [k for k in temas if k != "catalogo"]
        temas.insert(0, "precio:" + ",".join(hallados[:3]))
    elif pide_precio:
        temas = [k for k in temas if k != "catalogo"] + ["cual"]
    elif re.search(r"\b\d{4}\b", t) and set(temas) <= {"envio"}:
        temas = ["sigue"]   # dejó el código postal: el costo lo pasa el dueño
    if not temas:
        temas = ["sigue"]
    return armar(temas, partes + [TEXTOS[k] for k in temas if k in TEXTOS][:3])


def armar(temas, partes):
    cierre = [] if "sigue" in temas else ["Leemos todo: si te queda alguna duda, dejala por acá y te contesta una persona."]
    return temas, "\n\n".join(["¡Hola! " + FIRMA] + partes + cierre)


def cargar():
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"desde": None, "charlas": {}}


def guardar(estado):
    limite = (ahora() - timedelta(days=2)).isoformat(timespec="seconds")
    estado["charlas"] = {k: v for k, v in estado["charlas"].items() if v["temas"] and max(v["temas"].values()) > limite}
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def subir():
    rel = ESTADO.relative_to(RAIZ).as_posix()
    subprocess.run(["git", "add", rel], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", "Mensajes de Instagram contestados en ausencia"], check=True)
    for intento in range(5):
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"]).returncode == 0:
            return
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"])
        time.sleep(3 * (intento + 1))
    raise SystemExit("No se pudo guardar contenido/ausencia.json")


def ordenados(c):
    return sorted((c.get("messages") or {}).get("data") or [], key=lambda m: m["created_time"])


def pendiente(msgs, mio, conf, desde, prueba=False):
    """(mensajes sin contestar, si la charla la lleva el dueño) o None si no hay que contestar ahora."""
    nuestro = [str((m.get("from") or {}).get("id")) in mio or (m.get("from") or {}).get("username") in mio for m in msgs]
    if not msgs or nuestro[-1]:
        return None
    i = len(msgs) - (nuestro[::-1].index(True) if True in nuestro else len(msgs))
    sin, ultimo = msgs[i:], fecha(msgs[-1]["created_time"])
    if ultimo < ahora() - VENTANA or ultimo < desde:
        return None
    if prueba:
        return ([m for m in sin if conf["palabra_prueba"] in simple(m.get("message"))], False)
    # la primera palabra fue nuestra y a mano (un club al que le ofreció el dueño, por ejemplo): esa charla es del dueño
    if nuestro[0] and len(msgs) < 10 and not es_automatico(msgs[0].get("message")):
        return None
    a_mano = [fecha(m["created_time"]) for m, n in zip(msgs, nuestro) if n and not es_automatico(m.get("message"))]
    hora = ahora().astimezone(ARG).hour
    ini, fin = conf["noche"]
    de_noche = hora >= ini or hora < fin
    charla = bool(a_mano) and max(a_mano) > ahora() - CHARLA
    espera = timedelta(minutes=conf["espera_min"] if charla or not de_noche else 0)
    return (sin, charla) if ultimo <= ahora() - espera else None


def responder(simular=False, prueba=False):
    conf = ajustes()
    if not prueba and not conf.get("activo"):
        print("Respuesta de mensajes en ausencia: apagada (config.yaml > respuesta_dm > activo)")
        return
    estado = cargar()
    if not estado.get("desde"):   # lo que llegó antes de encenderlo no se contesta
        estado["desde"] = ahora().isoformat(timespec="seconds")
    desde = ahora() - timedelta(hours=6) if prueba else datetime.fromisoformat(estado["desde"])
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    yo = ig.cuenta()
    mio = {str(yo.get("user_id")), str(yo.get("id")), yo.get("username")} - {"None", None}
    cat, salieron, fallaron = None, 0, 0
    for c in conversaciones(ig):
        p = pendiente(ordenados(c), mio, conf, desde, prueba)
        if not p or not p[0] or salieron >= TOPE:
            continue
        sin, charla = p
        k = codigo(c["id"])
        hechos = estado["charlas"].setdefault(k, {"temas": {}})["temas"]
        dia = (ahora() - timedelta(hours=24)).isoformat(timespec="seconds")
        recientes = {x for x, f in hechos.items() if f > dia}
        if cat is None:
            try:
                cat = catalogo(conf)
            except (requests.RequestException, ValueError, KeyError) as e:   # sin precios no se arriesga uno viejo
                print("No pude leer los precios de la web:", type(e).__name__)
                return guardar(estado)
        textos = [(m.get("message") or "").replace(conf["palabra_prueba"], "") if prueba else m.get("message") or "" for m in sin]
        temas, texto = respuesta(textos, cat)
        if texto and charla:
            temas, texto = armar(["sigue"], [TEXTOS["sigue"]])
        if not texto or (not prueba and (set(temas) <= recientes or len(recientes) >= TOPE_DIA)):
            continue
        if simular:
            salieron += 1
            print(f"Contestaría ({', '.join(x.split(':')[0] for x in temas)})")   # el texto y la persona no van al registro
            continue
        quien = sin[-1]["from"]
        try:   # por si el dueño contestó recién
            ya = ordenados(ig._req("GET", c["id"], fields="messages.limit(3){id,created_time,from,message}"))
            if ya and ya[-1]["id"] != sin[-1]["id"] and not prueba:
                continue
            # se anota antes de mandar: si algo se corta, nunca le llega dos veces
            hechos.update({x: ahora().isoformat(timespec="seconds") for x in temas})
            guardar(estado)
            ig._req("POST", f"{ig.user_id}/messages", intentos=1, recipient=json.dumps({"id": quien["id"]}),
                    message=json.dumps({"text": texto}, ensure_ascii=False))
        except ErrorInstagram as e:
            print("Un mensaje no salió:", re.sub(r"\d{6,}", "N", str(e))[:200])
            fallaron += 1
            continue
        salieron += 1
        toca = "\n\n👉 <b>Este seguilo vos.</b>" if "sigue" in temas or "envio" in temas else ""
        telegram.enviar(f"🤖 <b>Le contesté a @{html.escape(quien.get('username') or 'alguien')} por vos</b>\nEscribió: "
                        f"{html.escape(' / '.join(x.strip() or '(foto, audio o publicación)' for x in textos)[:400])}\n\n"
                        f"Le dije:\n{html.escape(texto)}{toca}")
        time.sleep(2)
    if not simular:
        guardar(estado)
    print(f"Contestados en ausencia: {salieron}; no salieron: {fallaron}")
    if fallaron and not salieron:
        raise SystemExit("Ningún mensaje salió")


def suscribir():
    """Suscribe la app a los mensajes de la cuenta. Sin esto Instagram contesta "outside of allowed window" (30/12/2026).
    Se deshace con DELETE me/subscribed_apps."""
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    print("suscripción:", ig._req("POST", "me/subscribed_apps", intentos=1, subscribed_fields="messages"))
    print("quedó:", [x.get("subscribed_fields") for x in ig._req("GET", "me/subscribed_apps").get("data") or []])


def diagnostico():
    """Solo lee. Por qué no sale un mensaje: edades, quién escribió último y permisos. Sin nombres, textos ni ids."""
    ig, conf = Instagram(os.environ["IG_ACCESS_TOKEN"]), ajustes()
    yo = ig.cuenta()
    mio = {str(yo.get("user_id")), str(yo.get("id")), yo.get("username")} - {"None", None}
    print("cuenta:", yo.get("account_type"), "| id y user_id distintos:", str(yo.get("id")) != str(yo.get("user_id")))
    for ruta in ("me/subscribed_apps", "me/permissions"):
        try:
            d = ig._req("GET", ruta, intentos=1).get("data")
            print(ruta, [{k: v for k, v in x.items() if k in ("subscribed_fields", "permission", "status")} for x in d or []])
        except ErrorInstagram as e:
            print(ruta, "->", re.sub(r"\d{6,}", "N", str(e))[:200])
    for k, c in enumerate(conversaciones(ig)):
        ms = ordenados(c)
        if not ms or not any(conf["palabra_prueba"] in simple(m.get("message")) for m in ms):
            continue
        d = ig._req("GET", c["id"], fields="participants,updated_time")
        otros = {str(x.get("id")) for x in (d.get("participants") or {}).get("data") or []} - mio
        print(f"charla {k}: {len(ms)} mensajes, {len(otros)} de afuera")
        for m in ms:
            f = m.get("from") or {}
            nuestro = str(f.get("id")) in mio or f.get("username") in mio
            print("  hace", round((ahora() - fecha(m["created_time"])).total_seconds() / 60), "min |", "nuestro" if nuestro else "de afuera",
                  "| id entre los participantes:", str(f.get("id")) in otros, "| prueba:", conf["palabra_prueba"] in simple(m.get("message")),
                  "| largo", len(m.get("message") or ""))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["responder", "probar", "ver", "diagnostico", "suscribir"])
    p.add_argument("texto", nargs="*")
    p.add_argument("--simular", action="store_true")
    p.add_argument("--subir", action="store_true")
    a = p.parse_args()
    if a.accion == "suscribir":
        return suscribir()
    if a.accion == "diagnostico":
        return diagnostico()
    if a.accion == "ver":
        cat = catalogo(ajustes())
        for t in a.texto:
            temas, r = respuesta([t], cat)
            print(f"\n### {t}\n[{', '.join(temas) or 'no contesta'}]\n{r or ''}")
        return
    try:
        responder(a.simular, a.accion == "probar")
    finally:
        if a.subir and not a.simular and ESTADO.exists():
            subir()


if __name__ == "__main__":
    main()
