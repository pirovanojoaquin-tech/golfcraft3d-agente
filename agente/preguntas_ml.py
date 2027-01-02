"""Contesta solo las preguntas de Mercado Libre, ÚNICAMENTE durante el descanso del dueño (config.yaml > vacaciones,
`responder_ml`). Condición del dueño: solo datos reales de la ficha (productos/<slug>/info.yaml) y del aviso, nada inventado.
Lo que no se sabe con seguridad queda para que lo conteste él a la vuelta: ante la duda, no contesta.

La regla para no adivinar: toda palabra de la pregunta tiene que ser de un tema conocido, de relleno ("hola", "queria saber") o del
nombre del producto. Si sobra una sola, no contesta. El enganche con la API está en agente/mercadolibre.py > procesar_pregunta.

    python -m agente.preguntas_ml ver <slug> "hacen envios?" [--fecha AAAA-MM-DD]   # no usa la API
"""
import argparse
import difflib
import re
from datetime import date

import yaml

from . import vacaciones
from .calendario import RAIZ
from .vendedor import simple

LARGO_ML = 2000
COLORES = {"negro": "negro", "blanco": "blanco", "rojo": "rojo", "azul": "azul", "verde": "verde", "cian": "celeste",
           "amarillo": "amarillo", "gris": "gris", "piel": "beige", "marroncito": "marrón"}
PEDIDO_COLOR = {"negra": "negro", "blanca": "blanco", "roja": "rojo", "amarilla": "amarillo", "celeste": "cian", "cian": "cian",
                "beige": "piel", "piel": "piel", "marron": "marroncito", **{c: c for c in COLORES}}

# Lo que siempre queda para el dueño, aunque además pregunte algo que se sabe
NO = re.compile(
    r"\b(compre|compramos|pague|pedi|mi (compra|pedido|envio|paquete)|no (me )?(llego|llega|llegaron)|todavia|reclam\w*|devol\w*|"
    r"devuelv\w*|cambio|cambiar\w*|garantia|roto|rota|fallad\w*|estafa\w*|descuent\w*|rebaj\w*|barato|mejor precio|ultimo precio|"
    r"oferta\w*|menos|retir\w*|paso a|pasar a|buscar\w*|personaliz\w*|logo|grab\w*|nombre|iniciales?|escudo|a medida|diferencia|"
    r"compar\w*|compatible\w*|mejor que|marca|por mayor|mayorista\w*|revend\w*|whats\w*|wsp|wpp|wasap|telefono|mail|numero|"
    r"([2-9]\d|\d{3,}) (unidades|u\b))")

LUGAR = (r"(buenos aires|caba|capital( federal)?|gba|zona (norte|sur|oeste)|cordoba|rosario|santa fe|mendoza|la plata|mar del plata|"
         r"tucuman|salta|jujuy|neuquen|bariloche|rio negro|chubut|santa cruz|tierra del fuego|ushuaia|san juan|san luis|la rioja|"
         r"catamarca|santiago del estero|chaco|formosa|corrientes|misiones|posadas|entre rios|parana|la pampa|bahia blanca|"
         r"pilar|tigre|san isidro|nordelta|todo el pais|el interior)")
CUANDO = (r"(hoy|manana|el lunes|el martes|el miercoles|el jueves|el viernes|el sabado|el domingo|navidad|reyes|fin de semana|"
          r"(el )?(dia )?\d{1,2}(/\d{1,2})?( de (enero|febrero|marzo))?)")
N = r"(\d{1,2}|dos|tres|cuatro|cinco|diez)"
OBJETO = r"(varillas?|pelotas?|tees?|bandera|banderin|mosqueton|argolla|palo|putter|copa|lata|celular|fibron|pilas?|base)"

