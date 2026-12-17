// Cinta y moño (blanco): bandas en relieve en caja y tapa, moño parado sobre la tapa
include <comun.scad>
ancho = 12;
// cinta en la caja (frente y costados)
difference() {
    union() {
        translate([-ancho / 2, -W / 2 - 0.8, 0]) cube([ancho, W + 1.6, ih + e]);
    }
    translate([-Lc / 2 + 0.01, -W / 2 + 0.01, -1]) cube([Lc - 0.02, W - 0.02, ih + e + 2]);
}
translate([0, lado_tapa, 0]) {
    // cinta en cruz sobre la tapa y bajando por los lados
    difference() {
        union() {
            translate([-ancho / 2, -W / 2 - e - 1.4, 0]) cube([ancho, W + 2 * e + 2.8, hl + 1]);
            translate([-Lc / 2 - e - 1.4, -ancho / 2, 0]) cube([Lc + 2 * e + 2.8, ancho, hl + 1]);
        }
        translate([-Lc / 2 - e - holg + 0.01, -W / 2 - e - holg + 0.01, -1]) cube([Lc + 2 * e + 2 * holg - 0.02, W + 2 * e + 2 * holg - 0.02, hl + 0.99]);
    }
    // moño: dos lazos parados (perfil extruido) y el nudo
    translate([0, 0, hl + 1]) rotate([90, 0, 0]) translate([0, 0, -4]) linear_extrude(8) {
        for (s = [-1, 1]) scale([s, 1]) difference() {
            hull() { translate([4, 4]) circle(r = 4); translate([22, 16]) circle(r = 7); }
            hull() { translate([8, 6]) circle(r = 1.2); translate([21, 15]) circle(r = 3.4); }
        }
        translate([0, 5]) circle(r = 6);
    }
}
