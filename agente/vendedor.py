"""Qué le contesta el agente a una persona que escribe por primera vez en Instagram (pedido del dueño, 31/12/2026).

Reglas del dueño: todo lo que dice es verdad, no inventa, no cierra ventas y le pasa la charla cuando está a punto de comprar.
- No usa ninguna IA: arma la respuesta con textos fijos y datos de la web (precios.json) y de las fichas (info.yaml). Lo que no
  está ahí no lo dice: le avisa a la persona que lo confirma el equipo y le pregunta al dueño por Telegram.
- Vende preguntando: entiende para qué lo quiere, recomienda hasta tres productos, muestra el beneficio, ofrece el regalo vigente
  y hace una sola pregunta por mensaje. Sin urgencia falsa, sin "el más vendido", sin descuentos inventados.
- Pasa la charla (tipo "pase") cuando la persona quiere comprar, pregunta cómo pagar un producto elegido o deja el código postal;
  también con reclamos, pedidos hechos, personalizados y mayoristas. Después de un pase no escribe más.

decidir(charla, cat, conf, regalo) no se conecta a nada: `charla` es [(es_nuestro, texto)], lo más viejo primero.
"""
import math
import re
import unicodedata
from dataclasses import dataclass, field

import requests
import yaml

from .calendario import RAIZ

WEB = "https://golfcraft3d.github.io"
SALUDO = "¡Hola! Soy Carpi, el asistente automático de GolfCraft3D 🤖"   # por esta frase, o por la firma, se reconoce al agente
FIRMA = "— Carpi 🤖"
PASE = "Te sigue una persona del equipo por acá"                           # si está en la charla, el agente ya no escribe
TOPE_CHARLA = 8                                                           # respuestas automáticas por persona, en total
TOPE_BYTES = 980                                                          # Instagram corta en 1000

VACIAS = set("""a al algo algun alguna aca ahi ante asi aun buen buena buenas bueno buenos con cual cuales cuando cuanto cuantos cuanta
cuesta cuestan costo como consulta consultar consulto chicos de del desde dia dias donde el ella ellos en era es esa ese eso esta este esto
estos estan estas esos esas favor fue gente ha hace hacen hay hola la las le les lo los mas me mi mis muy necesito no nos noche noches o os
para pero pasas pasame podes podrias podrian por porfa porfavor porque precio precios quiero queria quisiera que quien saber se ser si sale
salen sin sobre son soy su sus tal tambien tarde tardes te tenes tenias tenes tienen tiene tengo todo todos tu tus un una uno unos unas valor
vale valen ver vi vos y ya yo info informacion interesa interesan interesado interesada gustaria gusta gusto gustan comprar golf producto
productos venden vende vender hacer envio envios enviar envian mandan mandas color colores busco buscando buscaba ando estoy pasar decir
decime dime contame publicacion publicaron publicado foto fotos video reel historia instagram pagina web link catalogo lista usted ustedes
hey holis holaa buenass che amigo amigos linda lindo juego juega jugar golfista cosa cosas entonces igual ahora hoy ok pasarias aprox
mandame mostrame opciones opcion alguno algunos tipo tenian vendes mirando estaba queres quieren sea seria cada unidad unidades sos llevo llevar llevando
hablar persona alguien mano nada otra otro otros otras tan capo genio maestro jefe crack vieron visto""".split())
INFO = re.compile(r"\b(info|informacion|fotos?|imagen(es)?)\b")
LUGARES = set("""buenos aires cordoba mendoza santa rosario salta jujuy tucuman neuquen rio negro chubut san juan luis chaco corrientes misiones
formosa entre rios pampa catamarca rioja santiago estero tierra fuego ushuaia bariloche plata mar caba capital federal gba bahia blanca
argentina pais interior provincia zona norte sur oeste parana posadas resistencia pilar tigre nordelta moron quilmes escobar tandil""".split())
DE_FECHA = re.compile(r"navid|papa-noel")   # de temporada: no los sugiere solo, sí si los nombran
AMABLES = set("""gracias muchas mil ok oka okey okay dale genial buenisimo buenisima barbaro perfecto joya listo lindo linda lindos lindas
hermoso hermosa hermosos hermosas espectacular increible crack cracks felicitaciones felicidades excelente excelentes jaja jajaja jajajaja feliz
navidad anio ano nuevo fiestas igualmente abrazo saludos bien copado copada tremendo tremenda bello bella wow uau amo encanta encantan encanto
quedo quedaron trabajo trabajos claro bueno barbara super sii siii seguro""".split())
AFIRMA = re.compile(r"\b(si|sii+|dale|ok|oka|okey|ese|esa|esos|este|claro|me gusta|me gusto|me encanta|me encanto|me interesa|perfecto|"
                    r"genial|joya|barbaro|buenisimo)\b")

POSTVENTA = re.compile(r"\b(rot[oa]s?|rompi\w*|fallad[oa]s?|falla|defect\w*|reclam\w*|devolver\w*|devuelv\w*|estafa\w*|denunci\w*|reembols\w*|"
                       r"arrepent\w*|seguimiento|tracking|comprobante|transferi|transferido|pague|pagado|abone|mi (pedido|compra|paquete)|"
                       r"(ya|les|te|les) compre|compre (un|una|el|la|en|hace)|no me lleg\w*|no lleg\w*|me llego(?! (tu|su|la|el) (publicidad|mensaje|anuncio))|cancel\w*|mentira|enojad\w*|mal estado|"
                       r"equivocad\w*|falt[ao]n?)\b")