# El orden importa: lo que un tema ya explicó no lo mira el siguiente ("mandan factura" no es una pregunta de envío).
TEMAS = [
    ("factura", [r"\b((hacen|dan|entregan|emiten|tienen|mandan) )?factura\b( [abc]\b)?", r"\bfacturan\b"]),
    ("zurdos", [r"\b((sirve|sirven|es|son|hay|tienen|viene) )?(para )?(los )?(zurd[oa]s?|diestr[oa]s?)\b( (o|y) (zurd|diestr)[oa]s?)?"]),
    ("cantidad", [
        rf"\b(precio )?por cantidad\b", rf"\bprecio (por|de|x) {N}( unidades)?\b",
        rf"\bsi (llevo|compro) {N}( unidades)?( (cuanto )?(sale|salen|seria|es|queda))?",
        rf"\bcuanto (sale|salen|cuesta|cuestan|valen|seria) (las |los |por )?{N}( unidades)?\b",
        rf"\b((tienen|tenes|hay|venden) )?(en )?packs?( (de|x))?( ?{N})?( unidades)?\b",
        r"\b(venden|vendes|se vende)( de a| por)? (una?|unidad|separado)\b"]),
    ("incluye", [
        rf"\b(el )?precio (es )?(por|de) (las? |los )?({N}|una?|unidad|todos|todas|el juego)( unidades)?\b",
        r"\bque (incluye|trae|viene)\b", rf"\bcuant[oa]s( unidades| {OBJETO})? (trae|traen|vienen|viene|incluye|son)\b",
        rf"\b(viene|vienen|trae|traen|incluye|incluyen|tiene|lleva)( con)?( (la|las|los|el|un|una))? {OBJETO}\b",
        r"\b(es|son|viene|vienen|trae) (solo )?(uno|una|1)\b"]),
    ("material", [
        r"\b(de )?que material(es)?( (es|son|esta hecho|estan hechos|tiene))?\b", r"\bde que (es|son|esta hecho|estan hechos)\b",
        r"\b(es|son) (de )?(plastico|metal|madera|goma|silicona|acero|aluminio|pla)\b( o (plastico|metal|madera|goma))?",
        r"\bmaterial\b"]),
    ("medidas", [
        r"\b(que )?(medidas?|tamano|dimensiones)( (tiene|tienen))?\b", r"\bcuanto (mide|miden)\b",
        r"\b(de )?que (alto|ancho|largo)( (es|tiene))?\b"]),
    ("uso", [r"\bpara que (sirve|sirven|es|se usa)\b", r"\bcomo (se usa|se utiliza|funciona)n?\b", r"\bque es\b"]),
    ("colores", [
        r"\b((de|en) )?(que )?(otros? )?colou?r(es)?( (hay|tienen|tenes|vienen|viene|disponibles?))?\b",
        rf"\b((lo|la|los|las) )?((tienen|tenes|hay|viene|vienen|hacen|sale) )?(en )?({'|'.join(PEDIDO_COLOR)})\b"]),
    ("plazo", [
        r"\b(cuanto|que) (tiempo )?(tarda|tardan|demora|demoran|tardaria|demoraria)( en (llegar\w*|enviar\w*|despachar\w*|salir|entregar\w*))?",
        rf"\bcuando (me )?(lo )?(llega\w*|sale|salen|despachan|envian|mandan|estaria|recibo|recibiria)( (antes (del?|de) |para )?{CUANDO})?",
        r"\b(en )?cuant[oa]s dias( habiles)?( (me )?(llega\w*|sale|tarda|demora))?",
        rf"\b(me )?(llega\w*|estaria|lo (mandan|envian|despachan)|sale|recibo) ((antes (del?|de) |para )?{CUANDO}|antes)",
        r"\b(plazo|tiempo|fecha|demora)( de)? (entrega|despacho|envio)\b", r"\bdemora\b"]),
    ("envio", [
        r"\b(cuanto|que) (sale|cuesta|vale|es) (el )?envio\b", r"\b(costo|precio) (de|del) envio\b",
        r"\b((hacen|realizan|tienen|hay|con) )?envios?( (es )?gratis)?( a domicilio)?\b",
        r"\b((lo|la) )?(mandan|envian|mandas|envias|se envia|se manda|pueden (enviar|mandar)(lo|la)?)( a domicilio)?\b",
        rf"\b((llega|llegan) )?(a|al|hasta) {LUGAR}\b"]),
    ("stock", [
        r"\b((hay|tienen|tenes|queda|quedan) )?stock\b", r"\b((lo|la|los|las) )?((tienen|tenes|esta|estan|hay) )?disponibles?\b",
        r"\b(puedo|se puede) comprar(lo|la)?( (ahora|ya))?\b", r"\b(lo|la) (tienen|tenes)\b", r"\b(hay|tienen|tenes) para entrega\b"]),
]

