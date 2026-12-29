"""Aprender: los lunes compara qué combinaciones rinden mejor y ajusta cómo trabaja el agente la semana siguiente
(decisión del dueño del 17/12/2026, "El agente aprende solo"; ver AGENTE.md > Aprendizaje automático).

Ciclo semanal: medir (agente/metricas.py, todos los días) → etiquetar (agente/etiquetas.py) → **analizar los lunes
(este módulo)** → aplicar (pesos que usan planificar.py / disenio.py, edicion.py y los horarios) → avisar
(novedades, Telegram de las 20:30) → una prueba A/B nueva por semana.

Rendimiento de cada pieza, comparado con las de su mismo formato (post, reel, historia) publicadas cerca en el tiempo:
- con el permiso de insights: promedio de (alcance / mediana) y (interacción ponderada por alcance / mediana), donde
  interacción = me gusta + 2·comentarios + 3·guardados + 3·compartidas; en los reels se suma la retención / mediana;
- sin el permiso: (me gusta + 2·comentarios + 1) / mediana. Las historias solo cuentan con insights.

Cada pieza se compara con las de su formato publicadas cerca (±10 días), para que el crecimiento de la cuenta y la
temporada no se confundan con el efecto de una plantilla u horario.

Cuidado estadístico: se trabaja con el logaritmo del rendimiento. Para cada etiqueta (ej. portada «collage») se
compara su media con la del resto del formato:
- menos de 3 piezas → «sin datos» (no cambia nada);
- 3 o más → «provisoria» (el peso se mueve a mitad de camino);
- 6 o más de cada lado y la diferencia supera 2 errores estándar → «firme».
El peso se encoge hacia 1 según la cantidad de piezas (n / (n + 6)) y queda entre 0,6 y 1,6: nunca descarta una
opción, solo la elige más o menos seguido.

**Nunca toca las reglas del dueño:** precios y precio mínimo, Carpi (en todas las portadas y como mínimo 1 de cada 3
reels), identidad visual (logo, verde #016040, crema, tipografías de marca), licencias, foco en golf y publicidad paga.
Solo ajusta lo de `AJUSTABLES`; el resto (categoría de producto, gancho, Carpi, voz, día) se informa como conclusión
para la rutina de Claude, que lo usa dentro de las reglas (ej. más entrenamiento, nunca más de 1 de cada 4 decoración).

Salidas:
- `contenido/aprendizajes.json`: pesos, horarios, conclusiones, prueba A/B en curso e historial (lo leen
  planificar.py, disenio.py, edicion.py y el panel);
- `contenido/aprendizajes.md` y, si se pasa `--boveda`, `<bóveda>/Aprendizajes.md` (conclusiones, evidencia y fecha);
- una novedad `aprendizaje` por cada semana ("Aprendí X, por eso cambio Y").

Uso:
    python -m agente.aprendizaje semanal [--simular] [--boveda /ruta/golfcraft3d-cerebro] [--forzar]
    python -m agente.aprendizaje prueba                 # prueba A/B en curso
    python -m agente.aprendizaje rama 2026-12-22 post   # rama A/B de un día (la usa planificar.py)
"""
import argparse
import json
import math
import statistics as st
from datetime import date, datetime, timedelta

from . import metricas, novedades
from .calendario import RAIZ

ARCHIVO = RAIZ / "contenido" / "aprendizajes.json"
MD = RAIZ / "contenido" / "aprendizajes.md"
VENTANA_DIAS = 60
VECINDAD_DIAS = 10
MIN_N, FIRME_N, ENCOGER = 3, 6, 6
PESO_MIN, PESO_MAX = 0.6, 1.6

DIMENSIONES = {
    "post": ["plantilla", "colores", "fondo", "titulo", "gancho", "hora", "dia", "categoria", "carpi"],
    "reel": ["plantilla", "transicion", "movimiento", "textos", "ritmo", "atmosfera", "musica", "gancho", "hora",
             "carpi", "voz", "categoria"],
    "historia": ["plantilla", "hora", "carpi", "categoria"],
}
COMBINACIONES = {"post": [("plantilla", "gancho"), ("plantilla", "colores")], "reel": [("atmosfera", "ritmo")]}
# Lo único que el agente cambia solo (pesos). Todo lo demás es conclusión para la rutina, dentro de las reglas del dueño.
AJUSTABLES = {"post": {"plantilla", "fondo", "titulo", "colores"},
              "reel": {"transicion", "movimiento", "textos", "ritmo", "musica"},
              "historia": set()}
