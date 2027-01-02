"""Atiende en Instagram a quien escribe por primera vez (pedido del dueño del 29 y 31/12/2026). Encendido en config.yaml > respuesta_dm.

- SOLO charlas nuevas: el primer mensaje de la persona tiene que ser posterior a `desde` (contenido/ausencia.json) y en la charla no
  puede haber nada escrito a mano por el dueño. Apenas el dueño escribe, el agente no contesta más ahí, nunca más.
- Contesta enseguida, de día y de noche (pedido del dueño, 1/1/2027; `espera_min` en config.yaml vuelve a poner una espera de día).
  El primer mensaje de alguien nuevo lo ve la próxima corrida, unos 15 minutos como mucho. Mientras hay charla no se va: mira cada 20 a 45 segundos hasta una hora después de su última
  respuesta (QUIETO; pedido del dueño, 31/12/2026). Mientras tanto también atiende los comentarios y los avisos de siempre.
- Qué dice, cuándo pregunta al dueño y cuándo le pasa la venta: agente/vendedor.py. No cierra ventas ni inventa nada.

El repo es público: en contenido/ausencia.json van solo códigos (hash) y fechas. Usuarios y textos, solo al Telegram del dueño.

    python -m agente.ausencia responder [--simular] [--subir]
    python -m agente.ausencia probar [--subir]     # aunque esté apagado: contesta SOLO a quien escribió la palabra de prueba
    python -m agente.ausencia ver "hola" "algo para el putt" "el 2"   # simula una charla (no se conecta a Instagram)
    python -m agente.ausencia ver --fecha 2027-01-15 "hola"           # la misma, como si fuera ese día
"""
import argparse
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import requests
import yaml

from . import telegram, vacaciones, vendedor
from .calendario import RAIZ
from .instagram import ErrorInstagram, Instagram
from .mensajes import codigo, conversaciones, es_automatico, fecha
from .vendedor import FIRMA, PASE, SALUDO, WEB, aviso, catalogo, decidir, simple

ESTADO = RAIZ / "contenido" / "ausencia.json"
ARG = timezone(timedelta(hours=-3))
VENTANA = timedelta(hours=23, minutes=30)   # Instagram da 24 horas desde el mensaje de la persona
TOPE = 15                                   # respuestas por corrida
LARGO = 20                                  # Instagram muestra hasta 20 mensajes: con más, no se sabe cómo empezó la charla
MUCHAS = 40                                 # respuestas a una misma persona en dos días: después, solo el dueño
ATENDER = timedelta(hours=5)                # lo que dura una corrida, como mucho (GitHub corta a las 6 horas); la siguiente retoma la charla
QUIETO = timedelta(minutes=60)              # si en este rato no contestó nada en ninguna charla, termina
OTRAS = timedelta(minutes=5)                # cada cuánto hace, mientras atiende, lo que quedaría esperando a que termine


def ahora():
    return datetime.now(timezone.utc)


@functools.lru_cache
def config():
    return yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))


def ajustes():
    conf = config().get("respuesta_dm") or {}
    return {**conf, "ultimos": ultimos(), "vacaciones": vacaciones.datos(ahora().astimezone(ARG).date(), config())}


def ultimos():
    """Los productos que ya salieron en Instagram, del más nuevo al más viejo: con eso cuenta qué hay de nuevo."""
    posteos = [p for p in json.loads((RAIZ / "contenido" / "calendario.json").read_text(encoding="utf-8"))
               if p.get("producto") and p["tipo"] != "STORY" and p["estado"] == "publicado"]
    return list(dict.fromkeys(p["producto"] for p in sorted(posteos, key=lambda p: (p["fecha"], p["hora"]), reverse=True)))


