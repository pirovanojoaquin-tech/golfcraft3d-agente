"""Panel privado del dueño (Artifact de claude.ai): datos del agente + "Mis diseños".

Pedido del dueño (17/12/2026): una página para ver y verificar lo que hace el agente, administrar cosas y
subir sus propios archivos de impresión 3D. El panel es un Artifact privado (ver AGENTE.md > "Panel del
dueño"): no puede leer este repo, así que el agente le publica los datos en su base de datos.

Base de datos del panel (colecciones):
- `panel/<seccion>` (meta, hoy, contenido, ventas, precios, creditos): foto de los datos públicos de este repo,
  armada por `python -m agente.panel armar` (nunca datos de compradores).
- `disenos/<id>`: cargas del dueño (nombre, descripcion, problema, colores, archivo, fotos, estado, motivo, link).
  El archivo 3D se guarda como asset de texto en base64 (los assets no aceptan STL/3MF/STEP binarios).
- `pedidos/<id>`: pedidos cortos del dueño al agente ({texto, estado: nuevo|hecho, respuesta}).

Uso:
    python -m agente.panel armar [--miniaturas DIR]   # contenido/panel.json + miniaturas nuevas a subir
    python -m agente.panel registrar DIR/<archivo>=/_blob/<id> ...   # anota los assets ya subidos
    python -m agente.panel lote DIR                    # un .json por documento para ArtifactData batch
    python -m agente.panel bajar <asset.txt> <destino.stl>   # decodifica una carga del dueño
    python -m agente.panel pagina                      # herramientas/panel/panel.html (la página del Artifact)
    python -m agente.panel diseno <carpeta> --modelo <archivo> [--modelo logo.stl:blanco ...] --nombre ... [--problema ...]
        (varias piezas: un --modelo por pieza, `ruta:color` = color fijo AMS; también acepta un .zip)
"""
import argparse
import base64
import json
import re
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from . import creditos
from .calendario import RAIZ

URL = "https://claude.ai/artifact/L66djZPVVXBrujH1i7nDnH"   # el panel (Artifact privado del dueño)
SALIDA = RAIZ / "contenido" / "panel.json"
MEDIOS = RAIZ / "contenido" / "panel-medios.json"   # ruta del repo -> url del asset (/_blob/<id>)
ARG = timezone(timedelta(hours=-3))
EXT_3D = (".stl", ".3mf", ".step", ".stp", ".obj")


def _json(ruta, defecto):
    p = RAIZ / ruta
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else defecto
    except json.JSONDecodeError:
        return defecto


def medios():
    return _json("contenido/panel-medios.json", {})


