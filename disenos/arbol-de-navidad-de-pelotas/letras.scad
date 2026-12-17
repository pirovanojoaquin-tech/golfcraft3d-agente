// Letras (blanco): GOLFCRAFT3D en el frente de la primera fila + guirnalda de puntos en el pino
include <comun.scad>
translate([0, 0.01, z0 / 2 - 0.5]) rotate([90, 0, 0]) linear_extrude(1.2)
    text("GOLFCRAFT3D", size = 7.5, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
// guirnalda en la parte alta del pino (la de abajo la tapan las pelotas)
for (t = [0:0.07:1]) let(x = -62 + 124 * t, z = 150 + 22 * t + 6 * sin(t * 360))
    translate([x * (1 - (z - 150) / 140), yp + 0.01, z]) rotate([90, 0, 0]) cylinder(r = 2.6, h = 2, $fn = 16);
