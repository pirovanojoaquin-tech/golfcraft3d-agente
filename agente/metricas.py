"""Medir: resultados de cada pieza publicada, de Mercado Libre y de la web (decisión del 17/12/2026, "El agente
aprende solo"; ver AGENTE.md > Aprendizaje automático). Corre todos los días en `negocio.yml`.

Guarda en `contenido/metricas.json` (repo público: **nada de datos personales**, solo números por pieza o producto):
- `piezas`: por cada post, reel e historia publicados (id del calendario):
  - de la API de Instagram (graph.instagram.com, mismo `IG_ACCESS_TOKEN`): alcance, me gusta, comentarios, guardados,
    compartidas, vistas y, en los reels, tiempo medio de reproducción y **retención** (tiempo medio / duración).
    Las métricas de insights necesitan el permiso `instagram_business_manage_insights`; sin él se guardan igual los
    me gusta y comentarios (campos básicos) y queda el pendiente en `permisos` (y una novedad para el dueño).
  - las etiquetas de la pieza (`agente/etiquetas.py`: plantilla, atmósfera, gancho, horario, Carpi, voz, música,
    producto, categoría, temporada, prueba A/B).
  Los posts y reels se miden durante 8 días (después quedan fijos, `final: true`); las historias solo se pueden
  medir mientras están en línea (24 h), por eso la rutina corre todos los días.
- `ml`: por producto (sumando sus avisos): visitas de 7 días, preguntas y ventas, de `contenido/ml-reporte.json`
  (lunes), una foto por fecha de reporte.
- `web`: clics en "Pedir por WhatsApp" por producto, y el `embudo` (visitas, visitas desde Instagram, productos
  abiertos, idas a Mercado Libre). La web (GitHub Pages, sin servidor) suma 1 a un contador público
  y anónimo (abacus.jasoncameron.dev: solo un número por clave, sin cookies ni datos del visitante) y acá se lee el
  total y la diferencia con el día anterior.

Uso:
    python -m agente.metricas medir [--simular]    # todo (lo corre negocio.yml)
    python -m agente.metricas probar               # solo prueba el token y el permiso de insights
    python -m agente.metricas ver                  # resumen por consola
"""
import argparse
import json
import os
import struct
import sys
import time
from datetime import datetime, timedelta

import requests

from . import calendario, etiquetas, novedades
from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "metricas.json"
API = "https://graph.instagram.com/v23.0"
CONTADOR = "https://abacus.jasoncameron.dev"
NAMESPACE = "golfcraft3d-web"          # mismo valor que `contador` en agente/plantillas/tienda.html
DIAS_MEDICION = 8
METRICAS = {
    "post": ["reach", "likes", "comments", "saved", "shares", "total_interactions", "views"],
    "reel": ["reach", "likes", "comments", "saved", "shares", "total_interactions", "views",
             "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"],
    "historia": ["reach", "replies", "shares", "total_interactions", "views"],
}
NOMBRES = {"reach": "alcance", "likes": "me_gusta", "comments": "comentarios", "saved": "guardados",
           "shares": "compartidas", "total_interactions": "interacciones", "views": "vistas", "replies": "respuestas",
           "ig_reels_avg_watch_time": "tiempo_medio_ms", "ig_reels_video_view_total_time": "tiempo_total_ms",
           "like_count": "me_gusta", "comments_count": "comentarios"}
PASOS_PERMISO = (
    "Para que el agente vea alcance, guardados, compartidas y retención de cada publicación falta un permiso del token "
    "de Instagram (instagram_business_manage_insights). Pasos (5 minutos, desde la compu):\n"
    "1. Entrá a developers.facebook.com → Mis apps → la app de GolfCraft3D.\n"
    "2. Casos de uso → «Administrar mensajes y contenido en Instagram» (API con inicio de sesión de Instagram) → "
    "Personalizar → Permisos: agregá instagram_business_manage_insights (junto a instagram_business_basic e "
    "instagram_business_content_publish que ya están).\n"
    "3. En «Configuración de la API con inicio de sesión de Instagram» → «Generar tokens de acceso», tocá Generar "
    "token en la cuenta @golfcraft3d y aceptá los permisos nuevos.\n"
    "4. Copiá el token y pegalo en GitHub: repo golfcraft3d-agente → Settings → Secrets and variables → Actions → "
    "IG_ACCESS_TOKEN → Update (reemplaza al anterior; el refresco automático lo sigue renovando).\n"
    "Con la app en modo desarrollo alcanza: tu propia cuenta no necesita revisión de Meta.")


