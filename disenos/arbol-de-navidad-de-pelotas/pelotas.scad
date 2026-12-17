// Pelotas (solo para las fotos, no se imprimen)
include <comun.scad>
include <hoyuelos.scad>
for (k = [0:filas - 1]) for (i = [0:n(k) - 1]) translate(centro_bola(k, i)) rotate([k * 30, i * 50, 0]) pelota_golf(bola);
