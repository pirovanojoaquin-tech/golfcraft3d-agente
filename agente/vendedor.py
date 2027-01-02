"""Qué le contesta el agente a una persona que escribe por primera vez en Instagram (pedido del dueño, 31/12/2026).

Reglas del dueño: todo lo que dice es verdad, no inventa, no cierra ventas y le pasa la charla cuando está a punto de comprar.
- No usa ninguna IA: arma la respuesta con textos fijos y datos de la web (precios.json) y de las fichas (info.yaml). Lo que no
  está ahí no lo dice: le avisa a la persona que lo confirma el equipo y le pregunta al dueño por Telegram.
- Vende preguntando: entiende para qué lo quiere, recomienda hasta tres productos, muestra el beneficio, ofrece el regalo vigente
  y hace una sola pregunta por mensaje. Sin urgencia falsa, sin "el más vendido", sin descuentos inventados.
- Pasa la venta (tipo "pase") cuando la persona quiere comprar, pregunta cómo pagar un producto elegido o deja el código postal.
  Después sigue contestando preguntas y anotando lo que falte, sin vender más, hasta que escriba el dueño (31/12: se quedaba mudo).
  Solo con un reclamo o un pedido ya hecho no escribe más. Personalizados, mayoristas y "quiero una persona": avisa y sigue la charla.
- Las preguntas de siempre (envío, pago, quiénes son, garantía...) se contestan con config.yaml > respuesta_dm > saber.

decidir(charla, cat, conf, regalo) no se conecta a nada: `charla` es [(es_nuestro, texto)], lo más viejo primero.
"""
import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import requests
import yaml

from . import asesor
from .asesor import CIERRA, COMUNES, FRENA, NO, NO_SABE, PARA, SI, SUMO
from .calendario import RAIZ

