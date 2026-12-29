"""Prueba de agente/ausencia.py con un Instagram de mentira (no llama a nada de afuera): python pruebas/probar_ausencia.py"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agente import ausencia as A
from agente.instagram import ErrorInstagram
from agente.mensajes import es_automatico

os.environ["IG_ACCESS_TOKEN"] = "x"
A.time.sleep = lambda s: None
A.ESTADO = Path(tempfile.mkdtemp()) / "a.json"
CONF = dict(A.ajustes(), activo=True)
A.ajustes = lambda: CONF
PRECIOS = {s: {"precio": p} for s, p in (("escultura-de-golfista", 12400), ("marcador-de-bola", 10000),
           ("arreglapiques-con-marcador", 10000), ("soporte-de-celular-caddie", 15700), ("llavero-de-carpi", 10100))}
# los que en la web se venden de a varios: precios.json trae el nombre del pack
PRECIOS["marcador-de-bola"].update(nombre="Marcador de bola x5", incluye="Cinco marcadores iguales.", piezas=5)
CAT = A.catalogo(CONF, PRECIOS)
assert CAT["marcador-de-bola"][0] == "Marcador de bola x5" and CAT["arreglapiques-con-marcador"][0] == "Arreglapiques con marcador"
A.catalogo = lambda conf, precios=None: CAT
avisos = []
A.telegram.enviar = avisos.append
AHORA = datetime(2027, 1, 5, 15, 0, tzinfo=timezone.utc)   # mediodía en Argentina
A.ahora = lambda: AHORA


def m(quien, texto, **hace):
    m.n += 1
    return {"id": f"m{m.n}", "message": texto, "from": {"id": quien, "username": {"1": "golfcraft3d"}.get(quien, "cliente" + quien)},
            "created_time": (AHORA - timedelta(**hace)).strftime("%Y-%m-%dT%H:%M:%S+0000")}
m.n = 0


class IG:
    user_id, charlas, envios, error, recien = "1", [], [], None, None
    def __init__(self, token): pass
    def cuenta(self): return {"user_id": "1", "id": "9", "username": "golfcraft3d"}
    def _req(self, metodo, ruta, intentos=3, **p):
        if ruta == "me/conversations": return {"data": IG.charlas}
        if metodo == "GET":
            c = next(c for c in IG.charlas if c["id"] == ruta)
            return {"messages": {"data": ([IG.recien] if IG.recien else []) + c["messages"]["data"][-3:]}}
        if IG.error: raise ErrorInstagram("POST x -> 400: {'code': 10}")
        IG.envios.append((json.loads(p["recipient"])["id"], json.loads(p["message"])["text"]))
        return {}
A.Instagram = IG


def correr(charlas, prueba=False, limpio=True, desde=30):
    if limpio:
        A.ESTADO.write_text(json.dumps({"desde": (AHORA - timedelta(days=desde)).isoformat(), "charlas": {}}))
    IG.charlas = [{"id": f"c{i}", "messages": {"data": list(reversed(c))}} for i, c in enumerate(charlas)]
    IG.envios = []; avisos.clear()
    A.responder(prueba=prueba)
    return IG.envios


temas = lambda t: [x.split(":")[0] for x in A.respuesta([t], CAT)[0]]
for texto, espera in {
    "Consulta, el jugador de golf que precio tiene": ["precio"], "hola": ["catalogo"], "qué lindo!! 😍": [], "👏👏": [], "gracias!": [],
    "1425": ["sigue"], "mi codigo postal es 1425": ["sigue"], "me llegó roto": ["sigue"], "hacen descuento?": ["sigue"],
    "cuánto sale el envío a Córdoba?": ["envio"], "cómo se paga?": ["pago"], "asdf la luna": ["sigue"], "": ["sigue"],
    "hacen con mi logo?": ["sigue"], "cuanto sale?": ["cual"], "ya transferí": ["sigue"], "tienen local?": ["retiro"],
    "precio del soporte del celu y como se paga": ["precio", "pago"]}.items():
    assert temas(texto) == espera, (texto, temas(texto))
assert "$12.400" in A.respuesta(["cuanto sale el jugador"], CAT)[1]
assert all(es_automatico(A.respuesta([t], CAT)[1]) for t in ("hola", "1425", "cuanto sale el jugador"))
assert all(len(A.respuesta([t], CAT)[1]) < 950 for t in ("precio de los marcadores, como se paga, hacen envios, demora y colores",))   # Instagram: 1000

h = "cuanto sale el jugador?"
assert len(correr([[m("5", h, minutes=40)]])) == 1 and "@cliente5" in avisos[0]
assert not correr([[m("5", h, minutes=40)]], desde=0)                       # llegó antes de encenderlo
assert not correr([[m("5", h, minutes=10)]])                                # de día espera al dueño
assert not correr([[m("5", h, hours=24)]])                                  # se pasaron las 24 horas
assert not correr([[m("5", h, minutes=60), m("1", "12.400!", minutes=50)]]) # ya contestó el dueño
assert not correr([[m("1", "Hola, somos GolfCraft3D", days=1), m("5", h, minutes=60)]])   # charla que abrió el dueño
e = correr([[m("5", "hola", hours=5), m("1", "Hola! qué buscás?", hours=4), m("5", h, minutes=60)]])
assert len(e) == 1 and "$" not in e[0][1] and "una persona" in e[0][1]       # la charla es del dueño: solo avisa que llegó
auto = A.respuesta(["hola"], CAT)[1]
assert "$12.400" in correr([[m("5", "hola", hours=3), m("1", auto, hours=2), m("5", h, minutes=60)]])[0][1]
c = [m("5", h, hours=2)]
assert len(correr([c])) == 1
c += [m("1", IG.envios[0][1], minutes=90), m("5", h, minutes=40)]
assert not correr([c], limpio=False)                                        # no repite lo mismo en el día
IG.recien = m("1", "Hola!", minutes=0); assert not correr([[m("5", h, minutes=40)]]); IG.recien = None   # contestó recién
IG.error = True
try: correr([[m("5", h, minutes=40)]]); raise AssertionError("tenía que avisar")
except SystemExit: pass
IG.error = None
assert not correr([[m("5", h, minutes=40)]], prueba=True) and len(correr([[m("5", "carpiprueba " + h, minutes=1)]], prueba=True)) == 1
AHORA = datetime(2027, 1, 6, 4, 0, tzinfo=timezone.utc)                     # 1 de la madrugada
assert len(correr([[m("5", h, minutes=1)]])) == 1                           # de noche, enseguida
CONF["activo"] = False; assert not correr([[m("5", h, minutes=40)]])
assert "cliente" not in A.ESTADO.read_text() and "jugador" not in A.ESTADO.read_text()
print("ok")