RELLENO = set("""hola holaa buenas buen buenos dia dias tarde tardes noche noches gracias muchas mil saludos consulta consultita
consulto queria quisiera saber decis podes podrias pregunta preguntar decime avisame aviso te les una un uno el la los las lo le este esta estos estas ese
esa producto articulo publicacion item de del en y o a al para por con que se me es son hay tiene tienen tenes vienen viene ustedes
vos che amigo genio favor porfa disculpa disculpen quiero comprar comprarlo comprarla como estan estas tal si ahi aca mi casa
unidad unidades juego pack golf impreso 3d pais""".split()) - {"si"}

# palabras que se corrigen si vienen con un error de tipeo, y las que NO hay que confundir con ellas (calor/color, lleva/llega)
VOCABULARIO = """envio envios enviar envian mandan llega llegaria demora demoran tarda tardan despachan color colores medida medidas
tamano material plastico incluye unidades stock disponible factura zurdos diestros funciona sirve cuanto cuando hacen tienen
calor valor dolor sabor precio media lleva mismo entra grande sobre marca""".split()
ERRATAS = {"kolor": "color", "kolores": "colores", "asen": "hacen", "acen": "hacen", "azen": "hacen", "embio": "envio",
           "embios": "envios", "enbio": "envio", "enbios": "envios", "ay": "hay", "ke": "que", "k": "que", "q": "que",
           "xq": "porque", "llgea": "llega", "sirbe": "sirve", "surdos": "zurdos", "kuanto": "cuanto", "kuando": "cuando", "aser": "hacer"}


def normalizar(texto, propias=frozenset()):
    """Sin tildes ni signos, con los errores de tipeo comunes corregidos."""
    t = re.sub(r"([a-z])\1{2,}", r"\1", simple(texto))
    t = re.sub(r"([a-z])\1\b", r"\1", t)   # "medidass", "holaa"
    palabras = []
    for p in re.findall(r"[a-z0-9]+(?:/[0-9]+)?", t):
        p = ERRATAS.get(p, p)
        if len(p) >= 4 and p.isalpha() and p not in RELLENO and p not in VOCABULARIO and p not in propias and p not in PEDIDO_COLOR \
                and not p.startswith(tuple(VOCABULARIO)):   # "llegar" o "sirven" no son errores
            p = (difflib.get_close_matches(p, VOCABULARIO, 1, 0.8) or [p])[0]
        palabras.append(p)
    return " ".join(palabras)


def reconocer(texto, ficha, aviso):
    """(temas, lo que coincidió de cada uno), o (None, motivo) si hay algo que no se entiende."""
    propias = frozenset(re.findall(r"[a-z0-9]+", simple(f"{ficha.get('nombre', '')} {aviso.get('title', '')}")))
    t = normalizar(texto, propias)
    if NO.search(t) or NO.search(simple(texto)):
        return None, "es para el dueño"
    temas = {}
    for tema, patrones in TEMAS:
        for patron in patrones:
            while m := re.search(patron, t):
                temas.setdefault(tema, []).append(m[0])
                t = f"{t[:m.start()]} | {t[m.end():]}"
    sobra = [p for p in re.findall(r"[a-z0-9/]+", t) if p not in RELLENO and p not in propias]
    if sobra or not temas or len(temas) > 2:
        return None, "no se reconoce" if sobra or not temas else "son muchas cosas"
    return temas, ""


