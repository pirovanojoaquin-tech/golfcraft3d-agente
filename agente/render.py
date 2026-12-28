"""Render de estudio de un modelo 3D (STL/3MF/OBJ) con Blender, gratis y sin IA.

Uso (lo llama agente/fotos.py, no hace falta usarlo a mano):
    blender -b -P agente/render.py -- modelo.stl salida.png --color "#E5262B" \
        [--angulo 35] [--giro 30] [--fondo "#F4F1EA"] [--tam 1080] [--alto 1350] [--muestras 96]
"""
import argparse
import math
import sys

import bpy
from mathutils import Matrix, Vector


def hex_a_lineal(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb] + [1.0]


def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("modelo")
    ap.add_argument("salida")
    ap.add_argument("--color", default="#016040")
    ap.add_argument("--fondo", default="#F4F1EA")
    ap.add_argument("--angulo", type=float, default=32, help="elevación de la cámara en grados")
    ap.add_argument("--giro", type=float, default=35, help="rotación alrededor del modelo en grados")
    ap.add_argument("--tam", type=int, default=1080, help="ancho en píxeles")
    ap.add_argument("--alto", type=int, help="alto en píxeles (por defecto, cuadrado)")
    ap.add_argument("--muestras", type=int, default=96)
    ap.add_argument("--transparente", action="store_true",
                    help="PNG sin fondo (solo producto + sombra) para montar sobre fondos de marca")
    ap.add_argument("--pelota", action="store_true", help="agrega una pelota de golf a escala real al lado")
    ap.add_argument("--pelota-en", help="agrega la pelota con el centro en x,y,z (mm del modelo); varias, separadas con ;. Para que la portada de "
                    "fondo blanco muestre el uso, ej. la pelota apoyada arriba del tee")
    ap.add_argument("--acentos", default="",
                    help="piezas de otro color (AMS), 'ruta.stl|#hex;ruta2.stl|#hex': se suman al modelo principal")
    ap.add_argument("--escena", help="escena en uso de agente/escenas.py (ej: gorra)")
    ap.add_argument("--escena-params", default="{}", help="parámetros de la escena en JSON")
    ap.add_argument("--margen", type=float, help="aire alrededor de lo encuadrado (1 = justo)")
    ap.add_argument("--cuadros", type=int, default=0,
                    help="reel: renderiza N cuadros con el producto dando una vuelta (salida_000.png, ...)")
    ap.add_argument("--sin-piso", action="store_true", help="sin piso (para montar sobre una foto)")
    ap.add_argument("--solo-revisar", action="store_true",
                    help="arma la escena, controla choques producto/utilería (escenas.revisar_choques) y sale sin renderizar")
    ap.add_argument("--luz-relativa", action="store_true",
                    help="las luces giran con la cámara (misma iluminación que la vista normal, desde cualquier giro)")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return ap.parse_args(argv)


MAX_CARAS = 400_000


def importar(ruta):
    ext = ruta.lower().rsplit(".", 1)[-1]
    antes = set(bpy.data.objects)
    if ext == "stl":
        try:
            bpy.ops.wm.stl_import(filepath=ruta)
        except AttributeError:
            bpy.ops.import_mesh.stl(filepath=ruta)
    elif ext == "obj":
        bpy.ops.wm.obj_import(filepath=ruta)
    elif ext == "3mf":
        bpy.ops.import_mesh.threemf(filepath=ruta)
    else:
        raise SystemExit(f"Formato no soportado: {ext}")
    objs = [o for o in bpy.data.objects if o not in antes and o.type == "MESH"]
    if not objs:
        raise SystemExit("El archivo no tiene mallas")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    # mallas muy pesadas (texturas tejidas, escaneos): se simplifican para que el render no tarde horas;
    # a 400 mil triángulos no se nota la diferencia en una foto
    caras = len(obj.data.polygons)
    if caras > MAX_CARAS:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        mod = obj.modifiers.new("simplificar", "DECIMATE")
        mod.ratio = MAX_CARAS / caras
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj


