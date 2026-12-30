"""Precios que se actualizan solos (pedido del dueño, 17/12/2026). Lo corre negocio.yml los lunes.

1. Consulta el precio del **filamento PLA de 1 kg** en Mercado Libre Argentina (mediana de avisos de marcas
   conocidas) y la **inflación mensual** (INDEC vía datos.gob.ar; si no responde, argentinadatos.com).
2. Si el filamento cambió, actualiza `config.yaml > produccion > precio_kg_filamento` y recalcula:
   - Instagram y web: gramos × precio por gramo × 3 (info.yaml > precio), redondeado a la centena.
   - Mercado Libre: su fórmula de siempre (precio IG × 2 por unidad, descuento por pack) en cada aviso
     (principal y pack de entrada), y lo sube con PUT /items/{id}.
3. Ajusta por inflación los montos fijos en pesos: ganancia mínima, ganancia mínima de entrada, precio mínimo
   por unidad y envío estimado.

Topes de seguridad:
- Nunca más de +15 % (ni −15 %) por actualización, en cada precio y en cada monto.
- Nunca un aviso de ML por debajo de costo + ganancia mínima (comisión + envío + filamento + ganancia).
- Si algo da raro (filamento o inflación acumulada con más de 30 % de cambio, o faltan datos): no toca
  nada de eso y avisa por Telegram (falla).
- Si los costos suben, ningún precio baja (aunque la fórmula dé menos por gramos corregidos a mano).
- Si ML no deja ver precios de otros vendedores (hoy pasa: la búsqueda y el catálogo dan 403 o vienen sin precio),
  el filamento se estima por inflación.
- Los avisos con una promo activa no se tocan: se actualiza su precio base, que vuelve cuando termina la promo.

Historial en `contenido/precios.json`. Resumen en las novedades (Telegram 20:30).

Uso:
    python -m agente.precios [--simular] [--repreciar]
"""
import argparse
import json
import math
import os
import re
import statistics
import time
from datetime import datetime

import requests
import yaml

from . import novedades
from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "precios.json"
CONFIG_YAML = RAIZ / "config.yaml"
TOPE_SUBA = 0.15
TOPE_RARO = 0.30
CAMBIO_MINIMO = 0.03          # el filamento se toca solo si se movió 3 % o más
MARCAS = ("grilon", "printalot", "hellbot", "esun", "bambu", "elegoo", "sunlu", "creality", "polymaker",
          "3n3", "filasur", "kingroon", "anycubic", "overture", "geeetech", "eryone", "jayo", "3dfils")
MONTOS_INFLACION = ("ganancia_minima", "ganancia_minima_entrada", "precio_minimo_unidad", "envio_estimado")


def plata(x):
    return "$" + f"{round(x):,}".replace(",", ".")


def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"inflacion_aplicada_hasta": None, "historial": []}


def guardar(est):
    est["historial"] = est["historial"][-104:]
    ARCHIVO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------- datos de afuera ----------

def _sirve(titulo):
    t = titulo.lower()
    return ("pla" in t and re.search(r"\b1\s?kg\b|1000\s?g|1 kilo", t) and any(m in t for m in MARCAS)
            and not re.search(r"\bx\s?[2-9]\b|pack|combo|kit|[2-9]\s?kg|rollos", t))