# El horario no va como peso: se cambia solo con una conclusión firme (horarios_aprendidos).
REGLAS_DEL_DUENO = ["precio mínimo $10.000 y fórmula de precios", "Carpi en todas las portadas y ≥1 de cada 3 reels",
                    "identidad visual (logo, verde #016040, crema, tipografías)", "licencias", "foco en golf",
                    "publicidad paga (la decide el dueño)"]
NOMBRE_DIM = {"plantilla": "la plantilla", "colores": "los colores", "fondo": "el fondo", "titulo": "la tipografía del título",
              "gancho": "el gancho", "hora": "el horario", "dia": "el día", "categoria": "la categoría",
              "carpi": "Carpi", "atmosfera": "la atmósfera", "transicion": "la transición", "movimiento": "el movimiento de cámara",
              "textos": "la plantilla de textos", "ritmo": "el ritmo", "musica": "la música", "voz": "la voz", "ambiente": "el ambiente"}
FORMATO_PL = {"post": "los posts", "reel": "los reels", "historia": "las historias"}

# Catálogo de pruebas A/B (una por semana). `aplica`: quién la pone en práctica.
#   planificar → planificar.py alterna la rama por día (posts); edicion → edicion.py alterna por reel;
#   rutina → la aplica Claude al escribir el plan (ej. el gancho del caption) y planificar.py avisa si no coincide.
PRUEBAS = [
    {"id": "portada-collage-vs-sangre", "formato": "post", "dimension": "plantilla", "a": "collage", "b": "sangre",
     "aplica": "planificar", "que": "portada collage (foto en uso + 2 tomas) contra foto a sangre"},
    {"id": "hora-post-1230-vs-1930", "formato": "post", "dimension": "hora", "a": "12:30", "b": "19:30",
     "aplica": "planificar", "que": "post a las 12:30 contra a las 19:30"},
    {"id": "gancho-pregunta-vs-situacion", "formato": "post", "dimension": "gancho", "a": "pregunta", "b": "situacion",
     "aplica": "rutina", "que": "caption que arranca con una pregunta contra uno que arranca con una situación o remate"},
    {"id": "titulo-serif-vs-impacto", "formato": "post", "dimension": "titulo", "a": "serif", "b": "impacto",
     "aplica": "planificar", "que": "título en serif elegante contra letra de impacto"},
    {"id": "ritmo-reel-medio-vs-lento", "formato": "reel", "dimension": "ritmo", "a": "medio", "b": "lento",
     "aplica": "edicion", "que": "reels con ritmo medio contra lento"},
    {"id": "fondo-liso-vs-luces", "formato": "post", "dimension": "fondo", "a": "liso", "b": "luces",
     "aplica": "planificar", "que": "slides con fondo liso contra fondo con luces"},
]


# ---------- datos ----------

def cargar():
    if ARCHIVO.exists():
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))
    return {"fecha": None, "pesos": {}, "horarios": {}, "conclusiones": [], "prueba": None, "pruebas": []}