def normalizar(obj):
    """Centra el modelo, lo apoya en el piso y lo escala a ~1 unidad (modificando la malla)."""
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    obj.data.transform(obj.matrix_world)
    obj.matrix_world = Matrix.Identity(4)
    pts = [v.co for v in obj.data.vertices]
    mins = Vector([min(p[i] for p in pts) for i in range(3)])
    maxs = Vector([max(p[i] for p in pts) for i in range(3)])
    escala = 1.0 / max(maxs - mins)
    centro = Vector(((mins.x + maxs.x) / 2, (mins.y + maxs.y) / 2, mins.z))
    obj.data.transform(Matrix.Scale(escala, 4) @ Matrix.Translation(-centro))
    obj["escala"] = escala
    obj.data.update()
    bpy.context.view_layer.update()
    obj.data.shade_smooth()
    # las aristas de más de 35° quedan filosas; si esto no corre, las caras planas salen "infladas" (22/12/2026)
    if hasattr(obj.data, "use_auto_smooth"):        # Blender hasta 4.0
        obj.data.use_auto_smooth = True
        obj.data.auto_smooth_angle = math.radians(35)
    elif hasattr(obj.data, "set_sharp_from_angle"):  # Blender 4.1 en adelante
        obj.data.set_sharp_from_angle(angle=math.radians(35))
    else:
        raise SystemExit("Este Blender no permite marcar aristas filosas: el producto saldría deformado")
    # las caras grandes mandan sobre los redondeos chicos: un plano se ve plano aunque termine en un borde redondeado
    mod = obj.modifiers.new("Normales", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    controlar_sombreado(obj)


def _caras_torcidas(obj, grados):
    """(caras cuyas normales de dibujo se apartan más de `grados` de la cara real, áreas) del objeto ya sombreado."""
    import numpy as np
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    n, caras = len(me.loops), len(me.polygons)
    esquinas = np.empty(n * 3, dtype=np.float32)
    if not hasattr(me, "calc_normals_split"):   # Blender 4.1 en adelante
        me.corner_normals.foreach_get("vector", esquinas)
    else:
        me.calc_normals_split()
        me.loops.foreach_get("normal", esquinas)
    normales, areas, lados = np.empty(caras * 3, np.float32), np.empty(caras, np.float32), np.empty(caras, np.int32)
    me.polygons.foreach_get("normal", normales)
    me.polygons.foreach_get("area", areas)
    me.polygons.foreach_get("loop_total", lados)
    cara = np.repeat(np.arange(caras), lados)
    torcidas = (esquinas.reshape(-1, 3) * normales.reshape(-1, 3)[cara]).sum(axis=1) < math.cos(math.radians(grados))
    mal = np.zeros(caras, bool)
    mal[cara[torcidas]] = True
    ev.to_mesh_clear()
    return mal, areas


def controlar_sombreado(obj, maximo=0.02):
    """Barrera contra productos deformados (22/12/2026): si las normales de las caras se tuercen, el render muestra
    planos abombados y aristas derretidas aunque la malla esté bien. Primero endereza las caras sueltas que quedaron
    torcidas (donde una arista filosa muere en una zona curva); si igual queda parte torcida, corta antes de la foto."""
    for _ in range(3):
        mal, _areas = _caras_torcidas(obj, 30)
        if not mal.any():
            break
        me = obj.data
        for k in mal.nonzero()[0]:
            for li in me.polygons[int(k)].loop_indices:
                me.edges[me.loops[li].edge_index].use_edge_sharp = True
        me.update()
    mal, areas = _caras_torcidas(obj, 45)
    parte = float(areas[mal].sum() / max(areas.sum(), 1e-12))
    print(f"SOMBREADO torcido={parte:.2%}")
    if parte > maximo:
        print(f"DEFORMADO: {parte:.0%} de la superficie tiene las normales torcidas; el producto saldría inflado")
        sys.exit(4)


def es_claro(color):
    r, g, b, _ = hex_a_lineal(color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.45


def material_metal(obj):
    """Metal cromado de verdad, para las piezas compradas que vienen con el producto."""
    m = bpy.data.materials.new("Metal")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal("#C9CDD2")
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = 0.2
    obj.data.materials.clear()
    obj.data.materials.append(m)
    for cara in obj.data.polygons:
        cara.use_smooth = True


def material_pla(obj, color):
    m = bpy.data.materials.new("PLA")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    # el PLA blanco real refleja ~75 %: limitarlo evita que se "queme" en la foto
    base = hex_a_lineal(color)
    tope = max(base[:3])
    if tope > 0.72:
        base = [c * 0.72 / tope for c in base[:3]] + [1.0]
    p.inputs["Base Color"].default_value = base
    p.inputs["Roughness"].default_value = 0.42
    if "Specular IOR Level" in p.inputs:
        p.inputs["Specular IOR Level"].default_value = 0.45
    obj.data.materials.clear()
    obj.data.materials.append(m)


def pelota_de_golf(obj, en=None):
    """Pelota de golf real (Ø 42,67 mm, ~330 hoyuelos tallados en la malla), al costado del producto o con el centro en `en`."""
    from mathutils.kdtree import KDTree
    r = 42.67 / 2 * obj["escala"]
    lugar = en or (obj.dimensions.x / 2 + r * 1.7, obj.dimensions.y * 0.25, r)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=7, radius=1, location=lugar)
    bola = bpy.context.active_object
    malla = bola.data
    # centros de los hoyuelos repartidos parejo (espiral de Fibonacci)
    total = 332
    arbol = KDTree(total)
    for k in range(total):
        fi = math.acos(1 - 2 * (k + 0.5) / total)
        th = math.pi * (1 + 5 ** 0.5) * (k + 0.5)
        arbol.insert((math.cos(th) * math.sin(fi), math.sin(th) * math.sin(fi), math.cos(fi)), k)
    arbol.balance()
    radio_h, prof = 0.092, 0.014  # radio angular del hoyuelo y profundidad (relativa al radio)
    for vert in malla.vertices:
        d = vert.co.normalized()
        _, _, dist = arbol.find(d)
        ang = 2 * math.asin(min(1.0, dist / 2))
        hundido = prof * (1 - (ang / radio_h) ** 2) if ang < radio_h else 0
        vert.co = d * r * (1 - hundido)
    malla.update()
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("Pelota")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.82, 0.82, 0.8, 1)
    p.inputs["Roughness"].default_value = 0.28
    for nombre, valor in (("Coat Weight", 0.6), ("Coat Roughness", 0.08), ("Clearcoat", 0.6)):
        if nombre in p.inputs:
            p.inputs[nombre].default_value = valor
    malla.materials.append(m)
    return bola