WEB = "https://golfcraft3d.com"
SALUDO = "¡Hola! Soy Carpi, el asistente automático de GolfCraft3D 🤖"   # por esta frase, o por la firma, se reconoce al agente
FIRMA = "— Carpi 🤖"
PASE = "Te sigue una persona del equipo por acá"                           # si está en la charla, el agente ya no escribe
TOPE_CHARLA = 9                                                          # respuestas: ahí le avisa al dueño que la charla es larga, y sigue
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
hablar persona alguien mano nada otra otro otros otras tan capo genio maestro jefe crack vieron visto
viene vienen aceptan reciben puede puedo pueden pasan decis conviene hacia tan bastante medio algo haces haceme hacerme hacerlo hago mandar mandarme mandarlo pasarme usan usas usa andan dejan mira llegar llegue llegaria llegarme saldria costaria salir
che tampoco hacerse ponen poner pones ponerle esos ahi asi entonces bueno pueda pudiera presupuesto plata casa living depto""".split())
INFO = re.compile(r"\b(info|informacion|fotos?|imagen(es)?)\b")
LUGARES = set("""buenos aires cordoba mendoza santa rosario salta jujuy tucuman neuquen rio negro chubut san juan luis chaco corrientes misiones
formosa entre rios pampa catamarca rioja santiago estero tierra fuego ushuaia bariloche plata mar caba capital federal gba bahia blanca
argentina pais interior provincia zona norte sur oeste parana posadas resistencia pilar tigre nordelta moron quilmes escobar tandil""".split())
DE_FECHA = re.compile(r"navid|papa-noel")   # de temporada: no los sugiere solo, sí si los nombran
AMABLES = set("""gracias muchas mil queda quedan quedaria ok oka okey okay mm mmm mmmm dale genial buenisimo buenisima barbaro perfecto joya listo lindo linda lindos lindas
hermoso hermosa hermosos hermosas espectacular increible crack cracks felicitaciones felicidades excelente excelentes jaja jajaja jajajaja feliz
navidad anio ano nuevo fiestas igualmente abrazo saludos bien copado copada tremendo tremenda bello bella wow uau amo encanta encantan encanto
quedo quedaron trabajo trabajos claro bueno barbara super sii siii seguro""".split())
AMABLES_RAIZ = {p[:-1] for p in AMABLES if p.endswith("s")}   # palabras() las devuelve en singular: "gracias" llega como "gracia"
AFIRMA = re.compile(r"\b(si|sii+|dale|ok|oka|okey|ese|esa|esos|este|claro|me gusta|me gusto|me encanta|me encanto|me interesa|perfecto|"
                    r"genial|joya|barbaro|buenisimo)\b")

POSTVENTA = re.compile(r"\b(rot[oa]s?|rompi\w*|fallad[oa]s?|(tiene|tenia|con|trae|trajo) (una |alguna )?falla|defect\w*|reclam\w*|devolver\w*|devuelv\w*|estafa\w*|denunci\w*|reembols\w*|"
                       r"arrepent\w*|seguimiento|tracking|comprobante|transferi|transferido|pague|pagado|abone|mi (pedido|compra|paquete)|"
                       r"(ya|les|te|les) compre|compre (un|una|el|la|en|hace)|no me lleg\w*|no lleg\w*|me llego(?! (tu|su|la|el) (publicidad|mensaje|anuncio))|cancel\w*|mentira|enojad\w*|mal estado|"
                       r"equivocad\w*|me falt(o|aron)|falt(a|an|o|aron) (una |un |la |las |el |los |dos |tres )?(pieza|parte|unidad|tornillo|producto)\w*)\b")
ESPECIAL = re.compile(r"\b(mayorista\w*|por mayor|revend\w*|reventa|canje\w*|colabor\w*|sponsor\w*|influencer|embajador\w*|logo|logos|"
                      r"personaliz\w*|a medida|empresa|empresas|corporativ\w*|empresarial\w*|pedido (muy )?grande|muchas unidades|(gran|mucha) cantidad|trabajan con|proveedor\w*)\b")
NO_QUIERE = re.compile(r"\b(no (lo |la |los |las )?(quiero|necesito)(?! (gastar|algo|nada|que|uno|una|un|pagar))|no me interesa|no gracias|no por ahora|por ahora no)\b")
PIENSA = re.compile(r"\b(lo pienso|lo voy a pensar|voy a pensar\w*|despues (te|les) (aviso|digo|escribo)|mas adelante|lo veo|lo consulto|"
                    r"te aviso|les aviso|cualquier cosa (te|les) (aviso|escribo))\b")
NINGUNO = re.compile(r"\b(ningun[oa]|otra cosa|algo distinto|(tenes|tienen|hay) (algun )?otr[oa]s?( modelos?)?|mas opciones|mas modelos)\b")
DOS_COLORES = re.compile(r"\b(dos|2|tres|3|varios|distintos) colores\b")
AYUDA = re.compile(r"\b(ayud\w+ a elegir|no se que (elegir|comprar|regalar|llevar)|que (me )?recomend\w+|recomend(ame|as|arias|acion))\b")
CONTENIDO = re.compile(r"\b(que (incluye|trae|viene)|cuant[oa]s (trae\w*|viene\w*|son|incluye))\b")
AJUSTADO = re.compile(r"\b(presupuesto (es |algo |medio |un poco |bastante )*(ajustad|chic|baj|cort|limitad|acotad|reducid)[oa]|poca plata|poco presupuesto|(no|sin) (quiero |puedo |quisiera )?gastar (mucho|tanto|de mas)|"
                      r"ando (corto|justo)|(lo|el|la|algo|cual es el|cual es la) (mas )?(barat|economic)[oa]s?)\b")
CARO = re.compile(r"\b(caro|cara|caros|caras|carisim\w*|mucha plata|se me va de (presupuesto|precio)|mas (barato|economico|baratos|economicos))\b")
_N = r"(?:\d{1,2}|un|uno|una|dos|tres|cuatro|cinco|seis|diez)"
COMPRA = re.compile(rf"\b((lo|la|los|las) (quiero|compro|llevo|reservo|encargo)|me (lo|la|los|las) (llevo|quedo)|"
                    rf"(quiero|quisiera|queria|me gustaria) (comprar\w*|pedir\w*|encargar\w*|llevar\w*|{_N}|ese|esa|esos|este|esta|el|la|los|las)"
                    r"(?! (precio|precios|link|catalogo|info|lista|costo|valor|pagina))|"
                    r"como (lo |la |los |las |hago para |puedo )?(compro|comprar\w*|pido|pedir\w*|encargo|encargar\w*|hacemos|(hago |seria |se hace )?(hacer )?(el |un |la )?(pedido|compra))|"
                    r"(pasame|mandame|pasas|pasarias) (el |tu |los )?(alias|cbu|datos)|alias|cbu|cvu|te transfiero|reserva\w*)\b")
FECHA = re.compile(r"\b(urgente|para (hoy|manana|fin de mes|principios de \w+|mediados de \w+|el (lunes|martes|miercoles|jueves|viernes|sabado|domingo|\d+))|llega(ria)? (para|antes)|"
                   r"antes (de|del)|reyes)\b")
PRECIO = re.compile(r"\b((pas|mand|hac|hag|arm|quier|necesit|ped)\w* (me )?(un |el )?presupuesto|precio|precios|cuanto|cuanta|sale|salen|cuesta|cuestan|vale|valen|valor|costo)\b|\$")
PREGUNTA = re.compile(r"\?|\b(sirve\w*|puede\w*|puedo|podria\w*|entra\w*|aguanta\w*|resiste\w*|trae\w*|incluye\w*|viene\w*|se puede|garantia)\b")
PERSONA = re.compile(r"\b(habl\w+|charlar|comunicar\w*|atiend\w+) (con )?(una persona|alguien|un humano|el dueno|vos|ustedes)\b")
OTRA_CUENTA = re.compile(r"\bcuant[oa]s? (mide\w*|pesa\w*|tarda\w*|demora\w*|dias|tiempo|viene\w*|trae\w*|son|hay)\b|\ben cuanto (llega|tiempo)|\bcuanto (sale|cuesta|es|esta) (el )?envio\b")
TEMAS = (   # orden de las respuestas; al dueño solo le llega lo que no cae en ninguno
    ("palos", re.compile(r"\b(venden|tienen|hacen|busco|tenes) (palos|hierros|putters?|drivers?)\b")),
    ("envio", re.compile(r"\b(envio|envios|envian|enviar|mandan|mandas|correo|interior|provincia|domicilio|codigo postal|andreani|oca)\b")),
    ("retiro", re.compile(r"\b(retir\w*|local|showroom|direccion|donde (estan|son|quedan)|de donde|ubicad\w*|ubicacion|pasar a buscar|"
                          r"paso a buscar|en persona)\b")),
    ("pago", re.compile(r"\b(pago|pagar|pagos|paga|pagan|tarjeta|tarjetas|cuotas|transferencia|efectivo|mercado ?pago|mercado ?libre|medios de pago)\b")),
    ("demora", re.compile(r"\b(demora\w*|tarda\w*|cuando (llega|estaria|lo tengo)|plazo|cuantos dias|en cuanto (llega|tiempo)|stock|disponib\w*|entrega\w*)\b")),
    ("cantidad", re.compile(r"\b(descuento\w*|rebaja\w*|promo|promos|promocion\w*|oferta\w*|por cantidad|llevando|si (le |te |les )?(compro|llevo|pido|encargo))\b")),
    ("material", re.compile(r"\b(material\w*|que esta hecho|que estan hechos|resistente\w*|plastico|pla|impres[oa]s?|3d|calor)\b")),
    ("cambios", re.compile(r"\b(cambio|cambios|garantia|devolucion\w*)\b")),
    ("medidas", re.compile(r"\b(medida|medidas|mide|miden|tamano|grande|alto|ancho|largo)\b")),
    ("uso", re.compile(r"\b(como se usa|como funciona|para que (es|sirve)|que es)\b")),
    ("robot", re.compile(r"\b(robot|bot|sos una persona|sos real|inteligencia artificial|automatico)\b")),
    ("colores", re.compile(r"\b(color|colores)\b")),
    ("catalogo", re.compile(r"\b(catalogo|que (tienen|venden|hacen|productos|mas)|pagina|web|link|lista de precios|info|informacion|fotos?|imagen(es)?)\b")),
)
TEXTOS = {
    "palos": "Palos no hacemos: lo nuestro son accesorios de golf impresos en 3D.",
    "envio": "📦 Sí, enviamos por correo a todo el país. El costo depende de tu código postal y del tamaño: te pasamos el valor exacto antes de que pagues.",
    "retiro": "📍 No tenemos local ni retiro en persona: todos los pedidos salen por correo.",
    "pago": "💳 Por acá se paga por transferencia a Mercado Pago, con el total y el envío ya confirmados. Si preferís tarjeta, los productos "
            "que en la página tienen el botón “Comprar en Mercado Libre” se pagan con los medios de Mercado Libre.",
    "demora": "⏱️ Lo imprimimos a pedido: normalmente tarda de 1 a 5 días hábiles, más lo que demore el correo. Te avisamos el plazo del tuyo antes de que pagues.",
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
OTRA_DUDA = "Eso también se lo pasé al equipo para que te lo confirme."
NUEVO = re.compile(r"\b(novedad(es)?|(que hay|que tienen|que tenes|algo|algun\w*|lo) (de )?(mas )?nuev[oa]s?|que hay de nuevo|lo ultimo|nuev[oa]s? productos?|"
                   r"productos? nuev[oa]s?|ultimos? (productos?|lanzamientos?)|lanzamientos?|que sacaron)\b")
POSTEO = re.compile(r"\b(reels?|posteo|posteos|publicacion|publicaron|historia|historias|video|videos|subieron|post)\b")
# colores que piden y no tenemos en PLA: se dice, con el más parecido (los que hay salen de config.yaml > colores)
SIN_COLOR = re.compile(r"\b(rosad[oa]|rosa|fucsia|naranja|anaranjad[oa]|violeta|lila|morad[oa]|celeste|turquesa|bordo|beige|marron|dorad[oa]|platead[oa]|transparente)\b")
PARECIDO = {"celeste": "cian", "turquesa": "cian", "marron": "marroncito", "beige": "piel", "platead": "gris", "dorad": "amarillo", "bordo": "rojo"}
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
    partes: list = field(default_factory=list)  # lo que contesta, sin la pregunta del final
    pregunta: str = ""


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
    kilo = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))["produccion"]["costo_kg_filamento"]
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
        costo = round(float(i.get("gramos") or p["precio"] / 135) * kilo / 1000) + int(i.get("costo_extra_unidad") or 0)
        out[slug] = {"nombre": nombre, "precio": int(p["precio"]), "costo": costo, "palabras": set(palabras(nombre)),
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
        if d.get("palabras") and re.search(rf"\b({d['palabras']})", t):
            return k, d
    return None, None


def productos_de(texto, cat, conf):
    """Lo que nombra un mensaje. "algo para el putt" es una necesidad; "el hoyo de putt", un producto."""
    t = simple(texto)
    resto = t
    for d in (x for x in (conf.get("recomendar") or {}).values() if x.get("palabras")):
        resto = re.sub(rf"\b({d['palabras']})[a-z]*", " ", resto)
    if resto == t:
        return buscar(texto, cat)
    pide = set(palabras(resto))   # "un hoyo para practicar": tiene que ser un hoyo, no cualquier cosa para practicar
    return [s for s in buscar(texto, cat) if pide & (cat[s]["palabras"] | cat[s]["otras"])] or sorted(
        buscar(resto, cat), key=lambda s: s not in ((conf["recomendar"]["putt_casa"] if re.search(r"\b(casa|living|alfombra|depto|departamento|oficina)\b", t) else necesidad(t, conf)[1]) or {}).get("productos", []))   # primero, los que aconseja para eso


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
    vieja, d, lista, pregunto, oferta, dichos, precios, precio_especial, llavero = [], {}, [], "", None, [], {}, None, None
    for nuestro, texto in charla:
        if nuestro:
            links = re.findall(rf"{re.escape(WEB)}/p/([a-z0-9-]+)/", texto)
            oferta = (links[-1] if links else oferta) if SUMO in texto else None   # sin link: repite la oferta de recién
            m = re.search(r"sumarle esto: .*?, \$([\d.]+\d)", texto)
            precios.update({oferta: int(m[1].replace(".", ""))} if oferta and m else {})
            m = re.search(r" a \$([\d.]+\d) en lugar", texto) if asesor.PRECIO_ESPECIAL in texto else None
            if m and links:
                precio_especial = (links[0], int(m[1].replace(".", "")), re.search(r"hasta el (\d+/\d+)", texto)[1])
            m = re.search(r"antes de que termine el (\d+/\d+)", texto) if asesor.LLAVERO in texto else None
            llavero = (d.get("producto"), m[1]) if m else llavero
            if len(links) == 1 and not oferta:
                d.setdefault("producto", links[0])   # le mostró uno solo: hablan de ese
            if asesor.abierta(texto, conf):          # volvió a preguntarle qué busca: ya no hablan del producto de antes
                for x in ("producto", "suma", "suma_precio", "color"):
                    d.pop(x, None)
            dichos.append(texto)
            lista = lista if NUMERO in texto else re.findall(rf"{re.escape(WEB)}/p/([a-z0-9-]+)/", texto) if "\n2) " in texto else []
            vieja = lista or vieja
            pregunto = texto
            continue
        t = simple(texto)
        contesta = asesor.responde(t, conf, dichos)[0]   # contesta una pregunta: "el agarre" no es la guía de agarre
        hallados = [] if contesta or (oferta and SI.search(t)) else productos_de(texto, cat, conf)
        if asesor.tope(t):
            d["gasta"] = asesor.tope(t)
        if AJUSTADO.search(t):
            d["ajustado"] = True
        if PARA in pregunto or re.search(r"\bregal(o|ar|arle|arselo)\b", t):
            quien = "regalo" if re.search(r"\b(regal\w*|otr[oa]|alguien|(un|una|el|la|su|mi) (amig|papa|viej|marid|novi|espos|hij|herman|suegr|jef|mama|mujer|cunad|tio|tia|abuel|sobrin|compan|padre|madre|senora|alguien)[a-z]*)\b", t) else "mio" if re.search(r"\b(mi|mio|mia|yo|personal|propio)\b", t) else None
            d.update({"para": quien} if quien else {})
        if oferta and SI.search(t) and not NO.search(t):
            d["suma"], d["suma_precio"] = oferta, precios.get(oferta) or cat.get(oferta, {}).get("precio")
        antes = d.get("producto")
        if len(lista) > 1 and "gastar menos" not in pregunto and d.get("producto") not in hallados:
            d.pop("producto", None)   # le mostró otros: hasta que elija, no se sabe cuál quiere
        uno = elegido(t, lista) if len(lista) > 1 else elegido(t, vieja) if len(vieja) > 1 and re.fullmatch(
            r"(quiero |me gusta |me gusto |prefiero |dale |bueno )*(el|la) ([123]|primer[oa]?|segund[oa]|tercer[oa]?)( .{0,20})?[.! ]*", t) else None   # "el 1", dos mensajes después
        if not uno and len(lista) > 1:
            suyos = [x for x in buscar(texto, {x: cat[x] for x in lista if x in cat}) if x in hallados]   # "la rampa", de las tres que le mostró
            uno = suyos[0] if len(suyos) == 1 else lista[0] if not hallados and CIERRA in pregunto and (
                NO_SABE.search(t) or SI.search(t) and not NO.search(t) and "?" not in t) else None
        if uno in cat:
            d["producto"] = uno
        elif len(hallados) == 1:
            d["producto"] = hallados[0]
        if antes and d.get("producto") != antes:
            for x in ("suma", "suma_precio", "color"):
                d.pop(x, None)
        if COLOR in pregunto and NO_SABE.search(t) and not PRECIO.search(t) and d.get("producto"):
            d["color"] = A_DEFINIR
        for c in colores:
            if re.search(color_re(c), t):
                d["color"] = c
        m = re.search(r"(?<![\d$.,])\b[a-z]?([1-9]\d{3})(?:[a-z]{3})?\b(?![.,]?\d)", t)
        if m and not re.fullmatch(r"20[23]\d", m[1]) and not re.search(r"\$|\bpesos\b", t):
            d["cp"] = m[1]
        m = re.search(rf"\b(?:x ?|quiero |serian |llevo |por )({_N})\b|\b({_N}) (?:unidades|iguales|de es[oa]s)\b", t)
        n = (m[1] or m[2]) if m else None
        if not n and ("cuántos" in pregunto or oferta) and not uno:
            m = re.search(rf"\b({_N})\b(?!\d)", t)
            n = m[1] if m else None
        for m in re.finditer(r"(?<![\d$.,])\b(\d{2,3}) ([a-z]+s)\b", t):   # "50 llaveros", no "15 pro max"
            if m[2] in ("unidades", "personas", "regalos", "jugadores", "socios") or any(raiz(m[2]) in v["palabras"] for v in cat.values()):
                n = m[1]
        m = re.search(r"\b(?:necesito|quiero|quisiera|serian|son|busco|para) (\d{2,3})\b(?! ?(?:mil|lucas|k|pesos|cm|mm|anos)\b|[.,]?\d)", t)
        n = n or (m[1] if m else None)   # "necesito 50 para un torneo"
        if n:
            d["cantidad"] = NUMEROS.get(n) or int(n)
    if precio_especial and precio_especial[0] == d.get("producto") and asesor.sigue(precio_especial[2], hoy()):
        d["especial"], d["especial_hasta"] = precio_especial[1:]
    if llavero and llavero[0] == d.get("producto") and asesor.sigue(llavero[1], hoy()):
        d["llavero"] = llavero[1]
    return d


def vale(d, cat):
    """Lo que paga por el producto que eligió, con el precio especial si se lo dio."""
    return d.get("especial") or cat[d["producto"]]["precio"]


def linea(slug, cat, d=None):
    p = cat[slug]
    otro = (d or {}).get("especial") if (d or {}).get("producto") == slug else None
    return f"{p['nombre']}: {pesos(otro or p['precio'])}{' con el precio especial de este chat' if otro else ''}, más el envío.\nFotos y colores: {WEB}/p/{slug}/"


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


REBAJA = "¿Lo cerramos a ese precio o te muestro algo más barato?"
A_DEFINIR = "a definir"
PARA_QUIEN = f"Una pregunta, así te ayudo mejor: {PARA}"
COLOR = "¿En qué color te lo imaginás? En la página podés ver cómo queda en cada uno."


def hoy():
    return datetime.now(timezone(timedelta(hours=-3))).date()


def linea_oferta(d, cat, conf, regalo, dichos):
    """El segundo producto que le ofrece antes de cerrar, con el beneficio de verdad que tiene llevarlo (regalo o promo vigentes)."""
    uno = d["producto"]
    con, nota = asesor.acompana(uno, d, cat, conf, dichos)
    if not con or (d.get("gasta") and cat[uno]["precio"] + cat[con]["precio"] > d["gasta"]):
        return ""
    precio, ahorro = asesor.promo(cat, conf, hoy(), uno, con, dichos)
    total = vale(d, cat) + precio
    llega = regalo and con != regalo["slug"] != uno and cat[uno]["precio"] < regalo["niveles"][0][0] <= total
    return "\n".join(x for x in (
        f"Antes de cerrar, te recomiendo sumarle esto: {cat[con]['nombre']}, {pesos(precio)}" + (f" en lugar de {pesos(precio + ahorro)}, {asesor.CHAT}." if ahorro else "."),
        nota or asesor.porque(con, cat, conf), f"{WEB}/p/{con}/",
        f"Los dos: {pesos(total)}, más el envío." + (f" Y así te llevás un llavero de Carpi de regalo 🎁 (hasta el {regalo['hasta']})." if llega else ""),
        f"{SUMO}{cat[uno]['nombre']}?") if x)


def paso(d, cat, conf, regalo=None, dichos=()):
    """La próxima pregunta: una sola, la que acerca a la persona a su pedido."""
    p = cat[d["producto"]]
    if not d.get("para") and not d.get("color") and not any(PARA in x or PARA_QUIEN in x for x in dichos) and not any(asesor.abierta(x, conf) for x in dichos):
        return PARA_QUIEN
    if not d.get("color") and len(p["colores"]) > 1:
        return COLOR
    if d.get("suma"):
        return "¿Me pasás tu código postal? Así te confirman el total con el envío."
    oferta = linea_oferta(d, cat, conf, regalo, dichos)
    if oferta:
        return oferta
    if d.get("cantidad"):
        return "¿Me pasás tu código postal? Así te confirman el total con el envío."
    return f"{CIERRE} Así te confirman el total con el envío."


def lista_productos(slugs, cat, con_detalle=True):
    return "\n".join(f"{i}) {cat[s]['nombre']}: {pesos(cat[s]['precio'])}." + (f" {cat[s]['que_es']}" if con_detalle and cat[s]["que_es"] else "")
                     + f"\n{WEB}/p/{s}/" for i, s in enumerate(slugs, 1))


def color_que_no_hay(t, prod, cat, colores, ultimo_dicho):
    """El color que pide y no se hace, o "". Si la ficha del producto lo nombra (el trofeo "en dorado"), lo ve el dueño."""
    m = SIN_COLOR.search(t)
    if not m or not (re.search(rf"\b(color|colores|en|hay|tenes|tienen|viene|hacen|version) (el |la |un |color )*{m[1]}\b", t) or re.search(r"color|🎨", ultimo_dicho)
                     or "?" in t and len(t.split()) <= 4) or any(re.fullmatch(color_re(c), m[1]) for c in colores):
        return ""
    ficha = simple(" ".join(str(cat[prod][k]) for k in ("uso", "que_es", "eleccion"))) if prod else ""
    return "" if re.search(rf"\b{m[1][:-1]}\w\b", ficha) else {"marron": "marrón", "bordo": "bordó"}.get(m[1], m[1])


def lo_ultimo(cat, conf, n=3):
    return [s for s in conf.get("ultimos") or [] if s in cat and not DE_FECHA.search(s)][:n]


def noticia(t, conf):
    """La novedad cargada por la que pregunta (config.yaml > respuesta_dm > novedades), si sigue vigente."""
    return next((n for n in conf.get("novedades") or [] if re.search(rf"\b({n['palabras']})\b", t) and str(n.get("vence") or "9999") >= hoy().isoformat()), None)


def limpiar(texto, cat, conf, prod=None, dicho=""):
    """(lo que queda por entender, [lo que ya se sabe contestar]) de un mensaje: una frase que cae en config.yaml > respuesta_dm > saber se
    contesta con su texto y sale del mensaje, salvo que también nombre un producto, pida un precio o quiera comprar."""
    resto, sabe = [], []
    for frase in re.split(r"(?<=[.?!\n])\s+|\n+|(?<=[a-zA-Z)])[.?!]+(?=\S)", texto or ""):
        t = simple(frase).strip(" .,;:!?¿¡")
        hay = [s for s in conf.get("saber") or [] if re.search(rf"\b({s['palabras']})", t) and not (s.get("sin_producto") and prod or s.get("con_producto") and not prod)
                and not (s.get("salvo") and re.search(rf"\b({s['salvo']})", t))]
        if not hay or POSTVENTA.search(t) and not any(s.get("pregunta_de_postventa") for s in hay):
            resto.append(frase)
            continue
        queda = t
        for s in hay:
            queda = re.sub(rf"\b({s['palabras']})[a-z]*", " ", queda)
        nombra = productos_de(queda, cat, conf)
        if any(s.get("nombre") for s in hay) and nombra and all(cat[x]["palabras"] & {"nombre", "inicial"} for x in nombra):
            resto.append(frase)   # "la etiqueta con mi nombre": ese producto ya viene así
            continue
        sabe += [{**s, "duda": bool(s.get("propia") and re.search(r"[a-z]", queda) and [p for p in palabras(queda) if p not in AMABLES and p not in COMUNES and p not in ("facil", "sirve", "sirven", "rapido", "tiempo", "mucho", "mal")])}
                 for s in hay if not any(s["palabras"] == y["palabras"] or s.get("temas") and s.get("temas") == y.get("temas") for y in sabe)]
        if len(nombra) == 1 or nombra and not any(s.get("propia") for s in hay) or not any(s.get("propia") for s in hay) and (COMPRA.search(queda) or PRECIO.search(queda) and not re.search(r"envio", t) or AJUSTADO.search(queda) or asesor.tope(queda)
                                                               or necesidad(queda, conf)[0] or any(r.search(queda) for _, r in TEMAS) or re.search(r"\d", queda)
                                                               or any(re.search(rf"\b({r})", queda) for r in ((conf["recomendar"].get(asesor.abierta(dicho, conf)) or {}).get("opciones") or {}).values())):
            resto.append(queda)
    return " ".join(x for x in resto if re.search(r"\S", x)), sabe


def mientras(d, cat, conf, regalo, dichos):
    """Cómo sigue la charla mientras el dueño confirma algo (31/12/2026, pedido del dueño: no frenar): (texto, pregunta)."""
    ultimo, prod = dichos[-1] if dichos else "", d.get("producto")
    if prod in cat:
        return "", f"{SUMO}{cat[prod]['nombre']}?" if SUMO in ultimo and not d.get("suma") else paso(d, cat, conf, regalo, dichos)
    if "\n2) " in ultimo or NUMERO in ultimo:
        return "", NUMERO
    if not any(PARA in x for x in dichos) and not d.get("para"):
        return "", conf["recomendar"]["inicio"]["pregunta"]
    if not any(QUE_BUSCAS in x or asesor.abierta(x, conf) not in (None, "inicio") for x in dichos):
        return "", QUE_BUSCAS
    nuevos = [s for s in lo_ultimo(cat, conf) if not any(f"/p/{s}/" in x for x in dichos)]
    if len(nuevos) > 1:
        return "Mientras tanto, mirá lo último que publicamos:\n" + lista_productos(nuevos, cat, False), "¿Te gusta alguno? Decime el número y te cuento más."
    return "", CUAL


def sobra(t, cat, conf, slugs, colores=(), conocidas=()):
    """Palabras del mensaje que el agente no entiende: si vienen en una pregunta, la contesta el dueño."""
    for _, r in TEMAS:
        t = r.sub(" ", t)
    for r in (COMPRA, AJUSTADO, CARO, PIENSA, PRECIO, *(re.compile(color_re(c)) for c in colores)):
        t = r.sub(" ", t)
    for d in (x for x in (conf.get("recomendar") or {}).values() if x.get("palabras")):
        t = re.sub(rf"\b({d['palabras']})[a-z]*", " ", t)
    conoce = (set().union(*(cat[s]["palabras"] | cat[s]["otras"] for s in slugs)) if slugs else set()) | {raiz(x) for x in conocidas} | set(conocidas)
    numeros = set(NUMEROS) | {"primero", "segundo", "tercero", "ultimo", "primera", "segunda", "tercera", "ultima", "codigo", "postal"}
    return [p for p in palabras(t) if p not in conoce and p not in numeros and p not in AMABLES and p not in AMABLES_RAIZ]


def nuevo_cp_de(d, antes):
    return bool(d.get("cp") and d.get("cp") != antes.get("cp"))


CERRADO = "Ya le pasé al equipo que querés"          # el pase de una venta: después contesta y anota, pero no vende más
RECLAMO = "Gracias por avisarnos."
TIENE = "El equipo ya tiene tu pedido y te confirma el total por acá."


# ---------- descanso del dueño (config.yaml > vacaciones). La charla se decide igual que siempre y acá se cambian las frases que hablan
# de tiempos. Las de config.yaml > respuesta_dm > saber traen la suya en `descanso`.
URGE = re.compile(r"\b(urgente|me urge|ya mismo|hoy mismo|cuanto antes|lo antes posible|este (finde|fin de semana)|esta semana|reyes|llega(ria)? (para|antes)|"
                  r"(para|antes del?) (hoy|manana|el finde|el fin de semana|fin de|(el |este )?(lunes|martes|miercoles|jueves|viernes|sabado|domingo)|(el )?\d+))\b")


def frases_descanso(conf, motivo=""):
    """[(cómo se dice siempre, cómo se dice durante el descanso)]. Cada versión nueva lleva la fecha de vuelta."""
    v = conf["vacaciones"]
    d, h = v["vuelve_corto"], v["hasta_corto"]
    demora = (TEXTOS["demora"], f"⏱️ Los pedidos salen desde el {d}. Lo imprimimos a pedido: normalmente tarda de 1 a 5 días hábiles contados desde "
                                f"el {d}, más lo que demore el correo. Te avisamos el plazo del tuyo antes de que pagues.")
    if v["previo"]:
        return [demora, ("normalmente en 1 a 5 días hábiles,", f"normalmente en 1 a 5 días hábiles desde el {d},")]
    llenar = lambda x: x.replace("{web}", WEB).replace("{vuelve}", d).replace("{hasta}", h)
    venta = f"{PASE}: desde el {d} te escribe con el total y el envío."
    reclamo = f"{PASE} desde el {d}."
    return [
        *((llenar(s["texto"]), llenar(s["descanso"])) for s in conf.get("saber") or [] if s.get("descanso")),
        demora,
        (f"{PASE}.", reclamo if motivo == "reclamo" else venta),
        (f"{PASE}.", venta if motivo == "reclamo" else reclamo),   # la segunda solo sirve para volver atrás
        (", así te confirman el total con el envío.", ": queda reservado y no pagás nada ahora."),
        ("Así te confirman el total con el envío.", f"Así te lo reservo, y desde el {d} te confirman el total con el envío."),
        ("te contestan por acá", f"te contestan por acá desde el {d}"),
        ("para que te lo confirme.", f"para que te lo confirme desde el {d}."),
        ("pero ya se lo pasé al equipo.", f"pero ya se lo pasé al equipo, que contesta desde el {d}."),
        ("te escribe una persona por acá.", f"te escribe una persona por acá desde el {d}."),
        ("te escriben por acá.", f"te escriben por acá desde el {d}."),
        ("te confirma el total por acá.", f"te confirma el total por acá. Será desde el {d}: queda reservado y no pagás nada ahora."),
        ("por acá: ya les avisé.", f"por acá desde el {d}: ya les dejé el aviso."),
        ("te lo confirma el equipo por acá.", f"te lo confirma el equipo por acá desde el {d}."),
        ("así te cotizan bien.", f"así te cotizan bien desde el {d}."),
        ("para que lo vea con vos.", f"para que lo vea con vos desde el {d}. Perdón por la espera."),
    ]


def notas_descanso(conf):
    """(lo que dice una sola vez por charla, lo que dice si la persona lo necesita antes de que vuelvan)."""
    d, h = conf["vacaciones"]["vuelve_corto"], conf["vacaciones"]["hasta_corto"]
    return (f"🌴 Te cuento: nos tomamos unos días, así que los pedidos nuevos salen desde el {d}." if conf["vacaciones"]["previo"] else
            f"🌴 Estamos de descanso hasta el {h}: te ayudo a elegir y te reservo el pedido, y sale desde el {d}.",
            f"Te soy sincero: si lo necesitás antes del {d}, por acá no llega.")


def sin_descanso(texto, conf):
    """Un mensaje del agente como si fuera de un día común: así reconoce lo que ya dijo."""
    for previo in (False, True):   # una charla puede empezar en los días de aviso y seguir en el descanso
        c = {**conf, "vacaciones": {**conf["vacaciones"], "previo": previo}}
        for nota in notas_descanso(c):
            texto = texto.replace(nota + "\n\n", "").replace("\n\n" + nota, "")
        for antes, despues_ in reversed(frases_descanso(c)):
            texto = texto.replace(despues_, antes)
    return texto


def con_descanso(dec, charla, conf):
    texto = dec.texto
    for antes, despues_ in frases_descanso(conf, dec.motivo):
        texto = texto.replace(antes, despues_)
    intro, no_llega = notas_descanso(conf)
    ultimo = max((i for i, (n, _) in enumerate(charla) if n), default=-1)
    arriba = [] if any(intro in t for n, t in charla if n) else [intro]
    if URGE.search(simple(" . ".join(t for _, t in charla[ultimo + 1:]))):
        arriba.append(no_llega)
    partes = texto.split("\n\n")
    cabeza = [partes.pop(0)] if partes[0] == SALUDO else []
    pie = [partes.pop()] if partes and partes[-1] == FIRMA else []
    return "\n\n".join(cabeza + arriba + achicar(partes, cabeza + arriba, pie) + pie)


def decidir(charla, cat, conf, regalo=None, colores=()):
    """La respuesta. Durante el descanso, la misma de siempre con las fechas puestas."""
    if not conf.get("vacaciones"):
        return _de_siempre(charla, cat, conf, regalo, colores)
    dec = _de_siempre([(n, sin_descanso(t, conf) if n else t) for n, t in charla], cat, conf, regalo, colores)
    if dec.texto:
        dec.texto = con_descanso(dec, charla, conf)
    return dec


def _de_siempre(charla, cat, conf, regalo=None, colores=()):
    """La respuesta. Junta lo que ya se sabe contestar (saber) con lo que decide la venta, y cuida que no repita ni se quede mudo."""
    dichos, dicho, limpia, sabe = [t for n, t in charla if n], "", [], []
    if any(PASE in t and RECLAMO in t for t in dichos):
        return Decision()
    ultimo = max((i for i, (n, _) in enumerate(charla) if n), default=-1)
    antes = leer([(n, x if n else limpiar(x, cat, conf)[0]) for n, x in charla[:ultimo + 1]], cat, conf, colores)
    for i, (n, x) in enumerate(charla):
        if not n:
            queda, s = limpiar(x, cat, conf, antes.get("producto") if i > ultimo else None, dicho)
            sabe += [y for y in s if i > ultimo and y["palabras"] not in [z["palabras"] for z in sabe]]
            x = queda if s else x
        dicho = x if n else dicho
        limpia.append((n, x))
    queda = " ".join(x for _, x in limpia[ultimo + 1:])
    cerrado = any(CERRADO in t for t in dichos)
    if sabe:
        dec = _decidir(limpia, cat, conf, regalo, colores) if re.search(r"[a-z0-9]", simple(queda)) else None
        if dec and dec.tipo == "pase" and dec.motivo == "reclamo":
            return dec
        d = dec.datos if dec else leer(limpia, cat, conf, colores)
        textos = [s["texto"].replace("{web}", WEB) for s in sabe if s.get("texto")]
        temas = [k for s in sabe for k in s.get("temas") or []]
        otras = [p for p in (dec.partes if dec else []) if p and p not in textos and p not in [TEXTOS[k] for k in temas] and p not in (BIENVENIDA, DUDA, OTRA_DUDA)]
        duda = dec and dec.motivo == "duda" or any(s["duda"] or not s.get("texto") for s in sabe)
        motivo = "cerrar" if dec and dec.motivo == "cerrar" else next((s["avisa"] for s in sabe if s.get("avisa")), dec.motivo if dec and dec.tipo != "charla" else "") or ("duda" if duda else "")
        if duda:
            otras.append(OTRA_DUDA if any(DUDA in x or OTRA_DUDA in x for x in dichos) else DUDA)
        texto, pregunta = ("", dec.pregunta) if dec else mientras(d, cat, conf, regalo, dichos)
        pregunta = next((s["pregunta"] for s in sabe if s.get("pregunta")), "") if not (dec and dec.partes) and any(s.get("pregunta") for s in sabe) else pregunta
        partes = [*textos, *otras, texto]
        dec = Decision("pase" if motivo == "cerrar" else "duda" if motivo else "charla", motivo, armar(partes, pregunta, dichos), d, partes, pregunta)
    else:
        dec = _decidir(charla, cat, conf, regalo, colores)
    if cerrado:
        return despues(dec, antes, conf, dichos)
    if dec.tipo == "charla" and len(dichos) == TOPE_CHARLA:
        dec.motivo = "largo"
    limpio = lambda x: x.replace(SALUDO, "").replace(FIRMA, "").strip()
    if dec.texto and dec.tipo == "charla" and dichos and limpio(dec.texto) == limpio(dichos[-1]) and NUMERO not in dec.texto:
        texto, pregunta = mientras(dec.datos, cat, conf, regalo, dichos)
        return Decision("duda", "duda", armar(["Perdón, creo que no te entendí bien. Ya le pasé tu mensaje al equipo y te contestan por acá.", texto],
                                              "" if pregunta in dichos[-1] else pregunta, dichos), dec.datos)
    return dec


def despues(dec, antes, conf, dichos):
    """Ya le pasó la venta al dueño, que todavía no escribió: contesta lo que sabe y anota lo que falta, sin seguir vendiendo."""
    if not dec.texto or dec.motivo == "reclamo":
        return dec
    d = dec.datos
    nuevo = [x for k, x in (("color", f"color {d.get('color')}"), ("cantidad", f"cantidad {d.get('cantidad')}"), ("cp", f"código postal {d.get('cp')}"))
             if d.get(k) and d.get(k) != antes.get(k)]
    if dec.tipo == "charla" and (d.get("producto") != antes.get("producto") or CIERRA in dec.pregunta or "número" in dec.pregunta or asesor.abierta(dec.pregunta, conf)):
        return dec   # le interesó otra cosa: eso sí se lo muestra
    partes = [p for p in dec.partes if p and CERRADO not in p and PASE not in p and BIENVENIDA not in p]
    if nuevo:
        partes = [f"Anotado: {', '.join(nuevo)}. Ya se lo pasé al equipo.", *partes]
    if TIENE not in dichos[-1] or not partes:
        partes.append(TIENE if TIENE not in dichos[-1] else "Tranqui, le volví a avisar al equipo y te escriben por acá.")
    vende = bool(nuevo) or len(partes) == 1 and partes[0].startswith(("Tranqui", TIENE))   # dato nuevo, o está esperando: se lo recuerda al dueño
    return Decision("pase" if vende else "charla" if dec.motivo == "cerrar" else dec.tipo, "cerrar" if vende else "" if dec.motivo == "cerrar" else dec.motivo,
                    armar(partes, "", dichos), d, partes)


def _decidir(charla, cat, conf, regalo=None, colores=()):
    ultimo = max((i for i, (n, _) in enumerate(charla) if n), default=-1)
    sin = [t for _, t in charla[ultimo + 1:]]
    dichos = [t for n, t in charla if n]
    eligiendo = bool(dichos and ("\n2) " in dichos[-1] or NUMERO in dichos[-1]))   # lo último que mandó fue una lista
    if not sin:
        return Decision()
    d = leer(charla, cat, conf, colores)
    antes = leer(charla[:ultimo + 1], cat, conf, colores)
    t = simple(" . ".join(sin))
    prod = d.get("producto") if d.get("producto") in cat else None

    ultimo_dicho = dichos[-1] if dichos else ""
    seguir = lambda: paso(d, cat, conf, regalo, dichos)
    inicio = conf["recomendar"]["inicio"]["pregunta"]
    arranque = QUE_BUSCAS if any(PARA in x for x in dichos) or d.get("para") else inicio

    def fin(tipo, partes, motivo="", pregunta=""):
        if tipo == "duda" and not pregunta:   # le toca al dueño, pero la charla sigue
            texto, pregunta = mientras(d, cat, conf, regalo, dichos)
            partes = [*partes, texto]
        return Decision(tipo, motivo, armar(partes, pregunta, dichos), d, partes, pregunta)

    def pasar(motivo, partes, pedir=""):
        return fin("pase", [*partes, f"{PASE}.{' ' + pedir if pedir else ''}"], motivo)

    if not re.search(r"[a-z0-9]", t):
        return Decision() if t.replace(".", "").strip() else fin("duda", [ADJUNTO], "duda")   # emojis: nada; foto, audio o publicación: el dueño
    if POSTVENTA.search(t):
        return pasar("reclamo", [f"{RECLAMO} Ya le pasé tu mensaje al equipo para que lo vea con vos."])
    if PERSONA.search(t):
        return fin("duda", ["¡Claro! Ya le avisé al equipo y te escribe una persona por acá. Mientras tanto, te ayudo con lo que necesites."], "persona")
    clave, preguntar = asesor.responde(t, conf, dichos)
    nota, nombrados = noticia(t, conf), productos_de(" . ".join(sin), cat, conf)
    if not nota and not nombrados:   # "¿cuándo sale?", "¿es gratis?" justo después de contarle la novedad
        nota = next((n for n in conf.get("novedades") or [] if n["texto"] in ultimo_dicho or (n.get("cuando") or "\0") in ultimo_dicho), None)
        nota = nota if nota and re.search(r"\b(cuando|gratis|gratuita|android|iphone|descarg\w*|baj(o|ar|arla)|se llama|nombre)\b" + ("" if prod else r"|\bcuanto (sale|cuesta|vale)\b"), t) else None
    if nota and re.search(r"\bcuando\b", t) and nota.get("cuando") and any(nota["texto"] in x for x in dichos) and nota["cuando"] not in ultimo_dicho:
        texto, pregunta = mientras(d, cat, conf, regalo, dichos)
        return fin("charla", [nota["cuando"], texto], pregunta=pregunta)
    if nota and not COMPRA.search(t) and not nuevo_cp_de(d, antes):
        ya = any(nota["texto"] in x for x in dichos)
        partes, pregunta = [OTRA_DUDA if any(DUDA in x or OTRA_DUDA in x for x in dichos) else DUDA] if ya else [nota["texto"]], ""
        if len(nombrados) == 1:
            d["producto"] = nombrados[0]
            partes.append(linea(nombrados[0], cat, d))
        if ya:
            return fin("duda", partes, "duda")
        texto, pregunta = mientras(d, cat, conf, regalo, dichos)
        return fin("charla", [*partes, texto], pregunta=pregunta)
    if NUEVO.search(t) and not nombrados and not clave and len(lo_ultimo(cat, conf)) > 1:
        promo = asesor.vigentes(conf, hoy(), dichos)
        return fin("charla", ["Lo último que publicamos:\n" + lista_productos(lo_ultimo(cat, conf), cat, False),
                              f"🏷️ Comprando por este chat, el segundo producto va con {round(promo['segundo'] * 100)} % de descuento, si es distinto del primero." if promo else "",
                              *(n["corta"] for n in conf.get("novedades") or [] if n.get("corta") and noticia(n["corta"].lower(), conf))],
                   pregunta="Decime el número y te cuento más.")
    if POSTEO.search(t) and re.search(r"\b(hoy|ayer|recien|ultim[oa]|subieron|publicaron|vi)\b", t) and not nombrados and not d.get("producto") and lo_ultimo(cat, conf):
        d["producto"] = lo_ultimo(cat, conf)[0]
        return fin("charla", ["Lo último que publicamos es este:", linea(d["producto"], cat, d), cat[d["producto"]]["que_es"]], pregunta=seguir())
    if re.search(r"\bmas (barat|economic|accesible)\w* (que )?(tienen|tenes|hay|venden|hacen|tengas|tengan)\b", t) and not nombrados:   # de toda la tienda
        piso = min(v["precio"] for v in cat.values())
        entran, van = [s for s in conf["porque"] if s in cat and cat[s]["precio"] == piso and not DE_FECHA.search(s)], []
        for s in [x for x in entran if cat[x]["categoria"] not in {cat[y]["categoria"] for y in entran[:entran.index(x)]}] + entran:   # uno de cada tipo
            van += [s] if s not in van and len(van) < 3 else []
        d["ajustado"] = True
        return fin("charla", [f"Lo más accesible sale {pesos(piso)}, y hay {sum(v['precio'] == piso for v in cat.values())} para elegir. Por ejemplo:\n"
                              + lista_productos(van, cat, False)], pregunta="¿Te gusta alguno? Decime el número y te cuento más.")
    muchos = (d.get("cantidad") or 0) >= 10
    if muchos and d["cantidad"] == antes.get("cantidad") and not ESPECIAL.search(t) and not clave and not any(r.search(t) for k, r in TEMAS if k != "medidas") \
            and (d.get("producto") == antes.get("producto") or FECHA.search(t)) and not COMPRA.search(t):
        return fin("duda", ["El precio por esa cantidad te lo confirma el equipo por acá." if PRECIO.search(t) else "Anotado 👍 Se lo paso al equipo, así te cotizan bien."],
                   "especial", " " if prod or ultimo_dicho.count("¿Para qué fecha") else "¿Querés sumar algún detalle, como los colores o una imagen del logo?")
    if ESPECIAL.search(re.sub(r"personaliz\w*", " ", t) if clave else t) or muchos and d["cantidad"] != antes.get("cantidad"):
        n = d.get("cantidad") or 0
        que = f"{n} de {cat[prod]['nombre']}" if prod and n > 1 else cat[prod]["nombre"] if prod else f"{n} unidades" if n > 1 else ""
        return fin("duda", [("¡Buenísimo! " + (f"Anoté {que}. " if que else "") + "El precio por esa cantidad te lo pasa el equipo por acá: ya les avisé.") if n >= 10 else
                            "¡Gracias por escribirnos! Eso lo ve el equipo: ya les pasé tu mensaje" + (f" con {que}" if que else "") + " y te contestan por acá."],
                   "especial", "¿Para qué fecha lo necesitás?" if prod or any(productos_de(x, cat, conf) for y, x in charla if not y) else "¿Qué producto o idea tenés en mente, y para qué fecha?")
    ofrecio = SUMO in ultimo_dicho
    if NO_QUIERE.search(t) and not ofrecio and REBAJA not in ultimo_dicho:
        return fin("charla", [f"¡Todo bien! Gracias por escribirnos. Si más adelante buscás algo de golf, el catálogo está acá: {WEB}"])
    nuevo_cp = nuevo_cp_de(d, antes)
    if ofrecio and prod and prod == antes.get("producto") and "?" not in t and not nuevo_cp and not COMPRA.search(t) and (d.get("suma") or NO.search(t)):
        van = [f"¡Listo, sumado! Van {cat[prod]['nombre']} y {cat[d['suma']]['nombre']}."] if d.get("suma") else [f"Dale, vamos con {cat[prod]['nombre']}."]
        return fin("charla", van, pregunta=seguir())
    if d.get("color") == A_DEFINIR != antes.get("color") and "?" not in t and not nuevo_cp:
        return fin("charla", ["No hay problema: el color lo terminás de elegir con el equipo."], pregunta=seguir())
    if COLOR in ultimo_dicho and re.fullmatch(r"(si|sii+|dale|ok|oka|okey|bueno|claro)[ .!]*", t):
        return fin("charla", [linea_colores(prod, cat, list(colores))], pregunta="¿Cuál te gusta?")
    sueltas = [p for p in re.findall(r"[a-z]+", t) if len(p) > 1]
    no_hay = color_que_no_hay(t, prod, cat, colores, ultimo_dicho)
    if no_hay:
        t = SIN_COLOR.sub("color", t)
    temas = [k for k, r in TEMAS if r.search(t)]
    if (all(p in AMABLES or p in VACIAS for p in sueltas) and any(p in AMABLES for p in sueltas) and not temas and "?" not in t
            and not COMPRA.search(t) and not PRECIO.search(t) and not PIENSA.search(t) and not clave and d == antes):
        if eligiendo and AFIRMA.search(t) and "gracias" not in t:
            return fin("charla", [], pregunta=NUMERO)
        if not (prod and AFIRMA.search(t) and dichos and "?" in dichos[-1]) or re.search(r"\bgracias\b", t):
            return Decision()   # un gracias o un "qué lindo": no hace falta insistir
        if "código postal?" in dichos[-1]:
            return pasar("cerrar", [f"¡Buenísimo! Ya le pasé al equipo que querés {cat[prod]['nombre']}, así te confirman el total con el envío."],
                         "Para ganar tiempo, dejá " + ("" if d.get("cantidad") else "cuántos querés y ") + "tu código postal.")
        if "color" in dichos[-1]:
            return fin("charla", [], pregunta="¡Qué bueno! Decime el color que más te guste y seguimos.")

    hallados = [] if clave else productos_de(" . ".join(sin), cat, conf)
    if prod and antes.get("producto") != prod:
        hallados = [prod]       # nombró uno solo, o lo eligió de la lista
    if clave:
        pass
    elif PARA_QUIEN in ultimo_dicho and prod and d.get("para") and "?" not in t:
        return fin("charla", ["¡Qué lindo regalo!" if d["para"] == "regalo" else "¡Buenísimo!"], pregunta=seguir())
    elif necesidad(t, conf)[0] and not hallados:
        clave, preguntar = asesor.bajar(necesidad(t, conf)[0], t, conf, dichos)
    pide_precio = bool(PRECIO.search(OTRA_CUENTA.sub(" ", t)))
    en_tema = clave or asesor.abierta(ultimo_dicho, conf) or any(x in ultimo_dicho for x in (PARA, SUMO, CIERRA, FRENA))
    # "¿se puede con el nombre de mi viejo?" es una pregunta sobre lo que está mirando, no un pedido de productos con nombre
    mirando = prod and prod == antes.get("producto") and len(hallados) > 1 and PREGUNTA.search(t) and not pide_precio
    raras = sobra(t, cat, conf, {prod} if mirando else set(hallados) | ({prod} if prod else set()), colores, COMUNES if en_tema and (clave or not PREGUNTA.search(t)) else ())
    duda = bool(FECHA.search(t)) or bool(raras and (PREGUNTA.search(t) or not (hallados or temas or clave or pide_precio or d != antes
                                                                              or COMPRA.search(t) or PIENSA.search(t) or CARO.search(t))))
    if "envio" in temas:
        raras = [p for p in raras if p not in {raiz(x) for x in LUGARES}]
        duda = bool(FECHA.search(t)) or bool(raras and PREGUNTA.search(t))
    if prod and prod == antes.get("producto") and not pide_precio and (duda or temas) and len(hallados) != 1:
        hallados = []           # pregunta algo de lo que ya estaba mirando: no se le cambia de producto
    if duda and not pide_precio and not (clave and "?" not in t) or prod and prod == antes.get("producto") and temas:
        clave = None
    elif clave and "?" not in t:
        duda = bool(FECHA.search(t))
    abierta = asesor.abierta(ultimo_dicho, conf)
    if abierta and not clave and not hallados and not temas and not pide_precio and "?" not in t and d == antes and not COMPRA.search(t) \
            and not CARO.search(t) and not PIENSA.search(t) and not FECHA.search(t):
        clave, preguntar, duda = abierta, False, False   # no se entendió la respuesta: igual le muestra lo de ese tema
    if DOS_COLORES.search(t):
        duda = True
    if "palos" in temas:
        hallados, clave = [], None
    if "medidas" in temas and prod and not cat[prod]["medidas"]:
        duda = True
    if "uso" in temas and (not prod or not cat[prod]["uso"]):
        duda = duda or bool(prod)

    # si pregunta qué es, qué trae o cuánto mide justo después de una oferta, habla de lo que le ofreció
    otro = (re.findall(rf"{re.escape(WEB)}/p/([a-z0-9-]+)/", ultimo_dicho) or [None])[-1] if ofrecio else None
    if otro in cat and prod and not hallados and "?" in t and not raras and (pide_precio or CONTENIDO.search(t) or set(temas) & {"uso", "medidas", "colores", "catalogo", "cantidad"}):
        p2, que = cat[otro], []
        if "medidas" in temas and not p2["medidas"]:
            return fin("duda", [DUDA], "duda")
        que = [p2["uso"] if "uso" in temas else "", p2["que_es"] or asesor.porque(otro, cat, conf),
               f"Mide {p2['medidas']} (largo, ancho y alto)." if "medidas" in temas else "", linea_colores(otro, cat, list(colores)) if "colores" in temas else ""]
        m = re.search(r"sumarle esto: (.*?, \$[\d.]+\d(?: en lugar de \$[\d.]+\d)?)", ultimo_dicho)   # con el precio que le ofreció
        return fin("charla", [*(["Sí, es esa: la promo vale para este segundo producto."] if "cantidad" in temas and asesor.CHAT in ultimo_dicho else []),
                              *([] if "cantidad" in temas else que), f"{m[1] if m else cat[otro]['nombre']}.\nFotos y colores: {WEB}/p/{otro}/"], pregunta=f"{SUMO}{cat[prod]['nombre']}?")
    if FECHA.search(t) and "demora" not in temas:
        temas.append("demora")
    justo = (d.get("ajustado") and not antes.get("ajustado") or d.get("gasta") and d.get("gasta") != antes.get("gasta")) and not prod and not hallados
    if justo:
        temas = [k for k in temas if k != "catalogo"]
    partes = [TEXTOS[k] for k in temas if k in TEXTOS and not (k == "catalogo" and (hallados or clave or prod and INFO.search(t)))]
    if prod and not hallados and "catalogo" in temas and INFO.search(t):
        partes.append(linea(prod, cat, d))   # "me pasás más info?" de lo que está mirando
    if prod and CONTENIDO.search(t) and cat[prod]["que_es"]:
        partes.append(cat[prod]["que_es"])
        duda = duda and bool(FECHA.search(t))
    if prod and "medidas" in temas and cat[prod]["medidas"]:
        partes.append(f"{cat[prod]['nombre']} mide {cat[prod]['medidas']} (largo, ancho y alto).")
    if prod and "uso" in temas and cat[prod]["uso"]:
        partes.append(cat[prod]["uso"])
    if d.get("color") and d["color"] not in (A_DEFINIR, antes.get("color")) and prod and PREGUNTA.search(t) and not cat[prod]["cerrado"]:
        partes.append(f"Sí, en {d['color']} lo hacemos.")
    if no_hay:
        cerca = next((c for k, c in PARECIDO.items() if simple(no_hay).startswith(k) and c in colores), "")
        partes.append(f"En {no_hay} no lo tenemos por ahora." + (f" Lo más parecido es el {cerca}." if cerca else ""))
    if "colores" in temas and not (d.get("color") and d.get("color") != antes.get("color")):
        partes.append(linea_colores(prod or (hallados[0] if len(hallados) == 1 else None), cat, list(colores)))

    y_suma = f" y {cat[d['suma']]['nombre']}" if d.get("suma") in cat else ""
    compra = bool(COMPRA.search(t)) or ("pago" in temas and prod and re.search(r"\b(como|donde|a donde) (te |les |se |lo |puedo |hago para |seria el )*(pag|abon|transf)\w*", t)) or (d.get("cp") and d.get("cp") != antes.get("cp"))
    if compra and prod and (len(hallados) < 2 or prod in hallados):
        faltan = [x for x, ok in (("el color", d.get("color") or len(cat[prod]["colores"]) < 2), ("cuántos querés", d.get("cantidad") or y_suma),
                                  ("tu código postal", d.get("cp"))) if not ok]
        pedir = f"Para ganar tiempo, dejá {' y '.join([', '.join(faltan[:-1]), faltan[-1]] if len(faltan) > 1 else faltan)}." if faltan else ""
        if duda:
            partes.append("Tu otra consulta también se la pasé al equipo.")
        return pasar("cerrar", [f"¡Buenísimo! Ya le pasé al equipo que querés {cat[prod]['nombre']}{y_suma}, así te confirman el total con el envío.",
                                *[x for x in partes if x != TEXTOS["envio"]]], pedir)
    if compra and not prod and not hallados and not clave:
        return fin("charla", partes, pregunta=NUMERO if eligiendo else "¡Genial! ¿Qué producto te gustó? Decime el nombre o qué hace, y lo busco.")

    if justo and not (clave and not preguntar):
        piso = min(v["precio"] for v in cat.values())
        partes.append(f"Tranqui con el presupuesto: hay {sum(v['precio'] == piso for v in cat.values())} productos a {pesos(piso)}."
                      if not d.get("gasta") else f"Anotado: hasta {pesos(d['gasta'])}." if d["gasta"] >= piso else f"Lo más accesible que hacemos sale {pesos(piso)}.")
    if "medidas" in temas and not prod:
        return fin("charla", [*partes, "Cada uno tiene su medida, y te la digo exacta apenas elijas."], pregunta=NUMERO if eligiendo else "¿De cuál querés saberla?")
    pregunta = ""
    if AYUDA.search(t) and not clave and not hallados and not prod:
        return fin("charla", partes, pregunta=arranque)
    if NINGUNO.search(t) and not clave and len(hallados) != 1:
        return fin("charla", [TEXTOS["catalogo"]], pregunta=QUE_BUSCAS)
    if PIENSA.search(t) and not pide_precio:
        link = f"{WEB}/p/{prod}/" if prod else WEB
        r = f" El llavero de regalo va hasta el {regalo['hasta']}." if regalo and prod and cat[prod]["precio"] >= regalo["niveles"][0][0] else ""
        partes.append(f"Dale, sin apuro. Te dejo la página para verlo tranquilo: {link}{r} Cualquier duda, escribime por acá.")
        pregunta = FRENA if prod and not any(FRENA in x for x in dichos) else ""
        if prod and asesor.llavero_si_confirma(cat, conf, hoy(), prod, regalo, dichos):
            partes.append(f"🎁 Si lo confirmás antes de que termine el {asesor.fecha_tope(conf, hoy())}, {asesor.LLAVERO}, solo por este chat.")
    elif justo:
        pregunta = conf["recomendar"][clave]["pregunta"] if clave and preguntar else arranque
        if clave and not preguntar:
            texto, pregunta, van = asesor.recomendar(clave, cat, conf, lambda i, x: f"{i}) {cat[x]['nombre']}: {pesos(cat[x]['precio'])}. {asesor.porque(x, cat, conf)}\n{WEB}/p/{x}/",
                                                     d.get("gasta"), d.get("ajustado"))
            partes.insert(0, re.sub(r"(?m)^1\) ", "", texto) if len(van) == 1 else texto)
            if len(van) == 1:
                d["producto"] = van[0]
                pregunta = seguir()
    elif not clave and CARO.search(t) or REBAJA in ultimo_dicho and NO.search(t) or FRENA in ultimo_dicho and "precio" in t:
        partes.append("Te entiendo. Cada uno se imprime a pedido, no es un producto de serie." if REBAJA not in ultimo_dicho else "Dale, busquemos otra opción.")
        rebaja = asesor.especial(cat, conf, hoy(), prod, dichos) if prod and not d.get("suma") and "barat" not in t else None   # si pide algo más barato, primero se lo muestra
        if rebaja:
            hasta = asesor.fecha_tope(conf, hoy())
            partes.append(f"{asesor.PRECIO_ESPECIAL} y hasta el {hasta}: {cat[prod]['nombre']} a {pesos(rebaja)} en lugar de {pesos(cat[prod]['precio'])}.\n{WEB}/p/{prod}/")
            return fin("charla", partes, pregunta=REBAJA)
        vistos = [s for s in re.findall(rf"{re.escape(WEB)}/p/([a-z0-9-]+)/", ultimo_dicho) if s in cat] if eligiendo else []
        menos = (asesor.mas_baratos(prod, cat, conf, DE_FECHA, vale(d, cat)) if prod else
                 [s for s in asesor.mas_baratos(min(vistos, key=lambda s: cat[s]["precio"]), cat, conf, DE_FECHA) if s not in vistos] if vistos else [])
        if len(menos) > 1:
            partes.append("Si buscás gastar menos, mirá estos:\n" + lista_productos(menos, cat, False))
            pregunta = "¿Te sirve alguno? Decime el número."
        else:
            partes[-1] = partes[-1] if prod else f"Hay varios desde {pesos(min(v['precio'] for v in cat.values()))}."
            if ofrecio and prod:
                partes.append(f"Podemos ir solo con {cat[prod]['nombre']}: {pesos(cat[prod]['precio'])}.")
            pregunta = arranque if not prod or REBAJA in ultimo_dicho else seguir()   # no quiso ni con el precio especial
    elif pide_precio and prod and d.get("suma") in cat and hallados in ([], [prod]):
        p2 = d["suma_precio"]
        partes.insert(0, f"{cat[prod]['nombre']}: {pesos(vale(d, cat))}\n{cat[d['suma']]['nombre']}: {pesos(p2)}\n"
                         f"Los dos: {pesos(vale(d, cat) + p2)}, más el envío.")
        pregunta = seguir()
    elif len(hallados) == 1 and (hallados[0] != antes.get("producto") or pide_precio):
        s = hallados[0]
        nuevo = not any(f"/p/{s}/" in x and "1)" not in x for x in dichos)
        partes = [linea(s, cat, d), *([cat[s]["que_es"]] if nuevo and cat[s]["que_es"] and "uso" not in temas else []), *partes]
        if nuevo and regalo and cat[s]["precio"] >= regalo["niveles"][0][0] and not any("🎁" in x for x in dichos):
            partes.append(linea_regalo(s, cat, regalo))   # si no llega al regalo, se lo cuenta la oferta del segundo producto
        pregunta = seguir()
    elif len(hallados) > 1:
        partes.insert(0, "Mirá, estos son (el envío va aparte):\n" + lista_productos(hallados[:3], cat, False))
        pregunta = "Decime el número y te cuento más." + (f" Hay más en {WEB}" if len(hallados) > 3 else "")
    elif clave and preguntar:
        pregunta = conf["recomendar"][clave]["pregunta"]
    elif clave:
        texto, pregunta, van = asesor.recomendar(clave, cat, conf, lambda i, x: f"{i}) {cat[x]['nombre']}: {pesos(cat[x]['precio'])}. {asesor.porque(x, cat, conf)}\n{WEB}/p/{x}/",
                                                 d.get("gasta"), d.get("ajustado"))
        partes.insert(0, re.sub(r"(?m)^1\) ", "", texto) if len(van) == 1 else texto)
        if len(van) == 1:
            d["producto"] = van[0]
            pregunta = seguir()
    elif prod:
        if pide_precio:
            partes.insert(0, linea(prod, cat, d))
        pregunta = "¿Me pasás tu código postal?" if "envio" in temas else seguir()
        if "cantidad" in temas and not d.get("suma"):   # pregunta por promos: se la ofrece ya, sin esperar al color
            pregunta = linea_oferta(d, cat, conf, regalo, dichos) or pregunta
    elif temas and not duda and eligiendo:
        pregunta = NUMERO
    elif temas and not duda:
        if "cantidad" in temas and regalo:
            p = asesor.vigentes(conf, hoy(), dichos)
            if p:
                partes.append(f"🏷️ Y comprando por este chat, el segundo producto va con {round(p['segundo'] * 100)} % de descuento, si es distinto del primero.")
            partes.append(f"🎁 Y desde {pesos(regalo['niveles'][0][0])} en productos va un llavero de Carpi de regalo, hasta el {regalo['hasta']}.")
        pregunta = CUAL if "uso" in temas else arranque
    elif pide_precio or eligiendo or (d.get("color") and d.get("color") != antes.get("color")):
        pregunta = NUMERO if eligiendo else CUAL
    elif d.get("cp") and d.get("cp") != antes.get("cp"):
        partes.append("Anotado el código postal.")
        pregunta = "¿Qué producto te gustó?"
    elif not duda:
        partes.append(BIENVENIDA if not any(BIENVENIDA in x for x in dichos) else TEXTOS["catalogo"])
        pregunta = arranque

    if any(x.startswith("🎨") for x in partes) and not eligiendo and len(hallados) < 2 and not clave:
        pregunta = "¿Para qué producto sería?" if not prod else pregunta if d.get("color") or len(cat[prod]["colores"]) < 2 else "¿Cuál te gusta?"

    if duda:
        partes.append(OTRA_DUDA if any(DUDA in x or OTRA_DUDA in x for x in dichos) else DUDA)
        return fin("duda", [p for p in partes if not p.startswith("🎁")], "duda", pregunta if len(hallados) > 1 else "")
    return fin("charla", partes, pregunta=pregunta)


def armar(partes, pregunta, dichos):
    """Un mensaje que entra en Instagram. La pregunta no se repite si es la última que ya hizo."""
    partes, pregunta = [p for p in partes if p], pregunta.strip()
    if pregunta and (SUMO in pregunta or not (partes and dichos and pregunta in dichos[-1])):
        partes.append(pregunta)
    elif pregunta:   # la misma pregunta de recién: se la recuerda con otras palabras, una vez
        otra = ("¿Y el color? ¿Cuál te gusta?" if pregunta == COLOR else "Cuando quieras, pasame tu código postal y seguimos." if "código postal" in pregunta
                else "" if "?" in partes[-1] else "Quedó la pregunta de arriba: con eso te recomiendo mejor. ¿Me contás?")
        partes += [otra] if otra and otra not in dichos[-1] else []
    cabeza, pie = ([], [FIRMA]) if any(SALUDO in x or FIRMA in x for x in dichos) else ([SALUDO], [])
    return "\n\n".join(cabeza + achicar(partes, cabeza, pie) + pie)


def achicar(partes, cabeza, pie):
    """Las partes que entran en un mensaje de Instagram junto con la cabeza y el pie."""
    unir = lambda x: "\n\n".join(cabeza + x + pie)
    while len(unir(partes).encode()) > TOPE_BYTES and any(p.startswith("🎁") for p in partes):
        partes = [p for p in partes if not p.startswith("🎁")]
    if len(unir(partes).encode()) > TOPE_BYTES:   # las listas van sin la descripción de cada uno
        partes = [re.sub(r"(?m)^(\d\) .+?: \$[\d.]+?\.) .+$", r"\1", p) for p in partes]
    while len(unir(partes).encode()) > TOPE_BYTES and len(partes) > 2:
        partes.pop(1)
    return partes


def aviso(dec, usuario, charla, cat, regalo=None, conf=None):
    """Lo que le llega al dueño por Telegram: qué pasó, qué quiere la persona, qué falta y la charla."""
    from html import escape as e
    d, quien = dec.datos, f"@{e(usuario or 'alguien')}"
    dijo = "\n".join(f"{'🤖' if n else '👤'} {e((x.strip() or '(foto, audio o publicación)')[:200])}" for n, x in charla[-8:])
    if dec.tipo == "charla":
        nuevo = [x for n, x in charla[max((i for i, (n, _) in enumerate(charla) if n), default=-1) + 1:]]
        que = f"Charla larga con {quien}: si querés, seguila vos</b>" if dec.motivo == "largo" else f"Sigo con {quien}</b>" if any(SALUDO in x or FIRMA in x for n, x in charla if n) else f"Estoy atendiendo a {quien}</b> (escribió por primera vez)"
        return (f"🤖 <b>{que}\n👤 {e(' / '.join(x.strip() for x in nuevo)[:400])}\n\n"
                f"Le dije:\n{e(dec.texto)}\n\n<i>Si le escribís vos, yo no contesto más en esa charla.</i>")
    p, p2 = cat.get(d.get("producto") or ""), cat.get(d.get("suma") or "")
    total = (vale(d, cat) if p else 0) + (d["suma_precio"] if p and p2 else 0)
    lista = (p["precio"] if p else 0) + (d["suma_precio"] if p and p2 else 0)   # el regalo se cuenta sobre el precio de lista
    datos = [f"Producto: <b>{e(p['nombre'])}</b>, {pesos(vale(d, cat))}" + (f" (precio especial del chat hasta el {d['especial_hasta']}; de lista, {pesos(p['precio'])})"
             if d.get("especial") else "") if p else "", f"🎁 Le prometí un llavero si confirma hasta el {d['llavero']}." if d.get("llavero") and lista < (regalo or {"niveles": [[0, 0]]})["niveles"][0][0] else "", f"Color: {e(d['color'])}" if d.get("color") else "",
             f"Suma también: <b>{e(p2['nombre'])}</b>, {pesos(d['suma_precio'])}" + (f" con la promo del chat (sin promo, {pesos(p2['precio'])})" if d["suma_precio"] < p2["precio"] else "") if p2 else "",
             f"Los dos: <b>{pesos(total)}</b> + envío" if p2 else "", {"regalo": "Es para regalar", "mio": "Es para él o ella"}.get(d.get("para"), ""),
             f"Quiere gastar hasta {pesos(d['gasta'])}" if d.get("gasta") else "Tiene presupuesto ajustado" if d.get("ajustado") else "",
             f"Cantidad: {d['cantidad']}" if d.get("cantidad") else "",
             next((f"🎁 Le {'toca un llavero' if n == 1 else f'tocan {n} llaveros'} de Carpi de regalo (hasta el {regalo['hasta']})."
                   for monto, n in reversed(regalo["niveles"]) if lista >= monto), "") if p and dec.motivo == "cerrar"
             and regalo and lista >= (regalo or {"niveles": [[10 ** 9, 0]]})["niveles"][0][0] else "", f"Código postal: {d['cp']}" if d.get("cp") else ""]
    falta = {"cerrar": "👉 Cotizá el envío, pasale el total y el alias. Hasta que le escribas, yo solo le contesto dudas.",
             "duda": "👉 No lo sé con seguridad, así que no se lo contesté: confirmáselo vos por Instagram. Mientras no le escribas, yo sigo la charla para cerrar la venta.",
             "reclamo": "👉 Contestale vos. Yo no le escribo más.", "especial": "👉 Cotizáselo vos. Mientras no le escribas, yo sigo la charla.",
             "persona": "👉 Escribile vos. Mientras no le escribas, yo lo voy ayudando.",
             "largo": "👉 Seguila vos. Yo no le escribo más."}[dec.motivo]
    v, titulo, dichas = (conf or {}).get("vacaciones"), MOTIVOS[dec.motivo], charla
    if v:
        dichas = [(n, sin_descanso(x, conf) if n else x) for n, x in charla]
        if v["previo"]:
            falta += f"\n🌴 Le dije que los pedidos nuevos salen desde el {v['vuelve_corto']}."
        elif dec.motivo == "cerrar":
            titulo = "🌴 RESERVADO"
            falta = (f"👉 Desde el {v['vuelve_corto']}: cotizá el envío, pasale el total y el alias. Le dije que no paga nada hasta entonces. "
                     "Hasta que le escribas, yo solo le contesto dudas.")
        else:
            falta += f"\n🌴 Le dije que el equipo contesta desde el {v['vuelve_corto']}."
    debe = [x.strip()[:150] for i, (n, x) in enumerate(dichas) if not n and i + 1 < len(dichas) and any(y in dichas[i + 1][1] for y in (DUDA, OTRA_DUDA, ADJUNTO))]
    if debe and dec.motivo != "duda":   # lo que quedó sin contestar mientras el agente seguía
        falta += "\n❓ Le quedó sin contestar: " + " · ".join(f"«{e(x or 'una foto, un audio o una publicación')}»" for x in debe)
    copiar = ""
    if dec.motivo == "cerrar" and p:
        n = d.get("cantidad") or 1
        que = p["nombre"] + (f", color {d['color']}" if d.get("color") else "")
        monto = f"{que}: {pesos(vale(d, cat))}" if n == 1 else f"{n} x {que}: $____"
        if p2:
            monto += f"\n{p2['nombre']}: {pesos(d['suma_precio'])}"
        elif conf and dec.motivo == "cerrar":
            con, _ = asesor.acompana(d["producto"], d, cat, conf, [])
            if con and not any(SUMO in x for n_, x in charla if n_):
                falta += f"\n💡 No llegué a ofrecerle un segundo producto. Va bien con: {e(cat[con]['nombre'])}, {pesos(cat[con]['precio'])}."
        copiar = (f"\n\nPara copiar y completar:\n<code>¡Hola! Te confirmo el pedido.\n{e(monto)}\nEnvío{' a ' + d['cp'] if d.get('cp') else ''}: $____\n"
                  "Total: $____\n¿Te paso los datos para transferir?</code>")
        if n > 1:
            copiar += "\n(Desde 2 iguales hay descuento en los de más de $10.000: el precio de la web ya lo calcula.)"
    datos = "\n".join(x for x in datos if x)
    armado = lambda charla: (f"<b>{titulo}</b>: {quien}\n{datos}{chr(10) if datos else ''}\n{falta}\n\n<b>La charla:</b>\n{charla}\n🤖 "
                             f"{e(dec.texto)}{copiar}")
    return armado(dijo) if len(armado(dijo)) < 3900 else armado("(es larga: mirala en Instagram)")
