"""Avisa por Telegram los mensajes directos de Instagram (corre cada hora en mensajes.yml).

- Mensaje nuevo de un cliente: aviso al instante (en la próxima corrida) con el usuario y el texto.
- Conversación sin responder hace más de 12 h (el último mensaje es del cliente): un recordatorio,
  y otro a las 48 h si sigue sin respuesta.
- Si a la app de Instagram le falta el permiso de mensajes, avisa una sola vez cómo arreglarlo.

El repo es público: en contenido/mensajes.json solo se guardan fechas y códigos (hash) de las
conversaciones, nunca usuarios ni textos. Esos van solamente al Telegram del dueño.

Uso:
    python -m agente.mensajes revisar [--simular]
    python -m agente.mensajes diagnostico

Variables de entorno: IG_ACCESS_TOKEN, TELEGRAM_BOT_TOKEN
"""
import argparse
import hashlib
import html
import json
import os
import subprocess
import time
from datetime import datetime, timedelta, timezone

from . import telegram
import yaml

from .calendario import RAIZ
from .instagram import ErrorInstagram, Instagram

ESTADO = RAIZ / "contenido" / "mensajes.json"
RECORDATORIOS_H = (12, 48)
PASADA = ("Te sigue una persona del equipo por acá", "pasé al equipo", "pasé tu pregunta", "pasé tu mensaje")   # frases de agente/vendedor.py: le toca al dueño
MARCA = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))["marca"]["nombre"]


def ahora():
    return datetime.now(timezone.utc)


def fecha(s):
    # la API devuelve "2026-11-08T17:53:00+0000"
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S%z")


def codigo(conv_id):
    return hashlib.sha256(conv_id.encode()).hexdigest()[:12]


def cargar():
    try:
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"visto_hasta": None, "recordados": {}, "aviso_permiso": None}


def guardar(estado):
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def subir(mensaje):
    rel = ESTADO.relative_to(RAIZ).as_posix()
    for intento in range(5):
        subprocess.run(["git", "add", rel], check=True)
        if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
            return
        subprocess.run(["git", "commit", "-q", "-m", mensaje], check=True)
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"]).returncode == 0:
            return
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"])
        time.sleep(3 * (intento + 1))


def es_automatico(texto):
    """Lo mandó el agente (respuesta en ausencia o el catálogo por comentar GOLF), no el dueño."""
    t = (texto or "").strip()
    return "asistente automático de GolfCraft3D" in t or t.endswith("— Carpi 🤖") or t.startswith("¡Hola! Soy Carpi 👋 Acá tenés el catálogo")


def conversaciones(ig):
    datos = ig._req("GET", "me/conversations", platform="instagram", limit=50,
                    fields="id,updated_time,messages.limit(10){id,created_time,from,message}")
    return datos.get("data", [])


def falta_permiso(e):
    t = str(e)
    return any(x in t for x in ("'code': 3,", "'code': 10,", "'code': 200,", "'code': 230,", "permission",
                                "Permission"))


