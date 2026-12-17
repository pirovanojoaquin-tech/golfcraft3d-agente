"""Busca modelos de golf en Printables, MakerWorld (Bambu), Cults3D y Thingiverse con licencia que permita vender las impresiones.

Uso:
    python -m agente.buscar                  # imprime candidatos en JSON (de los dos sitios)
    python -m agente.buscar --max 20 --salida candidatos.json
    python -m agente.buscar --fuente makerworld
    python -m agente.buscar --inspiracion      # lo más exitoso (cualquier licencia) SOLO como referencia

Cada candidato trae `origen` ("printables" o "makerworld"). De MakerWorld no se pueden bajar archivos sin
cuenta: los gramos y el tiempo salen del perfil publicado en el sitio, y si el dueño lo aprueba, baja el
archivo él y se lo manda al bot de Telegram (ver agente/makerworld.py).

Descarta:
  - licencias no comerciales (NC) o desconocidas
  - modelos que no son de golf (ej: "VW Golf GTI")
  - modelos ya propuestos o ya cargados (productos/propuestos.json)
"""
import argparse
import json
import re
import sys

import requests

from .calendario import RAIZ

API = "https://api.printables.com/graphql/"
MW_API = "https://api.bambulab.com/v1"  # el mismo buscador que usan makerworld.com y Bambu Studio
PROPUESTOS = RAIZ / "productos" / "propuestos.json"
# Printables rechaza el User-Agent por defecto de requests
CABECERAS = {"User-Agent": "Mozilla/5.0 (compatible; GolfCraft3D-agente/1.0)", "Accept": "application/json"}

BUSQUEDAS = [
    # accesorios
    "golf", "golf ball", "golf ball marker", "golf tee", "golf tee holder", "divot tool", "pitch mark repair",
    "golf ball holder", "golf ball clip", "golf glove holder", "golf towel clip", "golf scorecard",
    "golf pencil", "golf bag", "golf bag tag", "golf club", "golf headcover", "golf shoe", "golf hat clip",
    "golf cart", "golf cart holder", "golf cup holder",
    # entrenamiento
    "golf training", "golf training aid", "golf alignment", "alignment stick", "putting", "putting gate",
    "putting trainer", "putting cup", "golf swing trainer", "golf grip trainer", "golf chipping",
    "golf practice", "golf impact", "golf wrist", "putting alignment", "putting mirror", "putting stroke",
    "putting guide", "golf swing plane", "golf tempo", "golf driving", "golf stance", "chipping target",
    "golf distance marker",
    # regalos, decoración y organización
    "golf gift", "golf ball display", "golf ball stand", "golf trophy", "golf keychain", "golf ornament",
    "golf storage", "golf organizer", "golf bottle opener", "golf coaster",
]

# Licencias que permiten vender las impresiones (con atribución al autor cuando corresponde)
LICENCIAS_OK = {"CC-BY", "CC-BY-SA", "CC0", "PD", "GNU-GPL", "GNU-LGPL", "BSD"}
# En MakerWorld casi todo es "Standard Digital File License", que prohíbe cobrar por las impresiones
MW_LICENCIAS_OK = {"BY", "BY-SA", "CC0"}

NO_GOLF = re.compile(r"\b(gti|volkswagen|vw|mk ?[1-8]|tdi|gtd|r32|scirocco|polo|passat|jetta|wheel ?cap|hubcap)\b", re.I)
SI_GOLF = re.compile(r"golf|putt|divot|\btee\b|caddie|caddy|fairway|birdie|scorecard", re.I)
# Entrenamiento primero (lo que más le interesa al dueño desde 25/10/2026); decoración y regalos al final
ENTRENAMIENTO = re.compile(r"train|practi|putt|align|swing|tempo|chip|drill|target|stance|grip|wrist|plane|aim", re.I)
DECORACION = re.compile(r"trophy|ornament|keychain|display|coaster|gift|gag|funny|decor|figure|statue|lamp", re.I)


def prioridad(nombre):
    return 0 if DECORACION.search(nombre) else 2 if ENTRENAMIENTO.search(nombre) else 1

CONSULTA_BUSQUEDA = """
query($q: String!, $limit: Int!) {
  searchPrints2(query: $q, limit: $limit) {
    items { id name slug likesCount downloadCount license { name abbreviation } }
  }
}"""

CONSULTA_DETALLE = """
query($id: ID!) {
  print(id: $id) {
    id name slug summary likesCount downloadCount
    user { publicUsername }
    license { name abbreviation }
    tags { name }
    images { filePath }
    stls { id name fileSize }
  }
}"""