ESPECIAL = re.compile(r"\b(mayorista\w*|por mayor|revend\w*|reventa|canje\w*|colabor\w*|sponsor\w*|influencer|embajador\w*|logo|logos|"
                      r"personaliz\w*|a medida|empresa|empresas|corporativ\w*|presupuesto|factura|clase|clases|trabajan con|proveedor\w*)\b")
NO_QUIERE = re.compile(r"\b(no (lo |la |los |las )?(quiero|necesito)|no me interesa|no gracias|no por ahora|por ahora no)\b")
PIENSA = re.compile(r"\b(lo pienso|lo voy a pensar|voy a pensar\w*|despues (te|les) (aviso|digo|escribo)|mas adelante|lo veo|lo consulto|"
                    r"te aviso|les aviso|cualquier cosa (te|les) (aviso|escribo))\b")
CARO = re.compile(r"\b(caro|cara|caros|caras|carisim\w*|mucha plata|se me va|mas (barato|economico|baratos|economicos))\b")
_N = r"(?:\d{1,2}|un|uno|una|dos|tres|cuatro|cinco|seis|diez)"
COMPRA = re.compile(rf"\b((lo|la|los|las) (quiero|compro|llevo|reservo|encargo)|me (lo|la|los|las) (llevo|quedo)|"
                    rf"(quiero|quisiera|queria|me gustaria) (comprar\w*|pedir\w*|encargar\w*|llevar\w*|{_N}|ese|esa|esos|este|esta|el|la|los|las)"
                    r"(?! (precio|precios|link|catalogo|info|lista|costo|valor|pagina))|"
                    r"como (lo |la |los |las |hago para |puedo )?(compro|comprar\w*|pido|pedir\w*|encargo|encargar\w*|hacemos)|"
                    r"(pasame|mandame|pasas|pasarias) (el |tu |los )?(alias|cbu|datos)|alias|cbu|cvu|te transfiero|reserva\w*)\b")
FECHA = re.compile(r"\b(urgente|para (hoy|manana|el (lunes|martes|miercoles|jueves|viernes|sabado|domingo|\d+))|llega(ria)? (para|antes)|"
                   r"antes (de|del)|reyes)\b")
