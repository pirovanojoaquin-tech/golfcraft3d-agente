include <comun.scad>
difference() { placa(); translate([0, 0, alto - tinta]) linear_extrude(tinta + 1) grafica(); }
