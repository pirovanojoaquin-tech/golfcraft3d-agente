"""Arma un pedido entero en una sola cama de impresión, como proyecto de Bambu Studio (pedido del dueño, 24/12/2026).

Uso: python -m agente.cama salida.3mf "molde.3mf*4@0.16" "portapelotas.stl*1@0.20/3" regulador-de-altura-de-tee*5

Cada pieza: archivo .stl/.3mf (o el slug de un producto) * cantidad @ altura de capa / paredes. Sin nada: 1 unidad, 0,20 y 2
paredes. Relleno: 15 % gyroid, o el que se pida al final (`@0.20/2%10lightning`, `@0.20/3%100rectilinear`; con lightning la
pieza va casi hueca: 3 capas arriba y 2 abajo). Con `+soportes` al final lleva soportes de árbol (`figura.stl*1@0.20/2+soportes`). De un 3MF con varias piezas se toma la primera; `archivo.3mf#2` toma la segunda. Los ajustes van por pieza, así
no se pierden al elegir otra impresora. Si no entra todo, arma `salida-2.3mf`, `salida-3.3mf`...

Con `+planchado` la cara de arriba sale lisa; con `+borde` lleva un borde
de 3 mm para que no se despegue (piezas largas y finas o paradas). Van en este orden: `+soportes+planchado+borde`.
Si las primeras capas de una pieza salen en el aire (base panzona), la aplana y avisa; si no puede, no arma el archivo.

Todo en un solo archivo con varias placas: `"= 1 BLANCO" pieza pieza "= 2 GRIS" pieza` (se imprimen de a una). En la P2S (AMS)
cada placa puede llevar su rollo: `"= 1 BLANCO #FFFFFF" pieza "= 2 GRIS #8E9089" pieza` (rollo 1 y 2, en ese orden).

`--impresora p2s` (256 x 256, por defecto) o `--impresora a2l` (330 x 320, un solo color: una placa por color, y se cambia
el rollo entre una y otra; `--color "#FFFFFF"` lo muestra en su color). Una pieza más larga que la cama va en diagonal. Las piezas se apoyan como vienen en el archivo: mirar siempre la imagen `salida.png` y la
vista previa de Bambu Studio antes de imprimir. OJO: los modelos con permiso no se pueden publicar; la salida va a la
bóveda privada (`Modelos con permiso/Pedidos/`) o a una carpeta fuera de este repo."""
import argparse
import io
import json
import re
import sys
import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
MARGEN, AIRE = 7, 7                      # mm; AIRE: lugar entre piezas (entra el borde automático)
# ancho, fondo, esquina de adelante a la izquierda donde purga la boquilla, plantilla de Bambu Studio
IMPRESORAS = {"p2s": (256, 256, (20, 30), "bambu-p2s-0.20.json"),
              "a2l": (330, 320, (0, 0), "bambu-a2l-0.20.json")}      # perfiles oficiales, PLA genérico
ANCHO, FONDO, ESQUINA, PLANTILLA = IMPRESORAS["p2s"]
ROLLOS = ["#161616"]                     # color de cada rollo (#RRGGBB), en el orden del AMS
ITEM = re.compile(r"^(?P<que>.+?)(?:#(?P<n>\d+))?(?:\*(?P<cant>\d+))?(?:@(?P<capa>0?\.\d+)(?:/(?P<paredes>\d))?(?:%(?P<relleno>\d+)(?P<dibujo>[a-z]+)?)?)?(?P<soportes>\+soportes)?(?P<planchado>\+planchado)?(?P<borde>\+borde)?$")
CONTENIDO = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
             '<Default Extension="png" ContentType="image/png"/></Types>')
RELS = '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{}</Relationships>'
NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" unit="millimeter" xml:lang="en-US" requiredextensions="p"')
MODELO_3D = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"


def leer(texto):
    m = ITEM.match(texto)
    cant = int(m["cant"] or 1)
    if cant < 1:
        raise SystemExit(f"Cantidad inválida en {texto}")
    return m["que"], int(m["n"] or 1), cant, float(m["capa"] or 0.2), int(m["paredes"] or 2), int(m["relleno"] or 15), m["dibujo"] or "gyroid", bool(m["soportes"]), bool(m["planchado"]), bool(m["borde"])


