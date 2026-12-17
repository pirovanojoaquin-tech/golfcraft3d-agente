// Estrella (amarillo): en relieve sobre la punta del pino
include <comun.scad>
translate([0, yp + 0.01, alto_arbol - 12]) rotate([90, 0, 0])
    linear_extrude(7) offset(r = 1.5) offset(delta = -1.5) estrella2d(30);
