// Palos colgados (solo para las fotos): varillas que pasan por cada horquilla y bajan
// (en la pared: hacia -Y). Medidas del modelo.scad (placa en XY, horquillas hacia +Z).
largo = 170; alto = 46; grosor = 14; placa = 5; ranura = 16;
paso = largo / 3;
z_eje = placa + 10 + ranura / 2;     // fondo de la ranura
$fn = 32;
for (i = [0:2]) translate([paso * (i + 0.5), 0, z_eje])
    rotate([90, 0, 0]) translate([0, 0, -alto / 2 - grosor / 2 - 6]) cylinder(d = 9.5, h = 260);