def escenario(fondo, transparente=False):
    # Piso curvo tipo estudio (sin horizonte visible)
    bpy.ops.mesh.primitive_plane_add(size=60 if transparente else 20, location=(0, 0, 0))
    piso = bpy.context.active_object
    if transparente:
        # sin fondo: piso plano y grande, para que la sombra se desvanezca sin cortes
        piso.is_shadow_catcher = True  # solo deja la sombra; el fondo lo pone la plantilla
        bpy.context.scene.render.film_transparent = True
        bpy.context.scene.world = bpy.context.scene.world or bpy.data.worlds.new("Mundo")
        bpy.context.scene.world.use_nodes = True
        bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45
        return
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=40)
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in piso.data.vertices:
        if v.co.y > 1.5:
            v.co.z = (v.co.y - 1.5) ** 2 * 0.35
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("Fondo")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(fondo)
    p.inputs["Roughness"].default_value = 0.9
    piso.data.materials.append(m)

    mundo = bpy.context.scene.world or bpy.data.worlds.new("Mundo")
    bpy.context.scene.world = mundo
    mundo.use_nodes = True
    bg = mundo.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = hex_a_lineal(fondo)
    bg.inputs["Strength"].default_value = 0.45


def luz(nombre, pos, energia, tam):
    d = bpy.data.lights.new(nombre, type="AREA")
    d.energy = energia
    d.size = tam
    o = bpy.data.objects.new(nombre, d)
    bpy.context.collection.objects.link(o)
    o.location = pos
    direccion = Vector((0, 0, 0.35)) - Vector(pos)
    o.rotation_euler = direccion.to_track_quat("-Z", "Y").to_euler()