def ahora():
    return datetime.now(novedades.ARG)


def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"actualizado": None, "permisos": {}, "piezas": {}, "ml": {}, "web": {}}


def guardar(d):
    d["actualizado"] = ahora().strftime("%Y-%m-%d %H:%M")
    ARCHIVO.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# ---------- Instagram ----------

def _get(ruta, token, **params):
    params["access_token"] = token
    r = requests.get(f"{API}/{ruta}", params=params, timeout=40)
    datos = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in datos:
        err = datos.get("error") or {}
        raise RuntimeError(f"{err.get('code')}: {err.get('message', r.status_code)}")
    return datos


def _sin_permiso(msg):
    m = str(msg).lower()
    return m.startswith(("10:", "200:", "190:")) or "permission" in m or "permiso" in m


def _valores(datos):
    out = {}
    for d in datos.get("data", []):
        v = d.get("values", [{}])[0].get("value") if d.get("values") else d.get("total_value", {}).get("value")
        if isinstance(v, (int, float)):
            out[NOMBRES.get(d["name"], d["name"])] = v
    return out


def insights(media_id, formato, token, no_soportadas):
    """Métricas de una pieza. Si la API rechaza una métrica para ese formato, la pide de a una y recuerda cuál no va."""
    lista = [m for m in METRICAS[formato] if m not in no_soportadas.get(formato, [])]
    try:
        return _valores(_get(f"{media_id}/insights", token, metric=",".join(lista)))
    except RuntimeError as e:
        if _sin_permiso(e):
            raise
    out = {}
    for m in lista:
        try:
            out.update(_valores(_get(f"{media_id}/insights", token, metric=m)))
        except RuntimeError as e:
            if _sin_permiso(e):
                raise
            no_soportadas.setdefault(formato, []).append(m)
    return out


def basicas(media_id, token):
    return {NOMBRES[k]: v for k, v in _get(media_id, token, fields="like_count,comments_count").items()
            if k in NOMBRES}


def duracion_mp4(ruta):
    """Duración en segundos leyendo el átomo mvhd (sin ffprobe)."""
    try:
        b = ruta.read_bytes()
        i = b.find(b"mvhd")
        if i < 0:
            return None
        ver = b[i + 4]
        if ver == 1:
            escala, dur = struct.unpack(">IQ", b[i + 24:i + 36])
        else:
            escala, dur = struct.unpack(">II", b[i + 16:i + 24])
        return round(dur / escala, 2) if escala else None
    except (OSError, struct.error, IndexError):
        return None


def probar(token=None):
    """Prueba el token y el permiso de insights con la última pieza publicada. Devuelve el dict de permisos."""
    token = token or os.environ.get("IG_ACCESS_TOKEN")
    p = {"probado": ahora().strftime("%Y-%m-%d %H:%M")}
    if not token:
        return dict(p, token=False, insights=None, detalle="No hay IG_ACCESS_TOKEN en este entorno")
    try:
        _get("me", token, fields="user_id,username")
        p["token"] = True
    except RuntimeError as e:
        return dict(p, token=False, insights=False, detalle=f"El token no funciona ({e})")
    pubs = [i for i in calendario.cargar() if i.get("ig_media_id") and i.get("tipo") in ("CAROUSEL", "IMAGE", "REEL")]
    if not pubs:
        return dict(p, insights=None, detalle="Todavía no hay publicaciones para probar")
    ult = max(pubs, key=lambda i: i.get("publicado_en") or "")
    try:
        _get(f"{ult['ig_media_id']}/insights", token, metric="reach")
        p.update(insights=True, detalle="El token tiene el permiso de insights")
    except RuntimeError as e:
        p.update(insights=not _sin_permiso(e), detalle=f"Insights: {e}"[:300])
    return p


