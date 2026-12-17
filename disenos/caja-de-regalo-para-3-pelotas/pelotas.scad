// Pelotas y tees (solo para las fotos)
include <comun.scad>
include <hoyuelos.scad>
for (i = [0:2]) translate([-il / 2 + 22 + 23 + i * 46, 0, e + bola / 2]) rotate([i * 50, 20, 0]) pelota_golf(bola);
for (j = [0:2]) translate([-il / 2 + 10, -14 + j * 14, e + 2]) rotate([0, 0, 90]) rotate([90, 0, 0]) {
    cylinder(r1 = 0.6, r2 = 2.6, h = 40, $fn = 16); translate([0, 0, 40]) cylinder(r1 = 2.6, r2 = 5.5, h = 6, $fn = 24);
}
