"""Escenas "en uso" para render.py (corre dentro de Blender): el producto real en su situación de uso.

Cada escena recibe el producto ya normalizado (centrado, apoyado en z=0, escala obj["escala"] = unidades por mm)
y arma los objetos de alrededor en milímetros reales. Devuelve (objetos a encuadrar, objetos visibles).

Las escenas dependen de cómo viene orientado cada modelo: se definen a mano por producto
(info.yaml > escena: {nombre: ..., parámetros}) y se prueban antes de usarlas.
"""
import math

import bpy
from mathutils import Euler, Matrix, Vector


def hex_a_lineal(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb] + [1.0]


# ---------- materiales ----------

def tela(color):
    m = bpy.data.materials.new("Tela")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(color)
    p.inputs["Roughness"].default_value = 0.92
    for nombre, valor in (("Sheen Weight", 0.6), ("Sheen", 0.6)):
        if nombre in p.inputs:
            p.inputs[nombre].default_value = valor
    # trama de la tela: ruido muy fino como relieve
    coord = n.new("ShaderNodeTexCoord")
    ruido = n.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 900
    relieve = n.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.25
    l.new(coord.outputs["Object"], ruido.inputs["Vector"])
    l.new(ruido.outputs["Fac"], relieve.inputs["Height"])
    l.new(relieve.outputs["Normal"], p.inputs["Normal"])
    return m


def liso(color, rugosidad=0.5):
    m = bpy.data.materials.new("Liso")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(color)
    p.inputs["Roughness"].default_value = rugosidad
    return m


# ---------- utilidades ----------

def malla(nombre, verts, caras, material, suave=True):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(v) for v in verts], [], caras)
    me.update()
    o = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(material)
    if suave:
        for pol in me.polygons:
            pol.use_smooth = True
    return o


def solidificar(o, espesor):
    mod = o.modifiers.new("Espesor", "SOLIDIFY")
    mod.thickness = espesor
    mod.offset = 0
    return o


def revolucion(nombre, perfil, material, eje_desde, eje_hacia, lados=48):
    """Sólido de revolución: perfil = [(distancia sobre el eje, radio), ...] en las unidades de la escena."""
    eje = (Vector(eje_hacia) - Vector(eje_desde)).normalized()
    ref = Vector((0, 0, 1)) if abs(eje.z) < 0.9 else Vector((1, 0, 0))
    u = eje.cross(ref).normalized()
    v = eje.cross(u)
    verts, caras = [], []
    for d, r in perfil:
        for k in range(lados):
            a = 2 * math.pi * k / lados
            verts.append(Vector(eje_desde) + eje * d + (u * math.cos(a) + v * math.sin(a)) * r)
    for i in range(len(perfil) - 1):
        for k in range(lados):
            a, b = i * lados + k, i * lados + (k + 1) % lados
            caras.append((a, b, b + lados, a + lados))
    # tapas en las dos puntas (sin esto, los tubos se ven huecos de cerca)
    caras.append(tuple(range(lados - 1, -1, -1)))
    ultimo = (len(perfil) - 1) * lados
    caras.append(tuple(range(ultimo, ultimo + lados)))
    return malla(nombre, verts, caras, material)


def tee(desde, hacia, mm, color="#E2C9A0"):
    """Tee de golf de 54 mm: punta en `desde`, copa hacia `hacia`."""
    largo = 54
    perfil = [(0, 0.01), (6, 2.2), (44, 2.3), (49, 4.2), (52, 5.4), (54, 5.6), (54, 4.4), (53, 0.01)]
    eje = (Vector(hacia) - Vector(desde)).normalized()
    return revolucion("Tee", [(d * mm, r * mm) for d, r in perfil], liso(color, 0.55),
                      desde, Vector(desde) + eje * largo * mm)


# ---------- escenas ----------

def gorra(obj, color_gorra="#1F2A44", color_tee="#E2C9A0", ranura_z=5.6, ranura_x=-3.2, agujero=(-8.2, 5.6),
          lado_tee=-20, para_foto=False):
    """Clip de tee calzado en la visera de una gorra, con un tee puesto.

    ranura_z: altura (mm) del plano medio de la ranura del clip; ranura_x: fondo de la ranura (mm, eje x del
    modelo centrado); la visera entra por +x. agujero: (x, z) del agujero del tee, que corre a lo largo de y.
    """
    mm = obj["escala"]
    R, L, caida = 92, 72, 26        # radio de la copa, largo de la visera al frente, caída de los costados
    zb = ranura_z * mm
    centro = Vector(((ranura_x + 0.3 + R + L) * mm, 0, 0))

    # visera: anillo entre la copa (r = R) y el borde (r = R + L·cos^0.8 φ), del frente a los costados
    seg, anillos = 72, 6
    verts, caras = [], []
    for i in range(seg + 1):
        fi = -math.pi / 2 + math.pi * i / seg
        afuera = R + L * max(math.cos(fi), 0) ** 0.8
        for j in range(anillos + 1):
            r = R + (afuera - R) * j / anillos
            x, y = centro.x / mm - r * math.cos(fi), r * math.sin(fi)
            z = ranura_z - caida * (y / (R + L)) ** 2 - 2.5 * (j / anillos) ** 2 * abs(math.sin(fi))
            verts.append(Vector((x, y, z)) * mm)
    for i in range(seg):
        for j in range(anillos):
            a = i * (anillos + 1) + j
            caras.append((a, a + 1, a + anillos + 2, a + anillos + 1))
    visera = solidificar(malla("Visera", verts, caras, tela(color_gorra)), 2.6 * mm)
    # punto del borde de la visera dentro de la ranura: ahí se apoya el clip sobre la foto
    obj["ancla"] = (ranura_x * mm, 0, ranura_z * mm)
    if para_foto:
        # para montar sobre una foto real: la visera es invisible, solo recibe la sombra y tapa
        # la parte del clip que queda debajo de la tela
        visera.is_shadow_catcher = True
        ax, az = agujero
        t = tee(Vector((ax * mm, lado_tee * mm, az * mm)), Vector((ax * mm, -lado_tee * mm, az * mm)), mm, color_tee)
        return [obj, t], [obj, t, visera]

    # costuras: 5 pespuntes paralelos al borde de la visera
    hilo = tela(color_gorra)
    hilo.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = [
        c * 0.55 for c in hex_a_lineal(color_gorra)[:3]] + [1]
    costuras = []
    for k in range(5):
        puntos = []
        for i in range(seg + 1):
            fi = -math.pi / 2 + math.pi * i / seg
            largo = L * max(math.cos(fi), 0) ** 0.8
            if largo < 12 + 5.5 * k:
                continue
            r = R + largo - (5 + 5.5 * k)
            y = r * math.sin(fi)
            fr = (r - R) / max(largo, 1e-6)
            z = ranura_z - caida * (y / (R + L)) ** 2 - 2.5 * fr ** 2 * abs(math.sin(fi)) + 1.3
            puntos.append(Vector((centro.x / mm - r * math.cos(fi), y, z)) * mm)
        cu = bpy.data.curves.new(f"Costura{k}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.28 * mm
        sp = cu.splines.new("POLY")
        sp.points.add(len(puntos) - 1)
        for pt, v in zip(sp.points, puntos):
            pt.co = (*v, 1)
        o = bpy.data.objects.new(f"Costura{k}", cu)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(hilo)
        costuras.append(o)

    # copa: media esfera achatada con botón arriba
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=R * mm,
                                         location=(centro.x, 0, zb - 4 * mm))
    copa = bpy.context.active_object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.bisect(plane_co=(0, 0, zb - 4 * mm), plane_no=(0, 0, 1), clear_inner=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    copa.scale = (1.08, 1, 1.05)
    bpy.ops.object.shade_smooth()
    copa.data.materials.append(tela(color_gorra))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=6 * mm, location=(centro.x, 0, zb - 4 * mm + R * 1.05 * mm))
    boton = bpy.context.active_object
    boton.scale = (1, 1, 0.45)
    bpy.ops.object.shade_smooth()
    boton.data.materials.append(tela(color_gorra))

    if agujero is None:   # 22/12/2026: clip sin tee (ej. marcador con contador enganchado en la visera)
        return [obj], [obj, visera, copa, boton] + costuras
    ax, az = agujero
    t = tee(Vector((ax * mm, lado_tee * mm, az * mm)), Vector((ax * mm, -lado_tee * mm, az * mm)), mm, color_tee)
    return [obj, t], [obj, t, visera, copa, boton] + costuras


def apoyado(obj, ancho=14.0, para_foto=True):
    """Producto apoyado sobre una superficie (green, mesa, repisa): el piso es invisible y solo recibe
    la sombra. El ancla es el centro de la base (va en `punto` de la receta)."""
    bpy.ops.mesh.primitive_plane_add(size=ancho, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.is_shadow_catcher = True
    obj["ancla"] = (0, 0, 0)
    return [obj], [obj, piso]


ESCENAS = {"gorra": gorra, "apoyado": apoyado}


def construir(nombre, obj, revisar=True, **params):
    """Arma la escena y, después, controla que la utilería (palos, pelotas, tees, putter...) no atraviese el
    producto (ver revisar_choques). Si choca y no se puede corregir, levanta ChoqueError: esa toma se descarta."""
    encuadre, visibles = ESCENAS[nombre](obj, **params)
    if revisar:
        revisar_choques(obj, visibles)
    return encuadre, visibles


# ---------- control de choques (desde 18/12/2026) ----------
# Pasó en la escena "pared": el soporte quedó corrido y las varillas de los palos lo atravesaban. Después de armar
# CUALQUIER escena, cada objeto de utilería se compara con el STL real del producto: intersección de triángulos
# (BVHTree.overlap) y, donde se tocan, cuánto se mete uno dentro del otro (puntos muestreados sobre los triángulos
# que se cruzan, del lado de adentro de la otra malla). Un roce (≤ TOLERANCIA_MM) es apoyo y está bien; más que eso
# es un choque. Se intenta corregir alejando el grupo del producto; si no alcanza, ChoqueError (la toma se descarta).

TOLERANCIA_MM = 0.6
SUPERFICIES = ("Pared", "Piso", "Zocalo", "Mesa", "Alfombra")   # lo que el producto toca a propósito


class ChoqueError(RuntimeError):
    pass


def _bvh_mundo(o, dg):
    """BVHTree de un objeto en coordenadas del mundo (con sus modificadores: bisel, espesor...)."""
    from mathutils.bvhtree import BVHTree
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    mw = o.matrix_world
    verts = [mw @ v.co for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles] if me.loop_triangles else []
    if not tris:
        me.calc_loop_triangles()
        tris = [tuple(t.vertices) for t in me.loop_triangles]
    ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, tris, all_triangles=True), verts, tris


def _caja(verts):
    return (Vector([min(v[i] for v in verts) for i in range(3)]), Vector([max(v[i] for v in verts) for i in range(3)]))


_RAYOS = (Vector((0.267, 0.534, 0.802)), Vector((-0.802, 0.267, 0.534)), Vector((0.534, -0.802, 0.267)))


def _adentro(arbol, p, eps):
    """Punto dentro de una malla cerrada: cantidad impar de cruces de un rayo (mayoría de 3 rayos). No depende de
    para dónde miren las normales (algunas mallas de utilería las tienen al revés)."""
    votos = 0
    for d in _RAYOS:
        o, cruces = p, 0
        for _ in range(64):
            loc = arbol.ray_cast(o, d)[0]
            if loc is None:
                break
            cruces += 1
            o = loc + d * eps
        votos += cruces % 2
    return votos >= 2


def _hundimiento(verts_a, tris_a, idx_a, arbol_b, caja_b, paso, eps):
    """Cuánto se meten dentro de B los triángulos `idx_a` de A (máximo, en unidades de la escena)."""
    lo, hi = caja_b
    limite = min(hi - lo) / 2          # un punto adentro de B no puede estar más lejos que esto de su superficie
    peor = 0.0
    for i in idx_a:
        a, b, c = (verts_a[k] for k in tris_a[i])
        largo = max((b - a).length, (c - a).length, (c - b).length)
        n = max(2, min(80, int(largo / paso) + 1))
        for u in range(n + 1):
            for w in range(n + 1 - u):
                p = a + (b - a) * (u / n) + (c - a) * (w / n)
                if any(p[k] < lo[k] or p[k] > hi[k] for k in range(3)):
                    continue
                co, _, _, d = arbol_b.find_nearest(p)
                if co is None or d <= peor or d > limite:
                    continue
                if _adentro(arbol_b, p, eps):
                    peor = d
    return peor


def choque(obj_info, grupo, dg, mm):
    """Hundimiento máximo (mm) entre el producto y un grupo de objetos (0 si no se tocan)."""
    arbol_p, verts_p, tris_p = obj_info
    caja_p = _caja(verts_p)
    eps = 0.01 * mm
    peor = 0.0
    for o in grupo:
        arbol_o, verts_o, tris_o = _bvh_mundo(o, dg)
        if not verts_o:
            continue
        caja_o = _caja(verts_o)
        pares = arbol_p.overlap(arbol_o)
        if not pares:
            # sin cruces de superficie igual puede estar entero adentro (o el producto entero dentro de él)
            if _adentro(arbol_p, verts_o[0], eps):
                peor = max(peor, arbol_p.find_nearest(verts_o[0])[3])
            if _adentro(arbol_o, verts_p[0], eps):
                peor = max(peor, arbol_o.find_nearest(verts_p[0])[3])
            continue
        paso = 0.8 * mm
        peor = max(peor, _hundimiento(verts_o, tris_o, {j for _, j in pares}, arbol_p, caja_p, paso, eps),
                   _hundimiento(verts_p, tris_p, {i for i, _ in pares}, arbol_o, caja_o, paso, eps))
    return peor / mm


