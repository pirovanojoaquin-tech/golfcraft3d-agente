"""Plata de Mercado Libre: cuánto entra, cuánto se va en comisiones, envíos y publicidad, y cuánto queda.

El repo y los registros de los workflows son públicos: acá NUNCA se imprimen montos, números de orden ni datos de
compradores. El resultado va al Drive privado del dueño (vía el Apps Script) y de ahí al Panel privado.

    python -m agente.plata_ml probar    # solo lectura: qué datos deja leer ML (imprime nombres de campos, no valores)
    python -m agente.plata_ml guardar   # arma los números y los deja en Drive: CARPETA/ficha.txt (JSON)

    python -m agente.plata_ml avisar    # Telegram, una vez por mes (el día 1): cuánto pasar a la cuenta de ML por la publicidad
"""
import html
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta

import requests

from . import mercadolibre as ml
from . import telegram

MP = "https://api.mercadopago.com"
CARPETA = "Plata de Mercado Libre (la lee el Panel)"
DIAS = 365          # hasta dónde se miran las ventas
DIAS_ADS = 89       # Mercado Ads solo guarda 90 días; lo más viejo no se puede leer
METRICAS = "clicks,prints,cost,units_quantity,total_amount"


def _get(url, cab=None, **params):
    """(estado, datos) sin cortar por error."""
    r = requests.get(url if url.startswith("http") else ml.API + url, params=params, timeout=60,
                     headers={"Authorization": f"Bearer {ml.token()}", **(cab or {})})
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {"message": "respuesta sin JSON"}


def _leer(url, cab=None, **params):
    est, d = _get(url, cab, **params)
    if est >= 400:
        # sin el detalle: puede traer números de la cuenta y el registro es público
        raise ml.ErrorML(f"no se pudo leer {re.sub(r'[0-9]{3,}', '#', url)}: {est}")
    return d


# ---------- ventas ----------

def cobro(p):
    """Un pago de Mercado Pago -> lo cobrado, cada descuento y lo que queda (todo ya sin lo devuelto)."""
    r = defaultdict(float)
    bruto, dev = p.get("transaction_amount") or 0, p.get("transaction_amount_refunded") or 0
    r["cobrado"], r["devuelto"] = bruto - dev, dev
    for c in p.get("charges_details") or []:
        if (c.get("accounts") or {}).get("from") != "collector":
            continue  # lo paga el comprador (cuotas, envío)
        a = c.get("amounts") or {}
        tipo = {"fee": "comision", "shipping": "envio", "tax": "impuestos"}.get(c.get("type"), "otros")
        r[tipo] += (a.get("original") or 0) - (a.get("refunded") or 0)
    # lo que MP dice que recibís manda: si hay un descuento que no conocemos, aparece en "otros"
    neto = (p.get("transaction_details") or {}).get("net_received_amount")
    if neto is not None and not dev:
        r["otros"] += r["cobrado"] - r["comision"] - r["envio"] - r["impuestos"] - r["otros"] - neto
    return r


