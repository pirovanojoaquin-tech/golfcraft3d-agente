// GolfCraft3D — Marcadores de bola navideños x4: copo, estrella, pino y campana en relieve.
// Moneda de 25 mm con borde, se imprimen planos (motivo arriba, en otro color con AMS).
d = 25; h = 2.6; borde = 1.6; relieve = 0.8;
sep = 31;
pos = [[-sep * 1.5, 0], [-sep * 0.5, 0], [sep * 0.5, 0], [sep * 1.5, 0]];
$fn = 72;
module moneda() {
    difference() {
        cylinder(d = d, h = h);
        translate([0, 0, h - 0.6]) cylinder(d = d - 2 * borde, h = 1);
    }
}
module estrella(r) { polygon([for (i = [0:9]) let(a = 90 + i * 36, rr = i % 2 ? r * 0.45 : r) [rr * cos(a), rr * sin(a)]]); }
module copo(r) {
    for (k = [0:2]) rotate(k * 60) square([2 * r, 1.6], center = true);
    for (k = [0:5]) rotate(k * 60) translate([r * 0.55, 0]) for (s = [-1, 1]) rotate(s * 45) translate([2, 0]) square([4.4, 1.3], center = true);
}
module pino(r) { offset(r = 0.4) polygon([[0, r], [-r * 0.55, r * 0.15], [-r * 0.3, r * 0.15], [-r * 0.75, -r * 0.55], [-1.5, -r * 0.55], [-1.5, -r * 0.85], [1.5, -r * 0.85], [1.5, -r * 0.55], [r * 0.75, -r * 0.55], [r * 0.3, r * 0.15], [r * 0.55, r * 0.15]]); }
module campana(r) {
    polygon([[-r * 0.8, -r * 0.45], [r * 0.8, -r * 0.45], [r * 0.62, -r * 0.25], [r * 0.5, r * 0.35], [r * 0.3, r * 0.62],
             [0, r * 0.7], [-r * 0.3, r * 0.62], [-r * 0.5, r * 0.35], [-r * 0.62, -r * 0.25]]);
    translate([0, -r * 0.62]) circle(r = r * 0.2);
    translate([0, r * 0.78]) difference() { circle(r = r * 0.18); circle(r = r * 0.08); }
}
module motivo(i) { r = 8.6; if (i == 0) copo(r); else if (i == 1) estrella(r); else if (i == 2) pino(r); else campana(r); }
