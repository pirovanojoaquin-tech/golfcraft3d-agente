"""Promociones automáticas (pedido del dueño, 17/12/2026). Lo corre negocio.yml todos los días.

Decide solo cuándo hacer promos y las aplica en Mercado Libre y en la web:
- **Fechas fuertes (promo grande, todo el catálogo):** Navidad, Reyes, Hot Sale, Día del Padre, CyberMonday y
  Black Friday (ver FECHAS). Descuento temporal en cada aviso de ML + precio tachado y cinta "promo" en la web
  + un combo de regalo sugerido en la web.
- **Por datos (promo chica, 1 producto):** si un aviso tiene visitas pero no vende (≥ 15 visitas en 7 días y
  0 ventas, de `contenido/ml-reporte.json`), descuento de 10 % por 7 días. Si un producto ya vendió, "mejor
  precio por mayor" (precio por cantidad más agresivo en ML y cinta "llevando 2+" en la web) por 7 días.

Reglas (también en AGENTE.md):
- Siempre con fecha de fin. Máximo **una promo grande a la vez**; las chicas, máximo 2 a la vez y nunca durante
  una grande. El mismo producto no repite promo chica en 30 días.
- Nunca por debajo de costo + ganancia mínima (comisión + envío + filamento + `ganancia_minima`, o la de
  entrada en los packs de entrada). Si para respetarlo el descuento queda en menos de 5 %, ese aviso no entra.
- En ML se usa la API de promociones (descuento propio, PRICE_DISCOUNT: precio tachado en ML); si no está
  disponible, precio temporal (se guarda el precio base y se devuelve al terminar).
- Cada inicio y fin va a las novedades (Telegram): cuánto, por qué y hasta cuándo.
- La publicidad paga (Instagram o Product Ads) NO la toca el agente: la decide el dueño.

Estado en `contenido/promos.json` ({"activas": [...], "historial": [...]}). La web lo lee (agente/tienda.py).

Uso:
    python -m agente.promos [--simular] [--fecha AAAA-MM-DD]
"""
import argparse
import json
import math
from datetime import date, datetime, timedelta

import yaml

from . import novedades
from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "promos.json"
REPORTE = RAIZ / "contenido" / "ml-reporte.json"
CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
DESCUENTO_MINIMO = 0.05
MAX_CHICAS = 2


def plata(x):
    return "$" + f"{round(x):,}".replace(",", ".")