PRECIO = re.compile(r"\b(precio|precios|cuanto|cuanta|sale|salen|cuesta|cuestan|vale|valen|valor|costo)\b|\$")
PREGUNTA = re.compile(r"\?|\b(sirve\w*|puede\w*|puedo|podria\w*|entra\w*|aguanta\w*|resiste\w*|trae\w*|incluye\w*|viene\w*|se puede|garantia)\b")
PERSONA = re.compile(r"\b(habl\w+|charlar|comunicar\w*|atiend\w+) (con )?(una persona|alguien|un humano|el dueno|vos|ustedes)\b")
OTRA_CUENTA = re.compile(r"\bcuant[oa]s? (mide\w*|pesa\w*|tarda\w*|demora\w*|dias|tiempo|viene\w*|trae\w*|son|hay)\b|\bcuanto (sale|cuesta|es|esta) (el )?envio\b")
TEMAS = (   # orden de las respuestas; al dueño solo le llega lo que no cae en ninguno
    ("palos", re.compile(r"\b(venden|tienen|hacen|busco|tenes) (palos|hierros|putters?|drivers?)\b")),
    ("envio", re.compile(r"\b(envio|envios|envian|enviar|mandan|mandas|correo|interior|provincia|domicilio|codigo postal|andreani|oca)\b")),
    ("retiro", re.compile(r"\b(retir\w*|local|showroom|direccion|donde (estan|son|quedan)|de donde|ubicad\w*|ubicacion|pasar a buscar|"
                          r"paso a buscar|en persona)\b")),
    ("pago", re.compile(r"\b(pago|pagar|pagos|paga|pagan|tarjeta|tarjetas|cuotas|transferencia|efectivo|mercado ?pago|medios de pago)\b")),
    ("demora", re.compile(r"\b(demora\w*|tarda\w*|cuando (llega|estaria|lo tengo)|plazo|cuantos dias|stock|disponib\w*|entrega\w*)\b")),
    ("cantidad", re.compile(r"\b(descuento\w*|rebaja\w*|promo|promos|promocion\w*|oferta\w*|por cantidad|llevando)\b")),
    ("material", re.compile(r"\b(material\w*|plastico|pla|impres[oa]s?|3d|calor)\b")),
    ("cambios", re.compile(r"\b(cambio|cambios|garantia|devolucion\w*)\b")),
    ("medidas", re.compile(r"\b(medida|medidas|mide|miden|tamano|grande|alto|ancho|largo)\b")),
    ("uso", re.compile(r"\b(como se usa|como funciona|para que (es|sirve)|que es)\b")),
    ("robot", re.compile(r"\b(robot|bot|sos una persona|sos real|inteligencia artificial|automatico)\b")),
    ("colores", re.compile(r"\b(color|colores)\b")),
    ("catalogo", re.compile(r"\b(catalogo|que (tienen|venden|hacen|productos|mas)|pagina|web|link|lista de precios|info|informacion|fotos?|imagen(es)?)\b")),
)
TEXTOS = {
    "palos": "Palos no hacemos: lo nuestro son accesorios de golf impresos en 3D.",
    "envio": "📦 Enviamos por correo y el costo depende de tu código postal: una persona del equipo te pasa el valor exacto antes de que pagues.",
    "retiro": "📍 No tenemos local ni retiro en persona: todos los pedidos salen por correo.",
    "pago": "💳 Por acá se paga por transferencia a Mercado Pago, con el total ya confirmado. Si preferís tarjeta, buena parte de los "
            "productos también está en Mercado Libre.",
    "demora": "⏱️ Lo imprimimos a pedido: normalmente tarda de 1 a 5 días hábiles, más lo que demore el correo.",
    "cantidad": "En los productos de más de $10.000 hay descuento desde 2 unidades iguales, y un poco más desde 4.",
    "material": "Son de PLA, un plástico rígido. Aguanta bien el uso normal; eso sí, no conviene dejarlo al sol dentro del auto, porque con mucho calor se puede deformar.",
    "cambios": "Si llega dañado o con una falla, nos mandás una foto dentro de los 10 días y lo reponemos o te devolvemos el dinero. También "
               "tenés 10 días para arrepentirte, salvo en los personalizados.",
    "robot": "Sí, soy un asistente automático: te ayudo a elegir, y el pedido lo cierra siempre una persona del equipo.",
    "catalogo": f"⛳ Acá está todo el catálogo, con fotos, colores y precios: {WEB}",
}
BIENVENIDA = "¡Gracias por escribirnos! Hacemos accesorios de golf impresos en 3D, a pedido."
QUE_BUSCAS = "¿Qué andás buscando: algo para practicar, para llevar a la cancha o para regalar?"
CIERRE = "¿Me decís cuántos querés y tu código postal?"
NUMERO = "¿Cuál de esos te gustó? Decime el número."
CUAL = f"¿Cuál te gustó? Decime el nombre o qué hace. Si querés mirar, están todos con su precio acá: {WEB}"
DUDA = "Eso prefiero confirmarlo con el equipo antes de decirte algo que no sea exacto. Ya les pasé tu pregunta y te contestan por acá."
ADJUNTO = "Las fotos, los audios y las publicaciones no los puedo ver, pero ya se lo pasé al equipo. Si me lo escribís, te voy ayudando."
MOTIVOS = {"cerrar": "🔥 LISTO PARA CERRAR", "reclamo": "🚨 RECLAMO O PEDIDO YA HECHO", "especial": "💼 PEDIDO ESPECIAL PARA COTIZAR",
           "persona": "🙋 QUIERE HABLAR CON UNA PERSONA",
           "largo": "💬 CHARLA LARGA: SEGUILA VOS", "duda": "❓ CONFIRMALE ESTO VOS"}
NUMEROS = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "diez": 10}


@dataclass
class Decision:
    tipo: str = "nada"          # nada | charla | duda | pase
    motivo: str = ""            # clave de MOTIVOS
    texto: str | None = None
    datos: dict = field(default_factory=dict)   # producto, color, cantidad, cp


ABREVIADAS = {"q": "que", "k": "que", "ke": "que", "xq": "porque", "pq": "porque", "tmb": "tambien", "tb": "tambien", "cto": "cuanto", "cdo": "cuando",
              "cuant": "cuanto", "dnd": "donde", "msj": "mensaje", "grax": "gracias", "gcias": "gracias", "cel": "celular", "x favor": "por favor"}


def simple(t):
    t = unicodedata.normalize("NFKD", t or "")
    t = re.sub(r"\s+", " ", "".join(c for c in t if not unicodedata.combining(c)).lower()).strip()
    return re.sub(rf"\b({'|'.join(ABREVIADAS)})\b", lambda m: ABREVIADAS[m[1]], t)   # como se escribe en el chat


def raiz(p):
    """Singular aproximado: "marcadores" y "marcador" cuentan igual."""
    return p[:-2] if len(p) > 5 and p.endswith("es") and p[-3] in "rlndj" else p[:-1] if len(p) > 3 and p.endswith("s") else p


def palabras(t):
    return [raiz(p) for p in re.findall(r"[a-z]+", simple(t)) if len(p) > 2 and p not in VACIAS]


def pesos(n):
    return "$" + f"{n:,}".replace(",", ".")