def _frases(texto):
    return [f.strip().rstrip(".") for f in re.split(r"(?<=[.!?])\s+", " ".join(str(texto or "").split())) if f.strip()]


def _publicas(ficha):
    """Las frases de la descripción que sirven de respuesta: sin el autor del diseño ni invitaciones a pedir algo a medida."""
    return [f for f in _frases(ficha.get("descripcion"))
            if not re.search(r"^Diseño (propio|de un autor|original)|avisanos|personaliz|a medida|nombre que quieras", f, re.I)]


def _hasta(frases, largo=230):
    elegidas = []
    for f in frases:
        if elegidas and len(". ".join([*elegidas, f])) > largo:
            break
        elegidas.append(f)
    return ". ".join(elegidas)


def _lista(cosas):
    return cosas[0] if len(cosas) == 1 else f"{', '.join(cosas[:-1])} y {cosas[-1]}"


def _colores(ficha, aviso, dicho):
    pedidos = {PEDIDO_COLOR[p] for d in dicho for p in d.split() if p in PEDIDO_COLOR}
    variantes = [a.get("value_name", "") for v in aviso.get("variations") or [] if v.get("available_quantity", 1)
                 for a in v.get("attribute_combinations") or [] if a.get("id") == "COLOR"]
    if variantes:
        hay = [x.lower() for x in variantes]
        if pedidos - {c for c in COLORES if COLORES[c] in hay}:
            return None
        return f"Viene en {_lista(hay)}: elegís el color al comprar"
    como = str(ficha.get("personalizable") or "").strip().rstrip(".")
    suyos = ficha.get("colores_png") or ficha.get("colores") or []
    if ficha.get("colores_cerrados"):
        if re.match(r"(Viene|Color)", como):
            return como + (". Nos decís el color por la mensajería de Mercado Libre después de comprar" if como.startswith("Color") else "")
        return None
    despues = "Después de la compra nos decís cuál querés por la mensajería de Mercado Libre"
    if como.startswith("Color a elección (10 colores"):
        todos = list(COLORES)
        if pedidos - set(todos):
            return None
        si = f"Sí, lo hacemos en {_lista([COLORES[c] for c in todos if c in pedidos])}. " if pedidos else ""
        return f"{si}{'Hay' if si else 'Lo hacemos en'} 10 colores: {_lista([COLORES[c] for c in todos])}. {despues}"
    if como.startswith("Color") and not pedidos - set(suyos):
        if como != "Color a elección" and not como.startswith("Color a elección;"):
            return f"{como}. {despues}"
        if suyos:
            return f"Colores disponibles: {_lista([COLORES.get(c, c) for c in suyos])}, entre otros. {despues}"
    return None


def _medidas(ficha, aviso):
    m = ficha.get("medidas_unidad")
    if not m:   # lo mismo que publica la descripción: solo piezas sueltas, nunca el conjunto de un juego
        if len(ficha.get("piezas") or []) != 1 or re.search(r"\(x\d+\)|^Pack de \d+", ficha.get("nombre", ""), re.I):
            return None
        m = ficha.get("medidas_mm")
    if not m or not all(m.get(k) for k in ("largo", "ancho", "alto")):
        return None
    largo, ancho, alto = (f"{m[k] / 10:g}".replace(".", ",") for k in ("largo", "ancho", "alto"))
    cada = "Cada unidad mide" if ficha.get("medidas_unidad") or aviso.get("_pack", 1) > 1 else "Mide"
    return f"{cada} aproximadamente {largo} x {ancho} x {alto} cm (largo x ancho x alto)"


