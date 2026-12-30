"""Convierte un plan semanal (YAML) en imágenes listas + entradas del calendario.

Uso:
    python -m agente.planificar planes/2026-10-20.yaml

Formato del plan: ver planes/EJEMPLO.yaml

Diseño (desde 17/12/2026): cada día lleva un tema visual distinto (`disenio.elegir_tema`), con la paleta de la
temporada de su fecha. El tema elegido se guarda en el calendario (`estilo` de cada entrada) para que el día
siguiente no repita. Un día puede fijar partes del tema con `estilo: {portada: collage, titulo: serif}`.
Reglas que se validan: un producto por post, la portada abre con la foto del producto en uso (nada de placas
de solo texto) y dos posts seguidos nunca tienen la misma portada ni los mismos colores.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

from . import calendario, control_fotos, disenio

RAIZ = disenio.RAIZ
CONFIG = disenio.CONFIG
PRODUCTOS = RAIZ / "productos"


def producto(slug):
    carpeta = PRODUCTOS / slug
    info = carpeta / "info.yaml"
    if not info.exists():
        sys.exit(f"No existe el producto '{slug}' (falta {info.relative_to(RAIZ)})")
    datos = yaml.safe_load(info.read_text(encoding="utf-8")) or {}
    datos["carpeta"] = carpeta
    return datos


def foto(slug, nombre):
    ruta = PRODUCTOS / slug / "fotos" / nombre
    if not ruta.exists():
        sys.exit(f"No existe la foto {ruta.relative_to(RAIZ)}")
    if motivo := control_fotos.problema(ruta):   # nada deformado ni quemado llega a Instagram (22/12/2026)
        sys.exit(f"{slug}/{nombre} no se puede publicar: {motivo}")
    return disenio.cargar_foto(ruta)


def png(slug, nombre):
    """Render sin fondo de productos/<slug>/fotos/png/ (lo genera agente/renders.py)."""
    ruta = PRODUCTOS / slug / "fotos" / "png" / nombre
    if not ruta.exists():
        sys.exit(f"No existe {ruta.relative_to(RAIZ)} (corré el workflow renders.yml para ese producto)")
    return ruta


def en_ml(slug):
    """True si el producto ya se vende en Mercado Libre (el cierre manda a la tienda de la bio)."""
    import json
    estado = RAIZ / "contenido" / "mercadolibre.json"
    p = json.loads(estado.read_text(encoding="utf-8")).get("productos", {}).get(slug, {}) if estado.exists() else {}
    return p.get("estado") == "publicado" and bool(p.get("link"))


def color_principal(slug):
    return (producto(slug).get("colores") or ["verde"])[0]


def armar_caption(texto):
    texto = texto.strip()
    existentes = {h.lower() for h in re.findall(r"#\w+", texto)}
    faltan = [h for h in CONFIG["hashtags_base"] if h.lower() not in existentes]
    if faltan:
        texto += ("\n" if existentes else "\n\n") + " ".join(faltan)
    if len(texto) > 2200:
        sys.exit(f"Caption demasiado largo ({len(texto)} > 2200 caracteres)")
    if len(re.findall(r"#\w+", texto)) > 30:
        sys.exit("Instagram permite como máximo 30 hashtags")
    return texto


def png_opcional(slug, nombre):
    ruta = PRODUCTOS / slug / "fotos" / "png" / nombre
    return ruta if slug and ruta.exists() else None


def extras_collage(slug, s):
    """Celdas chicas del collage: otras tomas en uso (uso-2.jpg, uso-3.jpg; regla del 18/12/2026) o, si no hay,
    renders sin fondo (hero + detalle u otro color)."""
    if s.get("extras"):
        return [PRODUCTOS / slug / "fotos" / n if n.endswith(".jpg") else png(slug, n) for n in s["extras"]]
    tomas = sorted(p for p in (PRODUCTOS / slug / "fotos").glob("uso-*.jpg") if p.name != s.get("foto"))
    if tomas:
        return tomas[:2]
    info = producto(slug)
    otros = [f"{c}.png" for c in (info.get("colores_png") or [])[1:3]]
    return [p for p in (png_opcional(slug, n) for n in ["hero.png", "detalle.png"] + otros) if p][:2]


def fotos_combos(slug):
    """[(foto, nombre)] de la toma `combo`: solo la tienen los productos con piezas sueltas de otro color."""
    toma = next((t for t in producto(slug).get("tomas") or [] if t.get("combos")), None)
    if not toma:
        sys.exit(f"{slug} no tiene la toma `combo` con `combos` (AGENTE.md > Productos de varios colores)")
    return [(foto(slug, f"{toma['nombre']}-{n}.jpg"), c["nombre"]) for n, c in enumerate(toma["combos"], 1)]


def foco(slug):
    """Dónde está el producto en su foto en uso (0-1), según la receta: así los recortes no lo dejan afuera."""
    r = (producto(slug).get("en_uso") or {}) if slug else {}
    if r.get("foco"):              # la receta puede fijarlo (ej: vista de frente, el ancla no es la base)
        return tuple(r["foco"])
    if not r.get("punto"):
        return (0.5, 0.5)
    x0, y0, x1, y1 = r.get("recorte") or (0, 0, None, None)
    if x1 is None:
        from PIL import Image
        with Image.open(RAIZ / "fondos" / f"{r['foto']['nombre']}.jpg") as im:
            x1, y1 = im.size
    fx = (r["punto"][0] - x0) / (x1 - x0)
    fy = (r["punto"][1] - y0) / (y1 - y0) - 0.1   # el punto es la base: el producto está un poco más arriba
    return (min(0.9, max(0.1, fx)), min(0.9, max(0.1, fy)))


def foco_foto(slug, nombre, s):
    """Foco del recorte: el del slide (`foco: [x, y]`), el de las tomas en uso (el producto está en el centro del
    cuadro, un poco abajo) o el de la receta vieja de en-uso.jpg."""
    if s.get("foco"):
        return tuple(s["foco"])
    if nombre and (nombre.startswith(("uso-", "colores-", "combo-"))):
        return (0.5, 0.55)
    if nombre == "en-uso.jpg" and slug and producto(slug).get("tomas"):
        return (0.5, 0.55)
    return foco(slug)


def render_slide(s, slug_default, dia=None):
    slug = s.get("producto", slug_default)
    tipo = s["tipo"]
    disenio.FOCO["valor"] = foco_foto(slug, s.get("foto"), s)
    if tipo == "portada":
        # Carpi presenta el producto en TODAS las portadas (pedido del dueño, 18/12/2026); `carpi: no` lo saca
        pose = s.get("carpi", "presenta")
        return disenio.slide_portada(foto(slug, s["foto"]), s["titulo"], s.get("subtitulo"), s.get("etiqueta"),
                                     extras_collage(slug, s) if slug else [], s.get("estilo"),
                                     None if pose in (False, "no") else pose)
    if tipo == "foto":
        return disenio.slide_foto(foto(slug, s["foto"]))
    if tipo == "uso":
        # foto en uso a sangre; `carpi:` = lo que dice Carpi en un globo; `pose:` = Carpi de cuerpo entero señalando
        return disenio.slide_uso(foto(slug, s["foto"]), s.get("titulo"), s.get("texto"), s.get("etiqueta"),
                                 s.get("carpi"), s.get("expresion", "pulgar"), s.get("pose"), s.get("carpi_alto", 560),
                                 s.get("marca", True))
    if tipo == "info":
        return disenio.slide_info(s["titulo"], s["items"], png_opcional(slug, s.get("png", "detalle.png"))
                                  or png_opcional(slug, "hero.png"))
    if tipo == "cta":
        return disenio.slide_cta(s.get("nombre_corto"))
    # estilo catálogo (renders sin fondo de fotos/png/)
    tono = s.get("tono") or disenio.tono_para(color_principal(slug))
    if tipo == "hero":
        return disenio.slide_hero(png(slug, s.get("png", "hero.png")), s["titulo"], s.get("subtitulo"),
                                  s.get("etiqueta"), tono, s.get("sellos", disenio.SELLOS))
    if tipo == "colores" and (s.get("fotos") or list((PRODUCTOS / slug / "fotos").glob("colores-*.jpg"))):
        # tabla de colores con el producto en uso en cada color (agente/en_uso.py, toma `colores`)
        info = producto(slug)
        orden = [c for c in (info.get("colores_png") or info.get("colores") or [])]
        fotos_ = sorted((PRODUCTOS / slug / "fotos").glob("colores-*.jpg"),
                        key=lambda p: orden.index(p.stem[8:]) if p.stem[8:] in orden else 99)
        return disenio.slide_colores_fotos([(disenio.cargar_foto(p), p.stem[8:]) for p in fotos_],
                                           s.get("titulo", "Elegí tu color"), foco=tuple(s.get("foco", (0.5, 0.5))),
                                           apaisado=s.get("apaisado", len(fotos_) == 2), izquierda=s.get("izquierda", False),
                                           grilla=s.get("grilla", True))
    if tipo == "combinaciones":   # "Armalo a tu gusto"
        return disenio.slide_colores_fotos(fotos_combos(slug), s.get("titulo", "Armalo a tu gusto"),
                                           s.get("subtitulo", "Elegí el color de cada parte"),
                                           tuple(s.get("foco", (0.5, 0.5))), s.get("apaisado", True), s.get("izquierda", False),
                                           s.get("grilla", True), "¿Otra mezcla? Pedila")
    if tipo == "colores":
        info = producto(slug)
        colores = info.get("colores_png") or sys.exit(f"{slug} no tiene renders por color (renders.yml)")
        return disenio.slide_colores([(png(slug, f"{c}.png"), c) for c in colores], s.get("titulo", "Elegí tu color"))
    if tipo == "medidas":
        info = producto(slug)
        if "medidas_mm" not in info:
            sys.exit(f"{slug} no tiene medidas_mm (renders.yml)")
        return disenio.slide_medidas(png(slug, s.get("png", "detalle.png")), info["medidas_mm"], info.get("gramos_pieza") or info["gramos"],
                                     s.get("tono", "crema"), s.get("titulo", "Medidas reales"))
    if tipo == "pasos" and s.get("foto"):
        return disenio.slide_pasos_foto(s["titulo"], s["pasos"], foto(slug, s["foto"]), s.get("carpi"))
    if tipo == "pasos":
        return disenio.slide_pasos(s["titulo"], s["pasos"], png(slug, s.get("png", "hero.png")),
                                   s.get("tono", "verde"))
    if tipo == "cta_producto":
        en_uso = PRODUCTOS / slug / "fotos" / s.get("foto", "en-uso.jpg")
        if s.get("foco"):   # recorte propio de la foto del cierre
            disenio.FOCO["valor"] = tuple(s["foco"])
        return disenio.slide_cta_producto(png(slug, s.get("png", "hero.png")), s.get("nombre_corto"), en_ml(slug),
                                          disenio.cargar_foto(en_uso) if en_uso.exists() else None, s.get("estilo"))
    sys.exit(f"Tipo de slide desconocido: {tipo}")


def render_historia(h):
    tipo = h["tipo"]
    if tipo == "hero" and h.get("producto") and (PRODUCTOS / h["producto"] / "fotos" / "en-uso.jpg").exists():
        sys.exit(f"Historia de {h['producto']}: usá `tipo: foto` con una foto en uso (uso-*.jpg) y Carpi, no el render "
                 "sobre fondo liso (`hero`).")
    disenio.FOCO["valor"] = foco(h.get("producto"))
    if tipo == "foto":
        pose = h.get("pose", "senala")
        return disenio.historia_foto(foto(h["producto"], h["foto"]), h["titulo"], h.get("subtitulo"), h.get("etiqueta"),
                                     None if pose in (False, "no") else pose, h.get("carpi"),
                                     int(h.get("carpi_alto", 520)), h.get("carpi_lado", "derecha"),
                                     int(h.get("degradado", 700)), h.get("marca", True))
    if tipo == "votacion":   # "¿cuál combinación te gusta más?": se responde con la letra
        return disenio.historia_combos(fotos_combos(h["producto"]), h.get("titulo", "¿Cuál te gusta más?"),
                                       h.get("subtitulo", "Respondé con la letra"), tuple(h.get("foco", (0.5, 0.5))),
                                       h.get("izquierda", False))
    if tipo == "texto":
        return disenio.historia_texto(h["titulo"], h["texto"], h.get("etiqueta"), h.get("mascota"))
    if tipo == "hero":
        tono = h.get("tono") or disenio.tono_para(color_principal(h["producto"]))
        return disenio.historia_hero(png(h["producto"], h.get("png", "hero.png")), h["titulo"], h.get("subtitulo"),
                                     h.get("etiqueta"), tono)
    sys.exit(f"Tipo de historia desconocido: {tipo}")


PORTADAS_FOTO = {"portada"}


def validar_post(fecha, p, items):
    """Regla de oro (17/12/2026): un producto nuevo por día y la portada es el producto en uso."""
    if not p.get("producto"):
        sys.exit(f"{fecha}: el post no tiene producto. Cada día va un producto nuevo (si faltan, diseñá más: "
                 "AGENTE.md > Regla de oro); los tips y saludos van en historias.")
    primero = p["slides"][0]
    if primero["tipo"] not in PORTADAS_FOTO or not primero.get("foto"):
        sys.exit(f"{fecha}: la portada del post tiene que ser la foto del producto en uso "
                 f"({{tipo: portada, foto: en-uso.jpg, ...}}), no '{primero['tipo']}'. Las placas de solo texto "
                 "están prohibidas como portada del feed.")
    # producto en uso en TODAS las piezas (pedido del dueño, 18/12/2026): nada de renders solos sobre fondo liso
    for s in p["slides"]:
        if s["tipo"] in ("hero", "medidas", "info") or (s["tipo"] == "pasos" and not s.get("foto")):
            sys.exit(f"{fecha}: el slide '{s['tipo']}' muestra el render solo sobre un fondo liso. Usá fotos en uso: "
                     "`uso` (foto + texto, con Carpi), `pasos` con `foto:`, `colores` (fotos colores-*.jpg) o "
                     "`cta_producto` (AGENTE.md > Producto en uso y Carpi en todas las piezas).")
    if primero.get("carpi") in (False, "no"):
        sys.exit(f"{fecha}: Carpi va en la portada de todos los carruseles (presentando el producto)")
    antes = sorted({i["fecha"] for i in items if i.get("producto") == p["producto"] and i["tipo"] != "STORY"
                    and i["fecha"] != fecha and i["estado"] == "publicado"})
    if antes:
        print(f"Aviso {fecha}: {p['producto']} ya salió en el feed el {', '.join(antes)} (los productos no se repiten)",
              file=sys.stderr)


def revisar_ficha(fecha, slug, items):
    """Ficha del producto (AGENTE.md > Entender el producto): avisa si falta y, si el uso cuesta mostrarlo en fotos,
    se fija que haya un reel con IA agendado cerca; si no, lo anota como pendiente (contenido/reels_ia_pendientes.json)
    para hacerlo cuando haya créditos, y mientras tanto va el reel "en uso" gratis."""
    import json
    info = producto(slug)
    ficha = info.get("ficha") or {}
    if not ficha:
        print(f"Aviso {fecha}: {slug} no tiene `ficha` en info.yaml (qué es, cómo se usa, escenas, errores a evitar). "
              "Escribila antes de generar las tomas en uso.", file=sys.stderr)
    if not info.get("tomas"):
        print(f"Aviso {fecha}: {slug} no tiene `tomas` (fotos en uso por escena 3D). Armalas desde las `escenas` de la "
              "ficha: python -m agente.en_uso <slug> --tomas", file=sys.stderr)
    dificil = info.get("uso_dificil_en_foto", ficha.get("uso_dificil_en_foto"))
    if not dificil:
        return
    import datetime as _dt
    f0 = _dt.date.fromisoformat(fecha)
    cerca = [i for i in items if i["tipo"] == "REEL" and i.get("producto") == slug and i.get("ia")
             and abs((_dt.date.fromisoformat(i["fecha"]) - f0).days) <= 7]
    if cerca:
        return
    ruta = RAIZ / "contenido" / "reels_ia_pendientes.json"
    pend = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []
    if not any(x["producto"] == slug for x in pend):
        pend.append({"producto": slug, "desde": fecha, "motivo": ficha.get("uso_dificil_en_foto_motivo", ""),
                     "estado": "pendiente de reel con IA"})
        ruta.write_text(json.dumps(pend, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Aviso {fecha}: {slug} cuesta mostrarlo en fotos: lleva reel con IA (con prioridad sobre los reels en uso). "
          "Quedó en contenido/reels_ia_pendientes.json hasta que haya créditos; mientras, va el reel en uso gratis.",
          file=sys.stderr)


def temas_previos(items, fecha):
    """Temas de los posts anteriores a `fecha` (del calendario), del más viejo al más nuevo."""
    previos = sorted((i for i in items if i["id"].endswith("-post") and i["fecha"] < fecha and i.get("estilo")),
                     key=lambda i: i["fecha"])
    return [i["estilo"] for i in previos[-6:]]


DIM_TEMA = {"plantilla": "portada", "fondo": "fondo", "titulo": "titulo"}  # dimensión de la prueba A/B -> clave del tema


def aprendido():
    """Aprendizaje automático (contenido/aprendizajes.json): pesos, horarios aprendidos y prueba A/B de la semana."""
    from . import aprendizaje
    return aprendizaje.cargar()


def prueba_del_dia(apr, fecha, formato="post"):
    from . import aprendizaje
    return aprendizaje.rama(fecha, formato, apr)


def etiquetas_historia(h):
    con_carpi = h["tipo"] == "foto" and h.get("pose", "senala") not in (False, "no") or bool(h.get("carpi")) \
        or bool(h.get("mascota"))
    return {"plantilla": "producto" if h.get("producto") else "texto", "carpi": con_carpi}


def rehacer_placas(plan, tipo, desde=None, hasta=None):
    """Vuelve a dibujar solo las placas (o historias) de un tipo (ej: colores, votacion) de los días pendientes, con el estilo que ya tiene cada
    día en el calendario. No toca textos, horarios ni las demás imágenes."""
    estilos = {i["fecha"]: i["estilo"] for i in calendario.cargar()
               if i["id"].endswith("-post") and i["estado"] == "pendiente" and i.get("estilo")}
    hechas = []
    for dia in plan["dias"]:
        fecha = str(dia["fecha"])
        if fecha not in estilos or (desde and fecha < desde) or (hasta and fecha > hasta):
            continue
        disenio.aplicar(estilos[fecha], fecha)
        for n, s in enumerate((dia.get("post") or {}).get("slides", []), 1):
            if s["tipo"] == tipo:
                hechas.append(disenio.guardar(render_slide(s, dia["post"].get("producto")),
                                              RAIZ / "contenido" / "media" / fecha / f"post-{n}.jpg"))
        for n, h in enumerate(dia.get("historias", []), 1):
            if h["tipo"] == tipo:
                hechas.append(disenio.guardar(render_historia(h),
                                              RAIZ / "contenido" / "media" / fecha / f"historia-{n}.jpg"))
    return hechas


def procesar(plan, reemplazar=False, desde=None, hasta=None):
    from . import etiquetas
    items = calendario.cargar()
    apr = aprendido()
    pesos_post = (apr.get("pesos") or {}).get("post") or {}
    if desde:  # rehacer solo desde una fecha (los días anteriores del plan quedan como están)
        plan = dict(plan, dias=[d for d in plan["dias"] if str(d["fecha"]) >= desde])
    if hasta:  # ... y hasta otra (los siguientes también quedan como están)
        plan = dict(plan, dias=[d for d in plan["dias"] if str(d["fecha"]) <= hasta])
    horarios = dict(CONFIG["horarios"], **(apr.get("horarios") or {}))  # horarios aprendidos (solo conclusiones firmes)
    nuevos = []
    anteriores = None
    for dia in plan["dias"]:
        fecha = str(dia["fecha"])
        carpeta = RAIZ / "contenido" / "media" / fecha
        rel = lambda p: p.relative_to(RAIZ).as_posix()
        if anteriores is None:
            anteriores = temas_previos(items, fecha)
        ab = prueba_del_dia(apr, fecha, "post")
        forzar = {DIM_TEMA[ab["dimension"]]: ab["valor"]} if ab and ab["dimension"] in DIM_TEMA else None
        tema = disenio.elegir_tema(fecha, anteriores, pesos_post, forzar)
        tema.update(dia.get("estilo") or {})
        if anteriores and all(tema.get(k) == anteriores[-1].get(k) for k in ("portada", "combo")):
            sys.exit(f"{fecha}: el estilo fijado repite la portada y los colores del día anterior")
        disenio.aplicar(tema, fecha)
        anteriores.append(tema)
        estilo = {k: tema[k] for k in ("nombre", "temporada", "portada", "fondo", "titulo", "cierre", "combo", "claro")}

        if "post" in dia:
            p = dia["post"]
            validar_post(fecha, p, items)
            revisar_ficha(fecha, p["producto"], items)
            rutas = []
            for n, s in enumerate(p["slides"], 1):
                rutas.append(rel(disenio.guardar(render_slide(s, p.get("producto")), carpeta / f"post-{n}.jpg")))
            entrada = {
                "id": f"{fecha}-post", "fecha": fecha, "hora": horarios["post"],
                "tipo": "CAROUSEL" if len(rutas) > 1 else "IMAGE",
                "producto": p.get("producto"), "imagenes": rutas,
                "caption": armar_caption(p["caption"]), "estado": "pendiente", "estilo": estilo,
            }
            # prueba A/B de la semana (AGENTE.md > Aprendizaje automático): la rama del día queda en las etiquetas
            prueba = None
            if ab and ab["dimension"] == "hora" and not dia.get("hora_post"):
                entrada["hora"] = ab["valor"]
                prueba = ab
            elif ab and ab["dimension"] in DIM_TEMA and tema.get(DIM_TEMA[ab["dimension"]]) == ab["valor"]:
                prueba = ab
            elif ab and ab["dimension"] == "gancho":
                if etiquetas.gancho(entrada["caption"]) == ab["valor"]:
                    prueba = ab
                else:
                    print(f"Aviso {fecha}: prueba A/B {ab['id']}: hoy el caption tendría que arrancar con "
                          f"{ab['valor']} (rama {ab['rama'].upper()}); no cuenta para la prueba.", file=sys.stderr)
            elif ab:
                print(f"Aviso {fecha}: la prueba A/B {ab['id']} no se pudo aplicar hoy (repetía lo de ayer o el plan "
                      "fija ese estilo).", file=sys.stderr)
            if dia.get("hora_post"):
                entrada["hora"] = str(dia["hora_post"])
            entrada["etiquetas"] = etiquetas.para_nueva(entrada, {
                "prueba": f"{prueba['id']}:{prueba['rama']}" if prueba else None, "carpi": True})
            nuevos.append(entrada)

        if "reel" in dia:
            # reel del producto del día: acá solo se agenda; el video lo arma `python -m agente.reel --plan <plan>`
            # (workflow reel.yml) en contenido/media/<fecha>/reel.mp4. Si el video no está, no se publica.
            rl = dia["reel"]
            slug = rl.get("producto") or dia.get("post", {}).get("producto")
            producto(slug)
            entrada = {
                "id": f"{fecha}-reel", "fecha": fecha, "hora": rl.get("hora") or horarios.get("reel", "19:00"), "tipo": "REEL",
                "producto": slug, "imagenes": [rel(carpeta / "reel.mp4")],
                "caption": armar_caption(rl.get("caption") or dia["post"]["caption"]), "estado": "pendiente",
            }
            entrada["etiquetas"] = etiquetas.para_nueva(entrada, {
                "gancho": etiquetas.gancho(rl.get("gancho")) or None, "atmosfera": rl.get("atmosfera"),
                "plantilla": "ia" if rl.get("ia") else "en-uso", "carpi": False, "voz": False})
            nuevos.append(entrada)

        for n, h in enumerate(dia.get("historias", []), 1):
            ruta = rel(disenio.guardar(render_historia(h), carpeta / f"historia-{n}.jpg"))
            entrada = {
                "id": f"{fecha}-historia-{n}", "fecha": fecha, "hora": horarios[f"historia-{n}"],
                "tipo": "STORY", "producto": h.get("producto"), "imagenes": [ruta],
                "estado": "pendiente", "estilo": estilo,
            }
            entrada["etiquetas"] = etiquetas.para_nueva(entrada, etiquetas_historia(h))
            nuevos.append(entrada)

    ids_nuevos = {n["id"] for n in nuevos}
    choques = [i["id"] for i in items if i["id"] in ids_nuevos]
    publicados = [i["id"] for i in items if i["id"] in ids_nuevos and i["estado"] == "publicado"]
    if publicados:
        sys.exit(f"Estas entradas ya se publicaron, no se pueden reemplazar: {publicados}")
    if choques and not reemplazar:
        sys.exit(f"Ya hay entradas con estos ids (usá --reemplazar): {choques}")
    items = [i for i in items if i["id"] not in ids_nuevos] + nuevos
    calendario.guardar(items)
    return nuevos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--reemplazar", action="store_true", help="pisa entradas pendientes con el mismo id")
    ap.add_argument("--desde", help="AAAA-MM-DD: procesa solo los días desde esa fecha")
    ap.add_argument("--hasta", help="AAAA-MM-DD: procesa solo los días hasta esa fecha")
    ap.add_argument("--placas", help="rehace solo las placas de ese tipo (ej: colores) de los posts pendientes")
    args = ap.parse_args()
    plan = yaml.safe_load(Path(args.plan).read_text(encoding="utf-8"))
    if args.placas:
        print("\n".join(str(r) for r in rehacer_placas(plan, args.placas, args.desde, args.hasta)))
        return
    nuevos = procesar(plan, args.reemplazar, args.desde, args.hasta)
    for n in nuevos:
        print(f"{n['id']:<24} {n['hora']}  {n['tipo']:<8} {len(n['imagenes'])} img  {n.get('estilo', {}).get('nombre', '')}")


if __name__ == "__main__":
    main()