def _grupos(obj, visibles):
    grupos = {}
    for o in visibles:
        if o is obj or o.type not in ("MESH", "CURVE") or o.hide_render or o.get("superficie") or o.get("clavado"):
            continue
        if o.name.startswith(SUPERFICIES) or o.is_shadow_catcher:
            continue
        dims = o.dimensions
        if min(dims) < 1e-6:   # planos sueltos (sin volumen): son superficies
            continue
        grupos.setdefault(o.get("grupo") or o.name, []).append(o)
    return grupos


def revisar_choques(obj, visibles, corregir=True, informe=None):
    """Controla (y si puede, corrige) que la utilería no atraviese el producto. Devuelve la lista de avisos.
    Corrección: aleja el grupo del producto de a 1 mm (desde el centro del producto hacia el del grupo) hasta 40 mm.
    Si no hay forma, levanta ChoqueError."""
    mm = obj["escala"]
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    info_p = _bvh_mundo(obj, dg)
    caja_p = _caja(info_p[1])
    margen = Vector((2, 2, 2)) * mm
    avisos, fatales, cerca = [], [], []
    for nombre, grupo in _grupos(obj, visibles).items():
        vs = [o.matrix_world @ Vector(c) for o in grupo for c in o.bound_box]
        lo, hi = _caja(vs)
        if any(lo[i] > caja_p[1][i] + margen[i] or hi[i] < caja_p[0][i] - margen[i] for i in range(3)):
            continue   # ni cerca del producto
        h = choque(info_p, grupo, dg, mm)
        cerca.append(f"{nombre} {h:.1f}")
        if h <= TOLERANCIA_MM:
            continue
        if not corregir:
            fatales.append(f"{nombre}: se mete {h:.1f} mm en el producto")
            continue
        centro_p = (caja_p[0] + caja_p[1]) / 2
        d = ((lo + hi) / 2 - centro_p)
        d = d.normalized() if d.length > 1e-9 else Vector((0, -1, 0))
        movido = None
        for k in range(1, 41):
            for o in grupo:
                o.location += d * mm
            bpy.context.view_layer.update()
            if choque(info_p, grupo, bpy.context.evaluated_depsgraph_get(), mm) <= TOLERANCIA_MM:
                movido = k
                break
        if movido:
            avisos.append(f"{nombre}: se metía {h:.1f} mm en el producto; corregido (alejado {movido} mm)")
        else:
            for o in grupo:
                o.location -= d * 40 * mm
            fatales.append(f"{nombre}: se mete {h:.1f} mm en el producto y no se pudo corregir")
    print("REVISADOS (utilería cerca del producto, mm hundidos): " + (", ".join(cerca) or "ninguna"))
    for a in avisos:
        print(f"CHOQUE corregido: {a}")
    if informe is not None:
        informe += avisos + fatales
    if fatales:
        raise ChoqueError("CHOQUE: " + "; ".join(fatales))
    return avisos


def asentar(obj, grupo, direccion=(0, 0, -1), recorrido_mm=60, juego_mm=0.2):
    """Baja (o mueve en `direccion`) un grupo de objetos hasta que apoya en el producto, sin atravesarlo:
    busca el mayor avance sin choque (bisección) y deja `juego_mm` de aire. Devuelve el avance en mm, o None si
    en todo el recorrido no toca nada (no hay dónde apoyarlo)."""
    mm = obj["escala"]
    d = Vector(direccion).normalized()
    dg = bpy.context.evaluated_depsgraph_get()
    info_p = _bvh_mundo(obj, dg)
    base = [o.location.copy() for o in grupo]

    def poner(t):
        for o, b in zip(grupo, base):
            o.location = b + d * (t * mm)
        bpy.context.view_layer.update()
        return choque(info_p, grupo, bpy.context.evaluated_depsgraph_get(), mm) > 0.05

    # se arranca de atrás (-recorrido) para salir de cualquier choque inicial
    lejos, cerca = -recorrido_mm, recorrido_mm
    if poner(lejos):
        poner(0)
        return None
    if not poner(cerca):
        poner(0)
        return None
    for _ in range(20):
        medio = (lejos + cerca) / 2
        if poner(medio):
            cerca = medio
        else:
            lejos = medio
    poner(lejos - juego_mm)
    return lejos - juego_mm


# ---------- escenas completas (desde 18/12/2026): todo en 3D, con fotos reales como textura ----------
# El producto real (STL exacto) en su lugar de uso, con la perspectiva y la sombra resueltas por Blender.
# La superficie (pared, mesa, alfombra) lleva una foto de fondos/ como textura en tamaño real, así que la escala
# siempre es la correcta. obj["sin_escenario"] le avisa a render.py que no arme el estudio ni sus luces.

def metal(color="#C9CDD2", rugosidad=0.22):
    m = bpy.data.materials.new("Metal")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(color)
    p.inputs["Metallic"].default_value = 1.0
    p.inputs["Roughness"].default_value = rugosidad
    return m


def foto_material(ruta, ancho_mm, tam_plano_mm, rugosidad=0.6, desplazar=(0.0, 0.0), relieve=0.15):
    """Material con una foto como textura, a tamaño real: la foto entera mide `ancho_mm` de ancho, sobre un plano
    cuadrado de `tam_plano_mm` de lado (usa las UV del plano). `desplazar` corre la foto (fracción de la foto)."""
    m = bpy.data.materials.new("Foto")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Roughness"].default_value = rugosidad
    if "Specular IOR Level" in p.inputs:
        p.inputs["Specular IOR Level"].default_value = 0.2
    img = bpy.data.images.load(ruta)
    tex = n.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "MIRROR"
    coord = n.new("ShaderNodeTexCoord")
    mapeo = n.new("ShaderNodeMapping")
    w, h = img.size
    alto_mm = ancho_mm * h / w
    sx, sy = tam_plano_mm / ancho_mm, tam_plano_mm / alto_mm
    mapeo.inputs["Scale"].default_value = (sx, sy, 1)
    # el centro del plano (uv 0.5) cae en el centro de la foto (+ desplazamiento)
    mapeo.inputs["Location"].default_value = (0.5 - 0.5 * sx + desplazar[0], 0.5 - 0.5 * sy + desplazar[1], 0)
    l.new(coord.outputs["UV"], mapeo.inputs["Vector"])
    l.new(mapeo.outputs["Vector"], tex.inputs["Vector"])
    l.new(tex.outputs["Color"], p.inputs["Base Color"])
    if relieve:
        rel = n.new("ShaderNodeBump")
        rel.inputs["Strength"].default_value = relieve
        l.new(tex.outputs["Color"], rel.inputs["Height"])
        l.new(rel.outputs["Normal"], p.inputs["Normal"])
    return m


def pintura(color, rugosidad=0.85):
    """Pared pintada: color liso con un poco de textura de rodillo."""
    m = bpy.data.materials.new("Pintura")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(color)
    p.inputs["Roughness"].default_value = rugosidad
    ruido = n.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 400
    ruido.inputs["Detail"].default_value = 8
    rel = n.new("ShaderNodeBump")
    rel.inputs["Strength"].default_value = 0.08
    l.new(ruido.outputs["Fac"], rel.inputs["Height"])
    l.new(rel.outputs["Normal"], p.inputs["Normal"])
    return m


def plano(nombre, ancho, alto, material, ubicacion, rotacion):
    bpy.ops.mesh.primitive_plane_add(size=1, location=ubicacion, rotation=rotacion)
    o = bpy.context.active_object
    o.name = nombre
    o.scale = (ancho, alto, 1)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    return o


def luz_area(nombre, pos, energia, tam, mira=(0, 0, 0), color=(1, 0.96, 0.9)):
    d = bpy.data.lights.new(nombre, type="AREA")
    d.energy = energia
    d.size = tam
    d.color = color
    o = bpy.data.objects.new(nombre, d)
    bpy.context.collection.objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return o


def mundo(color=(0.9, 0.88, 0.85), fuerza=0.35):
    esc = bpy.context.scene
    esc.world = esc.world or bpy.data.worlds.new("Mundo")
    esc.world.use_nodes = True
    bg = esc.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = fuerza


def cielo_de_fondo(color):
    """Lo que ve la cámara detrás de todo (cielo de día afuera) sin cambiar la luz de la escena: solo los rayos de
    cámara ven `color`; el resto sigue iluminando con el mundo de antes (21/12/2026)."""
    arbol = bpy.context.scene.world.node_tree
    n, l = arbol.nodes, arbol.links
    salida = n["World Output"]
    luz = salida.inputs["Surface"].links[0].from_socket
    cielo = n.new("ShaderNodeBackground")
    cielo.inputs["Color"].default_value = (*color, 1)
    cielo.inputs["Strength"].default_value = 1.0
    camino = n.new("ShaderNodeLightPath")
    mezcla = n.new("ShaderNodeMixShader")
    l.new(camino.outputs["Is Camera Ray"], mezcla.inputs["Fac"])
    l.new(luz, mezcla.inputs[1])
    l.new(cielo.outputs["Background"], mezcla.inputs[2])
    l.new(mezcla.outputs["Shader"], salida.inputs["Surface"])


def caja_redondeada(nombre, tam, material, radio=1.5, ubicacion=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=ubicacion)
    o = bpy.context.active_object
    o.name = nombre
    o.scale = tam
    bpy.ops.object.transform_apply(scale=True)
    bev = o.modifiers.new("Bisel", "BEVEL")
    bev.width = radio
    bev.segments = 4
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o


def _cabeza_palo(tipo, mm, cara=1):
    """Cabeza de palo COLGADA (en mm): origen = donde el cuello apoya sobre la horquilla, la varilla baja (-Z).
    El cuello sube y la cabeza queda con la suela hacia arriba y la punta (toe) hacia afuera de la pared (-Y),
    un poco levantada (ángulo de lie). La cara mira hacia +X (cara=1) o -X (cara=-1)."""
    acero = metal("#C7CBD0", 0.18)
    oscuro = metal("#2B2D31", 0.32)
    estria = metal("#7A7F86", 0.45)
    lie = math.radians(24 if tipo != "putter" else 12)
    t = Vector((0, -math.cos(lie), math.sin(lie)))      # del talón a la punta
    n = Vector((0, -math.sin(lie), -math.cos(lie)))     # de la suela (arriba) a la línea de arriba (abajo)
    alto_cuello = 34 if tipo != "putter" else 26
    talon = Vector((0, 0, alto_cuello))

    def punto(u, v, x=0.0):
        return (talon + t * u + n * v + Vector((x, 0, 0))) * mm

    # hosel: en los hierros se ensancha hacia la cabeza (de 12 a 18 mm, como uno real) y se traba en el borde de la
    # ranura de 16 mm; el putter apoya con la paleta (más ancha que la ranura)
    perfil_cuello = ([(0, 6.2 * mm), (alto_cuello * 0.6 * mm, 5.4 * mm), ((alto_cuello + 4) * mm, 5.0 * mm)]
                     if tipo == "putter" else
                     [(0, 6.0 * mm), (alto_cuello * 0.5 * mm, 7.4 * mm), ((alto_cuello + 4) * mm, 9.0 * mm)])
    piezas = [revolucion("Cuello", perfil_cuello, acero if tipo != "putter" else oscuro, (0, 0, 0), tuple(punto(-2, 2)))]
    if tipo == "putter":
        largo, alto, esp = 96, 24, 22
        perfil = [(0, 0), (largo, 0), (largo, alto), (0, alto)]
        mat = metal("#B9BDC2", 0.28)
    else:
        largo, alto_t, alto_h = (76, 46, 24) if tipo == "hierro" else (72, 56, 28)
        perfil = [(0, 0), (largo * 0.55, -1), (largo - 6, 0), (largo + 2, 10), (largo, alto_t * 0.7),
                  (largo - 10, alto_t), (largo * 0.45, alto_h + 6), (8, alto_h), (0, alto_h * 0.6)]
        esp = 8 if tipo == "hierro" else 9
        mat = acero
    verts, caras = [], []
    for x in (-esp / 2, esp / 2):
        for u, v in perfil:
            verts.append(punto(u - 4, v, x))
    k = len(perfil)
    caras.append(tuple(range(k)))
    caras.append(tuple(range(2 * k - 1, k - 1, -1)))
    for i in range(k):
        j = (i + 1) % k
        caras.append((i, j, j + k, i + k))
    pala = malla("Cabeza", verts, caras, mat, suave=False)
    bev = pala.modifiers.new("Bisel", "BEVEL")
    bev.width = (3 if tipo == "putter" else 1.3) * mm
    bev.segments = 4
    piezas.append(pala)
    # estrías / fresado de la cara
    filas = 4 if tipo == "putter" else (9 if tipo == "hierro" else 12)
    for f in range(filas):
        v = (alto * (f + 1) / (filas + 1)) if tipo == "putter" else 5 + f * 3.8
        if tipo != "putter" and v > 40:
            break
        a_, b_ = (10, largo - 12) if tipo == "putter" else (8, largo - 12)
        c = (punto(a_, v, cara * (esp / 2 + 0.15)) + punto(b_, v, cara * (esp / 2 + 0.15))) / 2
        e = caja_redondeada(f"Estria{f}", (0.4 * mm, (b_ - a_) * mm, 0.8 * mm), estria, 0.15 * mm, (0, 0, 0))
        e.data.transform(Matrix.Translation(c) @ Matrix.Rotation(-lie, 4, "X"))
        piezas.append(e)
    return piezas


