"""Revisa un sitio ya armado antes de publicarlo (25/12/2026). Solo usa la librería estándar.

    python -m agente.revisar_web CARPETA     # sale con código 1 y lista cada falla

Controla títulos, descripciones, canonical e imágenes para compartir, h1, alt, enlaces y recursos internos, JSON-LD,
robots y sitemap, páginas obligatorias, claves filtradas, recursos por http:// y textos internos en los productos.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

URL = "https://golfcraft3d.github.io"
# no se comparten ni compiten en buscadores: no se les pide canonical ni imagen para compartir
SIN_COMPARTIR = {"privacidad.html", "terminos.html", "arrepentimiento.html", "404.html", "gracias.html"}
OBLIGATORIAS = ["index.html", "privacidad.html", "terminos.html", "arrepentimiento.html", "404.html", "gracias.html",
                "robots.txt", "sitemap.xml"]
CLAVES = re.compile(r"AIza[0-9A-Za-z_-]{20,}|ghp_[0-9A-Za-z]{20,}|github_pat_\w{20,}|APP_USR-[0-9A-Za-z-]{10,}"
                    r"|\bsk-[0-9A-Za-z_-]{20,}|\bxox[abprs]-[0-9A-Za-z-]{10,}|-----BEGIN [A-Z ]*-----")
INTERNOS = re.compile(r"\b(?:comprobante|bóveda|pendiente)s?\b", re.I)   # palabra entera: "independiente" no cuenta


class Pagina(HTMLParser):
    def __init__(self, texto):
        super().__init__(convert_charrefs=True)
        self.titulos, self.descripciones, self.canonical, self.og_imagen = [], [], None, None
        self.lang, self.viewport, self.robots = None, False, ""
        self.h1, self.sin_alt, self.enlaces, self.recursos = 0, [], [], []
        self.ids, self.jsonld, self.visible = set(), [], []
        self._dentro = None
        self.feed(texto)

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._dentro = "title"
            self.titulos.append("")
        elif tag == "style":
            self._dentro = "style"
        elif tag == "script":
            self._dentro = "jsonld" if a.get("type") == "application/ld+json" else "script"
            if self._dentro == "jsonld":
                self.jsonld.append("")
            if a.get("src"):
                self.recursos.append(a["src"])
        elif tag == "meta":
            nombre = a.get("name") or a.get("property")
            if nombre == "description":
                self.descripciones.append(a.get("content", ""))
            elif nombre == "viewport":
                self.viewport = True
            elif nombre == "robots":
                self.robots = a.get("content", "")
            elif nombre == "og:image":
                self.og_imagen = a.get("content")
            elif nombre == "twitter:image":
                self.recursos.append(a.get("content", ""))
        elif tag == "link":
            if a.get("rel") == "canonical":
                self.canonical = a.get("href")
                self.enlaces.append(a.get("href", ""))
            else:
                self.recursos.append(a.get("href", ""))
        elif tag == "h1":
            self.h1 += 1
        elif tag == "a" and a.get("href"):
            self.enlaces.append(a["href"])
        elif tag == "img":
            if "alt" not in a:
                self.sin_alt.append(a.get("src", "?"))
            if a.get("src"):
                self.recursos.append(a["src"])
        for k in ("alt", "content", "aria-label", "title"):
            if a.get(k):
                self.visible.append(a[k])

    def handle_endtag(self, tag):
        if tag in ("title", "style", "script"):
            self._dentro = None

    def handle_data(self, data):
        if self._dentro == "title":
            self.titulos[-1] += data
        elif self._dentro == "jsonld":
            self.jsonld[-1] += data
        elif self._dentro == "style":
            self.recursos += re.findall(r"url\(\s*[\"']?([^\"')]+)", data)
        elif self._dentro is None:
            self.visible.append(data)


def revisar(carpeta):
    raiz = Path(carpeta).resolve()
    fallas = [f"falta {f}" for f in OBLIGATORIAS if not (raiz / f).is_file()]
    paginas = {}
    for f in sorted(raiz.rglob("*.html")):
        rel = f.relative_to(raiz).as_posix()
        if not rel.startswith("vendor/"):
            paginas[rel] = Pagina(f.read_text(encoding="utf-8"))

    # slugs válidos para /?p= (los de la tienda, incluidos los tamaños ocultos)
    slugs = set()
    index = raiz / "index.html"
    if index.is_file():
        m = re.search(r"^const PRODUCTOS = (.*);$", index.read_text(encoding="utf-8"), re.M)
        if m:
            for p in json.loads(m.group(1)):
                slugs.add(p["slug"])
                if not p.get("oculto") and not (raiz / "p" / p["slug"] / "index.html").is_file():
                    fallas.append(f"index.html: falta la página p/{p['slug']}/")
        if not slugs:
            fallas.append("index.html: no encontré la lista de productos")

    def destino(ref, desde):
        """(archivo en disco, partes de la URL) de un enlace propio; None si es externo."""
        u = urlparse(ref)
        if u.scheme in ("mailto", "tel", "data") or (u.netloc and f"{u.scheme}://{u.netloc}" != URL):
            return None
        ruta = unquote(u.path)
        if not ruta:
            archivo = raiz / "index.html" if u.netloc else raiz / desde
        else:
            base = raiz if ruta.startswith("/") or u.netloc else (raiz / desde).parent
            archivo = base / ruta.lstrip("/")
        if archivo.is_dir():
            archivo = archivo / "index.html"
        return archivo, u

    def comprobar(ref, rel):
        if ref.startswith("http://"):
            return
        d = destino(ref, rel)
        if d is None:
            return
        archivo, u = d
        if not archivo.is_file():
            fallas.append(f"{rel}: enlace o recurso que no existe: {ref}")
            return
        pagina = paginas.get(archivo.resolve().relative_to(raiz).as_posix())
        if u.fragment and pagina and u.fragment not in pagina.ids:
            fallas.append(f"{rel}: el ancla no existe: {ref}")
        for slug in parse_qs(u.query).get("p", []):
            if slug not in slugs:
                fallas.append(f"{rel}: producto inexistente en {ref}")

    def imagenes_ld(dato):
        if isinstance(dato, dict):
            for k, v in dato.items():
                if k in ("image", "logo", "url", "item"):
                    yield from (x for x in (v if isinstance(v, list) else [v]) if isinstance(x, str))
                yield from imagenes_ld(v)
        elif isinstance(dato, list):
            for x in dato:
                yield from imagenes_ld(x)

    titulos, descripciones = {}, {}
    for rel, p in paginas.items():
        falla = lambda texto: fallas.append(f"{rel}: {texto}")
        if len(p.titulos) != 1 or not p.titulos[0].strip():
            falla(f"tiene que tener un solo <title> (hay {len(p.titulos)})")
        else:
            titulos.setdefault(p.titulos[0].strip(), []).append(rel)
        if len(p.descripciones) != 1:
            falla(f"tiene que tener una meta description (hay {len(p.descripciones)})")
        else:
            d = p.descripciones[0]
            descripciones.setdefault(d, []).append(rel)
            if not 70 <= len(d) <= 165:
                falla(f"meta description de {len(d)} caracteres (va de 70 a 165)")
        if not p.lang:
            falla("falta lang en <html>")
        if not p.viewport:
            falla("falta el viewport")
        if rel not in SIN_COMPARTIR:
            if not p.canonical or not p.canonical.startswith(URL + "/"):
                falla("falta el canonical absoluto")
            if not p.og_imagen or destino(p.og_imagen, rel) is None:
                falla("falta og:image propia")
            else:
                comprobar(p.og_imagen, rel)
        if p.h1 != 1:
            falla(f"tiene que tener un solo h1 (hay {p.h1})")
        for src in p.sin_alt:
            falla(f"imagen sin alt: {src}")
        for ref in p.enlaces + p.recursos:
            comprobar(ref, rel)
        for ref in p.recursos:
            if ref.startswith("http://"):
                falla(f"recurso cargado por http://: {ref}")
        for texto in p.jsonld:
            try:
                dato = json.loads(texto)
            except ValueError as error:
                falla(f"JSON-LD que no se puede leer: {error}")
                continue
            for ref in imagenes_ld(dato):
                comprobar(ref, rel)
        if rel.startswith("p/"):
            for hallado in sorted({m.lower() for m in INTERNOS.findall(" ".join(p.visible + p.jsonld))}):
                falla(f"texto interno: «{hallado}»")
    for que, grupo in (("título", titulos), ("meta description", descripciones)):
        for valor, donde in grupo.items():
            if len(donde) > 1:
                fallas.append(f"{que} repetido en {', '.join(donde)}: {valor}")

    robots, mapa = raiz / "robots.txt", raiz / "sitemap.xml"
    if robots.is_file() and f"Sitemap: {URL}/sitemap.xml" not in robots.read_text(encoding="utf-8"):
        fallas.append("robots.txt: no apunta al sitemap")
    if mapa.is_file():
        for loc in re.findall(r"<(?:image:)?loc>(.*?)</(?:image:)?loc>", mapa.read_text(encoding="utf-8")):
            d = destino(loc, "index.html")
            if d is None or not d[0].is_file():
                fallas.append(f"sitemap.xml: no existe {loc}")
                continue
            pagina = paginas.get(d[0].resolve().relative_to(raiz).as_posix())
            if pagina and "noindex" in pagina.robots:
                fallas.append(f"sitemap.xml: incluye una página noindex: {loc}")

    for f in sorted(raiz.rglob("*")):
        rel = f.relative_to(raiz).as_posix()
        if f.is_file() and f.suffix in (".html", ".js", ".json", ".txt", ".xml", ".webmanifest") and not rel.startswith("vendor/"):
            if CLAVES.search(f.read_text(encoding="utf-8", errors="replace")):
                fallas.append(f"{rel}: parece tener una clave o token")
    return fallas, len(paginas)


def main():
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        sys.exit("uso: python -m agente.revisar_web CARPETA")
    fallas, n = revisar(sys.argv[1])
    for f in fallas:
        print("FALLA", f)
    print(f"Revisión de la web: {n} páginas, {len(fallas)} fallas")
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