def camara(objetos, angulo, giro, margen=1.02):
    pts = [o.matrix_world @ Vector(c) for o in objetos for c in o.bound_box]
    mins = Vector([min(p[i] for p in pts) for i in range(3)])
    maxs = Vector([max(p[i] for p in pts) for i in range(3)])
    centro = (mins + maxs) / 2
    radio = (maxs - mins).length * 0.5 * margen
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 85
    cam_d.sensor_fit = "HORIZONTAL"  # el encuadre se calcula sobre el ancho, también en vertical
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    # distancia para que el modelo entre en el cuadro con un 85 mm
    fov = 2 * math.atan(cam_d.sensor_width / (2 * cam_d.lens))
    dist = radio / math.sin(fov / 2)
    a, g = math.radians(angulo), math.radians(giro)
    cam.location = centro + Vector((math.sin(g) * math.cos(a), -math.cos(g) * math.cos(a), math.sin(a))) * dist
    cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam


def exponer(esc, base=-1.0, techo=0.82, minimo=-3.0):
    """Fotómetro (22/12/2026): mide la escena con un render chico y baja la exposición si las luces se queman.

    Deja el 3 % más brillante de la foto en `techo` (lineal): los blancos conservan volumen. Nunca aclara."""
    import os
    import tempfile
    import numpy as np
    r = esc.render
    antes = (r.resolution_percentage, esc.cycles.samples, r.filepath, r.image_settings.file_format,
             r.image_settings.color_mode)
    ruta = os.path.join(tempfile.mkdtemp(), "medida.exr")
    r.resolution_percentage = max(5, int(16000 / max(r.resolution_x, 1)))
    esc.cycles.samples = 24
    r.image_settings.file_format = "OPEN_EXR"
    r.filepath = ruta
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(ruta)
    px = np.array(img.pixels[:]).reshape(-1, 4)[:, :3].max(axis=1)
    bpy.data.images.remove(img)
    (r.resolution_percentage, esc.cycles.samples, r.filepath, r.image_settings.file_format,
     r.image_settings.color_mode) = antes
    brillo = float(np.percentile(px, 97))
    exp = max(minimo, min(base, math.log2(techo / max(brillo, 1e-4))))
    print(f"FOTOMETRO brillo={brillo:.2f} exposicion={exp:.2f}")
    return exp