def params_scad(ruta):
    """Lee las variables `nombre = número;` de un .scad (para que la escena use las medidas reales del modelo)."""
    import re
    try:
        texto = open(ruta, encoding="utf-8").read()
    except OSError:
        return {}
    return {k: float(v) for k, v in re.findall(r"^\s*(\w+)\s*=\s*(-?[\d.]+)\s*;", texto, re.M)}


def caja_malla(obj):
    """Caja (mín, máx) de la malla leyendo los vértices: obj.bound_box queda viejo hasta que Blender actualiza
    (por eso el 18/12 el soporte quedaba corrido y los palos lo atravesaban)."""
    return _caja([v.co for v in obj.data.vertices])


def pared(obj, textura="fondos/madera-clara.jpg", ancho_textura_mm=1100, palos=("putter", "hierro", "wedge"),
          largo_palo=900, color_grip="#1C1C1C", desplazar=(0.0, 0.0), luz_lateral=1.0, color_pared=None,
          piso=None, ancho_piso_mm=1400, altura_mm=1000, completo=False, solo=None, guirnalda=False,
          scad="disenos/soporte-de-pared-para-3-palos/modelo.scad", varilla_mm=9.5, hdri=None, hdri_giro=0,
          hdri_color=0.7, exposicion=0.0):
    """Soporte atornillado a una pared con palos de verdad colgados por la cabeza: la varilla pasa por el centro de
    la ranura de cada horquilla y la cabeza queda apoyada arriba (sobre el brazo y los topes), con la punta hacia
    afuera de la pared. La pared es una foto de fondos/ a escala real (`textura`) o pintura lisa (`color_pared`).
    Origen = centro de la placa sobre la pared; arriba = +Z; afuera = -Y. `completo` encuadra los palos enteros
    (con `piso`, a `altura_mm` del piso); `solo` = índice de una horquilla para un primer plano.
    Las medidas (placa, horquillas, ranura) se leen de `scad` (modelo.scad): la ranura empieza a placa + 10 - ranura/2
    de la pared y sale hasta `salida`; la varilla va centrada en X y a placa + 10 + ranura/2 de la pared (donde la
    ranura ya es recta y tiene todo su ancho), con `varilla_mm` de diámetro en el cuello (menor que la ranura)."""
    import os
    mm = obj["escala"]
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    P = {"largo": 170, "alto": 46, "placa": 5, "n_palos": 3, "salida": 52, "ranura": 16, "diente": 6, "grosor": 14}
    P.update(params_scad(os.path.join(raiz, scad)))
    # el STL viene acostado (placa en XY, horquillas hacia +Z): se para contra la pared
    obj.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
    lo, hi = caja_malla(obj)
    centro = Vector(((lo.x + hi.x) / 2, hi.y, (lo.z + hi.z) / 2))
    obj.data.transform(Matrix.Translation(-centro))
    obj.data.update()
    obj["sin_escenario"] = True
    mat_pared = (pintura(color_pared) if color_pared else
                 foto_material(os.path.join(raiz, textura), ancho_textura_mm, 3000, 0.75, desplazar=desplazar))
    muro = plano("Pared", 3000 * mm, 3000 * mm, mat_pared, (0, 0.05 * mm, 0), (math.radians(90), 0, 0))
    encuadre, visibles = [obj], [obj, muro]
    if piso:
        suelo = plano("Piso", 3000 * mm, 3000 * mm, foto_material(os.path.join(raiz, piso), ancho_piso_mm, 3000, 0.5),
                      (0, -1500 * mm, -altura_mm * mm), (0, 0, 0))
        zocalo = caja_redondeada("Zocalo", (3000 * mm, 12 * mm, 90 * mm), pintura("#F2EEE6", 0.5), 1 * mm,
                                 (0, -6 * mm, (-altura_mm + 45) * mm))
        visibles += [suelo, zocalo]
    n = int(P["n_palos"])
    paso = P["largo"] / n
    eje_y = -(P["placa"] + 10 + P["ranura"] / 2)        # centro de la ranura (profundidad desde la pared)
    tope = (P["grosor"] / 2) + 0.5                      # arriba del brazo (la horquilla está centrada en la placa)
    r_var = min(varilla_mm, P["ranura"] - 3) / 2
    goma = liso(color_grip, 0.7)
    for i, tipo in enumerate(palos):
        if not tipo or i >= n:
            continue
        x = (i + 0.5) * paso - P["largo"] / 2           # centro de la ranura de la horquilla i
        # varilla de acero (afinada) que baja desde la horquilla y grip de goma al final
        var = revolucion("Varilla", [(0, r_var * mm), (largo_palo * 0.7 * mm, (r_var + 1.4) * mm),
                                     (largo_palo * mm, (r_var + 2.4) * mm)],
                         metal("#D5D8DC", 0.12), (x * mm, eje_y * mm, (tope + 4) * mm),
                         (x * mm, eje_y * mm, (tope + 4 - largo_palo) * mm), lados=32)
        grip = revolucion("Grip", [(0, 7.6 * mm), (40 * mm, 10.5 * mm), (270 * mm, 12 * mm), (272 * mm, 6 * mm)], goma,
                          (x * mm, eje_y * mm, (tope + 4 - largo_palo + 270) * mm),
                          (x * mm, eje_y * mm, (tope + 4 - largo_palo - 10) * mm), lados=32)
        partes = _cabeza_palo(tipo, mm)
        for p_ in partes:
            p_.data.transform(Matrix.Translation(Vector((x, eje_y, tope)) * mm))
            p_.data.update()
        palo = [var, grip] + partes
        for p_ in palo:
            p_["grupo"] = f"palo{i}"
        # el palo cuelga: baja hasta que la cabeza apoya en la horquilla (brazo / topes), sin atravesarla
        if asentar(obj, palo, (0, 0, -1), recorrido_mm=40) is None:
            print(f"AVISO pared: el palo {i} ({tipo}) no apoya en la horquilla")
        visibles += [var, grip]
        if solo is None or solo == i:
            encuadre += partes
        if completo:
            encuadre.append(grip)
        visibles += partes
    if guirnalda:
        visibles += _guirnalda(mm, 230)
    # luz de ventana de costado arriba (sombras largas sobre la pared, como en una foto) + relleno suave de frente
    f = (mm * 170) ** 2   # la energía va con la distancia al cuadrado (la escena está en unidades del modelo)
    if hdri:   # luz y reflejos de una habitación de verdad + la ventana de costado
        obj["foto_real"], obj["exposicion"] = True, exposicion
        luz_area("Ventana", (-700 * mm, -650 * mm, 650 * mm), 900 * luz_lateral * f, 500 * mm, (0, 0, -60 * mm))
        cielo_hdri(hdri, hdri_giro, 1.0, hdri_color)
    else:
        luz_area("Ventana", (-700 * mm, -650 * mm, 650 * mm), 1400 * luz_lateral * f, 350 * mm, (0, 0, -60 * mm))
        luz_area("Relleno", (500 * mm, -1100 * mm, 0), 260 * f, 1200 * mm, (0, 0, 0))
        mundo((0.95, 0.9, 0.84), 0.22)
    obj["ancla"] = (0, 0, 0)
    if solo is not None:
        # primer plano de una horquilla: se encuadra esa sola (la placa queda cortada por el borde)
        x = (solo + 0.5) * paso - P["largo"] / 2
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x * mm, -40 * mm, 25 * mm))
        caja = bpy.context.active_object
        caja.scale = (110 * mm, 80 * mm, 110 * mm)
        caja.hide_render = True
        return [caja], visibles
    return encuadre, visibles


def _guirnalda(mm, ancho):
    """Rama de pino con dos esferas rojas, apoyada en la pared arriba del producto (detalle de fiestas)."""
    piezas = []
    verde = liso("#1F4D33", 0.6)
    for k in range(70):
        a = k / 69
        x = (-ancho / 2 + ancho * a) * mm
        z = (95 + 12 * math.sin(a * math.pi)) * mm
        for s in (-1, 1):
            ang = math.radians(35 * s + (k * 37) % 20 - 10)
            largo = (26 + (k * 13) % 9) * mm
            desde = Vector((x, -8 * mm, z))
            hacia = desde + Vector((math.sin(ang) * largo * 0.6, -6 * mm, -math.cos(ang) * largo))
            piezas.append(revolucion("Aguja", [(0, 1.1 * mm), (largo, 0.3 * mm)], verde, desde, hacia, lados=6))
    for x, c in ((-60, "#B3121F"), (45, "#D9A93A")):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=14 * mm, location=(x * mm, -22 * mm, 70 * mm))
        b = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        b.data.materials.append(metal(c, 0.25))
        piezas.append(b)
    return piezas


ESCENAS["pared"] = pared


# ---------- utilería para las escenas completas ----------

def pelota(pos, mm, nombre="Pelota", detalle=6):
    """Pelota de golf de 42,67 mm con hoyuelos (centro en `pos`, en mm)."""
    from mathutils.kdtree import KDTree
    r = 42.67 / 2 * mm
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detalle, radius=1, location=Vector(pos) * mm)
    bola = bpy.context.active_object
    bola.name = nombre
    total = 332
    arbol = KDTree(total)
    for k in range(total):
        fi = math.acos(1 - 2 * (k + 0.5) / total)
        th = math.pi * (1 + 5 ** 0.5) * (k + 0.5)
        arbol.insert((math.cos(th) * math.sin(fi), math.sin(th) * math.sin(fi), math.cos(fi)), k)
    arbol.balance()
    for v in bola.data.vertices:
        d = v.co.normalized()
        _, _, dist = arbol.find(d)
        ang = 2 * math.asin(min(1.0, dist / 2))
        hund = 0.014 * (1 - (ang / 0.092) ** 2) if ang < 0.092 else 0
        v.co = d * r * (1 - hund)
    bola.data.update()
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("PelotaM")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.8, 0.8, 0.78, 1)
    p.inputs["Roughness"].default_value = 0.3
    for nombre_, valor in (("Coat Weight", 0.6), ("Coat Roughness", 0.08)):
        if nombre_ in p.inputs:
            p.inputs[nombre_].default_value = valor
    bola.data.materials.append(m)
    return bola


def putter_parado(talon, direccion, mm, largo_varilla=520, color="#B9BDC2"):
    """Putter de paleta apoyado en el piso: talón en `talon` (mm, z = 0), la punta hacia `direccion` (en XY).
    La varilla sube desde el talón con 72° de lie, inclinada hacia atrás de la cara."""
    t = Vector((direccion[0], direccion[1], 0)).normalized()
    atras = Vector((t.y, -t.x, 0))       # perpendicular: la cara mira hacia -atras
    base = Vector(talon)
    cab = caja_redondeada("PutterCab", (96 * mm, 24 * mm, 22 * mm), metal(color, 0.28), 3 * mm, (0, 0, 0))
    cab.data.transform(Matrix.Translation((base + t * 50 + Vector((0, 0, 11))) * mm)
                       @ Matrix.Rotation(math.atan2(t.y, t.x), 4, "Z"))
    linea = caja_redondeada("Mira", (30 * mm, 2 * mm, 0.6 * mm), liso("#F4F4F4", 0.4), 0.2 * mm, (0, 0, 0))
    linea.data.transform(Matrix.Translation((base + t * 50 + Vector((0, 0, 22.2))) * mm)
                         @ Matrix.Rotation(math.atan2(t.y, t.x), 4, "Z"))
    arriba = (Vector((0, 0, math.sin(math.radians(72)))) - t * math.cos(math.radians(72)) + atras * 0.05).normalized()
    cuello0 = base + t * 6 + Vector((0, 0, 20))
    var = revolucion("PutterVar", [(0, 4.8 * mm), (largo_varilla * mm, 6.5 * mm)], metal("#D5D8DC", 0.12),
                     cuello0 * mm, (cuello0 + arriba * largo_varilla) * mm, lados=24)
    return [cab, linea, var]


def regalo(pos, tam, color, cinta="#F2E6C8", mm=1.0, giro=0):
    """Caja de regalo (mm) con cinta cruzada."""
    x, y, z = pos
    w, d, h = tam
    piezas = [caja_redondeada("Regalo", (w * mm, d * mm, h * mm), liso(color, 0.55), 1.5 * mm, (0, 0, 0))]
    piezas.append(caja_redondeada("Cinta1", ((w + 1) * mm, 12 * mm, (h + 1) * mm), liso(cinta, 0.35), 0.5 * mm, (0, 0, 0)))
    piezas.append(caja_redondeada("Cinta2", (12 * mm, (d + 1) * mm, (h + 1) * mm), liso(cinta, 0.35), 0.5 * mm, (0, 0, 0)))
    for p in piezas:
        p.data.transform(Matrix.Translation(Vector((x, y, z + h / 2)) * mm) @ Matrix.Rotation(math.radians(giro), 4, "Z"))
    return piezas


def esfera_navidad(pos, r, color, mm):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r * mm, location=Vector(pos) * mm, segments=48, ring_count=24)
    b = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    b.data.materials.append(metal(color, 0.22))
    tapa = revolucion("Tapa", [(0, 0.22 * r * mm), (0.12 * r * mm, 0.2 * r * mm)], metal("#D9A93A", 0.3),
                      (Vector(pos) + Vector((0, 0, r * 0.95))) * mm, (Vector(pos) + Vector((0, 0, r * 1.12))) * mm)
    return [b, tapa]