def ventas(desde, cargos_envio=None):
    """`cargos_envio`: {orden: envío facturado menos lo que pagó el comprador}. El número de orden no sale de esta función."""
    cargos_envio = cargos_envio or {}
    estado, filas, envios = ml.cargar(), [], set()
    ordenes, salto = [], 0
    while True:
        d = _leer("/orders/search", seller=estado["user_id"], sort="date_desc", limit=50, offset=salto,
                  **{"order.date_created.from": f"{desde}T00:00:00.000-03:00"})
        ordenes += d.get("results") or []
        salto += 50
        if salto >= (d.get("paging") or {}).get("total", 0):
            break
    for o in ordenes:
        pagos = [x for x in o.get("payments") or [] if x.get("status") in ("approved", "refunded", "charged_back")]
        if not pagos:
            continue
        r, libera, liberado = defaultdict(float), None, True
        for x in pagos:
            p = _leer(f"{MP}/v1/payments/{x['id']}")
            for k, v in cobro(p).items():
                r[k] += v
            if p.get("status") == "approved":
                libera = max(libera or "", str(p.get("money_release_date") or "")[:10]) or None
                liberado = liberado and p.get("money_release_status") == "released"
        envio = (o.get("shipping") or {}).get("id")
        if envio and envio not in envios and r["cobrado"] > 0:
            envios.add(envio)  # un envío puede llevar varias órdenes: se cuenta una sola vez
            est, c = _get(f"/shipments/{envio}/costs")
            if est < 400 and not r["envio"]:
                r["envio"] += sum((x.get("cost") or 0) for x in c.get("senders") or [])
        if r["cobrado"] > 0:  # la factura manda: a veces el cargo aparece después y no está en el envío
            r["envio"] = max(r["envio"], cargos_envio.get(str(o["id"]), 0))
        nombres, unidades, material, sin_costo = [], 0, 0, False
        for it in o.get("order_items") or []:
            slug, pack = ml.pack_de_item(estado, it["item"]["id"])
            info = ml.info_producto(slug) if slug else ml.pedido_de_item(estado, it["item"]["id"])[1]   # pedido a medida: gramos en su pedido.yaml
            nombres.append(info.get("nombre") or it["item"]["title"])
            unidades += it["quantity"] * pack
            if info.get("gramos"):
                material += ml.costo_filamento(info) * it["quantity"] * pack
            else:
                sin_costo = True
        if r["cobrado"] <= 0:
            material = 0
        f = {"fecha": datetime.fromisoformat(o["date_created"]).astimezone(ml.ARG).strftime("%Y-%m-%d"),
             "producto": " + ".join(nombres), "unidades": unidades, "libera": libera, "liberado": bool(liberado and libera)}
        for k in ("cobrado", "comision", "envio", "impuestos", "otros", "devuelto"):
            f[k] = round(r[k])
        f["neto"] = f["cobrado"] - f["comision"] - f["envio"] - f["impuestos"] - f["otros"]
        f["material"] = round(material)
        if sin_costo:
            f["material_falta"] = True
        filas.append(f)
    return filas


# ---------- publicidad ----------

def _campanias(base, desde, hasta, **extra):
    return _leer(f"{base}/campaigns/search", {"Api-Version": "2"}, limit=50, offset=0, date_from=desde, date_to=hasta,
                 metrics=METRICAS, **extra).get("results") or []


def _m(x):
    x = x.get("metrics", x)
    return {"gasto": round(x.get("cost") or 0, 2), "clics": x.get("clicks") or 0, "vistas": x.get("prints") or 0,
            "ventas": x.get("units_quantity") or 0, "vendido": round(x.get("total_amount") or 0)}


def publicidad(hoy, periodos):
    """Gasto por día y, en cada período, cada campaña y sus avisos con movimiento."""
    cuentas = _leer("/advertising/advertisers", {"Api-Version": "1"}, product_id="PADS").get("advertisers") or []
    desde = (hoy - timedelta(days=DIAS_ADS)).strftime("%Y-%m-%d")
    hasta, dias, por_periodo, campanias = hoy.strftime("%Y-%m-%d"), defaultdict(lambda: defaultdict(float)), {}, {}
    for a in cuentas:
        base = f"/advertising/{a['site_id']}/advertisers/{a['advertiser_id']}/product_ads"
        for x in _campanias(base, desde, hasta, aggregation_type="DAILY"):
            for k, v in _m(x).items():
                dias[x["date"][:10]][k] += v
        for clave, (d1, d2) in periodos.items():
            d1 = max(d1, desde)
            if d2 < desde:
                continue
            camp = por_periodo.setdefault(clave, {"campanias": {}, "avisos": []})
            for c in _campanias(base, d1, d2):
                campanias[c["id"]] = {"nombre": c.get("name"), "activa": c.get("status") == "active",
                                      "por_dia": c.get("daily_budget") or c.get("budget"), "roas": c.get("roas_target"),
                                      "creada": str(c.get("date_created") or "")[:10]}
                camp["campanias"][str(c["id"])] = _m(c)
            salto = 0
            while salto < 500:
                d = _leer(f"{base}/ads/search", {"Api-Version": "2"}, limit=50, offset=salto, date_from=d1, date_to=d2, metrics=METRICAS)
                for x in d.get("results") or []:
                    if (x.get("metrics") or {}).get("prints") or (x.get("metrics") or {}).get("cost"):
                        camp["avisos"].append({"titulo": x.get("title"), "campania": str(x.get("campaign_id")),
                                               "item": x.get("item_id"), "precio": x.get("price") or 0,
                                               "activo": x.get("status") == "active", **_m(x)})
                salto += 50
                if salto >= (d.get("paging") or {}).get("total", 0):
                    break
            camp["avisos"] = sorted(camp["avisos"], key=lambda x: (-x["gasto"], -x["clics"], -x["vistas"]))[:25]
    return {"desde": desde, "campanias": {str(k): v for k, v in campanias.items()}, "periodos": por_periodo}, dias


