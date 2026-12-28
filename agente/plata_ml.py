"""Plata de Mercado Libre: cuánto entra, cuánto se va en comisiones, envíos y publicidad, y cuánto queda.

El repo y los registros de los workflows son públicos: acá NUNCA se imprimen montos, números de orden ni datos de
compradores. El resultado va al Drive privado del dueño (vía el Apps Script) y de ahí al Panel privado.

    python -m agente.plata_ml probar    # solo lectura: qué datos deja leer ML (imprime nombres de campos, no valores)
"""
import re
import sys
from datetime import datetime, timedelta

import requests

from . import mercadolibre as ml

MP = "https://api.mercadopago.com"


def _get(url, cab=None, **params):
    """(estado, datos) sin cortar por error."""
    r = requests.get(url if url.startswith("http") else ml.API + url, params=params, timeout=60,
                     headers={"Authorization": f"Bearer {ml.token()}", **(cab or {})})
    try:
        return r.status_code, r.json()
    except ValueError:
        return r.status_code, {"message": "respuesta sin JSON"}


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
    {"probar": probar}[sys.argv[1]]()
