// Motivos (blanco) en relieve sobre cada moneda
include <comun.scad>
for (i = [0:3]) translate([pos[i][0], pos[i][1], h - 0.6]) linear_extrude(0.6 + relieve) motivo(i);
