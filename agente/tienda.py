"""Página de tienda de GolfCraft3D (GitHub Pages): vidriera con todos los productos y botón a Mercado Libre.

Uso (lo corre el workflow tienda.yml cada vez que cambia un producto o una publicación de ML):
    python -m agente.tienda [--salida sitio]

Lee productos/*/info.yaml, los renders sin fondo de fotos/png/ y los links de contenido/mercadolibre.json,
y genera un sitio estático (index.html + imágenes webp) en `sitio/`. El link de esta página va en la bio de Instagram.

Web 3D (17/12/2026, pedido del dueño): hero a pantalla completa tipo carrusel con los productos que resuelven
problemas (y los navideños en temporada), cada uno con su color de fondo y su palabra gigante, el producto real en
3D (`productos/<slug>/3d/modelo.glb`, lo arma `python -m agente.modelos3d`) que gira, se pinta en vivo y se prueba
en casa con realidad aumentada; panel con color, cantidad (descuento por mayor) y precio, y debajo el catálogo.
    python -m agente.tienda --previa   # incluye los productos que todavía no salieron en IG (solo para revisar)

Un producto aparece en la web recién cuando sale en un post de Instagram (contenido/calendario.json), igual que
la propuesta de Mercado Libre: así la web, Instagram y ML se estrenan juntos.
    python -m agente.tienda --en-ig    # imprime los productos que ya salieron en Instagram (lo usa publicar.yml)
"""
import argparse
import json
import re
from urllib.parse import quote
import shutil
import time
from html import escape, unescape
from pathlib import Path

import yaml
from PIL import Image

from . import calendario, control_fotos, credito, paginas, vacaciones
from .calendario import RAIZ
from .disenio import recortar

CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
USUARIO_IG = CONFIG["marca"]["usuario"].lstrip("@")
DM = f"https://ig.me/m/{USUARIO_IG}"
PLANTILLA = RAIZ / "agente" / "plantillas" / "tienda.html"

CATEGORIAS = [  # (categoría, palabras del slug); la primera que coincide gana. info.yaml > categoria la pisa.
    ("Regalos", ("trofeo", "secreto", "regalo")),
    ("Entrenamiento", ("entrenador", "guia", "arco", "alineacion", "putting", "swing")),
    ("Accesorios", ("",)),
]


def categoria(slug, info):
    if info.get("categoria"):
        return info["categoria"]
    return next(c for c, claves in CATEGORIAS if any(k in slug for k in claves))


def webp(origen, destino, ancho):
    im = recortar(origen)
    # sombra más suave que en Instagram: en la web, sobre fondo claro, se ve como mancha
    alfa = im.getchannel("A").point(lambda v: v if v > 200 else int(v * 0.5))
    im.putalpha(alfa)
    im.thumbnail((ancho, ancho), Image.LANCZOS)
    destino.parent.mkdir(parents=True, exist_ok=True)
    # method=5: misma calidad y peso que 6, unas 20 veces más rápido (con 6 la web tardaba 15 min en armarse)
    im.save(destino, "WEBP", quality=82, method=5)


