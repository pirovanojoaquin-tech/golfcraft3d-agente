// GolfCraft3D — Soporte de plano de swing (diseño propio)
// Sostiene una varilla de alineación inclinada para marcar el plano del swing en el driving o en casa.
// Dos ángulos: 45° (hierros) y 55° (wedges y hierros cortos). La segunda varilla entra en el canal del medio, apoyada en
// el piso hacia el mismo lado que la inclinada, y hace de pata: sin ella una varilla de 120 cm vuelca cualquier base liviana.
// Se imprime tal cual, sin soportes.

varilla  = 10.0;          // varilla de 3/8" (≈9,5 mm) + aire
pata     = 10.2;          // canal de la varilla del piso (horizontal: un poco más de aire)
base     = [124, 80, 7];
lado     = 24;            // distancia de cada tubo al canal del medio
angulos  = [45, 55];      // inclinación de cada agujero respecto del piso
prof     = 40;            // largo del tubo por encima de la base
piso     = 1.8;           // plástico que queda debajo de cada varilla
texto    = "GOLFCRAFT3D";
$fn = 96;

function zfondo(a) = piso + varilla / 2 * cos(a);                 // altura del centro de la punta de la varilla inclinada
function arranque(a) = (zfondo(a) - base[2]) / sin(a);            // dónde empieza el agujero, medido por su eje

module torre(x, ang) {
    translate([x, 0, 0]) hull() {
        translate([-10.5, -16, 0]) cube([21, 34, base[2]]);
        translate([0, 0, base[2]]) rotate([ang - 90, 0, 0]) cylinder(d = varilla + 9, h = prof);
    }
}

module lomo() {           // cuerpo del canal de la varilla del piso
    alto = piso + pata + 3;
    hull() for (y = [-base[1] / 2 + 1, base[1] / 2 - 1]) translate([0, y, 0]) rotate([90, 0, 0])
        translate([0, 0, -1]) linear_extrude(2) polygon([[-10, 0], [-10, base[2]], [-7.5, alto], [7.5, alto], [10, base[2]], [10, 0]]);
}

module gota(d, l) {       // agujero horizontal con techo a 45° recortado: no necesita soportes
    r = d / 2;
    rotate([-90, 0, 0]) linear_extrude(l) hull() { circle(d = d); translate([-r * tan(22.5), -r]) square([2 * r * tan(22.5), r]); }
}

difference() {
    union() {
        hull() for (x = [-1, 1], y = [-1, 1]) translate([x * (base[0] / 2 - 8), y * (base[1] / 2 - 8), 0]) cylinder(r = 8, h = base[2]);
        for (i = [0, 1]) torre(i == 0 ? -lado : lado, angulos[i]);
        lomo();
    }
    // agujeros inclinados, cerrados abajo
    for (i = [0, 1]) translate([i == 0 ? -lado : lado, 0, base[2]]) rotate([angulos[i] - 90, 0, 0]) {
        translate([0, 0, arranque(angulos[i])]) cylinder(d = varilla, h = prof + 20);
        translate([0, 0, prof - 1.5]) cylinder(d1 = varilla, d2 = varilla + 3.2, h = 1.6);        // boca biselada
    }
    // canal de la varilla del piso: entra por adelante y hace tope atrás
    translate([0, -base[1] / 2 + 6, piso + pata / 2]) gota(pata, base[1]);
    translate([0, base[1] / 2 - 1.5, piso + pata / 2]) rotate([-90, 0, 0]) cylinder(d1 = pata, d2 = pata + 3, h = 1.6);
    for (i = [0, 1]) translate([i == 0 ? -46 : 46, 0, base[2] - 0.8]) linear_extrude(1)
        text(str(angulos[i], "°"), size = 9, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
    // marca arriba del lomo
    translate([0, 0, piso + pata + 3 - 0.8]) rotate(90) linear_extrude(1)
        text(texto, size = 7, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}