def _incluye(ficha, aviso, dicho):
    frases = _frases(ficha.get("descripcion")) + _frases(ficha.get("personalizable"))
    objeto = next((m[0] for d in dicho if (m := re.search(rf"\b{OBJETO}\b", d))), None)
    if objeto and not re.search(r"\bcuant", " ".join(dicho)):
        clave = objeto[:6].rstrip("s")
        con = [f for f in frases if clave in simple(f)]
        elegida = next((f for f in con if "incluid" in simple(f)), None) or \
            next((f for f in con if re.search(r"\b(viene con|incluye|trae)\b", simple(f))), None)
        return elegida and _hasta([elegida])
    n, nombre = aviso.get("_pack", 1), ficha.get("nombre", "")
    trae = next((f for f in _publicas(ficha) if re.search(r"\bviene con\b", f)), None)
    if n == 1 and trae:
        return _hasta([trae])
    juego = re.search(r"\(x(\d+)\)|^Pack de (\d+) |\bx(\d+)$", nombre, re.I)
    k = int(next(g for g in juego.groups() if g)) if juego else 0
    if k:
        return f"Esta publicación trae {n} juegos de {k} ({n * k} unidades)" if n > 1 else f"Esta publicación trae un juego de {k} unidades"
    if n > 1:
        return f"Esta publicación es un pack de {n} unidades"
    if re.search(r"\b(set|juego|pack) de \d+|^(dos|tres) |\b(dos|tres|\d+) (bases|tees|conos|puertas|varillas|pelotas)\b",
                 simple(ficha.get("descripcion"))):
        return _hasta(_publicas(ficha)) or None
    return "La publicación es por 1 unidad" if len(ficha.get("piezas") or []) == 1 else None


def _envio(aviso):
    sh = aviso.get("shipping") or {}
    if sh.get("mode") == "me2":
        if sh.get("free_shipping"):
            return "El envío es gratis por Mercado Envíos, y la fecha estimada te la muestra Mercado Libre en la publicación"
        return "Va con Mercado Envíos: el costo y la fecha estimada te los muestra Mercado Libre arriba en la publicación, según tu domicilio"
    if sh.get("mode") in ("not_specified", "custom"):
        return "El envío se coordina después de la compra por la mensajería de Mercado Libre"
    return None


def _llegada(aviso):
    mode = (aviso.get("shipping") or {}).get("mode")
    if mode == "me2":
        return "La fecha estimada de llegada a tu domicilio te la muestra Mercado Libre en la publicación"
    return _envio(aviso) or ""


def _contestar(tema, dicho, ficha, aviso):
    if tema == "factura":
        return None   # se reconoce, pero en público y en la cuenta de ML la contesta el dueño
    if tema == "colores":
        return _colores(ficha, aviso, dicho)
    if tema == "medidas":
        return _medidas(ficha, aviso)
    if tema == "material":
        metal = " El mosquetón y la argolla son de metal." if "argolla de metal" in str(ficha.get("descripcion")) else ""
        return f"Es de PLA, un plástico rígido, impreso en 3D.{metal} Con mucho calor (al sol dentro del auto) se puede deformar"
    if tema == "incluye":
        return _incluye(ficha, aviso, dicho)
    if tema == "uso":
        return _hasta(_publicas(ficha)) or None
    if tema == "stock":
        return "Sí, está disponible: lo podés comprar desde la publicación"
    if tema == "cantidad":
        otro = aviso.get("_otro_pack")
        if not otro:
            return None
        que = "por unidad" if otro == 1 else f"con un pack de {otro}"
        return f"Tenemos otra publicación de este producto {que}: la encontrás entre nuestras publicaciones"
    if tema == "zurdos":
        datos = simple(f"{ficha.get('descripcion', '')} {ficha.get('personalizable', '')}")
        if re.search(r"version para diestros o zurdos", datos):
            return "Hay versión para diestros y para zurdos: después de la compra nos decís cuál por la mensajería de Mercado Libre"
        return "Sirve para diestros y para zurdos" if "para diestros y zurdos" in datos else None
    return None