def lucecitas(mm, centro, ancho, alto, n=40, color=(1.0, 0.78, 0.45), fuerza=40.0, semilla=3):
    """Lucecitas (emisivas) lejos detrás: con profundidad de campo se ven como bokeh cálido."""
    import random
    rnd = random.Random(semilla)
    m = bpy.data.materials.new("Luz")
    m.use_nodes = True
    n_ = m.node_tree.nodes
    n_.remove(n_["Principled BSDF"])
    em = n_.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = fuerza
    m.node_tree.links.new(em.outputs["Emission"], n_["Material Output"].inputs["Surface"])
    objs = []
    for k in range(n):
        pos = Vector(centro) + Vector((rnd.uniform(-ancho / 2, ancho / 2), rnd.uniform(-30, 30),
                                       rnd.uniform(-alto / 2, alto / 2)))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rnd.uniform(3, 6) * mm, location=pos * mm, segments=12,
                                             ring_count=6)
        o = bpy.context.active_object
        o.data.materials.append(m)
        o.visible_shadow = False
        objs.append(o)
    return objs


def rama_pino(desde, hacia, mm, largo_aguja=22, densidad=9, semilla=1, color="#1E4A30"):
    """Rama de pino (mm): un tallo con agujas alrededor. Devuelve los objetos."""
    import random
    rnd = random.Random(semilla)
    verde = liso(color, 0.55)
    tallo = revolucion("Tallo", [(0, 3 * mm), ((Vector(hacia) - Vector(desde)).length * mm, 1.2 * mm)],
                       liso("#4A3424", 0.8), Vector(desde) * mm, Vector(hacia) * mm, lados=8)
    eje = (Vector(hacia) - Vector(desde))
    L = eje.length
    eje.normalize()
    ref = Vector((0, 0, 1)) if abs(eje.z) < 0.9 else Vector((1, 0, 0))
    u = eje.cross(ref).normalized()
    v = eje.cross(u)
    verts, caras = [], []
    k = 0
    for i in range(int(L / 3)):
        base = Vector(desde) + eje * (i * 3 + rnd.uniform(0, 2))
        for j in range(densidad):
            a = 2 * math.pi * j / densidad + rnd.uniform(-0.3, 0.3)
            dirr = (u * math.cos(a) + v * math.sin(a)) * 0.85 + eje * 0.5
            dirr.normalize()
            la = largo_aguja * rnd.uniform(0.75, 1.1) * (0.55 + 0.45 * min(1, (L - i * 3) / 40))
            p0 = base
            p1 = base + dirr * la
            lado = dirr.cross(eje).normalized() * 0.6
            verts += [p0 - lado, p0 + lado, p1]
            caras.append((k, k + 1, k + 2))
            k += 3
    agujas = malla("Agujas", [vv * mm for vv in verts], caras, verde, suave=False)
    solidificar(agujas, 0.5 * mm)
    return [tallo, agujas]


def caja_encuadre(caja, mm):
    """Caja invisible [x, y, z, ancho, prof, alto] (mm, centro) para encuadrar un detalle en vez del producto entero."""
    x, y, z, w, d, h = caja
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x * mm, y * mm, z * mm))
    c = bpy.context.active_object
    c.scale = (w * mm, d * mm, h * mm)
    c.hide_render = True
    return c



# ---------- utilería de escritorio y casa (18/12/2026, Colección Golf) ----------

def _rotar(objs, rot, centro_mm, mm):
    """Rota (grados XYZ) y ubica un grupo de objetos armados en el origen (mm)."""
    R = Matrix.Translation(Vector(centro_mm) * mm) @ Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
    for o in objs:
        o.data.transform(R)
        o.data.update()
    return objs


def lapiz(desde, hacia, mm, color="#E8B417", nombre="Lapiz"):
    """Lápiz hexagonal (mm) con punta de madera y mina; `desde` = punta trasera, `hacia` = la punta."""
    L = (Vector(hacia) - Vector(desde)).length
    eje = (Vector(hacia) - Vector(desde)).normalized()
    cuerpo = revolucion(nombre, [(0, 3.6 * mm), ((L - 18) * mm, 3.6 * mm)], liso(color, 0.4),
                        Vector(desde) * mm, Vector(desde) * mm + eje * (L - 18) * mm, lados=6)
    goma = revolucion(nombre + "Goma", [(0, 3.4 * mm), (7 * mm, 3.4 * mm)], liso("#E58A9B", 0.7),
                      (Vector(desde) - eje * 7) * mm, Vector(desde) * mm, lados=24)
    punta = revolucion(nombre + "Punta", [(0, 3.4 * mm), (15 * mm, 1.0 * mm), (18 * mm, 0.2 * mm)],
                       liso("#E2C9A0", 0.7), Vector(desde) * mm + eje * (L - 18) * mm, Vector(hacia) * mm, lados=24)
    for o in (cuerpo, goma, punta):
        o["grupo"] = nombre
    return [cuerpo, goma, punta]


def birome(desde, hacia, mm, color="#1E4FBF", nombre="Birome"):
    L = (Vector(hacia) - Vector(desde)).length
    eje = (Vector(hacia) - Vector(desde)).normalized()
    cuerpo = revolucion(nombre, [(0, 4.2 * mm), ((L - 14) * mm, 4.2 * mm), ((L - 3) * mm, 1.6 * mm), (L * mm, 0.6 * mm)],
                        liso("#F2F2F2", 0.25), Vector(desde) * mm, Vector(hacia) * mm, lados=24)
    tapa = revolucion(nombre + "Tapa", [(0, 4.6 * mm), (16 * mm, 4.6 * mm), (18 * mm, 3 * mm)], liso(color, 0.35),
                      (Vector(desde) - eje * 4) * mm, (Vector(desde) + eje * 14) * mm, lados=24)
    for o in (cuerpo, tapa):
        o["grupo"] = nombre
    return [cuerpo, tapa]


def planta(pos, radio, mm, color="#5E8C5A", nombre="Planta", semilla=2):
    """Suculenta en roseta (mm): `pos` = centro de la tierra; las hojas salen hacia arriba y afuera."""
    import random
    rnd = random.Random(semilla)
    x, y, z = pos
    objs = []
    bpy.ops.mesh.primitive_cylinder_add(radius=radio * mm, depth=4 * mm, location=(x * mm, y * mm, (z - 2) * mm))
    tierra = bpy.context.active_object
    tierra.name = nombre + "Tierra"
    tierra.data.materials.append(tela("#3B2A1E"))
    objs.append(tierra)
    verde, verde2 = liso(color, 0.45), liso("#7FA77A", 0.5)
    anillos = [(0.0, 5, 0.38, 70), (0.25, 8, 0.55, 55), (0.5, 11, 0.7, 38), (0.75, 13, 0.82, 22)]
    for k, (desfase, n, largo, incl) in enumerate(anillos):
        for j in range(n):
            a = 2 * math.pi * (j + desfase + rnd.uniform(-0.1, 0.1)) / n
            L = radio * largo * rnd.uniform(0.9, 1.1)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=16, ring_count=8)
            h = bpy.context.active_object
            h.name = f"{nombre}Hoja"
            h.scale = (L * mm / 2, L * 0.32 * mm, L * 0.12 * mm)
            h.rotation_euler = (0, -math.radians(incl), a)
            centro = Vector((math.cos(a), math.sin(a), 0)) * (L / 2) * math.cos(math.radians(incl))
            h.location = (Vector((x, y, z + 2 + (L / 2) * math.sin(math.radians(incl)) * 0.9)) + centro) * mm
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            bpy.ops.object.shade_smooth()
            h.data.materials.append(verde if k % 2 else verde2)
            objs.append(h)
    for o in objs:
        o["grupo"] = nombre
    return objs


def lata(pos, mm, color="#C62828", alto=122, radio=33, nombre="Lata"):
    """Lata de gaseosa/cerveza (mm): `pos` = centro de la base."""
    x, y, z = pos
    perfil = [(0, (radio - 4) * mm), (4 * mm, radio * mm), ((alto - 12) * mm, radio * mm), ((alto - 2) * mm, (radio - 5) * mm),
              (alto * mm, (radio - 5) * mm)]
    cuerpo = revolucion(nombre, perfil, metal(color, 0.25), Vector((x, y, z)) * mm, Vector((x, y, z + alto)) * mm)
    tapa = revolucion(nombre + "Tapa", [(0, (radio - 5) * mm), (1 * mm, (radio - 5.5) * mm)], metal("#C9CDD2", 0.2),
                      Vector((x, y, z + alto - 1)) * mm, Vector((x, y, z + alto)) * mm)
    for o in (cuerpo, tapa):
        o["grupo"] = nombre
    return [cuerpo, tapa]


def cartas(pos, tam, mm, rot=(0, 0, 0), color=None, nombre="Cartas", cara="as-pica"):
    """Mazo de cartas (mm): cartas apiladas con un corrimiento apenas visible y la de arriba con su dibujo
    (`cara`: as-pica, as-corazon, dorso-azul o dorso-rojo, de fondos/carta-*.jpg, sin marcas). `pos` = centro de la base."""
    import os
    import random
    w, d, h = tam
    azar, objs, n = random.Random(7), [], max(6, round(h / 0.9))
    for i in range(n):   # capas de ~3 cartas: el canto se ve como un mazo y no como un bloque
        e = h / n
        objs.append(caja_redondeada(f"{nombre}{i}", (w * mm, d * mm, e * 0.86 * mm), liso("#EFEAE0", 0.55), 0.3 * mm,
                                    (azar.uniform(-0.35, 0.35) * mm, azar.uniform(-0.35, 0.35) * mm, (i + 0.5) * e * mm)))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, (h + 0.05) * mm))
    pan = bpy.context.active_object
    pan.name = nombre + "Cara"
    pan.scale = ((w - 0.6) * mm, (d - 0.6) * mm, 1)
    bpy.ops.object.transform_apply(scale=True)
    m = bpy.data.materials.new("Carta")
    m.use_nodes = True
    n_, l_ = m.node_tree.nodes, m.node_tree.links
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tex = n_.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(raiz, "fondos", f"carta-{cara}{'-h' if w > d else ''}.jpg"))
    l_.new(tex.outputs["Color"], n_["Principled BSDF"].inputs["Base Color"])
    n_["Principled BSDF"].inputs["Roughness"].default_value = 0.32
    pan.data.materials.append(m)
    pan["superficie"] = True
    objs.append(pan)
    for o in objs:
        o["grupo"] = nombre
    return _rotar(objs, rot, pos, mm)


def telefono(pos, rot, mm, tam=(75, 160, 8), pantalla="fondos/green-bajo.jpg", nombre="Telefono"):
    """Celular genérico (mm) con una foto en la pantalla: armado acostado (pantalla hacia +Z), después rota `rot`
    (grados XYZ) y se ubica con su centro en `pos`."""
    import os
    w, d, h = tam
    cuerpo = caja_redondeada(nombre, (w * mm, d * mm, h * mm), metal("#2B2D31", 0.35), 7 * mm, (0, 0, 0))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, (h / 2 + 0.05) * mm))
    pan = bpy.context.active_object
    pan.name = nombre + "Pantalla"
    pan.scale = ((w - 5) * mm, (d - 5) * mm, 1)
    bpy.ops.object.transform_apply(scale=True)
    m = bpy.data.materials.new("Pantalla")
    m.use_nodes = True
    n_, l_ = m.node_tree.nodes, m.node_tree.links
    p = n_["Principled BSDF"]
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tex = n_.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(raiz, pantalla))
    l_.new(tex.outputs["Color"], p.inputs["Base Color"])
    em = "Emission Color" if "Emission Color" in p.inputs else "Emission"
    l_.new(tex.outputs["Color"], p.inputs[em])
    if "Emission Strength" in p.inputs:
        p.inputs["Emission Strength"].default_value = 0.6
    p.inputs["Roughness"].default_value = 0.08
    pan.data.materials.append(m)
    pan["superficie"] = True
    objs = [cuerpo, pan]
    for o in objs:
        o["grupo"] = nombre
    return _rotar(objs, rot, pos, mm)


def varilla(desde, hacia, mm, color="#F2F2F2", diam=9.5, nombre="Varilla"):
    """Varilla de alineación (mm) de fibra, de `desde` a `hacia`, con las puntas redondeadas (21/12/2026)."""
    L = (Vector(hacia) - Vector(desde)).length
    r = diam / 2
    perfil = [(0, 0.3 * r), (0.4 * r, 0.8 * r), (r, r), (L - r, r), (L - 0.4 * r, 0.8 * r), (L, 0.3 * r)]
    o = revolucion(nombre, [(d * mm, q * mm) for d, q in perfil], liso(color, 0.35), Vector(desde) * mm,
                   Vector(hacia) * mm, lados=32)
    o["grupo"] = nombre
    return [o]


def fibron(desde, hacia, mm, color="#1A1A1A", nombre="Fibron"):
    """Fibrón indeleble (mm): `desde` = el fondo, `hacia` = la punta (cónica, de 1,4 mm)."""
    L = (Vector(hacia) - Vector(desde)).length
    eje = (Vector(hacia) - Vector(desde)).normalized()
    cuerpo = revolucion(nombre, [(0, 6.0 * mm), ((L - 16) * mm, 6.0 * mm), ((L - 9) * mm, 3.2 * mm),
                                 ((L - 5) * mm, 1.6 * mm), (L * mm, 0.7 * mm)], liso("#E9E9E6", 0.4),
                        Vector(desde) * mm, Vector(hacia) * mm, lados=32)
    tapa = revolucion(nombre + "Fondo", [(0, 6.2 * mm), (22 * mm, 6.2 * mm)], liso(color, 0.35),
                      Vector(desde) * mm, (Vector(desde) + eje * 22) * mm, lados=32)
    for o in (cuerpo, tapa):
        o["grupo"] = nombre
    return [cuerpo, tapa]