def _nombres():
    out = {}
    for info in sorted((RAIZ / "productos").glob("*/info.yaml")):
        try:
            d = yaml.safe_load(info.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        out[info.parent.name] = d
    return out


def _git(*args):
    try:
        return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def armar(hoy=None):
    """Devuelve {seccion: documento} y la lista de rutas de medios que el panel quiere mostrar."""
    hoy = hoy or datetime.now(ARG).date()
    m = medios()
    prods = _nombres()
    nombre = lambda s: (prods.get(s) or {}).get("nombre") or (s or "").replace("-", " ").capitalize()
    quiero = []

    def url(ruta):
        quiero.append(ruta)
        return m.get(ruta)

    # ---- Hoy: calendario y novedades ----
    cal = _json("contenido/calendario.json", [])
    desde, hasta = (hoy - timedelta(days=3)).isoformat(), (hoy + timedelta(days=7)).isoformat()

    def item(i, con_medios=False):
        x = {"id": i["id"], "fecha": i["fecha"], "hora": i.get("hora"), "tipo": i["tipo"],
             "producto": i.get("producto"), "nombre": nombre(i.get("producto")) if i.get("producto") else "GolfCraft3D",
             "estado": i.get("estado"), "mascota": i.get("mascota")}
        if i.get("error"):
            x["error"] = str(i["error"])[:300]
        if con_medios:
            imgs = i.get("imagenes") or []
            x["medios"] = [{"ruta": r, "url": url(r)} for r in imgs[:6]]
            x["caption"] = (i.get("caption") or "")[:1200]
        return x

    publicados = [item(i) for i in cal if desde <= i["fecha"] <= hoy.isoformat() and i.get("estado") == "publicado"]
    proximos = [i for i in cal if hoy.isoformat() <= i["fecha"] <= hasta and i.get("estado") != "publicado"]
    # todos los reels que ya están agendados más adelante, para que el dueño los vea y pueda frenar alguno
    reels = [i for i in cal if i["fecha"] > hasta and i["tipo"] == "REEL" and i.get("estado") == "pendiente"][:20]
    errores = [item(i) for i in cal if i.get("estado") not in ("publicado", "pendiente")]
    novs = []
    p = RAIZ / "contenido" / "novedades.jsonl"
    if p.exists():
        for linea in p.read_text(encoding="utf-8").splitlines():
            try:
                n = json.loads(linea)
            except json.JSONDecodeError:
                continue
            novs.append({"fecha": n.get("fecha"), "tipo": n.get("tipo"),
                         "texto": re.sub(r"<[^>]+>", "", n.get("texto") or "")[:600]})
    novs.sort(key=lambda n: n["fecha"] or "")
    fallas = [n for n in novs if n["tipo"] == "falla"][-10:]
    ultimo = max((i["fecha"] for i in cal if i.get("estado") == "pendiente"), default=None)
    doc_hoy = {"publicados": publicados[-20:], "proximos": [item(i) for i in proximos][:40],
               "novedades": novs[-30:][::-1], "fallas": fallas[::-1], "errores": errores[-10:],
               "programado_hasta": ultimo}

    # ---- Contenido: grilla, próximos posts/historias/reels, destacadas ----
    grillas = sorted((RAIZ / "contenido" / "grilla").glob("*.jpg"))
    grilla = None
    if grillas:
        r = grillas[-1].relative_to(RAIZ).as_posix()
        grilla = {"fecha": grillas[-1].stem, "ruta": r, "url": url(r)}
    dest = _json("contenido/destacadas.json", {"destacadas": []})
    destacadas = []
    for d in dest.get("destacadas", []):
        portada = d.get("portada") or f"contenido/media/destacadas/{d.get('clave')}.jpg"
        destacadas.append({"clave": d.get("clave"), "nombre": d.get("nombre"), "desde": d.get("desde"),
                           "historias": len(d.get("historias") or []),
                           "portada": url(portada) if (RAIZ / portada).exists() else None})
    if not destacadas:
        for f in sorted((RAIZ / "contenido" / "media" / "destacadas").glob("*.jpg")):
            r = f.relative_to(RAIZ).as_posix()
            destacadas.append({"clave": f.stem, "nombre": f.stem.replace("-", " ").capitalize(), "portada": url(r)})
    doc_contenido = {"grilla": grilla, "proximos": [item(i, True) for i in proximos[:45] + reels],
                     "destacadas": destacadas}

    # ---- Ventas y Mercado Libre (solo totales por aviso: nada de compradores) ----
    rep = _json("contenido/ml-reporte.json", {})
    avisos = [{"producto": a.get("producto"), "nombre": nombre(a.get("producto")), "pack": a.get("pack"),
               "estado": a.get("estado_ml"), "precio": a.get("precio"), "vendidos": a.get("vendidos", 0),
               "visitas_7d": a.get("visitas_7d", 0), "preguntas": a.get("preguntas", 0)}
              for a in rep.get("avisos", [])]
    tot = {k: sum((a.get(k) or 0) for a in avisos) for k in ("vendidos", "visitas_7d", "preguntas")}
    tot["avisos"] = len(avisos)
    tot["activos"] = sum(1 for a in avisos if a["estado"] == "active")
    pr = _json("contenido/promos.json", {})
    promos = [{"nombre": x.get("nombre"), "tamanio": x.get("tamanio"), "descuento": x.get("descuento"),
               "desde": x.get("desde"), "hasta": x.get("hasta"), "motivo": x.get("motivo"),
               "productos": len(x.get("productos") or [])} for x in pr.get("activas", [])]
    ml = _json("contenido/mercadolibre.json", {}).get("productos", {})
    doc_ventas = {"fecha": rep.get("fecha"), "totales": tot, "avisos": avisos, "promos": promos,
                  "ml_publicados": sum(1 for v in ml.values() if v.get("estado") == "publicado")}

    # ---- Precios ----
    cfg = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8")) or {}
    precios_ml = {}
    for slug, v in ml.items():
        if v.get("estado") == "publicado":
            calc = {c["pack"]: c["precio"] for c in v.get("calculo") or []}
            precios_ml[slug] = {"pack": v.get("pack"), "precio": calc.get(v.get("pack")),
                                "entrada": (v.get("entrada") or {}).get("precio"),
                                "pack_entrada": (v.get("entrada") or {}).get("pack")}
    lista = []
    for slug, d in prods.items():
        pack = d.get("pack_en_la_web") or {}   # el precio de la web es por el pack: los gramos también
        n = pack.get("unidades") or 1
        lista.append({"slug": slug, "nombre": pack.get("nombre") or d.get("nombre") or slug, "precio": d.get("precio"),
                      "gramos": round((d.get("gramos") or 0) * n, 1) or None,
                      "tiempo": f"{d.get('tiempo')} × {n}" if pack else d.get("tiempo"), "origen": d.get("origen"),
                      "ml": precios_ml.get(slug)})
    hist = _json("contenido/precios.json", {"historial": []})
    doc_precios = {"produccion": cfg.get("produccion", {}), "mercadolibre": {k: v for k, v in (cfg.get("mercadolibre")
                   or {}).items() if k in ("ganancia_minima", "ganancia_minima_entrada", "precio_minimo_unidad",
                                            "envio_estimado", "umbral_envio_gratis")},
                   "productos": sorted(lista, key=lambda x: x["nombre"]),
                   "inflacion_aplicada_hasta": hist.get("inflacion_aplicada_hasta"),
                   "historial": [{k: h.get(k) for k in ("fecha", "resultado", "motivos", "filamento_kg", "inflacion",
                                                         "ig", "ml")} for h in hist.get("historial", [])[-12:]][::-1]}

    # ---- Créditos de IA ----
    cr = creditos.cargar()
    est = creditos.estado(hoy, cr)
    doc_creditos = {**est, "plan_mensual": cr.get("plan_mensual"), "tope_mes": cr.get("tope_mes"),
                    "tope_semana": cr.get("tope_semana"), "reserva": cr.get("reserva"),
                    "elevenlabs": cr.get("elevenlabs"), "movimientos": cr.get("movimientos", [])[-15:][::-1]}

    meta = {"actualizado": datetime.now(ARG).strftime("%Y-%m-%d %H:%M"), "hoy": hoy.isoformat(),
            "commit": _git("rev-parse", "--short", "HEAD"),
            "repo": "https://github.com/pirovanojoaquin-tech/golfcraft3d-agente"}
    # ---- Lo que aprendió el agente (agente/aprendizaje.py) ----
    apr = _json("contenido/aprendizajes.json", {})
    doc_aprendizajes = {"fecha": apr.get("fecha"), "piezas_medidas": apr.get("piezas_medidas", 0),
                        "permiso_insights": apr.get("permiso_insights"),
                        "conclusiones": [{k: c.get(k) for k in ("texto", "estado", "aplica")}
                                         for c in (apr.get("conclusiones") or [])[:8]],
                        "cambios": (apr.get("cambios") or [])[:6],
                        "prueba": {k: (apr.get("prueba") or {}).get(k) for k in ("que", "desde", "hasta", "a", "b")}
                        if apr.get("prueba") else None}
    docs = {"meta": meta, "hoy": doc_hoy, "contenido": doc_contenido, "ventas": doc_ventas,
            "precios": doc_precios, "creditos": doc_creditos, "aprendizajes": doc_aprendizajes}
    return docs, list(dict.fromkeys(quiero))


def miniaturas(rutas, carpeta):
    """Copia achicada (jpg 540 px) de cada medio todavía sin subir. Videos: a 540 px de ancho (tal cual si no hay ffmpeg)."""
    from PIL import Image
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    m, nuevos = medios(), []
    for r in rutas:
        if r in m or not (RAIZ / r).exists():
            continue
        destino = carpeta / r.replace("/", "__")
        if r.lower().endswith(".mp4"):
            if (RAIZ / r).stat().st_size > 30 * 1024 * 1024:
                continue
            hecho = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(RAIZ / r), "-vf", "scale=540:-2", "-crf", "26",
                                    "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                                    str(destino)]).returncode == 0 if shutil.which("ffmpeg") else False
            if not hecho:
                destino.write_bytes((RAIZ / r).read_bytes())
        else:
            im = Image.open(RAIZ / r).convert("RGB")
            ancho = 900 if "/grilla/" in r else 540
            im.thumbnail((ancho, ancho * 2))
            destino = destino.with_suffix(".jpg")
            im.save(destino, "JPEG", quality=80)
        nuevos.append(str(destino))
    (carpeta / "subir.json").write_text(json.dumps(nuevos, indent=1), encoding="utf-8")
    return nuevos


def registrar(pares):
    """Pares `archivo=/_blob/<id>`, o un .txt con el resultado de la subida del Artifact
    (líneas `- "<archivo>" (… bytes, …) → "/_blob/<id>"`)."""
    m = medios()
    lista = []
    for par in pares:
        if par.endswith(".txt") and Path(par).exists():
            lista += [f"{a}={b}" for a, b in re.findall(r'"([^"]+)" \([^)]*\) → "(/_blob/[0-9a-f]+)"',
                                                         Path(par).read_text(encoding="utf-8"))]
        else:
            lista.append(par)
    pares = lista
    for par in pares:
        local, url = par.rsplit("=", 1)
        ruta = Path(local).name.replace("__", "/")
        if not (RAIZ / ruta).exists():
            ruta = str(Path(ruta).with_suffix(".jpg"))   # miniatura de una imagen .png
            for ext in (".jpg", ".png", ".jpeg"):
                if (RAIZ / Path(ruta).with_suffix(ext)).exists():
                    ruta = str(Path(ruta).with_suffix(ext))
        if not url.startswith("/_blob/"):
            raise SystemExit(f"url rara: {url}")
        m[ruta] = url
    MEDIOS.write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(pares)} medios registrados ({len(m)} en total)")


