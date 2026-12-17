// GolfCraft3D — Caja de regalo para 3 pelotas: la caja es el envoltorio (cinta y moño en relieve)
// y después guarda pelotas, tees y marcador. Caja y tapa se imprimen boca arriba / boca abajo sin soportes
// (la tapa es un puente de 50 mm).
bola = 42.67;
iw = 47; il = 3 * 46 + 22;   // interior: 3 pelotas + lugar para tees
ih = 40;
e = 2.4;
W = iw + 2 * e; Lc = il + 2 * e;
hl = 16;                      // alto de la tapa
holg = 0.4;
lado_tapa = W + 40;           // en las fotos la tapa queda al costado, apoyada
$fn = 64;
module caja() {
    difference() {
        translate([-Lc / 2, -W / 2, 0]) minkowski() { cube([Lc - 4, W - 4, ih + e - 1]); translate([2, 2, 0]) cylinder(r = 2, h = 1, $fn = 24); }
        translate([-il / 2, -iw / 2, e]) cube([il, iw, ih + 1]);
    }
    // separadores bajos entre pelotas y lugar para tees
    for (i = [0:2]) translate([-il / 2 + 22 + i * 46 - 1, -iw / 2, 0]) cube([2, iw, 14]);
}
module tapa_solida() {
    translate([-Lc / 2 - e - holg, -W / 2 - e - holg, 0]) minkowski() { cube([Lc + 2 * e + 2 * holg - 4, W + 2 * e + 2 * holg - 4, hl - 1]); translate([2, 2, 0]) cylinder(r = 2, h = 1, $fn = 24); }
}
module tapa() {   // en posición de foto: al costado, boca abajo (cerrada arriba)
    translate([0, lado_tapa, 0]) difference() {
        tapa_solida();
        translate([-Lc / 2 - holg, -W / 2 - holg, -1]) cube([Lc + 2 * holg, W + 2 * holg, hl - e + 1]);
    }
}