# ---------- facturas de ML (control) ----------

def facturado():
    """(facturas, cargos de envío por orden): lo que ML anotó en la factura abierta y en la anterior, sumado por concepto."""
    out, envios, pagado = [], defaultdict(float), defaultdict(float)
    for per in _leer("/billing/integration/monthly/periods", group="ML", document_type="BILL", limit=2).get("results") or []:
        d = _leer(f"/billing/integration/periods/key/{per['key']}/group/ML/details", document_type="BILL", limit=1000)
        suma = defaultdict(float)
        for x in d.get("results") or []:
            c = x.get("charge_info") or {}
            monto = (c.get("detail_amount") or 0) * (1 if c.get("detail_type") == "CHARGE" else -1)
            suma[(c.get("transaction_detail") or "Otro").strip()] += monto
            if "env" in str(c.get("transaction_detail")).lower():
                ordenes = [y.get("order_id") for y in x.get("sales_info") or []] or [y.get("order_id") for y in x.get("items_info") or []]
                if ordenes:
                    k = str(ordenes[0])
                    envios[k] += monto
                    pagado[k] = max(pagado[k], (x.get("shipping_info") or {}).get("receiver_shipping_cost") or 0)
        out.append({"desde": str(per["period"]["date_from"])[:10], "hasta": str(per["period"]["date_to"])[:10],
                    "abierto": per.get("period_status") == "OPEN", "total": round(per.get("amount") or 0),
                    "deuda": round(per.get("unpaid_amount") or 0), "conceptos": {k: round(v) for k, v in suma.items()}})
    # el envío que pagó el comprador también figura como cargo: no es costo nuestro
    return out, {k: max(0, v - pagado[k]) for k, v in envios.items()}


# ---------- armar y guardar ----------

def periodos_de(hoy):
    f, uno = "%Y-%m-%d", hoy.replace(day=1)
    fin = uno - timedelta(days=1)
    return {"7d": ((hoy - timedelta(days=6)).strftime(f), hoy.strftime(f)), "mes": (uno.strftime(f), hoy.strftime(f)),
            "pasado": (fin.replace(day=1).strftime(f), fin.strftime(f)),
            "todo": ((hoy - timedelta(days=DIAS)).strftime(f), hoy.strftime(f))}


def armar(hoy=None):
    hoy = hoy or datetime.now(ml.ARG)
    per = periodos_de(hoy)
    errores, facturas, cargos = [], [], {}
    try:
        facturas, cargos = facturado()
    except ml.ErrorML as e:
        print(f"Facturas: {e}")
        errores.append("facturas")
    doc = {"actualizado": hoy.strftime("%Y-%m-%d %H:%M"), "hoy": hoy.strftime("%Y-%m-%d"), "periodos": per, "avisos_error": errores,
           "ventas": ventas(per["todo"][0], cargos), "publicidad": None, "publicidad_dias": [], "facturas": facturas}
    try:
        doc["publicidad"], dias = publicidad(hoy, per)
        doc["publicidad_dias"] = [{"fecha": k, **{c: round(x, 2) for c, x in v.items()}} for k, v in sorted(dias.items())
                                  if v["gasto"] or v["vistas"]]
    except ml.ErrorML as e:  # sin la publicidad igual sirven las ventas; el panel lo dice en vez de mostrar $0
        print(f"Publicidad: {e}")
        errores.append("publicidad")
    return doc