def regalo(cat):
    """El regalo vigente, como lo muestra la web (agente/tienda.py > regalo_web), o None."""
    r = config().get("regalo_web") or {}
    vence = str(r.get("vence") or "")
    if r.get("producto") not in cat or vence < ahora().astimezone(ARG).strftime("%Y-%m-%d"):
        return None
    a, m, d = vence.split("-")
    return {"slug": r["producto"], "hasta": f"{int(d)}/{int(m)}", "niveles": sorted([int(x), int(y)] for x, y in r["niveles"]),
            "sugeridos": r.get("sugeridos") or {}}


def colores():
    return list(config().get("colores") or {})


def cargar():
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"desde": None, "charlas": {}}


def guardar(estado):
    limite = (ahora() - timedelta(days=2)).isoformat(timespec="seconds")
    estado["charlas"] = {k: v for k, v in estado["charlas"].items() if v.get("cuando", "") > limite}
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


def nuestro(m, mio):
    f = m.get("from") or {}
    return str(f.get("id")) in mio or f.get("username") in mio


def desde_prueba(msgs, mio, palabra):
    """Si la persona escribió la palabra de prueba, la charla cuenta como nueva desde ahí."""
    i = max((n for n, m in enumerate(msgs) if not nuestro(m, mio) and palabra in simple(m.get("message"))), default=None)
    return None if i is None else msgs[i:]


def pendiente(msgs, mio, conf, desde, prueba=False, suya=False):
    """Los mensajes de una charla que le toca al agente contestar ahora, o None. `suya`: ya la viene atendiendo el agente."""
    corte = desde_prueba(msgs, mio, conf["palabra_prueba"])
    if prueba and corte is None:
        return None
    msgs = corte or msgs
    if not msgs or nuestro(msgs[-1], mio) or (corte is None and len(msgs) >= LARGO and not (suya and any(nuestro(m, mio) for m in msgs))):
        return None
    propios = [m for m in msgs if nuestro(m, mio)]
    if any(not es_automatico(m.get("message")) for m in propios):
        return None   # el dueño ya habló con esta persona: la charla es suya
    primero = next(m for m in msgs if not nuestro(m, mio))
    ultimo = fecha(msgs[-1]["created_time"])
    if (corte is None and not suya and fecha(primero["created_time"]) < desde) or ultimo < ahora() - VENTANA:
        return None
    hora = ahora().astimezone(ARG).hour
    ini, fin = conf["noche"]
    atendiendo = any(SALUDO in (m.get("message") or "") or FIRMA in (m.get("message") or "") for m in propios)
    espera = 0 if corte or atendiendo or hora >= ini or hora < fin else conf["espera_min"]
    return msgs if ultimo <= ahora() - timedelta(minutes=espera) else None


