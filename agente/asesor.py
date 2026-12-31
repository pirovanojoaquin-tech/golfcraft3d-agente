"""El asesor de compras del agente de Instagram (31/12/2026, pedido del dueño): pregunta para conocer a la persona, recomienda con un
motivo y, antes de cerrar, ofrece un segundo producto que acompaña al primero. Todo sale de config.yaml > respuesta_dm
(recomendar, porque, sumar, promo_chat). Lo usa agente/vendedor.py. Sin IA: no puede inventar.
"""
import re
from datetime import date

PARA = "¿es para vos o para regalar?"
CIERRA = "¿Te cierra el 1 o preferís "
SUMO = "¿Te lo sumo o vamos solo con "
FRENA = "¿Qué te hace dudar: el precio, el color o el envío?"
SI = re.compile(r"\b(si|sii+|dale|ok|oka|okey|bueno|sumalo|sumale|suma|sumame|agrega\w*|los dos|las dos|ambos|ambas|perfecto|genial|joya|buenisimo|claro|me gusta|de una)\b")
NO = re.compile(r"\b(no|solo|sola|nada mas|asi nomas|otro dia|sin)\b")
NO_SABE = re.compile(r"\b(no se|ni idea|cualquiera|lo que sea|todo|todos|todas|un poco de todo|los dos|las dos|los tres|las tres|ambos|que me recomend\w*|"
                     r"recomendame|vos que decis|sorprendeme)\b")
# lo que ya se entiende con el contexto de una pregunta del asesor: no es "algo raro" para preguntarle al dueño
COMUNES = set("""casa costado izquierda derecha distancia velocidad fuerza linea direccion torcida torcido corto corta cortos largo larga largos paso
pasa pasan queda quedan agarre plano brazos brazo separan separa mano manos nombre inicial iniciales tees tee pelota pelotas bola bolas cuenta golpes golpe
piques pique green marcar arreglar practicar mejorar practico practica jugar cancha bolsa alfombra living jardin principiante arranco empezando
handicap nivel hace anos meses semana nunca siempre mal peor problema falla fallo fallan cuesta seguido ultimo ultimamente siento creo tener
mejor primero principalmente personal propio regalo regalar viejo papa mama marido mujer novio novia hijo hija hermano suegro jefe amigo cumple
cumpleanos dia padre recomendas recomienda recomendame recomendarias sumalo sumale suma sumame solo sola nada van vamos idea cualquiera""".split())


def preguntas(conf):
    return {k: n for k, n in conf["recomendar"].items() if n.get("pregunta")}


def abierta(dicho, conf):
    """La necesidad cuya pregunta quedó hecha en el último mensaje del agente."""
    return next((k for k, n in preguntas(conf).items() if n["pregunta"] in (dicho or "")), None)


def bajar(clave, t, conf, dichos):
    """De una necesidad general a la más precisa que el mensaje deja en claro. Devuelve (clave, toca_preguntar)."""
    nodos = conf["recomendar"]
    while True:
        n = nodos[clave]
        hijo = next((h for h, r in (n.get("opciones") or {}).items() if re.search(rf"\b({r})", t)), None)
        if not hijo:
            return clave, bool(n.get("pregunta")) and not any(n["pregunta"] in x for x in dichos)
        clave = hijo


def responde(t, conf, dichos):
    """Si el mensaje contesta la última pregunta del asesor: (clave, toca_preguntar). Si no, (None, False)."""
    clave = abierta(dichos[-1] if dichos else "", conf)
    if not clave:
        return None, False
    if any(re.search(rf"\b({r})", t) for r in (conf["recomendar"][clave].get("opciones") or {}).values()):
        return bajar(clave, t, conf, dichos)
    return (clave, False) if NO_SABE.search(t) else (None, False)


def porque(slug, cat, conf):
    return conf["porque"].get(slug) or cat[slug]["que_es"]


def tope(t):
    """"hasta 20 mil", "no más de $15.000": lo que quiere gastar."""
    m = re.search(r"(?:hasta|no mas de|maximo|menos de|presupuesto de|tengo|unos|gastar) (?:unos )?\$? ?(\d{1,3})(?:[.,]?(000)| ?(?:mil|lucas|k)\b)", t)
    return int(m[1]) * 1000 if m else None


def recomendar(clave, cat, conf, linea, gasta=None):
    """(texto, pregunta) con el que aconseja primero y las alternativas."""
    n = conf["recomendar"][clave]
    s = [x for x in n["productos"] if x in cat]
    entran = [x for x in s if not gasta or cat[x]["precio"] <= gasta]
    if not s:
        return None
    s, frase = (entran, n["frase"]) if entran else (s, f"{n['frase']} Los de ese presupuesto no llegan, pero estos son los más indicados:")
    if len(s) == 1 and len(n["productos"]) > 1:
        frase = "Para lo que buscás y ese presupuesto, te recomiendo este:"
    texto = "\n".join([frase] + [linea(i, x) for i, x in enumerate(s, 1)])
    otros = {1: "", 2: "el 2?", 3: "alguno de los otros?"}[min(len(s), 3)]
    return texto, (f"{CIERRA}{otros}" if otros else None), s


def acompana(slug, d, cat, conf, dichos):
    """El segundo producto que ofrece: el que va con el primero, si no se lo ofreció ya. (slug, nota)"""
    s = conf["sumar"].get(slug) or conf["sumar"].get(cat[slug]["categoria"]) or {}
    con = s.get("con")
    if con not in cat or con == slug or any(SUMO in x for x in dichos):
        return None, ""
    return con, s.get("nota") or ""


def promo(cat, conf, hoy, uno, otro):
    """Precio del segundo producto con la promo de la charla, o el normal si no está activa. El descuento va sobre el más barato."""
    p, normal = conf.get("promo_chat") or {}, cat[otro]["precio"]
    if not p.get("activa") or hoy > date.fromisoformat(p["vence"]) or uno == otro:
        return normal, 0
    ahorro = int(min(normal, cat[uno]["precio"]) * p["descuento"] // 100 * 100)
    return normal - ahorro, ahorro


def mas_baratos(slug, cat, conf, fuera):
    """Hasta tres alternativas más baratas: primero las que sirven para lo mismo, después las de su categoría."""
    entra = lambda x: x in cat and x != slug and cat[x]["precio"] < cat[slug]["precio"] and not fuera.search(x)
    grupos = sorted((n["productos"] for n in conf["recomendar"].values() if slug in n["productos"]), key=len)
    mismos = [x for g in grupos for x in sorted(filter(entra, g), key=lambda x: -cat[x]["precio"])]
    categoria = sorted((x for x in cat if entra(x) and cat[x]["categoria"] == cat[slug]["categoria"] and x in conf["porque"]), key=lambda x: (-cat[x]["precio"], x))
    mismos = list(dict.fromkeys(mismos))
    return mismos[:3] if len(mismos) > 1 else list(dict.fromkeys(mismos + categoria))[:3]