def guardar():
    doc = armar()
    r = requests.post(os.environ["DRIVE_WEBAPP_URL"], timeout=120, json={
        "carpeta": CARPETA, "archivos": [], "ficha": json.dumps(doc, ensure_ascii=False, separators=(",", ":")),
        "secreto": os.environ.get("DRIVE_SECRETO", "")})
    try:
        d = r.json()
    except ValueError:
        raise SystemExit(f"Drive no contestó bien (HTTP {r.status_code})")
    if not d.get("ok"):
        raise SystemExit(f"Drive no lo guardó: {str(d.get('error'))[:120]}")
    print("Plata de ML guardada en Drive")


# ---------- aviso mensual por Telegram: cuánto pasar a la cuenta de ML ----------

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def a_pasar(gasto, pedido, hoy):
    """Lo gastado antes de `hoy` que todavía no se le pidió al dueño. Va día por día: si un aviso se saltea, el próximo lo suma,
    y si Mercado Ads corrige un día ya avisado, se pide solo la diferencia. Devuelve (monto, días con gasto nuevo, lo ya pedido)."""
    ayer = {f: g for f, g in gasto.items() if f < hoy}
    nuevos = sorted(f for f, g in ayer.items() if g > pedido.get(f, 0))
    monto = round(sum(ayer.values()) - sum(v for f, v in pedido.items() if f in ayer))
    if monto <= 0:  # nada que pedir: lo que haya de más queda a favor para el próximo aviso
        return 0, [], pedido
    return monto, nuevos, {f: round(g, 2) for f, g in ayer.items() if g}


def texto_aviso(monto, dia, por_dia):
    antes = MESES[int(dia[5:7]) - 2]  # en enero da -1: diciembre
    if monto:
        t = (f"💸 <b>Pasá {ml.plata(monto)} a la cuenta de ML</b>\nEs lo que gastó la publicidad hasta fin de {antes}. "
             "Mercado Libre la cobra sola a principio de mes, así que pasala hoy.")
    else:
        t = f"✅ <b>Este mes no tenés que pasar nada a la cuenta de ML</b>\nLa publicidad no gastó en {antes}."
    return t + f"\n\nTope de tus campañas activas: {ml.plata(por_dia)} por día."


# Cuándo conviene pausar (reglas que se le explicaron al dueño el 28/12/2026; están en AGENTE.md)
ROAS_BUENO = 3
GASTO_MINIMO = 8000   # con menos gasto que esto, el ROAS de una campaña todavía no dice nada
DIAS_PRUEBA = 14
REPETIR = 7           # días hasta volver a avisar lo mismo


def margen_de_items(estado):
    """{item_id: parte del precio que queda después de comisión, envío y filamento}, del cálculo guardado de cada aviso."""
    out = {}
    for s, p in estado["productos"].items():
        for item, pack in ((p.get("item_id"), p.get("pack")), ((p.get("entrada") or {}).get("item_id"), (p.get("entrada") or {}).get("pack"))):
            c = next((x for x in p.get("calculo") or [] if x["pack"] == (pack or 1)), None)
            if item and c and c.get("precio"):
                gana = c["precio"] - c["comision"] - (c.get("envio") or 0) - ml.costo_filamento(ml.info_producto(s)) * c["pack"]
                out[item] = gana / c["precio"]
    return out


