"""Plantas, luces (HDRI) y maderas reales de Poly Haven (CC0: uso libre, sin crédito obligatorio) para la escena
"real" de escenas.py. Se bajan una vez a `descargas/polyhaven/` (ignorado por git) antes de abrir Blender."""
import json
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "descargas" / "polyhaven"


def _leer(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "render-script"})
    return urllib.request.urlopen(pedido, timeout=120).read()


def _bajar(url, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not destino.exists():
        parcial = destino.with_name(destino.name + ".parcial")
        parcial.write_bytes(_leer(url))
        parcial.replace(destino)


def bajar(tipo, nombre):
    """tipo: hdri | modelo | textura. Devuelve la carpeta del asset."""
    if not nombre.replace("_", "").isalnum():
        raise ValueError(f"nombre de asset inválido: {nombre}")
    carpeta = BASE / nombre
    if (carpeta / "listo").exists():
        return carpeta
    archivos = json.loads(_leer(f"https://api.polyhaven.com/files/{nombre}"))
    if tipo == "hdri":
        _bajar(archivos["hdri"]["4k"]["hdr"]["url"], carpeta / f"{nombre}.hdr")
    elif tipo == "modelo":
        f = archivos["gltf"]["2k"]["gltf"]
        _bajar(f["url"], carpeta / f"{nombre}.gltf")
        for ruta, v in f["include"].items():
            if ".." in ruta or ruta.startswith("/"):
                raise ValueError(f"ruta rara en {nombre}: {ruta}")
            _bajar(v["url"], carpeta / ruta)
    else:
        for mapa, clave in (("color", "Diffuse"), ("rugosidad", "Rough"), ("normal", "nor_gl")):
            _bajar(archivos[clave]["2k"]["jpg"]["url"], carpeta / f"{mapa}.jpg")
    (carpeta / "listo").touch()
    return carpeta


def preparar(params):
    """Baja todo lo que pide una toma de la escena "real"."""
    bajar("hdri", params.get("hdri", "limpopo_golf_course"))
    if params.get("madera"):
        bajar("textura", params["madera"])
    for p in params.get("props") or []:
        if p["tipo"] == "planta_real":
            bajar("modelo", p.get("modelo", "potted_plant_04"))