def segura(texto):
    """Las reglas de Mercado Libre: sin contactos, links, redes, direcciones, tiendas de afuera ni emojis."""
    if not texto or len(texto) > LARGO_ML:
        return False
    t = simple(texto)
    return not (re.search(r"[@{}<>_]|\bNone\b", texto)
                or any(ord(c) >= 0x2190 for c in texto)   # emojis y símbolos
                or re.search(r"(\d[\s().+-]*){7,}", texto)
                or re.search(r"https?:|www\.|\w\.(com|ar|net|org|io|me|ly)\b|\b(instagram|insta|ig|facebook|tiktok|youtube|twitter|"
                             r"telegram|whats ?app|wsp|wpp|wasap|guasap|gmail|hotmail|printables|thingiverse|makerworld|tiendanube|"
                             r"amazon|aliexpress|temu|shopify)\b|escrib(inos|ime|anos)|llam(anos|ame)|contactanos|seguinos|"
                             r"\b(calle|avenida|av\.) |nuestra (web|pagina|tienda|direccion)|direccion:", t))


def responder(texto, ficha, aviso, v):
    """(respuesta, tema) o (None, por qué no). `ficha`: info.yaml. `aviso`: el item de la API, más `_pack` (unidades del aviso)
    y `_otro_pack` (unidades de la otra publicación activa del mismo producto, si la hay). `v`: vacaciones.datos()."""
    if not v or v.get("previo"):
        return None, "fuera de fecha"
    if not ficha or aviso.get("status") != "active" or not aviso.get("available_quantity"):
        return None, "sin ficha o sin stock"
    temas, motivo = reconocer(texto, ficha, aviso)
    if not temas:
        return None, motivo
    nombre = " y ".join(temas)
    partes = []
    for tema, dicho in temas.items():
        if tema == "plazo":   # la fecha de salida la dice siempre la línea del descanso
            parte = "" if "envio" in temas else _llegada(aviso)
        elif tema == "envio":
            parte = _envio(aviso)
            if not parte:
                return None, nombre
        else:
            parte = _contestar(tema, dicho, ficha, aviso)
            if not parte:
                return None, nombre
        if parte:
            partes.append(parte)
    descanso = f"Estamos de descanso hasta el {v['hasta_corto']}: podés comprar igual y lo despachamos desde el {v['vuelve_corto']}."
    respuesta = " ".join(["¡Hola!", *(p.rstrip(".") + "." for p in partes), descanso, "Saludos, GolfCraft3D."])
    return (respuesta, nombre) if segura(respuesta) else (None, nombre)


def aviso_local(slug):
    """Un aviso mínimo con lo que hay en contenido/mercadolibre.json, para probar sin la API. (ficha, aviso) o (ficha, None)."""
    from . import mercadolibre as ml
    p = ml.cargar()["productos"].get(slug) or {}
    ficha = yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8"))
    if not p.get("item_id"):
        return ficha, None
    n = p.get("pack") or 1
    precio = next((f["precio"] for f in p.get("calculo") or [] if f["pack"] == n), None)
    return ficha, {"title": ml.titulo(ficha, n), "price": precio, "status": p.get("status_ml") or "active",
                   "available_quantity": ml.CFG["stock"], "_pack": n,
                   "_otro_pack": (p.get("entrada") or {}).get("pack") if p.get("status_ml") == "active" else None,
                   "shipping": {"mode": "not_specified" if ml.a_convenir(ficha) else "me2",
                                "free_shipping": bool(precio and precio >= ml.CFG["umbral_envio_gratis"] and not ml.a_convenir(ficha))}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["ver"])
    ap.add_argument("slug")
    ap.add_argument("pregunta")
    ap.add_argument("--fecha", help="AAAA-MM-DD (por defecto, hoy)")
    a = ap.parse_args()
    ficha, aviso = aviso_local(a.slug)
    if not aviso:
        raise SystemExit(f"{a.slug} no tiene aviso publicado")
    respuesta, tema = responder(a.pregunta, ficha, aviso, vacaciones.datos(date.fromisoformat(a.fecha) if a.fecha else None))
    print(f"[{tema}]\n{respuesta or '(no contesta: queda para el dueño)'}")


if __name__ == "__main__":
    main()
