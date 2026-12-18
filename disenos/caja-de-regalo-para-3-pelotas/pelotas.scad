// Pelotas y tees (solo para las fotos)
include <comun.scad>
include <hoyuelos.scad>
for (i = [0:2]) translate([-il / 2 + 22 + 23 + i * 46, 0, e + bola / 2]) rotate([i * 50, 20, 0]) pelota_golf(bola);
// tees acostados A LO ANCHO en el lugar para tees (22 x 47 mm), copas alternadas, apoyados en el piso de la caja.
// (18/12: antes iban a lo largo y atravesaban el separador y la primera pelota; control de choques de en_uso.py)
inclina = asin((5.5 - 0.6) / 46);
for (t = [[-il / 2 + 6.5, 1], [-il / 2 + 14.5, -1]]) translate([t[0], -23 * t[1], e + 0.6])
    rotate([-t[1] * (90 - inclina), 0, 0]) {
        cylinder(r1 = 0.6, r2 = 2.6, h = 40, $fn = 16); translate([0, 0, 40]) cylinder(r1 = 2.6, r2 = 5.5, h = 6, $fn = 24);
    }
