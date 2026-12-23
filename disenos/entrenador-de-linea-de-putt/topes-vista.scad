include <comun.scad>
nivel = 1;                // par de agujeros donde se muestran (0, 1 o 2)
for (s = [-1, 1]) translate([s * (niveles[nivel][1] + tee) / 2, bola_y + niveles[nivel][0], 0.3])
    intersection() { tope(); translate([-20, -20, 0]) cube([40, 40, 38.2]); }
