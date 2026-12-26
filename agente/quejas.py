"""De qué se quejan y qué preguntan los clientes, agrupado por causa y producto, para arreglar la causa y no solo
contestar (26/12/2026). Corre los lunes en mercadolibre.yml y también a mano. Solo lee.

    python -m agente.quejas [--dias 30] [--simular]

Mira preguntas, reclamos y opiniones de Mercado Libre y los mensajes directos de Instagram.

El repo es público: el texto, quién escribe y los números de pregunta, pedido o conversación nunca se imprimen, ni se
guardan, ni van en un error. A contenido/quejas.json solo llegan tema, producto, canal, día y cantidad.

Variables de entorno: las de agente/mercadolibre.py e IG_ACCESS_TOKEN
"""
import argparse
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta

from . import mensajes, mercadolibre as ml
from .instagram import Instagram

SALIDA = ml.RAIZ / "contenido" / "quejas.json"
REPORTE = ml.RAIZ / "contenido" / "ml-reporte.json"
TOPE = 200
TOPE_AVISOS = 30
SIN_PRODUCTO = "sin-producto"

# se buscan al principio de palabra, sobre el texto en minúsculas y sin tildes
TEMAS = {
    "envío": r"envio|envia|enviar|despach|correo|retir|mandan\b|mandas\b|llega(n)? a\b|hacen llegar",
    "plazo": r"plazo|demora|tarda|cuando (llega|lo recibo|la recibo|estaria|estara)|cuantos dias|para (el|antes del) "
             r"(dia|lunes|martes|miercoles|jueves|viernes|sabado|domingo|\d)|llega(n)? antes",
    "medidas": r"medida|mide|tamano|diametro|largo\b|ancho\b|altura|centimetro|cm\b|mm\b|talle",
    "material": r"material|plastico|resisten|se (rompe|parte|quiebra|dobla)|rompio|aguanta|flexible|pla\b|petg|"
                r"de que (es|son|esta|estan)",
    "color": r"color|negro|negra|blanco|blanca|rojo|roja|azul|verde|amarill",
    "cantidad": r"cuant[oa]s (vienen|viene|trae|traen|son|incluye|tiene)|unidades|cantidad|(vienen|son) (\d+|dos|cinco|diez)",
    "uso": r"como se (usa|coloca|pone|instala|arma)|sirve|compatible|funciona|se puede usar|para que (es|son)",
    "personalizado": r"personaliz|nombre|logo|grabad|iniciales",
    "precio": r"precio|descuento|mayorista|por mayor|cuanto (sale|salen|cuesta|cuestan|vale|valen|es\b|esta\b)|oferta|promo",
    "factura/pago": r"factur|pago|pagar|transferencia|cuotas|efectivo|tarjeta",
    "problema": r"rot[oa]s?\b|rompio|rompieron|no (me )?(llego|llegaron)|nunca (me )?(llego|llegaron)|falta(n|ba|ban|ron)?\b|"
                r"devol|devuelv|reclamo|reembolso|defect|fallad|mal estado|equivocad|estafa",
}
PATRONES = {t: re.compile(rf"\b(?:{p})") for t, p in TEMAS.items()}
SALUDO = re.compile(r"\b(hola+|holis|buen[oa]s?|buen|dias?|tardes?|noches?|que|tal|como|estas?|estan|va|todo|bien|"
                    r"muchas|gracias|saludos|genial|dale|ok|okey|perfecto|excelente|jaja\w*)\b")

ARREGLOS = {
    "envío": "que el aviso y la web digan cómo se envía y cuánto tarda",
    "plazo": "decir en el aviso y la web en cuántos días se prepara y cuándo llega",
    "medidas": "sumar las medidas en la ficha y en una foto",
    "material": "explicar en la ficha de qué material es y cuánto aguanta",
    "color": "mostrar en fotos y ficha los colores disponibles y cómo se eligen",
    "cantidad": "aclarar cuántas unidades vienen en título y primera foto",
    "uso": "sumar una foto o video de cómo se usa y decir con qué es compatible",
    "personalizado": "aclarar en la ficha si se personaliza, cómo se pide y cuánto cuesta",
    "precio": "dejar claros el precio de cada pack y el descuento por cantidad",
    "factura/pago": "aclarar en la ficha y la web los medios de pago y si se hace factura",
    "problema": "ver qué falló (armado, control o embalaje), corregirlo y responderle al cliente",
}