def precio_filamento():
    """Mediana del PLA 1 kg en ML (marcas conocidas). Devuelve (mediana, cantidad de avisos) o (None, n).

    ML cerró la búsqueda de avisos (/sites/MLA/search da 403 a las apps), así que se usa el catálogo:
    /products/search + el precio ganador de cada producto (buy box) o sus avisos."""
    from . import mercadolibre as ml
    precios = []
    for q in ("filamento pla 1kg 1.75", "filamento pla 1 kg"):
        try:
            res = ml.api("GET", "/sites/MLA/search", params={"q": q, "limit": 50})
            precios += [r["price"] for r in res.get("results", []) if _sirve(r.get("title") or "")
                        and 5000 <= (r.get("price") or 0) <= 150000]
        except Exception as e:
            print(f"Búsqueda de avisos en ML: {e}")
    if len(precios) < 5:
        vistos = set()
        for q in ("filamento pla 1kg", "filamento pla 1.75 1kg"):
            try:
                res = ml.api("GET", "/products/search", params={"status": "active", "site_id": "MLA", "q": q, "limit": 50})
            except Exception as e:
                print(f"Catálogo de ML: {e}")
                continue
            for prod in res.get("results", []):
                if prod["id"] in vistos or not _sirve(prod.get("name") or ""):
                    continue
                vistos.add(prod["id"])
                precio = None
                try:
                    det = ml.api("GET", f"/products/{prod['id']}")
                    rango = det.get("buy_box_winner_price_range") or {}
                    precio = ((det.get("buy_box_winner") or {}).get("price") or (rango.get("min") or {}).get("price")
                              or (det.get("price") if isinstance(det.get("price"), (int, float)) else None))
                    if not precio and not vistos - {prod["id"]}:
                        print("Campos del producto:", sorted(det.keys()))
                    if not precio:
                        items = ml.api("GET", f"/products/{prod['id']}/items").get("results", [])
                        precio = min((i["price"] for i in items if i.get("price")), default=None)
                except Exception as e:
                    print(f"{prod['id']}: {e}")
                if precio and 5000 <= precio <= 150000:
                    precios.append(precio)
                if len(precios) >= 25:
                    break
    print(f"Filamento PLA 1 kg: {len(precios)} precios {sorted(precios)[:12]}")
    if len(precios) < 5:
        return None, len(precios)
    return statistics.median(precios), len(precios)


def inflacion_mensual():
    """Lista [(“AAAA-MM”, variación)] de los últimos meses (0.021 = 2,1 %)."""
    try:
        r = requests.get("https://apis.datos.gob.ar/series/api/series/",
                         params={"ids": "148.3_INIVELNAL_DICI_M_26", "limit": 14, "sort": "desc", "format": "json"},
                         timeout=40)
        datos = sorted(r.json()["data"])
        return [(datos[i][0][:7], datos[i][1] / datos[i - 1][1] - 1) for i in range(1, len(datos))]
    except Exception as e:
        print(f"datos.gob.ar no respondió ({type(e).__name__}); pruebo argentinadatos")
    try:
        r = requests.get("https://api.argentinadatos.com/v1/finanzas/indices/inflacion", timeout=40)
        return [(d["fecha"][:7], d["valor"] / 100) for d in r.json()[-13:]]
    except Exception as e:
        print(f"argentinadatos no respondió ({type(e).__name__})")
        return []


# ---------- cálculo ----------

def topear(nuevo, viejo, paso=100):
    """Nuevo valor redondeado a `paso`, sin moverse más de ±15 % respecto del viejo."""
    r = round(nuevo / paso) * paso
    if viejo:
        alto, bajo = viejo * (1 + TOPE_SUBA), viejo * (1 - TOPE_SUBA)
        if r > alto:
            r = math.floor(alto / paso) * paso
        elif r < bajo:
            r = math.ceil(bajo / paso) * paso
    return int(r)


def precio_ig(gramos, kg, mult, redondeo, fijo=0):
    """Precio de IG/web: filamento x multiplicador + cargo fijo (packaging, luz, tiempo), redondeado hacia arriba."""
    return int(math.ceil((gramos * kg / 1000 * mult + fijo) / redondeo) * redondeo)


def piso_ml(fila, ganancia_min):
    """Precio mínimo del aviso: comisión (proporcional) + envío + filamento + ganancia mínima."""
    tasa = fila["comision"] / fila["precio"] if fila.get("precio") else 0.15
    return (fila["filamento"] + fila["envio"] + ganancia_min) / max(1 - tasa, 0.5)


