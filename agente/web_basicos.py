"""Lo básico que toda web tiene que tener antes de recibir público (pedido del dueño, 21/12/2026, a partir de una
lista de 19 puntos de un reel): páginas de privacidad, términos y botón de arrepentimiento, 404 propia,
robots.txt, sitemap.xml, favicons, manifest e imagen para compartir (Open Graph 1200x630).

Lo llama agente/tienda.py al armar la web; también se puede correr solo:
    python -m agente.web_basicos --salida sitio
"""
import argparse
import time
from html import escape
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter

from . import disenio as D, vacaciones
from .calendario import RAIZ
from .paginas import CATEGORIAS, descanso

CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))

URL = "https://golfcraft3d.com"
ACTUALIZADO = "27/12/2026"


def _contacto():
    wa = CONFIG["marca"].get("whatsapp")
    ig = CONFIG["marca"].get("usuario", "golfcraft3d").lstrip("@")
    return (f"https://wa.me/{wa}" if wa else None), f"https://instagram.com/{ig}", ig


def _pagina(titulo, cuerpo, descripcion, robots="index, follow"):
    """Página simple con la identidad de la marca (sin recursos de terceros; JS solo para el aviso de descanso)."""
    script = "".join(descanso(vacaciones.para_web(CONFIG), con_franja=False)) if "data-sale" in cuerpo else ""
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(titulo)} · GolfCraft3D</title>
<meta name="description" content="{escape(descripcion)}">
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#016040">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" href="/img/icon-192.png">
<link rel="apple-touch-icon" href="/img/apple-touch-icon.png">
<style>
@font-face {{ font-family: "Montserrat"; src: url("/Montserrat.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }}
:root {{ --verde: #016040; --tinta: #14201a; --suave: #5b6b62; --fondo: #f6f4ee; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px/1.65 Montserrat, system-ui, sans-serif; color: var(--tinta); background: var(--fondo); }}
header {{ background: var(--verde); color: #fff; padding: 18px 16px; }}
header a {{ color: #fff; text-decoration: none; font-weight: 800; display: inline-flex; align-items: center; gap: 10px; }}
header img {{ width: 34px; height: 34px; }}
main {{ max-width: 760px; margin: 0 auto; padding: 28px 16px 60px; }}
h1 {{ font-size: clamp(26px, 5vw, 36px); line-height: 1.15; margin: 8px 0 6px; color: var(--verde); }}
h2 {{ font-size: 19px; margin: 30px 0 6px; }}
p, li {{ color: #26332c; }}
.chico {{ color: var(--suave); font-size: 14px; }}
a {{ color: var(--verde); font-weight: 600; }}
.boton {{ display: inline-block; margin-top: 14px; background: var(--verde); color: #fff; padding: 13px 22px; border-radius: 999px; text-decoration: none; font-weight: 800; }}
footer {{ text-align: center; padding: 24px 16px; color: var(--suave); font-size: 14px; }}
</style>
</head>
<body>
<header><a href="/"><img src="/img/logo-blanco.png" alt="" width="34" height="34">GolfCraft3D</a></header>
<main>
{cuerpo}
</main>
<footer><a href="/">Volver a la tienda</a> · <a href="/privacidad.html">Privacidad</a> · <a href="/terminos.html">Términos</a> · <a href="/arrepentimiento.html">Botón de arrepentimiento</a></footer>
{script}
</body>
</html>
"""


def privacidad():
    wa, ig, usuario = _contacto()
    return _pagina("Política de privacidad", f"""
<h1>Política de privacidad</h1>
<p class="chico">Última actualización: {ACTUALIZADO}</p>
<p>En GolfCraft3D cuidamos tus datos. Esta web es una vidriera: no tiene registro, no te pide datos y
<b>no usa cookies</b>.</p>
<h2>Qué datos tratamos</h2>
<ul>
<li><b>Visitas:</b> contamos de forma anónima cuántas visitas hay, cuántas llegan desde Instagram y cuántas veces se tocan los botones de cada producto, para saber
qué interesa más. No guardamos tu IP, tu nombre ni nada que te identifique, y no usamos cookies ni seguimiento
publicitario.</li>
<li><b>Preferencias de la web:</b> si cerrás el aviso de privacidad, tu navegador lo recuerda en tu propio equipo
(almacenamiento local). Esa información no sale de tu dispositivo.</li>
<li><b>Cuando nos escribís o comprás:</b> si nos contactás por WhatsApp, Instagram o Mercado Libre, usamos los datos
que nos des (nombre, dirección, teléfono) <b>solo para tu pedido y el envío</b>. Solo se comparten con el correo
que lleva el paquete. No los vendemos ni los usamos para publicidad.</li>
<li><b>Si comentás en nuestro Instagram:</b> cuando comentás la palabra GOLF, te mandamos un único mensaje automático con
el link del catálogo. No guardamos tu usuario ni tu comentario, solo un código para no escribirte dos veces.</li>
</ul>
<h2>Servicios de terceros</h2>
<p>WhatsApp, Instagram y Mercado Libre tienen sus propias políticas de privacidad, que se aplican cuando usás esas
plataformas. La web está alojada en GitHub Pages.</p>
<h2>Tus derechos</h2>
<p>Podés pedirnos en cualquier momento acceder a tus datos, corregirlos o borrarlos (Ley 25.326 de Protección de
los Datos Personales). Escribinos {f'por <a href="{wa}">WhatsApp</a> o ' if wa else ''}por
<a href="{ig}">Instagram (@{escape(usuario)})</a> y te respondemos dentro de los 10 días hábiles. La Agencia de
Acceso a la Información Pública es el órgano de control de la Ley 25.326 y recibe denuncias por incumplimientos.</p>
""", "Cómo cuida GolfCraft3D tus datos: sin cookies, sin registro y con tus datos solo para tu pedido.")


def terminos():
    wa, ig, usuario = _contacto()
    return _pagina("Términos y condiciones", f"""
<h1>Términos y condiciones</h1>
<p class="chico">Última actualización: {ACTUALIZADO}</p>
<h2>Quiénes somos</h2>
<p>GolfCraft3D diseña e imprime en 3D accesorios y ayudas de entrenamiento de golf en Argentina. Contacto:
{f'<a href="{wa}">WhatsApp</a> y ' if wa else ''}<a href="{ig}">Instagram @{escape(usuario)}</a>.</p>
<h2>Productos</h2>
<ul>
<li>Cada pieza se imprime a pedido en PLA. Puede haber pequeñas marcas de capa y variaciones mínimas de tono
entre lotes de filamento: es propio de la impresión 3D y no es un defecto.</li>
<li>Las fotos y las vistas 3D muestran el producto real. Los colores en pantalla pueden variar un poco según el
dispositivo.</li>
<li>Algunos productos son diseños de otros autores impresos con su permiso; en cada uno lo aclaramos.</li>
</ul>
<h2>Precios y pedidos</h2>
<ul>
<li>Los precios están en pesos argentinos y pueden cambiar sin aviso. Vale el que te confirmamos por escrito al
tomar el pedido.</li>
<li>Por WhatsApp o Instagram acordamos el pedido, el pago y el envío. El envío lo paga el comprador, salvo que se
indique otra cosa.</li>
<li>Las compras por Mercado Libre se rigen además por los términos de Mercado Libre.</li>
<li data-sale>El plazo de fabricación se informa en cada pedido (normalmente entre 1 y 5 días hábiles), más el tiempo del correo.</li>
</ul>
<h2>Cambios, devoluciones y arrepentimiento</h2>
<ul>
<li>Por ser una venta a distancia, tenés <b>10 días corridos</b> desde que recibís el producto para arrepentirte de
la compra, sin dar explicaciones (art. 34 de la Ley 24.240 de Defensa del Consumidor). Usá el
<a href="/arrepentimiento.html">botón de arrepentimiento</a>.</li>
<li>No aplica a los productos <b>personalizados</b> (con nombre, iniciales, logo o medidas a pedido), porque se
hacen especialmente para vos.</li>
<li>Si un producto llega dañado o con una falla de fabricación, lo reponemos o te devolvemos el dinero. Escribinos
con una foto dentro de los 10 días de recibido.</li>
</ul>
<h2>Uso de la web</h2>
<p>Los diseños, fotos, renders, textos y la mascota Carpi son de GolfCraft3D o de sus autores. No pueden copiarse ni
usarse con fines comerciales sin permiso. Las vistas 3D son solo para mirar el producto.</p>
<h2>Ley aplicable</h2>
<p>Estos términos se rigen por las leyes de la República Argentina.</p>
""", "Términos y condiciones de compra de GolfCraft3D: productos, pedidos, envíos y devoluciones.")


def arrepentimiento():
    wa, ig, usuario = _contacto()
    from urllib.parse import quote
    texto = quote("Hola, quiero ejercer el derecho de arrepentimiento de mi compra. Mi pedido es: ")
    enlace = f"{wa}?text={texto}" if wa else ig
    return _pagina("Botón de arrepentimiento", f"""
<h1>Botón de arrepentimiento</h1>
<p>Si compraste un producto de GolfCraft3D a distancia, tenés <b>10 días corridos</b> desde que lo recibiste para
arrepentirte, sin costo ni explicaciones (Ley 24.240, art. 34, y Resolución 424/2020). No aplica a productos
personalizados.</p>
<p>Este es el <b>código de identificación</b> de tu solicitud: <b id="codigo">te lo mandamos dentro de las 24 horas</b>. Tocá el botón
(el código va en el mensaje), contanos qué pedido es y te pasamos los pasos para la devolución.</p>
<a class="boton" id="arrepentirme" href="{enlace}" target="_blank" rel="noopener">Quiero arrepentirme de mi compra</a>
<script>
// el código se arma acá mismo, con la fecha: así la persona lo tiene en el momento, aunque estemos de descanso
const dia = new Date().toLocaleDateString("en-CA", {{ timeZone: "America/Argentina/Buenos_Aires" }}).replaceAll("-", "");
const azar = [...crypto.getRandomValues(new Uint8Array(4))].map(n => "ABCDEFGHJKMNPQRSTUVWXYZ23456789"[n % 31]).join("");
const codigo = `ARR-${{dia}}-${{azar}}`, a = document.getElementById("arrepentirme");
document.getElementById("codigo").textContent = codigo;
if (a.href.includes("text=")) a.href = a.href.replace("text=", "text=" + encodeURIComponent(`Código ${{codigo}}. `));
</script>
<p class="chico">Si compraste por Mercado Libre, también podés hacerlo desde la app de Mercado Libre &gt; Mis compras.</p>
""", "Botón de arrepentimiento de GolfCraft3D: cancelá tu compra dentro de los 10 días.")


def pagina_404(categorias=()):
    enlaces = " · ".join(f'<a href="/c/{c}/">{CATEGORIAS[c][0]}</a>' for c in categorias)
    return _pagina("Página no encontrada", """
<div style="text-align:center">
<img src="/img/carpi/contento.webp" alt="Carpi, el carpincho golfista de GolfCraft3D" width="160" height="160" style="margin-top:10px">
<h1>Esta bola se fue al lago</h1>
<p>No encontramos esa página. Tranqui: el swing se hace con calma.</p>
<a class="boton" href="/">Volver a la tienda</a>
""" + (f"<p>O mirá por categoría: {enlaces}</p>" if enlaces else "") + """
</div>
""", "La página que buscás no existe. Volvé a la tienda de GolfCraft3D y mirá los accesorios de golf.", "noindex, follow")


def iconos(salida):
    img = salida / "img"
    logo = Image.open(RAIZ / "assets" / "logo.png").convert("RGBA")

    def cuadrado(tam, fondo=None, margen=0.0):
        base = Image.new("RGBA", (tam, tam), fondo or (0, 0, 0, 0))
        lado = int(tam * (1 - 2 * margen))
        l = logo.copy()
        l.thumbnail((lado, lado), Image.LANCZOS)
        base.alpha_composite(l, ((tam - l.width) // 2, (tam - l.height) // 2))
        return base
    cuadrado(256).save(salida / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    cuadrado(180, (255, 255, 255, 255), 0.08).convert("RGB").save(img / "apple-touch-icon.png", optimize=True)
    cuadrado(192, (255, 255, 255, 255), 0.06).save(img / "icon-192.png", optimize=True)
    cuadrado(512, (255, 255, 255, 255), 0.06).save(img / "icon-512.png", optimize=True)
    cuadrado(64).save(img / "logo-64.png", optimize=True)


def imagen_compartir(salida):
    """Open Graph 1200x630: lo que se ve al compartir el link en WhatsApp, Instagram o Facebook."""
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), D.VERDE)
    d = ImageDraw.Draw(im)
    for y in range(H):  # degradé suave de la marca
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c * (1 - 0.35 * t)) for c in D.VERDE))
    carpi = Image.open(RAIZ / "assets" / "mascota" / "poses" / "carpi-presenta.png").convert("RGBA")
    carpi.thumbnail((500, 590), Image.LANCZOS)
    sombra = Image.new("RGBA", carpi.size, (0, 0, 0, 0))
    sombra.putalpha(carpi.getchannel("A").point(lambda a: int(a * 0.35)))
    sombra = sombra.filter(ImageFilter.GaussianBlur(14))
    x, y = W - carpi.width - 10, H - carpi.height
    im.paste(sombra, (x + 12, y + 10), sombra)
    im.paste(carpi, (x, y), carpi)
    logo = Image.open(RAIZ / "assets" / "logo-blanco.png").convert("RGBA")
    logo.thumbnail((96, 96), Image.LANCZOS)
    im.paste(logo, (64, 60), logo)
    d.text((176, 82), "GolfCraft3D", font=D.fuente(46, 800), fill=(255, 255, 255))
    y = 220
    f = D.fuente(72, 900)
    while d.textlength("Accesorios de golf", font=f) > x - 64 - 24 and f.size > 40:
        f = D.fuente(f.size - 2, 900)
    for linea in ("Accesorios de golf", "impresos en 3D"):
        d.text((64, y), linea, font=f, fill=(255, 255, 255))
        y += int(f.size * 1.2)
    d.text((64, y + 24), "Resuelven problemas reales · en 10 colores", font=D.fuente(27, 600), fill=(214, 236, 224))
    f = D.fuente(28, 800)
    d.rounded_rectangle((64, y + 92, 120 + d.textlength("golfcraft3d.com", font=f), y + 150), radius=29, fill=(255, 255, 255))
    d.text((92, y + 103), "golfcraft3d.com", font=f, fill=D.VERDE)
    im.save(salida / "img" / "og.jpg", quality=86, optimize=True, progressive=True)


def manifest():
    return ('{"name":"GolfCraft3D","short_name":"GolfCraft3D","start_url":"/","display":"standalone",'
            '"background_color":"#ffffff","theme_color":"#016040","lang":"es-AR",'
            '"icons":[{"src":"/img/icon-192.png","sizes":"192x192","type":"image/png"},'
            '{"src":"/img/icon-512.png","sizes":"512x512","type":"image/png"}]}')


def sitemap(salida):
    """Todo lo indexable: portada, categorías y productos (con su foto) y las legales."""
    hoy = time.strftime("%Y-%m-%d")
    urls = [("/", "1.0", "daily", None)]
    urls += [(f"/c/{p.parent.name}/", "0.6", "weekly", None) for p in sorted(salida.glob("c/*/index.html"))]
    for p in sorted(salida.glob("p/*/index.html")):
        slug = p.parent.name
        carpeta = salida / "img" / slug
        fotos = [f for n in ("en-uso", "uso-1") if (f := carpeta / f"{n}.webp").exists()] or sorted(carpeta.glob("*.webp"))
        urls.append((f"/p/{slug}/", "0.8", "weekly", f"/img/{slug}/{fotos[0].name}" if fotos else None))
    urls += [(u, "0.2", "yearly", None) for u in ("/privacidad.html", "/terminos.html", "/arrepentimiento.html")]
    filas = []
    for u, prioridad, frecuencia, foto in urls:
        imagen = f"<image:image><image:loc>{URL}{foto}</image:loc></image:image>" if foto else ""
        filas.append(f"  <url><loc>{URL}{u}</loc><lastmod>{hoy}</lastmod><changefreq>{frecuencia}</changefreq>"
                     f"<priority>{prioridad}</priority>{imagen}</url>\n")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "".join(filas) + "</urlset>\n")


def generar(salida):
    salida = Path(salida)
    (salida / "img").mkdir(parents=True, exist_ok=True)
    for nombre, html in (("privacidad.html", privacidad()), ("terminos.html", terminos()),
                         ("arrepentimiento.html", arrepentimiento()),
                         ("404.html", pagina_404([c for c in CATEGORIAS if (salida / "c" / c / "index.html").exists()]))):
        (salida / nombre).write_text(html, encoding="utf-8")
    (salida / "sitemap.xml").write_text(sitemap(salida), encoding="utf-8")
    (salida / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /3d/\n\nSitemap: {URL}/sitemap.xml\n",
                                       encoding="utf-8")
    (salida / "site.webmanifest").write_text(manifest(), encoding="utf-8")
    iconos(salida)
    imagen_compartir(salida)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "sitio"))
    generar(ap.parse_args().salida)


if __name__ == "__main__":
    main()