def palo(desde, hacia, mm, r_grip=(13.8, 10.8), largo=860, piso_z=0.0, grip="#1C1C1C", nombre="Palo", cabeza=True):
    """Putter acostado (mm): `desde` = el centro de la punta del grip, `hacia` = un punto hacia la cabeza.
    Grip de goma de 270 mm (radio r_grip[0] en la punta a r_grip[1]), varilla de acero y una paleta apoyada en
    el piso (`piso_z`) al final, con la cara hacia arriba. Para productos que van en el grip (21/12/2026)."""
    a = Vector(desde)
    eje = (Vector(hacia) - a).normalized()
    g = revolucion(nombre + "Grip", [(0, (r_grip[0] - 0.6) * mm), (0.6 * mm, r_grip[0] * mm),
                                     (270 * mm, r_grip[1] * mm), (276 * mm, 8.0 * mm)],
                   liso(grip, 0.75), a * mm, (a + eje * 276) * mm, lados=48)
    fin = a + eje * (largo - 40)
    v = revolucion(nombre + "Var", [(0, 7.6 * mm), ((largo - 316) * mm, 4.6 * mm)], metal("#D5D8DC", 0.12),
                   (a + eje * 276) * mm, fin * mm, lados=24)
    lado = Vector((-eje.y, eje.x, 0)).normalized()
    cab = caja_redondeada(nombre + "Cab", (24 * mm, 100 * mm, 18 * mm), metal("#9EA3A8", 0.3), 3 * mm, (0, 0, 0))
    centro = Vector((fin.x, fin.y, piso_z + 9)) + lado * 38
    cab.data.transform(Matrix.Translation(centro * mm) @ Matrix.Rotation(math.atan2(eje.y, eje.x), 4, "Z"))
    cuello = revolucion(nombre + "Cuello", [(0, 4.6 * mm), (1, 4.6 * mm)], metal("#D5D8DC", 0.12),
                        fin * mm, Vector((fin.x, fin.y, piso_z + 14)) * mm, lados=16)
    for o in (g, v, cab, cuello):
        o["grupo"] = nombre
    if not cabeza:   # el palo sigue fuera de cuadro (ej: recogepelotas con el putter para arriba)
        for o in (cab, cuello):
            bpy.data.objects.remove(o)
        return [g, v]
    return [g, v, cab, cuello]


def anillo_joya(pos, mm, r=9.5, nombre="Anillo", rot=(0, 0, 0)):
    """Anillo de oro con una piedra (mm), `pos` = centro, acostado (rot en grados)."""
    bpy.ops.mesh.primitive_torus_add(major_radius=r * mm, minor_radius=1.2 * mm, location=(0, 0, 0),
                                     major_segments=64, minor_segments=16)
    aro = bpy.context.active_object
    aro.name = nombre
    bpy.ops.object.shade_smooth()
    aro.data.materials.append(metal("#E0B44C", 0.18))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=2.4 * mm, location=(0, r * mm, 2.2 * mm))
    piedra = bpy.context.active_object
    piedra.name = nombre + "Piedra"
    m = bpy.data.materials.new("Piedra")
    m.use_nodes = True
    pb = m.node_tree.nodes["Principled BSDF"]
    pb.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1)
    pb.inputs["Roughness"].default_value = 0.02
    pb.inputs["Transmission Weight" if "Transmission Weight" in pb.inputs else "Transmission"].default_value = 1.0
    pb.inputs["IOR"].default_value = 2.4
    piedra.data.materials.append(m)
    M = Matrix.Translation(Vector(pos) * mm) @ Euler([math.radians(x) for x in rot]).to_matrix().to_4x4()
    for o in (aro, piedra):
        o.data.transform(M)
        o["grupo"] = nombre
    return [aro, piedra]


def orientar_producto(obj, rotar=None, pieza=None):
    """Gira el producto (grados XYZ) y/o deja una sola pieza suelta del STL (`pieza` = índice de izquierda a
    derecha en X, ej: un tee del pack de 8) y lo vuelve a centrar y apoyar en z = 0 (21/12/2026)."""
    if rotar is None and pieza is None:
        return
    import bmesh
    if pieza is not None:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        vistos, islas = set(), []
        for v in bm.verts:
            if v.index in vistos:
                continue
            pila, isla = [v], []
            vistos.add(v.index)
            while pila:
                a = pila.pop()
                isla.append(a)
                for e in a.link_edges:
                    b = e.other_vert(a)
                    if b.index not in vistos:
                        vistos.add(b.index)
                        pila.append(b)
            islas.append(isla)
        # una pieza puede venir en varias cáscaras superpuestas (ej: la copa y el cuerpo de un tee): se juntan las
        # islas cuyo centro en X está a menos de 6 mm de la anterior
        islas.sort(key=lambda i: sum(v.co.x for v in i) / len(i))
        piezas, ultimo = [], None
        for isla in islas:
            x = sum(v.co.x for v in isla) / len(isla)
            if ultimo is None or x - ultimo > 6 * obj["escala"]:
                piezas.append([])
            piezas[-1] += isla
            ultimo = x
        quedan = set(piezas[pieza])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in quedan], context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
    if rotar:
        obj.data.transform(Euler([math.radians(a) for a in rotar]).to_matrix().to_4x4())
    pts = [v.co for v in obj.data.vertices]
    mn = Vector([min(p[i] for p in pts) for i in range(3)])
    mx = Vector([max(p[i] for p in pts) for i in range(3)])
    obj.data.transform(Matrix.Translation(-Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))))
    obj.data.update()
    bpy.context.view_layer.update()


def pieza_stl(ruta, pos, mm, color=None, nombre="Pieza", isla=None):
    """Otra pieza del producto desde su STL (ej: los tornillos niveladores), con su centro en XY y apoyo en z como
    vienen en el archivo, corrida a `pos` (mm). Sin `color` usa el filamento del producto. `isla`: de un STL con varias
    piezas sueltas, solo esa (de izquierda a derecha en X), centrada y apoyada en z = 0."""
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    antes = set(bpy.data.objects)
    try:
        bpy.ops.wm.stl_import(filepath=os.path.join(raiz, ruta))
    except AttributeError:
        bpy.ops.import_mesh.stl(filepath=os.path.join(raiz, ruta))
    o = [x for x in bpy.data.objects if x not in antes][0]
    if isla is not None:
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.mesh.separate(type="LOOSE")
        sueltas = sorted((x for x in bpy.data.objects if x not in antes),
                         key=lambda x: sum(v.co.x for v in x.data.vertices) / len(x.data.vertices))
        o = sueltas.pop(isla)
        for x in sueltas:
            bpy.data.objects.remove(x)
        lo, hi = caja_malla(o)
        o.data.transform(Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))))
    o.name = nombre
    o.data.transform(Matrix.Translation(Vector(pos) * mm) @ Matrix.Scale(mm, 4))
    o.data.update()
    o.data.materials.clear()
    o.data.materials.append(liso(color, 0.42) if color else bpy.data.materials["PLA"])
    return [o]


def pieza_scad(scad, variables, pos, mm, color=None, nombre="Pieza"):
    """Otra unidad de un pack que se arma desde su .scad con otras variables (ej: los conos 1 a 5). Sin `color` usa
    el filamento del producto."""
    import os
    import subprocess
    import tempfile
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    stl = os.path.join(tempfile.mkdtemp(), "pieza.stl")
    defs = [a for k, v in (variables or {}).items() for a in ("-D", f'{k}="{v}"' if isinstance(v, str) else f"{k}={v}")]
    subprocess.run(["openscad", "-q", "-o", stl, *defs, os.path.join(raiz, scad)], check=True)
    return pieza_stl(stl, pos, mm, color, nombre)


def correa(puntos, mm, ancho=22, espesor=1.8, color="#22262B", nombre="Correa"):
    """Cinta plana (correa de la bolsa) que sigue `puntos` [x, y, z] en mm; el ancho va en Y."""
    pts = [Vector(p) for p in puntos]
    verts = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = Vector((-t.z, 0, t.x)).normalized() * (espesor / 2)
        for y, s in ((-ancho / 2, -1), (ancho / 2, -1), (ancho / 2, 1), (-ancho / 2, 1)):
            verts.append((p + n * s + Vector((0, y, 0))) * mm)
    caras = [(4 * i + a, 4 * i + (a + 1) % 4, 4 * i + 4 + (a + 1) % 4, 4 * i + 4 + a)
             for i in range(len(pts) - 1) for a in range(4)]
    caras += [(3, 2, 1, 0), tuple(4 * (len(pts) - 1) + a for a in range(4))]
    return [malla(nombre, verts, caras, tela(color), suave=False)]


def guante(mm, centro, z=0.0, solo_dedos=False, color="#E9E7E1", forma=None):
    """Guante de golf puesto en la "mano" del porta guante (silueta de porta-guante-de-golf/comun.scad). `centro`
    es el centro de la silueta en las coordenadas del .scad y `z` lo que se levantó el producto. `solo_dedos`: a
    medio poner. El producto queda adentro a propósito: no pasa por el control de choques."""
    from mathutils.geometry import convex_hull_2d
    # `forma`: la misma mano con otra silueta (soporte-para-guante): dedos, palma, puño, tira, nervios y espesor extra
    F = forma or {}
    extra = F.get("extra", 0.0)
    cuero, costura, velcro = liso(color, 0.62), liso("#B9B6AE", 0.7), liso("#23262B", 0.8)
    piezas = []

    def prisma(circulos, z0, z1, material, radio, nombre="Guante"):
        pts = [Vector((x + r * math.cos(a * math.pi / 24), y + r * math.sin(a * math.pi / 24)))
               for x, y, r in circulos for a in range(48)]
        borde = [pts[i] for i in convex_hull_2d(pts)]
        n = len(borde)
        verts = [Vector(((p.x - centro[0]) * mm, (p.y - centro[1]) * mm, (h + (extra if h > 0 else 0) + z) * mm))
                 for h in (z0, z1) for p in borde]
        caras = [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)]
        caras += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        o = malla(nombre, verts, caras, material, suave=True)
        bev = o.modifiers.new("Bisel", "BEVEL")
        bev.width, bev.segments, bev.limit_method = radio * mm, 5, "ANGLE"
        piezas.append(o)

    def fundir():
        """Une las partes de cuero en una sola pieza lisa (remallado por vóxeles) para que se vea cosida."""
        dg = bpy.context.evaluated_depsgraph_get()
        verts, caras = [], []
        for o in piezas:
            me = o.evaluated_get(dg).to_mesh()
            n = len(verts)
            verts += [v.co.copy() for v in me.vertices]
            caras += [[n + i for i in c.vertices] for c in me.polygons]
            o.evaluated_get(dg).to_mesh_clear()
        for o in piezas:
            bpy.data.objects.remove(o)
        piezas.clear()
        o = malla("Guante", verts, caras, cuero, suave=True)
        mod = o.modifiers.new("Remallar", "REMESH")
        mod.mode, mod.voxel_size, mod.use_smooth_shade = "VOXEL", 0.7 * mm, True
        suave = o.modifiers.new("Suavizar", "SMOOTH")
        suave.factor, suave.iterations = 0.6, 8
        piezas.append(o)

    # dedos: (base, punta, radio), igual que dedo() del .scad y apenas más gordos
    dedos = [((x, 72), (x, 72 + largo), a / 2 + 0.6) for x, largo, a in ((-28, 50, 17), (-9, 60, 17), (10, 56, 17),
                                                                         (28, 44, 15))]
    ang = math.radians(40)
    desde = 0.45 if solo_dedos else 0.0   # a medio poner: el pulgar también entra solo por la punta
    dedos.append(((-38 - 46 * desde * math.sin(ang), 40 + 46 * desde * math.cos(ang)),
                  (-38 - 46 * math.sin(ang), 40 + 46 * math.cos(ang)), 10.4))
    if F:
        dedos = [(tuple(d[0]), tuple(d[1]), d[2]) for d in F["dedos"]]
    for k, (base, punta, r) in enumerate(dedos):
        prisma([(*base, r), (*punta, r - 0.6)], -2.2, 7.2, cuero, 4.4)
    if solo_dedos:
        prisma([(-33, 72, 7.5), (33, 72, 7.5)], -2.3, 7.4, cuero, 3.5)
    else:
        prisma(F.get("palma") or [(-38, 16, 11.5), (38, 16, 11.5), (-34, 70, 9.5), (34, 70, 9.5)], -2.3, 7.6, cuero, 4.5)
        prisma(F.get("puno") or [(-33, 11, 8), (33, 11, 8)], -2.4, 8.2, cuero, 2.5)                  # puño
    fundir()
    for base, punta, _r in dedos:   # costuras sobre los dedos
        ini, fin = ([base[i] + (punta[i] - base[i]) * f for i in (0, 1)] for f in (0.12, 0.85))
        prisma([(ini[0], ini[1], 0.5), (fin[0], fin[1], 0.5)], 6.6, 7.45, costura, 0.25, "GuanteCostura")
    if not solo_dedos:
        prisma(F.get("cierre") or [(-6, 25, 6.5), (43, 25, 6.5)], 6.0, 9.6, velcro, 1.4, "GuanteCierre")   # tira con velcro
        for x, y0, y1 in F.get("nervios") or [(-22, 42, 66), (-3, 42, 66), (16, 42, 66)]:   # nervios del dorso
            prisma([(x, y0, 0.5), (x, y1, 0.5)], 7.0, 7.9, costura, 0.25, "GuanteCostura")
    return piezas