def recalcular_filas(filas, precio_unidad_ig, gramos, kg, cfg):
    unidad = max(precio_unidad_ig * cfg["multiplicador_precio"], cfg.get("precio_minimo_unidad", 0))
    nuevas = []
    for f in filas:
        n = f["pack"]
        precio = int(math.ceil(unidad * n * (1 - cfg["descuento_pack"].get(n, 0)) / 100) * 100) + f.get("envio_sumado", 0)  # el envío gratis va en el precio
        tasa = f["comision"] / f["precio"] if f.get("precio") else 0.15
        fil = gramos * kg / 1000 * n
        com = precio * tasa
        nuevas.append({**f, "precio": precio, "comision": round(com), "filamento": round(fil),
                       "ganancia": round(precio - com - f["envio"] - fil)})
    return nuevas


def escalar_filas(filas, factor, gramos, kg):
    """Mismas filas de ML con el precio multiplicado por `factor` (redondeado hacia arriba a la centena)."""
    nuevas = []
    for f in filas:
        n = f["pack"]
        sumado = f.get("envio_sumado", 0)  # el envío no sube con el precio del producto
        precio = int(math.ceil((f["precio"] - sumado) * factor / 100) * 100) + sumado
        tasa = f["comision"] / f["precio"] if f.get("precio") else 0.15
        fil = gramos * kg / 1000 * n
        com = precio * tasa
        nuevas.append({**f, "precio": precio, "comision": round(com), "filamento": round(fil),
                       "ganancia": round(precio - com - f["envio"] - fil)})
    return nuevas


def editar_yaml(ruta, cambios):
    """Cambia `clave: valor` en el YAML sin perder los comentarios."""
    texto = ruta.read_text(encoding="utf-8")
    for clave, valor in cambios.items():
        texto, n = re.subn(rf"(?m)^(\s*{clave}:\s*)[0-9.]+", rf"\g<1>{valor}", texto, count=1)
        if not n:
            raise ValueError(f"No encontré {clave} en {ruta.name}")
    ruta.write_text(texto, encoding="utf-8")


def subir_a_ml(item_id, precio):
    from . import mercadolibre as ml
    it = ml.api("GET", f"/items/{item_id}")
    if it.get("variations"):
        ml.api("PUT", f"/items/{item_id}", json={"variations": [{"id": v["id"], "price": precio} for v in it["variations"]]})
    else:
        ml.api("PUT", f"/items/{item_id}", json={"price": precio})
    try:
        ml.mayoristas(item_id)  # el precio por cantidad se arma sobre el precio nuevo
    except Exception as e:
        print(f"{item_id}: precios mayoristas no se pudieron rehacer ({e})")


# ---------- actualización ----------