def foto_cuadrada(origen, destino):
    foto = Image.open(origen).convert("RGB")
    lado = min(foto.size)
    foto = foto.crop(((foto.width - lado) // 2, (foto.height - lado) // 2,
                      (foto.width + lado) // 2, (foto.height + lado) // 2))
    foto.thumbnail((720, 720), Image.LANCZOS)
    destino.parent.mkdir(parents=True, exist_ok=True)
    foto.save(destino, "WEBP", quality=80, method=5)


def precio(plata):
    return "$" + f"{round(plata):,}".replace(",", ".")


def _rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mezclar(h, otro, t):
    """Mezcla dos colores hex (t = cuánto del otro)."""
    a, b = _rgb(h), _rgb(otro)
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def oscuro(h):
    r, g, b = _rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < 150


def fondos_temporada(hoy=None):
    """Colores de fondo del hero: el verde de la marca + los fondos oscuros de la paleta de temporada (config.yaml)."""
    hoy = hoy or time.strftime("%m-%d")
    fondos = [CONFIG["marca"]["color_principal"]]
    for t in CONFIG.get("temporadas", []):
        d, h = t["desde"], t["hasta"]
        if (d <= hoy <= h) if d <= h else (hoy >= d or hoy <= h):
            for combo in t["combos"]:
                c = t["colores"].get(combo[0])
                if c and oscuro(c) and all(sum(abs(x - y) for x, y in zip(_rgb(c), _rgb(f))) > 60 for f in fondos):
                    fondos.append(c)
            break
    return fondos


PALABRAS = [  # palabra gigante de fondo si info.yaml no trae `palabra`
    ("navid", "NAVIDAD"), ("regalo", "REGALO"), ("putt", "PUTT"), ("swing", "SWING"), ("tee", "TEES"),
    ("green", "GREEN"), ("hoyo", "HOYO"), ("marcador", "MARCA"), ("pelota", "BOLA"), ("guante", "GUANTE"),
    ("bolsa", "BOLSA"), ("pared", "PARED"), ("varilla", "VARILLAS"), ("trofeo", "TROFEO"), ("", "GOLF"),
]
NAVIDENOS = ("navid", "papa-noel", "regalo", "arbol-de-navidad")


def palabra(slug, info):
    return str(info.get("palabra") or next(p for k, p in PALABRAS if k in slug)).upper()


def precio_unidad(base, descuento=0.0):
    """Precio por unidad en la web, con descuento, sin bajar nunca del precio mínimo (regla del 17/12/2026)."""
    prod = CONFIG["produccion"]
    paso = prod.get("redondeo", 100)
    valor = -(-base * (1 - descuento) // paso) * paso
    return int(max(prod.get("precio_minimo", 5000), valor))


# partes que se leen o se ven solo si contrastan con el cuerpo: la web no deja elegirlas del mismo color
CONTRASTE = ("letra", "logo", "nombre", "inicial", "marca", "motivo", "linea", "línea", "raya", "acento", "número", "cinta")
COLORES_PARTE = ("blanco", "negro", "rojo", "azul", "amarillo", "verde", "gris")


def partes_color(slug, info, colores):
    """Selector de color por parte (23/12/2026, pedido del dueño): solo partes que son piezas separadas de verdad.

    Un relieve de la misma pieza (el logo del arco) no se ofrece: no se puede imprimir de otro color. La primera parte
    de `combinaciones` es el cuerpo (los `colores_png`); las demás son, en orden, las `piezas` con `color:` propio, que
    es el color que se ve en la foto y en el 3D (material `fijo-<color>`). Si una pieza suelta no tiene `color:`, se
    declara en info.yaml > partes_sueltas: [nombre de la parte] (en la foto sale del color del cuerpo).
    """
    combos = [c for c in info.get("combinaciones") or [] if isinstance(c.get("colores"), dict)]
    if not combos or not colores or info.get("colores_cerrados"):
        return None
    nombres = list(combos[0]["colores"])
    fijos = []
    for p in (info.get("piezas") or [])[1:]:
        if isinstance(p, dict) and p.get("color") and not p.get("foto") and p["color"] not in fijos:
            fijos.append(p["color"])
    sueltas = info.get("partes_sueltas") or []
    if len(nombres) < 2 or len(nombres) - 1 != (len(fijos) or len(sueltas)):
        return None
    partes = [{"nombre": n, "base": base, "contraste": any(k in n for k in CONTRASTE)}
              for n, base in zip(nombres[1:], fijos or [None] * len(sueltas))]
    armadas = [{"nombre": c["nombre"], "colores": list(c["colores"].values())} for c in combos
               if list(c["colores"]) == nombres and c["colores"][nombres[0]] in colores
               and all(x in CONFIG["colores"] for x in c["colores"].values())]
    return {"cuerpo": nombres[0], "partes": partes, "combos": armadas}


def en_instagram():
    return sorted({i["producto"] for i in calendario.cargar()
                   if i["estado"] == "publicado" and i["tipo"] != "STORY" and i.get("producto")})


def productos(salida, previa=False):
    ya_salieron = set(en_instagram())
    ml = {}
    estado_ml = RAIZ / "contenido" / "mercadolibre.json"
    if estado_ml.exists():
        ml = json.loads(estado_ml.read_text(encoding="utf-8")).get("productos", {})
    aprobados = {}
    propuestos = RAIZ / "productos" / "propuestos.json"
    if propuestos.exists():
        aprobados = {p["slug"]: p.get("respondido") for p in json.loads(propuestos.read_text(encoding="utf-8"))
                     if p.get("estado") == "aprobado"}
    # "Nuevo" = el último lote aprobado (si hay más de un lote)
    ultimo = max(aprobados.values()) if len(set(aprobados.values())) > 1 else None
    lista = []
    for info_yaml in sorted((RAIZ / "productos").glob("*/info.yaml")):
        slug = info_yaml.parent.name
        png = info_yaml.parent / "fotos" / "png"
        if slug.startswith("_") or not (png / "hero.png").exists():
            continue
        p = ml.get(slug, {})
        info = yaml.safe_load(info_yaml.read_text(encoding="utf-8"))
        # ig_permalink: el dueño ya lo había publicado a mano en Instagram (Colección 40, jul-ago 2026);
        # en_web: true = va a la web sin esperar el estreno en Instagram
        if slug not in ya_salieron and p.get("estado") != "publicado" and not (info.get("ig_permalink")
                or info.get("en_web")) and not previa:
            continue  # todavía no se estrenó en Instagram
        if info.get("en_preparacion"):
            continue  # el agente todavía está haciendo sus fotos en uso (Colección 40, 22/12/2026)
        if control_fotos.falta_aprobar(info):
            continue  # nadie comparó sus fotos con la foto real del producto (info.yaml > fotos_aprobadas)
        if info.get("descartado"):
            continue  # el dueño lo dio de baja (info.yaml > descartado: {fecha, motivo})
        colores = [c for c in (info.get("colores_png") or []) if (png / f"{c}.png").exists()]
        for c in colores:
            webp(png / f"{c}.png", salida / "img" / slug / f"{c}.webp", 720)
        # regla de oro (17/12/2026): la tarjeta abre con el producto en uso; los colores cambian al render
        en_uso = info_yaml.parent / "fotos" / "en-uso.jpg"
        motivo = control_fotos.problema(en_uso) if en_uso.exists() else "no existe"
        if motivo and en_uso.exists():   # sin sello del control: la tarjeta abre con el render de catálogo
            print(f"AVISO {slug}: la web no muestra la foto en uso: {motivo}")
        # productos chicos que en la web se venden de a varios (29/12/2026): la primera foto muestra todo lo que viene
        pack = info.get("pack_en_la_web") or {}
        if pack:
            foto_pack = info_yaml.parent / "fotos" / "uso-pack.jpg"
            if mal := control_fotos.problema(foto_pack) if foto_pack.exists() else "no existe":
                print(f"AVISO {slug}: la web abre sin la foto de todo lo que viene en el pack: {mal}")
            else:
                en_uso, motivo = foto_pack, None
        if not motivo:
            foto_cuadrada(en_uso, salida / "img" / slug / "en-uso.webp")
        # las otras tomas en uso (galería de la página del producto), con el mismo control de calidad
        for k in (1, 2, 3):
            toma = info_yaml.parent / "fotos" / f"uso-{k}.jpg"
            if toma.exists() and not control_fotos.problema(toma):
                foto_cuadrada(toma, salida / "img" / slug / f"uso-{k}.webp")
        en_ml = p.get("estado") == "publicado" and p.get("link")
        fila = next((x for x in p.get("calculo", []) if x["pack"] == p.get("pack")), None)
        nuevo = ultimo is not None and aprobados.get(slug) == ultimo
        # modelo 3D real (GLB liviano) y piezas de muestra (pelotas, palos) que no vienen incluidas
        glb = info_yaml.parent / "3d" / "modelo.glb"
        modelo = None
        if glb.exists():
            (salida / "3d").mkdir(exist_ok=True)
            shutil.copy(glb, salida / "3d" / f"{slug}.glb")
            modelo = f"3d/{slug}.glb"
        # giro de 360° pre-renderizado (Colección Golf, 18/12/2026): cuadros webp del color principal, sin GLB
        giro, giro_color = 0, None
        # solo giros hechos con el render arreglado (los de antes del 22/12/2026 deformaban el producto)
        if not modelo and info.get("giro_dir") and not control_fotos.carpeta_vieja(RAIZ / info["giro_dir"]):
            sub = next((d for d in sorted((RAIZ / info["giro_dir"]).iterdir()) if d.is_dir()), None)
            cuadros = sorted(sub.glob("*.webp")) if sub else []
            if cuadros:
                (salida / "img" / slug / "giro").mkdir(parents=True, exist_ok=True)
                for k, f in enumerate(cuadros):
                    shutil.copy(f, salida / "img" / slug / "giro" / f"{k:02d}.webp")
                giro, giro_color = len(cuadros), sub.name
        muestra = any(isinstance(x, dict) and x.get("foto") for x in info.get("piezas") or [])
        medidas = info.get("medidas_unidad") or info.get("medidas_mm") or {}   # packs: lo que mide cada unidad
        if not isinstance(medidas, dict):   # un texto suelto en una ficha no puede frenar toda la web
            print(f"AVISO {slug}: medidas_unidad tiene que ser largo/ancho/alto")
            medidas = {}
        base = precio_unidad(float(info.get("precio") or 0))
        lista.append({
            "slug": slug, "nombre": pack.get("nombre") or info["nombre"],
            "descripcion": (pack.get("descripcion") or info.get("descripcion") or "").strip(),
            "piezas": pack.get("piezas") or pack.get("unidades"), "incluye": pack.get("incluye"),   # solo los packs de la web
            "categoria": categoria(slug, info),
            "colores": [{"nombre": c, "hex": CONFIG["colores"][c]} for c in colores],
            "armar": partes_color(slug, info, colores),
            "propio": info.get("origen") == "propio", "nuevo": nuevo, "en_uso": not motivo,
            "ml": p.get("link") if en_ml else None,
            "pack": p.get("pack") if en_ml else None,
            "precio": precio(fila["precio"]) if en_ml and fila else None,
            "destacado": bool(info.get("destacado")),
            "problema": (info.get("problema") or "").strip(), "palabra": palabra(slug, info),
            "modelo": modelo, "giro": giro, "giro_color": giro_color, "muestra": muestra, "precio_web": base,
            "autor": credito.linea(info),
            "medidas": pack["medidas"] if "medidas" in pack else
                       [round(medidas[k]) for k in ("largo", "ancho", "alto") if medidas.get(k)],
            "navideno": any(k in slug for k in NAVIDENOS),
            "personalizable": "nombre" in slug or "inicial" in slug,
            # variantes (21/12/2026, pedido del dueño): el mismo producto en otro tamaño es UNA publicación con
            # selector ("Compacto" / "Grande"). En info.yaml: variante_de: <slug principal>, variante: "Grande".
            "grupo": info.get("variante_de") or slug, "variante": info.get("variante"),
            # precio propio por cantidad, en lugar del descuento general: [[2, 11100], [4, 20700]] (llavero de Carpi, 28/12/2026)
            "packs": sorted([int(k), int(v)] for k, v in (info.get("packs_web") or {}).items()) or None,
        })
        con_promo(lista[-1], p if en_ml else {}, fila)
    return sellos(ordenar(agrupar_variantes(lista)))


def rendimiento():
    """Puntaje de cada producto con datos reales (21/12/2026, pedido del dueño: la web de mejor a peor).
    Instagram: por cada pieza medida, alcance e interacción (me gusta, comentarios, guardados x3, compartidas x3)
    relativos a la mediana de su formato; se promedia por producto. Mercado Libre: ventas (pesan mucho) y visitas
    de los últimos 7 días. Web: toques del botón de WhatsApp de cada producto."""
    import statistics as st
    ruta = RAIZ / "contenido" / "metricas.json"
    if not ruta.exists():
        return {}
    m = json.loads(ruta.read_text(encoding="utf-8"))
    piezas = [p for p in m.get("piezas", {}).values() if p.get("ig") and (p.get("etiquetas") or {}).get("producto")]

    def inter(ig):
        return (ig.get("me_gusta", 0) + ig.get("comentarios", 0) * 2 + ig.get("guardados", 0) * 3
                + ig.get("compartidas", 0) * 3)
    por_formato = {}
    for p in piezas:
        por_formato.setdefault(p["etiquetas"].get("formato", p.get("tipo")), []).append(p)
    valores = {}
    for ps in por_formato.values():
        med_a = st.median([p["ig"].get("alcance", 0) for p in ps]) or 1
        med_i = st.median([inter(p["ig"]) for p in ps]) or 1
        for p in ps:
            v = p["ig"].get("alcance", 0) / med_a + inter(p["ig"]) / med_i
            valores.setdefault(p["etiquetas"]["producto"], []).append(v)
    puntaje = {k: sum(v) / len(v) for k, v in valores.items()}
    ml = m.get("ml") or {}
    if ml:
        ultimo = ml[max(ml)]
        for slug, d in ultimo.items():
            puntaje[slug] = puntaje.get(slug, 0) + 4 * d.get("ventas", 0) + 0.3 * d.get("visitas_7d", 0) + d.get("preguntas", 0)
    for dia in ((m.get("web") or {}).get("dias") or {}).values():
        for clave, n in (dia.get("totales") or {}).items():
            slug = clave[3:] if clave.startswith("wa-") else None
            if slug:
                puntaje[slug] = puntaje.get(slug, 0) + 0.5 * n
    return puntaje


def sellos(lista):
    """Sellos de la web, solo verdaderos (AGENTE.md > "Qué producto va primero en la web"): un sello por producto
    como máximo y no más de un tercio del catálogo visible. "Más elegido" y "Mejor valorado" necesitan datos reales."""
    ruta = RAIZ / "contenido" / "metricas.json"
    m = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    ventas, resenas = {}, {}
    for dia in (m.get("ml") or {}).values():          # foto semanal: se toma el máximo, nunca se suma de más
        for slug, d in dia.items():
            ventas[slug] = max(ventas.get(slug, 0), d.get("ventas", 0))
            if d.get("resenas_n"):
                resenas[slug] = (d.get("resenas_promedio", 0), d["resenas_n"])
    toques = {}
    for dia in ((m.get("web") or {}).get("dias") or {}).values():
        for clave, n in (dia.get("totales") or {}).items():
            if clave.startswith("wa-"):
                toques[clave[3:]] = max(toques.get(clave[3:], 0), n)
    visibles = [p for p in lista if not p.get("oculto")]
    tope = max(1, len(visibles) // 3)
    usados = 0

    def poner(p, texto):
        nonlocal usados
        if usados < tope and not p.get("sello"):
            p["sello"] = texto
            usados += 1
    elegidos = sorted((p for p in visibles if ventas.get(p["slug"], 0) + toques.get(p["slug"], 0) >= 1),
                      key=lambda p: -(3 * ventas.get(p["slug"], 0) + toques.get(p["slug"], 0)))
    for p in elegidos[:3]:
        poner(p, "Más elegido")
    for p in visibles:
        prom, n = resenas.get(p["slug"], (0, 0))
        if prom >= 4.5 and n >= 3:
            poner(p, "Mejor valorado")
    evaluados = [(evaluacion(p["slug"]), p) for p in visibles]
    evaluados = sorted(((e, p) for e, p in evaluados if e is not None), key=lambda x: -x[0])
    caros = [p for e, p in evaluados if p["precio_web"] >= 15000 and e >= 7][:3]
    for p in caros + [p for e, p in evaluados if e >= 7.5][:2]:
        poner(p, "Recomendado por Carpi")
    for p in visibles:
        ruta_i = RAIZ / "productos" / p["slug"] / "info.yaml"
        ev = (yaml.safe_load(ruta_i.read_text(encoding="utf-8")) or {}).get("evaluacion") or {} if ruta_i.exists() else {}
        if isinstance(ev.get("regalo"), (int, float)) and ev["regalo"] >= 8:
            poner(p, "Ideal para regalar")
    return lista


def agrupar_variantes(lista):
    """Junta los tamaños de un mismo producto: todos llevan `variantes` [{slug, nombre, precio_web}] y solo el
    principal (el del grupo) se ve en el catálogo y el hero; los demás quedan `oculto` (se llega con el selector)."""
    grupos = {}
    for p in lista:
        grupos.setdefault(p["grupo"], []).append(p)
    for g, ps in grupos.items():
        if len(ps) < 2:
            continue
        ps.sort(key=lambda p: p["precio_web"])
        vs = [{"slug": p["slug"], "nombre": p["variante"] or p["nombre"], "precio_web": p["precio_web"]} for p in ps]
        principal = next((p for p in ps if p["slug"] == g), ps[0])
        for p in ps:
            p["variantes"] = vs
            p["oculto"] = p is not principal
    return lista


ORDEN = RAIZ / "contenido" / "orden-web.json"


def evaluacion(slug):
    """Criterio del agente (AGENTE.md > "Qué producto va primero en la web"): `evaluacion` en info.yaml, notas
    de 1 a 10. Devuelve el promedio ponderado (0-10) o None si todavía no se evaluó."""
    ruta = RAIZ / "productos" / slug / "info.yaml"
    if not ruta.exists():
        return None
    ev = (yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}).get("evaluacion") or {}
    pesos = {"compra": 3, "funcion": 2, "lindo": 2, "innovador": 1.5, "publico": 1.5, "regalo": 1}
    notas = {k: float(ev[k]) for k in pesos if isinstance(ev.get(k), (int, float))}
    if not notas:
        return None
    return sum(notas[k] * pesos[k] for k in notas) / sum(pesos[k] for k in notas)


def ordenar(lista):
    """Orden de la web (contenido/orden-web.json, que guarda la página "Orden de la tienda" del dueño):
    - modo "dueño": exactamente el orden que guardó el dueño; lo que no está en su lista va después, de mejor a peor.
    - modo "agente": el agente decide con su criterio. Puntaje = 45 % evaluación del agente (`evaluacion` en
      info.yaml: compra, función, lindo, innovador, público, regalo) + 35 % rendimiento real (Instagram, ML, web)
      + 20 % el lugar que le dio el dueño. Se usa cuando todo el catálogo está en la web y evaluado.
    Sin archivo: `tienda.primero` de config.yaml y después el rendimiento.
    Nunca dos seguidos del mismo color principal en la parte automática."""
    import statistics as st
    visibles = [p for p in lista if not p.get("oculto")]
    ocultos = [p for p in lista if p.get("oculto")]
    cfg = json.loads(ORDEN.read_text(encoding="utf-8")) if ORDEN.exists() else {}
    modo = cfg.get("modo", "dueño")
    del_duenio = [s for s in (cfg.get("slugs") or (CONFIG.get("tienda") or {}).get("primero") or [])]
    pts = rendimiento()
    medio = st.median(pts.values()) if pts else 0
    for p in visibles:
        p["puntaje"] = round(pts.get(p["slug"], medio), 3)
    if modo == "agente":
        n = max(len(del_duenio), 1)
        def total(p):
            ev = evaluacion(p["slug"])
            ev = 5.0 if ev is None else ev
            lugar = 1 - del_duenio.index(p["slug"]) / n if p["slug"] in del_duenio else 0.3
            # relativo al producto medio y con techo: con pocos datos, dos "me gusta" no mandan un producto arriba
            rinde = p["puntaje"] / ((p["puntaje"] + medio) or 1)
            return 0.45 * ev / 10 + 0.35 * rinde + 0.20 * lugar
        for p in visibles:
            p["puntaje_agente"] = round(total(p), 4)
        visibles.sort(key=lambda p: -p["puntaje_agente"])
        return sin_seguidos(visibles) + ocultos
    elegidos = sorted((p for p in visibles if p["slug"] in del_duenio), key=lambda p: del_duenio.index(p["slug"]))
    resto = [p for p in visibles if p["slug"] not in del_duenio]
    resto.sort(key=lambda x: (-x["puntaje"], x["ml"] is None, not x.get("promo"), x["nombre"]))
    return elegidos + sin_seguidos(resto, previo=(elegidos[-1] if elegidos else None)) + ocultos


def sin_seguidos(lista, previo=None):
    """Dos productos seguidos del catálogo nunca con el mismo color principal (AGENTE.md, "Elegir los colores").
    Mantiene el orden lo más posible: si el que sigue repite color, adelanta el próximo que no repite."""
    def color(p):
        return p["colores"][0]["nombre"] if p.get("colores") else None
    resto, orden = list(lista), []
    while resto:
        prev = color(orden[-1]) if orden else (color(previo) if previo else None)
        k = next((i for i, p in enumerate(resto) if color(p) is None or color(p) != prev), 0)
        orden.append(resto.pop(k))
    return orden


def con_promo(producto, p, fila):
    """Precio tachado y cinta "promo" si el producto está en una promo activa (agente/promos.py)."""
    from .promos import activa_para
    pr = activa_para(producto["slug"])
    if not pr:
        # Producto con `sin_promo_hasta` que entró en una promo antes de marcarlo: en ML ya está rebajado. Se muestra
        # ese precio, que es el real, pero sin tachado.
        from .promos import cargar
        for otra in cargar().get("activas", []):
            for a in otra.get("avisos", []):
                if fila and a["slug"] == producto["slug"] and a["pack"] == p.get("pack") and a.get("precio_promo") and a.get("modo") != "error":
                    producto["precio"] = precio(a["precio_promo"])
        return
    producto["promo"] = {"nombre": pr["nombre"], "frase": pr.get("frase", ""), "tipo": pr["tipo"],
                         "hasta": time.strftime("%d/%m", time.strptime(pr["hasta"], "%Y-%m-%d")),
                         "vence": pr["hasta"]}  # la página la apaga sola pasado ese día, aunque no se haya rearmado
    if pr["tipo"] == "descuento" and pr.get("descuento"):
        producto["promo"]["descuento"] = float(pr["descuento"])  # la web lo aplica sin bajar del precio mínimo
    aviso = next((a for a in pr.get("avisos", []) if a["slug"] == producto["slug"] and a.get("precio_promo")
                  and p.get("pack") == a["pack"] and a.get("modo") != "error"), None)
    if aviso and fila:
        producto["precio_antes"] = precio(aviso["precio_base"])
        producto["precio"] = precio(aviso["precio_promo"])
        producto["promo"]["etiqueta"] = f"-{round((1 - aviso['precio_promo'] / aviso['precio_base']) * 100)}%"
    elif pr["tipo"] == "mayorista":
        producto["promo"]["etiqueta"] = "2+ con descuento"


def heroe(lista, temporada_clave, cuantos=8):
    """Productos del hero: los que resuelven un problema (con 3D primero) y, en Navidad, hasta 3 navideños adelante."""
    if (12, 20) < time.gmtime(time.time() - 3 * 3600)[1:3] or time.gmtime(time.time() - 3 * 3600)[1] == 1:   # lo que se pida ya no llega para Navidad
        temporada_clave = "pasada"

    def puntaje(p):
        return ((p["navideno"] and temporada_clave == "navidad") * 100 + bool(p["problema"]) * 20 + bool(p["modelo"]) * 12
                + (p["categoria"] == "Entrenamiento") * 6 + p["en_uso"] * 3 + bool(p["ml"]) * 2 + p["destacado"] * 4)
    candidatos = [p for p in lista if not p.get("oculto") and p["colores"] and (p["problema"] or p["modelo"] or p["destacado"])
                  and (temporada_clave == "navidad" or not p["navideno"])]
    candidatos.sort(key=lambda p: (-puntaje(p), -p["precio_web"]))
    navidad, utiles, palabras = [], [], set()
    for p in candidatos:
        if p["palabra"] in palabras:
            continue
        grupo = navidad if p["navideno"] else utiles
        if p["navideno"] and len(navidad) >= 3:
            continue
        grupo.append(p["slug"])
        palabras.add(p["palabra"])
    # un navideño de entrada (temporada) y después alternados: 1 navideño cada 2 productos que resuelven problemas
    orden = []
    while (navidad or utiles) and len(orden) < cuantos:
        if navidad:
            orden.append(navidad.pop(0))
        orden += utiles[:2]
        utiles = utiles[2:]
    return orden[:cuantos]


CARPI = {  # imagen de Carpi en la web -> archivo (las que tienen el logo de la marca)
    "cuerpo": "assets/mascota/web/carpi-cuerpo.png", "tres-cuartos": "assets/mascota/web/carpi-tres-cuartos.png",
    # poses de cuerpo entero con el logo real (18/12/2026): Carpi presenta la tienda y señala los productos
    "presenta": "assets/mascota/poses/carpi-presenta.png", "senala": "assets/mascota/poses/carpi-senala.png",
    "contento": "assets/mascota/recortes/carpi-contento.png", "pulgar": "assets/mascota/recortes/carpi-pulgar.png",
    "sorprendido": "assets/mascota/recortes/carpi-sorprendido.png", "tranquilo": "assets/mascota/recortes/carpi-tranquilo.png",
}


def extras(salida):
    """Carpi, temporada, promo grande y reseñas para la plantilla."""
    from . import temporada
    from .promos import cargar as promos_activas
    for nombre, ruta in CARPI.items():
        if (RAIZ / ruta).exists():
            im = Image.open(RAIZ / ruta)
            im.thumbnail((640, 640), Image.LANCZOS)
            (salida / "img" / "carpi").mkdir(parents=True, exist_ok=True)
            im.save(salida / "img" / "carpi" / f"{nombre}.webp", "WEBP", quality=84, method=5)
    clave, t = temporada.actual()
    if clave == "navidad" and (12, 24) < time.gmtime(time.time() - 3 * 3600)[1:3]:   # pasada la Navidad: fin de año y Reyes
        t = {**t, "etiqueta": "Fin de año y Reyes · impreso en 3D",
             "cinta": ["Fin de año y Reyes" if x == "Regalos de Navidad" else x for x in t["cinta"]]}
    elif clave == "navidad" and time.gmtime(time.time() - 3 * 3600)[1] == 1:
        t = {**t, "etiqueta": "Regalos de Reyes · impresos en 3D",
             "cinta": ["Regalos de Reyes" if x == "Regalos de Navidad" else x for x in t["cinta"]]}
    grande = next((p for p in promos_activas().get("activas", []) if p.get("tamanio") == "grande"), None)
    promo = None
    if grande:
        promo = {"nombre": grande["nombre"], "frase": grande.get("frase", ""),
                 "hasta": time.strftime("%d/%m", time.strptime(grande["hasta"], "%Y-%m-%d")), "vence": grande["hasta"],
                 "combo": [s for s in grande.get("combo", []) if s]}
    resenas = []
    archivo = RAIZ / "contenido" / "resenas.json"  # [{"texto", "producto", "estrellas"}], sin nombres de compradores
    if archivo.exists():
        resenas = json.loads(archivo.read_text(encoding="utf-8"))[:6]
    whatsapp = str(CONFIG["marca"].get("whatsapp") or "").lstrip("+")  # con código de país, sin +
    saludo = quote("¡Hola! Vi la web de GolfCraft3D y quiero consultar 🙂")
    ml = CONFIG.get("mercadolibre", {})
    return {"temporada": {"clave": clave, **t}, "promo": promo, "resenas": resenas, "whatsapp": whatsapp,
            "fondos": [{"fondo": f, "sombra": mezclar(f, "#000000", .28), "tinte": mezclar(f, "#ffffff", .86)}
                       for f in fondos_temporada()],
            "mayorista": {str(k): v for k, v in (ml.get("descuento_mayorista") or {}).items()},
            "precio_minimo": CONFIG["produccion"].get("precio_minimo", 5000),
            "lema": CONFIG["marca"].get("mascota", {}).get("lema", ""),
            "contacto": f"https://wa.me/{whatsapp}?text={saludo}" if whatsapp else DM,
            "contacto_tipo": "WhatsApp" if whatsapp else "Instagram"}


def regalo_web(datos):
    """El llavero de Carpi de regalo (config.yaml > regalo_web): None si venció o el llavero no está en la web."""
    r = CONFIG.get("regalo_web") or {}
    por_slug = {p["slug"]: p for p in datos}
    hoy = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 3 * 3600))
    if r.get("producto") not in por_slug or str(r.get("vence") or "") < hoy:
        return None
    # un producto dado de baja no deja un combo roto; el precio lo suma la página
    combos = [c for c in r.get("combos") or [] if all(s in por_slug for s in c["productos"])]
    vence = str(r["vence"])
    return {"slug": r["producto"], "suelto": int(r["suelto"]), "vence": vence,
            "hasta": time.strftime("%d/%m", time.strptime(vence, "%Y-%m-%d")),
            "niveles": sorted([int(a), int(b)] for a, b in r["niveles"]), "combos": combos,
            "sugeridos": {k: [s for s in v if s in por_slug] for k, v in (r.get("sugeridos") or {}).items()}}


def precios_publicos(datos):
    """precios.json: el precio de hoy de cada producto, el mismo que muestra la web. Lo lee la app del Club cada
    algunas horas (24/12/2026), así nunca muestra un precio distinto. Solo precios que ya son públicos."""
    from .promos import activa_para
    r = {}
    for p in datos:
        base = int(p.get("precio_web") or 0)
        if base <= 0:
            continue
        desc = (p.get("promo") or {}).get("descuento")
        final = precio_unidad(base, desc) if desc else base
        r[p["slug"]] = {"precio": final}
        if p.get("incluye"):   # pack de la web: quien muestre este precio tiene que decir por cuántos es
            r[p["slug"]].update(nombre=p["nombre"], incluye=p["incluye"], piezas=p["piezas"])
        if final < base:
            r[p["slug"]].update(antes=base, hasta=activa_para(p["slug"])["hasta"])
    return {"version": 1, "actualizado": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "precios": r}


def datos_tienda(extra):
    """JSON-LD de la tienda (sin dirección: no hay local ni retiro en persona)."""
    d = {"@context": "https://schema.org", "@type": "OnlineStore", "name": "GolfCraft3D", "url": f"{paginas.URL}/",
         "logo": f"{paginas.URL}/img/icon-512.png", "image": f"{paginas.URL}/img/og.jpg",
         "description": "Accesorios y ayudas de entrenamiento de golf impresos en 3D en Argentina.", "areaServed": "AR",
         "sameAs": [f"https://instagram.com/{USUARIO_IG}"], "currenciesAccepted": "ARS",
         "hasMerchantReturnPolicy": {"@type": "MerchantReturnPolicy", "applicableCountry": "AR", "merchantReturnDays": 10,
                                     "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow"}}
    if extra.get("whatsapp"):
        d["contactPoint"] = {"@type": "ContactPoint", "contactType": "customer service", "availableLanguage": "es",
                             "telephone": f"+{extra['whatsapp']}", "url": f"https://wa.me/{extra['whatsapp']}"}
    return d


def preguntas(plantilla):
    """JSON-LD FAQPage con las preguntas de "Cómo comprar", leídas de la plantilla para que nunca se desincronicen."""
    def limpio(t):
        return " ".join(unescape(re.sub(r"<[^>]+>", "", t)).split())
    pares = re.findall(r"<details>\s*<summary>(.*?)</summary>\s*<p>(.*?)</p>\s*</details>", plantilla, re.S)
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": limpio(q), "acceptedAnswer": {"@type": "Answer", "text": limpio(r)}}
        for q, r in pares]}


