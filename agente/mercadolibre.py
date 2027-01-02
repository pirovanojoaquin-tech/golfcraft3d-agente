"""Mercado Libre: propone, publica y vigila las ventas (corre en GitHub Actions, workflow mercadolibre.yml).

Uso:
    python -m agente.mercadolibre pendientes            # productos ya publicados en Instagram que faltan en ML -> proponer
    python -m agente.mercadolibre proponer <slug>       # calcula el pack que conviene y genera las fotos
    python -m agente.mercadolibre avisar <slug> --sha X # manda la propuesta por Telegram y la anota en la planilla
    python -m agente.mercadolibre aprobaciones          # lee "ML SI 4" / "ML NO 4" de Telegram y lanza la publicación
    python -m agente.mercadolibre publicar <slug>       # valida y publica el aviso aprobado
    python -m agente.mercadolibre evento <topic> <recurso>  # notificación de ML (venta, pregunta, aviso, reclamo)
    python -m agente.mercadolibre revisar               # cada hora: renueva el permiso y repasa ventas y preguntas
    python -m agente.mercadolibre autorizar <code>      # primera vez: canjea el código de autorización

Secretos (variables de entorno): ML_APP_ID, ML_CLIENT_SECRET, ML_REFRESH_TOKEN, ML_ACCESS_TOKEN,
DRIVE_WEBAPP_URL (planilla y redirect de la autorización), TELEGRAM_BOT_TOKEN, GH_TOKEN (para guardar secretos
y lanzar workflows).

IMPORTANTE: el repo es público. Nada de datos de compradores (nombres, direcciones, mensajes) se imprime en
los logs ni se guarda en el repo: van solo a la planilla privada de Drive y a Telegram.
"""
import argparse
import hashlib
import html
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

import requests
import yaml

from . import calendario, credito, novedades, preguntas_ml, telegram, vacaciones
from .calendario import RAIZ

CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
CFG = CONFIG["mercadolibre"]
API = "https://api.mercadolibre.com"
ESTADO = RAIZ / "contenido" / "mercadolibre.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "pirovanojoaquin-tech/golfcraft3d-agente")
ARG = timezone(timedelta(hours=-3))
GTIN_SIN_CODIGO, GTIN_PACK = "17055160", "17055159"
ENVIO_ESTIMADO = set()  # packs cuyo envío no se pudo cotizar (falta activar Mercado Envíos)


class ErrorML(Exception):
    def __init__(self, mensaje, causas=()):
        super().__init__(mensaje)
        self.causas = list(causas)


PUNTAJE_MINIMO = 75  # regla del dueño (28/12/2026): toda publicación con buen puntaje


class SinEnvio(ErrorML):
    """El aviso quedaría sin Mercado Envíos: no se publica (pedido del dueño, 27/12/2026)."""


# ---------- estado (solo datos de publicaciones) ----------

def cargar():
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"user_id": None, "siguiente": 1, "productos": {}}


def guardar(estado):
    ESTADO.write_text(json.dumps(estado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- avisos por Telegram ya mandados ----------
# Antes "ya avisé" lo decía la planilla de Google. Si la planilla fallaba, la revisión de cada hora se callaba y una
# pregunta quedó 2 días sin respuesta (23/12/2026). Ahora la memoria está acá, con el número resumido (repo público).

def _clave_aviso(tipo, numero):
    return hashlib.sha256(f"{tipo}:{numero}".encode()).hexdigest()[:14]


def avisado(tipo, numero):
    """{"ts": último aviso, "n": cuántos} o None si nunca se avisó."""
    return (cargar().get("avisados") or {}).get(_clave_aviso(tipo, numero))


def marcar_avisado(tipo, numero):
    estado = cargar()
    lista = estado.setdefault("avisados", {})
    clave = _clave_aviso(tipo, numero)
    lista[clave] = {"ts": int(time.time()), "n": (lista.get(clave) or {}).get("n", 0) + 1}
    estado["avisados"] = dict(sorted(lista.items(), key=lambda x: -x[1]["ts"])[:300])
    guardar(estado)


def _git(*args, check=True):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check).stdout


def subir(mensaje, rutas=()):
    """Guarda el estado en el repo sin chocar con otros workflows que corren a la vez.

    Toma lo último de GitHub, le aplica solo los productos que cambió esta corrida y reintenta si alguien
    subió algo justo antes. Devuelve el commit (para armar links a las fotos).
    """
    vacio = {"user_id": None, "siguiente": 1, "productos": {}}
    rel = ESTADO.relative_to(RAIZ).as_posix()

    def leer(ref):
        try:
            return json.loads(_git("show", f"{ref}:{rel}"))
        except (subprocess.CalledProcessError, ValueError):
            return dict(vacio)

    base, mio = leer("HEAD"), cargar()
    cambiados = {s for s in set(base["productos"]) | set(mio["productos"])
                 if base["productos"].get(s) != mio["productos"].get(s)}
    for intento in range(6):
        _git("fetch", "-q", "origin", "main")
        suyo = leer("origin/main")
        for s in cambiados:
            if s in mio["productos"]:
                suyo["productos"][s] = mio["productos"][s]
            else:
                suyo["productos"].pop(s, None)
        if mio.get("user_id") != base.get("user_id"):
            suyo["user_id"] = mio.get("user_id")
        for clave, v in (mio.get("avisados") or {}).items():  # se suman los avisos de las dos corridas
            otro = suyo.setdefault("avisados", {}).get(clave)
            if not otro or otro["ts"] < v["ts"]:
                suyo["avisados"][clave] = v
        if mio.get("pedidos"):  # sin esto, un pedido a medida ya publicado se podría publicar dos veces
            suyo["pedidos"] = {**(suyo.get("pedidos") or {}), **mio["pedidos"]}
        suyo["siguiente"] = max(suyo.get("siguiente", 1), mio.get("siguiente", 1))
        _git("reset", "-q", "--mixed", "origin/main")
        novedades.fusionar("origin/main")  # no pisar las novedades que anotaron otros workflows
        guardar(suyo)
        extra = [novedades.ARCHIVO.relative_to(RAIZ).as_posix()] if novedades.ARCHIVO.exists() else []
        _git("add", "-A", rel, *extra, *[r for r in rutas if (RAIZ / r).exists()])
        if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
            return _git("rev-parse", "HEAD").strip()
        _git("commit", "-q", "-m", mensaje)
        if subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], capture_output=True).returncode == 0:
            return _git("rev-parse", "HEAD").strip()
        time.sleep(3 * (intento + 1))
    raise ErrorML("No se pudo guardar el estado en GitHub después de 6 intentos")


def fallo(slug):
    """Marca una propuesta fallida: se reintenta sola más tarde (hasta 3 veces)."""
    estado = cargar()
    p = estado["productos"].get(slug, {})
    if p.get("estado") in (None, "preparando", "error"):
        estado["productos"][slug] = {**p, "estado": "error", "intentos": p.get("intentos", 0) + 1,
                                     "desde": int(time.time())}
        guardar(estado)


def rechazar(slug):
    estado = cargar()
    if slug in estado["productos"]:
        estado["productos"][slug]["estado"] = "rechazado"
        guardar(estado)


def info_producto(slug):
    return yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8"))


# ---------- credenciales ----------

def _guardar_secreto(nombre, valor):
    r = subprocess.run(["gh", "secret", "set", nombre, "--body", valor, "--repo", REPO],
                       capture_output=True, text=True)
    if r.returncode:
        raise ErrorML(f"No se pudo guardar el secreto {nombre} (revisá GH_PAT)")


def app_id():
    """El App ID no es secreto (va en el link de autorización): está en config.yaml o en el secreto ML_APP_ID."""
    return os.environ.get("ML_APP_ID") or str(CFG.get("app_id") or "")


def _oauth(guardar_tokens=True, **datos):
    r = requests.post(f"{API}/oauth/token", data={"client_id": app_id(),
                                                 "client_secret": os.environ["ML_CLIENT_SECRET"], **datos}, timeout=60)
    if r.status_code != 200:
        raise ErrorML(f"oauth {datos['grant_type']} -> {r.status_code}: {r.json().get('message', '')}")
    t = r.json()
    if "refresh_token" not in t:
        # diagnóstico (sin claves): qué scopes dio ML y cuáles tiene registrados la app
        print(f"scope del token: {t.get('scope')!r}")
        app = requests.get(f"{API}/applications/{app_id()}", timeout=60,
                           headers={"Authorization": f"Bearer {t['access_token']}"})
        if app.status_code == 200:
            datos_app = app.json()
            print(f"scopes de la app: {datos_app.get('scopes')!r}")
            print("campos de la app:", sorted(datos_app))
        else:
            print(f"GET applications -> {app.status_code}")
        if datos["grant_type"] == "authorization_code" and t.get("user_id"):
            # ML reusó una autorización vieja sin offline_access: la revocamos para que la próxima vez
            # muestre la pantalla de permisos completa
            rev = requests.delete(f"{API}/users/{t['user_id']}/applications/{app_id()}",
                                  headers={"Authorization": f"Bearer {t['access_token']}"}, timeout=60)
            print(f"revocar autorización -> {rev.status_code} {rev.text[:150]}")
            link_autorizacion("Casi: Mercado Libre usó la autorización vieja (sin acceso offline). Ya la borré. "
                              "Tocá este link <b>una vez más</b> y aceptá todos los permisos:")
        else:
            telegram.enviar("⚠️ <b>Falta un permiso en la app de Mercado Libre</b>: activá <b>offline access</b> "
                            "(acceso sin conexión) en la configuración de la app y volvé a autorizar.")
        raise ErrorML("La app de ML no tiene el permiso offline_access: no devolvió refresh_token")
    if os.environ.get("GITHUB_ACTIONS"):  # que nunca aparezcan en los logs públicos
        print(f"::add-mask::{t['access_token']}")
        print(f"::add-mask::{t['refresh_token']}")
    if guardar_tokens:
        _guardar_tokens(t)
    return t


def _guardar_tokens(t):
    # el refresh token es de un solo uso: se guarda el nuevo enseguida
    _guardar_secreto("ML_REFRESH_TOKEN", t["refresh_token"])
    _guardar_secreto("ML_ACCESS_TOKEN", f"{t['access_token']}|{int(time.time()) + t['expires_in']}")
    os.environ["ML_REFRESH_TOKEN"] = t["refresh_token"]
    os.environ["ML_ACCESS_TOKEN"] = f"{t['access_token']}|{int(time.time()) + t['expires_in']}"


def autorizar(codigo):
    """Conecta la cuenta de ML del dueño. Seguridad (21/12/2026): si ya hay una cuenta conectada, solo se acepta
    esa misma (o la de ML_USER_ID): así nadie puede "colgar" su propia cuenta mandando un código al Apps Script."""
    estado = cargar()
    esperado = os.environ.get("ML_USER_ID") or estado.get("user_id")
    t = _oauth(guardar_tokens=False, grant_type="authorization_code", code=codigo,
               redirect_uri=os.environ["DRIVE_WEBAPP_URL"])
    if esperado and str(t.get("user_id")) != str(esperado):
        telegram.enviar("🚨 <b>Alguien intentó conectar OTRA cuenta de Mercado Libre</b> al agente. Lo bloqueé y "
                        "sigue conectada la tuya. Si no fuiste vos, avisale a Claude para revisar el Apps Script.")
        raise ErrorML("autorización rechazada: la cuenta no es la del dueño")
    _guardar_tokens(t)
    estado["user_id"] = t["user_id"]
    guardar(estado)
    yo = api("GET", "/users/me")
    telegram.enviar(f"✅ <b>Mercado Libre conectado</b> con la cuenta <b>{yo.get('nickname', '')}</b>.\n"
                    "Desde ahora, cada producto nuevo que salga en Instagram te lo propongo para ML por acá.")


def link_autorizacion(texto=None):
    """Manda por Telegram el link para que el dueño autorice la app (la URL de vuelta es el Apps Script)."""
    from urllib.parse import urlencode
    url = "https://auth.mercadolibre.com.ar/authorization?" + urlencode(
        {"response_type": "code", "client_id": app_id(), "redirect_uri": os.environ["DRIVE_WEBAPP_URL"],
         "scope": "offline_access read write"})
    texto = texto or ("Tocá este link (con tu cuenta de vendedor abierta), aceptá con <b>Permitir</b> "
                      "y en un minuto te confirmo por acá:")
    telegram.enviar(f"🔗 <b>Conectar Mercado Libre</b>\n{texto}\n<a href=\"{url}\">Autorizar GolfCraft3D Agente</a>")
    print("link enviado por Telegram")


def token(margen=1800):
    """Access token vigente; lo renueva si vence en menos de `margen` segundos."""
    actual = os.environ.get("ML_ACCESS_TOKEN", "")
    if "|" in actual:
        tok, vence = actual.rsplit("|", 1)
        if int(vence) - time.time() > margen:
            return tok
    return _oauth(grant_type="refresh_token", refresh_token=os.environ["ML_REFRESH_TOKEN"])["access_token"]


def api(metodo, ruta, auth=True, **kw):
    cab = {"Authorization": f"Bearer {token()}"} if auth else {}
    for espera in (5, 20, None):
        r = requests.request(metodo, API + ruta, headers=cab, timeout=60, **kw)
        # solo lecturas: ML a veces devuelve por un rato 429, 5xx o un 403 con una página web en vez de datos
        pasajero = r.status_code == 429 or r.status_code >= 500 or (r.status_code == 403 and "html" in r.text[:200].lower())
        if metodo != "GET" or not pasajero or espera is None:
            break
        time.sleep(espera)
    if r.status_code >= 400:
        d = {}
        try:
            d = r.json()
            # cada causa con su tipo (error/warning) y código: ML mezcla advertencias con el error que bloquea
            causas = "; ".join(f"{c.get('message', '')} [{c.get('type', '?')} {c.get('code', '')}]"
                               for c in (d.get("cause") if isinstance(d.get("cause"), list) else []) if isinstance(c, dict))
            msg = d.get("message", "") + (f" ({causas})" if causas else "")
        except ValueError:
            msg = r.text[:200]
        if os.environ.get("ML_DEBUG"):
            print("respuesta de ML:", r.text[:1500])
        causas = [c for c in d["cause"] if isinstance(c, dict)] if isinstance(d, dict) and isinstance(d.get("cause"), list) else []
        raise ErrorML(f"{metodo} {ruta.split('?')[0]} -> {r.status_code}: {msg}", causas)
    return r.json() if r.content else {}


# ---------- planilla de Drive (vía el Apps Script) ----------

COLUMNAS = {
    "Publicaciones": ["Código", "Producto", "Pack", "Precio", "Comisión ML", "Envío a cargo", "Filamento",
                      "Ganancia", "Categoría", "Estado", "Link", "Actualizado"],
    "Ventas": ["Orden", "Fecha", "Producto", "Unidades", "Color", "Cobrado", "Comisión ML", "Ganancia aprox.",
               "Comprador", "Despachar antes de", "Estado"],
    "Preguntas": ["Id", "Fecha", "Producto", "Pregunta", "Estado"],
}


def planilla(pestania, clave, fila):
    """Agrega o actualiza la fila con esa clave. Devuelve True si la fila es nueva (None si falló)."""
    url = os.environ.get("DRIVE_WEBAPP_URL")
    if not url:
        return None
    try:
        r = requests.post(url, json={"accion": "planilla", "pestania": pestania, "columnas": COLUMNAS[pestania],
                                     "clave": str(clave), "fila": fila,
                                     "secreto": os.environ.get("DRIVE_SECRETO", "")}, timeout=90)
        d = r.json()
        if not d.get("ok"):
            print(f"Planilla: {d.get('error')}")
            return None
        return d.get("nuevo")
    except (requests.RequestException, ValueError) as e:
        print(f"Planilla no disponible: {type(e).__name__}")
        return None


# ---------- cálculo del pack ----------

def redondear(x, paso=100):
    return int(math.ceil(x / paso) * paso)


def plata(x):
    return "$" + f"{round(x):,}".replace(",", ".")


def costo_filamento(info):
    prod = CONFIG["produccion"]
    # `costo_extra_unidad`: lo que se compra para cada unidad (el herraje del llavero)
    return info["gramos"] * prod.get("costo_kg_filamento", prod["precio_kg_filamento"]) / 1000 + (info.get("costo_extra_unidad") or 0)


def dimensiones(info, n):
    """Paquete para el envío: 'LxAxH,gramos' en cm (unidades apiladas + embalaje)."""
    # `paquete_mm` (22/12/2026): packs y productos que viajan desarmados; `medidas_mm` es el conjunto armado de la foto
    m = info.get("paquete_mm") or info.get("medidas_mm") or {"largo": 100, "ancho": 60, "alto": 30}
    lados = [math.ceil((m["largo"] + 20) / 10), math.ceil((m["ancho"] + 20) / 10),
             math.ceil((m["alto"] * n + 20) / 10)]
    return f"{lados[0]}x{lados[1]}x{lados[2]},{math.ceil(info['gramos'] * n + CFG['embalaje_g'])}"


def comision(precio, categoria):
    datos = api("GET", f"/sites/{CFG['sitio']}/listing_prices", params={
        "price": precio, "listing_type_id": CFG["tipo_publicacion"], "category_id": categoria})
    if isinstance(datos, list):
        datos = datos[0]
    # `sale_fee_amount` ya trae el cargo fijo de los productos de menos de $33.000: es lo que ML cobró en las ventas reales
    # (27/12/2026; antes se sumaba dos veces y la ganancia salía más baja que la verdadera)
    return datos.get("sale_fee_amount", 0)


def a_convenir(info):
    """info.yaml > ml_envio: a_convenir — para categorías sin Mercado Envíos (ej: Golf > Otros)."""
    return info.get("ml_envio") == "a_convenir"


def cotizar_envio(precio, dims, user_id):
    """Lo que paga el vendedor por el envío gratis de un aviso de ese precio. Hay que mandar `item_price`: sin eso ML
    responde $0 (27/12/2026: 13 avisos se calcularon con el envío en cero)."""
    d = api("GET", f"/users/{user_id}/shipping_options/free", params={
        "dimensions": dims, "item_price": precio, "listing_type_id": CFG["tipo_publicacion"], "mode": "me2",
        "condition": "new", "verbose": "true"})
    return (d.get("coverage") or {}).get("all_country", {}).get("list_cost") or 0