def catalogo(conf, precios=None):
    """{slug: ficha} de lo que hoy muestra la web, con su precio. Sin la web, no se dice ningún precio."""
    if precios is None:
        r = requests.get(f"{WEB}/precios.json", timeout=30)
        r.raise_for_status()
        precios = r.json()["precios"]
    out = {}
    for slug, p in precios.items():
        f = RAIZ / "productos" / slug / "info.yaml"
        if not f.exists():
            continue
        i = yaml.safe_load(f.read_text(encoding="utf-8"))
        nombre = p.get("nombre") or i["nombre"]   # los packs de la web dicen cuántos vienen
        ficha = i.get("ficha") or {}
        m = i.get("medidas_mm") or {}
        # en los juegos, la medida de la ficha es la de todas las piezas acomodadas: esa pregunta la contesta el dueño
        juego = p.get("incluye") or i.get("medidas_unidad") or re.search(r"\bx ?\d|varillas", simple(nombre))
        out[slug] = {"nombre": nombre, "precio": int(p["precio"]), "palabras": set(palabras(nombre)),
                     "otras": set(palabras(" ".join((conf.get("otros_nombres") or {}).get(slug, [])))),
                     "que_es": (p.get("incluye") or ficha.get("que_es") or "").strip(),
                     "uso": str(ficha.get("para_que_sirve") or "").strip(),
                     "cerrado": bool(i.get("colores_cerrados")), "eleccion": str(i.get("personalizable") or "").strip(" ."), "colores": [str(c) for c in i.get("colores") or []],
                     "medidas": "" if juego or not isinstance(m, dict) or not all(m.get(k) for k in ("largo", "ancho", "alto"))
                     else " × ".join(str(round(m[k])) for k in ("largo", "ancho", "alto")) + " mm", "categoria": i.get("categoria")}
    return out


def buscar(texto, cat):
    """Productos que nombra el mensaje, del más probable al menos. Uno solo si se distingue bien del resto."""
    pide = set(palabras(texto))
    n = len(cat)
    todas = {s: v["palabras"] | v["otras"] for s, v in cat.items()}
    veces = {p: sum(p in v for v in todas.values()) for p in pide}
    puntos = {s: sum(math.log(1 + n / veces[p]) for p in pide & v) for s, v in todas.items()}
    orden = sorted((s for s in puntos if puntos[s] > 0), key=lambda s: (-puntos[s], len(cat[s]["palabras"]), s))
    return [s for s in orden if puntos[s] >= puntos[orden[0]] * 0.85] if orden else []


def necesidad(t, conf):
    """(clave, datos) de lo que busca la persona, según config.yaml > respuesta_dm > recomendar."""
    for k, d in (conf.get("recomendar") or {}).items():
        if re.search(rf"\b({d['palabras']})", t):
            return k, d
    return None, None


def productos_de(texto, cat, conf):
    """Lo que nombra un mensaje. "algo para el putt" es una necesidad; "el hoyo de putt", un producto."""
    t = simple(texto)
    resto = t
    for d in (conf.get("recomendar") or {}).values():
        resto = re.sub(rf"\b({d['palabras']})[a-z]*", " ", resto)
    if resto != t and not buscar(resto, cat):
        return []
    return buscar(texto, cat)


def elegido(t, lista):
    """De la última lista numerada que mandó el agente, cuál eligió ("el 2", "el segundo", "rojo, 1, 1636")."""
    if re.search(rf"\b(quiero|llevo|serian|x) ?{_N}\b|\b{_N} (unidades|iguales)\b", t):
        return None   # "quiero 3": puede ser la cantidad
    m = re.fullmatch(r"(?:me gusta |prefiero |la opcion |opcion )?(?:el |la )?(?:numero )?([123])\b.{0,40}", t)
    if m:
        return lista[int(m[1]) - 1] if int(m[1]) <= len(lista) else None
    for i, p in enumerate((r"primer[oa]?", r"segund[oa]", r"tercer[oa]?")):
        if re.search(rf"\b(el|la) {p}\b", t) and i < len(lista):
            return lista[i]
    if re.search(r"\b(el|la) ultim[oa]\b", t) and lista:
        return lista[-1]
    m = re.search(r"(?<![\d.,$])\b([123])\b(?![.,]?\d)|^(uno|dos|tres)\b", t)
    n = (NUMEROS.get(m[2]) or int(m[1])) if m else 0
    return lista[n - 1] if 0 < n <= len(lista) else None


def color_re(c):
    c = simple(c)
    c = {"marroncito": "marron(cito)?"}.get(c, c)
    return rf"\b{c[:-1]}[oa]s?\b" if c.endswith("o") else rf"\b{c}(e?s)?\b"


def leer(charla, cat, conf, colores):
    """Lo que ya se sabe de la charla: producto, color, cantidad y código postal."""
    d, lista, pregunto = {}, [], ""
    for nuestro, texto in charla:
        if nuestro:
            lista = lista if NUMERO in texto else re.findall(rf"{re.escape(WEB)}/p/([a-z0-9-]+)/", texto) if "\n2) " in texto else []
            pregunto = texto
            continue
        t = simple(texto)
        hallados = productos_de(texto, cat, conf)
        if len(lista) > 1 and "gastar menos" not in pregunto and d.get("producto") not in hallados:
            d.pop("producto", None)   # le mostró otros: hasta que elija, no se sabe cuál quiere
        uno = elegido(t, lista) if len(lista) > 1 else None
        if uno in cat:
            d["producto"] = uno
        elif len(hallados) == 1:
            d["producto"] = hallados[0]
        for c in colores:
            if re.search(color_re(c), t):
                d["color"] = c
        m = re.search(r"(?<![\d$.,])\b[a-z]?([1-9]\d{3})(?:[a-z]{3})?\b(?![.,]?\d)", t)
        if m and not re.fullmatch(r"20[23]\d", m[1]) and not re.search(r"\$|\bpesos\b", t):
            d["cp"] = m[1]
        m = re.search(rf"\b(?:x ?|quiero |serian |llevo |por )({_N})\b|\b({_N}) (?:unidades|iguales|de es[oa]s)\b", t)
        n = (m[1] or m[2]) if m else None
        if not n and "cuántos" in pregunto and not uno:
            m = re.search(rf"(?<!\d)({_N})\b(?!\d)", t)
            n = m[1] if m else None
        for m in re.finditer(r"(?<![\d$.,])\b(\d{2,3}) ([a-z]+s)\b", t):   # "50 llaveros", no "15 pro max"
            if m[2] in ("unidades", "personas", "regalos", "jugadores", "socios") or any(raiz(m[2]) in v["palabras"] for v in cat.values()):
                n = m[1]
        if n:
            d["cantidad"] = NUMEROS.get(n) or int(n)
    return d


