// Pelotas cargadas (solo para las fotos)
include <comun.scad>
include <hoyuelos.scad>
for (i = [0:4]) let(x = bola / 2 + 3 + i * (bola + 0.5)) translate([x, 0, z_bola(x)]) rotate([i * 40, i * 20, 0]) pelota_golf(bola);