def envio_a_cargo(precio, info, n, user_id, siempre=False):
    if (precio < CFG["umbral_envio_gratis"] and not siempre) or a_convenir(info):
        return 0  # lo paga el comprador
    try:
        costo = cotizar_envio(precio, dimensiones(info, n), user_id)
        if costo:
            return costo
        motivo = "ML respondió $0"
    except ErrorML as e:
        motivo = e
    # si ML no cotiza, un estimado: nunca $0, porque el envío gratis lo paga el dueño
    print(f"Envío no cotizado ({motivo}); se usa el estimado de config.yaml")
    ENVIO_ESTIMADO.add(n)
    return CFG.get("envio_estimado", 9000)


def con_envio_sumado(precio, cat, info, n, user_id, siempre=False):
    """(precio final, comisión, envío a cargo). Cuando el envío gratis lo paga el dueño, se suma al precio para que le
    quede lo mismo que sin envío (pedido del dueño, 27/12/2026). `siempre`: también por debajo del umbral, donde el envío
    gratis es opcional."""
    com, env = comision(precio, cat), envio_a_cargo(precio, info, n, user_id, siempre)
    neto = precio - com
    final = precio
    for _ in range(5):  # al subir el precio suben un poco la comisión y, a veces, el envío
        falta = neto - (final - com - env)
        if falta <= 0:
            break
        final = redondear(final + falta / (1 - com / final))
        com, env = comision(final, cat), envio_a_cargo(final, info, n, user_id, siempre)
    return final, com, env


def categoria(info):
    if info.get("ml_categoria"):
        cat = info["ml_categoria"]
    else:
        cat = CFG["categoria_defecto"]
        candidatos = api("GET", f"/sites/{CFG['sitio']}/domain_discovery/search", auth=False,
                         params={"q": f"{info['nombre']} golf", "limit": 5})
        for c in candidatos:
            ruta = [p["id"] for p in api("GET", f"/categories/{c['category_id']}", auth=False)["path_from_root"]]
            if CFG["categoria_golf"] in ruta:
                cat = c["category_id"]
                break
    datos = api("GET", f"/categories/{cat}", auth=False)
    return cat, " > ".join(p["name"] for p in datos["path_from_root"][1:])


def referencia_mercado(info):
    """Mediana de precios de avisos parecidos (solo como referencia para el dueño)."""
    try:
        res = api("GET", f"/sites/{CFG['sitio']}/search", params={"q": f"{info['nombre']} golf", "limit": 20})
        precios = [r["price"] for r in res.get("results", []) if r.get("price")]
        return statistics.median(precios) if len(precios) >= 3 else None
    except ErrorML:
        return None


def calcular(info, user_id):
    cat, cat_nombre = categoria(info)
    unidad = max(info["precio"] * CFG["multiplicador_precio"], CFG.get("precio_minimo_unidad", 0))
    filas = []
    for n in CFG["packs"]:
        precio = redondear(unidad * n * (1 - CFG["descuento_pack"].get(n, 0)))
        base = precio
        precio, com, env = con_envio_sumado(base, cat, info, n, user_id)
        if n in (info.get("ml_precios_fijos") or {}):   # precio puesto a mano por el dueño: no pasa por la fórmula
            precio = base = info["ml_precios_fijos"][n]
            com, env = comision(precio, cat), envio_a_cargo(precio, info, n, user_id)
        fil = costo_filamento(info) * n
        filas.append({"pack": n, "precio": precio, "comision": round(com), "envio": round(env), "envio_sumado": precio - base,
                      "filamento": round(fil), "ganancia": round(precio - com - env - fil)})
    ok = [f for f in filas if f["ganancia"] >= CFG["ganancia_minima"]]
    return {"categoria": cat, "categoria_nombre": cat_nombre, "filas": filas,
            "elegido": ok[0] if ok else None, "referencia": referencia_mercado(info)}


# ---------- propuesta ----------

def pendientes():
    """Productos que ya salieron en un post de Instagram y todavía no se propusieron en ML.

    Lo corre el publicador de Instagram: lanza de a UNA propuesta por vez y no escribe nada (así nunca puede
    trabar una publicación). Si hay un workflow de ML en curso, espera a la próxima corrida. Las propuestas
    que fallaron se reintentan a las 6 horas, hasta 3 veces.
    """
    estado = cargar()
    if not CFG["activo"] or not estado.get("user_id"):
        print("Mercado Libre todavía no está conectado (o está apagado en config.yaml)")
        return
    en_curso = json.loads(subprocess.run(
        ["gh", "run", "list", "--workflow", "mercadolibre.yml", "--repo", REPO, "--limit", "10", "--json", "status"],
        capture_output=True, text=True, check=True).stdout)
    if any(r["status"] in ("queued", "in_progress", "waiting", "pending", "requested") for r in en_curso):
        print("Hay un workflow de Mercado Libre en curso; la próxima propuesta sale en la siguiente corrida")
        return
    ahora = time.time()
    publicados = {i["producto"] for i in calendario.cargar()
                  if i["estado"] == "publicado" and i["tipo"] != "STORY" and i.get("producto")}
    reintentar = {s for s, p in estado["productos"].items()
                  if p.get("estado") in ("error", "preparando") and p.get("intentos", 0) < 3
                  and ahora - p.get("desde", 0) > 6 * 3600}
    candidatos = sorted((publicados - set(estado["productos"])) | reintentar)
    candidatos = [s for s in candidatos if (RAIZ / "productos" / s / "info.yaml").exists()
                  and not info_producto(s).get("descartado") and not info_producto(s).get("sin_ml")]
    if not candidatos:
        print("Nada nuevo para proponer")
        return
    subprocess.run(["gh", "workflow", "run", "mercadolibre.yml", "--repo", REPO, "--ref", "main",
                    "-f", "accion=proponer", "-f", f"producto={candidatos[0]}"], check=True)
    print(f"{candidatos[0]}: propuesta en preparación ({len(candidatos) - 1} más en cola)")


def proponer(slug):
    from . import fotos_ml
    estado = cargar()
    info = info_producto(slug)
    calc = calcular(info, estado["user_id"])
    pack = (calc["elegido"] or calc["filas"][-1])["pack"]
    fotos_ml.generar(slug, pack)
    p = estado["productos"].get(slug, {})
    p.update({"codigo": p.get("codigo") or estado["siguiente"], "estado": "propuesto" if calc["elegido"] else "no_conviene",
              "pack": pack, "categoria": calc["categoria"], "categoria_nombre": calc["categoria_nombre"],
              "calculo": calc["filas"], "referencia": calc["referencia"],
              "envio_estimado": sorted(ENVIO_ESTIMADO),
              "fecha": datetime.now(ARG).strftime("%Y-%m-%d")})
    if p["codigo"] == estado["siguiente"]:
        estado["siguiente"] += 1
    estado["productos"][slug] = p
    guardar(estado)
    print(f"{slug}: pack x{pack} ({p['estado']})")


def url_foto(slug, nombre, sha, carpeta="ml"):
    return f"https://raw.githubusercontent.com/{REPO}/{sha}/productos/{slug}/fotos/{carpeta}/{nombre}"


def avisar(slug, sha):
    estado = cargar()
    p = estado["productos"][slug]
    if CFG.get("auto_publicar"):
        # pedido del dueño (9/12/2026): los agentes publican solos; Telegram solo para fallas y ventas
        p["sha_fotos"] = sha
        guardar(estado)
        if p["estado"] == "propuesto":
            publicar(slug)
        else:
            rechazar(slug)
            print(f"{slug}: no deja la ganancia mínima, no se publica")
        return
    info = info_producto(slug)
    f = next(x for x in p["calculo"] if x["pack"] == p["pack"])
    envio = plata(f["envio"]) if f["envio"] else "$0 (lo paga el comprador)"
    if f["pack"] in p.get("envio_estimado", []):
        envio += " (estimado: activá Mercado Envíos para el valor real)"
    otras = "\n".join(f"• x{x['pack']}: {plata(x['precio'])} → te quedan {plata(x['ganancia'])}"
                      for x in p["calculo"] if x["pack"] != p["pack"])
    ref = f" (avisos parecidos en ML: ~{plata(p['referencia'])})" if p.get("referencia") else ""
    if p["estado"] == "propuesto":
        cabeza = f"🛒 <b>Mercado Libre · propuesta #{p['codigo']}</b>"
        pie = f"Respondé <b>ML SI {p['codigo']}</b> para publicarlo o <b>ML NO {p['codigo']}</b>."
    else:
        cabeza = f"⚠️ <b>Mercado Libre · #{p['codigo']}: no llega a la ganancia mínima</b>"
        pie = (f"Ni el pack más grande deja {plata(CFG['ganancia_minima'])}. Si igual lo querés publicar en x{p['pack']}, "
               f"respondé <b>ML SI {p['codigo']}</b>; si no, <b>ML NO {p['codigo']}</b>.")
    texto = (f"{cabeza}\n<b>{info['nombre']}</b> · pack x{p['pack']}\n"
             f"Categoría: {p['categoria_nombre']}\n\n"
             f"Precio: <b>{plata(f['precio'])}</b>{ref}\n"
             f"Comisión + cargo fijo ML: −{plata(f['comision'])}\n"
             f"Envío a tu cargo: {envio}\n"
             f"Filamento: −{plata(f['filamento'])}\n"
             f"<b>Te queda: {plata(f['ganancia'])} por venta</b>\n\n"
             f"Otras opciones:\n{otras}\n\n{pie}")
    fotos = [url_foto(slug, n, sha) for n in ("1-portada.jpg", "6-medidas.jpg", "7-colores.jpg")
             if (RAIZ / "productos" / slug / "fotos" / "ml" / n).exists()]
    telegram.enviar(texto, fotos)
    p["sha_fotos"] = sha
    guardar(estado)
    planilla("Publicaciones", p["codigo"], fila_publicacion(slug, p, f))


def fila_publicacion(slug, p, f):
    return {"Código": p["codigo"], "Producto": info_producto(slug)["nombre"], "Pack": f"x{f['pack']}",
            "Precio": f["precio"], "Comisión ML": f["comision"], "Envío a cargo": f["envio"],
            "Filamento": f["filamento"], "Ganancia": f["ganancia"], "Categoría": p["categoria_nombre"],
            "Estado": p["estado"], "Link": p.get("link", ""), "Actualizado": datetime.now(ARG).strftime("%Y-%m-%d %H:%M")}


def aprobaciones():
    """Lee 'ML SI 4, 5' / 'ML NO 4' en los mensajes de Telegram y lanza la publicación."""
    estado, tg = cargar(), telegram.cargar()
    por_codigo = {p.get("codigo"): s for s, p in estado["productos"].items()}
    for m in tg["mensajes"]:
        # acepta "ML SI 3", "SI ML 3", "si ml3", "ML NO 2, 4"
        r = re.match(r"\s*(?:ML\s*(SI|SÍ|NO)|(SI|SÍ|NO)\s*ML)\s*([\d,\sy]+)$", m["texto"], re.I)
        if m["procesado"] or not r:
            continue
        si = (r.group(1) or r.group(2)).upper() != "NO"
        for codigo in map(int, re.findall(r"\d+", r.group(3))):
            slug = por_codigo.get(codigo)
            if not slug or estado["productos"][slug]["estado"] not in ("propuesto", "no_conviene", "error"):
                continue
            accion = "publicar" if si else "rechazar"
            subprocess.run(["gh", "workflow", "run", "mercadolibre.yml", "--repo", REPO, "--ref", "main",
                            "-f", f"accion={accion}", "-f", f"producto={slug}"], check=True)
            print(f"#{codigo} {slug}: {accion}")
        m["procesado"] = True
    telegram.guardar(tg)


# ---------- publicación ----------

def titulo(info, n):
    base = info.get("ml_titulo") or info["nombre"]
    if "golf" not in base.lower():
        base += " Golf"
    fin = ""
    if n > 1:
        fin = f" Pack x{n}"
        # varios juegos: "(x4) Pack x10" no deja claro cuántas unidades son
        juego = re.search(r"\s*\(x(\d+)\)|^Pack de (\d+) ", base, re.I)
        if juego:
            k = int(juego[1] or juego[2])
            base = (base[:juego.start()] + base[juego.end():]).strip()
            base, fin = base[0].upper() + base[1:], f" {n} Juegos x{k} ({n * k} u.)"
    while len(base) + len(fin) > 60:   # se acorta el nombre, nunca la cantidad
        base = base.rsplit(" ", 1)[0]
        while base.rsplit(" ", 1)[-1].lower() in ("a", "con", "de", "del", "el", "en", "la", "para", "sin", "x", "y"):
            base = base.rsplit(" ", 1)[0]
    t = base + fin
    return t + " Impreso 3D" if len(t) <= 49 else t


# Lo que más preguntaban los clientes (26/12/2026, agente/quejas.py). Cuál va depende de cómo quedó el aviso: en Otros
# (MLA1358) la validación acepta Mercado Envíos, pero ML lo publica sin envío.
ENVIO_ML = ("Envío por correo con Mercado Envíos: poné tu código postal en el aviso y te muestra el costo y la fecha "
            "estimada de llegada.")
ENVIO_COORDINADO = ("Envío por correo, a cargo del comprador. ¿Querés saber el costo antes de comprar? Preguntanos con tu código "
                    "postal y te lo pasamos. No hay retiro en persona.")   # aprobado por el dueño el 29/12/2026
ENVIO_VIEJO = ("Envío por correo, a cargo del comprador: después de la compra te pasamos el costo por mensaje, según tu "
               "código postal. No hay retiro en persona.",
               "Envío a convenir: después de la compra coordinamos por mensaje el envío (correo o moto) o el retiro en persona.",
               "Envío a convenir: después de la compra coordinamos por mensaje el envío por correo.")


def con_envio(texto, item):
    """El texto del aviso con el renglón de envío que corresponde a cómo está publicado. No toca nada más."""
    nuevo = ENVIO_ML if (item.get("shipping") or {}).get("mode") == "me2" else ENVIO_COORDINADO
    for viejo in (ENVIO_ML, ENVIO_COORDINADO, *ENVIO_VIEJO):
        if viejo in texto:
            return texto.replace(viejo, nuevo)
    lineas = texto.rstrip().split("\n")
    k = next((k for k, l in enumerate(lineas) if l.startswith(("Stock disponible", "Se fabrica a pedido"))), len(lineas))
    return "\n".join([*lineas[:k], nuevo, "", *lineas[k:]])


def sacar_retiro(slug):
    """Desmarca "retiro en persona" en los avisos de un producto (OK del dueño 26/12/2026: no hay retiro). No toca nada más."""
    for s, etiqueta, item_id, n in avisos_publicados(cargar()):
        if s != slug:
            continue
        sh = api("GET", f"/items/{item_id}").get("shipping") or {}
        if not sh.get("local_pick_up"):
            print(f"RETIRO {slug} {etiqueta} {item_id}: ya estaba sin retiro")
            continue
        try:
            api("PUT", f"/items/{item_id}", json={"shipping": {"mode": sh.get("mode"), "local_pick_up": False,
                                                               "free_shipping": bool(sh.get("free_shipping"))}})
        except ErrorML as e:
            print(f"RETIRO {slug} {etiqueta} {item_id}: ML no lo aceptó: {str(e)[:400]}")
        it = api("GET", f"/items/{item_id}")
        sh = it.get("shipping") or {}
        print(f"RETIRO {slug} {etiqueta} {item_id}: retiro={sh.get('local_pick_up')} envío={sh.get('mode')} "
              f"[{it.get('status')} {it.get('sub_status')}] ${it.get('price')}")


def explicar_envio(slugs, simular=False):
    """Suma o corrige el renglón de envío en el texto de avisos ya publicados (con OK del dueño). Solo cambia la descripción.
    `sin_me`: todos los que no tienen Mercado Envíos; con `sin:carpeta` se saltea ese producto."""
    for slug, etiqueta, item_id, n in avisos_publicados(cargar()):
        if f"sin:{slug}" in slugs or slug not in slugs and slugs[:1] not in (["todos"], ["sin_me"]):
            continue
        it = api("GET", f"/items/{item_id}")
        if slugs[:1] == ["sin_me"] and (it.get("shipping") or {}).get("mode") == "me2":
            continue
        if it.get("status") != "active":
            print(f"TEXTO {slug} {etiqueta}: está {it.get('status')}, no se toca")
            continue
        antes = api("GET", f"/items/{item_id}/description").get("plain_text") or ""
        if not antes.strip():
            print(f"TEXTO {slug} {etiqueta}: no se pudo leer la descripción, no se toca")
            continue
        texto = con_envio(antes, it)
        modo = "Mercado Envíos" if ENVIO_ML in texto else "coordinado"
        if texto == antes or simular:
            print(f"TEXTO {slug} {etiqueta} {item_id}: {'ya estaba' if texto == antes else 'se cambiaría'} ({modo})")
            continue
        try:
            api("PUT", f"/items/{item_id}/description", json={"plain_text": texto})
        except ErrorML as e:
            print(f"TEXTO {slug} {etiqueta} {item_id}: ML no lo aceptó: {str(e)[:300]}")
            continue
        quedo = api("GET", f"/items/{item_id}/description").get("plain_text") or ""
        print(f"TEXTO {slug} {etiqueta} {item_id}: {'cambiado' if (ENVIO_ML if modo != 'coordinado' else ENVIO_COORDINADO) in quedo else 'NO QUEDÓ'} ({modo})")


def corregir_titulo(slug):
    """Pone info.yaml > ml_titulo en el aviso principal de UN producto (con OK del dueño). ML agrega el color al final:
    si el título termina en una pieza de otro color ("Con Bandera" + "Verde", con la bandera roja) frena el aviso."""
    p = cargar()["productos"][slug]
    nuevo = titulo(info_producto(slug), p["pack"])
    antes = api("GET", f"/items/{p['item_id']}").get("title")
    # en los "productos de usuario" el título sale de family_name, que tiene su propia ruta; /items lo rechaza
    for ruta, campo in (("/family_name", "family_name"), ("", "family_name"), ("", "title")):
        try:
            api("PUT", f"/items/{p['item_id']}{ruta}", json={campo: nuevo})
            break
        except ErrorML as e:
            print(f"{slug}: {ruta or '/items'} {campo} no se pudo ({e})")
    else:
        raise SystemExit(f"{slug}: ML no dejó cambiar el título")
    it = api("GET", f"/items/{p['item_id']}")
    print(f"{slug} {p['item_id']}: {antes} -> {it.get('title')} [{it.get('status')} {it.get('sub_status')}]")


