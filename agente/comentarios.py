"""Le manda el catálogo por privado a quien comenta la palabra clave (GOLF) en una publicación de Instagram.

Pedido del dueño (27/12/2026). Usa las "respuestas privadas" oficiales: un solo mensaje por comentario, hasta 7 días
después. No le escribe a nadie que no haya comentado. Textos y encendido en config.yaml > respuesta_comentarios.
Si la persona contesta, agente/mensajes.py avisa por Telegram y sigue el dueño.

Permiso del token: instagram_business_manage_comments (y, para ver las respuestas, instagram_business_manage_messages).
El repo es público: en contenido/comentarios.json van solo códigos (hash) y fechas; usuarios y textos, nunca.

    python -m agente.comentarios diagnostico            # solo lee: dice si el token puede ver comentarios
    python -m agente.comentarios responder [--simular]  # con activo: false no hace nada
    python -m agente.comentarios probar                 # contesta SOLO los comentarios que digan la palabra de prueba
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import yaml

from . import telegram
from .calendario import RAIZ
from .instagram import ErrorInstagram, Instagram
from .mensajes import falta_permiso, fecha

ESTADO = RAIZ / "contenido" / "comentarios.json"
VENTANA = timedelta(days=6, hours=20)   # Instagram da 7 días desde el comentario
TOPE = 20                               # mensajes por corrida (corre cada 15 minutos)
MAX_PALABRAS = 4                        # "GOLF por favor" sí; "me encanta el golf con amigos" no


def ahora():
    return datetime.now(timezone.utc)


def ajustes():
    return yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8")).get("respuesta_comentarios") or {}


def codigo(x):
    return hashlib.sha256(str(x).encode()).hexdigest()[:16]


def cargar():
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"desde": None, "hechos": {}, "aviso_permiso": None, "enviados": 0}


def guardar(estado):
    limite = (ahora() - timedelta(days=10)).isoformat(timespec="seconds")   # pasados los 7 días ya no se puede contestar
    estado["hechos"] = {k: v for k, v in estado["hechos"].items() if v > limite}
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def subir():
    rel = ESTADO.relative_to(RAIZ).as_posix()
    subprocess.run(["git", "add", rel], check=True)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(["git", "commit", "-q", "-m", "Comentarios de Instagram contestados"], check=True)
    for intento in range(5):
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"]).returncode == 0:
            return
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"])
        time.sleep(3 * (intento + 1))
    raise SystemExit("No se pudo guardar contenido/comentarios.json")


def pide(texto, palabra):
    """El comentario es un pedido: trae la palabra clave entera y casi nada más (sin tildes, emojis ni mayúsculas)."""
    t = unicodedata.normalize("NFKD", texto or "")
    palabras = re.findall(r"[a-z0-9]+", "".join(c for c in t if not unicodedata.combining(c)).lower())
    return palabra.lower() in palabras and len(palabras) <= MAX_PALABRAS


def comentarios(ig):
    """(comentario, id de la publicación) de lo publicado en los últimos 90 días."""
    medios = ig._req("GET", "me/media", fields="id,timestamp,comments_count", limit=60).get("data", [])
    for m in medios:
        if not m.get("comments_count") or fecha(m["timestamp"]) < ahora() - timedelta(days=90):
            continue
        params, vueltas = {}, 0
        while vueltas < 10:   # hasta 500 comentarios por publicación
            d = ig._req("GET", f"{m['id']}/comments", fields="id,text,timestamp,username", limit=50, **params)
            for c in d.get("data", []):
                yield c, m["id"]
            sigue = (d.get("paging") or {}).get("cursors", {}).get("after")
            if not sigue or not (d.get("paging") or {}).get("next"):
                break
            params, vueltas = {"after": sigue}, vueltas + 1


def pendientes(lista, estado, palabra, yo, desde):
    """Comentarios para contestar, del más viejo al más nuevo; uno por persona en cada publicación."""
    salen, vistos = [], set()
    for c, medio in sorted(lista, key=lambda x: x[0]["timestamp"]):
        cuando = fecha(c["timestamp"])
        if c.get("username") == yo or cuando < desde or cuando < ahora() - VENTANA or not pide(c.get("text"), palabra):
            continue
        persona = (c.get("username") or c["id"], medio)
        if codigo(c["id"]) in estado["hechos"]:
            vistos.add(persona)
            continue
        if persona in vistos:
            continue
        vistos.add(persona)
        salen.append(c)
    return salen


def contestar(ig, c, conf, turno):
    """True si salió el privado. Si Instagram no lo deja (la persona no recibe mensajes, por ejemplo), contesta en
    público con el link de la bio. Si no sale ninguno de los dos, levanta el error y se reintenta en la próxima."""
    try:
        ig._req("POST", f"{ig.user_id}/messages", recipient=json.dumps({"comment_id": c["id"]}),
                message=json.dumps({"text": conf["privado"].strip()}, ensure_ascii=False))
        ok = True
    except ErrorInstagram as e:
        print("Un privado no salió:", re.sub(r"\d{6,}", "N", str(e))[:200])
        ok = False
    publicos = conf["publico"] if ok else [conf["publico_sin_privado"]]
    try:
        ig._req("POST", f"{c['id']}/replies", message=publicos[turno % len(publicos)])
    except ErrorInstagram as e:   # el catálogo ya salió: la respuesta pública es un extra
        print("Una respuesta pública no salió:", re.sub(r"\d{6,}", "N", str(e))[:200])
        if not ok:
            raise
    return ok


def avisar_permiso(estado, simular):
    if estado.get("aviso_permiso"):
        return
    texto = ("⚠️ <b>GolfCraft3D</b>: no puedo contestar los comentarios de Instagram porque al token le falta el permiso "
             "<code>instagram_business_manage_comments</code>. Pedile los pasos a Claude.")
    print(texto) if simular else telegram.enviar(texto)
    estado["aviso_permiso"] = ahora().isoformat(timespec="seconds")


def responder(simular=False, prueba=False):
    conf = ajustes()
    if not prueba and not conf.get("activo"):
        print("Respuesta a comentarios: apagada (config.yaml > respuesta_comentarios > activo)")
        return
    estado = cargar()
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    if not estado.get("desde"):   # no se contestan los comentarios de antes de encenderlo
        estado["desde"] = ahora().isoformat(timespec="seconds")
    desde = ahora() - timedelta(days=1) if prueba else datetime.fromisoformat(estado["desde"])
    salieron = fallaron = 0
    sin_permiso = False
    try:
        yo = ig.cuenta().get("username")
        lista = pendientes(list(comentarios(ig)), estado, conf["palabra_prueba"] if prueba else conf["palabra"], yo, desde)
        for c in lista[:TOPE]:
            if simular:
                salieron += 1
                continue
            try:
                ok = contestar(ig, c, conf, estado["enviados"])
            except ErrorInstagram as e:   # uno solo que falla no traba a los demás
                sin_permiso = sin_permiso or falta_permiso(e)
                continue
            estado["hechos"][codigo(c["id"])] = ahora().isoformat(timespec="seconds")
            estado["enviados"] += ok
            salieron, fallaron = salieron + ok, fallaron + (not ok)
            guardar(estado)
            time.sleep(3)
        if sin_permiso and not salieron:
            avisar_permiso(estado, simular)
        else:
            estado["aviso_permiso"] = None
    except ErrorInstagram as e:
        if not falta_permiso(e):
            raise
        avisar_permiso(estado, simular)
        print("Falta un permiso:", re.sub(r"\d{6,}", "N", str(e))[:300])
    if simular:
        print(f"Simulado: {salieron} para contestar")
        return
    guardar(estado)
    if salieron or fallaron:
        extra = f" A {fallaron} no se le pudo escribir por privado: quedó el link de la bio en el comentario." if fallaron else ""
        telegram.enviar(f"💬 <b>GolfCraft3D</b>: {salieron} pidieron el catálogo comentando y ya se lo mandé por privado.{extra}")
    print(f"Contestados: {salieron}; sin privado: {fallaron}")


def diagnostico():
    """Solo lee. Cantidades y errores, sin usuarios ni textos."""
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    try:
        medios = ig._req("GET", "me/media", fields="id,timestamp,comments_count", limit=60).get("data", [])
        for n, m in enumerate(medios):   # qué publicación tiene comentarios y cuántos deja leer la API
            if m.get("comments_count"):
                d = ig._req("GET", f"{m['id']}/comments", fields="id,text,timestamp,username,hidden,from,parent_id", limit=50)
                filas = d.get("data", [])
                clave = ajustes()["palabra_prueba"]
                print(f"publicación {n + 1} ({m['timestamp'][:10]}): cuenta {m['comments_count']}, deja leer {len(filas)}, "
                      f"con la palabra de prueba {sum(pide(c.get('text'), clave) for c in filas)}, respuesta {sorted(d)}")
        con_dato = sum("comments_count" in m for m in medios)
        print(f"{con_dato} publicaciones traen la cantidad de comentarios")
        if medios:   # se pregunta igual en una sin comentarios: si falta el permiso, acá salta el error
            print("lectura directa:", {k: len(v) if isinstance(v, list) else "..." for k, v in
                                       ig._req("GET", f"{medios[0]['id']}/comments", fields="id,timestamp").items()})
        dicen = sum(m.get("comments_count") or 0 for m in medios)
        leidos = [c for c, _ in comentarios(ig)]
        print(f"{len(medios)} publicaciones, {dicen} comentarios según Instagram, {len(leidos)} leídos, "
              f"{sum('username' in c for c in leidos)} con usuario, campos {sorted(set().union(*map(set, leidos))) if leidos else []}")
    except ErrorInstagram as e:
        print("No se pueden leer los comentarios:", re.sub(r"\d{6,}", "N", str(e))[:400])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["responder", "probar", "diagnostico"])
    p.add_argument("--simular", action="store_true")
    p.add_argument("--subir", action="store_true")
    a = p.parse_args()
    if a.accion == "diagnostico":
        return diagnostico()
    try:
        responder(a.simular, a.accion == "probar")
    finally:   # si algo corta a mitad, lo ya contestado queda anotado igual
        if a.subir and not a.simular and ESTADO.exists():
            subir()


if __name__ == "__main__":
    main()