def medir_instagram(d, token, simular=False):
    permisos = probar(token)
    antes = d.get("permisos", {})
    d["permisos"] = dict(antes, **permisos)
    if permisos.get("insights") is False and not antes.get("avisado_insights") and not simular:
        novedades.anotar("instagram", "🧠 Para aprender de Instagram me falta un permiso del token (insights). Mientras, "
                         "mido me gusta y comentarios. " + PASOS_PERMISO)
        d["permisos"]["avisado_insights"] = ahora().strftime("%Y-%m-%d")
    if permisos.get("insights") and antes.get("avisado_insights"):
        d["permisos"].pop("avisado_insights", None)
        if not simular:
            novedades.anotar("instagram", "🧠 Ya tengo el permiso de insights de Instagram: desde hoy mido alcance, "
                             "guardados, compartidas y retención de cada pieza.")
    if not permisos.get("token"):
        print(f"Instagram: {permisos.get('detalle')}")
        return 0
    no_sop = d.setdefault("no_soportadas", {})
    hoy = ahora()
    medidas = 0
    for i in calendario.cargar():
        if i.get("estado") != "publicado" or not i.get("ig_media_id"):
            continue
        e = etiquetas.deducir(i)
        formato = e["formato"]
        if formato not in METRICAS:
            continue
        pz = d["piezas"].setdefault(i["id"], {})
        pz.update({"tipo": i["tipo"], "fecha": i["fecha"], "hora": i["hora"], "etiquetas": e})
        if pz.get("final") and permisos.get("insights") and formato != "historia" and "alcance" not in pz.get("ig", {}):
            pz.pop("final")  # se midió sin el permiso de insights: ahora que está, se completa (alcance, guardados…)
        if pz.get("final"):
            continue
        try:
            pub = datetime.fromisoformat(i.get("publicado_en") or f"{i['fecha']}T{i['hora']}:00-03:00")
        except ValueError:
            continue
        edad_h = (hoy - pub).total_seconds() / 3600
        limite = 24 if formato == "historia" else DIAS_MEDICION * 24
        if edad_h > limite:
            if pz.get("ig") or formato == "historia":
                pz["final"] = True
            if formato == "historia" or pz.get("ig"):
                continue
        valores = {}
        try:
            if formato != "historia":
                valores.update(basicas(i["ig_media_id"], token))
            if permisos.get("insights"):
                valores.update(insights(i["ig_media_id"], formato, token, no_sop))
        except RuntimeError as e:
            pz["error"] = str(e)[:160]
            continue
        if formato == "reel" and valores.get("tiempo_medio_ms"):
            dur = duracion_mp4(RAIZ / i["imagenes"][0]) if i.get("imagenes") else None
            if dur:
                pz["duracion_s"] = dur
                valores["retencion"] = round(min(1.0, valores["tiempo_medio_ms"] / 1000 / dur), 3)
        if valores:
            pz["ig"] = valores
            pz["medido"] = hoy.strftime("%Y-%m-%d %H:%M")
            pz["edad_h"] = round(edad_h)
            pz.pop("error", None)
            if edad_h > limite:
                pz["final"] = True
            medidas += 1
        time.sleep(0.2)
    return medidas


# ---------- Mercado Libre ----------

def medir_ml(d):
    ruta = RAIZ / "contenido" / "ml-reporte.json"
    if not ruta.exists():
        return 0
    rep = json.loads(ruta.read_text(encoding="utf-8"))
    fecha = rep.get("fecha")
    if not fecha:
        return 0
    por = {}
    for a in rep.get("avisos", []):
        p = por.setdefault(a.get("producto") or "?", {"visitas_7d": 0, "preguntas": 0, "ventas": 0, "avisos": 0,
                                                         "categoria": etiquetas.categoria(a.get("producto"))})
        p["visitas_7d"] += a.get("visitas_7d") or 0
        p["preguntas"] += a.get("preguntas") or 0
        p["ventas"] += a.get("vendidos") or 0
        p["avisos"] += 1
    d.setdefault("ml", {})[fecha] = por
    for f in sorted(d["ml"])[:-12]:  # quedan 12 semanas
        del d["ml"][f]
    return len(por)


# ---------- Web (clics en WhatsApp) ----------