def lote(carpeta):
    """Escribe un .json por documento (para ArtifactData batch con file_path) y lo imprime."""
    docs = json.loads(SALIDA.read_text(encoding="utf-8"))["docs"]
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    for k, v in docs.items():
        (carpeta / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        tam = (carpeta / f"{k}.json").stat().st_size
        if tam > 240_000:
            raise SystemExit(f"panel/{k} pesa {tam} bytes (máximo 256 KB): recortá listas")
        print(f"panel/{k} -> {carpeta / (k + '.json')} ({tam} bytes)")


def bajar(origen, destino):
    """Decodifica una carga del dueño (asset de texto base64) a su archivo 3D."""
    texto = Path(origen).read_text(encoding="utf-8").strip()
    if texto.startswith("data:"):
        texto = texto.split(",", 1)[1]
    datos = base64.b64decode(texto)
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    Path(destino).write_bytes(datos)
    print(f"{destino}: {len(datos)} bytes")


def slug(texto):
    import unicodedata
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


def _piezas_de(modelos, base):
    """[(Path, color o None)] desde --modelo (ruta o ruta:color) y .zip (se descomprimen: solo los archivos 3D)."""
    import zipfile
    colores = set((yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8")) or {}).get("colores", {}))
    salida = []
    for m in modelos:
        ruta, color = m, None
        if ":" in m and m.rsplit(":", 1)[1] in colores:
            ruta, color = m.rsplit(":", 1)
        ruta = Path(ruta)
        if ruta.suffix.lower() == ".zip":
            tmp = base / ".zip"
            with zipfile.ZipFile(ruta) as z:
                for nombre in sorted(z.namelist()):
                    partes = Path(nombre).parts
                    if (nombre.endswith("/") or Path(nombre).suffix.lower() not in EXT_3D
                            or any(x.startswith((".", "__MACOSX")) for x in partes)):
                        continue
                    destino = tmp / Path(nombre).name
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    destino.write_bytes(z.read(nombre))
                    salida.append((destino, color))
            continue
        if ruta.suffix.lower() not in EXT_3D:
            raise SystemExit(f"formato no soportado: {ruta.suffix} (usar {', '.join(EXT_3D)} o .zip)")
        salida.append((ruta, color))
    if not salida:
        raise SystemExit("no hay archivos 3D en lo que pasaste")
    if len(salida) > 10:
        raise SystemExit(f"{len(salida)} piezas: el máximo es 10 por producto")
    return salida


def diseno(carpeta, modelos, nombre, descripcion="", problema="", colores=None, carga=None):
    """disenos/<carpeta>/ con el o los modelos del dueño e info.yaml (origen dueño, diseño propio).

    Un archivo: modelo.<ext>. Varios (o un .zip): cada pieza con su nombre; primero las del color que elige el
    cliente y después las de color fijo (AMS) como {archivo, color}. preparar.py une las principales en una.
    """
    import shutil
    if isinstance(modelos, (str, Path)):
        modelos = [str(modelos)]
    base = RAIZ / "disenos" / carpeta
    base.mkdir(parents=True, exist_ok=True)
    lista = _piezas_de(modelos, base)
    usados, piezas = set(), []
    for ruta, color in sorted(lista, key=lambda x: x[1] is not None):  # principales primero (orden estable)
        if len(lista) == 1:
            nombre_archivo = "modelo" + ruta.suffix.lower()
        else:
            raiz = slug(ruta.stem) or "pieza"
            nombre_archivo, n = raiz + ruta.suffix.lower(), 2
            while nombre_archivo in usados:
                nombre_archivo, n = f"{raiz}-{n}{ruta.suffix.lower()}", n + 1
        usados.add(nombre_archivo)
        destino = base / nombre_archivo
        if ruta.resolve() != destino.resolve():
            destino.write_bytes(ruta.read_bytes())
        piezas.append({"archivo": nombre_archivo, "color": color} if color else nombre_archivo)
    shutil.rmtree(base / ".zip", ignore_errors=True)
    info = {"nombre": nombre, "descripcion": descripcion, "problema": problema,
            "inspiracion": "Diseño del dueño de GolfCraft3D, cargado desde el panel.",
            "origen": "dueño", "autor": "GolfCraft3D (diseño del dueño)", "licencia": "Diseño propio",
            "piezas": piezas}
    if colores:
        info["colores"] = colores
    if carga:
        info["carga_panel"] = carga
    (base / "info.yaml").write_text(yaml.safe_dump(info, allow_unicode=True, sort_keys=False), encoding="utf-8")
    print(base.relative_to(RAIZ), "·", len(piezas), "pieza(s)")


def pagina(salida=None):
    """Arma herramientas/panel/panel.html (lo que se publica como Artifact) desde la plantilla."""
    import io
    from PIL import Image

    def uri(ruta, ancho, fmt="WEBP"):
        im = Image.open(RAIZ / ruta).convert("RGBA")
        im.thumbnail((ancho, ancho * 2))
        b = io.BytesIO()
        im.save(b, fmt, quality=82)
        return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()

    html = (RAIZ / "herramientas" / "panel" / "panel.plantilla.html").read_text(encoding="utf-8")
    html = (html.replace("__CARPI2__", uri("assets/mascota/recortes/carpi-contento.png", 220))
            .replace("__CARPI__", uri("assets/mascota/recortes/carpi-tranquilo.png", 300))
            .replace("__LOGO__", uri("assets/logo-blanco.png", 96, "PNG")))
    destino = Path(salida) if salida else RAIZ / "herramientas" / "panel" / "panel.html"
    destino.write_text(html, encoding="utf-8")
    print(destino)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("armar")
    a.add_argument("--miniaturas")
    a.add_argument("--hoy")
    r = sub.add_parser("registrar")
    r.add_argument("pares", nargs="+")
    lt = sub.add_parser("lote")
    lt.add_argument("carpeta")
    b = sub.add_parser("bajar")
    b.add_argument("origen")
    b.add_argument("destino")
    d = sub.add_parser("diseno")
    d.add_argument("carpeta")
    d.add_argument("--modelo", required=True, action="append",
                   help="archivo 3D o .zip; repetilo por pieza. Pieza de color fijo (AMS): ruta:color (ej: logo.stl:blanco)")
    d.add_argument("--nombre", required=True)
    d.add_argument("--descripcion", default="")
    d.add_argument("--problema", default="")
    d.add_argument("--colores", default="")
    d.add_argument("--carga")
    pg = sub.add_parser("pagina")
    pg.add_argument("--salida")
    x = ap.parse_args()
    if x.cmd == "armar":
        hoy = date.fromisoformat(x.hoy) if x.hoy else None
        docs, quiero = armar(hoy)
        SALIDA.write_text(json.dumps({"docs": docs, "medios_pedidos": quiero}, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
        faltan = [q for q in quiero if q not in medios()]
        print(f"{SALIDA.relative_to(RAIZ)}: {len(quiero)} medios ({len(faltan)} sin subir)")
        if x.miniaturas:
            n = miniaturas(quiero, x.miniaturas)
            print(f"{len(n)} archivos para subir en {x.miniaturas} (lista en subir.json)")
    elif x.cmd == "pagina":
        pagina(x.salida)
    elif x.cmd == "registrar":
        registrar(x.pares)
    elif x.cmd == "lote":
        lote(x.carpeta)
    elif x.cmd == "bajar":
        bajar(x.origen, x.destino)
    elif x.cmd == "diseno":
        diseno(x.carpeta, x.modelo, x.nombre, x.descripcion, x.problema,
               [c.strip() for c in x.colores.split(",") if c.strip()], x.carga)


if __name__ == "__main__":
    main()