def actualizar(simular=False, repreciar=False):
    """repreciar=True: el dueño cambió la fórmula (config.yaml > produccion); se recalcula todo ya, sin el tope de ±15 %."""
    config = yaml.safe_load(CONFIG_YAML.read_text(encoding="utf-8"))
    prod, cfg = config["produccion"], config["mercadolibre"]
    est = cargar()
    hoy = datetime.now(novedades.ARG).strftime("%Y-%m-%d")
    registro = {"fecha": hoy, "cambios": []}
    motivos, alertas = [], []

    # 1) filamento
    kg_viejo = prod["precio_kg_filamento"]
    kg_nuevo = kg_viejo
    filamento_por_inflacion = False
    mediana, n = precio_filamento()
    registro["filamento_ml"] = {"mediana": mediana, "avisos": n}
    if mediana is None:
        filamento_por_inflacion = True  # ML no da precios de otros vendedores: se indexa por inflación (abajo)
    else:
        cambio = mediana / kg_viejo - 1
        if abs(cambio) > TOPE_RARO:
            alertas.append(f"el PLA 1 kg en ML da {plata(mediana)} ({cambio:+.0%} contra {plata(kg_viejo)}): "
                           "parece raro, no toqué los precios")
        elif abs(cambio) >= CAMBIO_MINIMO:
            kg_nuevo = topear(mediana, kg_viejo, 500)
            motivos.append(f"filamento PLA 1 kg {plata(kg_viejo)} → {plata(kg_nuevo)} "
                           f"(mediana de {n} avisos en ML: {plata(mediana)})")
        else:
            print(f"Filamento estable: mediana {plata(mediana)} vs {plata(kg_viejo)}")

    # 2) inflación sobre los montos fijos
    meses = inflacion_mensual()
    montos = {k: cfg[k] for k in MONTOS_INFLACION if k in cfg}
    montos_nuevos = dict(montos)
    if not meses:
        alertas.append("no pude leer la inflación (INDEC ni argentinadatos); los montos fijos no cambian")
    elif est.get("inflacion_aplicada_hasta") is None:
        est["inflacion_aplicada_hasta"] = meses[-1][0]  # primera vez: punto de partida, no se aplica nada
        print(f"Inflación: punto de partida {meses[-1][0]}")
    else:
        nuevos = [(m, v) for m, v in meses if m > est["inflacion_aplicada_hasta"]]
        if nuevos:
            factor = math.prod(1 + v for _, v in nuevos)
            if factor - 1 > TOPE_RARO or factor < 0.9:
                alertas.append(f"la inflación acumulada da {factor - 1:+.1%}: parece rara, no ajusté los montos")
            else:
                for k, v in montos.items():
                    montos_nuevos[k] = topear(v * factor, v, 100)
                est["inflacion_aplicada_hasta"] = nuevos[-1][0]
                if filamento_por_inflacion:
                    kg_nuevo = topear(kg_viejo * factor, kg_viejo, 100)
                    motivos.append(f"filamento PLA 1 kg {plata(kg_viejo)} → {plata(kg_nuevo)} (estimado por inflación: "
                                   "ML no deja consultar precios de otros vendedores)")
                motivos.append("inflación " + ", ".join(f"{m}: {v:.1%}" for m, v in nuevos) +
                               " → " + ", ".join(f"{k.replace('_', ' ')} {plata(montos[k])}→{plata(montos_nuevos[k])}"
                                                for k in montos if montos[k] != montos_nuevos[k]))
    registro["inflacion"] = meses[-3:]

    cambia_kg = kg_nuevo != kg_viejo
    cambian_montos = montos_nuevos != montos
    if repreciar:
        motivos.append(f"suba pedida por el dueño: mínimo {plata(prod.get('precio_minimo', 0))} y "
                       f"{plata(prod.get('cargo_fijo', 0))} fijos por producto (packaging, luz, tiempo)")
    if not (cambia_kg or cambian_montos or repreciar):
        registro["resultado"] = "sin cambios"
        est["historial"].append(registro)
        if not simular:
            guardar(est)
            for a in alertas:
                novedades.anotar("falla", f"Precios automáticos: {a}.")
        print("Sin cambios de precios", alertas)
        return registro

    cfg_nuevo = {**cfg, **montos_nuevos}
    # 3) Instagram y web (info.yaml > precio)
    cambios_ig = {}
    for info_yaml in sorted((RAIZ / "productos").glob("*/info.yaml")):
        if info_yaml.parent.name.startswith("_"):
            continue
        info = yaml.safe_load(info_yaml.read_text(encoding="utf-8"))
        if not info.get("gramos") or not info.get("precio"):
            continue
        if info.get("precio_fijo"):
            continue  # el dueño fijó este precio a mano: no lo toca ni la inflación ni una suba general
        nuevo = precio_ig(info["gramos"], kg_nuevo, prod["multiplicador"], prod["redondeo"], prod.get("cargo_fijo", 0))
        nuevo = max(nuevo if repreciar else topear(nuevo, info["precio"], prod["redondeo"]),
                    math.ceil(info["gramos"] * kg_nuevo / 1000),  # nunca por debajo del costo
                    prod.get("precio_minimo", 0))                 # ni del mínimo del dueño (17/12/2026)
        if kg_nuevo >= kg_viejo:
            nuevo = max(nuevo, info["precio"])  # si los costos suben, ningún precio baja
        if nuevo != info["precio"]:
            cambios_ig[info_yaml.parent.name] = (info["precio"], nuevo, info)

    # 4) Mercado Libre
    estado_ml = json.loads((RAIZ / "contenido" / "mercadolibre.json").read_text(encoding="utf-8"))
    promos_activas = set()
    archivo_promos = RAIZ / "contenido" / "promos.json"
    if archivo_promos.exists():
        for pr in json.loads(archivo_promos.read_text(encoding="utf-8")).get("activas", []):
            promos_activas |= {a["item_id"] for a in pr.get("avisos", [])}
    cambios_ml, base_promo = [], {}
    for slug, p in estado_ml["productos"].items():
        if p.get("estado") != "publicado" or not p.get("calculo"):
            continue
        info_path = RAIZ / "productos" / slug / "info.yaml"
        if not info_path.exists():
            continue
        info = yaml.safe_load(info_path.read_text(encoding="utf-8"))
        if info.get("ml_precios_fijos"):
            continue  # precio de ML puesto a mano por el dueño (30/12/2026, llavero): no se toca solo
        precio_unidad = cambios_ig.get(slug, (0, info.get("precio") or 0))[1]
        if repreciar:
            # Suba del dueño: los avisos de ML suben en la MISMA proporción que el precio de IG de ese producto
            # (no con la fórmula IG x2 x pack, que dispararía los packs grandes: x10 de $12.800 a $119.000).
            viejo_ig, nuevo_ig = cambios_ig.get(slug, (info.get("precio") or 1, info.get("precio") or 1))[:2]
            filas = escalar_filas(p["calculo"], nuevo_ig / viejo_ig, info["gramos"], kg_nuevo)
        else:
            filas = recalcular_filas(p["calculo"], precio_unidad, info["gramos"], kg_nuevo, cfg_nuevo)
        avisos = [(p["pack"], p.get("item_id"), cfg_nuevo["ganancia_minima"], None)]
        if (p.get("entrada") or {}).get("item_id"):
            avisos.append((p["entrada"]["pack"], p["entrada"]["item_id"], cfg_nuevo.get("ganancia_minima_entrada", 2000), "entrada"))
        for pack, item_id, gmin, tipo in avisos:
            vieja = next((f for f in p["calculo"] if f["pack"] == pack), None)
            nueva = next((f for f in filas if f["pack"] == pack), None)
            if not (vieja and nueva and item_id):
                continue
            tasa = nueva["comision"] / nueva["precio"] if nueva["precio"] else 0.15
            precio = max(nueva["precio"], piso_ml(nueva, gmin))
            precio = int(math.ceil(precio / 100) * 100) if repreciar else topear(precio, vieja["precio"], 100)
            if kg_nuevo >= kg_viejo:
                precio = max(precio, vieja["precio"])  # si los costos suben, ningún precio baja
            umbral = cfg["umbral_envio_gratis"]
            if vieja["precio"] < umbral <= precio and p.get("envio") != "a_convenir":
                # al pasar el umbral el envío gratis lo paga el dueño: se queda justo abajo hasta sumarlo a mano
                precio = max(umbral - 100, vieja["precio"])
                print(f"{slug} x{pack}: se frena en {plata(precio)} para no pasar a envío gratis a cargo del dueño")
            if precio == vieja["precio"]:
                continue
            nueva.update(precio=precio, comision=round(precio * tasa))
            nueva["ganancia"] = round(precio - nueva["comision"] - nueva["envio"] - nueva["filamento"])
            cambios_ml.append((slug, pack, item_id, vieja["precio"], precio, tipo))
            if item_id in promos_activas:
                base_promo[item_id] = precio
        p["calculo_nuevo"] = filas

    # 5) aplicar
    lineas = [f"• {info['nombre']}: {plata(a)} → {plata(b)}" for _, (a, b, info) in cambios_ig.items()]
    lineas_ml = [f"• {s} x{pk}{' (entrada)' if t else ''}: {plata(a)} → {plata(b)}" +
                 (" (en promo: vale al terminar)" if i in base_promo else "")
                 for s, pk, i, a, b, t in cambios_ml]
    print("\n".join(["Motivos:", *motivos, "IG/web:", *lineas, "ML:", *lineas_ml, "Alertas:", *alertas]))
    if simular:
        return registro

    errores_ml = 0
    for slug, pack, item_id, viejo, nuevo, tipo in cambios_ml:
        if item_id in base_promo:
            continue  # la promo devuelve este precio base al terminar (promos.py)
        try:
            subir_a_ml(item_id, nuevo)
        except Exception as e:
            errores_ml += 1
            print(f"{slug} x{pack}: ML no aceptó el precio ({e})")
    if base_promo and archivo_promos.exists():
        pr = json.loads(archivo_promos.read_text(encoding="utf-8"))
        for promo in pr.get("activas", []):
            for a in promo.get("avisos", []):
                if a["item_id"] in base_promo:
                    a["precio_base"] = base_promo[a["item_id"]]
        archivo_promos.write_text(json.dumps(pr, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for slug, p in estado_ml["productos"].items():
        if "calculo_nuevo" in p:
            p["calculo"] = p.pop("calculo_nuevo")
            if (p.get("entrada") or {}).get("item_id"):
                f = next((x for x in p["calculo"] if x["pack"] == p["entrada"]["pack"]), None)
                if f:
                    p["entrada"].update(precio=f["precio"], ganancia=f["ganancia"])
    (RAIZ / "contenido" / "mercadolibre.json").write_text(json.dumps(estado_ml, ensure_ascii=False, indent=2) + "\n",
                                                           encoding="utf-8")
    for slug, (viejo, nuevo, _) in cambios_ig.items():
        editar_yaml(RAIZ / "productos" / slug / "info.yaml", {"precio": nuevo})
    cambios_cfg = {k: v for k, v in montos_nuevos.items() if montos[k] != v}
    if cambia_kg:
        cambios_cfg["precio_kg_filamento"] = kg_nuevo
        if prod.get("costo_kg_filamento"):  # el costo real sigue la misma variación
            cambios_cfg["costo_kg_filamento"] = topear(prod["costo_kg_filamento"] * kg_nuevo / kg_viejo,
                                                       prod["costo_kg_filamento"], 100)
    editar_yaml(CONFIG_YAML, cambios_cfg)

    registro.update(resultado="actualizado", motivos=motivos, filamento_kg=[kg_viejo, kg_nuevo],
                    montos=[montos, montos_nuevos], ig=len(cambios_ig), ml=len(cambios_ml), errores_ml=errores_ml,
                    detalle_ig={s: [a, b] for s, (a, b, _) in cambios_ig.items()})
    est["historial"].append(registro)
    guardar(est)
    texto = (f"Precios actualizados. Por qué: {'; '.join(motivos)}.\n"
             f"Instagram y web: {len(cambios_ig)} productos; Mercado Libre: {len(cambios_ml) - errores_ml} avisos"
             + (f" ({errores_ml} no los aceptó ML)" if errores_ml else "") + ".")
    if lineas:
        texto += "\n" + "\n".join(lineas[:6]) + (f"\n• … y {len(lineas) - 6} más" if len(lineas) > 6 else "")
    novedades.anotar("precios", texto)
    for a in alertas:
        novedades.anotar("falla", f"Precios automáticos: {a}.")
    return registro


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true", help="muestra qué cambiaría, sin tocar nada")
    ap.add_argument("--repreciar", action="store_true",
                    help="el dueño cambió la fórmula de precios: recalcula todo ya (IG, web y ML), sin el tope de ±15 %%")
    a = ap.parse_args()
    actualizar(a.simular, a.repreciar)


if __name__ == "__main__":
    main()