def completar_ficha(slug, simular=False):
    """Completa las características de un aviso que ML marca como incompletas ("Completá los datos requeridos"), con
    info.yaml > ml_ficha ({ID: valor}). Solo toca esos datos. `simular` solo lee: muestra los que hoy están vacíos."""
    estado = cargar()
    ficha = info_producto(slug).get("ml_ficha") or {}
    for s, etiqueta, item_id, _ in avisos_publicados(estado):
        if s != slug:
            continue
        it = api("GET", f"/items/{item_id}")
        tiene = {a["id"]: a.get("value_name") for a in it.get("attributes") or []}
        for a in api("GET", f"/categories/{it['category_id']}/attributes", auth=False):
            tags = a.get("tags") or {}
            if a.get("relevance") == 1 and not tags.get("hidden") and not tags.get("read_only") and not tiene.get(a["id"]):
                print(f"   vacío {item_id} {a['id']} ({a['name']}, {a.get('value_type')}) {[t for t in tags]} "
                      f"opciones: {[v['name'] for v in a.get('values') or []][:25]}")
        # "No aplica" se manda como value_id -1: ML lo cuenta como completo
        cambios = [{"id": k, "value_id": "-1", "value_name": None} if v == "No aplica" else {"id": k, "value_name": str(v)}
                   for k, v in ficha.items() if str(tiene.get(k)) != str(v)]
        print(f"{slug} {etiqueta} {item_id}: color {tiene.get('COLOR')}, portada {((it.get('pictures') or [{}])[0]).get('secure_url')}")
        print(f"{slug} {etiqueta} {item_id}: a completar {[(c['id'], c['value_name'] or 'No aplica') for c in cambios]}")
        if cambios and not simular:
            it = api("PUT", f"/items/{item_id}", json={"attributes": cambios})
            ahora = {a["id"]: a.get("value_name") for a in it.get("attributes") or []}
            print(f"{slug} {etiqueta} {item_id}: quedó {[(c['id'], ahora.get(c['id'])) for c in cambios]} "
                  f"[{it.get('status')} {it.get('sub_status')}]")


def corregir_texto(slug, simular=False):
    """Pasa la descripción corregida de info.yaml al aviso publicado (con OK del dueño). Cambia ese párrafo, el primero después del título, y los renglones de peso y medidas."""
    info = info_producto(slug)
    datos = {l.split(":")[0]: l for l in descripcion(info, 1, ["negro"], False).split("\n") if l.startswith(("Peso ", "Medidas "))}
    for s, etiqueta, item_id, n in avisos_publicados(cargar()):
        if s != slug:
            continue
        antes = api("GET", f"/items/{item_id}/description").get("plain_text") or ""
        partes = re.split(r"\n\s*\n", antes)
        if len(partes) < 3:
            print(f"TEXTO {slug} {etiqueta}: no se reconoce la descripción, no se toca")
            continue
        partes[1] = nuevo = " ".join(parrafo(info, n).split())
        # si el aviso pasó de varias unidades a una (conos, 2/1/2027), se va el renglón "Pack de N unidades."
        renglones = [l for l in "\n\n".join(partes).split("\n") if n > 1 or not re.fullmatch(r"Pack de \d+ unidades\.", l.strip())]
        peso = next((v for k, v in datos.items() if k.startswith("Peso ")), None)
        texto = "\n".join(peso if peso and l.startswith("Peso ") else datos.get(l.split(":")[0], l) for l in renglones)
        if texto == antes or simular:
            print(f"TEXTO {slug} {etiqueta} {item_id}: {'ya estaba' if texto == antes else 'se cambiaría a:'}\n{texto}")
            continue
        api("PUT", f"/items/{item_id}/description", json={"plain_text": texto})
        quedo = api("GET", f"/items/{item_id}/description").get("plain_text") or ""
        print(f"TEXTO {slug} {etiqueta} {item_id}: {'cambiado' if nuevo[:60] in quedo else 'NO QUEDÓ'}")


def parrafo(info, n):
    """El texto de info.yaml y, en el aviso de una unidad, el dato de que existe un pack (`ml_pack_entrada`)."""
    texto = info.get("descripcion", "").strip()
    pack = info.get("ml_pack_entrada") or 0
    return texto + (f" También está el pack de {pack} unidades: lo encontrás en nuestras publicaciones." if pack > n else "")


def descripcion(info, n, colores, con_variantes):
    m = info.get("medidas_mm")
    lineas = [info["nombre"].upper(), "", parrafo(info, n), ""]
    if n > 1:
        lineas.append(f"Pack de {n} unidades.")
    lineas += [f"Material: {CONFIG['produccion']['material']} (impreso en 3D).", f"{'Peso del juego' if info.get('medidas_unidad') or re.search(r'[(]x[0-9]+[)]', info['nombre']) else 'Peso por unidad'}: {round(info.get('gramos_pieza') or info['gramos'])} g."]
    if info.get("medidas_unidad"):   # packs: lo que mide cada unidad, no el conjunto de la foto
        m = info["medidas_unidad"]
        lineas.append(f"Medidas aproximadas de cada unidad: {m['largo']} x {m['ancho']} x {m['alto']} mm.")
    elif m and len(info.get("piezas", [])) == 1:
        lineas.append(f"Medidas aproximadas: {m['largo']} x {m['ancho']} x {m['alto']} mm.")
    lineas.append("")
    if con_variantes:
        lineas.append("Elegí el color al comprar.")
    elif info.get("colores_cerrados") and info.get("personalizable"):   # viene en colores fijos: no se ofrece elegir
        lineas.append(info["personalizable"])
    else:
        lineas.append(f"Colores disponibles: {', '.join(c.capitalize() for c in colores)}{'' if info.get('colores_cerrados') else ' y más'}. "
                      "Después de la compra indicanos por mensaje el color que querés.")
    lineas += ["", ENVIO_COORDINADO if a_convenir(info) else ENVIO_ML]
    lineas += ["", f"Se fabrica a pedido: se despacha dentro de los {CFG['dias_preparacion']} días hábiles."
               if CFG["dias_preparacion"] else "Stock disponible: se despacha en 24 horas hábiles.",
               "Impreso por GolfCraft3D." if info.get("autor_original") or info.get("autor") else "Diseños GolfCraft3D."]
    permiso = credito.pendiente(info) or str(info.get("licencia") or "").lower().startswith("permiso")
    if permiso and credito.linea(info):   # con permiso del autor: `licencia` es una nota interna, nunca va al aviso (25/12/2026)
        if credito.linea(info) not in info.get("descripcion", ""):
            lineas.append(credito.linea(info) + ".")
    elif info.get("autor") and info.get("licencia") and info.get("origen") != "propio":
        lineas.append(f"Diseño original: {info['autor']} (licencia {info['licencia']}).")
    return "\n".join(lineas)


SIN_MERCADO_ENVIOS = "shipping.lost_me2_by_catalog"


def validar(item):
    """Valida un aviso. ML responde 400 aunque solo haya advertencias (ej: "User has not mode me1", que es
    normal en cuentas con Mercado Envíos 2): esas se ignoran. Frena si hay errores o si la categoría
    no tiene Mercado Envíos (el aviso quedaría sin envío)."""
    try:
        api("POST", "/items/validate", json=item)
        return []
    except ErrorML as e:
        con_me2 = (item.get("shipping") or {}).get("mode") == "me2"
        if not e.causas or any(c.get("type") != "warning" or (con_me2 and c.get("code") == SIN_MERCADO_ENVIOS)
                               for c in e.causas):
            if any(c.get("code") == SIN_MERCADO_ENVIOS for c in e.causas):
                raise ErrorML(f"La categoría {item.get('category_id')} no tiene Mercado Envíos: habría que "
                              "publicarlo en otra categoría o con envío a convenir (info.yaml > ml_envio: "
                              "a_convenir).", e.causas) from e
            raise
        return [c.get("message") for c in e.causas]


COLORES_ML = {"negro": "Negro", "blanco": "Blanco", "rojo": "Rojo", "azul": "Azul", "verde": "Verde",
              "amarillo": "Amarillo", "cian": "Celeste", "gris": "Gris", "piel": "Beige", "marroncito": "Marrón"}


def atributos_principales(info, n, atributos, ya):
    """Completa las características principales (relevance 1) de la categoría que todavía no tienen valor.
    Lo que no aplica al producto va como "No aplica" (value_id -1), que ML cuenta como completo."""
    m = info.get("medidas_unidad") or info.get("medidas_mm") or {}
    color = (info.get("colores") or ["verde"])[0]
    conocidos = {
        "COLOR": COLORES_ML.get(color, color.capitalize()), "MAIN_COLOR": COLORES_ML.get(color),
        "MATERIAL": "Plástico", "MATERIALS": "Plástico", "SHAPE": "Sin forma", "WITH_LED_LIGHT": "No",
        "ITEM_CONDITION": "Nuevo", "MANUFACTURER": "GolfCraft3D",  # nunca "No aplica": ML rechaza el aviso
        "PRODUCT_TYPE": "Portalápices",  # solo se usa donde la categoría lo tiene en su lista (escritorio)
        "SALE_FORMAT": "Pack" if n > 1 else "Unidad", "PACKS_NUMBER": "1",
        "UNITS_PER_PACK": str(n), "UNITS_PER_PACKAGE": str(n),
        "LENGTH": f"{m['largo']} mm" if m.get("largo") else None,
        "WIDTH": f"{m['ancho']} mm" if m.get("ancho") else None,
        "HEIGHT": f"{m['alto']} mm" if m.get("alto") else None,
        "WEIGHT": f"{round(info.get('gramos_pieza') or info['gramos'])} g" if info.get("gramos") else None,
    }
    extra = []
    for a in atributos.values():
        tags = a.get("tags") or {}
        if a.get("relevance") != 1 or a["id"] in ya or tags.get("read_only") or tags.get("hidden") \
                or a["id"] in ("GTIN", "VALUE_ADDED_TAX", "IMPORT_DUTY"):
            continue
        valor = conocidos.get(a["id"])
        if valor and a.get("values") and a.get("value_type") == "list" and \
                valor not in [v["name"] for v in a["values"]]:
            valor = None
        if valor:
            extra.append({"id": a["id"], "value_name": valor})
        elif a.get("value_type") == "boolean":
            extra.append({"id": a["id"], "value_name": "No"})
        else:
            extra.append({"id": a["id"], "value_id": "-1", "value_name": None})  # no aplica
    return extra


def armar_item(slug, p, info, up=False):
    """up=True: cuentas en el modelo "productos de usuario" de ML (piden family_name y no aceptan variantes)."""
    sha = p["sha_fotos"]
    f = next(x for x in p["calculo"] if x["pack"] == p["pack"])
    n, precio = p["pack"], f["precio"]
    dir_fotos = p.get("carpeta_fotos", "ml")
    carpeta = RAIZ / "productos" / slug / "fotos" / dir_fotos
    fotos = sorted(x.name for x in carpeta.glob("[0-9]*-*.jpg"))
    colores = info.get("colores_png") or info.get("colores") or []
    atributos = {a["id"]: a for a in api("GET", f"/categories/{p['categoria']}/attributes", auth=False)}
    con_variantes = not up and "COLOR" in atributos and atributos["COLOR"].get("tags", {}).get("allow_variations")
    gtin = {"id": "EMPTY_GTIN_REASON", "value_id": GTIN_PACK if n > 1 else GTIN_SIN_CODIGO}
    item = {
        "title": titulo(info, n), "category_id": p["categoria"], "price": precio, "currency_id": "ARS",
        "available_quantity": CFG["stock"], "buying_mode": "buy_it_now", "condition": "new",
        "listing_type_id": CFG["tipo_publicacion"],
        # sin "tiempo de disponibilidad" (ML lo pide para la calidad): las piezas se imprimen en menos de un día
        "sale_terms": ([{"id": "MANUFACTURING_TIME", "value_name": f"{CFG['dias_preparacion'] or dias_descanso()} días"}]
                       if CFG["dias_preparacion"] or dias_descanso() else []),
        "shipping": ({"mode": "not_specified", "local_pick_up": False, "free_shipping": False} if a_convenir(info) else
                     {"mode": "me2", "local_pick_up": False, "free_shipping": precio >= CFG["umbral_envio_gratis"]}),
        "attributes": [{"id": "BRAND", "value_name": "GolfCraft3D"}, {"id": "MODEL", "value_name": info["nombre"][:60]}],
    }
    if con_variantes:
        variantes = [url_foto(slug, f"color-{c}.jpg", sha, dir_fotos) for c in colores]
        item["pictures"] = [{"source": u} for u in [url_foto(slug, x, sha, dir_fotos) for x in fotos][:12 - len(variantes)] + variantes]
        item["variations"] = [{"attribute_combinations": [{"id": "COLOR", "value_name": c.capitalize()}],
                               "price": precio, "available_quantity": CFG["stock"], "picture_ids": [u],
                               "attributes": [gtin]} for c, u in zip(colores, variantes)]
    else:
        item["pictures"] = [{"source": url_foto(slug, x, sha, dir_fotos)} for x in fotos][:12]
        item["attributes"].append(gtin)
    # medidas y peso del paquete: sin esto ML no habilita Mercado Envíos (me2) para la publicación
    medidas, peso = dimensiones(info, n).split(",")
    largo, ancho, alto = medidas.split("x")
    item["attributes"] += [{"id": "SELLER_PACKAGE_LENGTH", "value_name": f"{largo} cm"},
                           {"id": "SELLER_PACKAGE_WIDTH", "value_name": f"{ancho} cm"},
                           {"id": "SELLER_PACKAGE_HEIGHT", "value_name": f"{alto} cm"},
                           {"id": "SELLER_PACKAGE_WEIGHT", "value_name": f"{peso} g"}]
    # características principales de la categoría (suben la calidad del aviso)
    item["attributes"] += atributos_principales(info, n, atributos, {a["id"] for a in item["attributes"]})
    # datos fiscales que ML pide en algunas categorías
    for attr, valor in (("VALUE_ADDED_TAX", CFG.get("iva")), ("IMPORT_DUTY", CFG.get("impuesto_interno"))):
        if attr in atributos and valor:
            item["attributes"].append({"id": attr, "value_name": valor})
    if up:
        item["family_name"] = item.pop("title")
    return item, descripcion(info, n, colores, con_variantes)


def armar_validado(slug, p, info):
    """Arma y valida el aviso. Todo aviso nuevo sale con Mercado Envíos (pedido del dueño, 27/12/2026): si la categoría
    no lo tiene, no se publica y hay que elegir otra que corresponda al producto (info.yaml > ml_categoria). La validación
    de ML dice que sí para categorías que después quedan sin envío: esas están en config > categorias_sin_envio.
    Sin excepciones para avisos nuevos (regla del dueño, 28/12/2026): `ml_envio: a_convenir` solo describe avisos viejos."""
    # `repone`: reemplaza un aviso que ML dio de baja (republicar, siempre con OK del dueño); ahí sí puede ir sin envío
    if p["categoria"] in CFG.get("categorias_sin_envio", []) and not (p.get("repone") and a_convenir(info)) \
            or a_convenir(info) and not p.get("repone"):
        raise SinEnvio(f"La categoría {p.get('categoria_nombre') or p['categoria']} no tiene Mercado Envíos.")
    item, texto = armar_item(slug, p, info)
    try:
        validar(item)
    except ErrorML as e:
        if "no tiene Mercado Envíos" in str(e):
            raise SinEnvio(str(e), e.causas) from e
        if "family_name" not in str(e):
            raise
        # la cuenta usa el modelo "productos de usuario": nombre de familia y sin variantes de color
        item, texto = armar_item(slug, p, info, up=True)
        try:
            validar(item)
        except ErrorML as e2:
            if "no tiene Mercado Envíos" in str(e2):
                raise SinEnvio(str(e2), e2.causas) from e2
            raise
    return item, texto


def publicar(slug):
    estado = cargar()
    p = estado["productos"][slug]
    if p.get("item_id"):
        print(f"{slug} ya está publicado ({p['item_id']})")
        return
    info = info_producto(slug)
    try:
        item, texto = armar_validado(slug, p, info)
        nuevo = api("POST", "/items", json=item)
    except SinEnvio as e:
        # no es una falla para reintentar: espera que el agente elija la categoría y lance `accion=proponer`
        p["estado"] = "sin_envio"
        guardar(estado)
        print(f"{slug}: NO se publicó. {e}")
        novedades.anotar("ml", f"<b>#{p['codigo']} {info['nombre']}</b> todavía no salió en Mercado Libre: falta una "
                         "categoría que le corresponda y tenga Mercado Envíos. La busco yo.")
        return
    except ErrorML as e:
        p["estado"] = "error"
        guardar(estado)
        novedades.anotar("falla", f"<b>Mercado Libre no aceptó #{p['codigo']} {info['nombre']}</b>\n{e}\n\n"
                         "No se publicó nada. Lo reviso en la rutina de la semana.")
        raise
    api("POST", f"/items/{nuevo['id']}/description", json={"plain_text": con_envio(texto, api("GET", f"/items/{nuevo['id']}"))})
    p.update({"estado": "publicado", "item_id": nuevo["id"], "link": nuevo.get("permalink", ""),
              "status_ml": nuevo.get("status")})
    guardar(estado)
    if not a_convenir(info) and (api("GET", f"/items/{nuevo['id']}").get("shipping") or {}).get("mode") != "me2":
        # ML lo aceptó pero le sacó el envío: se pausa (se puede deshacer) y no sale el pack de entrada
        print(f"{slug}: {nuevo['id']} quedó sin Mercado Envíos en {p['categoria']}; se pausa")
        novedades.anotar("ml", f"<b>{info['nombre']}</b>: Mercado Libre lo dejó sin Mercado Envíos, así que lo pausé. "
                         "Busco otra categoría.")
        pausar(slug)
        return
    f = next(x for x in p["calculo"] if x["pack"] == p["pack"])
    planilla("Publicaciones", p["codigo"], fila_publicacion(slug, p, f))
    novedades.anotar("producto", f"Publicado en Mercado Libre: <b>{info['nombre']}</b> x{p['pack']} a {plata(f['precio'])} "
                     f"(te quedan ~{plata(f['ganancia'])}) · <a href=\"{p['link']}\">ver aviso</a>")
    if not CFG.get("auto_publicar"):
        telegram.enviar(f"✅ <b>Publicado en Mercado Libre</b>: {item.get('title') or item.get('family_name')}\n{plata(item['price'])} · "
                    f"te quedan ~{plata(f['ganancia'])} por venta\n<a href=\"{p['link']}\">Ver publicación</a>")
    try:
        mayoristas(nuevo["id"])
        entrada(slug)
    except Exception as e:  # el aviso principal ya quedó publicado: esto no lo frena
        print(f"Pack de entrada de {slug}: {e}")


