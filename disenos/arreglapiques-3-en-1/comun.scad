// GolfCraft3D — Arreglapiques 3 en 1 (diseño propio, 23/12/2026)
// Dos puntas para arreglar piques, un marcador de bola que se saca y una rueda que cuenta los golpes del hoyo.
// 4 piezas: base con las puntas, rueda numerada, tapa y marcador. Todas acostadas y sin soportes. Medidas en mm.
$fn = 96;
ancho   = 38;  altura = 46;  radio = 9;          // cabeza
piso    = 1.8;                                   // fondo de la base
hueco   = 3.1;                                   // lugar para la rueda
tapa_h  = 2.9;
rueda_d = 42;  rueda_h = 2.6;                    // sobresale 2 mm de cada lado para girarla con el pulgar
eje_d   = 8;   juego = 0.35;
num_r   = 15;                                    // radio donde van los números
marca_d = 22;  marca_h = 2.4;  marca_y = 5.2;
puas_l  = 44;  puas_sep = 13;                    // largo y separación entre las puntas
pernos  = [[-14.4, 18.4], [14.4, 18.4], [-14.4, -18.4], [14.4, -18.4]];  perno_d = 3;
tinta   = 0.6;
iniciales = "JP";                                // se cambia por las del cliente

module cabeza(d = 0) offset(delta = -d) offset(r = radio) square([ancho - 2 * radio, altura - 2 * radio], center = true);
module puas() for (s = [-1, 1]) hull() {
    translate([s * (puas_sep / 2 + 3.4), -altura / 2 + 4]) circle(d = 7);
    translate([s * (puas_sep / 2 + 1.6), -altura / 2 - puas_l + 1.3]) circle(d = 2.6);
}
module base() difference() {
    union() {
        linear_extrude(piso) cabeza();
        // paredes: todo menos el lugar de la rueda
        linear_extrude(piso + hueco) difference() { cabeza(); circle(d = rueda_d + 1.4); }
        // puntas: se afinan hacia la punta
        intersection() {
            union() {
                linear_extrude(piso) puas();
                linear_extrude(piso + hueco) difference() { puas(); circle(d = rueda_d + 1.4); }
            }
            hull() {
                translate([-30, -altura / 2 - 6, 0]) cube([60, 20, piso + hueco]);
                translate([-30, -altura / 2 - puas_l, 0]) cube([60, 0.1, 2]);
            }
        }
        cylinder(d = eje_d, h = piso + hueco);
        for (p = pernos) translate([p[0], p[1], 0]) { cylinder(d = perno_d, h = piso + hueco + 1.3); translate([0, 0, piso + hueco + 1.3]) cylinder(d1 = perno_d, d2 = perno_d - 0.8, h = 0.5); }
    }
    // lengüeta que hace "clic" en cada número
    translate([0, 0, -1]) linear_extrude(piso + 1.01) difference() {
        translate([-3.6, 6.2]) square([7.2, 12.4]);
        translate([-2.6, 5]) square([5.2, 12.6]);
    }
    translate([-2.6, 7.5, 1.1]) cube([5.2, 10.2, 1]);
    // marca en la cara de atrás
    translate([0, -9, -0.01]) mirror([1, 0, 0]) linear_extrude(0.5)
        text("GOLFCRAFT3D", size = 3.7, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
}
module trinquete() translate([0, 15.4, 0]) { cylinder(d = 3, h = 1.4); translate([0, 0, 1.4]) cylinder(d1 = 3, d2 = 1.2, h = 1.0); }
module base_entera() { base(); trinquete(); }

module numeros() for (k = [0 : 9]) rotate(36 * k) translate([0, -num_r])
    text(str(k), size = 6.2, font = "Liberation Sans:style=Bold", halign = "center", valign = "center");
module rueda_llena() difference() {
    linear_extrude(rueda_h) difference() {
        circle(d = rueda_d);
        circle(d = eje_d + 2 * juego);
        for (a = [0 : 12 : 359]) rotate(a) translate([rueda_d / 2 + 0.35, 0]) circle(d = 2.2, $fn = 24);
    }
    // un hoyito por número en la cara de abajo
    for (k = [0 : 9]) rotate(36 * k) translate([0, 15.4, -0.01]) cylinder(d1 = 3, d2 = 1.4, h = 0.8);
}
module tapa() difference() {
    union() {
        linear_extrude(tapa_h - 0.8) cabeza();
        translate([0, 0, tapa_h - 0.8]) hull() { linear_extrude(0.01) cabeza(); translate([0, 0, 0.79]) linear_extrude(0.01) cabeza(0.8); }
    }
    // ventana del número, más abierta arriba
    translate([0, -num_r, -1]) linear_extrude(tapa_h + 2) offset(r = 1) square([5.6, 6.2], center = true);
    // asiento del marcador, con muesca para sacarlo con la uña
    translate([0, marca_y, tapa_h - 2]) cylinder(d = marca_d + 0.5, h = 3);
    translate([0, marca_y + marca_d / 2 + 1, tapa_h - 2]) cylinder(d = 8, h = 3);
    for (p = pernos) translate([p[0], p[1], -0.01]) cylinder(d = perno_d + 0.25, h = 2.1);
}
module topecitos() for (a = [30, 150, 270]) translate([0, marca_y, tapa_h - 2]) rotate(a) translate([marca_d / 2 + 0.45, 0, 0]) cylinder(d = 0.9, h = 1.7, $fn = 24);
module tapa_entera() { tapa(); topecitos(); }

module dibujo_marca() {
    text(iniciales, size = 8.6, font = "Liberation Serif:style=Bold", halign = "center", valign = "center");
    difference() { circle(d = 19.4); circle(d = 18); }
}
module moneda() { cylinder(d1 = marca_d - 0.8, d2 = marca_d, h = 0.4); translate([0, 0, 0.4]) cylinder(d = marca_d, h = marca_h - 0.8); translate([0, 0, marca_h - 0.4]) cylinder(d1 = marca_d, d2 = marca_d - 0.8, h = 0.4); }
module moneda_cuerpo() difference() { moneda(); translate([0, 0, marca_h - tinta]) linear_extrude(1) dibujo_marca(); }
module moneda_acento() translate([0, 0, marca_h - tinta]) linear_extrude(tinta) dibujo_marca();
module rueda_cuerpo() difference() { rueda_llena(); translate([0, 0, rueda_h - tinta]) linear_extrude(1) numeros(); }
module rueda_acento() translate([0, 0, rueda_h - tinta]) linear_extrude(tinta) numeros();
z_rueda = piso + 0.25;  z_tapa = piso + hueco;  z_marca = z_tapa + tapa_h - 2;
golpes = 4;                                      // número que se ve en la ventana en las fotos