def pausas(pub, margenes, hoy):
    """[(clave, renglón)] con lo que conviene pausar, sacar o bajar. Lo que ya está pausado no aparece."""
    out, pausar = [], set()
    d14, d30 = pub["periodos"]["14d"], pub["periodos"]["30d"]
    limite = (hoy - timedelta(days=DIAS_PRUEBA)).strftime("%Y-%m-%d")
    nombre = lambda i: html.escape(str(pub["campanias"][i]["nombre"]))  # noqa: E731
    for i, c in pub["campanias"].items():
        m = d14["campanias"].get(i) or {}
        gasto = m.get("gasto") or 0
        if not c["activa"] or not c["creada"] or c["creada"] > limite or gasto < GASTO_MINIMO:
            continue
        # a qué ROAS sale empatada: depende del margen de los productos en los que gastó
        pesos = [(a["gasto"], margenes.get(a["item"], 0.6)) for a in d14["avisos"] if a["campania"] == i and a["gasto"]]
        margen = sum(g * k for g, k in pesos) / sum(g for g, _ in pesos) if pesos else 0.6
        roas = m["vendido"] / gasto
        n = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731
        datos = f"en {DIAS_PRUEBA} días gastó {ml.plata(gasto)} y vendió {ml.plata(m['vendido'])} (ROAS {n(roas)})."
        if roas * margen < 1:
            pausar.add(i)
            out.append((f"pausar:{i}", f"• <b>Pausá la campaña «{nombre(i)}»</b>: {datos} Por debajo de {n(1 / margen)} perdés plata."))
        elif roas < ROAS_BUENO:
            out.append((f"bajar:{i}", f"• <b>Bajale el presupuesto a «{nombre(i)}»</b> y revisá foto y precio: {datos} Lo bueno es de {ROAS_BUENO} para arriba."))
    for a in d30["avisos"]:
        c = pub["campanias"].get(a["campania"])
        if not a["activo"] or not c or not c["activa"] or a["campania"] in pausar or a["ventas"]:
            continue
        gana = a["precio"] * margenes.get(a["item"], 0.6)
        if gana > 0 and a["gasto"] >= gana:
            out.append((f"sacar:{a['item']}", f"• <b>Sacá «{html.escape(str(a['titulo']))}»</b> de «{nombre(a['campania'])}»: gastó {ml.plata(a['gasto'])} "
                                              f"en 30 días y no vendió. Es más de lo que te deja una venta ({ml.plata(gana)})."))
    return out


def periodos_pausas(hoy):
    f, ayer = "%Y-%m-%d", hoy - timedelta(days=1)  # hasta ayer: el día en curso está a medias
    return {k: ((hoy - timedelta(days=d)).strftime(f), ayer.strftime(f)) for k, d in (("14d", DIAS_PRUEBA), ("30d", 30))}


def avisar():
    hoy = datetime.now(ml.ARG)
    dia = hoy.strftime("%Y-%m-%d")
    try:
        estado = json.loads(os.environ.get("PLATA_AVISADA") or "{}")
    except ValueError:
        raise SystemExit("PLATA_AVISADA no se entiende: no aviso para no pedir dos veces lo mismo")
    if hoy.hour < 7:   # el cron de GitHub a veces se atrasa y lo mandaba de madrugada (29/12/2026): espera a la corrida de la mañana
        print("Es de madrugada: el aviso sale a la mañana")
        return
    if estado.get("aviso") == dia:
        print("Hoy ya se revisó")
        return
    # el dueño pidió un solo aviso por mes (29/12/2026): Mercado Ads cierra la factura a fin de mes y la debita sola
    toca = dia[:7] > (estado.get("mes") or estado.get("aviso") or "")[:7]
    try:
        pub, dias = publicidad(hoy, periodos_pausas(hoy))
    except ml.ErrorML as e:
        print(f"Publicidad: {e}")
        if toca and hoy.hour >= 18:  # a la mañana se calla: la corrida de la noche vuelve a probar
            telegram.enviar("⚠️ <b>Hoy no pude leer el gasto de publicidad de Mercado Libre.</b>\nMañana vuelvo a probar y te digo cuánto pasar.")
        return
    gasto = {f: v["gasto"] for f, v in dias.items()}
    # los días que Mercado Ads ya no muestra (más de 90) salen de la cuenta
    pedido = {f: v for f, v in (estado.get("pedido") or {}).items() if f >= pub["desde"]}
    partes = []
    if toca:  # hasta el último día del mes pasado, aunque el aviso salga unos días tarde
        monto, _, pedido = a_pasar(gasto, pedido, dia[:7] + "-01")
        partes.append(texto_aviso(monto, dia, sum(c["por_dia"] or 0 for c in pub["campanias"].values() if c["activa"])))
    desde = (hoy - timedelta(days=REPETIR)).strftime("%Y-%m-%d")
    dichas = {k: f for k, f in (estado.get("pausas") or {}).items() if f > desde}
    try:
        decir = [(k, t) for k, t in pausas(pub, margen_de_items(ml.cargar()), hoy) if k not in dichas]
    except Exception as e:  # si esto falla, el aviso de cuánto pasar sale igual
        print(f"Pausas: {type(e).__name__}")
        decir = []
    if decir:
        partes.append("⏸ <b>Conviene tocar la publicidad</b>\n" + "\n".join(t for _, t in decir[:5]))
        dichas.update({k: dia for k, _ in decir[:5]})
    # se guarda como secreto de GitHub (el repo es público) y antes de avisar: así nunca se pide dos veces
    ml._guardar_secreto("PLATA_AVISADA", json.dumps({"aviso": dia, "mes": dia[:7], "pedido": pedido, "pausas": dichas}))
    if not partes:
        print("Hoy no hay nada para avisar")
        return
    try:
        telegram.enviar("\n\n".join(partes))
    except Exception:
        ml._guardar_secreto("PLATA_AVISADA", json.dumps(estado))
        raise
    print("Aviso de publicidad enviado")


