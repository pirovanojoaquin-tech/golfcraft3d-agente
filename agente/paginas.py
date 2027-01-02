"""Páginas propias de la tienda (25/12/2026): una por producto (`p/<slug>/`), una por categoría (`c/<categoria>/`),
la imagen para compartir de cada producto (`img/og/<slug>.jpg`) y `gracias.html` (después de pedir).

Lo llama agente/tienda.py con los datos ya armados, antes de web_basicos (que arma el sitemap con lo que hay).
Reseñas, casos reales y foto del taller solo salen cuando haya material real: acá no se inventa nada.
"""
import json
import re
import time
from html import escape
from urllib.parse import quote, urlparse

import yaml
from PIL import Image, ImageChops, ImageDraw, ImageStat

from . import disenio as D
from .calendario import RAIZ

URL = "https://golfcraft3d.com"
# contador público y anónimo: un número por clave, sin cookies ni datos de la persona (lo lee agente/metricas.py)
CONTAR = """function contar(clave) {
  try { fetch("https://abacus.jasoncameron.dev/hit/golfcraft3d-web/" + clave.slice(0, 64), { mode: "no-cors", keepalive: true }).catch(() => {}); } catch (e) {}
}
try {  // una visita por pestaña; aparte, las que llegan desde Instagram
  if (!sessionStorage.getItem("gc3d-visita")) {
    sessionStorage.setItem("gc3d-visita", "1"); contar("visita");
    if (/Instagram/.test(navigator.userAgent) || /instagram\\.com/.test(document.referrer)) contar("visita-ig");
    setTimeout(() => { if (!document.hidden) contar("quedo"); }, 20000);   // sigue mirando a los 20 segundos
    const cat = document.querySelector("#catalogo");                        // llegó hasta la lista de productos
    if (cat && window.IntersectionObserver) new IntersectionObserver((es, o) => {
      if (es.some(e => e.isIntersecting)) { o.disconnect(); contar("catalogo"); }
    }).observe(cat);
  }
} catch (e) {}"""
PLANTILLA = RAIZ / "agente" / "plantillas" / "producto.html"


def descanso(d, con_franja=True):
    """El descanso del dueño (agente/vacaciones.py > para_web): (franja de arriba, script del final). La página es estática y se
    prende y apaga sola por la fecha argentina. La franja va con su script pegado, así aparece antes de pintar y nada se corre.
    Al final: `data-sale` suma desde cuándo salen los pedidos (durante el aviso) y `data-descanso` cambia el texto (en el descanso)."""
    if not d:
        return "", ""
    datos = json.dumps(d, ensure_ascii=False).replace("</", "<\\/")
    div = f'<div class="descanso" id="descanso" role="note" hidden>{escape(d["texto"])}</div>\n' if con_franja else ""
    franja = f"""{div}<script>
(() => {{
  const d = {datos}, hoy = new Date().toLocaleDateString("en-CA", {{ timeZone: "America/Argentina/Buenos_Aires" }});
  const aviso = hoy >= d.avisar_desde && hoy <= d.hasta;
  window.DESCANSO = {{ aviso, durante: aviso && hoy >= d.desde, vuelve: d.vuelve, salen: "Por el descanso, sale desde el " + d.vuelve + "." }};
  const franja = document.getElementById("descanso");
  if (franja) franja.hidden = !aviso;
}})();
</script>"""
    fin = """<script>
if (window.DESCANSO && DESCANSO.aviso) {
  document.querySelectorAll("[data-sale]").forEach(el => el.append(" " + DESCANSO.salen));
  if (DESCANSO.durante) document.querySelectorAll("[data-descanso]").forEach(el => el.textContent = el.dataset.descanso.replace("{vuelve}", DESCANSO.vuelve));
}
</script>"""
    return franja, fin

