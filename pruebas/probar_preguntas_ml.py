"""Prueba de agente/preguntas_ml.py con un Mercado Libre de mentira (no llama a nada de afuera): python pruebas/probar_preguntas_ml.py
Con `--ver` además muestra las respuestas a las preguntas comunes sobre todos los productos publicados."""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agente import mercadolibre as ML
from agente import preguntas_ml as P
from agente import vacaciones

CFG = {"vacaciones": {"activo": True, "desde": "2027-01-13", "hasta": "2027-01-20", "vuelve": "2027-01-21",
                      "avisar_desde": "2027-01-11", "responder_ml": True}}
V = vacaciones.datos(date(2027, 1, 15), CFG)
CIERRE = "Estamos de descanso hasta el 20/1: podés comprar igual y lo despachamos desde el 21/1. Saludos, GolfCraft3D."


def probar(slug, texto, v=V, **cambios):
    ficha, aviso = P.aviso_local(slug)
    return P.responder(texto, ficha, {**aviso, **cambios}, v)


# ---------- cada tema, tres formas reales (con errores de tipeo)
SI = {
    "envio": ("escultura-de-golfista", ["Hola, hacen envíos?", "buenas asen embios a cordoba??", "cuanto sale el envio"], "Mercado Envíos"),
    "plazo": ("escultura-de-golfista", ["cuanto tarda en llegar?", "Hola cuando me llgea", "en cuantos dias llega a rosario"], "desde el 21/1"),
    "colores": ("escultura-de-golfista", ["que colores hay?", "Hola q kolores tienen", "lo tenes en negro?"], "10 colores"),
    "medidas": ("escultura-de-golfista", ["que medidas tiene?", "cuanto mide", "Buenas, me decis las medidass?"], "12,1 x 10,9 x 13,2 cm"),
    "material": ("escultura-de-golfista", ["de que material es?", "Es de plastico?", "de q esta hecho"], "PLA"),
    "incluye": ("guia-de-agarre-para-el-palo", ["cuantas trae?", "Hola, que incluye", "cuantas unidades vienen"], "pack de 5 unidades"),
    "uso": ("arco-de-putting", ["para que sirve?", "como se usa", "Hola para q sirbe"], "entrenamiento"),
    "stock": ("escultura-de-golfista", ["hay stock?", "tenes disponible", "Hola puedo comprarlo ahora?"], "está disponible"),
    "cantidad": ("guia-de-agarre-para-el-palo", ["precio por cantidad?", "tienen pack de 2?", "cuanto salen las 10"], "pack de 2"),
    "zurdos": ("guia-de-agarre-para-el-palo", ["sirve para zurdos?", "Hola es para surdos", "hay para diestros o zurdos?"], "zurdos"),
}
for tema, (slug, formas, dice) in SI.items():
    for texto in formas:
        r, t = probar(slug, texto)
        assert r and dice in r and tema in t, (texto, t, r)
        assert r.startswith("¡Hola! ") and r.endswith(CIERRE) and r.count("descanso") == 1 and len(r) <= 450 and P.segura(r), (texto, r)
assert "mensajería" in probar("escultura-de-golfista", "hacen envios?", shipping={"mode": "not_specified"})[0]
assert "gratis" in probar("escultura-de-golfista", "hacen envios?", shipping={"mode": "me2", "free_shipping": True})[0]
assert "Viene en los colores de Carpi" in probar("llavero-de-carpi", "que colores hay")[0]
assert "no vienen incluidas" in probar("soporte-de-plano-de-swing", "vienen las varillas?")[0]
assert "mosquetón" in probar("llavero-de-carpi", "viene con mosqueton?")[0]
r = probar("escultura-de-golfista", "hacen envios a salta y cuanto tarda?")[0]
assert r.count("Mercado Envíos") == 1 and "desde el 21/1" in r, r
r, t = probar("escultura-de-golfista", "de que material es y que medidas tiene?")
assert "PLA" in r and "cm" in r, (t, r)
variantes = [{"available_quantity": 3, "attribute_combinations": [{"id": "COLOR", "value_name": c}]} for c in ("Negro", "Rojo")]
assert "negro y rojo" in probar("escultura-de-golfista", "que colores hay", variations=variantes)[0]
assert probar("escultura-de-golfista", "tenes en azul?", variations=variantes)[0] is None

# ---------- lo que NO contesta
NO = ["hacen factura?", "Buenas, facturan?", "Hola, pueden grabarle mi nombre?", "me hacen un descuento si llevo 2?", "puedo pasar a retirarlo?",
      "ya compre y no me llego, cuando llega?", "es mejor que el de otra marca?", "sirve para palos Callaway?",
      "hacen envios a Uruguay?", "lo tenes en rosa?", "cuanto mide y cuanto pesa?", "son unos ladrones, envio carisimo",
      "me pasas tu whatsapp?", "entra una lata de medio litro?", "sirve para zurdos?", "hola", "precio por mayor para un club",
      "hacen envios? y sirve para chicos de 2 años?", "llega antes del 15 si pago ahora por transferencia?"]
for texto in NO:
    r, t = probar("escultura-de-golfista", texto)
    assert r is None, (texto, t, r)
assert probar("escultura-de-golfista", "precio por cantidad?")[0] is None   # sin otra publicación, no se sabe
assert probar("escultura-de-golfista", "hay stock?", available_quantity=0)[0] is None
assert probar("escultura-de-golfista", "hay stock?", status="paused")[0] is None