def guardar(a):
    ARCHIVO.write_text(json.dumps(a, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _interaccion(ig):
    return (ig.get("me_gusta", 0) + 2 * ig.get("comentarios", 0) + 3 * ig.get("guardados", 0)
            + 3 * ig.get("compartidas", 0) + 2 * ig.get("respuestas", 0))


def _vecinas(p, ps, dias=VECINDAD_DIAS, minimo=4):
    """Piezas del mismo formato publicadas cerca (±`dias`): la base de comparación de cada pieza. Así el crecimiento
    o la caída de la cuenta y la temporada no se confunden con el efecto de una plantilla u horario."""
    f0 = date.fromisoformat(p["fecha"])
    cerca = [q for q in ps if abs((date.fromisoformat(q["fecha"]) - f0).days) <= dias]
    return cerca if len(cerca) >= minimo else ps


def piezas_con_rendimiento(m, hoy):
    """Lista de (pieza, formato, rendimiento): rendimiento relativo a la mediana de las piezas del mismo formato
    publicadas cerca en el tiempo (±10 días; si hay menos de 4, las de los últimos 60 días)."""
    desde = (hoy - timedelta(days=VENTANA_DIAS)).isoformat()
    grupos = {}
    for pid, p in m.get("piezas", {}).items():
        ig, e = p.get("ig") or {}, p.get("etiquetas") or {}
        if not ig or p.get("fecha", "") < desde or p.get("fecha", "") > hoy.isoformat():
            continue
        f = e.get("formato")
        if f == "historia" and "alcance" not in ig:
            continue
        grupos.setdefault(f, []).append(dict(p, id=pid))
    salida, metodo = [], {}
    for f, ps in grupos.items():
        con_alcance = [p for p in ps if p["ig"].get("alcance")]
        if len(con_alcance) >= max(3, len(ps) // 2):
            ps = con_alcance
            for p in ps:
                p["_tasa"] = max(_interaccion(p["ig"]) / p["ig"]["alcance"], 1e-4)
            hay_ret = any(p["ig"].get("retencion") for p in ps)
            for p in ps:
                vs = _vecinas(p, ps)
                partes = [p["ig"]["alcance"] / (st.median(q["ig"]["alcance"] for q in vs) or 1),
                          p["_tasa"] / (st.median(q["_tasa"] for q in vs) or 1e-3)]
                rets = [q["ig"]["retencion"] for q in vs if q["ig"].get("retencion")]
                if p["ig"].get("retencion") and rets:
                    partes.append(p["ig"]["retencion"] / st.median(rets))
                salida.append((p, f, max(st.mean(partes), 0.05)))
            metodo[f] = "alcance + interacción" + (" + retención" if hay_ret else "") + " (insights)"
        else:
            for p in ps:
                p["_v"] = p["ig"].get("me_gusta", 0) + 2 * p["ig"].get("comentarios", 0) + 1
            for p in ps:
                salida.append((p, f, p["_v"] / (st.median(q["_v"] for q in _vecinas(p, ps)) or 1)))
            metodo[f] = "me gusta + comentarios (sin permiso de insights)"
    return salida, metodo


def _estadistica(xs_nivel, xs_resto, sd_formato):
    n, m = len(xs_nivel), len(xs_resto)
    if n < MIN_N or m < 1:
        return None
    dif = st.mean(xs_nivel) - st.mean(xs_resto)
    sd = max(sd_formato, 0.3)
    se = sd * math.sqrt(1 / n + 1 / m)
    firme = n >= FIRME_N and m >= FIRME_N and abs(dif) > 2 * se
    paso = dif * n / (n + ENCOGER) * (1 if firme else 0.5)
    peso = min(PESO_MAX, max(PESO_MIN, math.exp(paso)))
    return {"n": n, "resto": m, "efecto": round(math.exp(dif) - 1, 3), "se": round(se, 3),
            "estado": "firme" if firme else "provisoria", "peso": round(peso, 3)}


def analizar(datos):
    """Por formato, dimensión y valor: efecto contra el resto, estado (firme/provisoria) y peso."""
    res = {}
    por_formato = {}
    for p, f, r in datos:
        por_formato.setdefault(f, []).append((p.get("etiquetas") or {}, math.log(r)))
    for f, filas in por_formato.items():
        sd = st.pstdev([x for _, x in filas]) if len(filas) > 1 else 0.5
        dims = [(d,) for d in DIMENSIONES.get(f, [])] + COMBINACIONES.get(f, [])
        for dim in dims:
            clave_dim = "+".join(dim)
            valor = lambda e: "+".join(str(e.get(d)) for d in dim) if all(e.get(d) is not None for d in dim) else None  # noqa: E731
            niveles = {}
            for e, x in filas:
                v = valor(e)
                if v is not None:
                    niveles.setdefault(v, []).append(x)
            if len(niveles) < 2:
                continue
            for v, xs in niveles.items():
                resto = [x for w, ys in niveles.items() if w != v for x in ys]
                s = _estadistica(xs, resto, sd)
                if s:
                    res.setdefault(f, {}).setdefault(clave_dim, {})[v] = s
    return res


def pesos_aplicables(analisis):
    """Solo lo ajustable: {formato: {dimension: {valor: peso}}}."""
    out = {}
    for f, dims in analisis.items():
        for d, vals in dims.items():
            if d in AJUSTABLES.get(f, set()):
                out.setdefault(f, {})[d] = {v: s["peso"] for v, s in vals.items() if abs(s["peso"] - 1) >= 0.02}
    return {f: {d: v for d, v in ds.items() if v} for f, ds in out.items()}


def horarios_aprendidos(analisis, horarios_config):
    """Cambia un horario solo con una conclusión firme y si la hora ganadora es distinta a la actual."""
    out = {}
    clave = {"post": "post", "reel": "reel"}
    for f, k in clave.items():
        vals = (analisis.get(f) or {}).get("hora") or {}
        firmes = {v: s for v, s in vals.items() if s["estado"] == "firme" and s["efecto"] > 0.1}
        if firmes:
            mejor = max(firmes, key=lambda v: firmes[v]["efecto"])
            if mejor != horarios_config.get(k):
                out[k] = mejor
    return out


def ml_resumen(m):
    fechas = sorted(m.get("ml") or {})
    if not fechas:
        return {}
    ult = m["ml"][fechas[-1]]
    cats = {}
    for prod, v in ult.items():
        c = cats.setdefault(v.get("categoria", "?"), {"avisos": 0, "visitas_7d": 0, "preguntas": 0, "ventas": 0})
        for k in c:
            c[k] += v.get(k, 0)
    top = sorted(ult.items(), key=lambda kv: (-kv[1]["visitas_7d"], -kv[1]["preguntas"]))[:5]
    return {"fecha": fechas[-1], "categorias": cats,
            "top": [{"producto": k, **{x: v[x] for x in ("visitas_7d", "preguntas", "ventas")}} for k, v in top]}


def web_resumen(m):
    w = m.get("web") or {}
    dias = w.get("dias") or {}
    ult7 = sorted(dias)[-7:]
    semana = {}
    for d in ult7:
        for k, v in (dias[d].get("nuevos") or {}).items():
            semana[k] = semana.get(k, 0) + v
    return {"estado": w.get("estado", "sin datos todavía"), "total": w.get("total", 0), "semana": semana}


# ---------- pruebas A/B ----------

def lunes_de(d):
    return d - timedelta(days=d.weekday())


def rama(fecha, formato="post", a=None, indice=None):
    """Rama ('a'|'b') y valor de la prueba vigente para un día (o el índice de reel). None si no hay prueba."""
    a = a or cargar()
    p = a.get("prueba")
    if not p or p.get("formato") != formato:
        return None
    if not (p["desde"] <= str(fecha) <= p["hasta"]):
        return None
    if indice is None:
        indice = (date.fromisoformat(str(fecha)) - date.fromisoformat(p["desde"])).days
    r = "a" if indice % 2 == 0 else "b"
    return {"id": p["id"], "rama": r, "dimension": p["dimension"], "valor": p[r], "aplica": p["aplica"]}


def evaluar_prueba(p, datos):
    xs = {"a": [], "b": []}
    for pz, f, r in datos:
        e = pz.get("etiquetas") or {}
        if f == p["formato"] and str(e.get("prueba", "")).startswith(p["id"] + ":"):
            xs[e["prueba"].split(":")[1]].append(math.log(r))
    na, nb = len(xs["a"]), len(xs["b"])
    if na < 2 or nb < 2:
        return {"estado": "sin datos", "n_a": na, "n_b": nb,
                "texto": f"La prueba «{p['que']}» no juntó datos suficientes ({na} contra {nb} piezas medidas)."}
    dif = st.mean(xs["a"]) - st.mean(xs["b"])
    sd = max(st.pstdev(xs["a"] + xs["b"]), 0.3)
    se = sd * math.sqrt(1 / na + 1 / nb)
    gana = "a" if dif > 0 else "b"
    efecto = math.exp(abs(dif)) - 1
    estado = "firme" if abs(dif) > 2 * se and min(na, nb) >= 4 else ("empate" if efecto < 0.08 else "provisoria")
    texto = (f"Prueba «{p['que']}»: " + ("empate" if estado == "empate" else
             f"ganó {p[gana]} (+{efecto:.0%}, {na} contra {nb} piezas, {estado})"))
    return {"estado": estado, "gana": None if estado == "empate" else p[gana], "efecto": round(efecto, 3),
            "n_a": na, "n_b": nb, "texto": texto}


def elegir_prueba(a, analisis, hoy):
    hechas = {}
    for p in a.get("pruebas", []):
        hechas[p["id"]] = hechas.get(p["id"], 0) + 1

    def ya_firme(t):
        return any(s["estado"] == "firme" for s in ((analisis.get(t["formato"]) or {}).get(t["dimension"]) or {}).values())

    candidatas = [t for t in PRUEBAS if not ya_firme(t)] or PRUEBAS
    anterior = (a.get("prueba") or {}).get("id")
    t = min(candidatas, key=lambda t: (hechas.get(t["id"], 0), t["id"] == anterior, PRUEBAS.index(t)))
    desde = inicio_prueba(hoy, t["formato"])
    return dict(t, desde=desde.isoformat(), hasta=(desde + timedelta(days=6)).isoformat(), creada=hoy.isoformat())


def inicio_prueba(hoy, formato):
    """La prueba arranca el primer día que todavía no está planificado (así la aplican los planes nuevos), nunca
    antes de mañana ni más de 10 días después."""
    from . import calendario
    tipos = {"post": ("CAROUSEL", "IMAGE"), "reel": ("REEL",)}.get(formato, ("STORY",))
    fechas = [i["fecha"] for i in calendario.cargar() if i.get("tipo") in tipos]
    ult = date.fromisoformat(max(fechas)) if fechas else hoy
    return min(max(ult + timedelta(days=1), hoy + timedelta(days=1)), hoy + timedelta(days=10))


# ---------- texto ----------

def frase_conclusion(f, d, v, s):
    sube = s["efecto"] > 0
    pct = abs(s["efecto"])
    quien = f"«{v}»" if d not in ("carpi", "voz") else ("con " if v in ("True", "true") else "sin ") + NOMBRE_DIM.get(d, d)
    return (f"En {FORMATO_PL.get(f, f)}, {NOMBRE_DIM.get(d, 'la combinación ' + d.replace('+', ' + '))} {quien} rinde {'+' if sube else '-'}{pct:.0%} "
            f"que el resto ({s['n']} piezas, {s['estado']})") if d not in ("carpi", "voz") else \
           (f"En {FORMATO_PL.get(f, f)}, {quien} rinde {'+' if sube else '-'}{pct:.0%} ({s['n']} piezas, {s['estado']})")


def conclusiones(analisis):
    out = []
    for f, dims in analisis.items():
        for d, vals in dims.items():
            for v, s in vals.items():
                if abs(s["efecto"]) >= 0.15:
                    out.append({"formato": f, "dimension": d, "valor": v, **s,
                                "aplica": "peso" if d in AJUSTABLES.get(f, set()) else
                                ("horario" if d == "hora" and s["estado"] == "firme" else "informa"),
                                "texto": frase_conclusion(f, d, v, s)})
    out.sort(key=lambda c: (c["estado"] != "firme", -abs(c["efecto"]) * c["n"]))
    return out[:25]


def conclusiones_ml(m):
    """Qué categoría junta más visitas por aviso en ML (informa: la usa la rutina al elegir productos, dentro de
    "Qué productos buscar")."""
    r = ml_resumen(m)
    cats = {c: v for c, v in (r.get("categorias") or {}).items() if v["avisos"]}
    total = sum(v["visitas_7d"] for v in cats.values())
    if len(cats) < 2 or total < 10:
        return []
    tasa = {c: v["visitas_7d"] / v["avisos"] for c, v in cats.items()}
    mejor = max(tasa, key=tasa.get)
    resto = (total - cats[mejor]["visitas_7d"]) / max(1, sum(v["avisos"] for c, v in cats.items() if c != mejor))
    if resto and tasa[mejor] < 1.5 * resto:
        return []
    ef = tasa[mejor] / resto - 1 if resto else 1.0
    estado = "firme" if cats[mejor]["visitas_7d"] >= 30 and len(m.get("ml") or {}) >= 3 else "provisoria"
    return [{"formato": "ml", "dimension": "categoria", "valor": mejor, "n": cats[mejor]["avisos"], "efecto": round(ef, 3),
             "estado": estado, "aplica": "informa",
             "texto": f"En Mercado Libre, «{mejor}» junta {tasa[mejor]:.1f} visitas por aviso por semana contra "
                      f"{resto:.1f} del resto ({cats[mejor]['avisos']} avisos, {estado})"}]


def cambios_de_peso(antes, ahora):
    """Lo que cambió desde la semana pasada, como frases "Aprendí X, por eso cambio Y"."""
    out = []
    for f, dims in ahora.items():
        for d, vals in dims.items():
            for v, p in vals.items():
                p0 = ((antes.get(f) or {}).get(d) or {}).get(v, 1.0)
                if abs(p - p0) >= 0.1:
                    accion = "lo uso más seguido" if p > p0 else "lo uso menos"
                    if d == "hora":
                        accion = "muevo ese horario" if p > p0 else "evito ese horario"
                    out.append(f"En {FORMATO_PL.get(f, f)}, {NOMBRE_DIM.get(d, d)} «{v}» rinde "
                               f"{'mejor' if p > p0 else 'peor'}: {accion} (peso {p0:.2f} → {p:.2f}).")
    return out


def escribir_md(a, ruta, publico=True):
    L = [f"# Aprendizajes del agente (GolfCraft3D)", "",
         f"Actualizado: **{a['fecha']}** · ciclo semanal medir → etiquetar → analizar (lunes) → aplicar → avisar.",
         "Cada conclusión trae la evidencia (piezas medidas) y su estado: **firme** (≥6 piezas por lado y diferencia "
         "mayor a 2 errores estándar), **provisoria** (≥3 piezas) o sin datos. Pocas muestras = conclusión provisoria.",
         "", f"Cómo se mide: {', '.join(f'{FORMATO_PL[f]}: {m}' for f, m in a.get('metodo', {}).items()) or 'todavía sin piezas medidas'}.",
         f"Permiso de insights de Instagram: **{a.get('permiso_insights')}**.", "", "## Conclusiones", ""]
    if a["conclusiones"]:
        marca = {"peso": " → **ajusto el peso**", "horario": " → **puede mover el horario**"}
        L += [f"- {c['texto']}{marca.get(c['aplica'], '')}" for c in a["conclusiones"]]
    else:
        L.append("- Todavía no hay diferencias claras (faltan piezas medidas): sigo variando y midiendo.")
    L += ["", "## Qué cambia esta semana", ""]
    L += [f"- {c}" for c in a.get("cambios", [])] or ["- Nada: los pesos quedan como estaban."]
    if a.get("horarios"):
        L += [f"- Horario {k}: pasa a {v}." for k, v in a["horarios"].items()]
    p = a.get("prueba")
    if p:
        L += ["", "## Prueba A/B de la semana", "",
              f"- **{p['que']}** ({p['id']}), del {p['desde']} al {p['hasta']}: rama A = {p['a']}, rama B = {p['b']}, "
              f"alternando por día{' (por reel)' if p['formato'] == 'reel' else ''}. La aplica: {p['aplica']}."]
    if a.get("pruebas"):
        L += ["", "## Pruebas anteriores", ""]
        L += [f"- {x['desde']}: {x.get('resultado', {}).get('texto', x['que'] + ' (en curso)')}" for x in a["pruebas"][-10:][::-1]]
    ml, web = a.get("ml") or {}, a.get("web") or {}
    L += ["", "## Mercado Libre y web", ""]
    if ml:
        L.append(f"- Reporte de ML del {ml['fecha']}, por categoría: " + "; ".join(
            f"{c}: {v['visitas_7d']} visitas, {v['preguntas']} preguntas, {v['ventas']} ventas ({v['avisos']} avisos)"
            for c, v in ml["categorias"].items()) + ".")
        L.append("- Más vistos: " + ", ".join(f"{t['producto']} ({t['visitas_7d']})" for t in ml["top"]) + ".")
    L.append(f"- Clics en WhatsApp de la web: {web.get('total', 0)} en total, esta semana "
             f"{sum((web.get('semana') or {}).values())} ({web.get('estado')}).")
    L += ["", "## Lo que nunca cambia solo", "", "Reglas del dueño: " + "; ".join(REGLAS_DEL_DUENO) + ".",
          "Las conclusiones marcadas «informa» (categoría, gancho, Carpi, voz, día) las usa la rutina de Claude dentro "
          "de esas reglas.", ""]
    if a.get("historial"):
        L += ["## Historial", ""] + [f"- {h['fecha']}: {h['resumen']}" for h in a["historial"][-12:][::-1]] + [""]
    ruta.write_text("\n".join(L), encoding="utf-8")


# ---------- semanal ----------

def semanal(simular=False, boveda=None, forzar=False, hoy=None):
    hoy = hoy or datetime.now(novedades.ARG).date()
    a = cargar()
    if a.get("fecha") == hoy.isoformat() and not forzar:
        print("El análisis de esta semana ya corrió")
        return a
    import yaml
    cfg = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
    m = metricas.cargar()
    datos, metodo = piezas_con_rendimiento(m, hoy)
    analisis = analizar(datos)
    pesos_antes = a.get("pesos", {})
    pesos = pesos_aplicables(analisis)
    cambios = cambios_de_peso(pesos_antes, pesos)
    horarios = horarios_aprendidos(analisis, cfg.get("horarios", {}))
    for k, v in horarios.items():
        if (a.get("horarios") or {}).get(k) != v:
            cambios.append(f"El horario de {FORMATO_PL.get(k, k)} pasa a las {v} (conclusión firme).")

    # prueba A/B: cerrar la anterior (si ya terminó) y abrir la de esta semana
    resultados = []
    prev = a.get("prueba")
    if prev and prev["hasta"] < hoy.isoformat():
        prev["resultado"] = evaluar_prueba(prev, datos)
        a.setdefault("pruebas", []).append(prev)
        resultados.append(prev["resultado"]["texto"])
        prev = None
    nueva = prev if prev and prev["hasta"] >= hoy.isoformat() else elegir_prueba(a, analisis, hoy)
    # las últimas pruebas se reevalúan con los datos nuevos (las piezas se miden 8 días)
    for x in a.get("pruebas", [])[-3:]:
        if x is a["pruebas"][-1] and resultados:
            continue
        r = evaluar_prueba(x, datos)
        if r != x.get("resultado") and r["estado"] != "sin datos":
            x["resultado"] = r
            resultados.append("Actualizo: " + r["texto"])

    concl = conclusiones(analisis) + conclusiones_ml(m)
    n_medidas = len(datos)
    a.update({"fecha": hoy.isoformat(), "metodo": metodo, "piezas_medidas": n_medidas,
              "permiso_insights": {True: "sí", False: "falta (pendiente del dueño)", None: "sin probar"}[
                  (m.get("permisos") or {}).get("insights")],
              "analisis": analisis, "pesos": pesos, "horarios": horarios, "conclusiones": concl, "cambios": cambios,
              "prueba": nueva, "ml": ml_resumen(m), "web": web_resumen(m)})
    resumen = (f"{n_medidas} piezas medidas; {len(concl)} conclusiones "
               f"({sum(c['estado'] == 'firme' for c in concl)} firmes); {len(cambios)} cambios; prueba: {nueva['id']}")
    a.setdefault("historial", []).append({"fecha": hoy.isoformat(), "resumen": resumen})
    a["historial"] = a["historial"][-52:]

    # aviso por Telegram (resumen de las 20:30): "Aprendí X, por eso cambio Y"
    lineas = []
    if cambios:
        lineas += cambios[:5]
    elif concl:
        lineas.append("Aprendí: " + concl[0]["texto"] + ". Todavía no alcanza para cambiar nada.")
    else:
        lineas.append(f"Medí {n_medidas} piezas: todavía no hay diferencias claras, así que sigo variando y midiendo.")
    lineas += resultados
    lineas.append(f"Prueba nueva de la semana: {nueva['que']} (alterno {nueva['a']} y {nueva['b']} hasta el "
                  f"{nueva['hasta'][8:]}/{nueva['hasta'][5:7]}).")
    if a["permiso_insights"].startswith("falta"):
        lineas.append("Sigue pendiente tu permiso de insights de Instagram (los pasos te los mandé).")
    if not simular:
        guardar(a)
        escribir_md(a, MD)
        from pathlib import Path
        if boveda and Path(boveda).is_dir():
            escribir_md(a, Path(boveda) / "Aprendizajes.md", publico=False)
        novedades.anotar("aprendizaje", "🧠 " + lineas[0] + "".join("\n• " + x for x in lineas[1:]))
    print(resumen)
    print("\n".join("  " + x for x in lineas))
    return a


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("semanal")
    s.add_argument("--simular", action="store_true")
    s.add_argument("--forzar", action="store_true")
    s.add_argument("--boveda")
    sub.add_parser("prueba")
    r = sub.add_parser("rama")
    r.add_argument("fecha")
    r.add_argument("formato", nargs="?", default="post")
    x = ap.parse_args()
    if x.cmd == "semanal":
        semanal(x.simular, x.boveda, x.forzar)
    elif x.cmd == "prueba":
        print(json.dumps(cargar().get("prueba"), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(rama(x.fecha, x.formato), ensure_ascii=False))


if __name__ == "__main__":
    main()