def gorra_puesta(obj, mm, color="#1F2A44", z=0.0, **ranura):
    """La gorra de la escena `gorra` (sin su tee) calzada en el clip, para usarla dentro de `mesa` o `alfombra`."""
    piezas = [o for o in gorra(obj, color_gorra=color, agujero=None, **ranura)[1] if o is not obj]
    for o in piezas:
        o.location.z += z * mm
    return piezas


def utileria(p, mm, k=0, obj=None):
    """Objetos de casa/escritorio para `mesa > props` (tipos nuevos del 18/12/2026)."""
    t = p["tipo"]
    if t == "varilla":
        return varilla(p["desde"], p["hacia"], mm, p.get("color", "#F2F2F2"), p.get("diam", 9.5), f"Varilla{k}")
    if t == "fibron":
        return fibron(p["desde"], p["hacia"], mm, p.get("color", "#1A1A1A"), f"Fibron{k}")
    if t == "palo":
        return palo(p["desde"], p["hacia"], mm, tuple(p.get("r_grip", (13.8, 10.8))), p.get("largo", 860),
                    p.get("piso_z", 0.0), p.get("color", "#1C1C1C"), f"Palo{k}", p.get("cabeza", True))
    if t == "putter":
        partes = putter_parado(p["talon"], p.get("direccion", (1, 0)), mm, p.get("largo", 520))
        for o in partes:
            o["grupo"] = f"Putter{k}"
        return partes
    if t == "anillo":
        return anillo_joya(p["pos"], mm, p.get("r", 9.5), f"Anillo{k}", p.get("rot", (0, 0, 0)))
    if t == "pelota":
        pos = p["pos"]
        centro = (pos[0], pos[1], 21.4 + (pos[2] if len(pos) > 2 else 0))
        bola = pelota(centro, mm, f"P{k}")
        if not p.get("linea"):
            return [bola]
        # línea de fibrón alrededor de la bola (21/12/2026, marcador de línea): aro fino pegado a la superficie
        bpy.ops.mesh.primitive_torus_add(major_radius=21.0 * mm, minor_radius=0.6 * mm, major_segments=96,
                                         minor_segments=8, location=Vector(centro) * mm,
                                         rotation=(math.radians(90), 0, math.radians(p.get("giro_linea", 0))))
        aro = bpy.context.active_object
        aro.name = f"P{k}Linea"
        aro.data.materials.append(liso("#151515", 0.5))
        bola["grupo"] = aro["grupo"] = f"P{k}"
        return [bola, aro]
    if t == "lapiz":
        return lapiz(p["desde"], p["hacia"], mm, p.get("color", "#E8B417"), f"Lapiz{k}")
    if t == "birome":
        return birome(p["desde"], p["hacia"], mm, p.get("color", "#1E4FBF"), f"Birome{k}")
    if t == "planta":
        return planta(p["pos"], p.get("radio", 40), mm, p.get("color", "#5E8C5A"), f"Planta{k}", semilla=k + 2)
    if t == "lata":
        return lata(p["pos"], mm, p.get("color", "#C62828"), p.get("alto", 122), p.get("radio", 33), f"Lata{k}")
    if t == "cartas":
        return cartas(p["pos"], p.get("tam", (63, 88, 20)), mm, p.get("rot", (0, 0, 0)), None,
                      f"Cartas{k}", p.get("cara", "as-pica"))
    if t == "telefono":
        return telefono(p["pos"], p.get("rot", (0, 0, 0)), mm, p.get("tam", (75, 160, 8)),
                        p.get("pantalla", "fondos/green-bajo.jpg"), f"Telefono{k}")
    if t == "scad":   # otra unidad del pack (21/12/2026: conos numerados)
        return pieza_scad(p["scad"], p.get("vars"), p.get("pos", (0, 0, 0)), mm, p.get("color"), f"Cono{k}")
    if t == "stl":
        piezas = pieza_stl(p["ruta"], p.get("pos", (0, 0, 0)), mm, p.get("color"), f"{p.get('nombre', 'Pieza')}{k}", p.get("isla"))
        if p.get("encajada"):   # va roscada/encastrada en el producto: no pasa por el control de choques
            piezas[0]["superficie"] = True
        return piezas
    if t == "caja":   # aparato genérico liso, sin marca (ej: launch monitor)
        o = caja_redondeada(f"Caja{k}", tuple(v * mm for v in p["tam"]), liso(p.get("color", "#2B2F34"), 0.45),
                            p.get("radio", 6) * mm, tuple(v * mm for v in p["pos"]))
        return [o]
    if t == "correa":
        return correa(p["puntos"], mm, p.get("ancho", 22), p.get("espesor", 1.8), p.get("color", "#22262B"),
                      f"Correa{k}")
    if t == "guante":
        piezas = guante(mm, p["centro"], p.get("z", 0.0), p.get("solo_dedos", False), p.get("color", "#E9E7E1"),
                        p.get("forma"))
        for o in piezas:
            o["superficie"] = True   # envuelve al producto a propósito
        return piezas
    if t == "gorra":
        return gorra_puesta(obj, mm, p.get("color", "#1F2A44"), p.get("z", 0.0),
                            **{k_: p[k_] for k_ in ("ranura_z", "ranura_x") if k_ in p})
    if t == "tee":
        o = tee(Vector(p["desde"]) * mm, Vector(p["hacia"]) * mm, mm, p.get("color", "#E2C9A0"))
        if p.get("clavado"):   # va metido a propósito en el producto (ej: base de tee): no es un choque
            o["clavado"] = True
        return [o]
    return None

# ---------- escenas completas: alfombra de putt, mesa navideña, árbol ----------

def alfombra(obj, textura="fondos/hoyo-cenital.jpg", ancho_textura_mm=1500, desplazar=(0.0, 0.0), piso=None,
             ancho_alfombra_mm=600, putter=True, pelotas_sueltas=((-260, -160),), giro_producto=0, hoyo=None,
             fstop=4.0, encuadre_mm=None, props=(), levantar_mm=0, rotar_producto=None, pieza_producto=None,
             encuadrar=(), horizonte=False, cielo=None, agujero=None):
    """Producto apoyado sobre una alfombra de putt (pasto sintético de una foto cenital real, a escala) en el piso
    de madera de un living, con un putter y pelotas. `putter`: el putter sacando la pelota del frente del producto.
    Desde el 21/12/2026: `props` (utilería de `utileria()`: varilla, palo, putter, pelota, tee, telefono...),
    `levantar_mm` (el producto sube o, en negativo, se clava en el pasto) y `rotar_producto` / `pieza_producto`
    (ver orientar_producto). `agujero: [x, y, r]` (mm, 21/12/2026): hoyo en el pasto (y en el piso) para un producto
    enterrado (copa de un hoyo de práctica con `levantar_mm` negativo): el pasto se recorta en ese círculo y queda
    una pared de tierra oscura alrededor."""
    import os
    mm = obj["escala"]
    orientar_producto(obj, rotar_producto, pieza_producto)
    if levantar_mm:
        obj.data.transform(Matrix.Translation((0, 0, levantar_mm * mm)))
        obj.data.update()
    if giro_producto:
        obj.data.transform(Matrix.Rotation(math.radians(giro_producto), 4, "Z"))
        obj.data.update()
    obj["sin_escenario"] = True
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    visibles = [obj]
    pasto = plano("Alfombra", ancho_alfombra_mm * mm, 3000 * mm,
                  foto_material(os.path.join(raiz, textura), ancho_textura_mm, 3000, 0.9, desplazar=desplazar,
                                relieve=0.6), (0, 0, 0.2 * mm), (0, 0, math.radians(90)))
    # el plano mide ancho_alfombra x 3000: las UV se estiran distinto en cada eje -> se corrige con la escala
    mapeo = [n for n in pasto.data.materials[0].node_tree.nodes if n.type == "MAPPING"][0]
    sx, sy, _ = mapeo.inputs["Scale"].default_value
    mapeo.inputs["Scale"].default_value = (sx * ancho_alfombra_mm / 3000, sy, 1)
    visibles.append(pasto)
    if piso:
        suelo = plano("Piso", 4000 * mm, 4000 * mm, foto_material(os.path.join(raiz, piso), 1400, 4000, 0.5),
                      (0, 0, 0), (0, 0, 0))
        visibles.append(suelo)
    if horizonte:   # pasto que sigue hasta lejos (tomas bajas al aire libre): sin esto se ve el fondo gris
        lejos = plano("PisoLejos", 40000 * mm, 40000 * mm,
                      foto_material(os.path.join(raiz, textura), ancho_textura_mm, 40000, 0.9, desplazar=desplazar),
                      (0, 0, -0.5 * mm), (0, 0, 0))
        visibles.append(lejos)
    encuadre = [obj]
    for k, (x, y, *z) in enumerate(pelotas_sueltas or []):   # [x, y] o [x, y, z]: z = altura del apoyo (ej: un canal)
        b = pelota((x, y, 21.4 + (z[0] if z else 0)), mm, f"Suelta{k}")
        visibles.append(b)
    if putter:
        tx, ty = putter if isinstance(putter, (list, tuple)) else (obj.dimensions.x / mm / 2 * -1 + 22, -95)
        partes = putter_parado((tx, ty, 0), (1, 0.15), mm)
        visibles += partes
        encuadre.append(partes[0])
    for k, p in enumerate(props or []):
        extra = utileria(p, mm, k, obj)
        if extra is None:
            raise ValueError(f"alfombra: utilería desconocida {p['tipo']}")
        visibles += extra
    for nombre in encuadrar:
        encuadre += [o for o in visibles if o.name.startswith(nombre)]
    if encuadre_mm:
        encuadre = [caja_encuadre(encuadre_mm, mm)]
    if agujero:
        visibles += perforar(visibles, agujero, mm)
    f = (mm * 234) ** 2
    luz_area("Ventana", (-900 * mm, -500 * mm, 900 * mm), 1600 * f, 500 * mm, (0, 0, 0))
    luz_area("Relleno", (700 * mm, -900 * mm, 400 * mm), 300 * f, 1200 * mm, (0, 0, 0))
    luz_area("Contra", (300 * mm, 900 * mm, 500 * mm), 500 * f, 400 * mm, (0, 0, 0))
    mundo((0.95, 0.9, 0.84), 0.3)
    if cielo:
        cielo_de_fondo(cielo)
    obj["dof"] = fstop
    obj["ancla"] = (0, 0, 0)
    return encuadre, visibles


def perforar(objetos, agujero, mm, profundidad=160):
    """Recorta un círculo (x, y, r en mm) en los planos de pasto y piso (máscara transparente en el material, así
    se ve lo que está enterrado) y pone una pared de tierra oscura alrededor, hasta `profundidad` mm."""
    x, y, r = agujero
    for o in objetos:
        if not o.name.startswith(("Alfombra", "Piso", "PisoLejos", "Mesa")):
            continue
        for mat in o.data.materials:
            n, l = mat.node_tree.nodes, mat.node_tree.links
            salida = n["Material Output"]
            bsdf = salida.inputs["Surface"].links[0].from_socket
            geo = n.new("ShaderNodeNewGeometry")
            plano_xy = n.new("ShaderNodeVectorMath")
            plano_xy.operation = "MULTIPLY"
            plano_xy.inputs[1].default_value = (1, 1, 0)
            dist = n.new("ShaderNodeVectorMath")
            dist.operation = "DISTANCE"
            dist.inputs[1].default_value = (x * mm, y * mm, 0)
            menor = n.new("ShaderNodeMath")
            menor.operation = "LESS_THAN"
            menor.inputs[1].default_value = r * mm
            transp = n.new("ShaderNodeBsdfTransparent")
            mezcla = n.new("ShaderNodeMixShader")
            l.new(geo.outputs["Position"], plano_xy.inputs[0])
            l.new(plano_xy.outputs["Vector"], dist.inputs[0])
            l.new(dist.outputs["Value"], menor.inputs[0])
            l.new(menor.outputs["Value"], mezcla.inputs["Fac"])
            l.new(bsdf, mezcla.inputs[1])
            l.new(transp.outputs["BSDF"], mezcla.inputs[2])
            l.new(mezcla.outputs["Shader"], salida.inputs["Surface"])
    # pared de tierra: tubo abierto arriba (sin tapa, si no taparía el hoyo) con fondo
    lados, rr = 72, (r + 0.8) * mm
    verts = [Vector(((x * mm) + rr * math.cos(2 * math.pi * k / lados), (y * mm) + rr * math.sin(2 * math.pi * k / lados),
                     z * mm)) for z in (-profundidad, 0) for k in range(lados)]
    caras = [(k, (k + 1) % lados, (k + 1) % lados + lados, k + lados) for k in range(lados)]
    caras.append(tuple(range(lados - 1, -1, -1)))
    tierra = malla("Tierra", verts, caras, liso("#2B2118", 0.95))
    return [tierra]


