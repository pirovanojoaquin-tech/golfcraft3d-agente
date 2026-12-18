"""Modelos 3D livianos (GLB) para la web: el producto real, que gira, se pinta y se ve en realidad aumentada.

Uso:
    python -m agente.modelos3d                 # todos los productos con diseño propio (salta los que ya están al día)
    python -m agente.modelos3d <slug> [--forzar]

Para cada producto con `piezas` (diseños propios de `disenos/`) junta las piezas en un solo GLB
`productos/<slug>/3d/modelo.glb`:
- la pieza principal usa el material `cuerpo` (la web lo pinta con los puntitos de color);
- las piezas AMS con `color:` fijo usan el material `fijo-<color>` (no cambian al pintar);
- las piezas `foto: true` (pelotas, palos de muestra) van como `muestra-<color>`: dan escala, la web aclara
  que no vienen incluidas.
Medidas en metros (el STL está en mm), eje Y arriba y apoyado en el piso: así la realidad aumentada lo muestra
en tamaño real. Si no hay STL, lo genera con OpenSCAD desde el .scad. Se comprime con Draco
(`npx @gltf-transform/cli`) cuando hay Node; si no, queda el GLB simplificado sin comprimir.
`productos/<slug>/3d/origen.txt` guarda el hash de las piezas para no rehacerlo si no cambió nada.
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml

from .calendario import RAIZ

CONFIG = yaml.safe_load((RAIZ / "config.yaml").read_text(encoding="utf-8"))
CARAS_MAX = 60000          # por pieza: más que esto se simplifica (el celular lo agradece)
GLTF_TRANSFORM = "@gltf-transform/cli@4.1.1"


def _hex(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [255]


def piezas(info):
    """[(ruta_stl, scad o None, rol, color)] de info.yaml > piezas."""
    salida = []
    for i, p in enumerate(info.get("piezas") or []):
        if not isinstance(p, dict) or not p.get("ruta"):
            continue
        stl = RAIZ / p["ruta"]
        scad = stl.with_suffix(".scad")
        color = p.get("color")
        rol = "muestra" if p.get("foto") else ("fijo" if color and i else "cuerpo")
        salida.append((stl, scad if scad.exists() else None, rol, color))
    return salida


def _stl(stl, scad):
    if stl.exists():
        return stl
    if scad and shutil.which("openscad"):
        tmp = Path(tempfile.mkdtemp()) / stl.name
        r = subprocess.run(["openscad", "-o", str(tmp), str(scad)], capture_output=True, text=True,
                           cwd=scad.parent)
        if r.returncode == 0 and tmp.exists():
            return tmp
        print(f"  OpenSCAD falló con {scad.name}: {r.stderr[-300:]}", file=sys.stderr)
    return None


def _simplificar(malla):
    if len(malla.faces) <= CARAS_MAX:
        return malla
    try:
        return malla.simplify_quadric_decimation(face_count=CARAS_MAX)
    except Exception as e:  # sin fast_simplification instalado: queda como está
        print(f"  (no se pudo simplificar: {e})", file=sys.stderr)
        return malla


def _huella(lista):
    h = hashlib.md5()
    for stl, scad, rol, color in lista:
        fuente = stl if stl.exists() else scad
        if fuente:
            h.update(fuente.read_bytes())
        h.update(f"{rol}{color}".encode())
    return h.hexdigest()


def generar(slug, forzar=False):
    import trimesh
    from trimesh.visual.material import PBRMaterial

    carpeta = RAIZ / "productos" / slug
    info = yaml.safe_load((carpeta / "info.yaml").read_text(encoding="utf-8"))
    if info.get("autor_original") or info.get("sin_3d"):
        # Colección Golf (modelos de otros autores con permiso para vender impresiones, 18/12/2026): sin GLB en la
        # web, porque el permiso no cubre redistribuir el archivo. Se muestran fotos y renders.
        return None
    lista = piezas(info)
    if not lista:
        return None
    destino = carpeta / "3d" / "modelo.glb"
    marca = destino.with_name("origen.txt")
    huella = _huella(lista)
    if not forzar and destino.exists() and marca.exists() and marca.read_text().strip() == huella:
        return destino
    colores = CONFIG["colores"]
    principal = next(iter(info.get("colores_png") or info.get("colores") or ["verde"]))
    escena = trimesh.Scene()
    for n, (stl, scad, rol, color) in enumerate(lista):
        ruta = _stl(stl, scad)
        if not ruta:
            print(f"  {slug}: falta {stl.name}, se omite", file=sys.stderr)
            if rol == "cuerpo":
                return None
            continue
        malla = trimesh.load(ruta, force="mesh")
        malla.merge_vertices()
        malla = _simplificar(malla)
        nombre_color = principal if rol == "cuerpo" else (color or "blanco")
        material = PBRMaterial(name="cuerpo" if rol == "cuerpo" else f"{rol}-{nombre_color}",
                               baseColorFactor=_hex(colores.get(nombre_color, "#F2F2F2")),
                               metallicFactor=0.0, roughnessFactor=0.55 if rol != "muestra" else 0.4)
        malla.visual = trimesh.visual.TextureVisuals(material=material)
        escena.add_geometry(malla, node_name=f"{rol}-{n}", geom_name=f"{rol}-{n}")
    if not escena.geometry:
        return None
    # mm -> m, Z arriba -> Y arriba, centrado y apoyado en el piso
    escena.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
    escena.apply_transform(trimesh.transformations.scale_matrix(0.001))
    (x0, y0, z0), (x1, y1, z1) = escena.bounds
    escena.apply_translation([-(x0 + x1) / 2, -y0, -(z0 + z1) / 2])
    destino.parent.mkdir(parents=True, exist_ok=True)
    crudo = destino.with_name("crudo.glb")
    escena.export(crudo)
    if shutil.which("npx"):
        r = subprocess.run(["npx", "--yes", GLTF_TRANSFORM, "optimize", str(crudo), str(destino),
                            "--compress", "draco", "--texture-compress", "false", "--simplify", "false",
                            "--instance", "false", "--join", "false", "--flatten", "false", "--palette", "false"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  {slug}: sin Draco ({r.stderr[-200:]})", file=sys.stderr)
            shutil.move(crudo, destino)
    else:
        shutil.move(crudo, destino)
    crudo.unlink(missing_ok=True)
    marca.write_text(huella + "\n")
    print(f"{slug}: {destino.relative_to(RAIZ)} ({destino.stat().st_size // 1024} KB)")
    return destino


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    slugs = [a.slug] if a.slug else sorted(p.parent.name for p in (RAIZ / "productos").glob("*/info.yaml")
                                            if not p.parent.name.startswith("_"))
    for s in slugs:
        try:
            generar(s, a.forzar)
        except Exception as e:
            print(f"{s}: no se pudo armar el 3D ({e})", file=sys.stderr)


if __name__ == "__main__":
    main()
