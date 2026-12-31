"""Presupuesto de créditos de ElevenLabs para los reels de Carpi (decisión del dueño, 17/12/2026).

El plan da 30.000 créditos por mes. El agente se pone un **tope de 25.000 por mes y 6.000 por semana** y deja
**5.000 de reserva** (nunca se tocan). Todo lo que se gasta se anota en `contenido/creditos.json`.

Qué lleva voz y clip (Carpi hablando + video IA) y qué no:
- **Con voz y clip:** lanzamientos de producto, historias problema → solución y el reel que se va a promocionar.
- **Sin voz** (música, textos y las imágenes fijas de Carpi con zoom): recordatorios, fechas, tips, el resto.
- Se apunta a que **la mitad** de los reels de Carpi del mes lleven voz: si ya va más de la mitad, los opcionales
  salen sin voz; los obligatorios llevan voz mientras alcance el presupuesto.

Costos de referencia (créditos, medidos el 17/12/2026): clip de 5 s con Kling 2.5 Turbo = 1.060 (lo que cobra la API;
ojo: `estimate_only` muestra ~2.121 para el mismo pedido, pasá siempre `duration_secs: 5`); voz ≈ 1 por carácter (modelo eleven_v4;
cada toma extra cuesta de nuevo); transcripción para los subtítulos ≈ 50 por reel; diseño de una voz ≈ 300.

Uso (la rutina lo corre ANTES de generar y DESPUÉS de cada gasto):
    python -m agente.creditos estado
    python -m agente.creditos puede 1500                  # sale con código 1 si no alcanza (no generes)
    python -m agente.creditos modo problema_solucion      # voz_clip | sin_voz (con el motivo)
    python -m agente.creditos registrar "Voz reel 21/12" 380 --reel 2026-12-21-reel
    python -m agente.creditos sincronizar --usados 4200 --limite 30000 --renueva 2027-01-05
    python -m agente.creditos lunes                       # resumen para el reporte (lo corre negocio.py)

`sincronizar` copia lo que dice ElevenLabs (account_get_usage) para que la cuenta propia no se desvíe.
"""
import argparse
import calendar
import json
import sys
from datetime import date, datetime, timedelta

from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "creditos.json"
PLAN, TOPE_MES, TOPE_SEMANA, RESERVA = 30000, 25000, 6000, 5000
ALERTA = 0.20  # Telegram si queda menos del 20 % del tope del mes

COSTOS = {"clip": 1060, "voz_caracter": 1, "transcripcion": 50, "diseno_voz": 300}
COSTO_REEL_VOZ = COSTOS["clip"] + 450 + COSTOS["transcripcion"]  # ≈ 1.560: 1 clip + ~450 caracteres de voz
COSTO_REEL_SIN_VOZ = 0  # imágenes de Magnific (plan gratis) + montaje propio

CON_VOZ = {"lanzamiento", "problema_solucion", "promocionado"}
SIN_VOZ = {"recordatorio", "fecha", "tip", "humor", "otro"}


def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"plan_mensual": PLAN, "tope_mes": TOPE_MES, "tope_semana": TOPE_SEMANA, "reserva": RESERVA,
            "renovacion_dia": 1, "elevenlabs": None, "alerta_enviada": None, "movimientos": []}


def guardar(d):
    d["movimientos"].sort(key=lambda m: m["fecha"])
    ARCHIVO.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ciclo(hoy, dia):
    """(inicio, fin exclusivo) del mes de facturación que contiene `hoy`; renueva el día `dia` de cada mes
    (en meses más cortos, el último día)."""
    dia = max(1, min(int(dia or 1), 31))

    def en(mes1):  # el día de renovación dentro del mes de `mes1` (fecha con day=1)
        return mes1.replace(day=min(dia, calendar.monthrange(mes1.year, mes1.month)[1]))

    este = en(hoy.replace(day=1))
    ini = este if hoy >= este else en(_mes(hoy, -1))
    return ini, en(_mes(ini, 1))