# categoría -> (nombre lindo, frase de la página, descripción para buscadores)
CATEGORIAS = {
    "entrenamiento": ("Entrenamiento", "Ayudas para practicar putt y swing en casa o antes de salir a la cancha.",
                      "Ayudas de entrenamiento de golf impresas en 3D para practicar putt y swing en casa. "
                      "Mirá precios y pedilas a tu color."),
    "accesorio": ("Accesorios", "Cosas chicas que ordenan la bolsa y te ahorran problemas en la cancha.",
                  "Accesorios de golf impresos en 3D: para la bolsa, el green y los palos. "
                  "Mirá precios y pedilos en el color que quieras."),
    "regalo": ("Regalos", "Para el golfista que ya tiene de todo.",
               "Regalos de golf impresos en 3D para sorprender a quien juega. "
               "Mirá precios, elegí el color y pedilos a GolfCraft3D."),
    "decoracion": ("Decoración", "El golf también en la casa, el escritorio y el jardín.",
                   "Decoración de golf impresa en 3D para la casa, el escritorio o el jardín. "
                   "Mirá precios y elegí el color de cada pieza."),
}


def clave_categoria(texto):
    t = str(texto or "").strip().lower().replace("ó", "o")
    return {"accesorios": "accesorio", "regalos": "regalo"}.get(t, t if t in CATEGORIAS else "accesorio")


def e(texto):
    return escape(str(texto), quote=True)


def jsonld(dato):
    return ('<script type="application/ld+json">' + json.dumps(dato, ensure_ascii=False).replace("</", "<\\/")
            + "</script>")


def plata(n):
    return "$" + f"{round(n):,}".replace(",", ".")


def cortar(texto, maximo):
    """Corta en palabra entera y agrega … (el total no pasa de `maximo`)."""
    texto = " ".join(str(texto).split())
    if len(texto) <= maximo:
        return texto
    return texto[:maximo - 1].rsplit(" ", 1)[0].rstrip(" ,.;:(") + "…"


def url_ml(link):
    """Solo publicaciones de mercadolibre.com.ar, y siempre por https."""
    u = urlparse(str(link or ""))
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not (host == "mercadolibre.com.ar" or host.endswith(".mercadolibre.com.ar")):
        return None
    return u._replace(scheme="https").geturl()


def precio_hoy(p):
    """(precio de hoy, precio base, vencimiento de la promo o None)."""
    from .tienda import precio_unidad
    base = int(p["precio_web"])
    promo = p.get("promo") or {}
    final = precio_unidad(base, promo["descuento"]) if promo.get("descuento") else base
    return (final, base, promo["vence"]) if final < base else (base, base, None)


def precio_html(p):
    final, base, vence = precio_hoy(p)
    if vence:
        return f'<span class="precio" data-vence="{e(vence)}" data-base="{base}"><s>{plata(base)}</s><b>{plata(final)}</b></span>'
    return f'<span class="precio"><b>{plata(final)}</b></span>'


