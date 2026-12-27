"""Clientes por Instagram: revisa los lotes de cuentas antes de cargarlos en el Panel.

Circuito:
1. El agente encuentra cuentas de golf, las evalúa y arma un lote (lista JSON de fichas) con un mensaje
   personalizado y un segundo mensaje de seguimiento para cada una.
2. `revisar` valida el lote y escribe un documento por cuenta para la colección `clientes/<id>` de la base
   del Panel (el id es el usuario con "." cambiado por "-").
3. El dueño manda cada mensaje A MANO desde la pestaña "Clientes" (Instagram prohíbe que un robot escriba en
   frío). Cuando le contestan, pega la respuesta y la página le pide a Claude que redacte la contestación.

Los prospectos NUNCA van al repo (es público): viven en la base del Panel y, mientras se preparan, en
`.panel/` (está en .gitignore).

Uso:
    python -m agente.clientes revisar <lote.json> [--ya usuarios.txt] [--salida .panel/clientes]
    python -m agente.clientes estado <volcado.json>    # cuántas quedan para enviar y cuáles hay que cerrar
    python -m agente.clientes probar    # prueba las reglas con fichas inventadas
"""
import argparse
import difflib
import json
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

ARG = timezone(timedelta(hours=-3))
TIPOS = ("club", "academia", "profesor", "tienda", "torneos", "empresa", "comunidad")
ENCAJES = ("alto", "medio", "bajo")
LARGO_MENSAJE, LARGO_SEGUIMIENTO = (80, 420), (40, 260)
PARECIDO_MAX = 0.80
USUARIO = re.compile(r"[a-z0-9._]{1,30}")
ENLACE = re.compile(r"https?:|www\.|\.(com|net|org|io|ar)\b", re.I)
MARCA = re.compile(r"golfcraft\s?3d", re.I)
# se buscan sin acentos y en minúsculas; cada frase cae si aparecen TODOS sus patrones
PROHIBIDAS = (
    ("promesa de bajar el handicap", (r"handicap", r"\b(baj|mejor)\w*")),
    ("garantiza", (r"\bgarantiz",)),
    ("oferta imperdible", (r"oferta imperdible",)),
    ("último momento", (r"ultimo momento",)),
    ("estimado/a", (r"\bestimad[oa]s?\b",)),
    ("espero que este mensaje", (r"espero que este mensaje",)),
    ("sinergia", (r"sinergia",)),
    ("100%", (r"100\s*%",)),
)
_UNO = "[\u2600-\u27bf\u2b00-\u2bff\U0001f300-\U0001faff][\ufe0f\U0001f3fb-\U0001f3ff]*"
EMOJI = re.compile(f"[\U0001f1e6-\U0001f1ff]{{2}}|{_UNO}(?:\u200d{_UNO})*")