def responder(simular=False, prueba=False):
    """Una pasada por las charlas. Devuelve cuántas contestó."""
    conf = ajustes()
    if not prueba and not conf.get("activo"):
        print("Atención de mensajes nuevos: apagada (config.yaml > respuesta_dm > activo)")
        return 0
    estado = cargar()
    if not estado.get("desde"):   # lo que llegó antes de encenderlo no se contesta
        estado["desde"] = ahora().isoformat(timespec="seconds")
    desde = datetime.fromisoformat(estado["desde"])
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    yo = ig.cuenta()
    mio = {str(yo.get("user_id")), str(yo.get("id")), yo.get("username")} - {"None", None}
    cat, salieron, fallaron = None, 0, 0
    for c in conversaciones(ig):
        msgs, k = ordenados(c), codigo(c["id"])
        suya = bool(estado["charlas"].get(k, {}).get("van"))
        if salieron >= TOPE or not pendiente(msgs, mio, conf, desde, prueba, suya):
            continue
        try:   # la charla entera y al momento: por si el dueño contestó recién o hay mensajes más viejos
            msgs = ordenados(ig._req("GET", c["id"], fields=f"messages.limit({LARGO}){{id,created_time,from,message}}"))
        except ErrorInstagram as e:
            print("No pude leer una charla:", re.sub(r"\d{6,}", "N", str(e))[:200])
            continue
        msgs = pendiente(msgs, mio, conf, desde, prueba, suya)
        van = estado["charlas"].get(k, {}).get("van", 0)
        if not msgs or van >= MUCHAS or estado["charlas"].get(k, {}).get("ultimo") == codigo(msgs[-1]["id"]):
            continue
        if cat is None:
            try:
                cat = catalogo(conf)
            except (requests.RequestException, ValueError, KeyError) as e:   # sin precios no se arriesga uno viejo
                print("No pude leer los precios de la web:", type(e).__name__)
                guardar(estado)
                return 0
        charla = [(nuestro(m, mio), re.sub(conf["palabra_prueba"], "", m.get("message") or "", flags=re.I).strip()) for m in msgs]
        conf = {**conf, "semilla": int(hashlib.sha1(c["id"].encode()).hexdigest()[:6], 16)}   # para rotar lo que ofrece
        dec = decidir(charla, cat, conf, regalo(cat), colores())
        if simular:
            print("Haría:", dec.tipo, dec.motivo)   # el texto y la persona no van al registro
            continue
        # se anota antes de mandar: si algo se corta, nunca le llega dos veces
        estado["charlas"][k] = {"ultimo": codigo(msgs[-1]["id"]), "cuando": ahora().isoformat(timespec="seconds"), "van": van + bool(dec.texto)}
        guardar(estado)
        if not dec.texto:
            continue
        quien = msgs[-1]["from"]
        try:
            ig._req("POST", f"{ig.user_id}/messages", intentos=1, recipient=json.dumps({"id": quien["id"]}),
                    message=json.dumps({"text": dec.texto}, ensure_ascii=False))
        except ErrorInstagram as e:
            print("Un mensaje no salió:", re.sub(r"\d{6,}", "N", str(e))[:200])
            fallaron += 1
            telegram.enviar("⚠️ <b>Instagram no me dejó contestar. Este mensaje no le llegó a la persona, escribile vos.</b>\n\n"
                            + aviso(dec, quien.get("username"), charla, cat, regalo(cat), conf))
            continue
        salieron += 1
        telegram.enviar(aviso(dec, quien.get("username"), charla, cat, regalo(cat), conf))
        time.sleep(1)
    if not simular:
        guardar(estado)
    print(f"Contestados: {salieron}; no salieron: {fallaron}")
    if fallaron and not salieron:
        raise SystemExit("Ningún mensaje salió")
    return salieron


def ultima():
    """Cuándo contestó por última vez, en cualquier charla."""
    return max((datetime.fromisoformat(v["cuando"]) for v in cargar()["charlas"].values() if v.get("van")), default=None)


def otras():
    """Comentarios con GOLF y avisos de mensajes: comparten el turno con esta corrida, así que mientras atiende los hace ella."""
    subir()
    for que in (["agente.comentarios", "responder"], ["agente.mensajes", "revisar"]):
        subprocess.run([sys.executable, "-m", *que, "--subir"], cwd=RAIZ, timeout=240)


def version():
    """El último cambio en lo que el agente sabe o hace (no cuenta lo que él mismo guarda)."""
    return subprocess.run(["git", "log", "-1", "--format=%H", "--", "agente", "config.yaml", "productos", "contenido/calendario.json"],
                          cwd=RAIZ, capture_output=True, text=True).stdout.strip()


def al_dia(antes, empezo):
    """Trae lo último de main y, si cambió un precio, un dato o el código, arranca de nuevo con eso sin soltar la charla."""
    if subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"], cwd=RAIZ, timeout=120).returncode or version() == antes:
        return
    print("Hay cambios: sigo con la versión nueva", flush=True)
    os.environ["AUSENCIA_EMPEZO"] = empezo.isoformat()   # el tope de horas cuenta desde el principio
    os.execv(sys.executable, [sys.executable, "-m", "agente.ausencia", "responder", "--subir"])