# ---------- probar (solo nombres de campos) ----------

SEGUROS = {"type", "name", "status", "status_detail", "operation_type", "detail_type", "detail_sub_type", "transaction_detail", "label",
           "charge_type", "document_type", "currency_id", "money_release_status", "strategy", "group", "marketplace", "payment_type_id",
           "concept_type", "period_status", "logistic_type", "mode", "account_name", "site_id", "product_id", "channel"}


def _limpio(s):
    return re.sub(r"\d{3,}", "#", str(s))[:160]


def _forma(o, ruta="", out=None, n=0):
    out = {} if out is None else out
    if n > 7:
        return out
    if isinstance(o, dict):
        for k, v in o.items():
            k = "#" if str(k).isdigit() else k
            _forma(v, f"{ruta}.{k}", out, n + 1)
    elif isinstance(o, list):
        for v in o[:40]:
            _forma(v, ruta + "[]", out, n + 1)
    else:
        clave = ruta.rsplit(".", 1)[-1].replace("[]", "")
        vals = out.setdefault(ruta, set())
        if clave in SEGUROS and isinstance(o, str) and len(vals) < 12:
            vals.add(_limpio(o))
        elif isinstance(o, (int, float)) and not isinstance(o, bool):
            vals.add("cero" if not o else "número")
    return out


def _mostrar(titulo, est, d):
    if est >= 400:
        print(f"PRUEBA {titulo}: {est} {_limpio(d.get('message') or d.get('error') or '') if isinstance(d, dict) else ''}")
        return
    print(f"PRUEBA {titulo}: {est}")
    for k, v in _forma(d).items():
        print(f"   {k}{' = ' + ' | '.join(sorted(v)) if v else ''}")


def probar_pausas():
    """Con datos reales y sin avisar ni mostrar montos: cuántos avisos se reconocen y cuántas pausas saldrían hoy."""
    hoy = datetime.now(ml.ARG)
    pub, _ = publicidad(hoy, periodos_pausas(hoy))
    margenes, av = margen_de_items(ml.cargar()), pub["periodos"]["30d"]["avisos"]
    print(f"PRUEBA pausas: {len(pub['campanias'])} campañas ({sum(c['activa'] for c in pub['campanias'].values())} activas, "
          f"{sum(bool(c['creada']) for c in pub['campanias'].values())} con fecha); {len(av)} avisos con movimiento, "
          f"{sum(a['activo'] for a in av)} activos, {sum(a['item'] in margenes for a in av)} con margen, "
          f"{sum(a['precio'] > 0 for a in av)} con precio; saldrían {len(pausas(pub, margenes, hoy))} pausas")


