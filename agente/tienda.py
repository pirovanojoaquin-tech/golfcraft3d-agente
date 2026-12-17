"""Página de tienda de GolfCraft3D (GitHub Pages): vidriera con todos los productos y botón a Mercado Libre.

Uso (lo corre el workflow tienda.yml cada vez que cambia un producto o una publicación de ML):
    python -m agente.tienda [--salida sitio]

Lee productos/*/info.yaml, los renders sin fondo de fotos/png/ y los links de contenido/mercadolibre.json,
y genera un sitio estático (index.html + imágenes webp) en `sitio/`. El link de esta página va en la bio de Instagram.

Un producto aparece en la web recién cuando sale en un post de Instagram (contenido/calendario.json), igual que
la propuesta de Mercado Libre: así la web, Instagram y ML se estrenan juntos.
    python -m agente.tienda --en-ig    # imprime los productos que ya salieron en Instagram (lo usa publicar.yml)
"""
import argparse
import json
from urllib.parse import quote
import shutil
import time
from html import escape
from pathlib import Path

import yaml
from PIL import Image

from . import calendario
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
    im.save(destino, "WEBP", quality=82, method=6)


def precio(plata):
    return "$" + f"{round(plata):,}".replace(",", ".")


def en_instagram():
    return sorted({i["producto"] for i in calendario.cargar()
                   if i["estado"] == "publicado" and i["tipo"] != "STORY" and i.get("producto")})


def productos(salida):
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
        if slug not in ya_salieron and p.get("estado") != "publicado":
            continue  # todavía no se estrenó en Instagram
        info = yaml.safe_load(info_yaml.read_text(encoding="utf-8"))
        colores = [c for c in (info.get("colores_png") or []) if (png / f"{c}.png").exists()]
        for c in colores:
            webp(png / f"{c}.png", salida / "img" / slug / f"{c}.webp", 720)
        # regla de oro (17/12/2026): la tarjeta abre con el producto en uso; los colores cambian al render
        en_uso = info_yaml.parent / "fotos" / "en-uso.jpg"
        if en_uso.exists():
            foto = Image.open(en_uso).convert("RGB")
            lado = min(foto.size)
            foto = foto.crop(((foto.width - lado) // 2, (foto.height - lado) // 2,
                              (foto.width + lado) // 2, (foto.height + lado) // 2))
            foto.thumbnail((720, 720), Image.LANCZOS)
            (salida / "img" / slug).mkdir(parents=True, exist_ok=True)
            foto.save(salida / "img" / slug / "en-uso.webp", "WEBP", quality=80, method=6)
        en_ml = p.get("estado") == "publicado" and p.get("link")
        fila = next((x for x in p.get("calculo", []) if x["pack"] == p.get("pack")), None)
        nuevo = ultimo is not None and aprobados.get(slug) == ultimo
        lista.append({
            "slug": slug, "nombre": info["nombre"], "descripcion": (info.get("descripcion") or "").strip(),
            "categoria": categoria(slug, info),
            "colores": [{"nombre": c, "hex": CONFIG["colores"][c]} for c in colores],
            "propio": info.get("origen") == "propio", "nuevo": nuevo, "en_uso": en_uso.exists(),
            "ml": p.get("link") if en_ml else None,
            "pack": p.get("pack") if en_ml else None,
            "precio": precio(fila["precio"]) if en_ml and fila else None,
            "destacado": bool(info.get("destacado")),
        })
        con_promo(lista[-1], p if en_ml else {}, fila)
    # primero lo que se puede comprar en Mercado Libre, después lo nuevo
    # (y las que están en promo o destacadas, arriba de todo)
    lista.sort(key=lambda x: (x["ml"] is None, not x.get("promo"), not x["destacado"], not x["nuevo"], x["nombre"]))
    return lista


def con_promo(producto, p, fila):
    """Precio tachado y cinta "promo" si el producto está en una promo activa (agente/promos.py)."""
    from .promos import activa_para
    pr = activa_para(producto["slug"])
    if not pr:
        return
    producto["promo"] = {"nombre": pr["nombre"], "frase": pr.get("frase", ""), "tipo": pr["tipo"],
                         "hasta": time.strftime("%d/%m", time.strptime(pr["hasta"], "%Y-%m-%d"))}
    aviso = next((a for a in pr.get("avisos", []) if a["slug"] == producto["slug"] and a.get("precio_promo")
                  and p.get("pack") == a["pack"] and a.get("modo") != "error"), None)
    if aviso and fila:
        producto["precio_antes"] = precio(aviso["precio_base"])
        producto["precio"] = precio(aviso["precio_promo"])
        producto["promo"]["etiqueta"] = f"-{round((1 - aviso['precio_promo'] / aviso['precio_base']) * 100)}%"
    elif pr["tipo"] == "mayorista":
        producto["promo"]["etiqueta"] = "2+ con descuento"


CARPI = {  # imagen de Carpi en la web -> archivo (las que tienen el logo de la marca)
    "cuerpo": "assets/mascota/web/carpi-cuerpo.png", "tres-cuartos": "assets/mascota/web/carpi-tres-cuartos.png",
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
            im.save(salida / "img" / "carpi" / f"{nombre}.webp", "WEBP", quality=84, method=6)
    clave, t = temporada.actual()
    grande = next((p for p in promos_activas().get("activas", []) if p.get("tamanio") == "grande"), None)
    promo = None
    if grande:
        promo = {"nombre": grande["nombre"], "frase": grande.get("frase", ""),
                 "hasta": time.strftime("%d/%m", time.strptime(grande["hasta"], "%Y-%m-%d")),
                 "combo": [s for s in grande.get("combo", []) if s]}
    resenas = []
    archivo = RAIZ / "contenido" / "resenas.json"  # [{"texto", "producto", "estrellas"}], sin nombres de compradores
    if archivo.exists():
        resenas = json.loads(archivo.read_text(encoding="utf-8"))[:6]
    whatsapp = str(CONFIG["marca"].get("whatsapp") or "").lstrip("+")  # con código de país, sin +
    saludo = quote("¡Hola! Vi la web de GolfCraft3D y quiero consultar 🙂")
    return {"temporada": {"clave": clave, **t}, "promo": promo, "resenas": resenas, "whatsapp": whatsapp,
            "contacto": f"https://wa.me/{whatsapp}?text={saludo}" if whatsapp else DM,
            "contacto_tipo": "WhatsApp" if whatsapp else "Instagram"}


def generar(salida):
    salida = Path(salida)
    if salida.exists():
        shutil.rmtree(salida)
    (salida / "img").mkdir(parents=True)
    datos = productos(salida)
    shutil.copy(RAIZ / "assets" / "logo.png", salida / "img" / "logo.png")
    shutil.copy(RAIZ / "assets" / "logo-blanco.png", salida / "img" / "logo-blanco.png")
    shutil.copy(RAIZ / "assets" / "fonts" / "Montserrat.ttf", salida / "Montserrat.ttf")
    html = PLANTILLA.read_text(encoding="utf-8")
    extra = extras(salida)
    t = extra["temporada"]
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
    (salida / ".nojekyll").write_text("")
    print(f"Tienda: {len(datos)} productos ({sum(1 for d in datos if d['ml'])} en Mercado Libre) -> {salida}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "sitio"))
    ap.add_argument("--en-ig", action="store_true", help="solo imprime los productos que ya salieron en Instagram")
    a = ap.parse_args()
    if a.en_ig:
        print(json.dumps(en_instagram()))
    else:
        generar(a.salida)


if __name__ == "__main__":
    main()
