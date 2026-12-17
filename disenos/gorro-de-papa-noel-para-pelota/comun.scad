// GolfCraft3D — Gorro de Papá Noel para tu pelota: adorno para el árbol. La pelota (la del hoyo en uno,
// la de un torneo) se calza a presión en el gorro y se cuelga de la argolla del pompón.
// Se imprime con la abertura sobre la cama: el cono sube con menos de 45° de inclinación (sin soportes).
bola = 42.67;
ri = 21.1;            // interior de la banda: aprieta la pelota (ranuras = dedos flexibles)
zb = 3.5;             // centro de la pelota (la banda baja 3,5 mm del ecuador)
hb = 10;              // alto de la banda de "piel"
rb = 25.6;            // radio exterior de la banda
medio = [3, 0, 34];   // el gorro sube y se cae hacia el costado
punta = [17, 0, 54];
rp = 7;               // pompón
$fn = 96;
module gorro_solido() {
    hull() {
        translate([0, 0, hb - 1]) cylinder(r = 23.2, h = 1);
        translate(medio) sphere(r = 11, $fn = 48);
    }
    hull() {
        translate(medio) sphere(r = 11, $fn = 48);
        translate(punta) sphere(r = 3, $fn = 32);
    }
}
module hueco() {
    translate([0, 0, -0.01]) cylinder(r = ri, h = hb + 0.02);
    // por dentro sigue la pelota con cono de 45° (imprimible)
    translate([0, 0, hb]) cylinder(r1 = ri, r2 = 4, h = ri - 4);
}
module ranuras() { for (i = [0:7]) rotate(i * 45 + 22.5) translate([0, -0.9, -1]) cube([40, 1.8, 7.5]); }
