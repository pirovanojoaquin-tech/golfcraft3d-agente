// Adornos (rojo): bolitas de Navidad en relieve sobre el pino y moño en la fila de abajo
include <comun.scad>
bolitas = [[-62, 130], [60, 126], [-34, 192], [36, 186], [0, 222], [-90, 80], [88, 74]];
for (b = bolitas) translate([b[0], yp + 0.01, b[1]]) rotate([90, 0, 0]) cylinder(r = 7, h = 4, $fn = 40);