def linea(slug, cat):
    p = cat[slug]
    return f"{p['nombre']}: {pesos(p['precio'])}, más el envío.\nFotos y colores: {WEB}/p/{slug}/"


def linea_regalo(slug, cat, regalo):
    """El llavero de regalo, solo si está vigente (config.yaml > regalo_web). Montos y fecha, los mismos de la web."""
    if not regalo or slug == regalo["slug"]:
        return ""
    precio, (piso, _) = cat[slug]["precio"], regalo["niveles"][0]
    van = max([n for monto, n in regalo["niveles"] if precio >= monto] or [0])
    if van:
        cuantos = "un llavero de Carpi" if van == 1 else f"{van} llaveros de Carpi"
        return f"🎁 Con este pedido te llevás {cuantos} de regalo, hasta el {regalo['hasta']}."
    falta = piso - precio
    otro = next((s for s in regalo["sugeridos"].get(cat[slug]["categoria"]) or [] if s in cat and s != slug and cat[s]["precio"] >= falta), None)
    suma = f": por ejemplo, sumando {cat[otro]['nombre']} ({pesos(cat[otro]['precio'])})" if otro else ""
    return f"🎁 Desde {pesos(piso)} en productos va un llavero de Carpi de regalo, hasta el {regalo['hasta']}. Te faltan {pesos(falta)}{suma}."


def linea_colores(slug, cat, colores):
    """En qué colores se hace, según la ficha y los colores de PLA que hay (config.yaml > colores)."""
    hay = f"{', '.join(colores[:-1])} y {colores[-1]}"
    if not slug:
        return f"🎨 Trabajamos con {len(colores)} colores: {hay}."
    p = cat[slug]
    if p["cerrado"] and "10 colores" not in p["eleccion"]:   # viene como viene: lo que dice la ficha
        return f"🎨 {p['eleccion']}." + (f" En la página lo ves en {' y en '.join(p['colores'])}." if len(p["colores"]) > 1 else "")
    que = re.sub(r" \(\d+ colores de PLA\)", "", p["eleccion"])
    return f"🎨 {que}: {hay}." if que.endswith("a elección") else f"🎨 {que}. Los colores que hay: {hay}."


def paso(d, cat):
    """La próxima pregunta: una sola, la que acerca a la persona a su pedido."""
    p = cat[d["producto"]]
    if not d.get("color") and len(p["colores"]) > 1:
        return "¿En qué color te lo imaginás? En la página podés ver cómo queda en cada uno."
    if d.get("cantidad"):
        return "¿Me pasás tu código postal? Así te confirman el total con el envío."
    return f"{CIERRE} Así te confirman el total con el envío."


def lista_productos(slugs, cat, con_detalle=True):
    return "\n".join(f"{i}) {cat[s]['nombre']}: {pesos(cat[s]['precio'])}." + (f" {cat[s]['que_es']}" if con_detalle and cat[s]["que_es"] else "")
                     + f"\n{WEB}/p/{s}/" for i, s in enumerate(slugs, 1))


def sobra(t, cat, conf, slugs, colores=()):
    """Palabras del mensaje que el agente no entiende: si vienen en una pregunta, la contesta el dueño."""
    for _, r in TEMAS:
        t = r.sub(" ", t)
    for r in (COMPRA, CARO, PIENSA, PRECIO, *(re.compile(color_re(c)) for c in colores)):
        t = r.sub(" ", t)
    for d in (conf.get("recomendar") or {}).values():
        t = re.sub(rf"\b({d['palabras']})[a-z]*", " ", t)
    conoce = set().union(*(cat[s]["palabras"] | cat[s]["otras"] for s in slugs)) if slugs else set()
    numeros = set(NUMEROS) | {"primero", "segundo", "tercero", "ultimo", "primera", "segunda", "tercera", "ultima", "codigo", "postal"}
    return [p for p in palabras(t) if p not in conoce and p not in AMABLES and p not in numeros and raiz(p) not in AMABLES]


def decidir(charla, cat, conf, regalo=None, colores=()):
    """La respuesta, con una última red: nunca manda dos veces seguidas lo mismo (31/12/2026, lo marcó el dueño)."""
    dec = _decidir(charla, cat, conf, regalo, colores)
    dichos = [t for n, t in charla if n]
    limpio = lambda x: x.replace(SALUDO, "").replace(FIRMA, "").strip()
    if dec.texto and dec.tipo == "charla" and dichos and limpio(dec.texto) == limpio(dichos[-1]) and NUMERO not in dec.texto:
        return Decision("duda", "duda", armar(["Perdón, creo que no te entendí bien. Ya le pasé tu mensaje al equipo y te contestan por acá."], "", dichos), dec.datos)
    return dec


