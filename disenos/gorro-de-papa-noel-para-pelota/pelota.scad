// Pelota (solo para las fotos)
include <comun.scad>
include <hoyuelos.scad>
// 18/12: 2,5 mm más abajo que zb: el cono interior del gorro no deja subir la pelota hasta zb (se metía 1,8 mm en el
// gorro; control de choques de agente/en_uso.py). Queda solo el apriete de la banda (ri < radio de la pelota).
translate([0, 0, zb - 2.5]) pelota_golf(bola);
