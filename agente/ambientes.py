"""Ambientes de la escena "real" (22/12/2026): combinaciones ya calibradas de luz de un lugar de verdad (HDRI) y mesa o
piso escaneados, todo de Poly Haven (CC0). Los usa agente/realista.py para pasar las tomas viejas a fotos realistas."""

MESA = dict(mesa_mm=[2600, 1800], mesa_centro=[0, -100], ventana=0.4)

MESAS = {
    "living": dict(MESA, hdri="lythwood_room", hdri_color=0.5, exposicion=-0.25, madera="wood_table_001", madera_mm=1100,
                   madera_brillo=1.1, madera_color=0.6),
    "biblioteca": dict(MESA, hdri="reading_room", hdri_giro=180, hdri_color=0.8, exposicion=-0.45, madera="wood_table_worn",
                       madera_mm=1200, madera_brillo=1.2, madera_color=0.9),
    "loft": dict(MESA, hdri="photo_studio_loft_hall", hdri_color=0.5, exposicion=-0.95, madera="oak_veneer_01", madera_mm=1500),
    "nordico": dict(MESA, hdri="cayley_interior", hdri_color=0.6, exposicion=-0.2, madera="white_oak_veneer", madera_mm=1500),
    "cocina": dict(MESA, hdri="kiara_interior", hdri_color=0.35, exposicion=-0.95, madera="marble_01", madera_mm=1500),
    "club": dict(MESA, hdri="wooden_lounge", hdri_color=0.55, exposicion=-0.7, madera="walnut_veneer", madera_mm=1500),
    "cafe": dict(MESA, hdri="comfy_cafe", hdri_color=0.6, exposicion=-0.2, madera="terrazzo_tiles", madera_mm=1200),
    "navidad": dict(MESA, hdri="christmas_photo_studio_04", hdri_color=0.7, exposicion=-0.2, madera="wood_table", madera_mm=1200),
    "navidad2": dict(MESA, hdri="christmas_photo_studio_01", hdri_color=0.55, exposicion=-0.4, madera="wood_planks", madera_mm=1400),
}

_ALF = dict(mesa_mm=[4200, 3600], mesa_centro=[0, 0], madera_z=-4.2, ventana=0.6)
PISOS = {   # alfombra de putt sobre el piso de una casa
    "piso-living": dict(_ALF, hdri="lythwood_room", hdri_color=0.45, exposicion=-0.4, madera="wood_floor", madera_mm=1000,
                        madera_brillo=1.1, madera_color=0.8),
    "piso-loft": dict(_ALF, hdri="photo_studio_loft_hall", hdri_color=0.5, exposicion=-0.95, madera="herringbone_parquet",
                      madera_mm=1300),
    "piso-biblioteca": dict(_ALF, hdri="reading_room", hdri_giro=180, hdri_color=0.7, exposicion=-0.4,
                            madera="laminate_floor_02", madera_mm=1400),
}
ALFOMBRA = dict(alto=6, por_cm2=55, ancho=0.8, inclina=0.6, z=-4, oscuro="#2F7A2C", claro="#79B455", silueta=True)
GREEN = dict(tam=[4000, 4000], alto=4.5, por_cm2=110, ancho=0.6, z=-3, oscuro="#34661F", claro="#8DBB4C", silueta=True)
LEJOS = dict(tam=[5000, 5000], alto=22, por_cm2=2.5, ancho=3, z=-4, baldosa=300)
# giro del cielo para una cámara con giro 0 (a cada toma se le resta su giro): el sol entra de costado y un poco de atrás de la cámara (de frente lava el
# color y de contraluz lo apaga)
CANCHAS = {
    "green": dict(hdri="limpopo_golf_course", hdri_giro=20, exposicion=0.1),
    "green-tarde": dict(hdri="limpopo_golf_course", hdri_giro=40, exposicion=0.1),
    "green-lago": dict(hdri="limpopo_golf_course", hdri_giro=5, exposicion=0.1),
}