def generar(salida, previa=False):
    salida = Path(salida)
    if salida.exists():
        shutil.rmtree(salida)
    (salida / "img").mkdir(parents=True)
    datos = productos(salida, previa)
    shutil.copy(RAIZ / "assets" / "logo.png", salida / "img" / "logo.png")
    for fuente in ("Montserrat", "Oswald", "DMSerifDisplay-Regular"):
        shutil.copy(RAIZ / "assets" / "fonts" / "web" / f"{fuente}.woff2", salida / f"{fuente}.woff2")
    shutil.copytree(RAIZ / "assets" / "vendor", salida / "vendor")
    shutil.copy(RAIZ / "assets" / "logo-blanco.png", salida / "img" / "logo-blanco.png")
    html = PLANTILLA.read_text(encoding="utf-8")
    extra = extras(salida)
    t = extra["temporada"]
    extra["colores_parte"] = {c: CONFIG["colores"][c] for c in COLORES_PARTE}
    extra["heroe"] = heroe(datos, t["clave"])
    extra["regalo"] = regalo_web(datos)
    extra["descanso"] = vacaciones.para_web(CONFIG)
    categorias = paginas.generar(salida, datos, extra)  # una página por producto y por categoría
    pie = " · ".join(f'<a href="c/{c}/">{paginas.CATEGORIAS[c][0]}</a>' for c in categorias)
    franja, fin = paginas.descanso(extra["descanso"])
    html = html.replace("{{CONTAR}}", paginas.CONTAR).replace("{{DESCANSO}}", franja).replace("{{DESCANSO_FIN}}", fin)
    html = (html.replace("{{FAQ}}", paginas.jsonld(preguntas(html))).replace("{{TIENDA_LD}}", paginas.jsonld(datos_tienda(extra)))
                .replace("{{CATEGORIAS}}", pie))
    html = (html.replace("{{PRODUCTOS}}", json.dumps(datos, ensure_ascii=False).replace("</", "<\\/"))
                .replace("{{EXTRA}}", json.dumps(extra, ensure_ascii=False).replace("</", "<\\/"))
                .replace("{{TEMPORADA}}", t["clave"]).replace("{{ACENTO}}", t["acento"]).replace("{{ACENTO2}}", t["acento2"])
                .replace("{{TITULO}}", t["titulo"]).replace("{{ETIQUETA}}", escape(t["etiqueta"]))
                .replace("{{CARPI_FRASE}}", escape(t["carpi"])).replace("{{CONTACTO}}", escape(extra["contacto"]))
                .replace("{{CONTACTO_TEXTO}}", "Escribinos por WhatsApp" if extra.get("whatsapp") else "Escribinos por DM")
                .replace("{{DM}}", escape(DM))
                .replace("{{IG}}", escape(f"https://instagram.com/{USUARIO_IG}"))
                .replace("{{USUARIO}}", escape(CONFIG["marca"]["usuario"]))
                .replace("{{ANIO}}", time.strftime("%Y")))
    (salida / "index.html").write_text(html, encoding="utf-8")
    (salida / "precios.json").write_text(json.dumps(precios_publicos(datos), ensure_ascii=False), encoding="utf-8")
    (salida / ".nojekyll").write_text("")
    from . import web_basicos  # privacidad, términos, arrepentimiento, 404, robots, sitemap, íconos, imagen para compartir
    web_basicos.generar(salida)
    print(f"Tienda: {len(datos)} productos ({sum(1 for d in datos if d['ml'])} en Mercado Libre) -> {salida}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "sitio"))
    ap.add_argument("--en-ig", action="store_true", help="solo imprime los productos que ya salieron en Instagram")
    ap.add_argument("--previa", action="store_true", help="incluye los que todavía no salieron en IG (para revisar)")
    a = ap.parse_args()
    if a.en_ig:
        print(json.dumps(en_instagram()))
    else:
        generar(a.salida, a.previa)


if __name__ == "__main__":
    main()
