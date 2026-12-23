include <comun.scad>
// segundo color: aro, línea, números y marca, al ras de la placa
intersection() { placa(); translate([0, 0, alto - tinta]) linear_extrude(tinta + 1) grafica(); }