def entrada(slug, frenado=None):
    """Segundo aviso con un pack chico (más barato) para que sea fácil la primera compra.

    Elige el pack más chico, menor al principal, que deje al menos `ganancia_minima_entrada` (config.yaml).
    Las primeras ventas y calificaciones son las que hacen que ML muestre más los avisos."""
    from . import fotos_ml
    estado = cargar()
    p = estado["productos"].get(slug) or {}
    info = info_producto(slug)
    fijo = info.get("ml_pack_entrada")
    if fijo and p.get("calculo"):   # pack y precio elegidos por el dueño (ml_precios_fijos), aunque sea más grande que el principal
        p["pack_entrada"] = fijo
        p["calculo"] = calcular({**info, "ml_categoria": p["categoria"]}, estado["user_id"])["filas"]
    if p.get("estado") != "publicado" or (p.get("entrada") or {}).get("item_id") != frenado:
        print(f"{slug}: no publicado o ya tiene pack de entrada")
        return
    filas = [f for f in p["calculo"] if f["pack"] < p["pack"] and f["ganancia"] >= CFG.get("ganancia_minima_entrada", 2000)]
    filas = [f for f in p["calculo"] if f["pack"] == p.get("pack_entrada")] or filas  # al republicar, el mismo pack de antes
    if not filas:
        print(f"{slug}: ningún pack chico deja la ganancia mínima de entrada")
        return
    f = filas[0]
    n, carpeta = f["pack"], f"ml-x{f['pack']}"
    fotos_ml.generar(slug, n, carpeta)
    sha = subir(f"Mercado Libre: fotos del pack x{n} de {slug}", [f"productos/{slug}/fotos/{carpeta}"])
    propio = info.get("ml_entrada") or {}  # si el pack chico va en otra categoría que el principal (ml_categoria, ml_envio)
    info = {**info, **propio}
    cat = propio.get("ml_categoria", p["categoria"])
    item, texto = armar_item(slug, {**p, "pack": n, "sha_fotos": sha, "carpeta_fotos": carpeta, "categoria": cat}, info, up=True)
    validar(item)
    if frenado:   # el aviso nuevo ya es válido: recién ahora se elimina el que ML dio de baja
        eliminar_dado_de_baja(frenado)
    nuevo = api("POST", "/items", json=item)
    api("POST", f"/items/{nuevo['id']}/description", json={"plain_text": con_envio(texto, api("GET", f"/items/{nuevo['id']}"))})
    try:
        if n not in (info.get("ml_precios_fijos") or {}):   # sin descuento por cantidad encima del precio del dueño
            mayoristas(nuevo["id"])
    except ErrorML as e:
        print(f"Precios mayoristas del pack de entrada: {e}")
    print(f"{slug}: pack x{n} publicado {nuevo['id']} [{nuevo.get('status')} {nuevo.get('sub_status')}] {f}")
    estado = cargar()
    estado["productos"][slug]["calculo"] = p["calculo"]
    estado["productos"][slug]["entrada"] = {"pack": n, "item_id": nuevo["id"], "link": nuevo.get("permalink", ""),
                                             "precio": f["precio"], "ganancia": f["ganancia"]}
    guardar(estado)
    novedades.anotar("ml", f"Pack de entrada en ML: {info['nombre']} x{n} a {plata(f['precio'])} "
                     f"· <a href=\"{nuevo.get('permalink', '')}\">ver aviso</a>")
    if not CFG.get("auto_publicar"):
        telegram.enviar(f"🆕 <b>Pack de entrada en Mercado Libre</b>: {info['nombre']} x{n} a {plata(f['precio'])} "
                    f"(te quedan ~{plata(f['ganancia'])})\n<a href=\"{nuevo.get('permalink', '')}\">Ver publicación</a>")


def subir_foto(ruta):
    """Sube el archivo directo a ML y devuelve su id. Con "source" (link) ML la baja cuando quiere y el aviso puede
    quedar pausado horas en picture_download_pending (22/12/2026: varillas desmontables)."""
    with open(ruta, "rb") as f:
        return api("POST", "/pictures/items/upload", files={"file": (ruta.name, f, "image/jpeg")})["id"]


def color_del_aviso(it):
    """Color con el que está publicado el aviso (clave nuestra) o None si no declara uno. ML frena el aviso si la portada no
    coincide con el título (26/12/2026: clip de gorra "Verde" con portada azul, porque había cambiado el color principal)."""
    if it.get("variations"):
        return None
    nombre = next((a.get("value_name") for a in it.get("attributes") or [] if a.get("id") == "COLOR"), None)
    return next((c for c, n in COLORES_ML.items() if n == nombre), None)


def fotos(slug):
    """Rehace las fotos de ML de un aviso YA publicado (y de su pack de entrada) con las fotos en uso actuales del
    producto y las cambia en el aviso. Para cuando se corrigen las tomas en uso (18/12/2026: soporte de pared, las
    varillas atravesaban el soporte). Las fotos de las variantes de color (si las hay) quedan como estaban."""
    from . import fotos_ml
    estado = cargar()
    p = estado["productos"].get(slug) or {}
    if p.get("estado") != "publicado" or not p.get("item_id"):
        print(f"{slug}: no tiene aviso publicado en ML; las fotos nuevas salen solas al proponerlo")
        return
    avisos = [("ml", p["pack"], p["item_id"])]
    if (p.get("entrada") or {}).get("item_id"):
        avisos.append((f"ml-x{p['entrada']['pack']}", p["entrada"]["pack"], p["entrada"]["item_id"]))
    for carpeta, n, item_id in avisos:
        fotos_ml.generar(slug, n, carpeta, color_del_aviso(api("GET", f"/items/{item_id}")))
    sha = subir(f"Mercado Libre: fotos nuevas de {slug}", [f"productos/{slug}/fotos/{c}" for c, _, _ in avisos])
    for carpeta, n, item_id in avisos:
        dir_ = RAIZ / "productos" / slug / "fotos" / carpeta
        nuevas = [{"id": subir_foto(x)} for x in sorted(dir_.glob("[0-9]*-*.jpg"))]
        it = api("GET", f"/items/{item_id}")
        if "picture_download_pending" in (it.get("sub_status") or []) and it.get("variations"):
            # las fotos trabadas pueden ser las de los colores: se suben de nuevo también
            variantes = []
            for v in it["variations"]:
                color = next(c["value_name"] for c in v["attribute_combinations"] if c["id"] == "COLOR").lower()
                variantes.append({"id": v["id"], "picture_ids": [subir_foto(dir_ / f"color-{color}.jpg")]})
            de_color = [{"id": v["picture_ids"][0]} for v in variantes]
            api("PUT", f"/items/{item_id}", json={"pictures": nuevas[:12 - len(de_color)] + de_color, "variations": variantes})
            print(f"{slug} {carpeta}: fotos y colores subidos directo a {item_id}")
            continue
        # las fotos que usan las variantes de color se mantienen (por id), si no ML las desarma
        de_variantes = {pid for v in it.get("variations") or [] for pid in v.get("picture_ids") or []}
        viejas = [{"id": f["id"]} for f in it.get("pictures") or [] if f["id"] in de_variantes]
        api("PUT", f"/items/{item_id}", json={"pictures": (nuevas[:12 - len(viejas)] + viejas)})
        print(f"{slug} {carpeta}: {len(nuevas)} fotos nuevas en {item_id}")
    estado = cargar()
    estado["productos"][slug]["sha_fotos"] = sha
    guardar(estado)
    # ML revisa el aviso segundos después de cambiarle las fotos (26 y 27/12/2026: clip de gorra y tee calado): si lo frenó,
    # la corrida termina en error, para que nadie siga con el próximo producto
    time.sleep(45)
    frenados = [i for _, _, i in avisos if (api("GET", f"/items/{i}").get("status")) == "under_review"]
    if frenados:
        novedades.anotar("ml", f"<b>{info_producto(slug)['nombre']}</b>: Mercado Libre frenó el aviso al cambiarle las fotos. Lo reviso.")
        for i in frenados:
            motivos(estado["user_id"], i)
        raise SystemExit(f"{slug}: ML frenó {frenados} después del cambio de fotos")
    novedades.anotar("ml", f"Fotos nuevas en Mercado Libre: {info_producto(slug)['nombre']} (tomas en uso corregidas)")


def eliminar_dado_de_baja(item_id):
    """Elimina un aviso que ML dio de baja (under_review/forbidden): es lo único que ML permite hacer con esos.
    Se niega con cualquier otro estado, para no borrar nunca un aviso que está a la venta."""
    it = api("GET", f"/items/{item_id}")
    if "deleted" in (it.get("sub_status") or []):
        print(f"{item_id}: ya estaba eliminado")
        return
    if it.get("status") != "under_review" or "forbidden" not in (it.get("sub_status") or []):
        raise SystemExit(f"{item_id} está {it.get('status')} {it.get('sub_status')}, no dado de baja: no se elimina")
    for intento in range(4):
        try:
            r = api("PUT", f"/items/{item_id}", json={"deleted": "true"})
            print(f"{item_id}: eliminado ({r.get('status')} {r.get('sub_status')})")
            return
        except ErrorML as e:
            if "optimistic" not in str(e) or intento == 3:  # ML pide esperar cuando el aviso se está actualizando
                raise
            time.sleep(3)


def republicar(slug):
    """Publica de nuevo un producto cuyos avisos ML dio de baja por la categoría (21/12/2026). Usa la categoría de
    info.yaml > ml_categoria y los mismos precios. Valida el aviso nuevo ANTES de eliminar los viejos."""
    from . import fotos_ml
    info = info_producto(slug)
    if not info.get("ml_categoria"):
        raise SystemExit(f"{slug}: falta ml_categoria en info.yaml")
    fotos_ml.generar(slug, cargar()["productos"][slug]["pack"], "ml")
    sha = subir(f"Mercado Libre: fotos de {slug}", [f"productos/{slug}/fotos/ml"])
    estado = cargar()  # después de subir: ahí se traen los cambios de otras corridas
    p = estado["productos"][slug]
    p["sha_fotos"] = sha
    viejos = [i for i in (p.get("item_id"), (p.get("entrada") or {}).get("item_id")) if i]
    p["categoria"], p["categoria_nombre"] = categoria(info)
    for f in p["calculo"]:  # el precio no cambia; la comisión depende de la categoría
        nueva = comision(f["precio"], p["categoria"])
        f["ganancia"] += f["comision"] - nueva
        f["comision"] = nueva
    p["repone"] = True
    armar_validado(slug, p, info)
    print(f"{slug}: aviso nuevo válido en {p['categoria_nombre']}")
    for item_id in viejos:
        eliminar_dado_de_baja(item_id)
    p.setdefault("anteriores", []).extend(viejos)
    if (p.get("entrada") or {}).get("pack"):
        p["pack_entrada"] = p["entrada"]["pack"]
    for k in ("item_id", "link", "status_ml", "entrada", "envio"):
        p.pop(k, None)
    p["estado"] = "aprobado"
    guardar(estado)
    publicar(slug)


def republicar_entrada(slug):
    """Como republicar(), pero solo el pack de entrada: el aviso principal sigue a la venta y no se toca (27/12/2026).
    La categoría y el envío del pack salen de info.yaml > ml_entrada."""
    estado = cargar()
    p = estado["productos"][slug]
    vieja = p.get("entrada") or {}
    if not vieja.get("item_id") or not (info_producto(slug).get("ml_entrada") or {}).get("ml_categoria"):
        raise SystemExit(f"{slug}: falta el pack de entrada o ml_entrada > ml_categoria en info.yaml")
    p["pack_entrada"] = vieja["pack"]
    p.setdefault("anteriores", []).append(vieja["item_id"])
    guardar(estado)
    entrada(slug, frenado=vieja["item_id"])


def pausar(slug):
    """Pausa en ML los avisos (principal y pack de entrada) de un producto que el dueño descartó. Pausar se puede
    deshacer desde ML ("Reactivar"); no se cierra, para no perder el historial. Si ML rechaza alguno, el producto
    NO se marca como pausado y la corrida falla, así se ve que sigue a la venta."""
    p = cargar()["productos"].get(slug) or {}
    ids = [i for i in (p.get("item_id"), (p.get("entrada") or {}).get("item_id")) if i]
    if not ids:
        print(f"{slug}: no tiene avisos en ML")
        return
    fallas = []
    for item_id in ids:
        try:
            estado_ml = api("PUT", f"/items/{item_id}", json={"status": "paused"}).get("status")
            print(f"{slug}: {item_id} -> {estado_ml}")
            if estado_ml != "paused":
                fallas.append(item_id)
        except ErrorML as e:
            print(f"{slug}: no se pudo pausar {item_id}: {e}")
            fallas.append(item_id)
    if fallas:
        raise SystemExit(f"{slug}: siguen activos {', '.join(fallas)}")
    estado = cargar()
    estado["productos"][slug].update({"estado": "pausado", "status_ml": "paused"})
    guardar(estado)
    novedades.anotar("ml", f"Aviso pausado en Mercado Libre: {info_producto(slug)['nombre']} (lo descartó el dueño)")


def reactivar(slug, pack, precio):
    """Vuelve a poner a la venta UN solo pack de un producto descartado, a un precio fijo, porque lo pidió un cliente y
    el dueño lo aprobó. El producto sigue "pausado": no vuelve a la web, a Instagram ni a las promos."""
    p = cargar()["productos"].get(slug) or {}
    avisos = {p.get("pack"): p.get("item_id"), (p.get("entrada") or {}).get("pack"): (p.get("entrada") or {}).get("item_id")}
    item_id = avisos.get(pack)
    if not item_id:
        raise SystemExit(f"{slug}: no hay aviso del pack x{pack}")
    from .precios import subir_a_ml
    subir_a_ml(item_id, precio)
    api("PUT", f"/items/{item_id}", json={"status": "active"})
    it = api("GET", f"/items/{item_id}")
    colores = [a.get("value_name") for v in it.get("variations") or [] for a in v.get("attribute_combinations") or []]
    print(f"{slug}: {item_id} x{pack} -> {it.get('status')} {it.get('sub_status')} ${it.get('price')} stock {it.get('available_quantity')} colores {colores}")
    if it.get("status") != "active" or it.get("price") != precio:
        raise SystemExit(f"{slug}: el aviso no quedó activo a ${precio}")
    estado = cargar()
    estado["productos"][slug]["reactivado"] = {"pack": pack, "item_id": item_id, "precio": precio,
                                               "fecha": datetime.now(novedades.ARG).date().isoformat(), "motivo": "pedido de un cliente"}
    guardar(estado)
    novedades.anotar("ml", f"Aviso x{pack} de nuevo a la venta en Mercado Libre: {info_producto(slug)['nombre']} (lo pidió un cliente)")


def avisos_publicados(estado):
    """(slug, etiqueta, item_id) de todos los avisos: el principal y el pack de entrada."""
    for slug, p in estado["productos"].items():
        if p.get("estado") == "publicado" and p.get("item_id"):
            yield slug, f"x{p['pack']}", p["item_id"], p["pack"]
            if (p.get("entrada") or {}).get("item_id"):
                yield slug, f"x{p['entrada']['pack']}", p["entrada"]["item_id"], p["entrada"]["pack"]


def dias_descanso():
    """Días de plazo para lo que se compre durante el descanso del dueño (config.yaml > vacaciones): hasta que vuelve más 4, así
    alcanza para imprimir y llevarlo al correo. 0 si no hay descanso."""
    v = vacaciones.datos()
    return (v["vuelve"] - datetime.now(ARG).date()).days + 4 if v else 0


def plazo(slugs=(), dias=None):
    """Pone (o saca, con 0) el "disponible en N días" de los avisos. Sin slugs, todos. Solo toca los que no lo tienen como corresponde."""
    dias = dias_descanso() if dias is None else dias
    quiero = f"{dias} días" if dias else None
    ids = {i: f"{s} {e}" for s, e, i, _ in avisos_publicados(cargar()) if not slugs or s in slugs}
    if slugs and not ids:
        raise SystemExit("PLAZO: no encontré avisos publicados con ese nombre")
    ok = mal = 0
    for item_id, nombre in ids.items():
        try:
            it = api("GET", f"/items/{item_id}")
            tiene = next((t.get("value_name") for t in it.get("sale_terms") or [] if t["id"] == "MANUFACTURING_TIME"), None)
            if it.get("status") == "closed" or tiene == quiero:
                continue
            api("PUT", f"/items/{item_id}", json={"sale_terms": [{"id": "MANUFACTURING_TIME", "value_name": quiero}]})
            ok += 1
            if slugs:   # cómo quedó de verdad, y que no se haya perdido el envío
                n = api("GET", f"/items/{item_id}")
                print(f"PLAZO {nombre}: {[t.get('value_name') for t in n.get('sale_terms') or [] if t['id'] == 'MANUFACTURING_TIME'] or 'sin plazo'} "
                      f"[{n.get('status')} {n.get('sub_status')}] envío {n['shipping'].get('mode')} {n['shipping'].get('logistic_type')} {n['shipping'].get('tags')}")
        except ErrorML as e:
            mal += 1
            print(f"PLAZO {nombre}: no se pudo: {str(e)[:300]}")
    print(f"PLAZO {quiero or 'sin plazo'}: {ok} cambiados, {mal} con error, {len(ids)} revisados")
    return ok, mal


def descanso():
    """En cada revisión: durante el descanso mantiene el plazo al día, y la semana siguiente se asegura de que no quede puesto."""
    v, hoy = vacaciones._leer(None, None)
    if v and v.get("avisar_desde", v["desde"]) <= hoy <= v["vuelve"] + timedelta(days=7):
        ok, mal = plazo()
        if mal and hoy <= v["hasta"]:
            telegram.enviar(f"⚠️ Mercado Libre no aceptó el plazo del descanso en {mal} avisos.")