def _mes(d, n):
    m = d.month - 1 + n
    return d.replace(year=d.year + m // 12, month=m % 12 + 1, day=1)


def _n(x):
    return f"{int(x):,}".replace(",", ".")


def _f(m):
    return date.fromisoformat(m["fecha"][:10])


def estado(hoy=None, d=None):
    d = d or cargar()
    hoy = hoy or date.today()
    ini, fin = ciclo(hoy, d.get("renovacion_dia"))
    lunes = hoy - timedelta(days=hoy.weekday())
    mes = sum(m["creditos"] for m in d["movimientos"] if ini <= _f(m) < fin)
    semana = sum(m["creditos"] for m in d["movimientos"] if lunes <= _f(m) <= hoy)
    tope_mes, tope_sem = d.get("tope_mes", TOPE_MES), d.get("tope_semana", TOPE_SEMANA)
    # si ElevenLabs dice que se usó más (otras pruebas, tomas extra), manda lo de ElevenLabs
    el = d.get("elevenlabs") or {}
    if el.get("usados") is not None and ini <= date.fromisoformat(el["fecha"][:10]) < fin:
        mes = max(mes, int(el["usados"]))
    disp_mes = max(0, tope_mes - mes)
    dias = (fin - ini).days
    transcurridos = max(1, (hoy - ini).days + 1)
    reels = [m for m in d["movimientos"] if ini <= _f(m) < fin and m.get("reel")]
    con_voz = {m["reel"] for m in reels if m.get("voz")}
    todos = {m["reel"] for m in reels}
    return {"ciclo": f"{ini:%d/%m} al {fin - timedelta(days=1):%d/%m}", "renueva": f"{fin:%d/%m}", "gastado_mes": mes,
            "disponible_mes": disp_mes, "gastado_semana": semana,
            "disponible_semana": max(0, min(tope_sem - semana, disp_mes)),
            "proyeccion_mes": round(mes / transcurridos * dias), "dias_ciclo": transcurridos, "restante_pct": disp_mes / tope_mes,
            "reels_con_voz": len(con_voz), "reels_registrados": len(todos),
            "plan_restante": (el.get("limite", PLAN) - int(el["usados"])) if el.get("usados") is not None else None}


def puede(costo, hoy=None):
    e = estado(hoy)
    if costo > e["disponible_semana"]:
        return False, (f"no alcanza: el reel cuesta ~{costo} y quedan {e['disponible_semana']} esta semana "
                       f"({e['disponible_mes']} en el mes; {RESERVA} de reserva intocables)")
    return True, f"ok: quedan {e['disponible_semana'] - costo} esta semana después de este gasto"


def modo(tipo, hoy=None):
    """voz_clip o sin_voz para un reel de Carpi, con el motivo."""
    e = estado(hoy)
    ok, motivo = puede(COSTO_REEL_VOZ, hoy)
    if not ok:
        return "sin_voz", motivo
    if tipo in CON_VOZ:
        return "voz_clip", f"{tipo}: lleva voz y clip ({motivo})"
    total = e["reels_registrados"] + 1
    if e["reels_con_voz"] / total < 0.5:
        return "voz_clip", f"{tipo}: opcional, pero va menos de la mitad con voz este mes"
    return "sin_voz", f"{tipo}: sin voz (ya va la mitad o más de los reels con voz)"


def registrar(concepto, creditos, reel=None, voz=False, estimado=False, fecha=None, sin_voz=False):
    d = cargar()
    m = {"fecha": fecha or datetime.now().strftime("%Y-%m-%d %H:%M"), "concepto": concepto,
         "creditos": int(creditos)}
    if reel:
        m["reel"] = reel
    if voz:
        m["voz"] = True
    if estimado:
        m["estimado"] = True
    if sin_voz:  # reel que debía llevar voz y salió sin voz por falta de saldo (no es una falla)
        m["sin_voz"] = True
    d["movimientos"].append(m)
    guardar(d)
    alerta()
    return m


def sincronizar(usados, limite=PLAN, renueva=None):
    """Copia el uso real de ElevenLabs (account_get_usage, o el saldo que informa un error de cuota)."""
    d = cargar()
    d["elevenlabs"] = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "usados": int(usados),
                       "limite": int(limite)}
    if renueva:
        d["renovacion_dia"] = date.fromisoformat(renueva[:10]).day
    guardar(d)
    alerta()