# ---------- reglas de ML
assert P.segura("¡Hola! Mide 4 x 5 cm. Practicás la dirección del golpe en el 19° hoyo. Saludos, GolfCraft3D.")
for mala in ["Llamanos al 11 5555-5555", "mail a hola@golf.com", "entrá a golfcraft3d.com.ar", "seguinos en Instagram", "por whatsapp",
             "escribinos por acá", "está en Printables", "Av. Siempre Viva 123", "¡Hola! 😄", "Vale None", "Mide {largo}", "x" * 2001, ""]:
    assert not P.segura(mala), mala

# ---------- fechas
for dia, contesta in (("2027-01-10", False), ("2027-01-12", False), ("2027-01-13", True), ("2027-01-20", True), ("2027-01-21", False)):
    assert bool(probar("escultura-de-golfista", "hay stock?", vacaciones.datos(date.fromisoformat(dia), CFG))[0]) == contesta, dia

# ---------- el enganche con Mercado Libre
tmp = Path(tempfile.mkdtemp())
ORIGINAL, ML.ESTADO = ML.ESTADO, tmp / "ml.json"
estado = json.loads(ORIGINAL.read_text(encoding="utf-8"))
ITEM = estado["productos"]["guia-de-agarre-para-el-palo"]["item_id"]
TITULO = "Guía de agarre"
preguntas, posts, avisos, falla = {}, [], [], []


def api(metodo, ruta, **kw):
    if metodo == "POST":
        assert ruta == "/answers"
        if falla:
            if falla[0] == "ya":
                preguntas[kw["json"]["question_id"]]["status"] = "ANSWERED"
            raise ML.ErrorML("POST /answers -> 400: no")
        posts.append(kw["json"])
        return {}   # queda UNANSWERED a propósito: como si ML tardara en actualizarlo
    if ruta.startswith("/questions/"):
        return dict(preguntas[int(ruta.split("/")[-1])])
    return {"title": TITULO, "status": "active", "available_quantity": 5, "shipping": {"mode": "me2"}}


def hacer(n, texto):
    preguntas[n] = {"id": n, "status": "UNANSWERED", "item_id": ITEM, "text": texto, "from": {"id": 999}}
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        ML.procesar_pregunta(n)
    assert texto not in salida.getvalue() and "999" not in salida.getvalue(), "el log es público"
    return salida.getvalue()


def reiniciar(**cambios):
    ML.ESTADO.write_text(json.dumps({**estado, "avisados": {}}), encoding="utf-8")
    preguntas.clear(), posts.clear(), avisos.clear(), falla.clear()
    ML.CONFIG = {**ML.CONFIG, "vacaciones": {**CFG["vacaciones"], **cambios}}


ML.api, ML.planilla = api, lambda *a: None
ML.telegram.enviar = avisos.append
ML.novedades.anotar = lambda *a, **k: None
ML.vacaciones.datos = lambda *a, **k: V

reiniciar()
assert "pregunta contestada: material" in hacer(1, "de que material es?")
assert posts[0]["question_id"] == 1 and "PLA" in posts[0]["text"] and avisos[0].startswith("✅")
hacer(1, "de que material es?")
assert len(posts) == 1 and len(avisos) == 1, "dos corridas no responden dos veces"
assert "quedó para el dueño" in hacer(2, "me hacen descuento?")
assert len(posts) == 1 and "quedó para vos (21/1)" in avisos[1]
hacer(2, "me hacen descuento?")
assert len(avisos) == 2
# sin recordatorios: ya avisada hace días, no se vuelve a avisar
datos = ML.cargar()
for v in datos["avisados"].values():
    v["ts"] -= 5 * 86400
ML.guardar(datos)
hacer(2, "me hacen descuento?")
assert len(avisos) == 2 and not any("⏰" in a for a in avisos)

reiniciar()
falla.append("error")
hacer(3, "hay stock?")
assert not posts and "quedó para vos" in avisos[0] and "no lo aceptó" in avisos[0]
hacer(3, "hay stock?")
assert len(avisos) == 1
reiniciar()
falla.append("ya")
assert "ya respondida" in hacer(4, "hay stock?") and not avisos

reiniciar(responder_ml=False)
hacer(5, "hay stock?")
assert not posts and "Respondela en la app" in avisos[0]
hacer(5, "hay stock?")
assert len(avisos) == 1

reiniciar()
for n in range(100, 132):
    hacer(n, "hay stock?")
assert len(posts) == 30 and "quedó para vos" in avisos[-1]

for fuera in (None, {**V, "previo": True}):
    reiniciar()
    ML.vacaciones.datos = lambda *a, **k: fuera
    hacer(6, "hay stock?")
    assert not posts and "Respondela en la app" in avisos[0], "fuera del descanso, como siempre"
ML.vacaciones.datos = lambda *a, **k: V
ML.ESTADO = ORIGINAL
shutil.rmtree(tmp)

# ---------- todos los productos publicados, con preguntas comunes
COMUNES = ["hacen envios?", "cuando llega?", "que colores hay?", "que medidas tiene?", "de que material es?", "que incluye?",
           "para que sirve?", "hay stock?"]
total = contestadas = 0
for slug, p in estado["productos"].items():
    if not p.get("item_id"):
        continue
    for texto in COMUNES:
        r, t = probar(slug, texto, status="active")
        total += 1
        if "--ver" in sys.argv:
            print(f"{slug} | {texto} | {r and r.replace(CIERRE, '').strip() or '(no contesta: ' + t + ')'}")
        if not r:
            continue
        contestadas += 1
        assert P.segura(r) and len(r) <= 500, (slug, texto, len(r), r)
        assert not re.search(r"\bNone\b|[{}\[\]]|licencia|gramos|\bcosto de|comisi|ganancia|filamento|PENDIENTE|Diseño (de|original|propio)|\.\.|  ", r), (slug, r)
print(f"OK: preguntas de ML ({contestadas} contestadas de {total} preguntas comunes sobre los publicados)")
