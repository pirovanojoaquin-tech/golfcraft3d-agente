include <comun.scad>
// los dos topes, cabeza abajo para imprimir sin soportes: se corta la bolita en una cara plana
module acostado() intersection() {
    translate([0, 0, 38.2]) rotate([180, 0, 0]) tope();
    translate([-20, -20, 0]) cube([40, 40, 60]);
}
for (x = [0, 20]) translate([x, 0, 0]) acostado();