def _decidir(charla, cat, conf, regalo=None, colores=()):
    ultimo = max((i for i, (n, _) in enumerate(charla) if n), default=-1)
    sin = [t for _, t in charla[ultimo + 1:]]
    dichos = [t for n, t in charla if n]
    eligiendo = bool(dichos and ("\n2) " in dichos[-1] or NUMERO in dichos[-1]))   # lo último que mandó fue una lista
    if not sin or any(PASE in t for t in dichos):
        return Decision()
    d = leer(charla, cat, conf, colores)
    antes = leer(charla[:ultimo + 1], cat, conf, colores)
    t = simple(" . ".join(sin))
    prod = d.get("producto") if d.get("producto") in cat else None

    def fin(tipo, partes, motivo="", pregunta=""):
        return Decision(tipo, motivo, armar(partes, pregunta, dichos), d)

    def pasar(motivo, partes, pedir=""):
        return fin("pase", [*partes, f"{PASE}.{' ' + pedir if pedir else ''}"], motivo)

    if len(dichos) >= TOPE_CHARLA:
        return pasar("largo", ["¡Gracias por la charla!"])
    if not re.search(r"[a-z0-9]", t):
        return Decision() if t.replace(".", "").strip() else fin("duda", [ADJUNTO], "duda")   # emojis: nada; foto, audio o publicación: el dueño
    if POSTVENTA.search(t):
        return pasar("reclamo", ["Gracias por avisarnos. Ya le pasé tu mensaje al equipo para que lo vea con vos."])
    if PERSONA.search(t):
        return pasar("persona", ["¡Claro! Ya le avisé al equipo."])
    if ESPECIAL.search(t) or (d.get("cantidad") or 0) >= 10:
        return pasar("especial", ["¡Gracias por el interés! Eso lo ve y lo cotiza una persona."],
                     "Si todavía no lo dijiste, dejá qué producto, cuántas unidades y para cuándo.")
    if NO_QUIERE.search(t):
        return fin("charla", [f"¡Todo bien! Gracias por escribirnos. Si más adelante buscás algo de golf, el catálogo está acá: {WEB}"])
    sueltas = [p for p in re.findall(r"[a-z]+", t) if len(p) > 1]
    temas = [k for k, r in TEMAS if r.search(t)]
    if (all(p in AMABLES or p in VACIAS for p in sueltas) and any(p in AMABLES for p in sueltas) and not temas and "?" not in t
            and not COMPRA.search(t) and not PRECIO.search(t) and not PIENSA.search(t) and d == antes):
        if eligiendo and AFIRMA.search(t) and "gracias" not in t:
            return fin("charla", [], pregunta=NUMERO)
        if not (prod and AFIRMA.search(t) and dichos and "?" in dichos[-1]) or re.search(r"\bgracias\b", t):
            return Decision()   # un gracias o un "qué lindo": no hace falta insistir
        if "código postal?" in dichos[-1]:
            return pasar("cerrar", [f"¡Buenísimo! Ya le pasé al equipo que querés {cat[prod]['nombre']}, así te confirman el total con el envío."],
                         "Para ganar tiempo, dejá " + ("" if d.get("cantidad") else "cuántos querés y ") + "tu código postal.")
        if "color" in dichos[-1]:
            return fin("charla", [], pregunta="¡Qué bueno! Decime el color que más te guste y seguimos.")

    hallados = productos_de(" . ".join(sin), cat, conf)
    if prod and antes.get("producto") != prod:
        hallados = [prod]       # nombró uno solo, o lo eligió de la lista
    clave, busca = necesidad(t, conf)
    pide_precio = bool(PRECIO.search(OTRA_CUENTA.sub(" ", t)))
    raras = sobra(t, cat, conf, set(hallados) | ({prod} if prod else set()), colores)
    duda = bool(FECHA.search(t)) or bool(raras and (PREGUNTA.search(t) or not (hallados or temas or clave or pide_precio or d != antes
                                                                              or COMPRA.search(t) or PIENSA.search(t) or CARO.search(t))))
    if "envio" in temas:
        raras = [p for p in raras if p not in {raiz(x) for x in LUGARES}]
        duda = bool(FECHA.search(t)) or bool(raras and PREGUNTA.search(t))
    if prod and prod == antes.get("producto") and not pide_precio and (duda or temas) and len(hallados) != 1:
        hallados = []           # pregunta algo de lo que ya estaba mirando: no se le cambia de producto
    if duda and not pide_precio or prod and prod == antes.get("producto") and temas:
        clave = None
    if "palos" in temas:
        hallados, clave = [], None
    if "medidas" in temas and (not prod or not cat[prod]["medidas"]):
        duda = True
    if "uso" in temas and (not prod or not cat[prod]["uso"]):
        duda = duda or bool(prod)

    partes = [TEXTOS[k] for k in temas if k in TEXTOS and not (k == "catalogo" and (hallados or clave or prod and INFO.search(t)))]
    if prod and not hallados and "catalogo" in temas and INFO.search(t):
        partes.append(linea(prod, cat))   # "me pasás más info?" de lo que está mirando
    if prod and "medidas" in temas and cat[prod]["medidas"]:
        partes.append(f"{cat[prod]['nombre']} mide {cat[prod]['medidas']} (largo, ancho y alto).")
    if prod and "uso" in temas and cat[prod]["uso"]:
        partes.append(cat[prod]["uso"])
    if "colores" in temas and not (d.get("color") and d.get("color") != antes.get("color")):
        partes.append(linea_colores(prod or (hallados[0] if len(hallados) == 1 else None), cat, list(colores)))

    compra = bool(COMPRA.search(t)) or ("pago" in temas and prod) or (d.get("cp") and d.get("cp") != antes.get("cp"))
    if compra and prod and (len(hallados) < 2 or prod in hallados):
        faltan = [x for x, ok in (("el color", d.get("color") or len(cat[prod]["colores"]) < 2), ("cuántos querés", d.get("cantidad")),
                                  ("tu código postal", d.get("cp"))) if not ok]
        pedir = f"Para ganar tiempo, dejá {' y '.join([', '.join(faltan[:-1]), faltan[-1]] if len(faltan) > 1 else faltan)}." if faltan else ""
        if duda:
            partes.append("Tu otra consulta también se la pasé al equipo.")
        return pasar("cerrar", [f"¡Buenísimo! Ya le pasé al equipo que querés {cat[prod]['nombre']}, así te confirman el total con el envío.",
                                *[x for x in partes if x != TEXTOS["envio"]]], pedir)
    if compra and not prod and not hallados and not clave:
        return fin("charla", partes, pregunta=NUMERO if eligiendo else "¡Genial! ¿Qué producto te gustó? Decime el nombre o qué hace, y lo busco.")

    pregunta = ""
    if PIENSA.search(t) and not pide_precio:
        link = f"{WEB}/p/{prod}/" if prod else WEB
        r = f" El llavero de regalo va hasta el {regalo['hasta']}." if regalo and prod and cat[prod]["precio"] >= regalo["niveles"][0][0] else ""
        partes.append(f"Dale, sin apuro. Te dejo la página para verlo tranquilo: {link}{r} Cualquier duda, escribime por acá.")
    elif CARO.search(t):
        partes.append("Te entiendo. Cada uno se imprime a pedido, no es un producto de serie.")
        menos = sorted((s for s, v in cat.items() if prod and s != prod and not DE_FECHA.search(s) and v["categoria"] == cat[prod]["categoria"]
                        and v["precio"] < cat[prod]["precio"]), key=lambda s: (-cat[s]["precio"], s))[-3:]
        if menos:
            partes.append("Si buscás gastar menos, mirá estos:\n" + lista_productos(menos, cat, False))
            pregunta = "¿Te sirve alguno? Decime el número."
        else:
            pregunta = "" if prod else CUAL
    elif len(hallados) == 1 and (hallados[0] != antes.get("producto") or pide_precio):
        s = hallados[0]
        nuevo = not any(f"/p/{s}/" in x and "1)" not in x for x in dichos)
        partes = [linea(s, cat), *([cat[s]["que_es"]] if nuevo and cat[s]["que_es"] and "uso" not in temas else []), *partes]
        if nuevo and not any("🎁" in x for x in dichos):
            partes.append(linea_regalo(s, cat, regalo))
        pregunta = paso(d, cat)
    elif len(hallados) > 1:
        partes.insert(0, "Mirá, estos son (el envío va aparte):\n" + lista_productos(hallados[:3], cat, False))
        pregunta = "Decime el número y te cuento más." + (f" Hay más en {WEB}" if len(hallados) > 3 else "")
    elif clave:
        s = [x for x in busca["productos"] if x in cat][:3]
        partes.insert(0, f"{busca['frase']}\n{lista_productos(s, cat)}")
        pregunta = busca.get("pregunta") or "¿Cuál te llama más? Decime el número y te cuento cómo seguir."
    elif prod:
        if "🎁" in " ".join(partes + dichos) or "cantidad" not in temas:
            pass
        else:
            partes.append(linea_regalo(prod, cat, regalo))
        if pide_precio:
            partes.insert(0, linea(prod, cat))
        pregunta = "¿Me pasás tu código postal?" if "envio" in temas else paso(d, cat)
    elif temas and not duda and eligiendo:
        pregunta = NUMERO
    elif temas and not duda:
        if "cantidad" in temas and regalo:
            partes.append(f"🎁 Y desde {pesos(regalo['niveles'][0][0])} en productos va un llavero de Carpi de regalo, hasta el {regalo['hasta']}.")
        pregunta = "¿Qué producto te gustó? Dejame también tu código postal." if "envio" in temas else CUAL if "uso" in temas else QUE_BUSCAS
    elif pide_precio or eligiendo or (d.get("color") and d.get("color") != antes.get("color")):
        pregunta = NUMERO if eligiendo else CUAL
    elif d.get("cp") and d.get("cp") != antes.get("cp"):
        partes.append("Anotado el código postal.")
        pregunta = "¿Qué producto te gustó?"
    elif not duda:
        partes.append(BIENVENIDA if not any(BIENVENIDA in x for x in dichos) else TEXTOS["catalogo"])
        pregunta = QUE_BUSCAS

    if any(x.startswith("🎨") for x in partes) and not eligiendo and len(hallados) < 2 and not clave:
        pregunta = "¿Para qué producto sería?" if not prod else pregunta if d.get("color") or len(cat[prod]["colores"]) < 2 else "¿Cuál te gusta?"

    if duda:
        partes.append(DUDA if not any(DUDA in x for x in dichos) else "Eso también se lo pasé al equipo para que te lo confirme.")
        return fin("duda", [p for p in partes if not p.startswith("🎁")], "duda", pregunta if len(hallados) > 1 else "")
    return fin("charla", partes, pregunta=pregunta)