def mallas(que, n):
    """[(nombre, malla)] apoyadas en z = 0 y centradas."""
    import trimesh
    ruta = Path(que)
    if ruta.suffix.lower() in (".stl", ".3mf"):
        rutas = [(ruta.stem, ruta)]
    else:
        import yaml
        from . import renders
        info = yaml.safe_load((RAIZ / "productos" / que / "info.yaml").read_text(encoding="utf-8"))
        if len(info["piezas"]) == 1:
            rutas = [(info["nombre"], renders.stl_del_producto(info))]
        else:
            rutas = [(f"{info['nombre']} - {Path(p['archivo']).stem}", RAIZ / p["ruta"]) for p in info["piezas"]]
    salida = []
    for nombre, r in rutas:
        m = trimesh.load(str(r))
        if isinstance(m, trimesh.Scene):
            nodo = sorted(m.graph.nodes_geometry, key=str)[n - 1]
            giro, geo = m.graph[nodo]
            m = m.geometry[geo].copy()
            m.apply_transform(giro)
        m.merge_vertices()
        c = m.bounds.mean(axis=0)
        m.apply_translation([-c[0], -c[1], -m.bounds[0][2]])
        if not m.is_watertight:
            print(f"AVISO: {nombre} tiene la malla abierta; revisala en Bambu Studio", file=sys.stderr)
        salida.append((nombre, m))
    return salida


def contorno(m, z):
    """Contorno de afuera de la pieza a la altura z (sin contar huecos ni grabados)."""
    import trimesh
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    alto = m.vertices[:, 2][m.faces]
    cerca = m.faces[(alto.min(axis=1) <= z + 0.01) & (alto.max(axis=1) >= z - 0.01)]
    s = trimesh.Trimesh(m.vertices, cerca, process=False).section(plane_origin=[0, 0, z + 1e-4], plane_normal=[0, 0, 1])
    if s is None:
        return Polygon()
    return unary_union([Polygon(p.exterior).buffer(0) for p in s.to_2D(to_2D=np.eye(4))[0].polygons_full])


def en_el_aire(m, capa=0.2):
    """mm2 de las capas 2 a 5 que salen más de 1 mm para afuera de la de abajo: eso se imprime en el aire."""
    c = [contorno(m, capa * (i + 0.5)) for i in range(5)]
    return max(b.difference(a.buffer(1)).area for a, b in zip(c, c[1:]))


def aplanar(m, nombre, capa=0.2):
    """Una base apenas panzona (décimas de mm) apoya solo en el medio y arruina la impresión: se aplana sin tocar el resto."""
    import trimesh
    aire = en_el_aire(m, capa)
    if aire < 20:
        return m
    mejor = None
    for h in np.arange(0.1, 0.85, 0.05):
        v = m.vertices.copy()
        v[v[:, 2] < h, 2] = 0
        n = trimesh.Trimesh(v, m.faces, process=False)
        n.update_faces(n.nondegenerate_faces())
        n.remove_unreferenced_vertices()
        base, arriba = contorno(n, capa / 2), contorno(n, 1.5)
        if en_el_aire(n, capa) < 20 and base.area > 0.97 * arriba.area and n.is_watertight == m.is_watertight:
            mejor = mejor or (n, h)
            if base.area > 0.999 * arriba.area:       # plana hasta el borde
                mejor = (n, h)
                break
    if mejor:
        print(f"BASE APLANADA: {nombre} dejaba {aire:.0f} mm2 en el aire en las primeras capas; se bajaron a 0 los puntos hasta {mejor[1]:.2f} mm")
        return mejor[0]
    raise SystemExit(f"{nombre}: {aire:.0f} mm2 de las primeras capas quedan en el aire y no es una base casi plana. "
                     "Corregí el modelo (base plana o girarlo) antes de armar el archivo.")