def texto_resumen(hoy=None):
    e = estado(hoy)
    t = (f"Créditos de ElevenLabs (ciclo {e['ciclo']}): gastados <b>{e['gastado_mes']:,}</b> de "
         f"{TOPE_MES:,} · disponibles {e['disponible_mes']:,} (esta semana {e['disponible_semana']:,} de "
         f"{TOPE_SEMANA:,}) · proyección del mes {e['proyeccion_mes']:,} · reels de Carpi con voz "
         f"{e['reels_con_voz']} de {e['reels_registrados']}. Reserva intocable: {RESERVA:,}.")
    if e["proyeccion_mes"] > TOPE_MES and e["dias_ciclo"] >= 7:   # en los primeros días una tanda de voces infla la cuenta
        t += " ⚠️ A este ritmo se pasa del tope: los próximos reels opcionales salen sin voz."
    return t.replace(",", ".")


def alerta(hoy=None):
    """Un Telegram por ciclo si queda menos del 20 % del tope del mes."""
    d = cargar()
    e = estado(hoy, d)
    if e["restante_pct"] >= ALERTA or d.get("alerta_enviada") == e["ciclo"]:
        return False
    from . import novedades
    resto = f"; en la cuenta quedan {_n(e['plan_restante'])}" if e.get("plan_restante") is not None else ""
    novedades.anotar("reporte", f"Quedan pocos créditos de ElevenLabs: {_n(e['disponible_mes'])} del tope de "
                     f"{_n(TOPE_MES)} ({e['restante_pct']:.0%}){resto}. Se renuevan el {e['renueva']}: hasta entonces los "
                     "reels de Carpi salen sin voz ni clips de IA (música y subtítulos), sin saltearse ninguno.",
                     urgente=True)
    d["alerta_enviada"] = e["ciclo"]
    guardar(d)
    return True


def lunes(hoy=None):
    """Lo llama negocio.py los lunes: el resumen va a la sección Reportes del Telegram de las 20:30."""
    from . import novedades
    novedades.anotar("reporte", texto_resumen(hoy))
    alerta(hoy)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("estado")
    p = sub.add_parser("puede")
    p.add_argument("costo", type=int)
    m = sub.add_parser("modo")
    m.add_argument("tipo", choices=sorted(CON_VOZ | SIN_VOZ))
    r = sub.add_parser("registrar")
    r.add_argument("concepto")
    r.add_argument("creditos", type=int)
    r.add_argument("--reel")
    r.add_argument("--voz", action="store_true", help="el reel lleva voz de Carpi")
    r.add_argument("--estimado", action="store_true")
    s = sub.add_parser("sincronizar")
    s.add_argument("--usados", type=int, required=True)
    s.add_argument("--limite", type=int, default=PLAN)
    s.add_argument("--renueva")
    sub.add_parser("lunes")
    a = ap.parse_args()
    if a.cmd == "estado":
        print(json.dumps(estado(), ensure_ascii=False, indent=2))
        print(texto_resumen().replace("<b>", "").replace("</b>", ""))
    elif a.cmd == "puede":
        ok, motivo = puede(a.costo)
        print(motivo)
        return 0 if ok else 1
    elif a.cmd == "modo":
        print(*modo(a.tipo), sep="\n")
    elif a.cmd == "registrar":
        print(registrar(a.concepto, a.creditos, a.reel, a.voz, a.estimado))
    elif a.cmd == "sincronizar":
        sincronizar(a.usados, a.limite, a.renueva)
        print(texto_resumen())
    else:
        lunes()


if __name__ == "__main__":
    sys.exit(main())