def _plano(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def _texto(ficha, campo):
    v = ficha.get(campo)
    return v.strip() if isinstance(v, str) else ""


def _revisar_texto(campo, texto, largo):
    """Reglas que comparten el mensaje y el seguimiento."""
    errores = []
    if not largo[0] <= len(texto) <= largo[1]:
        errores.append(f"{campo}: largo {len(texto)} fuera de {largo[0]} a {largo[1]} caracteres")
    if ENLACE.search(texto):
        errores.append(f"{campo}: tiene un enlace")
    if re.search(r"[\[\]{}]", texto):
        errores.append(f"{campo}: quedó algo sin completar ([ ] o {{ }})")
    plano = _plano(texto)
    if "$" in texto or re.search(r"\bpesos\b", plano):
        errores.append(f"{campo}: tiene precios")
    if len(EMOJI.findall(texto)) > 1:
        errores.append(f"{campo}: más de 1 emoji")
    if texto.count("!") > 2:
        errores.append(f"{campo}: más de 2 signos de exclamación")
    for nombre, patrones in PROHIBIDAS:
        if all(re.search(p, plano) for p in patrones):
            errores.append(f"{campo}: frase prohibida ({nombre})")
    return errores


def revisar(lote, ya=()):
    """Devuelve (errores, avisos): dos listas de (quién, motivo)."""
    errores, avisos = [], []
    if not isinstance(lote, list) or not lote:
        return [("lote", "tiene que ser una lista de fichas, no vacía")], avisos
    ya = {u.strip().lstrip("@").lower() for u in ya}
    vistos, mensajes = set(), []
    for i, ficha in enumerate(lote, 1):
        if not isinstance(ficha, dict):
            errores.append((f"ficha {i}", "no es un objeto"))
            continue
        usuario = ficha.get("usuario") if isinstance(ficha.get("usuario"), str) else ""
        quien = f"ficha {i} (@{usuario})"
        mal = []
        if not USUARIO.fullmatch(usuario):
            mal.append("usuario inválido (minúsculas, números, punto o guion bajo; hasta 30)")
        elif usuario in vistos:
            mal.append("usuario repetido en el lote")
        elif usuario in ya:
            mal.append("usuario ya cargado antes (--ya)")
        vistos.add(usuario)
        if ficha.get("tipo") not in TIPOS:
            mal.append("tipo inválido (" + ", ".join(TIPOS) + ")")
        if ficha.get("encaje") not in ENCAJES:
            mal.append("encaje inválido (" + ", ".join(ENCAJES) + ")")
        elif ficha["encaje"] == "bajo":
            avisos.append((quien, "encaje bajo: fijate si vale la pena"))
        fuente = urlparse(_texto(ficha, "fuente"))
        if fuente.scheme != "https" or not fuente.netloc:
            mal.append("fuente tiene que ser una url https")
        for campo in ("motivo", "ofrecer"):
            if not _texto(ficha, campo):
                mal.append(f"{campo} vacío")

        mensaje = _texto(ficha, "mensaje")
        mal += _revisar_texto("mensaje", mensaje, LARGO_MENSAJE)
        if not MARCA.search(mensaje):
            mal.append("mensaje: no se presenta como GolfCraft3D")
        if mensaje.count("¿") != 1 or mensaje.count("?") != 1:
            mal.append("mensaje: tiene que tener exactamente una pregunta")
        for otro_quien, otro in mensajes:
            parecido = difflib.SequenceMatcher(None, otro, mensaje, autojunk=False).ratio()
            if mensaje and parecido >= PARECIDO_MAX:
                mal.append(f"mensaje: casi igual al de {otro_quien} (parecido {parecido:.2f})")
                break
        mensajes.append((quien, mensaje))
        mal += _revisar_texto("seguimiento", _texto(ficha, "seguimiento"), LARGO_SEGUIMIENTO)
        errores += [(quien, m) for m in mal]
    return errores, avisos


def documento(ficha, momento=None):
    """(id, documento completo) para `clientes/<id>`."""
    momento = momento or datetime.now(ARG)
    t = momento.strftime("%Y-%m-%d %H:%M")
    usuario = ficha["usuario"]
    doc = {"usuario": usuario, "nombre": _texto(ficha, "nombre") or usuario}
    for campo in ("tipo", "zona", "encaje", "motivo", "ofrecer", "fuente", "mensaje", "seguimiento"):
        doc[campo] = _texto(ficha, campo)
    doc.update({"estado": "listo", "encontrado": momento.strftime("%Y-%m-%d"), "enviado": None, "seguido": None,
                "respuesta": None, "cierre": None,
                "historial": [{"fecha": t, "estado": "listo", "nota": "La encontró el agente"}], "actualizado": t})
    return usuario.replace(".", "-"), doc


DIAS_SIN_RESPUESTA = 14   # después del segundo mensaje


def leer_volcado(texto):
    """[(id, versión, datos)] de lo que devuelve db_list de la colección `clientes` (lista JSON o un documento por línea)."""
    try:
        todo = json.loads(texto)
        docs = todo if isinstance(todo, list) else todo.get("docs") or todo.get("documents") or [todo]
    except ValueError:
        docs = [json.loads(l) for l in texto.splitlines() if l.lstrip().startswith("{") and '"data"' in l]
    return [(d.get("id") or d.get("path", "").split("/")[-1], d.get("version"), d["data"]) for d in docs if "data" in d]


def vencidas(docs, hoy=None):
    """Las que no contestaron dos semanas después del segundo mensaje: se cierran con cierre `sin_respuesta`."""
    hoy = hoy or datetime.now(ARG).date()
    limite = (hoy - timedelta(days=DIAS_SIN_RESPUESTA)).isoformat()
    return [(i, v) for i, v, d in docs if d.get("estado") == "escrito" and d.get("seguido") and d["seguido"] <= limite]


def estado(texto):
    docs = leer_volcado(texto)
    por = {}
    for _, _, d in docs:
        por[d.get("estado")] = por.get(d.get("estado"), 0) + 1
    print(f"{len(docs)} cuentas: " + ", ".join(f"{k} {n}" for k, n in sorted(por.items(), key=str)))
    listas = por.get("listo", 0)
    print(f"Para enviar: {listas}. " + ("Alcanza." if listas >= 15 else f"Buscá {25 - listas} más."))
    for i, v in vencidas(docs):
        print(f"Cerrar por falta de respuesta: {i} (versión {v})")
    print("Ya cargadas: " + " ".join(sorted(d.get("usuario", "") for _, _, d in docs)))
    return 0


def _ficha(usuario, mensaje, **cambios):
    f = {"usuario": usuario, "nombre": "Cuenta inventada", "tipo": "club", "zona": "Zona de prueba", "encaje": "alto",
         "motivo": "Publicó fotos de su torneo.", "ofrecer": "Marcadores con el logo del club.",
         "fuente": "https://example.org/nota", "mensaje": mensaje,
         "seguimiento": "Hola de nuevo, te dejo la idea por si les sirve para el próximo torneo."}
    f.update(cambios)
    return f


def probar():
    """Fichas inventadas: las buenas pasan y cada mala cae por su motivo."""
    buena = ("Hola, somos GolfCraft3D y hacemos accesorios de golf impresos en 3D. Vimos las fotos del torneo "
             "y pensamos en marcadores con su logo. ¿Les muestro cómo quedarían?")
    otra = ("Buenas, te escribe GolfCraft3D. Nos gustó mucho cómo enseñan a los chicos en la academia; tenemos "
            "guías de putt para practicar en casa. ¿Querés ver un par de modelos?")
    fallos = 0

    def chequear(nombre, lote, esperado, ya=()):
        nonlocal fallos
        errores, _ = revisar(lote, ya)
        motivos = " | ".join(m for _, m in errores)
        ok = (not errores) if esperado is None else esperado in motivos
        fallos += not ok
        print(("ok   " if ok else "MAL  ") + nombre + ("" if ok else f" -> {motivos or 'sin errores'}"))

    chequear("lote bueno", [_ficha("club_prueba", buena), _ficha("academia.prueba", otra, tipo="academia")], None)
    casos = (
        ("usuario", {"usuario": "Club Prueba"}, "usuario inválido"),
        ("tipo", {"tipo": "bar"}, "tipo inválido"),
        ("encaje", {"encaje": "altísimo"}, "encaje inválido"),
        ("fuente", {"fuente": "http://example.org"}, "url https"),
        ("motivo", {"motivo": " "}, "motivo vacío"),
        ("ofrecer", {"ofrecer": ""}, "ofrecer vacío"),
        ("mensaje corto", {"mensaje": "Hola, GolfCraft3D. ¿Va?"}, "mensaje: largo"),
        ("enlace", {"mensaje": buena + " Mirá www.example.com"}, "tiene un enlace"),
        ("sin completar", {"mensaje": buena.replace("su logo", "[logo]")}, "sin completar"),
        ("precio", {"mensaje": buena.replace("su logo", "su logo a $500")}, "tiene precios"),
        ("pesos", {"mensaje": buena.replace("su logo", "su logo por pocos pesos")}, "tiene precios"),
        ("emojis", {"mensaje": buena + " ⛳🏌️"}, "más de 1 emoji"),
        ("exclamaciones", {"mensaje": buena + " ¡Genial! ¡Vamos!!"}, "exclamación"),
        ("handicap", {"mensaje": buena.replace("su logo", "bajar el hándicap")}, "handicap"),
        ("garantiza", {"mensaje": buena.replace("pensamos en", "se garantiza con")}, "(garantiza)"),
        ("estimado", {"mensaje": buena.replace("Hola,", "Estimada,")}, "(estimado/a)"),
        ("último momento", {"seguimiento": "Último momento: te dejo la idea para el torneo que viene."},
         "(último momento)"),
        ("sin marca", {"mensaje": buena.replace("GolfCraft3D", "una marca")}, "no se presenta"),
        ("dos preguntas", {"mensaje": buena + " ¿Dale?"}, "exactamente una pregunta"),
        ("seguimiento corto", {"seguimiento": "Hola de nuevo."}, "seguimiento: largo"),
    )
    for nombre, cambios, esperado in casos:
        chequear(nombre, [{**_ficha("club_prueba", buena), **cambios}], esperado)
    chequear("repetido en el lote", [_ficha("club_prueba", buena), _ficha("club_prueba", otra)], "repetido")
    chequear("repetido con --ya", [_ficha("club_prueba", buena)], "ya cargado", ya=["@Club_Prueba"])
    chequear("mensajes casi iguales", [_ficha("club_prueba", buena),
                                       _ficha("club_prueba2", buena.replace("torneo", "abierto"))], "casi igual")
    errores, avisos = revisar([_ficha("club_prueba", buena, encaje="bajo")])
    ok = not errores and len(avisos) == 1
    fallos += not ok
    print(("ok   " if ok else "MAL  ") + "encaje bajo avisa y no falla")
    ident, doc = documento(_ficha("academia.prueba", otra))
    ok = ident == "academia-prueba" and doc["usuario"] == "academia.prueba" and doc["estado"] == "listo"
    fallos += not ok
    print(("ok   " if ok else "MAL  ") + "documento: id sin puntos y estado listo")
    filas = [{"id": n, "version": 2, "data": {"usuario": n, "estado": e, "seguido": f}} for n, e, f in (
        ("vieja", "escrito", "2027-01-01"), ("fresca", "escrito", "2027-01-10"), ("contesto", "respondio", "2027-01-01"),
        ("primera", "escrito", None))]
    dia = datetime(2027, 1, 16).date()
    ok = all(vencidas(leer_volcado(t), dia) == [("vieja", 2)]
             for t in (json.dumps(filas), "{\"count\":4}\n" + "\n".join(json.dumps(x) for x in filas)))
    fallos += not ok
    print(("ok   " if ok else "MAL  ") + "cierra solo las que no contestaron el segundo mensaje")
    print(f"{fallos} fallas" if fallos else "Todo bien.")
    return 1 if fallos else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("revisar")
    r.add_argument("lote")
    r.add_argument("--ya", help="archivo con un usuario por línea (los que ya están cargados)")
    r.add_argument("--salida", help="carpeta donde escribir <id>.json (usá .panel/, nunca algo versionado)")
    e = sub.add_parser("estado")
    e.add_argument("volcado")
    sub.add_parser("probar")
    x = ap.parse_args(argv)
    if x.cmd == "probar":
        return probar()
    if x.cmd == "estado":
        return estado(Path(x.volcado).read_text(encoding="utf-8"))

    lote = json.loads(Path(x.lote).read_text(encoding="utf-8"))
    ya = Path(x.ya).read_text(encoding="utf-8").split() if x.ya else []
    errores, avisos = revisar(lote, ya)
    for quien, motivo in avisos:
        print(f"Aviso · {quien}: {motivo}")
    for quien, motivo in errores:
        print(f"Falla · {quien}: {motivo}")
    if errores:
        print(f"{len(errores)} fallas. No se escribió nada.")
        return 1
    print(f"{len(lote)} fichas bien.")
    if x.salida:
        salida = Path(x.salida)
        salida.mkdir(parents=True, exist_ok=True)
        for ficha in lote:
            ident, doc = documento(ficha)
            destino = salida / f"{ident}.json"
            destino.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