def adorno(p, mm, k, obj):
    """Utilería de mesa: adornos de fiestas (regalo, esfera, rama, vela) o cualquier cosa de utileria()."""
    t, pos = p["tipo"], p.get("pos", (0, 0, 0))
    if t == "regalo":
        return regalo(pos, p.get("tam", (90, 90, 70)), p.get("color", "#B3121F"), p.get("cinta", "#E9D9A6"), mm,
                      p.get("giro", 0))
    if t == "esfera":
        r = p.get("r", 30)
        z = pos[2] if len(pos) > 2 else r
        partes = list(esfera_navidad((pos[0], pos[1], z), r, p.get("color", "#B3121F"), mm))
        if len(pos) > 2:   # colgada: hilo dorado hacia arriba
            largo = p.get("hilo", 60)
            partes.append(revolucion("Hilo", [(0, 0.5 * mm), (largo * mm, 0.5 * mm)], metal("#D9A93A", 0.3),
                                     Vector((pos[0], pos[1], z + r)) * mm, Vector((pos[0], pos[1], z + r + largo)) * mm,
                                     lados=6))
        return partes
    if t == "rama":
        return list(rama_pino(p["desde"], p["hacia"], mm, p.get("aguja", 22), semilla=k + 1))
    if t == "vela":
        alto = p.get("alto", 90)
        return [revolucion("Vela", [(0, 30 * mm), (alto * mm, 30 * mm)], liso("#F3EEE2", 0.5), Vector(pos) * mm,
                           (Vector(pos) + Vector((0, 0, alto))) * mm)]
    extra = utileria(p, mm, k, obj)
    if extra is None:
        raise ValueError(f"utilería desconocida: {t}")
    return list(extra)


def rama_colgante(obj, rama, mm):
    """Rama de pino de la que cuelga el producto (adornos para el árbol), con un hilo hasta la argolla."""
    partes = list(rama_pino(rama["desde"], rama["hacia"], mm, rama.get("aguja", 24), densidad=11, semilla=7))
    if rama.get("hilo"):
        # la argolla puede no estar en el centro (gorro con la punta ladeada): el hilo sale del punto más alto
        tope = max(v.co.z for v in obj.data.vertices)
        punta = [v.co for v in obj.data.vertices if v.co.z > tope - 2 * mm]
        cx, cy = (sum(c[i] for c in punta) / len(punta) for i in (0, 1))
        z0 = tope - 0.1 * mm
        partes.append(revolucion("HiloP", [(0, 0.6 * mm), (rama["hilo"] * mm, 0.6 * mm)], metal("#D9A93A", 0.3),
                                 Vector((cx, cy, z0)), Vector((cx, cy, z0 + rama["hilo"] * mm)), lados=6))
    for k, r2 in enumerate(rama.get("otras", [])):
        partes += rama_pino(r2["desde"], r2["hacia"], mm, r2.get("aguja", 24), densidad=10, semilla=11 + k)
    return partes


def mesa(obj, textura="fondos/madera-oscura.jpg", ancho_textura_mm=900, desplazar=(0.0, 0.0), pared="#1E3A2C",
         props=(), luces=True, fstop=2.8, giro_producto=0, levantar_mm=0, rama=None, luz=1.0, encuadrar=(),
         encuadre_mm=None, fondo_mm=900, rotar_producto=None, pieza_producto=None):
    """Producto sobre una mesa o repisa de madera (foto real como textura) contra una pared, con adornos 3D de
    fiestas (`props`: [{tipo: regalo|esfera|pelota|vela, pos: [x, y, z], ...}]) y lucecitas desenfocadas atrás."""
    import os
    mm = obj["escala"]
    orientar_producto(obj, rotar_producto, pieza_producto)
    if giro_producto:
        obj.data.transform(Matrix.Rotation(math.radians(giro_producto), 4, "Z"))
        obj.data.update()
    if levantar_mm:
        obj.data.transform(Matrix.Translation((0, 0, levantar_mm * mm)))
        obj.data.update()
    obj["sin_escenario"] = True
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tabla = plano("Mesa", 3000 * mm, 3000 * mm,
                  foto_material(os.path.join(raiz, textura), ancho_textura_mm, 3000, 0.55, desplazar=desplazar),
                  (0, 0, 0), (0, 0, 0))
    muro = plano("Pared", 5000 * mm, 4000 * mm, pintura(pared), (0, fondo_mm * mm, 0), (math.radians(90), 0, 0))
    visibles, encuadre = [obj, tabla, muro], [obj]
    for k, p in enumerate(props or []):
        visibles += adorno(p, mm, k, obj)
    if rama:
        visibles += rama_colgante(obj, rama, mm)
    if luces:
        visibles += lucecitas(mm, (0, fondo_mm - 40, 260), 1800, 650, n=70, fuerza=25)
    f = (mm * 200) ** 2
    luz_area("Ventana", (-700 * mm, -600 * mm, 700 * mm), 1300 * f * luz, 450 * mm, (0, 0, 40 * mm))
    luz_area("Relleno", (650 * mm, -800 * mm, 250 * mm), 260 * f * luz, 1000 * mm, (0, 0, 0))
    luz_area("Calida", (250 * mm, 150 * mm, 600 * mm), 220 * f * luz, 600 * mm, (0, 0, 0), (1, 0.75, 0.45))
    mundo((0.9, 0.82, 0.72), 0.12)
    obj["dof"] = fstop
    obj["ancla"] = (0, 0, 0)
    for nombre in encuadrar:
        encuadre += [o for o in visibles if o.name.startswith(nombre)]
    if encuadre_mm:
        encuadre = [caja_encuadre(encuadre_mm, mm)]
    return encuadre, visibles


ESCENAS.update({"alfombra": alfombra, "mesa": mesa})

def agua(color="#3FA7C9"):
    """Agua de pileta: transparente con un poco de color y ondas suaves (relieve de ruido)."""
    m = bpy.data.materials.new("Agua")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    p.inputs["Base Color"].default_value = hex_a_lineal(color)
    p.inputs["Roughness"].default_value = 0.04
    p.inputs["IOR"].default_value = 1.33
    tr = "Transmission Weight" if "Transmission Weight" in p.inputs else "Transmission"
    p.inputs[tr].default_value = 0.92
    coord = n.new("ShaderNodeTexCoord")
    ruido = n.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 3.0
    ruido.inputs["Detail"].default_value = 4.0
    rel = n.new("ShaderNodeBump")
    rel.inputs["Strength"].default_value = 0.35
    l.new(coord.outputs["Object"], ruido.inputs["Vector"])
    l.new(ruido.outputs["Fac"], rel.inputs["Height"])
    l.new(rel.outputs["Normal"], p.inputs["Normal"])
    return m


def azulejos(color="#8FD3E8", junta="#E9F4F7", tam_mm=50, mm=1.0):
    m = bpy.data.materials.new("Azulejos")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    lad = n.new("ShaderNodeTexBrick")
    lad.inputs["Color1"].default_value = hex_a_lineal(color)
    lad.inputs["Color2"].default_value = hex_a_lineal(color)
    lad.inputs["Mortar"].default_value = hex_a_lineal(junta)
    lad.inputs["Scale"].default_value = 1 / (tam_mm * mm)
    lad.inputs["Mortar Size"].default_value = 0.03
    lad.offset = 0.0
    l.new(coord.outputs["Object"], lad.inputs["Vector"])
    l.new(lad.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.35
    return m


def pileta(obj, nivel_mm=110, profundidad_mm=600, color_agua="#3FA7C9", fstop=5.0, borde=True, hdri=None,
           hdri_giro=0, exposicion=0.0):
    """Producto flotando en una pileta (18/12/2026, hoyo flotante): agua transparente con ondas a `nivel_mm` sobre la
    base del producto, fondo de azulejos celestes y, opcional, el borde de la pileta atrás. Luz de sol de verano."""
    mm = obj["escala"]
    obj["sin_escenario"] = True
    visibles = [obj]
    y_borde = 1225 if borde else 4000
    sup = plano("PisoAgua", 8000 * mm, 8000 * mm, agua(color_agua), (0, (y_borde - 4000) * mm, nivel_mm * mm), (0, 0, 0))
    sup["superficie"] = True
    fondo = plano("PisoPileta", 8000 * mm, 8000 * mm, azulejos(mm=mm), (0, 0, (nivel_mm - profundidad_mm) * mm), (0, 0, 0))
    fondo["superficie"] = True
    visibles += [sup, fondo]
    if borde:   # borde de la pileta (piedra clara) lejos, atrás
        b = caja_redondeada("PiedraBorde", (6000 * mm, 350 * mm, 110 * mm), liso("#E6DFD2", 0.8), 4 * mm,
                            (0, 1400 * mm, (nivel_mm + 45) * mm))
        b["superficie"] = True
        pared = plano("ParedPileta", 6000 * mm, profundidad_mm * mm, azulejos(mm=mm), (0, 1225 * mm, (nivel_mm - profundidad_mm / 2) * mm),
                      (math.radians(90), 0, 0))
        pared["superficie"] = True
        solado = plano("PisoSolado", 8000 * mm, 4000 * mm, liso("#D9D2C3", 0.85), (0, 3225 * mm, (nivel_mm + 100) * mm), (0, 0, 0))
        solado["superficie"] = True
        visibles += [b, pared, solado]
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 3000 * mm))
    sol = bpy.context.active_object
    sol.data.energy = 4.5
    sol.data.angle = math.radians(2)
    sol.rotation_euler = (math.radians(35), 0, math.radians(-30))
    if hdri:   # cielo y árboles de verdad reflejados en el agua
        obj["foto_real"], obj["exposicion"] = True, exposicion
        sol.data.energy = 1.5
        cielo_hdri(hdri, hdri_giro)
    else:
        mundo((0.62, 0.8, 0.98), 1.5)
    obj["dof"] = fstop
    obj["ancla"] = (0, 0, 0)
    return [obj], visibles


ESCENAS["pileta"] = pileta


# ---------- escena "real" (22/12/2026): luz de un lugar fotografiado, pasto de verdad y plantas escaneadas ----------
def _asset(nombre, archivo):
    import os
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(raiz, "descargas", "polyhaven", nombre, archivo)   # lo baja antes agente/assets3d.py


def cielo_hdri(nombre, giro=0, fuerza=1.0, color=1.0):
    """Ilumina y rodea la escena con una foto 360° (HDRI) de un lugar real."""
    m = bpy.context.scene.world or bpy.data.worlds.new("Mundo")
    bpy.context.scene.world = m
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    env, mapa, coord = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexCoord")
    env.image = bpy.data.images.load(_asset(nombre, f"{nombre}.hdr"))
    mapa.inputs["Rotation"].default_value = (0, 0, math.radians(giro))
    l.new(coord.outputs["Generated"], mapa.inputs["Vector"])
    l.new(mapa.outputs["Vector"], env.inputs["Vector"])
    tono = n.new("ShaderNodeHueSaturation")   # color < 1: balance de blancos para interiores de luz muy cálida
    tono.inputs["Saturation"].default_value = color
    l.new(env.outputs["Color"], tono.inputs["Color"])
    l.new(tono.outputs["Color"], n["Background"].inputs["Color"])
    n["Background"].inputs["Strength"].default_value = fuerza