def probar():
    yo = ml.cargar()["user_id"]
    hoy = datetime.now(ml.ARG)
    desde = (hoy - timedelta(days=60)).strftime("%Y-%m-%dT00:00:00.000-03:00")
    d1, d2 = (hoy - timedelta(days=30)).strftime("%Y-%m-%d"), hoy.strftime("%Y-%m-%d")
    est, d = _get("/orders/search", seller=yo, **{"order.date_created.from": desde, "sort": "date_desc"})
    ordenes = d.get("results") or [] if est < 400 else []
    print(f"PRUEBA órdenes: {est} (hay {'varias' if len(ordenes) > 1 else len(ordenes)})")
    for o in ordenes[:2]:
        for pago in (o.get("payments") or [])[:1]:
            e, p = _get(f"{MP}/v1/payments/{pago['id']}")
            if e < 400:
                p = {k: p.get(k) for k in ("status", "operation_type", "transaction_amount", "transaction_amount_refunded", "shipping_amount",
                                           "taxes_amount", "transaction_details", "fee_details", "charges_details", "money_release_date",
                                           "money_release_status", "date_approved")}
            _mostrar("pago de MP", e, p)
        envio = (o.get("shipping") or {}).get("id")
        if envio:
            _mostrar("costo del envío", *_get(f"/shipments/{envio}/costs"))
    for t, u, cab, par in (
            ("saldo de MP", f"/users/{yo}/mercadopago_account/balance", {}, {}),
            ("saldo de MP (2)", f"{MP}/users/{yo}/mercadopago_account/balance", {}, {}),
            ("movimientos de MP", f"{MP}/v1/payments/search", {}, {"sort": "date_created", "criteria": "desc", "range": "date_created",
                                                                 "begin_date": "NOW-30DAYS", "end_date": "NOW", "limit": 30}),
            ("facturación, períodos ML", "/billing/integration/monthly/periods", {}, {"group": "ML", "document_type": "BILL", "limit": 2}),
            ("facturación, períodos MP", "/billing/integration/monthly/periods", {}, {"group": "MP", "document_type": "BILL", "limit": 2}),
            ("publicidad, cuenta v1", "/advertising/advertisers", {"Api-Version": "1"}, {"product_id": "PADS"})):
        e, d = _get(u, cab, **par)
        if t == "movimientos de MP" and e < 400:
            d = {"results": [{k: x.get(k) for k in ("operation_type", "status", "payment_type_id", "transaction_amount")} |
                             {"yo_cobro": str((x.get("collector") or {}).get("id") or x.get("collector_id")) == str(yo)} for x in d.get("results") or []]}
        _mostrar(t, e, d)
        if t.startswith("facturación") and e < 400:
            g = "ML" if t.endswith("ML") else "MP"
            for per in (d.get("results") or [])[:1]:
                k = per.get("key") or per.get("period", {}).get("key")
                _mostrar(f"resumen {g}", *_get(f"/billing/integration/periods/key/{k}/summary/details", group=g, document_type="BILL"))
                _mostrar(f"detalle {g}", *_get(f"/billing/integration/periods/key/{k}/group/{g}/details", document_type="BILL", limit=30))
        if t == "publicidad, cuenta v1" and e < 400:
            for a in d.get("advertisers") or []:
                aid, sitio, v2 = a.get("advertiser_id"), a.get("site_id"), {"Api-Version": "2"}
                m = "clicks,prints,cost,cpc,ctr,acos,roas,units_quantity,direct_amount,indirect_amount,total_amount"
                for u in (f"/advertising/{sitio}/advertisers/{aid}/product_ads/campaigns/search",
                          f"/advertising/advertisers/{aid}/product_ads/campaigns"):
                    _mostrar("campañas " + ("nueva" if "search" in u else "vieja"),
                             *_get(u, v2, limit=20, offset=0, date_from=d1, date_to=d2, metrics=m, metrics_summary="true"))
                    _mostrar("campañas por día", *_get(u, v2, date_from=d1, date_to=d2, metrics="clicks,prints,cost,units_quantity,total_amount",
                                                       aggregation_type="DAILY"))
                for u in (f"/advertising/{sitio}/advertisers/{aid}/product_ads/ads/search", f"/advertising/advertisers/{aid}/product_ads/items"):
                    _mostrar("anuncios " + ("nueva" if "search" in u else "vieja"),
                             *_get(u, v2, limit=20, offset=0, date_from=d1, date_to=d2, metrics=m))


if __name__ == "__main__":
    {"probar": probar, "guardar": guardar, "avisar": avisar, "probar_pausas": probar_pausas}[sys.argv[1]]()
