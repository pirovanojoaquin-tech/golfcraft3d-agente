// Detalle (blanco): ribete de puntos y copos en relieve sobre la banda
include <comun.scad>
for (i = [0:23]) rotate(i * 15) translate([ri + e - 0.3, 0, hb - 2.5]) rotate([0, 90, 0]) cylinder(r = 1.3, h = 1.3, $fn = 16);
for (i = [0:3]) rotate(i * 90 + 22.5) translate([ri + e - 0.3, 0, 6.5]) rotate([0, 90, 0]) linear_extrude(1.2)
    for (k = [0:2]) rotate(k * 60) square([9, 1.3], center = true);