def revisar(simular=False):
    estado = cargar()
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    try:
        yo = ig.cuenta()
        convs = conversaciones(ig)
    except ErrorInstagram as e:
        if not falta_permiso(e):
            raise
        if not estado.get("aviso_permiso"):
            texto = (f"⚠️ <b>{MARCA}</b>: no puedo leer los mensajes directos de Instagram porque al token le "
                     "falta el permiso de mensajes (<code>instagram_business_manage_messages</code>).\n"
                     "Arreglo: en developers.facebook.com → tu app → Instagram → permisos, agregá ese permiso, "
                     "generá un token nuevo y guardalo en el secreto IG_ACCESS_TOKEN del repo.")
            print(texto) if simular else telegram.enviar(texto)
            estado["aviso_permiso"] = ahora().isoformat(timespec="seconds")
            guardar(estado)
        print(f"Sin permiso de mensajes: {e}")
        return
    estado["aviso_permiso"] = None
    mio = {str(yo.get("user_id")), str(yo.get("id")), yo.get("username")}
    primera = estado.get("visto_hasta") is None
    desde = fecha(estado["visto_hasta"]) if not primera else ahora()
    tope = desde if not primera else datetime(2000, 1, 1, tzinfo=timezone.utc)  # último mensaje visto
    avisos = []

    for c in convs:
        # lo que contestó el agente no cuenta: si la persona sigue esperando al dueño, el recordatorio sale igual
        todos = sorted(c.get("messages", {}).get("data", []), key=lambda m: m["created_time"])
        msgs = [m for m in todos if not es_automatico(m.get("message"))]
        if not msgs:
            continue
        # lo que ya contestó el agente se lo avisó él mismo (agente/ausencia.py): no se repite acá
        atendido = max((m["created_time"] for m in todos if es_automatico(m.get("message"))), default="")
        # el agente contestó y espera a la persona; si se la pasó al dueño (o le quedó una duda), el recordatorio corre
        espera_a_la_persona = todos[-1] not in msgs and not any(x in todos[-1]["message"] for x in PASADA)
        de_cliente = [m for m in msgs if not ({str(m.get("from", {}).get("id")),
                                                m.get("from", {}).get("username")} & mio)]
        usuario = next((m["from"].get("username") for m in de_cliente if m.get("from")), "alguien")
        ultimo = msgs[-1]
        tope = max(tope, fecha(ultimo["created_time"]))

        # 1) mensajes nuevos desde la última revisión
        nuevos = [m for m in de_cliente if fecha(m["created_time"]) > desde and m["created_time"] > atendido]
        if nuevos and not primera:
            textos = "\n".join(f"• {html.escape(m.get('message') or '(foto, audio o sticker)')}" for m in nuevos)
            avisos.append(f"🟣 <b>MENSAJE DE IG</b> de <b>@{html.escape(usuario)}</b>:\n"
                          f"{textos}\n\nRespondé desde la app de Instagram.")

        # 2) conversación sin respuesta (el último mensaje es del cliente)
        k = codigo(c["id"])
        if ultimo in de_cliente and not espera_a_la_persona:
            horas = (ahora() - fecha(ultimo["created_time"])).total_seconds() / 3600
            ya = estado["recordados"].get(k, {})
            if ya.get("mensaje") != ultimo["created_time"]:
                ya = {"mensaje": ultimo["created_time"], "veces": 0}
            debidos = sum(1 for h in RECORDATORIOS_H if horas >= h)
            viejo = primera and horas > 24 * 60  # en la primera corrida, solo lo de los últimos 60 días
            if debidos > ya["veces"] and not (nuevos and not primera) and not viejo:
                dias = int(horas // 24)
                hace = f"{dias} días" if dias >= 2 else f"{int(horas)} horas"
                texto = html.escape((ultimo.get("message") or "(foto, audio o sticker)")[:300])
                avisos.append(f"⏰ <b>{MARCA}</b> — <b>@{html.escape(usuario)}</b> espera respuesta en Instagram "
                              f"hace {hace}:\n• {texto}")
                ya["veces"] = len(RECORDATORIOS_H) if primera else debidos
            elif primera or nuevos:
                ya["veces"] = max(ya["veces"], debidos)
            estado["recordados"][k] = ya
        else:
            estado["recordados"].pop(k, None)

    for a in avisos:
        print(a) if simular else telegram.enviar(a)
    estado["visto_hasta"] = tope.isoformat(timespec="seconds")
    guardar(estado)
    print(f"{len(convs)} conversaciones revisadas, {len(avisos)} avisos")


def diagnostico():
    """Muestra qué devuelve la API (solo cantidades y errores, sin usuarios ni textos)."""
    ig = Instagram(os.environ["IG_ACCESS_TOKEN"])
    yo = ig.cuenta()
    print("cuenta:", {k: yo.get(k) for k in ("account_type", "media_count")}, "id==user_id:", yo.get("id") == yo.get("user_id"))
    for ruta in ("me/conversations", f"{yo.get('user_id')}/conversations", f"{yo.get('id')}/conversations"):
        for extra in ({"platform": "instagram"}, {}):
            try:
                d = ig._req("GET", ruta, **extra)
                print(ruta.split("/")[0][:2], extra, "->", len(d.get("data", [])), "conversaciones", list(d))
            except ErrorInstagram as e:
                print(ruta.split("/")[0][:2], extra, "-> error", str(e).split("->", 1)[-1][:300])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["revisar", "diagnostico"])
    p.add_argument("--simular", action="store_true")
    p.add_argument("--subir", action="store_true", help="guarda contenido/mensajes.json en GitHub")
    a = p.parse_args()
    if a.accion == "diagnostico":
        return diagnostico()
    revisar(a.simular)
    if a.subir and not a.simular:
        subir("Mensajes de Instagram revisados")


if __name__ == "__main__":
    main()