def _n_dia_semana(anio, mes, dia_semana, n):
    """n-ésimo día de la semana (0 = lunes) del mes."""
    d = date(anio, mes, 1)
    d += timedelta(days=(dia_semana - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def fechas(anio):
    """(clave, nombre, desde, hasta, descuento, frase) de las fechas fuertes del año."""
    padre = _n_dia_semana(anio, 6, 6, 3)            # 3er domingo de junio
    hot = _n_dia_semana(anio, 5, 0, 2)              # Hot Sale: 2do lunes de mayo, 3 días
    cyber = _n_dia_semana(anio, 11, 0, 1)           # CyberMonday AR: 1er lunes de noviembre, 3 días
    black = _n_dia_semana(anio, 11, 4, 4)           # Black Friday: 4to viernes de noviembre, hasta el lunes
    return [
        ("reyes", "Reyes", date(anio, 1, 2), date(anio, 1, 6), 0.10, "Regalos de Reyes con 10% off"),
        ("hot-sale", "Hot Sale", hot, hot + timedelta(days=2), 0.15, "Hot Sale: 15% off en todo"),
        ("dia-del-padre", "Día del Padre", padre - timedelta(days=10), padre, 0.12,
         "Día del Padre: 12% off para el golfista de la casa"),
        ("cybermonday", "CyberMonday", cyber, cyber + timedelta(days=2), 0.15, "CyberMonday: 15% off en todo"),
        ("black-friday", "Black Friday", black, black + timedelta(days=3), 0.15, "Black Friday: 15% off en todo"),
        ("navidad", "Navidad", date(anio, 12, 10), date(anio, 12, 24), 0.10, "Regalos de Navidad con 10% off"),
    ]


def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"activas": [], "historial": []}


def guardar(est):
    est["historial"] = est["historial"][-60:]
    ARCHIVO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sin_promo(slug):
    """`sin_promo_hasta: AAAA-MM-DD` en info.yaml: el precio subió hace poco y el tachado sería un "antes" que nunca se
    cobró (2/1/2027, conos: pasó de $10.000 a $22.400 el mismo día que arrancó Reyes)."""
    try:
        hasta = yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8")).get("sin_promo_hasta")
    except OSError:
        return False
    return bool(hasta) and datetime.now(novedades.ARG).strftime("%Y-%m-%d") <= str(hasta)


def activa_para(slug, est=None):
    """La promo activa que toca a ese producto (la usa la web)."""
    if sin_promo(slug):
        return None
    for pr in (est or cargar()).get("activas", []):
        if slug in pr.get("productos", []):
            return pr
    return None


# ---------- avisos y pisos ----------

def avisos(slugs=None):
    """(slug, pack, item_id, fila de cálculo, ganancia mínima) de cada aviso publicado."""
    cfg = CONFIG["mercadolibre"]
    estado = json.loads((RAIZ / "contenido" / "mercadolibre.json").read_text(encoding="utf-8"))
    for slug, p in estado["productos"].items():
        if p.get("estado") != "publicado" or not p.get("item_id") or (slugs and slug not in slugs):
            continue
        f = next((x for x in p.get("calculo", []) if x["pack"] == p["pack"]), None)
        if f:
            yield slug, p["pack"], p["item_id"], f, cfg["ganancia_minima"]
        e = p.get("entrada") or {}
        f = next((x for x in p.get("calculo", []) if x["pack"] == e.get("pack")), None)
        if e.get("item_id") and f:
            yield slug, e["pack"], e["item_id"], f, cfg.get("ganancia_minima_entrada", 2000)


def precio_promo(fila, descuento, ganancia_min):
    """Precio con descuento que respeta el piso. None si el descuento posible queda en menos de 5 %."""
    tasa = fila["comision"] / fila["precio"] if fila.get("precio") else 0.15
    piso = (fila["filamento"] + fila["envio"] + ganancia_min) / max(1 - tasa, 0.5)
    precio = max(math.floor(fila["precio"] * (1 - descuento) / 100) * 100, math.ceil(piso / 100) * 100)
    if precio > fila["precio"] * (1 - DESCUENTO_MINIMO):
        return None
    return int(precio)


# ---------- Mercado Libre ----------

def ml_descuento(item_id, precio, desde, hasta):
    """Descuento propio de ML (precio tachado). Si la API no lo deja, precio temporal. Devuelve el modo."""
    from . import mercadolibre as ml
    try:
        ml.api("POST", f"/seller-promotions/items/{item_id}?app_version=v2", json={
            "promotion_type": "PRICE_DISCOUNT", "deal_price": precio,
            "start_date": f"{desde}T00:00:00", "finish_date": f"{hasta}T23:59:59"})
        return "ml_promocion"
    except Exception as e:
        print(f"{item_id}: promociones de ML no disponibles ({e}); uso precio temporal")
    from .precios import subir_a_ml
    subir_a_ml(item_id, precio)
    return "precio_temporal"


def ml_terminar(aviso):
    from . import mercadolibre as ml
    if aviso.get("modo") == "ml_promocion":
        try:  # ML la termina sola en finish_date; esto es por si se corta antes
            ml.api("DELETE", f"/seller-promotions/items/{aviso['item_id']}?promotion_type=PRICE_DISCOUNT&app_version=v2")
        except Exception as e:
            print(f"{aviso['item_id']}: {e}")
    elif aviso.get("modo") == "precio_temporal":
        from .precios import subir_a_ml
        subir_a_ml(aviso["item_id"], aviso["precio_base"])
    elif aviso.get("modo") == "mayorista":
        ml.mayoristas(aviso["item_id"])  # vuelve a las escalas de config.yaml


def ml_mayorista(item_id, escalas):
    from . import mercadolibre as ml
    original = ml.CFG.get("descuento_mayorista")
    ml.CFG["descuento_mayorista"] = escalas
    try:
        ml.mayoristas(item_id)
    finally:
        ml.CFG["descuento_mayorista"] = original
    return "mayorista"


# ---------- decidir ----------

def nombre(slug):
    try:
        return yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8"))["nombre"]
    except Exception:
        return slug


def reporte():
    if not REPORTE.exists():
        return {}
    por = {}
    for a in json.loads(REPORTE.read_text(encoding="utf-8")).get("avisos", []):
        d = por.setdefault(a["producto"], {"visitas": 0, "vendidos": 0, "preguntas": 0})
        d["visitas"] += a.get("visitas_7d") or 0
        d["vendidos"] += a.get("vendidos") or 0
        d["preguntas"] += a.get("preguntas") or 0
    return por


def empezar(est, promo, simular):
    lista = []
    for slug, pack, item_id, fila, gmin in avisos(promo.get("productos")):
        if sin_promo(slug):
            continue
        if promo["tipo"] == "mayorista":
            lista.append({"slug": slug, "pack": pack, "item_id": item_id, "precio_base": fila["precio"]})
            continue
        precio = precio_promo(fila, promo["descuento"], gmin)
        if precio:
            lista.append({"slug": slug, "pack": pack, "item_id": item_id, "precio_base": fila["precio"],
                          "precio_promo": precio})
    if not lista:
        print(f"{promo['nombre']}: ningún aviso deja margen para el descuento")
        return False
    promo["productos"] = sorted({a["slug"] for a in lista})
    if not simular:
        for a in lista:
            try:
                if promo["tipo"] == "mayorista":
                    a["modo"] = ml_mayorista(a["item_id"], {2: 0.10, 4: 0.15})
                else:
                    a["modo"] = ml_descuento(a["item_id"], a["precio_promo"], promo["desde"], promo["hasta"])
            except Exception as e:
                a["modo"] = "error"
                print(f"{a['slug']} x{a['pack']}: no se pudo aplicar en ML ({e})")
    promo["avisos"] = lista
    est["activas"].append(promo)
    hasta = datetime.strptime(promo["hasta"], "%Y-%m-%d").strftime("%d/%m")
    if promo["tipo"] == "mayorista":
        cuanto = "10% llevando 2 o más y 15% llevando 4 o más"
    else:
        ej = lista[0]
        cuanto = (f"{round(promo['descuento'] * 100)}% off en {len(lista)} avisos "
                  f"(ej: {nombre(ej['slug'])} x{ej['pack']} {plata(ej['precio_base'])} → {plata(ej['precio_promo'])})")
    errores = sum(1 for a in lista if a.get("modo") == "error")
    texto = (f"Arranca <b>{promo['nombre']}</b>: {cuanto}. Por qué: {promo['motivo']}. Termina el {hasta}. "
             "En ML y en la web (precio tachado y cinta promo)." + (f" ⚠️ {errores} avisos no la aceptaron." if errores else ""))
    print(texto)
    if not simular:
        novedades.anotar("promo", texto)
    return True


def terminar(est, promo, simular):
    if not simular:
        estado = json.loads((RAIZ / "contenido" / "mercadolibre.json").read_text(encoding="utf-8"))["productos"]
        retirados = {i for p in estado.values() for i in p.get("anteriores", [])}  # avisos reemplazados: ML no los deja tocar
        for a in promo.get("avisos", []):
            if a["item_id"] in retirados:
                continue
            try:
                ml_terminar(a)
            except Exception as e:
                novedades.anotar("falla", f"No pude terminar la promo {promo['nombre']} en {a['item_id']}: {e}")
    est["activas"].remove(promo)
    promo["terminada"] = datetime.now(novedades.ARG).strftime("%Y-%m-%d %H:%M")
    est["historial"].append(promo)
    texto = f"Terminó <b>{promo['nombre']}</b>: los precios volvieron a la normalidad en ML y en la web."
    print(texto)
    if not simular:
        novedades.anotar("promo", texto)


def revisar(hoy=None, simular=False):
    """Termina las promos vencidas y arranca la que corresponda. Devuelve True si algo cambió."""
    hoy = hoy or datetime.now(novedades.ARG).date()
    est = cargar()
    cambio = False
    for promo in list(est["activas"]):
        if promo["hasta"] < hoy.isoformat():
            terminar(est, promo, simular)
            cambio = True
    grande = next((p for p in est["activas"] if p["tamanio"] == "grande"), None)
    if not grande:
        for clave, nom, desde, hasta, desc, frase in fechas(hoy.year):
            ya = any(p.get("clave") == f"{clave}-{hoy.year}" for p in est["historial"] + est["activas"])
            if desde <= hoy <= hasta and not ya:
                # una grande a la vez: las chicas se cortan para no superponer descuentos
                for chica in [p for p in est["activas"] if p["tamanio"] == "chica"]:
                    terminar(est, chica, simular)
                cambio |= empezar(est, {"clave": f"{clave}-{hoy.year}", "nombre": nom, "tamanio": "grande",
                                        "tipo": "descuento", "descuento": desc, "frase": frase,
                                        "desde": hoy.isoformat(), "hasta": hasta.isoformat(),
                                        "motivo": f"fecha fuerte ({nom}): la gente busca regalos y compara precios",
                                        "combo": combo()}, simular)
                break
    grande = next((p for p in est["activas"] if p["tamanio"] == "grande"), None)
    if not grande:
        cambio |= promos_chicas(est, hoy, simular)
    if not simular:
        guardar(est)
    return cambio


def combo():
    """Dos productos que combinan para regalar (los más vistos de ML; si no hay datos, los primeros)."""
    rep = reporte()
    slugs = sorted(rep, key=lambda s: -rep[s]["visitas"])[:2]
    return slugs if len(slugs) == 2 else []


def promos_chicas(est, hoy, simular):
    rep = reporte()
    activas = [p for p in est["activas"] if p["tamanio"] == "chica"]
    recientes = {s for p in est["historial"] + est["activas"]
                 if p.get("tamanio") == "chica" and p.get("desde", "") >= (hoy - timedelta(days=30)).isoformat()
                 for s in p.get("productos", [])}
    cambio = False
    candidatos = sorted(rep.items(), key=lambda kv: -kv[1]["visitas"])
    for slug, d in candidatos:
        if len(activas) >= MAX_CHICAS:
            break
        if slug in recientes or not (RAIZ / "productos" / slug / "info.yaml").exists():
            continue
        hasta = (hoy + timedelta(days=6)).isoformat()
        if d["visitas"] >= 15 and d["vendidos"] == 0:
            promo = {"clave": f"chica-{slug}-{hoy}", "nombre": f"10% off en {nombre(slug)}", "tamanio": "chica",
                     "tipo": "descuento", "descuento": 0.10, "productos": [slug], "desde": hoy.isoformat(),
                     "hasta": hasta, "frase": f"{nombre(slug)} con 10% off por una semana",
                     "motivo": f"{d['visitas']} visitas en 7 días y ninguna venta: un empujón de precio"}
        elif d["vendidos"] > 0:
            promo = {"clave": f"chica-{slug}-{hoy}", "nombre": f"Mejor precio por mayor en {nombre(slug)}",
                     "tamanio": "chica", "tipo": "mayorista", "descuento": 0.10, "productos": [slug],
                     "desde": hoy.isoformat(), "hasta": hasta, "frase": "Llevando 2 o más, 10% off",
                     "motivo": "ya se vende: probamos subir el ticket con precio por cantidad"}
        else:
            continue
        if empezar(est, promo, simular):
            activas.append(promo)
            cambio = True
    return cambio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--fecha", help="AAAA-MM-DD (para probar)")
    a = ap.parse_args()
    hoy = date.fromisoformat(a.fecha) if a.fecha else None
    print("cambió" if revisar(hoy, a.simular) else "sin cambios")


if __name__ == "__main__":
    main()
