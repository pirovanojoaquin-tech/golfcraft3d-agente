"""Cadencia de reels: uno cada día y medio (36 h) por marca, pedido del dueño del 17/12/2026 (4-5 por semana).

Alterna 19:00 y 09:00 (horarios con buen alcance): 19:00 del día D → 09:00 de D+2 → 19:00 de D+3 → 09:00 de D+5...
(promedio 36 h). Parte del último reel del calendario (publicado o pendiente).

Uso (en la rutina de los miércoles, antes de planificar):
    python -m agente.cadencia 2026-12-24 2026-12-30     # turnos de reel entre esas fechas
Cada línea sale lista para el plan: en el día indicado, `reel: {hora: "09:00", ...}`.
"""
import argparse
from datetime import date, datetime, timedelta

from . import calendario


def ultimo_reel():
    reels = [i for i in calendario.cargar() if i.get("tipo") == "REEL"]
    if not reels:
        return None
    r = max(reels, key=lambda i: (i["fecha"], i["hora"]))
    return datetime.fromisoformat(f"{r['fecha']}T{r['hora']}")


def turnos(desde, hasta, ultimo=None):
    t = ultimo or ultimo_reel() or datetime.combine(desde - timedelta(days=1), datetime.min.time()).replace(hour=19)
    salida = []
    while True:
        t = t + timedelta(hours=38) if t.hour >= 12 else t + timedelta(hours=34)  # 19→09 (+38 h) y 09→19 (+34 h)
        if t.date() > hasta:
            return salida
        if t.date() >= desde:
            salida.append(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("desde", type=date.fromisoformat)
    ap.add_argument("hasta", type=date.fromisoformat)
    a = ap.parse_args()
    for t in turnos(a.desde, a.hasta):
        print(f"{t:%Y-%m-%d}  reel: {{hora: \"{t:%H:%M}\"}}")


if __name__ == "__main__":
    main()