def atender(prueba=False, sube=False):
    """Contesta y, mientras haya una charla abierta, se queda: la persona no espera a la próxima corrida."""
    hechas = ahora()
    empezo = datetime.fromisoformat(os.environ.get("AUSENCIA_EMPEZO") or hechas.isoformat())
    de = version() if sube else ""
    responder(prueba=prueba)
    fallas = 0
    while ahora() - empezo < ATENDER and (u := ultima()) and (quieto := ahora() - u) < QUIETO:
        time.sleep(20 if quieto < timedelta(minutes=10) else 45)
        try:
            responder(prueba=prueba)
            fallas = 0
        except (ErrorInstagram, requests.RequestException) as e:   # un corte de Instagram no termina la charla
            fallas += 1
            print("No pude mirar los mensajes:", re.sub(r"\d{6,}", "N", str(e))[:200])
            if fallas >= 10:
                raise
        if sube and not prueba and ahora() - hechas >= OTRAS:
            hechas = ahora()
            try:
                otras()
                al_dia(de, empezo)
            except (subprocess.SubprocessError, SystemExit) as e:
                print("Quedó para la próxima:", str(e)[:200])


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
    charlas = conversaciones(ig)
    print("últimos mensajes:")
    for m in sorted((ordenados(c)[-1] for c in charlas if ordenados(c)), key=lambda m: m["created_time"], reverse=True)[:4]:
        print("  hace", round((ahora() - fecha(m["created_time"])).total_seconds() / 60), "min |", "nuestro" if nuestro(m, mio) else "de afuera",
              "| largo", len(m.get("message") or ""))
    for k, c in enumerate(charlas):
        ms = ordenados(c)
        if not ms or not any(conf["palabra_prueba"] in simple(m.get("message")) for m in ms):
            continue
        d = ig._req("GET", c["id"], fields="participants,updated_time")
        otros = {str(x.get("id")) for x in (d.get("participants") or {}).get("data") or []} - mio
        print(f"charla {k}: {len(ms)} mensajes, {len(otros)} de afuera")
        for m in ms:
            f = m.get("from") or {}
            print("  hace", round((ahora() - fecha(m["created_time"])).total_seconds() / 60), "min |", "nuestro" if nuestro(m, mio) else "de afuera",
                  "| id entre los participantes:", str(f.get("id")) in otros, "| prueba:", conf["palabra_prueba"] in simple(m.get("message")),
                  "| largo", len(m.get("message") or ""))


def main():
    global ahora
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["responder", "probar", "ver", "diagnostico", "suscribir"])
    p.add_argument("texto", nargs="*")
    p.add_argument("--simular", action="store_true")
    p.add_argument("--subir", action="store_true")
    p.add_argument("--fecha", help="solo con `ver`: AAAA-MM-DD")
    a = p.parse_intermixed_args()
    if a.accion == "suscribir":
        return suscribir()
    if a.accion == "diagnostico":
        return diagnostico()
    if a.accion == "ver":
        if a.fecha:
            dia = datetime.fromisoformat(a.fecha).date()
            ahora = lambda: datetime(dia.year, dia.month, dia.day, 15, tzinfo=timezone.utc)
            vendedor.hoy = lambda: dia
        conf, charla = ajustes(), []
        cat = catalogo(conf)
        for t in a.texto:
            charla.append((False, t))
            d = decidir(charla, cat, conf, regalo(cat), colores())
            print(f"\n👤 {t}\n[{d.tipo} {d.motivo}] {d.datos}\n{d.texto or '(no contesta)'}")
            if d.texto:
                charla.append((True, d.texto))
        return
    try:
        responder(True, a.accion == "probar") if a.simular else atender(a.accion == "probar", a.subir)
    finally:
        if a.subir and not a.simular and ESTADO.exists():
            subir()


if __name__ == "__main__":
    main()
