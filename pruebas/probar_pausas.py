"""Prueba (sin red ni montos reales) del aviso diario de publicidad: python3 pruebas/probar_pausas.py"""
import json
import os
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agente import plata_ml as p  # noqa: E402

HOY = datetime(2027, 2, 1, 7, 31, tzinfo=p.ml.ARG)


def camp(nombre="Campaña <1>", activa=True, creada="2027-01-01"):
    return {"nombre": nombre, "activa": activa, "por_dia": 1000, "roas": 5, "creada": creada}


def aviso(item, gasto, ventas=0, campania="1", activo=True, precio=14000):
    return {"titulo": f"Aviso {item}", "campania": campania, "item": item, "precio": precio, "activo": activo,
            "gasto": gasto, "ventas": ventas, "vendido": ventas * precio, "clics": 9, "vistas": 99}


def pub(c, gasto, vendido, avisos=()):
    d = {"campanias": {"1": {"gasto": gasto, "vendido": vendido}}, "avisos": list(avisos)}
    return {"desde": "2026-11-01", "campanias": {"1": c}, "periodos": {"14d": d, "30d": d}}


def claves(*a):
    return [k for k, _ in p.pausas(pub(*a), {"A": 0.6, "B": 0.5}, HOY)]


assert claves(camp(), 10000, 15000) == ["pausar:1"]                       # 1,5: pierde
assert claves(camp(), 10000, 17000) == ["bajar:1"]                        # 1,7: gana poco
assert claves(camp(), 10000, 17000, [aviso("B", 10000, 1)]) == ["pausar:1"]  # con margen 50 % el empate es 2
assert claves(camp(), 10000, 30000) == []                                 # 3: bien
assert claves(camp(), 7999, 0) == []                                      # poco gasto: todavía no dice nada
assert claves(camp(creada="2027-01-19"), 10000, 0) == []                  # menos de 14 días
assert claves(camp(creada="2027-01-18"), 10000, 0) == ["pausar:1"]
assert claves(camp(activa=False), 10000, 0, [aviso("A", 9000)]) == []     # ya pausada
assert claves(camp(), 9000, 90000, [aviso("A", 8399)]) == []              # una venta deja $8.400
assert claves(camp(), 9000, 90000, [aviso("A", 8400)]) == ["sacar:A"]
assert claves(camp(), 9000, 90000, [aviso("A", 9000, 1)]) == []           # vendió
assert claves(camp(), 9000, 90000, [aviso("A", 9000, activo=False)]) == []  # ya lo sacó
assert claves(camp(), 9000, 90000, [aviso("A", 9000, campania="99")]) == []  # campaña que ML no lista
assert claves(camp(creada="2027-01-30"), 9000, 0, [aviso("A", 9000)]) == ["sacar:A"]  # producto: no espera 14 días
assert claves(camp(), 9000, 0, [aviso("A", 9000)]) == ["pausar:1"]        # si se pausa toda, no repite el producto

# el mensaje completo: sale una vez, no repite al otro día y vuelve a los 7
mandados = []
p.telegram.enviar = lambda t, **k: mandados.append(t)
p.ml._guardar_secreto = lambda n, v: os.environ.__setitem__(n, v)
p.ml.cargar = lambda: {"productos": {}}
p.publicidad = lambda h, per: (pub(camp(), 10000, 15000), {"2027-01-31": defaultdict(float, gasto=1000.0)})
os.environ.pop("PLATA_AVISADA", None)


class Reloj(datetime):
    ahora = HOY

    @classmethod
    def now(cls, tz=None):
        return cls.ahora


p.datetime = Reloj
for dia, cuantos, pausa in ((1, 1, True), (1, 1, True), (2, 2, False), (7, 3, False), (8, 4, True)):
    Reloj.ahora = HOY.replace(day=dia)
    p.avisar()
    assert len(mandados) == cuantos and ("⏸" in mandados[-1]) == pausa, (dia, mandados[-1])
assert "&lt;1&gt;" in mandados[0]
print(mandados[0])

# si la revisión de pausas falla, el aviso de cuánto pasar sale igual
p.pausas = lambda *a: 1 / 0
Reloj.ahora = HOY.replace(day=20)
p.avisar()
assert len(mandados) == 5 and "⏸" not in mandados[-1] and json.loads(os.environ["PLATA_AVISADA"])["aviso"] == "2027-02-20"
print("ok")