def gql(query, **variables):
    r = requests.post(API, json={"query": query, "variables": variables}, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    datos = r.json()
    if datos.get("errors"):
        raise RuntimeError(datos["errors"])
    return datos["data"]


def detalle(print_id):
    return gql(CONSULTA_DETALLE, id=str(print_id))["print"]


def ya_vistos():
    """Ids ya propuestos o cargados: "123" para Printables y "mw123" para MakerWorld."""
    vistos = set()
    if PROPUESTOS.exists():
        for p in json.loads(PROPUESTOS.read_text(encoding="utf-8")):
            if p.get("printables_id"):
                vistos.add(str(p["printables_id"]))
            if p.get("makerworld_id"):
                vistos.add(f"mw{p['makerworld_id']}")
    # también los propuestos que todavía no tienen respuesta
    for info in list((RAIZ / "productos").glob("*/info.yaml")) + list((RAIZ / "propuestas").glob("*/*/ficha.yaml")):
        texto = info.read_text(encoding="utf-8")
        m = re.search(r"printables_id:\s*['\"]?(\d+)", texto)
        if m:
            vistos.add(m.group(1))
        m = re.search(r"makerworld_id:\s*['\"]?(\d+)", texto)
        if m:
            vistos.add(f"mw{m.group(1)}")
    return vistos


def licencia_ok(lic):
    return bool(lic) and lic.get("abbreviation", "").upper() in LICENCIAS_OK


def buscar(maximo=15, por_busqueda=40):
    vistos = ya_vistos()
    encontrados = {}
    for q in BUSQUEDAS:
        for it in gql(CONSULTA_BUSQUEDA, q=q, limit=por_busqueda)["searchPrints2"]["items"]:
            pid = str(it["id"])
            if pid in vistos or pid in encontrados or not licencia_ok(it.get("license")):
                continue
            if NO_GOLF.search(it["name"]) or not SI_GOLF.search(it["name"] + " " + q):
                continue
            encontrados[pid] = it

    # los más populares primero
    orden = sorted(encontrados.values(), key=lambda i: (prioridad(i["name"]),
                                                        (i["likesCount"] or 0) * 3 + (i["downloadCount"] or 0) / 10),
                   reverse=True)
    candidatos = []
    for it in orden:
        d = detalle(it["id"])
        texto = " ".join([d["name"], d.get("summary") or "", " ".join(t["name"] for t in d.get("tags") or [])])
        if NO_GOLF.search(texto) or not SI_GOLF.search(texto):
            continue
        archivos = [s for s in d.get("stls") or [] if s["name"].lower().endswith((".stl", ".3mf", ".obj"))]
        if not archivos:
            continue
        candidatos.append({
            "origen": "printables",
            "printables_id": d["id"],
            "nombre": d["name"],
            "resumen": (d.get("summary") or "").strip(),
            "autor": d["user"]["publicUsername"],
            "licencia": d["license"]["abbreviation"],
            "likes": d["likesCount"],
            "descargas": d["downloadCount"],
            "url": f"https://www.printables.com/model/{d['id']}-{d['slug']}",
            "tipo": ["decoración/regalo", "accesorio", "entrenamiento"][prioridad(d["name"])],
            "imagen": f"https://media.printables.com/{d['images'][0]['filePath']}" if d.get("images") else None,
            "archivos": [a["name"] for a in archivos],
        })
        if len(candidatos) >= maximo:
            break
    return candidatos


def mw(ruta, **params):
    r = requests.get(f"{MW_API}/{ruta}", params=params, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    return r.json()


def detalle_mw(design_id):
    d = mw(f"design-service/design/{design_id}")
    if not d.get("id"):
        raise RuntimeError(f"MakerWorld no tiene el modelo {design_id}")
    return d


def perfil_mw(d):
    """El perfil de impresión publicado que se usa para gramos y tiempo (el por defecto, o el más impreso)."""
    perfiles = [i for i in d.get("instances") or [] if i.get("weight")]
    if not perfiles:
        return None
    return next((i for i in perfiles if i["id"] == d.get("defaultInstanceId")),
                max(perfiles, key=lambda i: i.get("printCount") or 0))


def texto_plano(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def url_mw(d):
    return f"https://makerworld.com/es/models/{d['id']}-{d['slug']}"


def buscar_makerworld(maximo=15, por_busqueda=50):
    vistos = ya_vistos()
    encontrados = {}
    for q in BUSQUEDAS:
        for it in mw("search-service/select/design2", keyword=q, limit=por_busqueda, offset=0).get("hits") or []:
            clave = f"mw{it['id']}"
            if clave in vistos or clave in encontrados or it.get("license") not in MW_LICENCIAS_OK:
                continue
            if it.get("nsfw") or NO_GOLF.search(it["title"]) or not SI_GOLF.search(it["title"] + " " + q):
                continue
            encontrados[clave] = it

    orden = sorted(encontrados.values(), key=lambda i: (prioridad(i["title"]),
                                                        (i["likeCount"] or 0) * 3 + (i["downloadCount"] or 0) / 10),
                   reverse=True)
    candidatos = []
    for it in orden:
        d = detalle_mw(it["id"])
        resumen = texto_plano(d.get("summary"))
        texto = " ".join([d["title"], resumen, " ".join(d.get("tags") or [])])
        perfil = perfil_mw(d)
        if NO_GOLF.search(texto) or not SI_GOLF.search(texto) or not perfil:
            continue
        candidatos.append({
            "origen": "makerworld",
            "makerworld_id": d["id"],
            "nombre": d["title"],
            "resumen": resumen[:600],
            "autor": d["designCreator"]["name"],
            "licencia": d["license"],
            "likes": d["likeCount"],
            "descargas": d["downloadCount"],
            "url": url_mw(d),
            "tipo": ["decoración/regalo", "accesorio", "entrenamiento"][prioridad(d["title"])],
            "imagen": d.get("coverUrl"),
            "gramos": perfil["weight"],
            "tiempo_min": round((perfil.get("prediction") or 0) / 60),
            "perfil": perfil.get("title"),
        })
        if len(candidatos) >= maximo:
            break
    return candidatos


# ---------- Cults3D y Thingiverse (licencias que permiten vender las impresiones) ----------
# Las claves no van en el repo: en la nube las pone el proxy (secreto de red del entorno) o salen de las
# variables CULTS_USUARIO/CULTS_CLAVE y THINGIVERSE_TOKEN. Sin clave, la fuente se saltea sin frenar nada.
CULTS_API = "https://cults3d.com/graphql"
TV_API = "https://api.thingiverse.com"
# "Cults - Commercial Use" permite vender las impresiones; Private Use y las NC no.
CULTS_OK = re.compile(r"commercial|^cc[_ -]?by(?![_ -]?nc)|cc0|public", re.I)
TV_OK = re.compile(r"^(creative commons - attribution(?!.*non-?commercial)|creative commons - public domain|"
                   r"public domain|gnu|bsd)", re.I)


def _cults(query):
    import os
    auth = (os.environ.get("CULTS_USUARIO", "x"), os.environ.get("CULTS_CLAVE", "x"))
    r = requests.post(CULTS_API, json={"query": query}, auth=auth, headers=CABECERAS, timeout=60)
    r.raise_for_status()
    d = r.json()
    if d.get("errors"):
        raise RuntimeError(f"Cults3D: {d['errors'][0].get('message')}")
    return d["data"]


def buscar_cults(maximo=15, por_busqueda=30):
    vistos = ya_vistos()
    encontrados = {}
    for q in BUSQUEDAS:
        consulta = ('{ creationsSearchBatch(query: %s, limit: %d) { results { identifier name(locale: EN) '
                    'url(locale: EN) illustrationImageUrl downloadsCount likesCount '
                    'price(currency: USD) { cents } license { code name(locale: EN) } creator { nick } } } }'
                    % (json.dumps(q), por_busqueda))
        for it in _cults(consulta)["creationsSearchBatch"]["results"]:
            clave = f"cults{it['identifier']}"
            lic = it.get("license") or {}
            if clave in vistos or clave in encontrados:
                continue
            if not CULTS_OK.search(f"{lic.get('code', '')}") and not CULTS_OK.search(lic.get("name") or ""):
                continue
            if "non" in (lic.get("name") or "").lower() or NO_GOLF.search(it["name"]) or not SI_GOLF.search(it["name"]):
                continue
            encontrados[clave] = it
    orden = sorted(encontrados.values(), key=lambda i: (prioridad(i["name"]),
                                                        (i.get("likesCount") or 0) * 3 + (i.get("downloadsCount") or 0) / 10),
                   reverse=True)
    return [{
        "origen": "cults3d",
        "cults_id": it["identifier"],
        "nombre": it["name"],
        "autor": (it.get("creator") or {}).get("nick"),
        "licencia": (it.get("license") or {}).get("name"),
        "precio_usd": round(((it.get("price") or {}).get("cents") or 0) / 100, 2),
        "likes": it.get("likesCount"),
        "descargas": it.get("downloadsCount"),
        "url": it["url"],
        "imagen": it.get("illustrationImageUrl"),
        "nota": "Bajar el archivo a mano desde Cults3D (si es pago, lo decide el dueño) y mandarlo al bot.",
    } for it in orden[:maximo]]


def _tv(ruta, **params):
    import os
    cab = dict(CABECERAS, Authorization=f"Bearer {os.environ.get('THINGIVERSE_TOKEN', 'x')}")
    r = requests.get(f"{TV_API}/{ruta}", params=params, headers=cab, timeout=60)
    r.raise_for_status()
    return r.json()


def buscar_thingiverse(maximo=15, por_busqueda=30):
    vistos = ya_vistos()
    encontrados = {}
    for q in BUSQUEDAS:
        res = _tv(f"search/{requests.utils.quote(q)}", type="things", per_page=por_busqueda, sort="popular")
        for it in res.get("hits", res if isinstance(res, list) else []):
            clave = f"tv{it['id']}"
            if clave in vistos or clave in encontrados or NO_GOLF.search(it["name"]) or not SI_GOLF.search(it["name"]):
                continue
            encontrados[clave] = it
    orden = sorted(encontrados.values(), key=lambda i: (prioridad(i["name"]),
                                                        (i.get("like_count") or 0) * 3 + (i.get("collect_count") or 0)),
                   reverse=True)
    candidatos = []
    for it in orden:
        d = _tv(f"things/{it['id']}")
        if not TV_OK.search(d.get("license") or ""):
            continue
        candidatos.append({
            "origen": "thingiverse",
            "thingiverse_id": d["id"],
            "nombre": d["name"],
            "resumen": texto_plano(d.get("description_html") or d.get("description"))[:600],
            "autor": (d.get("creator") or {}).get("name"),
            "licencia": d.get("license"),
            "likes": d.get("like_count"),
            "url": d.get("public_url"),
            "imagen": d.get("thumbnail"),
            "archivos": f"{TV_API}/things/{d['id']}/files",
        })
        if len(candidatos) >= maximo:
            break
    return candidatos


def inspiracion(maximo=25, por_busqueda=50):
    """Lo más exitoso de MakerWorld del rubro, CON CUALQUIER LICENCIA, solo como REFERENCIA de mercado.

    Nunca se descarga, se copia ni se vende el archivo: sirve para ver qué se imprime y gusta más y diseñar
    una versión propia desde cero (forma, medidas y detalles nuestros, mejorada o con el estilo de la marca).
    """
    vistos = ya_vistos()
    encontrados = {}
    for q in BUSQUEDAS:
        try:
            hits = mw("search-service/select/design2", keyword=q, limit=por_busqueda, offset=0).get("hits") or []
        except requests.RequestException:
            continue
        for it in hits:
            texto = it["title"] + " " + " ".join(str(t) for t in it.get("tags") or [])
            if it.get("nsfw") or NO_GOLF.search(texto) or not SI_GOLF.search(texto):  # sin contar la búsqueda
                continue
            encontrados.setdefault(it["id"], it)
    orden = sorted(encontrados.values(), key=lambda i: (i.get("printCount") or 0) * 2 + (i.get("downloadCount") or 0)
                   + (i.get("likeCount") or 0) * 3, reverse=True)
    return [{
        "origen": "makerworld (solo referencia)",
        "nombre": it["title"],
        "impresiones": it.get("printCount"),
        "descargas": it.get("downloadCount"),
        "likes": it.get("likeCount"),
        "imagen": it.get("cover"),
        "url": url_mw(it),
        "ya_visto": f"mw{it['id']}" in vistos,
    } for it in orden[:maximo]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=15, help="máximo por sitio")
    ap.add_argument("--fuente", choices=["todas", "printables", "makerworld", "cults3d", "thingiverse", "ninguna"], default="todas")
    ap.add_argument("--salida")
    ap.add_argument("--inspiracion", action="store_true",
                    help="lo más exitoso de MakerWorld con cualquier licencia, solo como referencia para diseños propios")
    args = ap.parse_args()
    candidatos = []
    if args.inspiracion:
        candidatos = inspiracion(max(args.max, 25))
        args.fuente = "ninguna"
    if args.fuente in ("todas", "printables"):
        candidatos += buscar(args.max)
    if args.fuente in ("todas", "makerworld"):
        try:
            candidatos += buscar_makerworld(args.max)
        except requests.RequestException as e:  # si MakerWorld no responde, seguimos con Printables
            print(f"MakerWorld no respondió: {e}", file=sys.stderr)
    for fuente, fn in (("cults3d", buscar_cults), ("thingiverse", buscar_thingiverse)):
        if args.fuente in ("todas", fuente):
            try:
                candidatos += fn(args.max)
            except (requests.RequestException, RuntimeError, KeyError) as e:  # sin clave o caído: se saltea
                print(f"{fuente} no disponible: {str(e)[:200]}", file=sys.stderr)
    texto = json.dumps(candidatos, ensure_ascii=False, indent=2)
    if args.salida:
        open(args.salida, "w", encoding="utf-8").write(texto + "\n")
        print(f"{len(candidatos)} candidatos -> {args.salida}", file=sys.stderr)
    else:
        print(texto)


if __name__ == "__main__":
    main()