def huella(m, giro=0):
    """Sombra de la pieza sobre la cama (matriz de 1 mm) y la esquina de abajo a la izquierda."""
    from PIL import Image, ImageDraw
    a = np.radians(giro)
    v = m.vertices[:, :2] @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    mn = v.min(axis=0)
    ancho, alto = np.ceil(v.max(axis=0) - mn).astype(int) + 1
    im = Image.new("1", (int(ancho), int(alto)))
    d = ImageDraw.Draw(im)
    for t in (v - mn)[m.faces]:
        d.polygon([tuple(p) for p in t], fill=1, outline=1)
    return np.array(im), mn


def engordar(h, r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    bola = x * x + y * y <= r * r
    g = np.pad(h, r)
    salida = np.zeros_like(g)
    for dy, dx in zip(*np.nonzero(bola)):
        salida |= np.roll(np.roll(g, dy - r, 0), dx - r, 1)
    return salida


def lugar(ocupado, h, diagonal=False):
    """Primer lugar libre, de atrás hacia adelante y de izquierda a derecha (diagonal: desde la esquina de atrás a la derecha)."""
    H, W = ocupado.shape
    if h.shape[0] > H or h.shape[1] > W:
        return None
    choque = np.fft.irfft2(np.fft.rfft2(ocupado, (H, W)) * np.conj(np.fft.rfft2(h, (H, W))), (H, W))
    libre = choque[:H - h.shape[0] + 1, :W - h.shape[1] + 1] < 0.5
    ys, xs = np.nonzero(libre)
    if not len(ys):
        return None
    k = np.argmax(xs + ys - 0.01 * abs(xs - ys)) if diagonal else np.lexsort((xs, -(ys + h.shape[0])))[0]
    return int(xs[k]), int(ys[k])


def cama_vacia():
    o = np.ones((FONDO, ANCHO), bool)
    o[MARGEN:FONDO - MARGEN, MARGEN:ANCHO - MARGEN] = False
    o[:ESQUINA[1], :ESQUINA[0]] = True
    return o


def acomodar(piezas):
    """piezas: [(id, malla)], una por unidad. Devuelve una lista de camas: [(id, x, y, giro)]."""
    formas = {}
    for k, m in piezas:
        if k not in formas:
            larga = max(m.extents[:2]) > max(ANCHO, FONDO) - 2 * MARGEN
            formas[k] = [(g, *huella(m, g)) for g in ((135,) if larga else (0, 90))]     # más larga que la cama: en diagonal
    orden = sorted(piezas, key=lambda p: -max(formas[p[0]][0][1].shape) * 1000 - formas[p[0]][0][1].sum())
    camas = []
    for k, _ in orden:
        for vuelta in range(2):
            puesto = None
            for ocupado, puestos in camas:
                opciones = []
                for g, h, mn in formas[k]:
                    if (p := lugar(ocupado, h, g % 90 != 0)):
                        opciones.append((-(p[1]), p[0], g, h, mn, p))   # la que deja más lugar adelante
                if opciones:
                    _, _, g, h, mn, (x, y) = min(opciones, key=lambda o: o[:3])
                    gorda = engordar(h, AIRE)
                    y0, x0 = y - AIRE, x - AIRE
                    ys, xs = np.nonzero(gorda)
                    ys, xs = ys + y0, xs + x0
                    ok = (ys >= 0) & (xs >= 0) & (ys < FONDO) & (xs < ANCHO)
                    ocupado[ys[ok], xs[ok]] = True
                    puesto = (k, x - mn[0], y - mn[1], g)
                    puestos.append(puesto)
                    break
            if puesto:
                break
            if vuelta:
                raise SystemExit(f"La pieza {k} no entra en una cama de {ANCHO} x {FONDO} mm")
            camas.append((cama_vacia(), []))
    if ESQUINA == (0, 0):                # cama sin zona prohibida: el grupo va al centro, donde calienta más parejo
        for _, puestos in camas:
            cajas = []
            for k, x, y, g in puestos:
                h, mn = next((h, mn) for gg, h, mn in formas[k] if gg == g)
                cajas.append((x + mn[0], y + mn[1], x + mn[0] + h.shape[1], y + mn[1] + h.shape[0]))
            c = np.array(cajas)
            dx, dy = ANCHO / 2 - (c[:, 0].min() + c[:, 2].max()) / 2, FONDO / 2 - (c[:, 1].min() + c[:, 3].max()) / 2
            puestos[:] = [(k, x + dx, y + dy, g) for k, x, y, g in puestos]
    return [p for _, p in camas]


def dibujo(puestos, datos):
    from PIL import Image, ImageDraw
    e = 4
    im = Image.new("RGB", (ANCHO * e, FONDO * e), "white")
    d = ImageDraw.Draw(im)
    for k, x, y, g in puestos:
        h, mn = huella(datos[k]["malla"], g)
        capa = Image.fromarray(np.flipud(h)).resize((h.shape[1] * e, h.shape[0] * e))
        im.paste("#333333", (round((x + mn[0]) * e), round((FONDO - y - mn[1] - h.shape[0]) * e)), capa.convert("L"))
    d.rectangle((0, 0, ANCHO * e - 1, FONDO * e - 1), outline="black", width=3)
    return im


def ajustes_generales():
    """Ajustes del proyecto con un filamento por rollo. `_por_rollo` (plantilla): claves que se repiten por cada uno, en el
    formato de PresetBundle.cpp de Bambu Studio (las variantes de pico seguidas y filament_self_index diciendo de qué rollo son)."""
    d = json.loads((RAIZ / "agente/plantillas" / PLANTILLA).read_text(encoding="utf-8"))
    claves, n = d.pop("_por_rollo", []), len(ROLLOS)
    if n > 1 and not claves:
        raise SystemExit("Esta impresora usa un solo rollo: una placa por color, sin colores distintos en el archivo")
    if n > 1:
        variantes = len(d["filament_self_index"])
        for k in claves:
            d[k] = d[k] * n
        d["filament_self_index"] = [str(i + 1) for i in range(n) for _ in range(variantes)]
        d["flush_volumes_matrix"] = ["0" if i == j else "280" for i in range(n) for j in range(n)]
        d["flush_volumes_vector"] = ["140"] * (2 * n)
        d["different_settings_to_system"] = d["inherits_group"] = [""] * (n + 2)
    d["filament_colour"] = list(ROLLOS)
    return json.dumps(d, indent=1, ensure_ascii=False)


def corrida(n, total):
    """Dónde pone Bambu Studio la placa n: en cuadrícula, con un 20 % de aire, hacia la derecha y hacia adelante."""
    columnas = int(np.ceil(np.sqrt(total)))
    return n % columnas * ANCHO * 1.2, -(n // columnas) * FONDO * 1.2


def guardar(salida, placas, datos):
    """Proyecto de Bambu Studio con los ajustes de cada pieza. placas: [(nombre, puestos)], una al lado de la otra."""
    def u():
        return str(uuid.uuid4())
    objetos, armado, ajustes, montaje, rels, ident = [], [], [], [], [], 100
    copias = [[] for _ in placas]
    ims = [dibujo(p, datos) for _, p in placas]
    todos = [(p, n) for n, (_, puestos) in enumerate(placas) for p in puestos]
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        for i, k in enumerate(dict.fromkeys(p[0] for p, _ in todos)):
            dato, malla_id, obj_id = datos[k], 2 * i + 1, 2 * i + 2
            m, medio, nombre = dato["malla"], dato["malla"].extents[2] / 2, escape(dato["nombre"], {'"': "&quot;"})
            ruta = f"/3D/Objects/object_{i + 1}.model"
            v = "".join('<vertex x="%.5f" y="%.5f" z="%.5f"/>' % (a, b, c - medio) for a, b, c in m.vertices)
            t = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in m.faces)
            z.writestr(ruta[1:], f'<?xml version="1.0" encoding="UTF-8"?>\n<model {NS}><metadata name="BambuStudio:3mfVersion">1'
                                 f'</metadata><resources><object id="{malla_id}" p:UUID="{u()}" type="model"><mesh><vertices>{v}'
                                 f'</vertices><triangles>{t}</triangles></mesh></object></resources><build/></model>')
            rels.append(f'<Relationship Target="{ruta}" Id="rel-{i + 1}" Type="{MODELO_3D}"/>')
            objetos.append(f'<object id="{obj_id}" p:UUID="{u()}" type="model"><components><component p:path="{ruta}" '
                           f'objectid="{malla_id}" p:UUID="{u()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
            claves = dict(name=nombre, extruder=dato["rollo"], layer_height=dato["capa"], wall_loops=dato["paredes"],
                          sparse_infill_density=f"{dato['relleno']}%", sparse_infill_pattern={"rectilinear": "zig-zag"}.get(dato["dibujo"], dato["dibujo"]), enable_support=0)
            if dato.get("soportes"):
                claves.update(enable_support=1, support_type="tree(auto)", support_threshold_angle=30, support_on_build_plate_only=0)
            if dato.get("planchado"):
                claves.update(ironing_type="top")
            if dato.get("borde"):
                claves.update(brim_type="outer_only", brim_width=3, brim_object_gap=0.1)
            if dato["dibujo"] == "lightning":
                claves.update(top_shell_layers=3, bottom_shell_layers=2)
            ajustes.append(f'<object id="{obj_id}">' + "".join(f'<metadata key="{a}" value="{b}"/>' for a, b in claves.items())
                           + f'<metadata face_count="{len(m.faces)}"/><part id="{malla_id}" subtype="normal_part"><metadata key="name" '
                           f'value="{nombre}"/><metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/><mesh_stat face_count='
                           f'"{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" '
                           'backwards_edges="0"/></part></object>')
            for j, ((_, x, y, g), n) in enumerate(t for t in todos if t[0][0] == k):
                ident += 20
                co, se = np.cos(np.radians(g)), np.sin(np.radians(g))
                giro = f"{co:.6f} {se:.6f} 0 {-se:.6f} {co:.6f} 0" if g % 90 else "0 1 0 -1 0 0" if g else "1 0 0 0 1 0"
                donde = f"{giro} 0 0 1 {x + corrida(n, len(placas))[0]:.3f} {y + corrida(n, len(placas))[1]:.3f} {medio:.5f}"
                armado.append(f'<item objectid="{obj_id}" p:UUID="{u()}" transform="{donde}" printable="1"/>')
                copias[n].append(f'<model_instance><metadata key="object_id" value="{obj_id}"/><metadata key="instance_id" value="{j}"/>'
                              f'<metadata key="identify_id" value="{ident}"/></model_instance>')
                montaje.append(f'<assemble_item object_id="{obj_id}" instance_id="{j}" transform="{donde}" offset="0 0 0"/>')
        z.writestr("3D/3dmodel.model", f'<?xml version="1.0" encoding="UTF-8"?>\n<model {NS}><metadata name="Application">'
                   'BambuStudio-02.00.00.95</metadata><metadata name="BambuStudio:3mfVersion">1</metadata><metadata name="Title">'
                   f'Pedido</metadata><resources>{"".join(objetos)}</resources><build p:UUID="{u()}">{"".join(armado)}</build></model>')
        z.writestr("3D/_rels/3dmodel.model.rels", RELS.format("".join(rels)))
        z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?>\n<config>' + "".join(ajustes)
                   + "".join(f'<plate><metadata key="plater_id" value="{n + 1}"/><metadata key="plater_name" value="{escape(nombre)}"/>'
                             '<metadata key="locked" value="false"/><metadata key="thumbnail_file" value="Metadata/plate_'
                             f'{n + 1}.png"/>{"".join(copias[n])}</plate>' for n, (nombre, _) in enumerate(placas)) + "<assemble>"
                   + "".join(montaje) + "</assemble></config>")
        z.writestr("Metadata/project_settings.config", ajustes_generales())
        z.writestr("[Content_Types].xml", CONTENIDO)
        for n, im in enumerate(ims):
            chica = io.BytesIO()
            im.resize((512, 512)).save(chica, "PNG")
            z.writestr(f"Metadata/plate_{n + 1}.png", chica.getvalue())
        z.writestr("_rels/.rels", RELS.format(
            f'<Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="{MODELO_3D}"/><Relationship Target="/Metadata/plate_1.png" '
            'Id="rel-2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail"/>'))
    for n, im in enumerate(ims):
        im.save(Path(salida).with_suffix(".png" if not n else f".{n + 1}.png"))


def controlar(salida, cantidad, total=1):
    """Relee el 3MF: todas las piezas, dentro de la cama, apoyadas y sin tocarse."""
    import trimesh
    s = trimesh.load(str(salida))
    ocupado = np.zeros((total, FONDO + 2, ANCHO + 2), int)
    nodos = list(s.graph.nodes_geometry)
    assert len(nodos) == cantidad, f"quedaron {len(nodos)} piezas de {cantidad}"
    for n in nodos:
        T, g = s.graph[n]
        m = s.geometry[g].copy()
        m.apply_transform(T)
        k = min(range(total), key=lambda k: np.hypot(*(m.bounds.mean(axis=0)[:2] - corrida(k, total) - np.array([ANCHO, FONDO]) / 2)))
        m.apply_translation([-corrida(k, total)[0], -corrida(k, total)[1], 0])
        assert abs(m.bounds[0][2]) < 0.01, "una pieza no apoya en la cama"
        assert en_el_aire(m) < 20, "una pieza tiene las primeras capas en el aire"
        assert (m.bounds[0][:2] >= MARGEN - 1).all() and (m.bounds[1][:2] <= np.array([ANCHO, FONDO]) - MARGEN + 1).all(), "una pieza se sale de la cama"
        h, mn = huella(m)
        x, y = np.floor(mn).astype(int)
        ocupado[k, y:y + h.shape[0], x:x + h.shape[1]] += h
    assert ocupado.max() <= 1, "hay piezas encimadas"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("salida", type=Path)
    ap.add_argument("piezas", nargs="+")
    ap.add_argument("--impresora", choices=IMPRESORAS, default="p2s")
    ap.add_argument("--color", default="#161616", help="color del rollo, #RRGGBB; por placa: \"= 1 BLANCO #FFFFFF\"")
    a = ap.parse_args()
    global ANCHO, FONDO, ESQUINA, PLANTILLA
    ANCHO, FONDO, ESQUINA, PLANTILLA = IMPRESORAS[a.impresora]
    ROLLOS[:] = []
    datos, grupos, color = {}, [("Pedido", [])], a.color
    for texto in a.piezas:
        if texto.startswith("="):                     # "= 1 BLANCO": las piezas que siguen van en otra placa del mismo archivo
            nombre, _, propio = texto.lstrip("= ").partition("#")
            color = f"#{propio}" if propio else a.color
            grupos.append((nombre.strip(), []))
            continue
        if color not in ROLLOS:
            ROLLOS.append(color)
        que, n, cant, capa, paredes, relleno, trama, soportes, planchado, borde = leer(texto)
        for nombre, m in mallas(que, n):
            m = aplanar(m, nombre, capa)
            k = f"{len(datos) + 1}. {nombre}"
            datos[k] = dict(nombre=nombre, malla=m, capa=capa, paredes=paredes, relleno=relleno, dibujo=trama,
                            soportes=soportes, planchado=planchado, borde=borde, rollo=ROLLOS.index(color) + 1)
            grupos[-1][1].extend([(k, m)] * cant)
    placas = []
    for nombre, unidades in grupos:
        camas = acomodar(unidades)
        placas += [(nombre if len(camas) == 1 else f"{nombre} ({i + 1})", c) for i, c in enumerate(camas)]
    juntas = len(grupos) > 1
    for i, tanda in enumerate([placas] if juntas else [[p] for p in placas]):
        s = a.salida if not i else a.salida.with_stem(f"{a.salida.stem}-{i + 1}")
        guardar(s, tanda, datos)
        controlar(s, sum(len(p) for _, p in tanda), len(tanda))
        print(f"{s}: {len(tanda)} placa(s)")
        for nombre, puestos in tanda:
            print(f"  {nombre}: {len(puestos)} piezas")
            for k in dict.fromkeys(p[0] for p in puestos):
                print(f"   {sum(p[0] == k for p in puestos)} x {datos[k]['nombre']} (capa {datos[k]['capa']}, {datos[k]['paredes']} paredes, relleno {datos[k]['relleno']} % {datos[k]['dibujo']})")


if __name__ == "__main__":
    main()
