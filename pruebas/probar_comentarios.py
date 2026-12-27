"""Prueba de agente/comentarios.py con un Instagram de mentira (no llama a nada de afuera): python pruebas/probar_comentarios.py"""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agente import comentarios as C
from agente.instagram import ErrorInstagram

os.environ["IG_ACCESS_TOKEN"] = "x"
C.time.sleep = lambda s: None
C.ESTADO = Path(tempfile.mkdtemp()) / "c.json"
CONF = dict(C.ajustes(), activo=True)
C.ajustes = lambda: CONF
avisos = []
C.telegram.enviar = avisos.append


def t(**d):
    return (datetime.now(timezone.utc) - timedelta(**d)).strftime("%Y-%m-%dT%H:%M:%S+0000")


class IG:
    user_id, envios, publicos, error, comentarios = "1", [], [], None, []
    def __init__(self, token): pass
    def cuenta(self): return {"username": "golfcraft3d"}
    def _req(self, metodo, ruta, **p):
        if ruta == "me/media":
            return {"data": [{"id": "m1", "timestamp": t(days=3), "comments_count": 9}, {"id": "m0", "timestamp": t(days=200), "comments_count": 5}]}
        if metodo == "GET":
            assert ruta == "m1/comments", ruta
            if IG.error == "leer": raise ErrorInstagram("GET x -> 403: {'code': 10, 'message': 'permission'}")
            n = 0 if "after" not in p else int(p["after"])
            tramo = IG.comentarios[n:n + 3]
            return {"data": tramo, "paging": {"cursors": {"after": str(n + 3)}, **({"next": "x"} if n + 3 < len(IG.comentarios) else {})}}
        if ruta.endswith("/messages"):
            cid = json.loads(p["recipient"])["comment_id"]
            if cid == IG.error or (IG.error == "publico" and cid == "z"): raise ErrorInstagram("POST 1/messages -> 400: {'code': 100, 'message': 'no se puede'}")
            assert "golfcraft3d.github.io" in json.loads(p["message"])["text"]
            IG.envios.append(cid); return {}
        if IG.error == "publico" and ruta.startswith("z"): raise ErrorInstagram("POST z/replies -> 403: {'code': 10}")
        IG.publicos.append((ruta.split("/")[0], p["message"])); return {}


C.Instagram = IG
for texto, va in (("GOLF", 1), ("golf!! 🙌", 1), ("Golf por favor", 1), ("Quiero GOLF", 1), ("me encanta jugar al golf con amigos", 0),
                  ("golfista", 0), ("", 0), (None, 0), ("@amigo mira", 0), ("GÓLF", 1)):
    assert C.pide(texto, "GOLF") == bool(va), texto
def c(i, u, x="GOLF", **d): return {"id": i, "username": u, "text": x, "timestamp": t(**(d or {"minutes": 5}))}
C.ESTADO.write_text(json.dumps({"desde": (datetime.now(timezone.utc) - timedelta(days=8)).isoformat(), "hechos": {}, "aviso_permiso": None, "enviados": 0}))
IG.comentarios = [c("a", "ana"), c("b", "ana", "golf"), c("c", "golfcraft3d"), c("d", "dani", "lindo reel"), c("e", "eva", days=6), c("f", "fede", days=7, hours=1), c("g", "gabi")]
IG.error = "g"
C.responder(simular=True); assert not IG.envios
C.responder(); assert sorted(IG.envios) == ["a", "e"] or sorted(IG.envios) == ["b", "e"], IG.envios
assert dict(IG.publicos)["g"] == CONF["publico_sin_privado"] and len(IG.publicos) == 3 and len(avisos) == 1
antes = len(IG.envios); C.responder(); assert len(IG.envios) == antes, "no repite"
assert "ana" not in C.ESTADO.read_text()
CONF["activo"] = False; IG.comentarios.append(c("h", "hugo")); C.responder(); assert len(IG.envios) == antes, "apagado no manda"
IG.comentarios.append(c("p", "dueno", "golfprueba")); C.responder(prueba=True); assert IG.envios[antes:] == ["p"], "la prueba contesta solo a la palabra de prueba"
CONF["activo"], IG.error = True, "leer"; n = len(avisos); C.responder(); C.responder(); assert len(avisos) == n + 1, "avisa el permiso una sola vez"
IG.error, antes = "publico", len(IG.envios); IG.comentarios += [c("z", "zoe", minutes=9), c("y", "yani", minutes=8)]
C.responder(); assert "y" in IG.envios[antes:] and "z" not in IG.envios, "uno que falla no traba al resto"
IG.error = None; C.responder(); assert "z" in IG.envios, "el que falló se reintenta"
print("Comentarios: todo bien")