class Sitio:
    def __init__(self, salida, datos, extra):
        self.salida, self.extra = salida, extra
        self.por_slug = {p["slug"]: p for p in datos}
        self.visibles = [p for p in datos if not p.get("oculto")]
        for p in self.visibles:
            p["_cat"] = clave_categoria(p["categoria"])
        self.categorias = [c for c in CATEGORIAS if any(p["_cat"] == c for p in self.visibles)]
        self.plantilla = PLANTILLA.read_text(encoding="utf-8")

    # ---------- piezas comunes ----------
    def fotos(self, slug):
        """Fotos en uso que están en la salida, sin repetir la misma imagen (en-uso suele ser igual a uso-1)."""
        fotos, vistas = [], []
        for nombre in ("en-uso", "uso-1", "uso-2", "uso-3"):
            ruta = self.salida / "img" / slug / f"{nombre}.webp"
            if not ruta.exists():
                continue
            mini = Image.open(ruta).convert("RGB").resize((32, 32), Image.BILINEAR)
            if any(max(ImageStat.Stat(ImageChops.difference(mini, v)).mean) < 3 for v in vistas):
                continue
            vistas.append(mini)
            fotos.append(f"/img/{slug}/{nombre}.webp")
        return fotos

    def portada(self, p):
        """(imagen principal, es render sin fondo)."""
        fotos = self.fotos(p["slug"])
        if fotos:
            return fotos[0], False
        return (f"/img/{p['slug']}/{p['colores'][0]['nombre']}.webp" if p["colores"] else "/img/og.jpg"), True

    def tarjetas(self, productos, titulo="h3", clase=""):
        items = []
        for p in productos:
            foto, render = self.portada(p)
            if p.get("variantes"):
                menor = min((self.por_slug.get(v["slug"], p) for v in p["variantes"]), key=lambda x: precio_hoy(x)[0])
                valor = f"<small>Desde</small>{precio_html(menor)}"
            else:
                valor = precio_html(p)
            items.append(
                f'<li><a href="/p/{e(p["slug"])}/"><div class="foto"><img{" class=" + chr(34) + "render" + chr(34) if render else ""} '
                f'src="{e(foto)}" alt="{e(p["nombre"])}{"" if render else " en uso"}" width="720" height="720" loading="lazy"></div>'
                f'<{titulo}>{e(p["nombre"])}</{titulo}><div class="valor">{valor}</div></a></li>')
        return f'<ul class="grilla{clase}">{"".join(items)}</ul>'

    def migas(self, pasos):
        """pasos: [(nombre, ruta)]; el último es la página actual."""
        items = "".join(f'<li><a href="{e(r)}">{e(n)}</a></li>' for n, r in pasos[:-1])
        items += f'<li aria-current="page">{e(pasos[-1][0])}</li>'
        ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": URL + r} for i, (n, r) in enumerate(pasos, 1)]}
        return f'<nav class="migas" aria-label="Estás en"><ol>{items}</ol></nav>', jsonld(ld)

    def cabeza(self, titulo, descripcion, ruta, imagen, alt, tipo="website"):
        img = URL + imagen
        return "\n".join([
            f"<title>{e(titulo)}</title>",
            f'<meta name="description" content="{e(descripcion)}">',
            f'<link rel="canonical" href="{e(URL + ruta)}">',
            '<meta name="robots" content="index, follow, max-image-preview:large">',
            f'<meta property="og:title" content="{e(titulo)}">',
            f'<meta property="og:description" content="{e(descripcion)}">',
            f'<meta property="og:type" content="{tipo}">',
            '<meta property="og:locale" content="es_AR">',
            '<meta property="og:site_name" content="GolfCraft3D">',
            f'<meta property="og:url" content="{e(URL + ruta)}">',
            f'<meta property="og:image" content="{e(img)}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            f'<meta property="og:image:alt" content="{e(alt)}">',
            '<meta name="twitter:card" content="summary_large_image">',
            f'<meta name="twitter:title" content="{e(titulo)}">',
            f'<meta name="twitter:description" content="{e(descripcion)}">',
            f'<meta name="twitter:image" content="{e(img)}">',
        ])

    def escribir(self, ruta, cabeza, cuerpo, pie="", clase=""):
        franja, fin = descanso(self.extra.get("descanso"))
        valores = {
            "DESCANSO": franja, "DESCANSO_FIN": fin,
            "CABEZA": cabeza, "CUERPO": cuerpo, "PIE": pie, "CLASE": clase, "CONTAR": CONTAR, "ANIO": time.strftime("%Y"),
            "PIE_CATEGORIAS": " · ".join(f'<a href="/c/{c}/">{CATEGORIAS[c][0]}</a>' for c in self.categorias),
        }
        html = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: valores[m.group(1)], self.plantilla)
        destino = self.salida / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(html, encoding="utf-8")

    def contacto(self, texto):
        wa = self.extra.get("whatsapp")
        return f"https://wa.me/{wa}?text={quote(texto)}" if wa else self.extra["contacto"]

    # ---------- producto ----------
    def producto(self, p):
        slug, nombre, cat = p["slug"], p["nombre"], p["_cat"]
        linda = CATEGORIAS[cat][0]
        ruta = f"/p/{slug}/"
        info = yaml.safe_load((RAIZ / "productos" / slug / "info.yaml").read_text(encoding="utf-8")) or {}
        ficha = info.get("ficha") if isinstance(info.get("ficha"), dict) else {}
        colores = [c["nombre"] for c in p["colores"]]
        from .tienda import precio_unidad
        final, base, vence = precio_hoy(p)
        pedir = f"/?p={slug}"
        ml = url_ml(p.get("ml"))

        titulo = f"{nombre} · {linda} de golf | GolfCraft3D"
        if len(titulo) > 65:
            titulo = f"{nombre} | GolfCraft3D"
        texto = p["descripcion"] or p["problema"] or str(ficha.get("que_es") or "")
        descripcion = f"{nombre}: {texto}".rstrip()
        if len(descripcion) < 70:
            descripcion = descripcion.rstrip(".") + ". Impreso en 3D a pedido por GolfCraft3D, con envío por correo."
        descripcion = cortar(descripcion, 158)

        # galería: fotos en uso; sin ninguna, el render del primer color
        en_uso = self.fotos(slug)
        fotos, render = en_uso or [self.portada(p)[0]], not en_uso
        figuras = []
        for i, f in enumerate(fotos):
            alt = (f"{nombre} en color {colores[0]}" if render and colores else
                   f"{nombre}: todo lo que viene" if not i and p.get("piezas") else
                   f"{nombre} en uso" if not i else f"{nombre}: otra toma en uso ({i + 1} de {len(fotos)})")
            carga = 'fetchpriority="high"' if not i else 'loading="lazy"'
            figuras.append(f'<figure><img{" class=" + chr(34) + "render" + chr(34) if render else ""} src="{e(f)}" '
                           f'alt="{e(alt)}" width="720" height="720" {carga}></figure>')
        galeria = (f'<div class="galeria"><div class="pista{" varias" if len(fotos) > 1 else ""}" style="--mini:{max(2, len(fotos) - 1)}"'
                   f'{" tabindex=" + chr(34) + "0" + chr(34) + " role=" + chr(34) + "group" + chr(34) + " aria-label=" + chr(34) + "Fotos del producto" + chr(34) if len(fotos) > 1 else ""}>'
                   f'{"".join(figuras)}</div>'
                   + (f'<p class="deslizá">Deslizá para ver las {len(fotos)} fotos</p>' if len(fotos) > 1 else "") + "</div>")

        # precio, botones y tamaños
        nota = ""
        if vence:
            promo = p["promo"]
            nota = (f'<small data-vence="{e(vence)}">{e(promo["nombre"])}: -{round(promo["descuento"] * 100)}% '
                    f'hasta el {e(promo["hasta"])}</small>')
        if p.get("piezas"):
            nota += f'<small>Vienen {p["piezas"]}: {plata(final / p["piezas"])} cada uno.</small>'
        mayor = sorted((int(k), v) for k, v in (self.extra.get("mayorista") or {}).items())
        if p.get("packs"):   # precio propio por cantidad (llavero de Carpi)
            nota += "<small>" + " · ".join(f"{c} por {plata(t)}" for c, t in p["packs"]) + "</small>"
        elif mayor and precio_unidad(final, mayor[-1][1]) < final:   # los de precio mínimo no bajan: no prometerlo
            nota += f"<small>Desde {mayor[0][0]} unidades pagás menos cada una.</small>"
        tamanos = ""
        if p.get("variantes"):
            chips = "".join(
                f'<li><a href="/?p={e(v["slug"])}"{" aria-current=" + chr(34) + "true" + chr(34) if v["slug"] == slug else ""}>'
                f'{e(v["nombre"])}{precio_html(self.por_slug.get(v["slug"], p))}</a></li>' for v in p["variantes"])
            tamanos = f'<div class="tamanos"><h2>Tamaños</h2><ul>{chips}</ul></div>'
        elegir = "Elegir color y pedir" if len(colores) > 1 else "Elegir cantidad y pedir"
        consulta = self.contacto(f"¡Hola! Vi en la web el {nombre} y quiero consultar 🙂")
        por = "WhatsApp" if self.extra.get("whatsapp") else "Instagram"
        botones = (f'<a class="boton principal" id="pedir" href="{e(pedir)}">{elegir}</a>'
                   f'<a class="boton segundo" href="{e(consulta)}" data-cuenta="wa-{e(slug)}" target="_blank" rel="noopener">Preguntar por {por}</a>')
        if ml:
            botones += f'<a class="boton ml" href="{e(ml)}" data-cuenta="ml" target="_blank" rel="noopener">Comprar en Mercado Libre</a>'
        muestra = ""
        if p.get("muestra"):
            cual = "Los palos son de muestra: no vienen incluidos" if "palos" in slug else \
                "Las pelotas son de muestra: no vienen incluidas"
            muestra = f'<p class="aviso">{cual}.</p>'
        regalo, aviso_regalo = self.extra.get("regalo"), ""
        if regalo and slug != regalo["slug"]:
            desde, cuantos = next(((d, n) for d, n in reversed(regalo["niveles"]) if final >= d), (0, 0))
            primero = regalo["niveles"][0][0]
            titulo_r = (f"Viene con {'un llavero' if cuantos == 1 else f'{cuantos} llaveros'} de Carpi de regalo" if cuantos
                        else "Sumá otro producto y llevate un llavero de Carpi de regalo")
            texto_r = (f"En pedidos por la web, hasta el {regalo['hasta']}." if cuantos else
                       f"Va sin cargo desde {plata(primero)}: te faltan {plata(primero - final)}. Hasta el {regalo['hasta']}.")
            aviso_regalo = (f'<a class="regalo" href="{e(pedir)}" data-vence="{e(regalo["vence"])}"><img src="/img/{e(regalo["slug"])}/en-uso.webp" '
                            f'alt="Llavero de Carpi" width="64" height="64" loading="lazy"><span><b>{titulo_r}</b>{texto_r}</span></a>')
        elif regalo:
            aviso_regalo = (f'<p class="aviso" data-vence="{e(regalo["vence"])}">¿Lo querés gratis? Va uno de regalo en los pedidos de otros '
                            f'productos desde {plata(regalo["niveles"][0][0])}, hasta el {regalo["hasta"]}.</p>')
        informacion = f"""<div class="info">
<p class="linea">{e(linda)} · Impreso en 3D</p>
<h1>{e(nombre)}</h1>
<div class="hoy">{precio_html(p)}{nota}</div>
<div class="botones">{botones}</div>
{aviso_regalo}
{muestra}{tamanos}
<p class="entradilla">{e(p["descripcion"])}</p>
<div class="envio"><h2 class="rotulo">Pago, envío y plazos</h2><ul>
<li data-descanso="Estamos de descanso: te respondemos desde el {{vuelve}}.">Te respondemos en menos de una hora durante el día.</li>
<li>Pagás por transferencia a Mercado Pago, con el total ya confirmado.</li>
<li data-sale>Se imprime a pedido: normalmente entre 1 y 5 días hábiles.</li>
<li>Envío por correo a tu cargo, según código postal. Tenés 10 días para cambios.</li>
</ul><a href="/#comprar">Cómo comprar →</a></div>
{f'<p class="autor">{e(p["autor"])}.</p>' if p.get("autor") and p["autor"] not in p["descripcion"] else ""}
</div>"""

        vistas = ""
        if len(colores) > 1:
            items = "".join(
                f'<li><div><img src="/img/{e(slug)}/{e(c)}.webp" alt="{e(nombre)} visto en {e(c)}" width="720" height="720" '
                f'loading="lazy"></div>{e(c)}</li>' for c in colores)
            vistas = f'<div class="colores"><h2 class="rotulo">En {len(colores)} colores</h2><ul tabindex="0">{items}</ul></div>'

        bloques = []
        if p.get("problema"):
            bloques.append(("El problema", f'<p>{e(p["problema"])}</p>'))
        if ficha.get("que_es"):
            bloques.append(("Qué es", f'<p>{e(ficha["que_es"])}</p>'))
        if p.get("incluye"):
            bloques.append(("Qué incluye", f'<p>{e(p["incluye"])}</p>'))
        pasos = ficha.get("como_se_usa")
        if isinstance(pasos, list) and pasos:
            bloques.append(("Cómo se usa", "<ol>" + "".join(f"<li>{e(x)}</li>" for x in pasos) + "</ol>"))
        datos = []
        if p.get("medidas"):
            datos.append(("Medidas", " × ".join(map(str, p["medidas"])) + " mm"))
        datos.append(("Material", "PLA (plástico rígido). No lo dejes al sol dentro del auto."))
        if colores:
            datos.append(("Colores", ", ".join(colores).capitalize()))
        bloques.append(("Medidas y material", "<dl>" + "".join(f"<dt>{t}</dt><dd>{e(v)}</dd>" for t, v in datos) + "</dl>"))
        cuerpo_bloques = "".join(f'<div class="bloque"><h2>{t}</h2>{c}</div>' for t, c in bloques)

        otros = [x for x in self.visibles if x is not p and x["_cat"] == cat]
        otros += [x for x in self.visibles if x is not p and x["_cat"] != cat]
        relacionados = (f'<section class="lista"><h2 class="titulo">También te puede servir</h2>'
                        f'{self.tarjetas(otros[:4], clase=" cuatro")}</section>') if otros else ""

        migas, migas_ld = self.migas([("Inicio", "/"), (linda, f"/c/{cat}/"), (nombre, ruta)])
        oferta = {"@type": "Offer", "price": final, "priceCurrency": "ARS", "url": URL + ruta,
                  "availability": "https://schema.org/MadeToOrder", "itemCondition": "https://schema.org/NewCondition"}
        if vence:
            oferta["priceValidUntil"] = vence
        imagenes = [URL + f for f in fotos] + [f"{URL}/img/{slug}/{c}.webp" for c in colores[:1] if not render]
        ld = {"@context": "https://schema.org", "@type": "Product", "name": nombre,
              "description": p["descripcion"] or descripcion, "image": imagenes,
              "brand": {"@type": "Brand", "name": "GolfCraft3D"}, "sku": slug, "category": linda,
              "material": "PLA", "offers": oferta}

        self.imagen_og(p)
        cabeza = self.cabeza(titulo, descripcion, ruta, f"/img/og/{slug}.jpg", f"{nombre}, de GolfCraft3D", "product")
        pie = (f'<div class="barra-fija">{precio_html(p)}'
               f'<a class="boton principal" href="{e(pedir)}">{elegir}</a></div>')
        self.escribir(f"p/{slug}/index.html", cabeza + "\n" + jsonld(ld) + "\n" + migas_ld,
                      f'{migas}<div class="ficha"><div class="izquierda">{galeria}{vistas}</div>'
                      f'<div class="derecha">{informacion}<div class="bloques">{cuerpo_bloques}</div></div></div>'
                      f"{relacionados}", pie, "con-barra")

    # ---------- categoría ----------
    def categoria(self, cat):
        linda, frase, descripcion = CATEGORIAS[cat]
        ruta = f"/c/{cat}/"
        lista = [p for p in self.visibles if p["_cat"] == cat]
        migas, migas_ld = self.migas([("Inicio", "/"), (linda, ruta)])
        ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{linda} de golf", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": p["nombre"], "url": f"{URL}/p/{p['slug']}/"}
            for i, p in enumerate(lista, 1)]}
        otras = "".join(f'<a href="/c/{c}/">{CATEGORIAS[c][0]}</a>' for c in self.categorias if c != cat)
        cuerpo = (f'{migas}<div class="cabecera-cat"><h1>{linda} de golf</h1><p>{e(frase)}</p></div>'
                  f'{self.tarjetas(lista, "h2")}'
                  f'<nav class="otras" aria-label="Otras categorías"><span class="rotulo">Mirá también</span>{otras}'
                  f'<a href="/#catalogo">Todo el catálogo</a></nav>')
        cabeza = self.cabeza(f"{linda} de golf impresos en 3D | GolfCraft3D" if cat in ("accesorio", "regalo")
                             else f"{linda} de golf impresa en 3D | GolfCraft3D" if cat == "decoracion"
                             else f"{linda} de golf en casa | GolfCraft3D",
                             descripcion, ruta, "/img/og.jpg", "Accesorios de golf impresos en 3D de GolfCraft3D")
        self.escribir(f"c/{cat}/index.html", cabeza + "\n" + jsonld(ld) + "\n" + migas_ld, cuerpo)

    # ---------- gracias ----------
    def gracias(self):
        general = self.extra["contacto"]
        cabeza = ('<title>Gracias por tu pedido | GolfCraft3D</title>\n'
                  '<meta name="description" content="Tu pedido de GolfCraft3D se abrió en WhatsApp. Te contamos qué sigue: '
                  'confirmación, pago, impresión y envío.">\n<meta name="robots" content="noindex, follow">')
        por = "WhatsApp" if self.extra.get("whatsapp") else "Instagram"
        cuerpo = f"""<div class="gracias">
<img src="/img/carpi/contento.webp" alt="Carpi, el carpincho golfista, contento" width="150" height="150">
<h1>¡Gracias! Tu pedido se abrió en {por}</h1>
<p class="chico">¿No se abrió? Tocá acá para volver a abrirlo.</p>
<div class="botones"><a class="boton principal" id="reabrir" href="{e(general)}" target="_blank" rel="noopener">Abrir {por}</a></div>
<h2>Qué sigue</h2>
<div class="bloque"><ol>
<li data-descanso="Estamos de descanso: desde el {{vuelve}} te respondemos con el total y el envío incluido.">Te respondemos en menos de una hora durante el día, con el total y el envío incluido.</li>
<li>Pagás por transferencia a Mercado Pago.</li>
<li>Lo imprimimos y lo despachamos por correo.</li>
</ol></div>
<div class="botones"><a class="boton segundo" href="/#catalogo">Seguir mirando</a></div>
</div>"""
        pie = """<script>
(() => {  // el pedido que se abrió desde la tienda (queda solo en esta pestaña)
  try {
    const url = sessionStorage.getItem("gc3d-pedido");
    if (url && url.startsWith("https://wa.me/")) document.getElementById("reabrir").href = url;
  } catch (e) {}
})();
</script>"""
        self.escribir("gracias.html", cabeza, cuerpo, pie)

    # ---------- imagen para compartir de cada producto ----------
    def imagen_og(self, p):
        """1200x630 sin precio (cambia y WhatsApp guarda la imagen): nombre a la izquierda, foto a la derecha."""
        W, H, corte = 1200, 630, 570
        im = Image.new("RGB", (W, H), D.VERDE)
        d = ImageDraw.Draw(im)
        for y in range(H):
            t = y / H
            d.line([(0, y), (W, y)], fill=tuple(int(c * (1 - 0.35 * t)) for c in D.VERDE))
        foto, render = self.portada(p)
        origen = Image.open(self.salida / foto.lstrip("/"))
        if render:
            d.rectangle((corte, 0, W, H), fill=(230, 239, 233))
            origen = origen.convert("RGBA")
            origen.thumbnail((540, 540), Image.LANCZOS)
            im.paste(origen, (corte + (W - corte - origen.width) // 2, (H - origen.height) // 2), origen)
        else:
            lado = W - corte
            im.paste(origen.convert("RGB").resize((lado, lado), Image.LANCZOS), (corte, (H - lado) // 2))
        logo = Image.open(RAIZ / "assets" / "logo-blanco.png").convert("RGBA")
        logo.thumbnail((76, 76), Image.LANCZOS)
        im.paste(logo, (56, 54), logo)
        d.text((148, 72), "GolfCraft3D", font=D.fuente(34, 800), fill=(255, 255, 255))

        ancho, tam = corte - 56 - 40, 76
        while True:  # achica hasta que el nombre entre entero en 3 líneas como máximo
            f = D.fuente(tam, 900)
            lineas = [""]
            for palabra in p["nombre"].split():
                prueba = f"{lineas[-1]} {palabra}".strip()
                if lineas[-1] and d.textlength(prueba, font=f) > ancho:
                    lineas.append(palabra)
                else:
                    lineas[-1] = prueba
            if (len(lineas) <= 3 and all(d.textlength(x, font=f) <= ancho for x in lineas)) or tam <= 24:
                break
            tam -= 2
        alto = int(tam * 1.16)
        y = 340 - alto * len(lineas) // 2
        for linea in lineas:
            d.text((56, y), linea, font=f, fill=(255, 255, 255))
            y += alto
        d.text((56, H - 90), "Golf impreso en 3D, a pedido", font=D.fuente(26, 600), fill=(214, 236, 224))
        destino = self.salida / "img" / "og" / f"{p['slug']}.jpg"
        destino.parent.mkdir(parents=True, exist_ok=True)
        for calidad in (86, 76, 66, 56):
            im.save(destino, quality=calidad, optimize=True, progressive=True)
            if destino.stat().st_size < 250_000:
                break


def generar(salida, datos, extra):
    sitio = Sitio(salida, datos, extra)
    for p in sitio.visibles:
        sitio.producto(p)
    for c in sitio.categorias:
        sitio.categoria(c)
    sitio.gracias()
    for p in datos:
        p.pop("_cat", None)
    return sitio.categorias