def main():
    a = args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    obj = importar(a.modelo)
    material_pla(obj, a.color)
    # productos de varios colores: cada pieza con su material, todo junto en un objeto (queda en su lugar)
    for parte in filter(None, a.acentos.split(";")):
        ruta, color = parte.rsplit("|", 1)
        extra = importar(ruta)
        if color == "#metal":
            material_metal(extra)
        else:
            material_pla(extra, color)
        bpy.ops.object.select_all(action="DESELECT")
        extra.select_set(True)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.join()
    antes = [obj.matrix_world @ v.co for v in obj.data.vertices] if a.pelota_en else []
    normalizar(obj)
    visibles = [obj]
    if a.pelota:
        visibles.append(pelota_de_golf(obj))
    if a.pelota_en:
        cx, cy = ((min(p[i] for p in antes) + max(p[i] for p in antes)) / 2 for i in (0, 1))
        for una in a.pelota_en.split(";"):   # una o varias: x,y,z;x,y,z
            x, y, z = (float(n) for n in una.split(","))
            visibles.append(pelota_de_golf(obj, tuple(n * obj["escala"] for n in (x - cx, y - cy, z - min(p.z for p in antes)))))
    if a.escena:
        import json
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import escenas
        try:
            visibles, _ = escenas.construir(a.escena, obj, **json.loads(a.escena_params))
        except escenas.ChoqueError as e:
            # la utilería atraviesa el producto y no se pudo corregir: esta toma no se renderiza (en_uso la descarta)
            print(str(e))
            sys.exit(3)
        if a.solo_revisar:
            print("REVISION OK")
            return
    propia = obj.get("sin_escenario")  # escena completa (escenas.py): trae su pared/mesa, sus luces y su mundo
    # con colores claros (blanco, amarillo, piel) el fondo pasa a gris verdoso para que contraste
    if propia:
        pass
    elif a.sin_piso:
        esc_ = bpy.context.scene
        esc_.render.film_transparent = True
        esc_.world = esc_.world or bpy.data.worlds.new("Mundo")
        esc_.world.use_nodes = True
        esc_.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45
    else:
        escenario(a.fondo if not es_claro(a.color) or a.fondo != "#F4F1EA" else "#B9C4BD", a.transparente)
    rot = Matrix.Rotation(math.radians(a.giro - 35), 3, "Z") if a.luz_relativa else Matrix.Identity(3)
    if not propia:
        luz("Principal", rot @ Vector((-2.5, -2.5, 3.5)), 520, 3)
        luz("Relleno", rot @ Vector((3, -2, 1.5)), 140, 4)
        luz("Contra", rot @ Vector((0.5, 3, 2.5)), 260, 2)
    camara(visibles, a.angulo, a.giro, a.margen or (1.3 if a.transparente else 1.02))
    if obj.get("dof"):
        # escenas completas: profundidad de campo enfocada en el producto (el fondo se desenfoca como en una foto)
        cam = bpy.context.scene.camera
        cam.data.dof.use_dof = True
        # foco en el centro del producto (no en su origen: los adornos colgados están levantados)
        bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        foco = bpy.data.objects.new("Foco", None)
        bpy.context.collection.objects.link(foco)
        foco.location = sum(bb, Vector()) / 8
        cam.data.dof.focus_object = foco
        # la escena está en "unidades del modelo" (1 = el largo del producto): el diafragma se lleva a escala real
        # (la escena mide k veces lo real, k = unidades por metro: el diafragma se divide por k)
        cam.data.dof.aperture_fstop = float(obj["dof"]) / (obj["escala"] * 1000)

    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    esc.cycles.device = "CPU"
    # El Blender de Ubuntu viene sin el quitarruido: en ese caso compensamos con más muestras
    # (Blender 4.x ya no expone build_options.openimagedenoise: con el Blender oficial, que sí lo trae, se avisa con
    # BLENDER_OIDN=1 y renderiza 4 veces más rápido)
    import os
    con_oidn = getattr(bpy.app.build_options, "openimagedenoise", False) or os.environ.get("BLENDER_OIDN") == "1"
    if con_oidn:
        esc.cycles.denoiser = "OPENIMAGEDENOISE"
    esc.cycles.use_denoising = con_oidn
    esc.cycles.samples = a.muestras if con_oidn else a.muestras * 4
    esc.render.resolution_x = a.tam
    esc.render.resolution_y = a.alto or a.tam
    # "Standard" respeta el color real del filamento (AgX/Filmic lo desaturan)
    esc.view_settings.view_transform = "Standard"
    esc.view_settings.look = "None"
    esc.view_settings.exposure = -1.0
    esc.render.image_settings.file_format = "PNG"
    esc.render.image_settings.color_mode = "RGBA" if a.transparente else "RGB"
    esc.render.filepath = a.salida
    if "ancla" in obj:
        # dónde cae el punto de apoyo en la imagen (para montarla sobre una foto)
        import json
        from bpy_extras.object_utils import world_to_camera_view
        bpy.context.view_layer.update()
        v = world_to_camera_view(esc, esc.camera, Vector(obj["ancla"]))
        alto = a.alto or a.tam
        with open(a.salida + ".json", "w") as f:
            json.dump({"ancla": [v.x * a.tam, (1 - v.y) * alto]}, f)
    if obj.get("foto_real"):   # luz de un lugar real: el rango de una cámara, sin cielos quemados
        try:   # pensado para producto: respeta el color del filamento y no quema los blancos (Blender 4.2 en adelante)
            esc.view_settings.view_transform = "Khronos PBR Neutral"
        except TypeError:
            esc.view_settings.view_transform = "AgX"
        esc.view_settings.exposure = float(obj.get("exposicion", 0.0))
    elif propia:
        esc.view_settings.exposure = exponer(esc)
    if a.cuadros:
        # animación para reels: el producto gira sobre su eje; cámara y luces quedan fijas
        base = a.salida.rsplit(".", 1)[0]
        for k in range(a.cuadros):
            obj.rotation_euler = (0, 0, 2 * math.pi * k / a.cuadros)
            esc.render.filepath = f"{base}_{k:03d}.png"
            bpy.ops.render.render(write_still=True)
        return
    bpy.ops.render.render(write_still=True)


main()