def armar(partes, pregunta, dichos):
    """Un mensaje que entra en Instagram. La pregunta no se repite si es la última que ya hizo."""
    partes = [p for p in partes if p]
    if pregunta and not (partes and dichos and pregunta in dichos[-1]):
        partes.append(pregunta)
    cabeza, pie = ([], [FIRMA]) if any(SALUDO in x for x in dichos) else ([SALUDO], [])
    unir = lambda x: "\n\n".join(cabeza + x + pie)
    while len(unir(partes).encode()) > TOPE_BYTES and any(p.startswith("🎁") for p in partes):
        partes = [p for p in partes if not p.startswith("🎁")]
    if len(unir(partes).encode()) > TOPE_BYTES:   # las listas van sin la descripción de cada uno
        partes = [re.sub(r"(?m)^(\d\) .+?: \$[\d.]+?\.) .+$", r"\1", p) for p in partes]
    while len(unir(partes).encode()) > TOPE_BYTES and len(partes) > 2:
        partes.pop(1)
    return unir(partes)


def aviso(dec, usuario, charla, cat, regalo=None):
    """Lo que le llega al dueño por Telegram: qué pasó, qué quiere la persona, qué falta y la charla."""
    from html import escape as e
    d, quien = dec.datos, f"@{e(usuario or 'alguien')}"
    dijo = "\n".join(f"{'🤖' if n else '👤'} {e((x.strip() or '(foto, audio o publicación)')[:200])}" for n, x in charla[-8:])
    if dec.tipo == "charla":
        nuevo = [x for n, x in charla[max((i for i, (n, _) in enumerate(charla) if n), default=-1) + 1:]]
        que = f"Sigo con {quien}</b>" if any(SALUDO in x for n, x in charla if n) else f"Estoy atendiendo a {quien}</b> (escribió por primera vez)"
        return (f"🤖 <b>{que}\n👤 {e(' / '.join(x.strip() for x in nuevo)[:400])}\n\n"
                f"Le dije:\n{e(dec.texto)}\n\n<i>Si le escribís vos, yo no contesto más en esa charla.</i>")
    p = cat.get(d.get("producto") or "")
    datos = [f"Producto: <b>{e(p['nombre'])}</b>, {pesos(p['precio'])}" if p else "", f"Color: {e(d['color'])}" if d.get("color") else "",
             f"Cantidad: {d['cantidad']}" if d.get("cantidad") else "",
             linea_regalo(d["producto"], cat, regalo).replace("te llevás", "le toca") if p and dec.motivo == "cerrar"
             and p["precio"] >= (regalo or {"niveles": [[10 ** 9, 0]]})["niveles"][0][0] else "", f"Código postal: {d['cp']}" if d.get("cp") else ""]
    falta = {"cerrar": "👉 Cotizá el envío, pasale el total y el alias. Yo no le escribo más.",
             "duda": "👉 No lo sé con seguridad, así que no se lo contesté. Confirmáselo vos por Instagram.",
             "reclamo": "👉 Contestale vos. Yo no le escribo más.", "especial": "👉 Cotizáselo vos. Yo no le escribo más.",
             "persona": "👉 Escribile vos. Yo no le escribo más.",
             "largo": "👉 Seguila vos. Yo no le escribo más."}[dec.motivo]
    copiar = ""
    if dec.motivo == "cerrar" and p:
        n = d.get("cantidad") or 1
        que = p["nombre"] + (f", color {d['color']}" if d.get("color") else "")
        monto = f"{que}: {pesos(p['precio'])}" if n == 1 else f"{n} x {que}: $____"
        copiar = (f"\n\nPara copiar y completar:\n<code>¡Hola! Te confirmo el pedido.\n{e(monto)}\nEnvío{' a ' + d['cp'] if d.get('cp') else ''}: $____\n"
                  "Total: $____\n¿Te paso los datos para transferir?</code>")
        if n > 1:
            copiar += "\n(Desde 2 iguales hay descuento en los de más de $10.000: el precio de la web ya lo calcula.)"
    datos = "\n".join(x for x in datos if x)
    armado = lambda charla: (f"<b>{MOTIVOS[dec.motivo]}</b>: {quien}\n{datos}{chr(10) if datos else ''}\n{falta}\n\n<b>La charla:</b>\n{charla}\n🤖 "
                             f"{e(dec.texto)}{copiar}")
    return armado(dijo) if len(armado(dijo)) < 3900 else armado("(es larga: mirala en Instagram)")