def calidad():
    """Puntaje de calidad de cada aviso (el "53 · 3 objetivos" de la web de ML) y qué objetivos faltan."""
    estado = cargar()
    salida = []
    for slug, etiqueta, item_id, n in avisos_publicados(estado):
        try:
            d = api("GET", f"/item/{item_id}/performance")
        except ErrorML as e:
            print(f"{slug} {etiqueta}: {e}")
            continue
        salida.append({"producto": slug, "pack": etiqueta, "item_id": item_id, "performance": d})
        print(f"\n== {slug} {etiqueta} ({item_id}): puntaje {d.get('score')} nivel {d.get('level_wording') or d.get('level')}")
        for b in d.get("buckets") or []:
            for v in b.get("variables") or []:
                for r in v.get("rules") or []:
                    if r.get("status") != "COMPLETED":
                        w = r.get("wordings") or {}
                        print(f"  [{b.get('key')}/{v.get('key')}] {r.get('key')} {r.get('status')}: {w.get('title')} — {w.get('label')}")
    bajos = sorted((x["performance"].get("score") or 0, x["producto"], x["pack"]) for x in salida
                   if (x["performance"].get("score") or 0) < PUNTAJE_MINIMO)
    print(f"\nBAJO {PUNTAJE_MINIMO}: {len(bajos)} de {len(salida)} avisos: " + ", ".join(f"{s} {e} ({n})" for n, s, e in bajos))
    (RAIZ / "contenido" / "ml-calidad.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n",
                                                       encoding="utf-8")


def mejorar_calidad():
    """Aplica a los avisos ya publicados lo que ML pide para la calidad y se puede hacer gratis:
    completar las características principales y sacar el tiempo de disponibilidad."""
    estado = cargar()
    for slug, etiqueta, item_id, n in avisos_publicados(estado):
        it = api("GET", f"/items/{item_id}")
        atributos = {a["id"]: a for a in api("GET", f"/categories/{it['category_id']}/attributes", auth=False)}
        ya = {a["id"] for a in it.get("attributes") or [] if a.get("value_name") or a.get("value_id")}
        cambios = {}
        extra = atributos_principales(info_producto(slug), n, atributos, ya)
        if extra:
            cambios["attributes"] = extra
        if any(t["id"] == "MANUFACTURING_TIME" for t in it.get("sale_terms") or []) and not (CFG["dias_preparacion"] or dias_descanso()):
            cambios["sale_terms"] = [{"id": "MANUFACTURING_TIME", "value_name": None}]
        for clave, valor in cambios.items():
            try:
                api("PUT", f"/items/{item_id}", json={clave: valor})
                print(f"{slug} {etiqueta}: {clave} OK ({[a['id'] for a in valor] if clave == 'attributes' else 'sin tiempo'})")
            except ErrorML as e:
                print(f"{slug} {etiqueta}: {clave} no se pudo ({e})")
        if (RAIZ / "productos" / slug / "info.yaml").exists():
            texto = descripcion(info_producto(slug), n, info_producto(slug).get("colores_png") or [], False)
            texto = con_envio(texto, it)
            try:
                api("PUT", f"/items/{item_id}/description", json={"plain_text": texto})
            except ErrorML as e:
                print(f"{slug} {etiqueta}: descripción no se pudo ({e})")


def mayoristas(item_id):
    """Precios mayoristas ("Precio por cantidad" de ML, para compradores empresa): descuento si compran varias unidades.
    ML lo cuenta para la calidad. Escalas en config.yaml > descuento_mayorista ({unidades: descuento})."""
    escalas = CFG.get("descuento_mayorista") or {}
    precios = api("GET", f"/items/{item_id}/prices").get("prices") or []
    std = next((x for x in precios if x.get("type") == "standard"
                and not (x.get("conditions") or {}).get("min_purchase_unit")), None)
    if not std or not escalas:
        return
    lista = [{"id": std["id"], "amount": std["amount"], "currency_id": std["currency_id"],
              "conditions": {"context_restrictions": ["channel_marketplace"]}}]
    for unidades, desc in sorted(escalas.items()):
        lista.append({"amount": redondear(std["amount"] * (1 - desc)), "currency_id": std["currency_id"],
                      # B2B: en MLA el precio por cantidad para todos (B2C) es solo para cubiertas de auto
                      "conditions": {"context_restrictions": ["channel_marketplace", "user_type_business"],
                                     "min_purchase_unit": int(unidades)}})
    api("POST", f"/items/{item_id}/prices/standard/quantity", json={"prices": lista})
    return [(x["conditions"].get("min_purchase_unit", 1), x["amount"]) for x in lista]


def mayoristas_todos():
    for slug, etiqueta, item_id, n in avisos_publicados(cargar()):
        if n in (info_producto(slug).get("ml_precios_fijos") or {}):
            continue
        try:
            print(f"{slug} {etiqueta}: {mayoristas(item_id)}")
        except ErrorML as e:
            print(f"{slug} {etiqueta}: precios mayoristas no se pudo ({e})")


def titulos_simular():
    """Solo lectura: qué títulos cambiaría `titulos`."""
    titulos(simular=True)


def titulos(simular=False):
    """CAMBIA en ML el título de los avisos publicados cuyo `titulo()` cambió (solo con OK del dueño). Saltea los de
    config.yaml > mercadolibre > titulos_en_espera (ventas sin entregar)."""
    fallas, cambiados = [], []
    for slug, etiqueta, item_id, n in avisos_publicados(cargar()):
        nuevo = titulo(info_producto(slug), n)
        it = api("GET", f"/items/{item_id}")
        actual = it.get("family_name") or it.get("title") or ""
        if actual.lower() == nuevo.lower() or slug in (CFG.get("titulos_en_espera") or []):  # ML capitaliza cada palabra
            continue
        if simular:
            print(f"TITULO {slug} {etiqueta} {item_id}: se cambiaría {actual} -> {nuevo}")
            continue
        # en los "productos de usuario" el título sale de family_name, que tiene su propia ruta
        for ruta, campo in (("/family_name", "family_name"), ("", "family_name"), ("", "title")):
            try:
                api("PUT", f"/items/{item_id}{ruta}", json={campo: nuevo})
                it = api("GET", f"/items/{item_id}")
                cambiados.append((slug, item_id))
                print(f"TITULO {slug} {etiqueta} {item_id}: {actual} -> {it.get('title')} [{it.get('status')} {it.get('sub_status')}]")
                break
            except ErrorML as e:
                error = e
        else:
            fallas.append(slug)
            print(f"TITULO {slug} {etiqueta} {item_id}: ML no dejó cambiarlo ({str(error)[:200]})")
    print(f"TITULO fallas: {fallas or 'ninguna'}")
    # ML revisa el aviso segundos después: el 30/12/2026 frenó dos porque el color de la ficha no era el de la portada
    if cambiados:
        time.sleep(45)
        frenados = [(s, i) for s, i in cambiados if api("GET", f"/items/{i}").get("status") == "under_review"]
        if frenados:
            novedades.anotar("ml", f"Mercado Libre frenó {len(frenados)} avisos al cambiarles el título. Los reviso.")
            raise SystemExit(f"TITULO frenados por ML después del cambio: {frenados}")


