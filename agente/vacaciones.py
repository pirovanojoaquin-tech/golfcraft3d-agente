"""El descanso del dueño (config.yaml > vacaciones): se sigue vendiendo, nadie contesta ni despacha y los pedidos salen desde que vuelve.

Lo usan el agente de Instagram (agente/ausencia.py y vendedor.py) y la web (agente/tienda.py). Sin el bloque o con `activo: false`,
todo queda como siempre.
"""
from datetime import date, datetime, timedelta, timezone

import yaml

from .calendario import RAIZ

ARG = timezone(timedelta(hours=-3))
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _leer(cfg, hoy):
    """(fechas del bloque, hoy), o (None, hoy) si no hay bloque o está apagado."""
    if cfg is None:
        cfg = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    v = cfg.get("vacaciones") or {}
    hoy = hoy or datetime.now(ARG).date()
    if not v.get("activo"):
        return None, hoy
    return {k: date.fromisoformat(str(v[k])) for k in ("desde", "hasta", "vuelve", "avisar_desde") if v.get(k)}, hoy


def corto(f):
    return f"{f.day}/{f.month}"


def datos(hoy=None, cfg=None):
    """Las fechas, si hoy (hora argentina) cae dentro del descanso o en los días de aviso (`previo`: todavía se contesta y se cobra,
    pero lo que se pida ya sale a la vuelta)."""
    v, hoy = _leer(cfg, hoy)
    if not v or not v.get("avisar_desde", v["desde"]) <= hoy <= v["hasta"]:
        return None
    return {"previo": hoy < v["desde"], "desde": v["desde"], "hasta": v["hasta"], "vuelve": v["vuelve"], "hasta_corto": corto(v["hasta"]), "vuelve_corto": corto(v["vuelve"])}


def para_web(cfg=None, hoy=None):
    """Lo que necesita la web, que es estática: ella sola prende y apaga el aviso según la fecha. None si ya pasó."""
    v, hoy = _leer(cfg, hoy)
    if not v or hoy > v["hasta"]:
        return None
    a, b = v["desde"], v["hasta"]
    del_al = f"del {a.day}{'' if a.month == b.month else ' de ' + MESES[a.month - 1]} al {b.day} de {MESES[b.month - 1]}"
    return {"avisar_desde": v.get("avisar_desde", a).isoformat(), "desde": a.isoformat(), "hasta": b.isoformat(), "vuelve": corto(v["vuelve"]),
            "texto": f"Estamos de descanso {del_al}. Podés pedir igual: los pedidos salen desde el {corto(v['vuelve'])}."}
