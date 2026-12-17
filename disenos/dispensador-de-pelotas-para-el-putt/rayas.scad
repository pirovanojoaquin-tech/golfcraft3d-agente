// Rayas de bastón de caramelo (rojo) sobre las paredes de afuera + logo
include <comun.scad>
module rayas(y, desde) {
    intersection() {
        translate([0, y + 1.2, 0]) rotate([90, 0, 0]) linear_extrude(1.2) perfil_pared(desde);
        for (x = [desde - 60:22:L]) translate([x, y - 1, 0]) rotate([0, -35, 0]) translate([0, 0, -10]) cube([9, 4, 120]);
    }
}
translate([0, W / 2 - 0.2, 0]) rayas(0, 0);
translate([0, -W / 2 - 1, 0]) rayas(0, bolsillo + 6);