def reporte():
    """Visitas (7 días), preguntas y ventas de cada aviso: va al Telegram y a contenido/ml-reporte.json
    (lo usa el resumen de los lunes). Solo números, sin datos de compradores."""
    estado = cargar()
    filas = []
    for slug, etiqueta, item_id, n in avisos_publicados(estado):
        fila = {"producto": slug, "pack": etiqueta, "item_id": item_id}
        try:
            it = api("GET", f"/items/{item_id}")
            fila.update(estado_ml=it.get("status"), precio=it.get("price"), vendidos=it.get("sold_quantity", 0))
            fila["visitas_7d"] = api("GET", f"/items/{item_id}/visits/time_window",
                                     params={"last": 7, "unit": "day"}).get("total_visits", 0)
            fila["preguntas"] = api("GET", "/questions/search", params={"item": item_id, "api_version": 4}).get("total", 0)
        except ErrorML as e:
            fila["error"] = str(e)[-120:]
        filas.append(fila)
    (RAIZ / "contenido" / "ml-reporte.json").write_text(json.dumps(
        {"fecha": datetime.now(ARG).strftime("%Y-%m-%d"), "avisos": filas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    lineas = [f"• {info_producto(f['producto'])['nombre']} {f['pack']}: {f.get('visitas_7d', '?')} visitas, "
              f"{f.get('preguntas', '?')} preguntas, {f.get('vendidos', '?')} vendidos" for f in filas]
    total = sum(f.get("visitas_7d") or 0 for f in filas)
    top = sorted(filas, key=lambda f: -(f.get("visitas_7d") or 0))[:3]
    novedades.anotar("reporte", f"Mercado Libre, últimos 7 días: {total} visitas, "
                     f"{sum(f.get('preguntas') or 0 for f in filas)} preguntas, {sum(f.get('vendidos') or 0 for f in filas)} vendidos en total. "
                     "Más vistos: " + ", ".join(f"{info_producto(f['producto'])['nombre']} {f['pack']} ({f.get('visitas_7d', 0)})" for f in top))
    if not CFG.get("auto_publicar"):
        telegram.enviar("📊 <b>Mercado Libre, últimos 7 días</b>\n" + "\n".join(lineas) + f"\n\nTotal: {total} visitas")


# ---------- ventas, preguntas y avisos ----------

# Feriados argentinos de fecha fija (mes-día). Los que se corren cambian cada año y no están.
FERIADOS = {"01-01", "03-24", "04-02", "05-01", "05-25", "06-20", "07-09", "12-08", "12-25"}


def dias_habiles(desde, n):
    d = desde
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5 and d.strftime("%m-%d") not in FERIADOS:
            n -= 1
    return d


def slug_de_item(estado, item_id):
    return next((s for s, p in estado["productos"].items() if p.get("item_id") == item_id), None)


def pack_de_item(estado, item_id):
    """(slug, unidades por pack) de un aviso, sea el principal o el pack de entrada."""
    for s, p in estado["productos"].items():
        if p.get("item_id") == item_id:
            return s, p.get("pack") or 1
        if (p.get("entrada") or {}).get("item_id") == item_id:
            return s, p["entrada"].get("pack") or 1
    return None, 1


def pedido_de_item(estado, item_id):
    """(datos guardados, pedido.yaml) si el aviso es de un pedido a medida; si no, (None, {})."""
    for nombre, p in (estado.get("pedidos") or {}).items():
        if p.get("item_id") == item_id:
            f = RAIZ / "pedidos" / nombre / "pedido.yaml"
            return p, (yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {})
    return None, {}


def procesar_orden(orden_id):
    estado = cargar()
    o = api("GET", f"/orders/{orden_id}")
    if o.get("status") not in ("paid", "confirmed"):
        return
    fecha = datetime.fromisoformat(o["date_created"]).astimezone(ARG)
    dias = max(CFG["dias_preparacion"], 1)
    lineas, productos, colores = [], [], []
    comision_total = filamento = 0
    for it in o.get("order_items", []):
        slug, pack = pack_de_item(estado, it["item"]["id"])
        medida = pedido_de_item(estado, it["item"]["id"])[1] if not slug else {}
        dias = max(dias, medida.get("dias") or 0)
        color = ", ".join(v.get("value_name", "") for v in it["item"].get("variation_attributes", [])
                          if v.get("id") == "COLOR") or medida.get("color") or "a confirmar por mensaje"
        unidades = it["quantity"] * pack
        comision_total += (it.get("sale_fee") or 0) * it["quantity"]
        if slug or medida.get("gramos"):
            filamento += costo_filamento(info_producto(slug) if slug else medida) * unidades
        productos.append(it["item"]["title"])
        colores.append(color)
        lineas.append(f"• {it['item']['title']} · {it['quantity']} × pack = <b>{unidades} unidades</b> · Color: <b>{color}</b>")
    limite = dias_habiles(fecha, dias)
    ganancia = o["total_amount"] - comision_total - filamento
    planilla("Ventas", o["id"], {
        "Orden": o["id"], "Fecha": fecha.strftime("%Y-%m-%d %H:%M"), "Producto": " + ".join(productos),
        "Unidades": sum(it["quantity"] for it in o.get("order_items", [])), "Color": " / ".join(colores),
        "Cobrado": o["total_amount"], "Comisión ML": round(comision_total), "Ganancia aprox.": round(ganancia),
        "Comprador": (o.get("buyer") or {}).get("nickname", ""), "Despachar antes de": limite.strftime("%Y-%m-%d"),
        "Estado": o["status"]})
    if not avisado("orden", o["id"]):
        telegram.enviar("🛒 <b>¡Venta en Mercado Libre!</b>\n" + "\n".join(lineas) +
                        f"\nCobrado: {plata(o['total_amount'])} · te quedan aprox. {plata(ganancia)}\n\n"
                        f"<b>Imprimí y despachá antes del {limite.strftime('%d/%m')}</b>.\n"
                        "La etiqueta está en la app de Mercado Libre > Ventas.")
        # al resumen va solo el producto (nada del comprador: el repo es público)
        novedades.anotar("venta", "Venta en ML: " + " + ".join(productos), ya_avisado=True)
        marcar_avisado("orden", o["id"])
    print("orden procesada")


def toca_recordar(previo, ahora=None):
    """Una pregunta sin responder se recuerda a las 3 horas y después cada 12, de 8 a 22 h."""
    ahora = ahora or datetime.now(ARG)
    horas = (ahora.timestamp() - previo["ts"]) / 3600
    return 8 <= ahora.hour < 22 and horas >= (3 if previo["n"] == 1 else 12)


RESPUESTAS_POR_DIA = 30   # tope de lo que el agente contesta solo en el descanso


def respondidas_hoy():
    hoy = datetime.now(ARG).date()
    return sum(bool(v.get("respondida")) and datetime.fromtimestamp(v["ts"], ARG).date() == hoy
               for v in (cargar().get("avisados") or {}).values())


def marcar_respuesta(pregunta_id, respondida=False):
    """Durante el descanso cada pregunta se mira una sola vez: contestada o dejada para el dueño."""
    marcar_avisado("respuesta", pregunta_id)
    if respondida:
        estado = cargar()
        estado["avisados"][_clave_aviso("respuesta", pregunta_id)]["respondida"] = True
        guardar(estado)


def datos_de_respuesta(item_id, item):
    """(ficha, aviso) para preguntas_ml.responder. Un pedido a medida o un aviso desconocido no tienen ficha."""
    estado = cargar()
    slug, n = pack_de_item(estado, item_id)
    if not slug:
        return None, item
    p = estado["productos"][slug]
    entrada_ = p.get("entrada") or {}
    otro, m = ((entrada_.get("item_id"), entrada_.get("pack")) if item_id == p.get("item_id")
               else (p.get("item_id"), p.get("pack")))
    aviso = {**item, "_pack": n}
    if otro:
        try:
            if api("GET", f"/items/{otro}").get("status") == "active":
                aviso["_otro_pack"] = m or 1
        except (ErrorML, requests.RequestException):
            pass   # sin confirmar que está publicado no se la nombra
    return info_producto(slug), aviso


def contestar_en_descanso(q, item, v):
    """Contesta lo que se sabe de la ficha; el resto queda para el dueño. El texto nunca va a los logs (son públicos)."""
    titulo_, texto = item.get("title", ""), q.get("text", "")
    respuesta, tema = None, "tope del día"
    if respondidas_hoy() < RESPUESTAS_POR_DIA:
        try:
            respuesta, tema = preguntas_ml.responder(texto, *datos_de_respuesta(q["item_id"], item), v)
        except Exception as e:   # una ficha rara no puede dejar la pregunta sin avisar
            print("no pude armar la respuesta:", type(e).__name__)
    fallo_ = False
    if respuesta:
        try:
            api("POST", "/answers", json={"question_id": q["id"], "text": respuesta})
        except (ErrorML, requests.RequestException):
            try:
                if api("GET", f"/questions/{q['id']}").get("status") == "ANSWERED":
                    marcar_respuesta(q["id"])
                    print("pregunta ya respondida")
                    return
            except (ErrorML, requests.RequestException):
                pass
            fallo_ = True
    contestada = bool(respuesta) and not fallo_
    marcar_respuesta(q["id"], contestada)   # antes del Telegram: si ese falla, no se contesta dos veces
    marcar_avisado("pregunta", q["id"])
    sobre = f"Pregunta sobre <i>{html.escape(titulo_)}</i>"
    if contestada:
        telegram.enviar(f"✅ <b>Contesté en ML</b>: «{html.escape(texto)}»\n{sobre}\n\nRespuesta: «{html.escape(respuesta)}»")
    else:
        falla = "\n⚠️ Quise contestarla y Mercado Libre no lo aceptó." if fallo_ else ""
        telegram.enviar(f"🟡 <b>MENSAJE DE ML</b> quedó para vos ({v['vuelve_corto']}): «{html.escape(texto)}»\n{sobre}{falla}")
    novedades.anotar("pregunta", f"Pregunta en ML sobre {titulo_}", ya_avisado=True)
    planilla("Preguntas", q["id"], {"Id": q["id"], "Fecha": q.get("date_created", "")[:16].replace("T", " "), "Producto": titulo_,
                                    "Pregunta": texto, "Estado": "contestada por el agente" if contestada else "sin responder"})
    print(f"pregunta contestada: {tema}" if contestada else "quedó para el dueño")


def procesar_pregunta(pregunta_id):
    v = vacaciones.datos()
    descansa = bool(v) and not v["previo"]   # el dueño no está: sin recordatorios
    contesta = descansa and (CONFIG.get("vacaciones") or {}).get("responder_ml")
    previo = avisado("pregunta", pregunta_id)
    if contesta:
        if avisado("respuesta", pregunta_id):
            return
    elif previo and (descansa or not toca_recordar(previo)):
        return
    q = api("GET", f"/questions/{pregunta_id}")
    if q.get("status") != "UNANSWERED":
        return
    item = api("GET", f"/items/{q['item_id']}")
    if contesta:
        contestar_en_descanso(q, item, v)
        return
    titulo_ = item.get("title", "")
    # la primera línea es lo que se lee en la notificación del celular (pedido del dueño, 23/12/2026)
    if not previo:
        telegram.enviar(f"🟡 <b>MENSAJE DE ML</b>: «{html.escape(q.get('text', ''))}»\n"
                        f"Pregunta sobre <i>{html.escape(titulo_)}</i>\n\nRespondela en la app de Mercado Libre > "
                        "Preguntas. Si querés, pasame la captura y te armo la respuesta.")
        novedades.anotar("pregunta", f"Pregunta en ML sobre {titulo_}", ya_avisado=True)
    else:
        telegram.enviar(f"⏰ <b>MENSAJE DE ML sin responder</b>: «{html.escape(q.get('text', ''))}»\n"
                        f"Pregunta sobre <i>{html.escape(titulo_)}</i>\n\nApp de Mercado Libre > Preguntas.")
    marcar_avisado("pregunta", q["id"])
    planilla("Preguntas", q["id"], {"Id": q["id"], "Fecha": q.get("date_created", "")[:16].replace("T", " "),
                                    "Producto": titulo_, "Pregunta": q.get("text", ""), "Estado": "sin responder"})
    print("pregunta procesada")


def procesar_mensajes():
    """Mensajes sin leer de compradores (chat de una venta). mark_as_read=false: siguen sin leer para el dueño."""
    sin_leer = api("GET", "/messages/unread", params={"role": "seller", "tag": "post_sale"}).get("results") or []
    for m in sin_leer:
        ruta = m.get("resource") or ""
        if not re.fullmatch(r"/packs/\d+/sellers/\d+", ruta):
            continue
        texto, clave = "", f"{ruta}:{m.get('count')}"
        try:
            chat = api("GET", f"/messages{ruta}", params={"tag": "post_sale", "mark_as_read": "false"})
            yo = str(cargar().get("user_id"))
            suyos = [x for x in chat.get("messages") or [] if str((x.get("from") or {}).get("user_id")) != yo]
            if suyos:
                ultimo = max(suyos, key=lambda x: (x.get("message_date") or {}).get("created") or "")
                clave = ultimo.get("id") or clave
                t = ultimo.get("text")
                texto = t if isinstance(t, str) else (t or {}).get("plain", "")
        except ErrorML as e:
            print(f"mensaje sin texto: {str(e)[:120]}")
        if avisado("mensaje", clave):
            continue
        telegram.enviar(f"🟡 <b>MENSAJE DE ML</b> (chat de una venta): «{html.escape(texto or 'abrilo para leerlo')}»\n\n"
                        "Respondelo en la app de Mercado Libre > Ventas.")
        marcar_avisado("mensaje", clave)
    print(f"chats de ventas con mensajes sin leer: {len(sin_leer)}")


def avisos():
    """Cada 15 minutos (lo lanza publicar.yml): preguntas, mensajes de compradores y ventas nuevas al Telegram."""
    if not CFG["activo"] or not cargar().get("user_id"):
        return
    estado = cargar()
    preguntas = api("GET", "/questions/search", params={"seller_id": estado["user_id"], "status": "UNANSWERED",
                                                         "api_version": 4}).get("questions") or []
    print(f"preguntas sin responder: {len(preguntas)}")
    errores = []
    for nombre, tarea in [("pregunta", lambda i=q["id"]: procesar_pregunta(i)) for q in preguntas] + \
                         [("mensajes", procesar_mensajes), ("ventas", ventas_nuevas)]:
        try:  # que una falla no deje sin avisar lo demás
            tarea()
        except (ErrorML, requests.RequestException) as e:
            errores.append(f"{nombre}: {str(e)[:200]}")
    if errores:
        raise SystemExit("; ".join(errores))


def ventas_nuevas():
    desde = (datetime.now(ARG) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S.000-03:00")
    ordenes = api("GET", "/orders/search", params={"seller": cargar()["user_id"], "order.status": "paid",
                                                   "order.date_created.from": desde, "sort": "date_desc"})
    for o in ordenes.get("results") or []:
        if not avisado("orden", o["id"]):
            procesar_orden(o["id"])


def notificaciones():
    """Manda un aviso de prueba al Telegram y muestra cómo está configurado en la app de ML el aviso instantáneo (sin mostrar la dirección)."""
    app = app_id()
    telegram.enviar("🟡 <b>MENSAJE DE ML</b> · 🟣 <b>MENSAJE DE IG</b>\nPrueba: así te van a llegar los avisos al celular.")
    d = api("GET", f"/applications/{app}")
    url, mia = d.get("notifications_callback_url") or "", os.environ.get("DRIVE_WEBAPP_URL") or ""
    print("aviso instantáneo:", "sin dirección" if not url else "dirección correcta" if url == mia else
          "dirección DISTINTA a la del Apps Script actual", "| temas:", d.get("notifications_topics"),
          "| permisos:", d.get("scopes"))
    try:
        perdidas = api("GET", "/missed_feeds", params={"app_id": app}).get("messages") or []
        print("avisos que ML no pudo entregar:", len(perdidas),
              sorted({(x.get("topic"), (x.get("response") or {}).get("http_code")) for x in perdidas}, key=str)[:12])
    except ErrorML as e:
        print("missed_feeds:", str(e)[:200])


def procesar_aviso(item_id):
    estado = cargar()
    slug = slug_de_item(estado, item_id)
    p = estado["productos"][slug] if slug else pedido_de_item(estado, item_id)[0]
    if not p:
        return
    item = api("GET", f"/items/{item_id}")
    if item.get("status") != p.get("status_ml"):
        vendido = not slug and "out_of_stock" in (item.get("sub_status") or [])  # un pedido tiene una sola unidad
        if item.get("status") in ("paused", "closed", "under_review", "inactive") and not vendido:
            motivo = ", ".join(item.get("sub_status") or []) or "sin detalle"
            novedades.anotar("falla", f"<b>Tu publicación cambió a «{item['status']}»</b>: {item.get('title', '')}\n"
                             f"Motivo: {motivo}\n<a href=\"{item.get('permalink', '')}\">Ver publicación</a>")
        p["status_ml"] = item.get("status")
        guardar(estado)
    print("aviso procesado")


def evento(topic, recurso):
    rid = recurso.rstrip("/").split("/")[-1]
    if topic in ("orders_v2", "orders"):
        procesar_orden(rid)
    elif topic == "questions":
        procesar_pregunta(rid)
    elif topic == "items":
        procesar_aviso(rid)
    elif topic in ("claims", "post_purchase"):
        telegram.enviar("🚨 <b>Se abrió un reclamo en una venta de Mercado Libre.</b>\n"
                        "Revisalo hoy en la app (Ventas > Reclamos): responder rápido evita que afecte tu reputación.")
    elif topic == "messages":
        procesar_mensajes()
    print(f"evento {topic} ok")


def revisar():
    """Red de seguridad por si se pierde una notificación: renueva el permiso y repasa ventas y preguntas."""
    if not CFG["activo"] or not os.environ.get("ML_REFRESH_TOKEN") or not cargar().get("user_id"):
        print("Mercado Libre no está activo")
        return
    token(margen=3 * 3600)
    avisos()
    estado = cargar()
    for p in [*estado["productos"].values(), *(estado.get("pedidos") or {}).values()]:
        if p.get("item_id"):
            procesar_aviso(p["item_id"])
    descanso()
    print("revisión ok")


def copia_de_aviso(item_id):
    """Un aviso existente de la cuenta convertido en algo que se puede volver a validar."""
    it = api("GET", f"/items/{item_id}")
    return {
        "family_name": it.get("family_name") or it["title"], "category_id": it["category_id"],
        "price": it["price"], "currency_id": it["currency_id"], "available_quantity": 1,
        "buying_mode": it["buying_mode"], "condition": it["condition"], "listing_type_id": it["listing_type_id"],
        "pictures": [{"source": f["secure_url"]} for f in it.get("pictures") or []][:6],
        "attributes": [{"id": a["id"], "value_name": a["value_name"]} for a in it.get("attributes") or []
                       if a.get("value_name")],
        "sale_terms": [{"id": t["id"], "value_name": t["value_name"]} for t in it.get("sale_terms") or []
                       if t.get("value_name")],
        "shipping": {k: it["shipping"][k] for k in ("mode", "local_pick_up", "free_shipping", "logistic_type")
                     if k in it["shipping"]},
    }


def probar(slug):
    """Valida el aviso con distintas variantes, sin publicar nada (para diagnosticar errores de ML).

    Compara contra un aviso que ya está activo en la cuenta (publicado a mano en la web) cambiando una cosa
    por vez, para encontrar qué hace que ML no acepte el envío."""
    import copy
    estado = cargar()
    p, info = estado["productos"][slug], info_producto(slug)
    ids = api("GET", f"/users/{estado['user_id']}/items/search", params={"status": "active"}).get("results") or []
    nuestro, _ = armar_item(slug, p, info, up=True)
    pruebas = {"nuestro (up)": nuestro}
    if ids:
        ref = copia_de_aviso(ids[0])
        ajenos = {"BRAND", "MODEL", "GTIN", "EMPTY_GTIN_REASON", "SELLER_PACKAGE_LENGTH", "SELLER_PACKAGE_WIDTH",
                  "SELLER_PACKAGE_HEIGHT", "SELLER_PACKAGE_WEIGHT", "VALUE_ADDED_TAX", "IMPORT_DUTY"}
        paquete = [a for a in ref["attributes"] if a["id"].startswith("SELLER_PACKAGE")]
        pruebas.update({
            f"aviso de la web ({ids[0]}) tal cual": ref,
            "aviso de la web en nuestra categoría": {**ref, "category_id": p["categoria"],
                                                     "attributes": [a for a in ref["attributes"] if a["id"] in ajenos]},
            "nuestro + envío del aviso web": {**nuestro, "shipping": ref["shipping"]},
            "nuestro + tipo del aviso web": {**nuestro, "listing_type_id": ref["listing_type_id"]},
            "nuestro + paquete del aviso web": {**nuestro, "attributes": [a for a in nuestro["attributes"]
                                                if not a["id"].startswith("SELLER_PACKAGE")] + paquete},
            "nuestro + envío, tipo y paquete del web": {**nuestro, "shipping": ref["shipping"],
                                                        "listing_type_id": ref["listing_type_id"],
                                                        "attributes": [a for a in nuestro["attributes"]
                                                                       if not a["id"].startswith("SELLER_PACKAGE")] + paquete},
            "nuestro en categoría Golf > Otros (MLA1347)": {**nuestro, "category_id": "MLA1347"},
        })
    for nombre, item in pruebas.items():
        try:
            avisos = validar(copy.deepcopy(item))
            print(f"OK    {nombre}" + (f" (advertencias: {'; '.join(avisos)})" if avisos else ""))
        except ErrorML as e:
            print(f"FALLA {nombre}: {str(e)[-220:]}")
    print("envío nuestro:", nuestro["shipping"], "| paquete:", [a for a in nuestro["attributes"]
                                                                 if a["id"].startswith("SELLER_PACKAGE")])


def diagnostico():
    """Datos técnicos de la cuenta (sin datos personales) para ver qué falta habilitar."""
    estado = cargar()
    uid = estado["user_id"]
    yo = api("GET", "/users/me")
    print("site_status:", yo.get("status", {}).get("site_status"),
          "| sell:", (yo.get("status", {}).get("sell") or {}).get("allow"),
          "| codes:", (yo.get("status", {}).get("sell") or {}).get("codes"))
    print("shipping_modes:", yo.get("shipping_modes"))
    try:
        pref = api("GET", f"/users/{uid}/shipping_preferences")
        print("modos de envío:", pref.get("modes"))
        print("logísticas:", [(l.get("mode"), [t.get("type") for t in l.get("types", [])]) for l in pref.get("logistics", [])])
        print("preferencias completas:", json.dumps({k: v for k, v in pref.items() if k != "logistics"}, ensure_ascii=False))
    except ErrorML as e:
        print("shipping_preferences:", e)
    # avisos de la cuenta (ej: uno publicado a mano en la web): cómo quedó su envío, para copiarlo
    ids = api("GET", f"/users/{uid}/items/search", params={"limit": 20}).get("results") or []
    print("avisos en la cuenta:", len(ids))
    for item_id in ids:
        it = api("GET", f"/items/{item_id}")
        print(f"- {item_id} [{it.get('status')} {it.get('sub_status')}] {it.get('title')} | {it.get('category_id')} {it.get('listing_type_id')}"
              f" | ${it.get('price')} | family_name: {it.get('family_name')} | user_product: {it.get('user_product_id')}")
        print("  shipping:", json.dumps(it.get("shipping"), ensure_ascii=False))
        print("  tags:", it.get("tags"), "| salud:", it.get("health"), "| channels:", it.get("channels"))
        print("  atributos:", [(a["id"], a.get("value_name")) for a in it.get("attributes") or []])


def envios():
    """Solo lectura: qué avisos a la venta no tienen Mercado Envíos (al comprador le sale "coordinar con el vendedor"),
    y si el precio publicado es el calculado."""
    con = 0
    for slug, p in cargar()["productos"].items():
        for item_id in [i for i in (p.get("item_id"), (p.get("entrada") or {}).get("item_id")) if i]:
            it = api("GET", f"/items/{item_id}")
            sh = it.get("shipping") or {}
            n = p["pack"] if item_id == p.get("item_id") else p["entrada"]["pack"]
            fila = next((f["precio"] for f in p.get("calculo") or [] if f["pack"] == n), None)
            print(f"  {slug} x{n} ${it.get('price')} {'ok' if it.get('price') == fila else f'PRECIO DISTINTO, esperado {fila}'}")
            if sh.get("mode") == "me2":
                con += 1
                continue
            print(f"SIN MERCADO ENVÍOS: {slug} {item_id} [{it.get('status')}] {it.get('category_id')} ${it.get('price')} "
                  f"| {sh.get('mode')} retiro={sh.get('local_pick_up')} {sh.get('tags')}")
    print(f"con Mercado Envíos: {con}")


def envio_propio():
    """Solo lectura: avisos a la venta donde el envío gratis lo paga el dueño, cuánto le cuesta y qué precio tendrían con
    el envío sumado. Al final, los que hoy cobran el envío aparte: qué precio tendrían con envío gratis (es lo que ML pide
    para subirles el puntaje). No cambia nada."""
    opcionales = []
    estado, uid = cargar(), api("GET", "/users/me")["id"]
    for slug, etiqueta, item_id, n in avisos_publicados(estado):
        it = api("GET", f"/items/{item_id}")
        sh, precio = it.get("shipping") or {}, it.get("price") or 0
        if it.get("status") == "active" and sh.get("mode") == "me2" and not sh.get("free_shipping"):
            opcionales.append((slug, etiqueta, item_id, n, it["category_id"], precio))
        if it.get("status") != "active" or not (sh.get("free_shipping") or precio >= CFG["umbral_envio_gratis"] * 0.9):
            continue
        info, cat = info_producto(slug), it["category_id"]
        dims = dimensiones(info, n)
        try:
            costo = cotizar_envio(precio, dims, uid)
        except ErrorML as e:
            costo = str(e)[-120:]
        fila = next((f for f in estado["productos"][slug].get("calculo") or [] if f["pack"] == n), {})
        ya = f" | OJO: el precio de hoy YA incluye {plata(fila['envio_sumado'])} de envío" if fila.get("envio_sumado") else ""
        final, com, env = con_envio_sumado(precio, cat, info, n, uid)
        print(f"AVISO {slug} {etiqueta} x{n} {item_id} {cat} | {sh.get('mode')} gratis={sh.get('free_shipping')} | hoy {plata(precio)} "
              f"| paquete {dims} | envío ML {costo} | con envío sumado {plata(final)} (comisión {plata(com)}, envío {plata(env)}){ya}")
    for slug, etiqueta, item_id, n, cat, precio in opcionales:
        final, com, env = con_envio_sumado(precio, cat, info_producto(slug), n, uid, siempre=True)
        print(f"OPCIONAL {slug} {etiqueta} {item_id} | hoy {plata(precio)} | con envío gratis incluido {plata(final)} "
              f"(+{(final / precio - 1) * 100:.0f}%, envío {plata(env)})")


def sumar_envio(slugs):
    """Suma al precio de avisos YA publicados el envío gratis que hoy paga el dueño. Solo con su OK, y solo donde el aviso
    tiene Mercado Envíos y envío gratis. Si ya se sumó una vez, no lo vuelve a sumar."""
    from . import precios
    estado, uid = cargar(), api("GET", "/users/me")["id"]
    fallas = []
    for slug in slugs:
        p, info = estado["productos"][slug], info_producto(slug)
        fila = next(f for f in p["calculo"] if f["pack"] == p["pack"])
        it = api("GET", f"/items/{p['item_id']}")
        sh = it.get("shipping") or {}
        if fila.get("envio_sumado") or it.get("status") != "active" or sh.get("mode") != "me2" or not sh.get("free_shipping") \
                or it["price"] != fila["precio"]:
            print(f"{slug}: no se toca (sumado={fila.get('envio_sumado')} estado={it.get('status')} envío={sh.get('mode')} "
                  f"gratis={sh.get('free_shipping')} precio ML={it['price']} anotado={fila['precio']})")
            continue
        base = fila["precio"]
        final, com, env = con_envio_sumado(base, it["category_id"], info, p["pack"], uid)
        try:
            precios.subir_a_ml(p["item_id"], final)
        except ErrorML as e:
            print(f"{slug}: ML no aceptó el precio: {e}")
        real = api("GET", f"/items/{p['item_id']}")["price"]
        if real != final:
            fallas.append(slug)
            print(f"{slug}: FALLÓ, sigue en {plata(real)}")
            continue
        fila.update(precio=final, comision=round(com), envio=round(env), envio_sumado=final - base,
                    ganancia=round(final - com - env - fila["filamento"]))
        guardar(estado)
        print(f"PRECIO {slug} {p['item_id']}: {plata(base)} -> {plata(real)} (envío {plata(env)})")
    if fallas:
        raise SystemExit(f"Sin cambiar: {', '.join(fallas)}")


def actualizar_precio(slug, fijos=()):
    """Lleva a ML el precio de info.yaml (con el multiplicador y los descuentos de siempre) en el aviso principal y en el de
    entrada de UN producto. Para cuando cambian los gramos o el precio. Siempre con OK del dueño.
    `fijos` ("1=23300 2=42200"): el precio exacto que aprobó el dueño para cada pack, en lugar del de la fórmula."""
    from . import precios
    estado, info = cargar(), info_producto(slug)
    p = estado["productos"][slug]
    filas = calcular({**info, "ml_categoria": p["categoria"]}, api("GET", "/users/me")["id"])["filas"]
    for n, precio in (map(int, f.split("=")) for f in fijos):
        fila = next(f for f in filas if f["pack"] == n)
        com = round(comision(precio, p["categoria"]))
        fila.update(precio=precio, comision=com, ganancia=precio - com - fila["envio"] - fila["filamento"])
    fallas = []
    for aviso, item_id in ((p, p.get("item_id")), (p.get("entrada") or {}, (p.get("entrada") or {}).get("item_id"))):
        if not item_id:
            continue
        fila = next(f for f in filas if f["pack"] == aviso["pack"])
        antes = api("GET", f"/items/{item_id}")["price"]
        try:
            precios.subir_a_ml(item_id, fila["precio"])
        except ErrorML as e:
            print(f"{slug} x{aviso['pack']}: ML no aceptó el precio: {e}")
        it = api("GET", f"/items/{item_id}")
        print(f"PRECIO {slug} x{aviso['pack']} {item_id}: {plata(antes)} -> {plata(it['price'])} [{it.get('status')} {it.get('sub_status')}]")
        if it["price"] != fila["precio"]:
            fallas.append(f"x{aviso['pack']}")
        elif aviso is not p:
            aviso.update(precio=fila["precio"], ganancia=fila["ganancia"])
    if fallas:
        raise SystemExit(f"Sin cambiar: {', '.join(fallas)}")
    p["calculo"] = filas
    guardar(estado)


def recalcular_comisiones():
    """Pone al día la comisión y la ganancia anotadas de cada producto. Solo cambia nuestros números: ningún precio en ML."""
    estado, vistas = cargar(), {}
    for slug, p in estado["productos"].items():
        filas = p.get("calculo") or []
        for f in filas:
            clave = (f["precio"], p["categoria"])
            if clave not in vistas:
                vistas[clave] = comision(*clave)
            f["comision"] = round(vistas[clave])
            f["ganancia"] = round(f["precio"] - f["comision"] - f["envio"] - f["filamento"])
        ent = p.get("entrada") or {}
        fila = next((f for f in filas if f["pack"] == ent.get("pack")), None)
        if fila and fila["precio"] == ent.get("precio"):
            ent["ganancia"] = fila["ganancia"]
    guardar(estado)
    print(f"RECALCULADO: {len(vistas)} precios consultados")


def comisiones():
    """Solo lectura: cómo arma ML la comisión a distintos precios y con cuál de las dos cuentas coincide la que cobró en las
    ventas reales. El registro es público: no imprime montos de ventas ni compradores."""
    for precio in (14000, 20000, 30000, 32900, 33000, 45000):
        d = api("GET", f"/sites/{CFG['sitio']}/listing_prices", params={
            "price": precio, "listing_type_id": CFG["tipo_publicacion"], "category_id": "MLA412580"})
        d = d[0] if isinstance(d, list) else d
        print(f"COMISIÓN {precio}: sale_fee_amount={d.get('sale_fee_amount')} detalle={json.dumps(d.get('sale_fee_details'))}")
    desde = (datetime.now(ARG) - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S.000-03:00")
    for o in api("GET", "/orders/search", params={"seller": cargar()["user_id"], "order.date_created.from": desde}).get("results") or []:
        for it in o.get("order_items", []):
            d = api("GET", f"/sites/{CFG['sitio']}/listing_prices", params={
                "price": it["unit_price"], "listing_type_id": it.get("listing_type_id") or CFG["tipo_publicacion"],
                "category_id": it["item"]["category_id"]})
            d = d[0] if isinstance(d, list) else d
            real = it.get("sale_fee") or 0
            print(f"VENTA {o['date_created'][:10]}: cobrado/sale_fee_amount={real / (d.get('sale_fee_amount') or 1):.3f} "
                  f"cobrado/comision()={real / comision(it['unit_price'], it['item']['category_id']):.3f}")


def categorias_envio():
    """Solo lectura: qué categorías sugiere ML para los productos que todavía no están en ML y si de verdad dan Mercado
    Envíos (`shipping_preferences`, no la validación). Ojo: MLA1358 figura con me2 y sus avisos quedan
    sin envío; confirmar siempre con `accion=envios` después de publicar. `producto` = carpetas y/o categorías MLA...; vacío = todos."""
    pedidos = os.environ.get("PRODUCTO", "").split()
    estado = cargar()["productos"]
    slugs = [x for x in pedidos if not x.startswith("MLA")] or ([] if pedidos else sorted(
        d.parent.name for d in (RAIZ / "productos").glob("[!_]*/info.yaml")
        if d.parent.name not in estado and not info_producto(d.parent.name).get("descartado")))

    def envio(cat):
        try:
            d = api("GET", f"/categories/{cat}/shipping_preferences")
            return " ".join(f"{x.get('mode')}:{','.join(map(str, x.get('types') or []))}" for x in d.get("logistics") or []) or str(d)[:200]
        except ErrorML as e:
            return str(e)[-120:]

    for cat in [x for x in pedidos if x.startswith("MLA")]:
        print(f"CATEGORÍA {categoria({'ml_categoria': cat})} -> {envio(cat)}")
    for slug in slugs:
        info = info_producto(slug)
        print(f"PRODUCTO {slug} | {info['nombre']} | hoy {info.get('ml_categoria')}")
        vistas = set()
        for q in (f"{info['nombre']} golf", info["nombre"], info.get("ml_titulo") or ""):
            for c in api("GET", f"/sites/{CFG['sitio']}/domain_discovery/search", auth=False, params={"q": q, "limit": 5}) if q else []:
                if c["category_id"] not in vistas:
                    vistas.add(c["category_id"])
                    print(f"   {c['category_id']} {categoria({'ml_categoria': c['category_id']})[1]} -> {envio(c['category_id'])}")


def clips_ver():
    """Solo lectura: ¿esta cuenta puede manejar los videos (clips) de sus avisos por la API? Prueba leer los clips de un aviso
    propio con las rutas conocidas (la documentada es la de Global Selling). No sube nada."""
    item = cargar()["productos"]["rampa-de-velocidad-para-putt"]["item_id"]
    print(f"CLIPS cuenta: sitio={api('GET', '/users/me').get('site_id')}")
    for ruta in (f"/marketplace/items/{item}/clips", f"/items/{item}/clips"):
        try:
            print(f"CLIPS {ruta}: {json.dumps(api('GET', ruta))[:400]}")
        except ErrorML as e:
            print(f"CLIPS {ruta}: no -> {str(e)[:400]}")


def cobros():
    """Solo lectura: cuándo se libera la plata de las ventas de los últimos 30 días. El registro es público: no imprime
    montos, números de orden ni quién compró."""
    desde = (datetime.now(ARG) - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%S.000-03:00")
    for o in api("GET", "/orders/search", params={"seller": cargar()["user_id"], "order.date_created.from": desde,
                                                  "sort": "date_desc"}).get("results") or []:
        titulo = " + ".join(it["item"]["title"][:40] for it in o.get("order_items", []))
        print(f"VENTA {o['date_created'][:10]} {titulo} | orden={o.get('status')} etiquetas={[x for x in o.get('tags') or []]}")
        for pago in o.get("payments") or []:
            for base in ("https://api.mercadolibre.com/collections/", "https://api.mercadopago.com/v1/payments/"):
                r = requests.get(f"{base}{pago['id']}", headers={"Authorization": f"Bearer {token()}"}, timeout=30)
                if r.status_code < 400:
                    d = r.json()
                    d = d.get("collection", d)
                    print(f"   COBRO {d.get('status')} acreditado={str(d.get('date_approved'))[:10]} "
                          f"se_libera={str(d.get('money_release_date'))[:16]} liberacion={d.get('money_release_status')}")
                    break
                print(f"   {base.split('/')[2]}: {r.status_code}")


def preguntas():
    """Solo lectura: en qué avisos preguntaron últimamente y cómo tienen el envío. No imprime el texto ni quién preguntó."""
    estado = cargar()
    qs = api("GET", "/questions/search", params={"seller_id": estado["user_id"], "api_version": 4, "limit": 12,
                                                 "sort_fields": "date_created", "sort_types": "DESC"}).get("questions") or []
    for q in qs:
        it = api("GET", f"/items/{q['item_id']}")
        sh = it.get("shipping") or {}
        print(f"PREGUNTA {q.get('date_created', '')[:16]} {q.get('status')} | {q['item_id']} [{it.get('status')}] {it.get('title')} | "
              f"{it.get('category_id')} ${it.get('price')} stock={it.get('available_quantity')} | envío={sh.get('mode')} "
              f"gratis={sh.get('free_shipping')} | carpeta={slug_de_item(estado, q['item_id'])}")
    # lo que ve un comprador al poner su código postal en el aviso sin responder más nuevo (`producto` del workflow = CP)
    cp = os.environ.get("PRODUCTO", "").strip()
    cp = cp if re.fullmatch(r"\d{4}", cp) else "1425"
    for item_id in [q["item_id"] for q in qs if q.get("status") == "UNANSWERED"][:1]:
        try:
            r = api("GET", f"/items/{item_id}/shipping_options", params={"zip_code": cp})
            for o in r.get("options") or []:
                print(f"ENVÍO QUE VE EL COMPRADOR {item_id}: {o.get('name')} {plata(o.get('cost') or 0)} (lista {plata(o.get('list_cost') or 0)}) "
                      f"llega {str((o.get('estimated_delivery_time') or {}).get('date'))[:10]}")
        except ErrorML as e:
            print(f"ENVÍO QUE VE EL COMPRADOR {item_id}: {str(e)[:300]}")


def cotizar(paquete, precio, cat):
    """Solo lectura: envío a cargo nuestro y comisión de un pedido a medida. `paquete`: 'LxAxH,gramos'. No imprime datos de la cuenta."""
    precio, yo = int(precio), api("GET", "/users/me")["id"]
    envio = api("GET", f"/users/{yo}/shipping_options/free", params={"dimensions": paquete, "item_price": precio}).get("coverage", {}).get("all_country", {}).get("list_cost", 0)
    com = comision(precio, cat)
    final = redondear(precio + envio / (1 - com / precio))
    print(f"PEDIDO {paquete} {plata(precio)}: envío {plata(envio)} | comisión {plata(com)} | precio con el envío sumado {plata(final)} "
          f"(comisión {plata(comision(final, cat))})")


def pedido(nombre, publicar_=False, corregir=False):
    """Publicación única para un pedido a medida (pedidos/<nombre>/pedido.yaml). Sin `publicar_` solo la valida en ML.
    No toca el catálogo: queda anotada aparte en el estado para no publicarla dos veces."""
    estado, dir_ = cargar(), RAIZ / "pedidos" / nombre
    ya = estado.get("pedidos", {}).get(nombre)
    if ya:
        it = api("GET", f"/items/{ya['item_id']}")
        sh = it.get("shipping") or {}
        print(f"PEDIDO {nombre}: ya está publicado: {ya['item_id']} [{it.get('status')} {it.get('sub_status')}] ${it.get('price')} "
              f"stock={it.get('available_quantity')} fotos={len(it.get('pictures') or [])} envío={sh.get('mode')} gratis={sh.get('free_shipping')}")
        print(f"  creado {it.get('date_created')} | cambiado {it.get('last_updated')} | tags {it.get('tags')} | canales {it.get('channels')} "
              f"| catálogo {it.get('catalog_listing')} | producto {it.get('user_product_id')} | link {it.get('permalink')}")
        try:  # el link como lo ve alguien sin entrar a su cuenta
            r = requests.get(it["permalink"], timeout=20, headers={"User-Agent": "Mozilla/5.0"})
            print(f"  link público: {[x.status_code for x in r.history] + [r.status_code]} -> {r.url[:160]}")
        except requests.RequestException as e:
            print(f"  link público: no se pudo abrir ({type(e).__name__})")
        if it.get("status") != "active":
            motivos(estado["user_id"], ya["item_id"])
        if corregir:  # ML frenó el aviso o cambió el armado: fotos y descripción nuevas en el mismo aviso
            d = yaml.safe_load((dir_ / "pedido.yaml").read_text(encoding="utf-8"))
            api("PUT", f"/items/{ya['item_id']}", json={"pictures": [{"id": subir_foto(x)} for x in sorted(dir_.glob("[0-9]*.jpg"))]})
            api("PUT", f"/items/{ya['item_id']}/description", json={"plain_text": d["descripcion"]})
            it = api("GET", f"/items/{ya['item_id']}")
            print(f"PEDIDO {nombre}: corregido, {len(it.get('pictures') or [])} fotos [{it.get('status')} {it.get('sub_status')}]")
            return
        if publicar_ and "picture_download_pending" in (it.get("sub_status") or []):  # ML no bajó las fotos: van directo
            api("PUT", f"/items/{ya['item_id']}", json={"pictures": [{"id": subir_foto(x)} for x in sorted(dir_.glob("[0-9]*.jpg"))]})
            it = api("GET", f"/items/{ya['item_id']}")
            print(f"PEDIDO {nombre}: fotos subidas directo [{it.get('status')} {it.get('sub_status')}]")
        return
    if corregir:
        raise SystemExit(f"PEDIDO {nombre}: todavía no está publicado, no hay nada que corregir")
    d = yaml.safe_load((dir_ / "pedido.yaml").read_text(encoding="utf-8"))
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    medidas, peso = d["paquete"].split(",")
    largo, ancho, alto = medidas.split("x")
    datos = {"BRAND": "GolfCraft3D", "MODEL": d["modelo"], "COLOR": d["color"], "MATERIAL": "Plástico",
             "SELLER_PACKAGE_LENGTH": f"{largo} cm", "SELLER_PACKAGE_WIDTH": f"{ancho} cm",
             "SELLER_PACKAGE_HEIGHT": f"{alto} cm", "SELLER_PACKAGE_WEIGHT": f"{peso} g"}
    atributos = {a["id"]: a for a in api("GET", f"/categories/{d['categoria']}/attributes", auth=False)}
    item = {
        "family_name": d["titulo"], "category_id": d["categoria"], "price": d["precio"], "currency_id": "ARS",
        "available_quantity": d["stock"], "buying_mode": "buy_it_now", "condition": "new",
        "listing_type_id": CFG["tipo_publicacion"],
        "sale_terms": [{"id": "MANUFACTURING_TIME", "value_name": f"{d['dias']} días"}],
        "shipping": {"mode": "me2", "local_pick_up": False, "free_shipping": d["precio"] >= CFG["umbral_envio_gratis"]},
        "pictures": [{"source": f"https://raw.githubusercontent.com/{REPO}/{sha}/pedidos/{nombre}/{x.name}"}
                     for x in sorted(dir_.glob("[0-9]*.jpg"))],
        "attributes": [{"id": k, "value_name": v} for k, v in datos.items()] + [{"id": "EMPTY_GTIN_REASON", "value_id": GTIN_SIN_CODIGO}],
    }
    item["attributes"] += atributos_principales({"nombre": d["modelo"], "colores": [d["color"].lower()], "gramos": int(peso)},
                                                1, atributos, {a["id"] for a in item["attributes"]})
    item["attributes"] += [{"id": k, "value_name": v} for k, v in (("VALUE_ADDED_TAX", CFG.get("iva")),
                           ("IMPORT_DUTY", CFG.get("impuesto_interno"))) if k in atributos and v]
    try:
        for aviso in validar(item):
            print(f"PEDIDO aviso de ML: {aviso}")
    except ErrorML as e:
        raise SystemExit(f"PEDIDO {nombre}: ML no lo acepta: {str(e)[:900]}")
    com = comision(d["precio"], d["categoria"])
    print(f"PEDIDO {nombre}: ML lo acepta. {plata(d['precio'])}, comisión {plata(com)}, fotos {len(item['pictures'])}")
    if not publicar_:
        return
    item["pictures"] = [{"id": subir_foto(x)} for x in sorted(dir_.glob("[0-9]*.jpg"))]
    nuevo = api("POST", "/items", json=item)
    estado.setdefault("pedidos", {})[nombre] = {"item_id": nuevo["id"], "link": nuevo.get("permalink", "")}
    guardar(estado)
    api("POST", f"/items/{nuevo['id']}/description", json={"plain_text": d["descripcion"]})
    it = api("GET", f"/items/{nuevo['id']}")
    sh = it.get("shipping") or {}
    print(f"PEDIDO PUBLICADO {it['id']} [{it.get('status')} {it.get('sub_status')}] {it.get('title')} ${it.get('price')} "
          f"stock={it.get('available_quantity')} envío={sh.get('mode')} gratis={sh.get('free_shipping')} {it.get('permalink')}")


def arbol_envio():
    """Solo lectura: qué categorías finales de cada rama dan Mercado Envíos según su configuración. `producto` = categorías
    raíz (MLA...). Primero muestra, con avisos nuestros, si esa configuración coincide con lo que pasa de verdad."""
    from concurrent.futures import ThreadPoolExecutor

    def ficha(cat):
        c = api("GET", f"/categories/{cat}")
        st = c.get("settings") or {}
        try:
            pref = api("GET", f"/categories/{cat}/shipping_preferences")
            log = " ".join(sorted({f"{x.get('mode')}:{'/'.join(map(str, x.get('types') or []))}" for x in pref.get("logistics") or []}))
            extra = {k: v for k, v in pref.items() if k not in ("logistics", "category_id")}
        except ErrorML as e:
            log, extra = str(e)[-60:], {}
        return c, (f"modos={st.get('shipping_modes')} opciones={st.get('shipping_options')} perfil={st.get('shipping_profile')} "
                   f"dominio={st.get('catalog_domain')} publica={st.get('listing_allowed')} | {log} {json.dumps(extra)[:900]}")

    vistos = {}
    for slug, etiqueta, item_id, n in avisos_publicados(cargar()):
        it = api("GET", f"/items/{item_id}")
        vistos.setdefault((it["category_id"], it.get("domain_id")), []).append((it.get("shipping") or {}).get("mode"))
    for (cat, dom), modos in sorted(vistos.items()):
        print(f"REAL {cat} {dom} avisos={ {m: modos.count(m) for m in set(modos)} } | {ficha(cat)[1]}")

    def bajar(cat):
        c, texto = ficha(cat)
        if c.get("children_categories"):
            with ThreadPoolExecutor(6) as ex:
                return [x for r in ex.map(lambda h: bajar(h["id"]), c["children_categories"]) for x in r]
        return [f"HOJA {cat} {' > '.join(p['name'] for p in c['path_from_root'][1:])} | {texto}"]

    for raiz in os.environ.get("PRODUCTO", "").split():
        print("\n".join(bajar(raiz)))


def cambiar_categoria(slug, nueva):
    """Pasa el aviso de un producto a otra categoría y le pide Mercado Envíos (el mismo aviso: no crea ni cierra
    ninguno). Si ML no acepta el cambio, queda todo como estaba."""
    ent = cargar()["productos"][slug].get("entrada") or {}
    if _cambiar_categoria(slug, nueva, cargar()["productos"][slug]["item_id"]) and ent.get("item_id"):
        _cambiar_categoria(slug, nueva, ent["item_id"])  # el pack de entrada, solo si el principal aceptó


def sugeridas(it):
    """Categorías que ML sugiere hoy para el título del aviso, en orden. Es lo que usa para moderar: si la primera es otra,
    a los 5 minutos da de baja el aviso (28/12/2026: 6 avisos por pasarlos a categorías que ML no ponía primero)."""
    return [c["category_id"] for c in api("GET", f"/sites/{CFG['sitio']}/domain_discovery/search", auth=False,
                                          params={"q": it.get("title"), "limit": 4})]


def cambiar_categorias(nueva, slugs):
    """Varios productos a la misma categoría, de a uno. Después de cada uno espera y mira si ML lo frenó: si alguno no
    acepta o queda sin estar activo, corta ahí y no toca los siguientes."""
    for slug in slugs:
        p = cargar()["productos"][slug]
        for item_id in [x for x in (p["item_id"], (p.get("entrada") or {}).get("item_id")) if x]:
            if not _cambiar_categoria(slug, nueva, item_id):
                raise SystemExit(f"CORTO en {slug}: {item_id} no cambió de categoría")
            time.sleep(25)
            it = api("GET", f"/items/{item_id}")
            print(f"CONTROL {slug} {item_id}: [{it.get('status')} {it.get('sub_status')}] {it.get('category_id')} ${it.get('price')}")
            if it.get("status") != "active":
                raise SystemExit(f"CORTO en {slug}: {item_id} quedó {it.get('status')}")


def pasar_con_envio(slugs):
    """Pasa cada producto a la categoría de su info.yaml > ml_categoria, le pide Mercado Envíos, completa la ficha de la
    categoría nueva y corrige el renglón de envío (OK del dueño 28/12/2026: todo aviso con Mercado Envíos). De a un aviso:
    si ML frena uno, corta ahí. Si la categoría no le da envío, lo devuelve a la que tenía."""
    for slug in slugs:
        info, p = info_producto(slug), cargar()["productos"][slug]
        nueva, vieja = info["ml_categoria"], p["categoria"]
        for item_id, n in ((p["item_id"], p["pack"]), ((p.get("entrada") or {}).get("item_id"), (p.get("entrada") or {}).get("pack"))):
            if not item_id:
                continue
            it = api("GET", f"/items/{item_id}")
            if it.get("status") != "active":
                print(f"PASE {slug} {item_id}: no está activo, no se toca")
                continue
            if sugeridas(it)[:1] != [nueva]:
                print(f"PASE {slug} {item_id}: ML no pone {nueva} primera para este título; no se toca (la daría de baja)")
                continue
            if not _cambiar_categoria(slug, nueva, item_id):
                print(f"PASE {slug} {item_id}: ML no aceptó la categoría {nueva}; queda como estaba")
                break
            time.sleep(8)
            it = api("GET", f"/items/{item_id}")
            if (it.get("shipping") or {}).get("mode") != "me2":
                print(f"PASE {slug} {item_id}: {nueva} no le dio Mercado Envíos; vuelve a {vieja}")
                _cambiar_categoria(slug, vieja, item_id)
                break
            atributos = {a["id"]: a for a in api("GET", f"/categories/{nueva}/attributes", auth=False)}
            ya = {a["id"] for a in it.get("attributes") or [] if a.get("value_name") or a.get("value_id")}
            ficha = [{"id": k, "value_name": str(v)} for k, v in (info.get("ml_ficha") or {}).items() if k in atributos]
            extra = ficha + atributos_principales(info, n, atributos, ya | {a["id"] for a in ficha})
            if extra:
                try:
                    api("PUT", f"/items/{item_id}", json={"attributes": extra})
                except ErrorML as e:
                    print(f"PASE {slug} {item_id}: ficha no se pudo: {str(e)[:300]}")
            time.sleep(330)  # ML modera unos 5 minutos después, no al instante
            it = api("GET", f"/items/{item_id}")
            print(f"PASE {slug} x{n} {item_id}: [{it.get('status')} {it.get('sub_status')}] {it.get('category_id')} "
                  f"${it.get('price')} envío={(it.get('shipping') or {}).get('mode')}")
            if it.get("status") != "active":
                raise SystemExit(f"CORTO en {slug}: {item_id} quedó {it.get('status')}")
    explicar_envio(slugs)


def _cambiar_categoria(slug, nueva, item_id):
    estado = cargar()
    p = estado["productos"][slug]

    def ver(momento):
        it = api("GET", f"/items/{item_id}")
        sh = it.get("shipping") or {}
        print(f"CATEGORÍA {momento}: {item_id} [{it.get('status')} {it.get('sub_status')}] {it.get('category_id')} "
              f"${it.get('price')} envío={sh.get('mode')} gratis={sh.get('free_shipping')} variantes={len(it.get('variations') or [])}")
        return it

    antes = ver("antes")
    try:
        # hay categorías con datos obligatorios propios (ej: Souvenirs): van en el mismo pedido, desde info.yaml > ml_ficha
        ids = {x["id"] for x in api("GET", f"/categories/{nueva}/attributes", auth=False)}
        ficha = [{"id": k, "value_name": str(v)} for k, v in (info_producto(slug).get("ml_ficha") or {}).items() if k in ids]
        api("PUT", f"/items/{item_id}", json={"category_id": nueva, **({"attributes": ficha} if ficha else {})})
    except ErrorML as e:
        print(f"CATEGORÍA: ML no aceptó el cambio: {str(e)[:700]}")
    it = ver("después del cambio")
    if it.get("category_id") != nueva:
        return False
    p["categoria"], p["categoria_nombre"] = nueva, categoria({"ml_categoria": nueva})[1]
    guardar(estado)
    if not a_convenir(info_producto(slug)) and (it.get("shipping") or {}).get("mode") != "me2":
        try:
            api("PUT", f"/items/{item_id}", json={"shipping": {
                "mode": "me2", "local_pick_up": False, "free_shipping": antes["price"] >= CFG["umbral_envio_gratis"]}})
        except ErrorML as e:
            print(f"CATEGORÍA: ML no aceptó el envío: {str(e)[:700]}")
        ver("final")
    return True


def activar_envios(slugs):
    """Pide a ML que active Mercado Envíos en los avisos de esos productos que no lo tienen (OK del dueño 23/12/2026).
    No toca los que van a convenir a propósito ni los pausados."""
    estado, bien, mal = cargar(), [], []
    for slug in slugs:
        p = estado["productos"][slug]
        if a_convenir(info_producto(slug)):
            print(f"{slug}: va a convenir a propósito, no se toca")
            continue
        for item_id in [i for i in (p.get("item_id"), (p.get("entrada") or {}).get("item_id")) if i]:
            it = api("GET", f"/items/{item_id}")
            if it.get("status") != "active" or (it.get("shipping") or {}).get("mode") == "me2":
                continue
            try:
                api("PUT", f"/items/{item_id}", json={"shipping": {
                    "mode": "me2", "local_pick_up": False, "free_shipping": it["price"] >= CFG["umbral_envio_gratis"]}})
            except ErrorML as e:
                print(f"{slug} {item_id}: ML no lo aceptó: {str(e)[:500]}")
            sh = api("GET", f"/items/{item_id}").get("shipping") or {}
            print(f"ENVÍO {slug} {item_id} ${it['price']}: {sh.get('mode')} gratis={sh.get('free_shipping')} {sh.get('tags')}")
            (bien if sh.get("mode") == "me2" else mal).append(item_id)
    print(f"ENVÍO resultado: activados {len(bien)}, siguen sin envío {len(mal)}")


def motivos(uid, item_id):
    """Imprime lo que dice ML sobre por qué frenó un aviso (solo lee)."""
    for ruta, params in ((f"/moderations/last_moderation/{item_id}-ITM", None),
                         (f"/moderations/last_moderation/{item_id}", None),
                         (f"/moderations/infractions/{uid}", {"related_item_id": item_id})):
        try:
            print(f"   {ruta.split('/')[2]}:", json.dumps(api("GET", ruta, params=params), ensure_ascii=False)[:1800])
        except ErrorML as e:
            print(f"   {ruta.split('/')[2]}: {e}")


def moderaciones():
    """Por qué están frenados los avisos que no están activos (solo lee). Prueba las rutas de moderación de ML y
    muestra estado, categoría, atributos y la categoría que sugiere ML hoy, para compararlas."""
    estado = cargar()
    uid = estado["user_id"]
    pedidos = [(n, "pedido", p["item_id"], 1) for n, p in (estado.get("pedidos") or {}).items()]
    for slug, etiqueta, item_id, n in [*avisos_publicados(estado), *pedidos]:
        try:
            it = api("GET", f"/items/{item_id}")
        except ErrorML as e:
            print(f"{slug} {etiqueta}: {e}")
            continue
        malo = it.get("status") != "active"
        print(f"{'!!' if malo else 'ok'} {slug} {etiqueta} {item_id} [{it.get('status')} {it.get('sub_status')}] "
              f"{it.get('category_id')} {it.get('domain_id')} | {it.get('title')} | modificado {it.get('last_updated')}")
        if not malo:
            continue
        print("   tags:", it.get("tags"), "| fotos:", len(it.get("pictures") or []),
              "| variantes:", len(it.get("variations") or []))
        print("   atributos:", [(a["id"], a.get("value_name")) for a in it.get("attributes") or [] if a.get("value_name")])
        motivos(uid, item_id)
        try:
            sug = api("GET", f"/sites/{CFG['sitio']}/domain_discovery/search", auth=False,
                      params={"q": it.get("title"), "limit": 4})
            print("   ML sugiere:", [(c.get("category_id"), c.get("category_name"), c.get("domain_name")) for c in sug])
        except ErrorML as e:
            print("   sugerencias:", e)


def por_corregir():
    """Todos los avisos de la cuenta que NO están activos, los haya publicado el agente o no, con el motivo de ML (solo
    lee). Es lo que la web de ML muestra como "Pendientes por corregir" e "Inactivas por incumplir políticas"."""
    estado = cargar()
    uid = estado["user_id"]
    nuestros = {i: f"{s} {e}" for s, e, i, _ in avisos_publicados(estado)}
    ids, desde = [], 0
    while True:
        r = api("GET", f"/users/{uid}/items/search", params={"limit": 50, "offset": desde})
        ids += r.get("results") or []
        desde += 50
        if desde >= min((r.get("paging") or {}).get("total") or 0, 1000):
            break
    cuenta = {}
    for item_id in ids:
        try:
            it = api("GET", f"/items/{item_id}")
        except ErrorML as e:
            print(f"{item_id}: {e}")
            continue
        sub, tags = it.get("sub_status") or [], it.get("tags") or []
        clave = f"{it.get('status')} {sub}"
        cuenta[clave] = cuenta.get(clave, 0) + 1
        raras = [t for t in tags if "moderation" in t or "poor_quality" in t or "incomplete" in t or "patch" in t]
        if (it.get("status") == "active" and not raras) or (it.get("status") == "closed" and "deleted" in sub):
            continue
        print(f"!! {item_id} [{clave}] {it.get('category_id')} | {it.get('title')} | {nuestros.get(item_id, 'fuera del registro')} "
              f"| modificado {it.get('last_updated')} | {raras}")
        if it.get("status") != "active":
            motivos(uid, item_id)
    print(f"{len(ids)} avisos en la cuenta:", cuenta)


def probar_categorias():
    """Para cada producto publicado, valida (sin publicar nada) las categorías que sugiere ML según el nombre, con
    Mercado Envíos y con envío a convenir. Sirve para elegir una categoría correcta: ML da de baja los avisos que
    están en otra (DOMAIN_WRONG_CATEG)."""
    import copy
    estado = cargar()
    for slug, p in estado["productos"].items():
        if p.get("estado") != "publicado":
            continue
        info = info_producto(slug)
        try:
            sug = api("GET", f"/sites/{CFG['sitio']}/domain_discovery/search", auth=False,
                      params={"q": f"{info['nombre']} golf", "limit": 4})
            print(f"{slug} [{p.get('status_ml')}] hoy en {p['categoria']} {p.get('categoria_nombre')}")
            for c in sug:
                res = []
                for modo in ("me2", "a_convenir"):
                    q = {**copy.deepcopy(p), "categoria": c["category_id"]}
                    try:
                        item, _ = armar_item(slug, q, {**info, "ml_envio": modo}, up=True)
                        validar(item)
                        res.append(f"{modo}: OK")
                    except ErrorML as e:
                        res.append(f"{modo}: {str(e)[-150:]}")
                print(f"   {c['category_id']} {c.get('category_name')} ({c.get('domain_name')}) -> " + " | ".join(res))
        except (ErrorML, KeyError, StopIteration, FileNotFoundError) as e:
            print(f"{slug}: no se pudo probar ({e!r})"[:300])


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("pendientes", "aprobaciones", "revisar", "link", "diagnostico", "titulos", "titulos_simular", "reporte", "calidad", "mejorar_calidad", "mayoristas_todos", "moderaciones", "por_corregir", "probar_categorias", "envios", "preguntas", "cobros", "clips_ver", "categorias_envio", "arbol_envio", "envio_propio", "comisiones", "recalcular_comisiones", "avisos", "notificaciones"):
        sub.add_parser(c)
    for c in ("proponer", "publicar", "fallo", "rechazar", "probar", "entrada", "fotos", "pausar", "sacar_retiro", "pedido_probar", "pedido_publicar", "pedido_corregir"):
        sub.add_parser(c).add_argument("slug")
    sub.add_parser("republicar").add_argument("slugs", nargs="+")
    sub.add_parser("activar_envios").add_argument("slugs", nargs="+")
    sub.add_parser("sumar_envio").add_argument("slugs", nargs="+")
    sub.add_parser("pasar_con_envio").add_argument("slugs", nargs="+")
    varias = sub.add_parser("cambiar_categorias")
    varias.add_argument("nueva")
    varias.add_argument("slugs", nargs="+")
    ap_ = sub.add_parser("actualizar_precio")
    ap_.add_argument("slug")
    ap_.add_argument("fijos", nargs="*")
    ee = sub.add_parser("explicar_envio")
    ee.add_argument("slugs", nargs="+")
    ee.add_argument("--simular", action="store_true")
    sub.add_parser("corregir_titulo").add_argument("slug")
    cf = sub.add_parser("completar_ficha")
    cf.add_argument("slug", nargs="+")
    cf.add_argument("--simular", action="store_true")
    ct = sub.add_parser("corregir_texto")
    ct.add_argument("slug")
    ct.add_argument("--simular", action="store_true")
    sub.add_parser("republicar_entrada").add_argument("slug")
    cc = sub.add_parser("cambiar_categoria")
    cc.add_argument("slug")
    cc.add_argument("nueva")
    co = sub.add_parser("cotizar")
    for c in ("paquete", "precio", "cat"):
        co.add_argument(c)
    r_ = sub.add_parser("reactivar")
    r_.add_argument("slug")
    r_.add_argument("pack", type=int)
    r_.add_argument("precio", type=int)
    sb = sub.add_parser("subir")
    sb.add_argument("mensaje")
    sb.add_argument("rutas", nargs="*")
    a_ = sub.add_parser("avisar")
    a_.add_argument("slug")
    a_.add_argument("--sha", required=True)
    e = sub.add_parser("evento")
    e.add_argument("topic")
    e.add_argument("recurso")
    sub.add_parser("autorizar").add_argument("codigo")
    pz = sub.add_parser("plazo")   # plazo <slug> --dias=10 · plazo <slug> --dias=0 lo saca
    pz.add_argument("slugs", nargs="+")
    pz.add_argument("--dias", type=int, required=True)
    a = ap.parse_args()
    if a.cmd == "link":
        link_autorizacion()
    elif a.cmd == "diagnostico":
        diagnostico()
    elif a.cmd in ("pendientes", "aprobaciones", "revisar", "titulos", "titulos_simular", "reporte", "calidad", "mejorar_calidad",
                   "mayoristas_todos", "moderaciones", "por_corregir", "probar_categorias", "envios", "preguntas", "cobros", "clips_ver", "categorias_envio", "arbol_envio", "envio_propio", "comisiones", "recalcular_comisiones", "avisos", "notificaciones"):
        globals()[a.cmd]()
    elif a.cmd == "entrada" and a.slug == "todos":
        for slug in [s for s, p in cargar()["productos"].items() if p.get("estado") == "publicado"]:
            try:
                entrada(slug)
            except ErrorML as e:
                print(f"{slug}: {e}")
    elif a.cmd in ("proponer", "publicar", "fallo", "rechazar", "probar", "entrada", "fotos", "pausar", "sacar_retiro"):
        globals()[a.cmd](a.slug)
    elif a.cmd in ("pedido_probar", "pedido_publicar", "pedido_corregir"):
        pedido(a.slug, a.cmd == "pedido_publicar", a.cmd == "pedido_corregir")
    elif a.cmd == "republicar":
        for slug in a.slugs:  # de a uno: si el primero falla, no se toca ninguno de los siguientes
            republicar(slug)
    elif a.cmd == "republicar_entrada":
        republicar_entrada(a.slug)
    elif a.cmd == "cambiar_categoria":
        cambiar_categoria(a.slug, a.nueva)
    elif a.cmd == "cotizar":
        cotizar(a.paquete, a.precio, a.cat)
    elif a.cmd == "cambiar_categorias":
        cambiar_categorias(a.nueva, a.slugs)
    elif a.cmd == "actualizar_precio":
        actualizar_precio(a.slug, a.fijos)
    elif a.cmd == "sumar_envio":
        sumar_envio(a.slugs)
    elif a.cmd == "pasar_con_envio":
        pasar_con_envio(a.slugs)
    elif a.cmd == "activar_envios":
        activar_envios(a.slugs)
    elif a.cmd == "corregir_titulo":
        corregir_titulo(a.slug)
    elif a.cmd == "completar_ficha":
        for s in a.slug:
            completar_ficha(s, a.simular)
    elif a.cmd == "corregir_texto":
        corregir_texto(a.slug, a.simular)
    elif a.cmd == "explicar_envio":
        explicar_envio(a.slugs, a.simular)
    elif a.cmd == "reactivar":
        reactivar(a.slug, a.pack, a.precio)
    elif a.cmd == "subir":
        print(subir(a.mensaje, a.rutas))
    elif a.cmd == "avisar":
        avisar(a.slug, a.sha)
    elif a.cmd == "plazo":
        plazo(a.slugs, a.dias)
    elif a.cmd == "evento":
        evento(a.topic, a.recurso)
    else:
        autorizar(a.codigo)


if __name__ == "__main__":
    main()
