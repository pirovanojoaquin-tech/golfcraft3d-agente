// Banda y pompón de "piel" (blanco), con argolla para colgar
include <comun.scad>
difference() {
    union() {
        // banda con borde redondeado
        hull() { cylinder(r = rb - 2, h = hb); translate([0, 0, 2]) cylinder(r = rb, h = hb - 4); }
        translate(punta) sphere(r = rp, $fn = 48);
        translate(punta + [0, 0, rp + 4]) rotate([90, 0, 0]) rotate_extrude($fn = 40) translate([5, 0]) circle(r = 1.8, $fn = 20);
    }
    hueco();
    ranuras();
}
