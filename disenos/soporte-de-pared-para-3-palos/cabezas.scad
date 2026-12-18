// Cabezas de los palos (solo para las fotos), apoyadas arriba de cada horquilla:
// putter de paleta, driver y hierro.
largo = 170; alto = 46; grosor = 14; placa = 5; ranura = 16;
paso = largo / 3;
z_eje = placa + 10 + ranura / 2;
y0 = alto / 2 + grosor / 2 + 1;      // arriba de la horquilla
$fn = 48;
// putter de paleta (18/12: la paleta va hacia afuera de la pared; antes atravesaba la placa y un disco del
// cuello se metía en el brazo: control de choques de agente/en_uso.py > choques_extras)
translate([paso * 0.5, y0, z_eje]) rotate([0, 65, 0]) {
    translate([-86, 8, -12]) minkowski() { cube([92, 18, 22]); sphere(r = 2, $fn = 12); }
    rotate([-90, 0, 0]) cylinder(d1 = 11, d2 = 9, h = 10);
}
// driver (cabeza redondeada grande)
translate([paso * 1.5, y0, z_eje]) rotate([0, -60, 0]) {
    rotate([-90, 0, 0]) cylinder(d1 = 11, d2 = 13, h = 16);
    translate([16, 38, 0]) scale([1.25, 1, 0.85]) sphere(r = 30, $fn = 64);
}
// hierro (paleta finita e inclinada)
translate([paso * 2.5, y0, z_eje]) rotate([0, -70, 0]) {
    rotate([-90, 0, 0]) cylinder(d1 = 11, d2 = 12, h = 14);
    translate([-4, 12, -8]) rotate([0, 0, 18]) hull() {
        cube([10, 6, 16]); translate([62, 26, 0]) cylinder(r = 9, h = 16);
        translate([58, 0, 0]) cube([8, 6, 16]);
    }
}