EMBUDO = ("visita", "visita-ig", "abre", "ml", "quedo", "catalogo")   # desde el 25/12/2026; los dos últimos, el 27/12


def leer_contador(k):
    """Valor de una clave (0 si nunca se tocó). El servicio deja 30 lecturas cada 10 s y después contesta un error: el
    26 y 27/12/2026 eso se anotó como 0 visitas cuando había 174. Ahora espera y reintenta; si no puede, falla."""
    for intento in range(4):
        time.sleep(.4 if not intento else 6)
        r = requests.get(f"{CONTADOR}/info/{NAMESPACE}/{k}", timeout=15)
        d = r.json() if r.ok else {}
        if "exists" in d:
            return max(d.get("value", 0), 0) if d["exists"] else 0
    raise RuntimeError(f"el contador no contestó por {k}")


def claves_web():
    return ["wa-general", "wa-combo"] + [f"wa-{p.name}"[:64] for p in sorted((RAIZ / "productos").iterdir())
                             if (p / "info.yaml").exists() and not p.name.startswith("_")]


def medir_web(d):
    w = d.setdefault("web", {})
    hoy = ahora().strftime("%Y-%m-%d")
    totales, fallas = {}, 0
    for k in claves_web():
        try:
            v = leer_contador(k)
            if v:
                totales[k[3:]] = v
        except Exception:
            fallas += 1
    if fallas > len(claves_web()) // 2:
        w["estado"] = f"No se pudo leer el contador ({hoy}); queda pendiente"
        return 0
    embudo = {}
    for k in EMBUDO:
        try:
            embudo[k] = leer_contador(k)
        except Exception:
            embudo[k] = (w.get("embudo") or {}).get(k, 0)
    w["embudo"] = embudo
    w.setdefault("embudo_dias", {})[hoy] = embudo
    previo = (w.get("dias") or {})
    ultimo = previo[max(previo)]["totales"] if previo else {}
    nuevos = {k: v - ultimo.get(k, 0) for k, v in totales.items() if v - ultimo.get(k, 0) > 0}
    w.update({"estado": "ok", "fuente": f"{CONTADOR} ({NAMESPACE})", "totales": totales,
              "total": sum(totales.values())})
    w.setdefault("dias", {})[hoy] = {"totales": totales, "nuevos": nuevos}
    for f in sorted(w["dias"])[:-90]:
        del w["dias"][f]
    return sum(nuevos.values())


def medir(simular=False):
    d = cargar()
    resumen = {}
    try:
        resumen["instagram"] = medir_instagram(d, os.environ.get("IG_ACCESS_TOKEN"), simular)
    except Exception as e:
        resumen["instagram"] = f"falla: {type(e).__name__}: {e}"
    try:
        resumen["ml"] = medir_ml(d)
    except Exception as e:
        resumen["ml"] = f"falla: {type(e).__name__}: {e}"
    try:
        resumen["web_clics_nuevos"] = medir_web(d)
    except Exception as e:
        resumen["web_clics_nuevos"] = f"falla: {type(e).__name__}: {e}"
    if not simular:
        guardar(d)
    print("Métricas:", json.dumps(resumen, ensure_ascii=False), "| permisos:",
          json.dumps({k: v for k, v in d.get("permisos", {}).items() if k != "probado"}, ensure_ascii=False))
    return resumen


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("medir")
    m.add_argument("--simular", action="store_true")
    sub.add_parser("probar")
    sub.add_parser("ver")
    a = ap.parse_args()
    if a.cmd == "medir":
        medir(a.simular)
    elif a.cmd == "probar":
        print(json.dumps(probar(), ensure_ascii=False, indent=2))
    else:
        d = cargar()
        con = [p for p in d["piezas"].values() if p.get("ig")]
        print(f"Actualizado: {d.get('actualizado')} · piezas con datos: {len(con)} de {len(d['piezas'])} · "
              f"permisos: {d.get('permisos')}")
        print(f"ML: reportes {sorted(d.get('ml', {}))} · web: {d.get('web', {}).get('total')} clics · "
              f"embudo {d.get('web', {}).get('embudo')}")


if __name__ == "__main__":
    sys.exit(main())