def planta_real(pos, radio, mm, modelo="potted_plant_04", giro=0, nombre="Planta"):
    """Suculenta escaneada con su tierra y piedritas (sin la maceta del escaneo). `pos` = centro de la tierra;
    `radio` = radio de la tierra en mm."""
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=_asset(modelo, f"{modelo}.gltf"))
    partes = []
    for o in [o for o in bpy.data.objects if o not in antes]:
        if o.type != "MESH" or o.name.split(".")[0].endswith("_pot"):
            bpy.data.objects.remove(o)
        else:
            o.data.transform(o.matrix_world)
            o.parent, o.matrix_world = None, Matrix.Identity(4)
            partes.append(o)
    suelo = [v.co for o in partes if "plant" not in o.name.split("_")[-1] for v in o.data.vertices]
    r0 = max(max(abs(c.x), abs(c.y)) for c in suelo)
    z0 = sorted(c.z for c in suelo)[len(suelo) // 2]
    k = radio * mm / r0
    for i, o in enumerate(partes):
        o.data.transform(Matrix.Translation(Vector(pos) * mm) @ Matrix.Rotation(math.radians(giro), 4, "Z")
                         @ Matrix.Scale(k, 4) @ Matrix.Translation((0, 0, -z0)))
        o.data.update()
        o.name, o["grupo"] = f"{nombre}{i}", nombre   # planta, tierra y piedras se mueven juntas
    return partes


def madera_pbr(nombre, ancho_mm, tam_plano_mm, brillo=1.0, color=1.0):
    m = bpy.data.materials.new("Madera")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p, coord, mapa = n["Principled BSDF"], n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    mapa.inputs["Scale"].default_value = (tam_plano_mm / ancho_mm,) * 2 + (1,)
    l.new(coord.outputs["UV"], mapa.inputs["Vector"])
    im = {}
    for archivo in ("color", "rugosidad", "normal"):
        im[archivo] = n.new("ShaderNodeTexImage")
        im[archivo].image = bpy.data.images.load(_asset(nombre, f"{archivo}.jpg"))
        if archivo != "color":
            im[archivo].image.colorspace_settings.name = "Non-Color"
        l.new(mapa.outputs["Vector"], im[archivo].inputs["Vector"])
    tono, nor = n.new("ShaderNodeHueSaturation"), n.new("ShaderNodeNormalMap")
    tono.inputs["Value"].default_value, tono.inputs["Saturation"].default_value = brillo, color
    l.new(im["color"].outputs["Color"], tono.inputs["Color"])
    l.new(tono.outputs["Color"], p.inputs["Base Color"])
    l.new(im["rugosidad"].outputs["Color"], p.inputs["Roughness"])
    l.new(im["normal"].outputs["Color"], nor.inputs["Color"])
    l.new(nor.outputs["Normal"], p.inputs["Normal"])
    return m


def _verde(oscuro, claro):
    """Material del pasto: cada hebra con su verde (atributo `tono`), más oscura al pie, y deja pasar algo de luz."""
    m = bpy.data.materials.new("Hebra")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    p, at, mezcla, pie = (n["Principled BSDF"], n.new("ShaderNodeAttribute"), n.new("ShaderNodeMix"),
                          n.new("ShaderNodeHueSaturation"))
    at.attribute_name = "tono"   # R = variación de la hebra, G = altura (0 pie, 1 punta)
    sep = n.new("ShaderNodeSeparateColor")
    l.new(at.outputs["Color"], sep.inputs["Color"])
    mezcla.data_type = "RGBA"
    mezcla.inputs[6].default_value, mezcla.inputs[7].default_value = hex_a_lineal(oscuro), hex_a_lineal(claro)
    l.new(sep.outputs["Red"], mezcla.inputs["Factor"])
    l.new(mezcla.outputs[2], pie.inputs["Color"])
    rango = n.new("ShaderNodeMapRange")
    rango.inputs["To Min"].default_value, rango.inputs["To Max"].default_value = 0.45, 1.15
    l.new(sep.outputs["Green"], rango.inputs["Value"])
    l.new(rango.outputs["Result"], pie.inputs["Value"])
    l.new(pie.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.5
    trans, suma = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
    suma.inputs["Fac"].default_value = 0.35
    l.new(pie.outputs["Color"], trans.inputs["Color"])
    l.new(p.outputs["BSDF"], suma.inputs[1])
    l.new(trans.outputs["BSDF"], suma.inputs[2])
    l.new(suma.outputs["Shader"], n["Material Output"].inputs["Surface"])
    return m


def _hebras(nombre, lado, alto, por_cm2, ancho, inclina, mm, material, semilla, tapado=None):
    """Malla con hebras de pasto (3 tramos que se curvan) en un cuadrado de `lado` mm centrado en 0,0."""
    import numpy as np
    rng = np.random.default_rng(semilla)
    n = int(lado * lado / 100 * por_cm2)
    x, y = rng.uniform(-lado / 2, lado / 2, n), rng.uniform(-lado / 2, lado / 2, n)
    if tapado is not None:
        queda = ~tapado(x, y)
        x, y = x[queda], y[queda]
        n = len(x)
    h, g = alto * rng.uniform(0.6, 1.0, n), rng.uniform(0, 2 * np.pi, n)
    vuelco, w = h * inclina * rng.uniform(0.2, 1.0, n), ancho * rng.uniform(0.7, 1.2, n) / 2
    dx, dy = np.cos(g), np.sin(g)
    v = np.empty((n, 7, 3), np.float32)
    for i, (f, an) in enumerate(((0, 1.0), (0.4, 0.95), (0.75, 0.7))):
        cx, cy, z = x + dx * vuelco * f * f, y + dy * vuelco * f * f, h * f
        v[:, 2 * i] = np.stack([cx - dy * w * an, cy + dx * w * an, z], 1)
        v[:, 2 * i + 1] = np.stack([cx + dy * w * an, cy - dx * w * an, z], 1)
    v[:, 6] = np.stack([x + dx * vuelco, y + dy * vuelco, h], 1)
    base = (np.arange(n) * 7)[:, None]
    tri = np.array([0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4, 4, 5, 6])
    idx = (base + tri).reshape(-1)
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(n * 7)
    me.vertices.foreach_set("co", (v * mm).reshape(-1))
    me.loops.add(len(idx))
    me.loops.foreach_set("vertex_index", idx.astype(np.int32))
    me.polygons.add(len(idx) // 3)
    me.polygons.foreach_set("loop_start", np.arange(0, len(idx), 3, dtype=np.int32))
    me.update(calc_edges=True)
    tono = me.color_attributes.new("tono", "FLOAT_COLOR", "POINT")
    c = np.ones((n, 7, 4), np.float32)
    c[:, :, 0] = rng.beta(2, 2, n)[:, None]
    c[:, :, 1] = np.array([0, 0, 0.4, 0.4, 0.75, 0.75, 1.0])
    tono.data.foreach_set("color", c.reshape(-1))
    me.materials.append(material)
    return me


def pasto_real(mm, tam, alto, por_cm2, centro=(0, 0), z=0.0, oscuro="#2B5418", claro="#7CA63A", ancho=0.9,
               inclina=0.7, baldosa=250, despejar=(), nombre="Alfombra", agujero=None, silueta=None):
    """Pasto hebra por hebra en un rectángulo `tam` [x, y] mm. Se arma con baldosas repetidas y giradas (liviano); las
    que tocan una zona de `despejar` ([x, y, medio_ancho, medio_fondo] mm) se hacen aparte, sin hebras ahí. `agujero`
    ([x, y, r]) deja un hoyo y `silueta` (un objeto) saca solo las hebras que quedarían debajo de él o lo pincharían."""
    import numpy as np
    zonas, arbol = [list(d) for d in despejar], None
    if agujero:
        zonas.append([agujero[0], agujero[1], agujero[2] + 5, agujero[2] + 5, "agujero"])
    if silueta is not None:
        from mathutils.bvhtree import BVHTree
        vs = [v.co for v in silueta.data.vertices]
        x0, x1 = min(v.x for v in vs) / mm, max(v.x for v in vs) / mm
        y0, y1 = min(v.y for v in vs) / mm, max(v.y for v in vs) / mm
        arbol = BVHTree.FromPolygons(vs, [p.vertices for p in silueta.data.polygons])
        zonas.append([(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 4, (y1 - y0) / 2 + 4, "silueta"])

    def pisa(x, y):
        """¿Hay producto justo arriba de esta hebra (o de donde se inclina)?"""
        r = 0.45 * alto
        for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)):
            toca = arbol.ray_cast(Vector(((x + dx) * mm, (y + dy) * mm, (z - 1) * mm)), Vector((0, 0, 1)), (alto + 1.5) * mm)
            if toca[0] is not None:
                return True
        return False
    tierra = bpy.data.materials.new("Tierra")
    tierra.use_nodes = True
    p = tierra.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = [c * 0.35 for c in hex_a_lineal(oscuro)[:3]] + [1]
    p.inputs["Roughness"].default_value = 1.0
    if "Specular IOR Level" in p.inputs:
        p.inputs["Specular IOR Level"].default_value = 0.0
    suelo = plano(nombre, tam[0] * mm, tam[1] * mm, tierra, (centro[0] * mm, centro[1] * mm, z * mm), (0, 0, 0))
    verde = _verde(oscuro, claro)
    comunes = [_hebras(f"Hebras{i}", baldosa, alto, por_cm2, ancho, inclina, mm, verde, 10 + i) for i in range(3)]
    nx, ny = (max(1, round(t / baldosa)) for t in tam)
    objetos, rng = [suelo], np.random.default_rng(5)
    for i in range(nx):
        for j in range(ny):
            cx, cy = (centro[0] + (i - (nx - 1) / 2) * baldosa, centro[1] + (j - (ny - 1) / 2) * baldosa)
            cerca = [d for d in zonas if abs(cx - d[0]) < d[2] + baldosa / 2 and abs(cy - d[1]) < d[3] + baldosa / 2]
            if cerca:
                def tapado(x, y, cerca=cerca, cx=cx, cy=cy):
                    r = np.zeros(len(x), bool)
                    for d in cerca:
                        caja = (abs(x + cx - d[0]) < d[2]) & (abs(y + cy - d[1]) < d[3])
                        if len(d) == 4:
                            r |= caja
                        elif d[4] == "agujero":
                            r |= np.hypot(x + cx - agujero[0], y + cy - agujero[1]) < agujero[2]
                        else:
                            for i in np.nonzero(caja & ~r)[0]:
                                r[i] = pisa(float(x[i] + cx), float(y[i] + cy))
                    return r
                malla_, giro = _hebras("HebrasU", baldosa, alto, por_cm2, ancho, inclina, mm, verde, 100 + i * 37 + j,
                                       tapado), 0
            else:
                malla_, giro = comunes[int(rng.integers(3))], int(rng.integers(4)) * math.pi / 2
            o = bpy.data.objects.new(f"{nombre}H", malla_)
            o.location, o.rotation_euler = (cx * mm, cy * mm, z * mm), (0, 0, giro)
            bpy.context.collection.objects.link(o)
            objetos.append(o)
    return objetos


def real(obj, hdri="limpopo_golf_course", hdri_giro=0, fuerza=1.0, hdri_color=1.0, pasto=None, madera=None, madera_mm=900,
         madera_brillo=1.0, madera_color=1.0, mesa_mm=(1400, 700), mesa_centro=(0, 0), pelotas=(), props=(), fstop=4.0, encuadre_mm=None, levantar_mm=0,
         rotar_producto=None, pieza_producto=None, giro_producto=0, ventana=0.0, sol=None, exposicion=0.0, madera_z=0.0, muro=None, rama=None, encuadrar=(),
         agujero=None):
    """Producto real en un lugar real: `hdri` da la luz, los reflejos y el fondo; el piso es `pasto` (uno o varios
    {tam: [x, y], alto, por_cm2...} de pasto_real) y/o una mesa de `madera`. `ventana`: luz extra suave de costado. `madera_z`: altura
    del piso si el pasto va encima (alfombra de putt). `muro` {y, color}: pared atrás (o donde va colgado). `rama`,
    `encuadrar` y `agujero`: igual que en mesa() y alfombra()."""
    mm = obj["escala"]
    orientar_producto(obj, rotar_producto, pieza_producto)
    m = Matrix.Translation((0, 0, levantar_mm * mm)) @ Matrix.Rotation(math.radians(giro_producto), 4, "Z")
    obj.data.transform(m)
    obj.data.update()
    obj["sin_escenario"] = True
    obj["foto_real"], obj["exposicion"] = True, exposicion
    visibles = [obj]
    if madera:
        tabla = plano("Mesa", mesa_mm[0] * mm, mesa_mm[1] * mm, madera_pbr(madera, madera_mm, 1, madera_brillo, madera_color),
                      (mesa_centro[0] * mm, mesa_centro[1] * mm, madera_z * mm), (0, 0, 0))
        mapa = next(n for n in tabla.data.materials[0].node_tree.nodes if n.type == "MAPPING")
        mapa.inputs["Scale"].default_value = (mesa_mm[0] / madera_mm, mesa_mm[1] / madera_mm, 1)
        visibles.append(tabla)
    if pasto:
        capas = pasto if isinstance(pasto, list) else [pasto]
        for i, c in enumerate(capas):
            c = dict(c)
            if c.pop("despejar_producto", False):   # sin hebras debajo del producto: no lo atraviesan
                x0, y0, *_ = [min(v.co[j] for v in obj.data.vertices) / mm for j in range(3)]
                x1, y1, *_ = [max(v.co[j] for v in obj.data.vertices) / mm for j in range(3)]
                c["despejar"] = [*c.get("despejar", []), ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)]
            if c.pop("silueta", False):
                c["silueta"] = obj
            visibles += pasto_real(mm, nombre=f"Alfombra{i}", agujero=agujero, **c)[:1]   # las hebras no cuentan como choque
    if agujero:
        visibles += perforar(visibles, agujero, mm)
    if muro:
        visibles.append(plano("Pared", 5000 * mm, 4000 * mm, pintura(muro.get("color", "#EFE6D8")), (0, muro["y"] * mm, 0),
                              (math.radians(90), 0, 0)))
    for k, (x, y, *zz) in enumerate(pelotas):
        visibles.append(pelota((x, y, 21.3 + (zz[0] if zz else 0)), mm, f"Suelta{k}", detalle=7))
    for k, p in enumerate(props or []):
        if p["tipo"] == "planta_real":
            visibles += planta_real(p["pos"], p.get("radio", 45), mm, p.get("modelo", "potted_plant_04"),
                                    p.get("giro", 0), f"Planta{k}")
        else:
            nuevos = adorno(p, mm, k, obj)
            if p["tipo"] == "pelota":   # que no estén todas giradas igual
                nuevos[0].rotation_euler = (k * 1.7, k * 2.3, k * 0.9)
            visibles += nuevos
    if rama:
        visibles += rama_colgante(obj, rama, mm)
    cielo_hdri(hdri, hdri_giro, fuerza, hdri_color)
    if sol:   # [x, y, z, fuerza]: refuerza la dirección de la luz del lugar
        d = bpy.data.lights.new("Sol", "SUN")
        d.energy, d.angle, d.color = sol[3], math.radians(3), (1, 0.93, 0.82)
        o = bpy.data.objects.new("Sol", d)
        bpy.context.collection.objects.link(o)
        o.rotation_euler = Vector(sol[:3]).to_track_quat("Z", "Y").to_euler()
    if ventana:
        f = (mm * 200) ** 2
        luz_area("Ventana", (-700 * mm, -500 * mm, 650 * mm), 900 * f * ventana, 600 * mm, (0, 0, 40 * mm))
    obj["dof"], obj["ancla"] = fstop, (0, 0, 0)
    if encuadre_mm:
        return [caja_encuadre(encuadre_mm, mm)], visibles
    return [obj] + [o for nombre in encuadrar for o in visibles if o.name.startswith(nombre)], visibles


ESCENAS["real"] = real
