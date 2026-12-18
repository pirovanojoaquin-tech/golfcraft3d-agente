"""Rutina automática del negocio (negocio.yml, todos los días a las 8:20 y de respaldo desde publicar.yml).

- Todos los días: promociones (agente/promos.py: arrancan y terminan solas) y cambio de temporada de la web.
- Lunes: precios (agente/precios.py: filamento en ML + inflación), destacadas de Instagram (agente/destacadas.py) y
  resumen de créditos de ElevenLabs (agente/creditos.py: gastado, disponible y proyección).
- Todos los días: aviso por Telegram si quedan menos del 20 % de los créditos del mes.
- Todos los días: métricas de cada pieza publicada, de ML y de la web (agente/metricas.py -> contenido/metricas.json).
- Lunes: aprendizaje semanal (agente/aprendizaje.py): conclusiones, pesos, prueba A/B y aviso "Aprendí X, cambio Y".

Uso:
    python -m agente.negocio diario [--simular] [--precios] [--aprender]
    python -m agente.negocio aprender [--simular]  # solo métricas + aprendizaje (forzado), sin promos ni precios
    python -m agente.negocio pendiente     # "si" si la rutina de hoy todavía no corrió (después de las 8:00)
Escribe en `contenido/negocio.json` qué corrió y si hay que rearmar la web (`tienda: true`).
"""
import argparse
import json
from datetime import datetime

from . import novedades, temporada
from .calendario import RAIZ

ESTADO = RAIZ / "contenido" / "negocio.json"


def cargar():
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"ultimo_diario": None, "ultimo_precios": None, "temporada": None}


def pendiente():
    ahora = datetime.now(novedades.ARG)
    return ahora.hour >= 8 and cargar().get("ultimo_diario") != ahora.strftime("%Y-%m-%d")


def aprender(est, ahora, simular=False, forzar=False):
    """Medir todos los días; los lunes (o forzado), analizar y aplicar lo aprendido (AGENTE.md > Aprendizaje automático)."""
    import os
    from . import aprendizaje, metricas
    hoy = ahora.strftime("%Y-%m-%d")
    try:
        metricas.medir(simular)
    except Exception as e:
        novedades.anotar("falla", f"Métricas del aprendizaje: {type(e).__name__}: {e}")
    if (ahora.weekday() == 0 or forzar) and (est.get("ultimo_aprendizaje") != hoy or forzar):
        try:
            aprendizaje.semanal(simular, os.environ.get("BOVEDA") or None, forzar=forzar)
            if not simular:
                est["ultimo_aprendizaje"] = hoy
        except Exception as e:
            novedades.anotar("falla", f"Aprendizaje semanal: {type(e).__name__}: {e}")


def diario(simular=False, forzar_precios=False, forzar_aprender=False):
    from . import promos
    est = cargar()
    ahora = datetime.now(novedades.ARG)
    hoy = ahora.strftime("%Y-%m-%d")
    rearmar_web = False
    est["avisos_post"] = []  # Telegram que salen después del push (los manda `negocio avisar`)
    try:
        rearmar_web |= promos.revisar(simular=simular)
    except Exception as e:
        novedades.anotar("falla", f"Promos automáticas: {type(e).__name__}: {e}")
    clave, t = temporada.actual(ahora.date())
    if clave != est.get("temporada"):
        if est.get("temporada"):
            novedades.anotar("web", f"La web cambió a la estética de <b>{t['nombre']}</b> (colores, frase de Carpi y cinta).")
        est["temporada"] = clave
        rearmar_web = True
    if (ahora.weekday() == 0 or forzar_precios) and est.get("ultimo_precios") != hoy:
        from . import precios
        try:
            r = precios.actualizar(simular)
            rearmar_web |= r.get("resultado") == "actualizado"
            est["ultimo_precios"] = hoy
        except Exception as e:
            novedades.anotar("falla", f"Precios automáticos: {type(e).__name__}: {e}")
        try:
            from . import destacadas
            aviso = destacadas.semanal(simular)
            if aviso:
                est.setdefault("avisos_post", []).append(aviso)
        except Exception as e:
            novedades.anotar("falla", f"Destacadas de Instagram: {type(e).__name__}: {e}")
        if not simular:
            try:
                from . import creditos
                creditos.lunes(ahora.date())
            except Exception as e:
                novedades.anotar("falla", f"Resumen de créditos de ElevenLabs: {type(e).__name__}: {e}")
    elif not simular:
        try:
            from . import creditos
            creditos.alerta(ahora.date())
        except Exception as e:
            novedades.anotar("falla", f"Control de créditos de ElevenLabs: {type(e).__name__}: {e}")
    aprender(est, ahora, simular, forzar=forzar_aprender)
    est["ultimo_diario"] = hoy
    est["tienda"] = rearmar_web
    if not simular:
        ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("tienda" if rearmar_web else "sin cambios en la web")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diario")
    d.add_argument("--simular", action="store_true")
    d.add_argument("--precios", action="store_true", help="corre también los precios aunque no sea lunes")
    d.add_argument("--aprender", action="store_true", help="corre también el aprendizaje aunque no sea lunes")
    ap_ = sub.add_parser("aprender", help="solo métricas + aprendizaje semanal (forzado)")
    ap_.add_argument("--simular", action="store_true")
    sub.add_parser("pendiente")
    sub.add_parser("avisar", help="manda los Telegram que esperaban el push (ej: portada de la destacada)")
    a = ap.parse_args()
    if a.cmd == "avisar":
        from . import telegram
        est = cargar()
        for av in est.get("avisos_post", []):
            telegram.enviar(av["texto"], av.get("fotos"))
    elif a.cmd == "pendiente":
        print("si" if pendiente() else "no")
    elif a.cmd == "aprender":
        est = cargar()
        aprender(est, datetime.now(novedades.ARG), a.simular, forzar=True)
        est["tienda"] = False  # solo aprendizaje: la web no cambió
        if not a.simular:
            ESTADO.write_text(json.dumps(est, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        diario(a.simular, a.precios, a.aprender)


if __name__ == "__main__":
    main()
