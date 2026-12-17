// Cuerpo (blanco u otro color): base, rieles, paredes, tope curvo y frente abierto hacia la derecha
include <comun.scad>
$fn = 72;
union() {
    difference() { translate([0, -W / 2, 0]) cube([L, W, 2]); translate([bolsillo + 20, -sep / 2 + 4, -1]) cube([L - bolsillo - 40, sep - 8, 4]); }
    riel(-sep / 2); riel(sep / 2);
    pared_lado(W / 2 - e);                     // pared izquierda completa
    pared_lado(-W / 2, bolsillo + 6);          // pared derecha: abierta en el bolsillo
    translate([L - e, -W / 2, 0]) cube([e, W, alto_pared(L)]);   // fondo
    // tope delantero curvo (media luna) que frena la pelota
    intersection() {
        difference() { translate([bola / 2 + 2, 0, 0]) cylinder(r = bola / 2 + 2 + e, h = 30); translate([bola / 2 + 2, 0, -1]) cylinder(r = bola / 2 + 2, h = 40); }
        translate([-10, -W / 2 + 10, 0]) cube([bola / 2 + 12, W - 10, 40]);
    }
}