def normalizar(texto):
    t = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def clasificar(texto):
    """Temas de un texto. Lista vacía si no dice nada (vacío o solo un saludo)."""
    t = normalizar(texto)
    if not re.search(r"[a-z0-9]", SALUDO.sub(" ", t)):
        return []
    return [tema for tema, p in PATRONES.items() if p.search(t)] or ["otro"]


def motivo(e):
    """Lo único que se puede mostrar de un error: ruta y código. El resto puede traer datos del cliente."""
    m = re.match(r"(GET|POST) (\S+) -> (\d{3})", str(e))
    if not m:
        return type(e).__name__
    ruta = re.sub(r"(?<![A-Z\d])\d{5,}", "N", m[2].split("?")[0])
    return f"{m[1]} {ruta} -> {m[3]}"


def hecho(temas, producto, canal, cuando):
    return {"temas": temas, "producto": producto, "canal": canal, "dia": cuando.astimezone(ml.ARG).date().isoformat()}


def momento(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def producto_de(estado, item_id):
    slug = ml.pack_de_item(estado, item_id)[0]
    if slug:
        return slug
    # la carpeta de un pedido a medida puede llevar el nombre del cliente: no se usa
    return "pedido-a-medida" if ml.pedido_de_item(estado, item_id)[0] else SIN_PRODUCTO


# ---------- canales: cada uno suma sus hechos y devuelve "bien" o "sin revisar: motivo" ----------

def preguntas(estado, desde, hechos):
    offset = 0
    while offset < TOPE:
        d = ml.api("GET", "/questions/search", params={"seller_id": estado["user_id"], "api_version": 4, "limit": 50,
                                                       "offset": offset, "sort_fields": "date_created",
                                                       "sort_types": "DESC"})
        qs = d["questions"]
        for q in qs:
            cuando = momento(q["date_created"])
            if cuando < desde:
                return "bien"
            temas = clasificar(q.get("text"))
            if temas:
                hechos.append(hecho(temas, producto_de(estado, q.get("item_id")), "preguntas ML", cuando))
        offset += len(qs)
        if not qs or offset >= d.get("total", 0):
            return "bien"
    return f"sin revisar: hay más de {TOPE} preguntas, solo se leyeron las más nuevas"


def reclamos(estado, desde, hechos):
    for situacion in ("opened", "closed"):   # con players.role y sort, ML contesta 400 (26/12/2026)
        offset = 0
        while offset < TOPE:
            d = ml.api("GET", "/post-purchase/v1/claims/search",
                       params={"status": situacion, "limit": 30, "offset": offset})
            lista = d["data"]
            for c in lista:
                cuando = momento(c["date_created"])
                if cuando < desde:
                    continue  # no está comprobado que vengan ordenados: se miran todos
                yo = next((p for p in c.get("players") or [] if str(p.get("user_id")) == str(estado["user_id"])), {})
                if yo.get("role") == "complainant" or yo.get("type") == "buyer":
                    continue  # una compra del dueño, no una venta
                producto = SIN_PRODUCTO
                if c.get("resource") == "order":
                    try:  # del pedido solo se usa qué aviso era
                        orden = ml.api("GET", f"/orders/{c['resource_id']}")
                        producto = producto_de(estado, orden["order_items"][0]["item"]["id"])
                    except (ml.ErrorML, KeyError, IndexError):
                        pass
                canal = f"reclamos ML {'abiertos' if situacion == 'opened' else 'cerrados'}"
                hechos.append(hecho(["problema"], producto, canal, cuando))
            offset += len(lista)
            if not lista or offset >= (d.get("paging") or {}).get("total", 0):
                break
        else:
            return f"sin revisar: hay más de {TOPE} reclamos, solo se leyeron {TOPE}"
    return "bien"


def opiniones(estado, desde, hechos):
    if not REPORTE.exists():
        return "sin revisar: falta contenido/ml-reporte.json"
    avisos = json.loads(REPORTE.read_text(encoding="utf-8"))["avisos"]
    vendidos = [a for a in avisos if a.get("estado_ml") == "active" and (a.get("vendidos") or 0) > 0]
    fallas, errores = [], sum(1 for a in avisos if a.get("error"))
    if errores:
        fallas.append(f"{errores} avisos sin datos en el reporte")
    if len(vendidos) > TOPE_AVISOS:
        fallas.append(f"hay más de {TOPE_AVISOS} avisos con ventas")
    for a in vendidos[:TOPE_AVISOS]:
        try:
            for r in ml.api("GET", f"/reviews/item/{a['item_id']}", params={"limit": 50})["reviews"]:
                cuando = momento(r["date_created"])
                if cuando < desde or (r.get("rate") or 5) > 3:
                    continue
                temas = clasificar(f"{r.get('title') or ''} {r.get('content') or ''}")
                temas = ["problema", *(t for t in temas if t not in ("problema", "otro"))]  # 3 estrellas o menos: queja
                hechos.append(hecho(temas, a["producto"], "opiniones ML", cuando))
        except ml.ErrorML as e:
            fallas.append(motivo(e))
    return f"sin revisar: {'; '.join(dict.fromkeys(fallas))}" if fallas else "bien"


def instagram(desde, hechos):
    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        return "sin revisar: falta IG_ACCESS_TOKEN"
    ig = Instagram(token)
    try:
        yo = ig.cuenta()
        convs = mensajes.conversaciones(ig)
    except mensajes.ErrorInstagram as e:
        if mensajes.falta_permiso(e):
            return "sin revisar: a la app le falta el permiso de mensajes"
        return f"sin revisar: {motivo(e)}"
    mio = {str(yo.get("user_id")), str(yo.get("id")), yo.get("username")}
    for c in convs:
        vistos = set()  # una misma persona insistiendo con un tema cuenta una sola vez
        for m in sorted(c.get("messages", {}).get("data", []), key=lambda m: m["created_time"], reverse=True):
            de = m.get("from", {})
            cuando = mensajes.fecha(m["created_time"])
            if cuando < desde or {str(de.get("id")), de.get("username")} & mio:
                continue
            temas = [t for t in clasificar(m.get("message")) if t not in vistos]
            if temas:
                vistos.update(temas)
                hechos.append(hecho(temas, SIN_PRODUCTO, "Instagram", cuando))
    if len(convs) >= 50 and all(mensajes.fecha(c["updated_time"]) >= desde for c in convs):
        return "sin revisar: solo se leyeron las 50 conversaciones más recientes"
    return "bien"


# ---------- resumen ----------

def agrupar(hechos):
    temas = {}
    for h in hechos:
        for tema in h["temas"]:
            t = temas.setdefault(tema, {"tema": tema, "cantidad": 0, "productos": {}, "canales": {}, "ultima": ""})
            t["cantidad"] += 1
            t["productos"][h["producto"]] = t["productos"].get(h["producto"], 0) + 1
            t["canales"][h["canal"]] = t["canales"].get(h["canal"], 0) + 1
            t["ultima"] = max(t["ultima"], h["dia"])
    return sorted(temas.values(), key=lambda t: (t["tema"] != "problema", -t["cantidad"], t["tema"]))


def causas(temas):
    """Lo que hay que arreglar: todo problema, o un tema 2+ veces en un producto o 3+ en total ("otro" no es causa)."""
    return [{**t, "arreglo": ARREGLOS[t["tema"]]} for t in temas if t["tema"] != "otro" and (
        t["tema"] == "problema" or t["cantidad"] >= 3
        or any(n >= 2 for p, n in t["productos"].items() if p != SIN_PRODUCTO))]


def revisar(dias=30, simular=False):
    os.environ.pop("ML_DEBUG", None)  # con ML_DEBUG, api() imprime la respuesta entera
    ahora = datetime.now(ml.ARG)
    desde = ahora - timedelta(days=dias)
    hechos, canales = [], {}
    estado = ml.cargar()
    for nombre, leer in (("preguntas ML", lambda: preguntas(estado, desde, hechos)),
                         ("reclamos ML", lambda: reclamos(estado, desde, hechos)),
                         ("opiniones ML", lambda: opiniones(estado, desde, hechos)),
                         ("Instagram", lambda: instagram(desde, hechos))):
        try:
            canales[nombre] = leer()
        except Exception as e:  # sin traceback: podría mostrar datos del cliente en un registro público
            canales[nombre] = f"sin revisar: {motivo(e)}"
    temas = agrupar(hechos)
    salida = {"fecha": ahora.strftime("%Y-%m-%d"), "dias": dias, "canales": canales, "temas": temas,
              "causas": causas(temas)}
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    if not simular:
        SALIDA.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return salida


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dias", type=int, default=30)
    p.add_argument("--simular", action="store_true", help="no guarda contenido/quejas.json")
    a = p.parse_args()
    revisar(a.dias, a.simular)


if __name__ == "__main__":
    main()
